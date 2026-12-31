# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of a W beam moment-connected to a square or rectangular HSS column.

Hexahedra on tensor grids, with wedges at the fillets and at the slanted edges:

* the **column**: a piece of the tube above and below the beam, two elements through its wall.
  Its corners are square: with the design thickness and the outer width, that gave the measured
  moments of the tests of beams welded to the face within 6 %;
* one **beam**, or two on opposite faces. Flanges welded to the face share its nodes; their
  fillets, if they are not CJP welds, are wedges with their real legs, because the wider foot
  stiffens the face. Without a web plate the whole section is welded to the face, as in those
  tests;
* the **external diaphragms**: a plate around the tube at each flange, with its own nodes, tied
  to the tube by stiff springs along the edge that the fillets weld. It is bolted to the flange,
  fillet-welded to it, or in its plane and sharing its nodes (butt weld);
* the **through plates**: the tube is cut at each of them and its two ends are tied to the plate
  by springs, through the whole thickness of the wall (the fillet all around and the bearing
  under it), above and below. Inside the tube the plate is whole;
* the **WTs**: flange and stem, with square corners. The flange is tied to the front edges of the
  side walls, where its flare-bevel welds are; it does not touch the face between them;
* the **internal diaphragms**: a plate inside the tube behind each flange, tied to the inner faces
  of the four walls along their flat width;
* the **web plate**, tied to the face by springs along its edge and bolted to the beam web.

Each bolt joins its two plies with springs. The plies have their real holes and the bolt follows
the mean motion of the steel under its head (:mod:`.holes`).

Axes: x along the beam from the face of the column, y across, z up from the axis of the beam;
the opposite beam goes towards -x from x = -H. Units: mm.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from openconex.connections.moment.hss_column import (
    FLANGES_ON_THE_FACE,
    BeamJoint,
    HSSDetail,
    HSSMomentConnection,
)

from openfemconex.holes import EDGE, Hole, hole_diameter, open_holes
from openfemconex.hss_moment_scene import Layout, _heights, _taper, plate_reach
from openfemconex.shear_tab_fem import _graded, _Grid, _lines
from openfemconex.wm_fem import WEB_GAP, _merge

__all__ = ["Bolt", "HCModel", "PlateMesh", "Side", "build_mesh", "default_size", "has_fem"]

EPS = 1e-3
SNAP = 1.0
"""Lines of the grid closer than this [mm] become one."""


def has_fem(mc: HSSMomentConnection) -> bool:
    """Whether the connection has a CalculiX model: whenever its pieces fit together."""
    if mc.detail in FLANGES_ON_THE_FACE:
        return mc.beam.bf <= mc.B + EPS
    if mc.detail is HSSDetail.THROUGH_PLATE:
        return min(p.width for p in mc.plates) >= mc.B - EPS
    if mc.detail is HSSDetail.WT:
        return mc.tee is not None and mc.tee.length >= mc.B - EPS
    return True


def default_size(mc: HSSMomentConnection) -> float:
    return min(max(mc.B / 20, 8.0), 14.0)


@dataclass
class Bolt:
    x: float
    y: float
    z: float
    axis: int
    """Direction of its axis: 2 across the web, 3 through a flange."""
    plate: np.ndarray
    """Nodes under its head in the web plate or in the diaphragm."""
    beam: np.ndarray
    flange: int = 0
    """+1 top flange, -1 bottom flange, 0 web."""


@dataclass
class PlateMesh:
    """One diaphragm, through plate or WT."""

    top: bool
    cells: np.ndarray
    wedges: np.ndarray
    column_weld: dict[str, list[tuple[int, int]]]
    """(plate node, tube node) of each edge welded to the tube: ``left``/``right`` (side
    walls), ``front``/``back``. Those of a through plate end in ``_up`` or ``_down``, for the
    piece of tube above or below it."""
    sign: int = 0
    """Beam that a WT belongs to; 0: the plate is common to both."""


@dataclass
class Side:
    """One beam and what joins it to the column; ``sign`` is -1 for the opposite one."""

    sign: int
    beam: np.ndarray
    elastic: np.ndarray
    """Mask over ``beam``: the cells kept elastic, away from the connection."""
    end: np.ndarray
    brace: np.ndarray
    length: float
    """From the face to the loaded end."""
    web_plate: np.ndarray
    web_weld: list[tuple[int, int]]
    """(plate node, tube node)."""
    fillets: np.ndarray
    bolts: list[Bolt]
    beam_weld: list[list[tuple[int, int]]]
    """For each diaphragm lapped and welded: (plate node, beam node)."""
    feet: list[np.ndarray]
    """Cells of each flange (top, bottom) just past its weld to the face."""
    points: dict[str, np.ndarray] = field(default_factory=dict)
    """Nodes that measure the joint (see :func:`build_mesh`)."""
    rotation_x: float = 0.0
    """Section where the rotation of the beam is measured, from the face."""


@dataclass
class HCModel:
    nodes: np.ndarray
    column: np.ndarray
    top: np.ndarray
    bottom: np.ndarray
    """Nodes of the ends of the piece of column."""
    ends: tuple[float, float]
    """z of the bottom and of the top."""
    free_top: bool
    plates: list[PlateMesh]
    sides: list[Side]
    size: float

    def cells(self) -> dict[str, np.ndarray]:
        """Hexahedra and wedges by group, for the deck and the pictures."""
        none8, none6 = np.zeros((0, 8), int), np.zeros((0, 6), int)
        s = self.sides
        return {
            "COLUMN": self.column,
            "NEARBEAM": np.vstack([v.beam[~v.elastic] for v in s]),
            "FARBEAM": np.vstack([v.beam[v.elastic] for v in s]),
            "WEBPLATE": np.vstack([none8, *(v.web_plate for v in s)]),
            "DIAPHRAGM": np.vstack([none8, *(p.cells for p in self.plates)]),
            "DIAPHRAGM6": np.vstack([none6, *(p.wedges for p in self.plates)]),
            "FILLET": np.vstack([none6, *(v.fillets for v in s)]),
        }


class _Snap:
    """Values of one axis, symmetric about zero; those almost equal become one."""

    def __init__(self) -> None:
        self.values: list[float] = []

    def __call__(self, v: float) -> float:
        a = abs(v)
        for known in self.values:
            if abs(known - a) < SNAP:
                return math.copysign(known, v)
        self.values.append(round(a, 4))
        return math.copysign(round(a, 4), v)


def _between(a: float, v: float, b: float) -> bool:
    return a - EPS <= v <= b + EPS


def _wedge(points: Callable[[int], np.ndarray], ids: list[int]) -> list[int]:
    """The six nodes with a positive volume."""
    p = [points(i) for i in ids]
    volume = np.dot(np.cross(p[1] - p[0], p[2] - p[0]), p[3] - p[0])
    return ids if volume > 0 else [ids[0], ids[2], ids[1], ids[3], ids[5], ids[4]]


def build_mesh(mc: HSSMomentConnection, at: Layout, size: float | None = None,
               fast: bool = False) -> HCModel:
    """The mesh. The points of each side that measure the joint are ``face_top`` and
    ``face_bottom`` (face of the tube at the middle of each flange), ``wall_top`` and
    ``wall_bottom`` (side walls at the same heights), ``top`` and ``bottom`` (flanges of the
    beam at ``rotation_x``), and ``near`` and ``far`` (corners of the tube at the axis of the
    beam)."""
    if not has_fem(mc):
        raise ValueError("este tipo de conexión no tiene modelo CalculiX")
    b, w = mc.beam, mc.web
    H, t = mc.H, mc.column.t
    h = (size or default_size(mc)) * (1.6 if fast else 1.0)
    ring = mc.detail is HSSDetail.EXTERNAL_DIAPHRAGM
    through = mc.detail is HSSDetail.THROUGH_PLATE
    tee = mc.tee if mc.detail is HSSDetail.WT else None
    inner = mc.detail is HSSDetail.INTERNAL_DIAPHRAGM
    apart = mc.detail not in FLANGES_ON_THE_FACE  # the beam ends before the face
    bolted = tee is not None or (apart and mc.joint is BeamJoint.BOLTED)
    lapped = apart and not tee and mc.joint is BeamJoint.FILLET
    butt = ring and mc.joint is BeamJoint.BUTT
    welded_web = w is None
    leg = 0.0 if apart else mc.flange_weld
    gap = at.gap if apart else 0.0
    web_start = 0.0 if welded_web else max(gap, WEB_GAP)
    # what lies on each flange: a plate or the stem of a WT
    plates = list(zip(mc.plates, (True, False), strict=True)) if ring or through or inner else []
    reaches = [plate_reach(mc, at, p) for p, _ in plates] if not inner else []
    if tee:
        reaches = [tee.d, tee.d]
    r_web = hole_diameter(w.bolt.diameter) / 2 if w else 0.0
    r_fl = hole_diameter(mc.bolt.diameter) / 2 if bolted and mc.bolt else 0.0
    fbolts = [(gap + mc.beam_lev + i * mc.spacing, s * mc.gage / 2)
              for i in range(mc.rows) for s in (-1, 1)] if bolted else []
    wbolts = [w.length / 2 - w.lev - i * w.spacing for i in range(w.rows)] if w else []

    # -------------------------------------------------------------------- lines across
    sy = _Snap()
    B2, tw2 = sy(mc.B / 2), sy(b.tw / 2)
    in2, bf2 = sy(mc.B / 2 - t), sy(b.bf / 2)
    out2 = sy(mc.B / 2 + mc.strip) if ring else B2
    widths = [sy(tee.length / 2)] * 2 if tee else [] if inner else \
        [sy(p.width / 2) for p, _ in plates]
    outs = [out2] * 2 if ring else widths  # half widths of the plates beside the tube
    tab = sy(b.tw / 2 + w.thickness) if w else tw2
    y_req = [0.0, B2, tw2, in2, bf2, out2, *widths]
    flat = sy(mc.B / 2 - 1.5 * t) if inner else in2  # the welds inside stop at the corners
    y_req.append(flat)
    if leg:
        y_req += [sy(b.tw / 2 + leg), sy(b.bf / 2 + leg)] if welded_web else []
    y_req += [v for _, y in fbolts[1:2] for v in (y - r_fl, y, y + r_fl)]
    y_req = sorted({*y_req, *(-v for v in y_req), tab})
    ys = _merge(_lines(y_req, y_req[0], y_req[-1], h), h, y_req)
    # ------------------------------------------------------------------------- heights
    sz = _Snap()
    d2, i2 = sz(b.d / 2), sz(b.d / 2 - b.tf)
    levels = []
    for p, top in plates:
        if inner:  # from the inner face of the flange: about in its plane
            levels.append((i2, sz(i2 + p.thickness)) if top else (-sz(i2 + p.thickness), -i2))
            continue
        lo, hi = _heights(mc, p, top)
        levels.append((sz(lo), sz(hi)))
    tee_z = [0.0, 0.0]
    if tee:
        stem = sz(b.d / 2 + tee.tw)
        levels = [(d2, stem), (-stem, -d2)]
        tee_z = [sz(b.d / 2 + (tee.tw - tee.bf) / 2), sz(b.d / 2 + (tee.tw + tee.bf) / 2)]
    z_req = [0.0, d2, i2, -d2, -i2, *(v for pair in levels for v in pair)]
    if tee:
        z_req += [s * v for s in (1, -1) for v in tee_z]
    if leg:
        z_req += [s * v for s in (1, -1) for v in (sz(b.d / 2 + leg), sz(i2 - leg))]
    if w:
        z_req += [sz(s * w.length / 2) for s in (1, -1)]
        z_req += [z + k * r_web for z in wbolts for k in (-1, 0, 1)]
    z_lo, z_hi = min(z_req), max(z_req)
    hz = h if mc.detail is HSSDetail.WELDED_DIRECTLY else 1.5 * h  # the face bends less here
    zf = _merge(_lines(z_req, z_lo, z_hi, hz), h, z_req)
    ext = max(b.d, 1.5 * max(mc.B, H))
    free_top = mc.end_distance is not None and mc.end_distance < ext
    top_end = max(b.d / 2 + mc.end_distance, z_hi) if free_top and mc.end_distance else z_hi + ext
    coarse = max(max(mc.B, H) / 5, 3 * h)
    up = _graded(z_hi, top_end, 1.5 * h, largest=coarse) if top_end > z_hi + EPS else []
    down = _graded(-z_lo, -z_lo + ext, 1.5 * h, largest=coarse)
    zs = sorted({round(v, 4) for v in [*zf, *up, *(-v for v in down)]})
    # -------------------------------------------------------------------------- column
    nodes: list = []
    tube = _Grid(nodes, 1)
    wall = [-H, -H + t / 2, -H + t]
    corners = [-H + 1.5 * t, -1.5 * t] if inner else []
    x_wall = _lines(corners, -H + t, -t, h)
    xs = [*wall, *x_wall[1:-1], -t, -t / 2, 0.0]
    mid = [s * (in2 + B2) / 2 for s in (-1, 1)]
    y_tube = sorted({*(v for v in ys if abs(v) <= in2 + EPS), *mid, -B2, B2})
    cut = levels if through else []
    tube.fill(xs, y_tube, zs, lambda cx, cy, cz: (
        cx > -t or cx < -H + t or abs(cy) > in2) and not any(a < cz < z for a, z in cut))
    column = np.array(tube.cells, dtype=int)
    n_tube = len(nodes)
    known = {k: i for k, i in tube.ids.items()}

    def on_tube(node: int) -> int | None:
        return known.get(tuple(round(float(v), 4) for v in nodes[node - 1]))

    def point(node: int) -> np.ndarray:
        return np.array(nodes[node - 1], float)

    # ---------------------------------------------------------------- lines of one beam
    sx = _Snap()
    reach = max([0.0, *reaches, at.web_bolts + w.leh if w else 0.0])
    tapers = [_taper(mc, 2 * out2, 2 * y, r) if ring else 0.0
              for y, r in zip(widths, reaches, strict=True)]
    x_req = [0.0, sx(gap), sx(web_start), *(sx(r) for r in reaches), *(sx(a) for a in tapers)]
    if leg:
        x_req.append(sx(leg))
    if tee:
        x_req.append(sx(tee.tf))
    if w:
        x_req += [sx(at.web_bolts + w.leh),
                  *(at.web_bolts + k * r_web for k in (-1, 0, 1))]
    x_req += [x + k * r_fl for x, _ in fbolts[::2] for k in (-1, 0, 1)]
    x_req = [v for i, v in enumerate(sorted(x_req)) if i == 0 or v - sorted(x_req)[i - 1] > 0.2]
    x_fine = reach + b.d / 2
    L = x_fine + b.d
    near = _merge(_lines(x_req, 0.0, x_fine, h), h, x_req)
    x_beam = near + _graded(x_fine, L, 1.5 * h, largest=max(b.d / 3, 4 * h))
    near_plate = [v for v in near if v <= reach + EPS]

    # ---------------------------------------------------------------------- diaphragms
    signs = (1, -1) if mc.two_sided else (1,)
    meshes: list[PlateMesh] = []
    grids: dict[tuple[int, int], _Grid] = {}  # by plate (0 top, 1 bottom) and beam
    if tee:
        for sign in signs:
            for k, top in enumerate((True, False)):
                grid, mesh = _tee_mesh(nodes, on_tube, near, ys, mid, zf, levels[k], tee_z, sign,
                                       sx(tee.tf), sx(tee.d), widths[k], in2, H, top)
                meshes.append(mesh)
                grids[k, sign] = grid
    if inner:
        for (z0, z1), top in zip(levels, (True, False), strict=True):
            grid = _Grid(nodes, len(nodes) + 1)
            grid.fill([-H + t, *x_wall[1:-1], -t], [v for v in ys if abs(v) <= in2 + EPS],
                      [v for v in zf if _between(z0, v, z1)], lambda *_: True)
            weld = {}
            for node in grid.ids.values():
                x, y, _z = nodes[node - 1]
                partner = on_tube(node)
                if partner is None:
                    continue
                if abs(abs(y) - in2) < EPS:
                    if _between(-H + 1.5 * t, x, -1.5 * t):
                        weld.setdefault("right" if y > 0 else "left", []).append((node, partner))
                elif abs(y) <= flat + EPS:
                    weld.setdefault("front" if x > -H / 2 else "back", []).append((node, partner))
            meshes.append(PlateMesh(top, np.array(grid.cells, int), np.zeros((0, 6), int), weld))
    around = [] if inner else plates
    beyond = mc.strip if ring else 2 * max((p.weld_to_column for p, _ in plates), default=0.0)
    for k, (_, top) in enumerate(around):
        z0, z1 = levels[k]
        grid = _Grid(nodes, len(nodes) + 1)
        half, a, r, out2 = widths[k], tapers[k], sx(reaches[k]), outs[k]

        def edge(x: float, half=half, a=a, r=r, out2=out2) -> float:
            """Half of the width at ``x``; 0 outside."""
            if _between(-H, x, 0.0):
                return out2
            over = x if x > 0 else -H - x
            if x < 0 and not mc.two_sided:
                return out2 if over <= beyond + EPS else 0.0
            if over > r + EPS:
                return 0.0
            return half if over >= a - EPS else out2 + (half - out2) * over / a

        fronts = [v for v in near_plate if v <= r + EPS]
        backs = [-H - v for v in fronts] if mc.two_sided else \
            [-H - v for v in _lines([], 0.0, beyond, h)]
        # a through plate meets the whole thickness of the walls
        halves = set() if through else {-round(t / 2, 4), round(-H + t / 2, 4)}
        xp = sorted({round(v, 4) for v in [*fronts, *backs, *xs]} - halves)
        zp = [v for v in zf if _between(z0, v, z1)]
        wedges: list[list[int]] = []
        moved: dict[int, float] = {}
        yp = sorted({*(v for v in ys if abs(v) <= out2 + EPS), *(mid if through else [])})
        half_lines = [v for v in yp if v >= -EPS]
        ends = [int(np.argmin([abs(v - edge(x)) for v in half_lines])) for x in xp]
        for i in range(len(xp) - 1):
            x0, x1 = xp[i], xp[i + 1]
            low, high = sorted((ends[i], ends[i + 1]))
            inside = _between(-H, (x0 + x1) / 2, 0.0)
            keep = (lambda cx, cy, cz, lim=half_lines[low]: B2 < abs(cy) < lim) \
                if inside and ring else \
                (lambda cx, cy, cz, lim=half_lines[low]: abs(cy) < lim)
            grid.fill([x0, x1], yp, zp, keep)
            long, short = (x0, x1) if ends[i] > ends[i + 1] else (x1, x0)
            for j in range(low, high):  # the slanted edge
                for za, zb in zip(zp, zp[1:]):
                    for s in (1, -1):
                        ids = [grid.node(x, s * y, z) for z in (za, zb) for x, y in (
                            (short, half_lines[low]), (long, half_lines[j]),
                            (long, half_lines[j + 1]))]
                        wedges.append(ids)
        for i, x in enumerate(xp):
            for s in (1, -1):
                for z in zp:
                    node = grid.ids.get((round(x, 4), round(s * half_lines[ends[i]], 4),
                                         round(z, 4)))
                    if node and edge(x) > 0:
                        moved[node] = s * edge(x)
        for node, y in moved.items():
            nodes[node - 1] = (nodes[node - 1][0], round(y, 4), nodes[node - 1][2])
        weld: dict[str, list[tuple[int, int]]] = {}
        for node in grid.ids.values():
            partner = on_tube(node)
            if partner is None:
                continue
            x, y, z = nodes[node - 1]
            if through:
                side = "right" if y >= in2 - EPS else "left" if y <= -in2 + EPS else \
                    "front" if x > -H / 2 else "back"
                side += "_up" if abs(z - z1) < EPS else "_down"
                weld.setdefault(side, []).append((node, partner))
                continue
            side = "right" if abs(y - B2) < EPS else "left" if abs(y + B2) < EPS else \
                "front" if abs(x) < EPS else "back"
            weld.setdefault(side, []).append((node, partner))
        meshes.append(PlateMesh(top, np.array(grid.cells, int),
                                np.array([_wedge(point, c) for c in wedges],
                                         int).reshape(-1, 6), weld))
        for sign in signs:
            grids[k, sign] = grid

    # --------------------------------------------------------------------------- beams
    sides = []
    for sign in signs:
        def gx(x: float, sign=sign) -> float:
            return x if sign > 0 else -H - x

        first = len(nodes)
        grid = _Grid(nodes, first + 1)
        if not apart:  # welded to the face: it shares its nodes
            for (x, y, z), i in tube.ids.items():
                if abs(x - gx(0.0)) < EPS:
                    grid.ids[(round(gx(0.0), 4), y, z)] = i
        if butt:
            for g in (grids[0, sign], grids[1, sign]):
                for (x, y, z), i in g.ids.items():
                    if abs(x - gx(sx(gap))) < EPS:
                        grid.ids[(x, y, z)] = i

        def beam_tag(cx: float, cy: float, cz: float, sign=sign) -> bool:
            x = cx if sign > 0 else -H - cx
            if abs(cz) > d2 or x < gap - SNAP / 2:
                return False
            if abs(cz) > i2:
                return abs(cy) < bf2
            return abs(cy) < tw2 and x > web_start - SNAP / 2

        before = len(grid.cells)
        lines = sorted(round(gx(v), 4) for v in x_beam)
        grid.fill(lines, [v for v in ys if abs(v) <= bf2 + EPS],
                  [v for v in zf if abs(v) <= d2 + EPS], beam_tag)
        beam = np.array(grid.cells[before:], int)
        fillets: list[list[int]] = []
        if leg:
            fillets = _flange_fillets(grid, gx, sx(leg), ys, zf, bf2, tw2, d2, i2,
                                      sz(b.d / 2 + leg), sz(i2 - leg),
                                      (sy(b.bf / 2 + leg), sy(b.tw / 2 + leg))
                                      if welded_web else None)
        ids = np.unique(beam)
        xyz = np.array([nodes[i - 1] for i in ids], float)
        along = xyz[:, 0] if sign > 0 else -H - xyz[:, 0]
        bolts: list[Bolt] = []
        web_cells = np.zeros((0, 8), int)
        web_weld: list[tuple[int, int]] = []
        if w:
            wp = _Grid(nodes, len(nodes) + 1)
            end = sx(at.web_bolts + w.leh)
            wp.fill(sorted(round(gx(v), 4) for v in near if v <= end + EPS), [tw2, tab],
                    [v for v in zf if abs(v) <= sz(w.length / 2) + EPS], lambda *_: True)
            web_cells = np.array(wp.cells, int)
            wp_ids = np.array(sorted(wp.ids.values()))
            wp_xyz = np.array([nodes[i - 1] for i in wp_ids], float)
            web_weld = [(int(i), p) for i, c in zip(wp_ids, wp_xyz)
                        if abs(c[0] - gx(0.0)) < EPS and (p := on_tube(int(i)))]
            in_web = np.abs(xyz[:, 1]) <= tw2 + EPS
            if at.web_bolts < gap + r_web:
                raise ValueError("los pernos de la placa del alma no llegan a la viga: aumente su "
                                 "distancia a la columna")
            for z in wbolts:
                def hole(i, c, x=gx(at.web_bolts), z=z):
                    return i[(np.abs(c[:, 0] - x) <= r_web + EDGE)
                             & (np.abs(c[:, 2] - z) <= r_web + EDGE)]
                bolts.append(Bolt(gx(at.web_bolts), (tw2 + tab) / 2, z, 2, hole(wp_ids, wp_xyz),
                                  hole(ids[in_web], xyz[in_web])))
        beam_weld: list[list[tuple[int, int]]] = []
        for k, s in enumerate((1, -1) if apart else ()):
            g_ids = np.array(sorted(grids[k, sign].ids.values()))
            g_xyz = np.array([nodes[i - 1] for i in g_ids], float)
            g_x = g_xyz[:, 0] if sign > 0 else -H - g_xyz[:, 0]
            in_flange = s * xyz[:, 2] >= i2 - EPS
            for x, y in fbolts:
                def hole(i, c, a, x=x, y=y):
                    return i[(np.abs(a - x) <= r_fl + EDGE) & (np.abs(c[:, 1] - y) <= r_fl + EDGE)]
                bolts.append(Bolt(gx(x), y, s * d2, 3, hole(g_ids, g_xyz, g_x),
                                  hole(ids[in_flange], xyz[in_flange], along[in_flange]), s))
            if lapped:
                yw, end = min(widths[k], bf2), sx(reaches[k])
                partner = {tuple(np.round(c, 4)): int(i) for i, c in zip(ids, xyz)
                           if abs(c[2] - s * d2) < EPS}
                pairs = []
                for i, c, a in zip(g_ids, g_xyz, g_x):
                    line = abs(abs(c[1]) - yw) < EPS and a >= gap - EPS
                    across = plates[k][0].transverse_weld and abs(a - end) < EPS \
                        and abs(c[1]) <= yw + EPS
                    if (line or across) and (q := partner.get(tuple(np.round(c, 4)))):
                        pairs.append((int(i), q))
                beam_weld.append(pairs)
        centre = np.array([[nodes[i - 1][0] for i in c] for c in beam]).mean(axis=1)
        centre = centre if sign > 0 else -H - centre
        height = np.array([[nodes[i - 1][2] for i in c] for c in beam]).mean(axis=1)
        toe = [v for v in near if v >= (sx(leg) if leg else 0.0) - EPS][:2]
        feet = [] if apart else [
            beam[(centre > toe[0]) & (centre < toe[1]) & (s * height > i2)] for s in (1, -1)]
        x_rot = min(near, key=lambda v: abs(v - (reach + b.d / 4)))
        points = {}
        for name, s in (("top", 1), ("bottom", -1)):
            points[name] = ids[(np.abs(along - x_rot) < EPS) & (np.abs(xyz[:, 1]) < EPS)
                               & (np.abs(xyz[:, 2] - s * d2) < EPS)]
            z = min(zf, key=lambda v, s=s: abs(v - s * (b.d - b.tf) / 2))
            points[f"face_{name}"] = np.array([known[(round(gx(0.0), 4), 0.0, round(z, 4))]])
            x = min(xs, key=lambda v: abs(v + H / 2))
            points[f"wall_{name}"] = np.array([known[(round(x, 4), e, round(z, 4))]
                                               for e in (-B2, B2)])
        z = min(zf, key=abs)
        points["near"], points["far"] = (np.array([known[(round(v, 4), e, round(z, 4))]
                                                   for e in (-B2, B2)])
                                         for v in (gx(0.0), gx(-H)))
        sides.append(Side(
            sign, beam, centre > x_fine + b.d / 2, ids[np.abs(along - L) < EPS],
            ids[(np.abs(xyz[:, 1]) < EPS) & (np.abs(xyz[:, 2] - d2) < EPS) & (along < L - EPS)],
            L, web_cells, web_weld,
            np.array([_wedge(point, c) for c in fillets], int).reshape(-1, 6), bolts, beam_weld,
            feet, points, float(x_rot)))

    xyz = np.array(nodes, float)
    tube_ids = np.arange(1, n_tube + 1)
    z = xyz[:n_tube, 2]
    model = HCModel(xyz, column, tube_ids[np.abs(z - zs[-1]) < EPS],
                    tube_ids[np.abs(z - zs[0]) < EPS], (zs[0], zs[-1]), free_top, meshes, sides, h)
    _cut_holes(model, mc)
    return model


def _cut_holes(m: HCModel, mc: HSSMomentConnection) -> None:
    """The holes of the bolts in the beams, the web plates and the diaphragms or WTs."""
    parts = {f"plate{k}": p.cells for k, p in enumerate(m.plates)}
    holes = []
    for i, s in enumerate(m.sides):
        parts |= {f"beam{i}": s.beam, f"web{i}": s.web_plate}
        for b in s.bolts:
            d = (mc.bolt if b.flange else mc.web.bolt).diameter
            plate = f"web{i}" if not b.flange else next(
                f"plate{k}" for k, p in enumerate(m.plates)
                if p.top == (b.flange > 0) and p.sign in (0, s.sign))
            holes += [Hole(part, ids, (b.x, b.y, b.z), b.axis - 1, d, hole_diameter(d))
                      for part, ids in ((plate, b.plate), (f"beam{i}", b.beam))]
    keep, heads = open_holes(m.nodes, parts, holes)
    under = iter(heads)
    for k, p in enumerate(m.plates):
        p.cells = p.cells[keep[f"plate{k}"]]
    for i, s in enumerate(m.sides):
        stays = keep[f"beam{i}"]
        s.beam, s.elastic = s.beam[stays], s.elastic[stays]
        s.web_plate = s.web_plate[keep[f"web{i}"]]
        for b in s.bolts:
            b.plate, b.beam = next(under), next(under)


def _flange_fillets(grid: _Grid, gx, leg: float, ys, zf, bf2: float, tw2: float, d2: float,
                    i2: float, over: float, under: float,
                    around: tuple[float, float] | None) -> list[list[int]]:
    """Fillets of the flanges to the face, on both faces of each one; with ``around`` (toes
    beside the flange tips and beside the web) all around the section."""
    out = []

    def bead(a0, a1, b0, b1):
        """From the section (root, toe on the beam, toe on the face) at one end to the other."""
        out.append([grid.node(gx(x), y, z) for x, y, z in (*a0, a1, *b0, b1)])

    for s in (1, -1):
        for root, toe, start in ((s * d2, s * over, 0.0),
                                 (s * i2, s * under, around[1] if around else tw2)):
            lines = [v for v in ys if start - EPS <= abs(v) <= bf2 + EPS]
            for y0, y1 in zip(lines, lines[1:]):
                if start and y0 * y1 < 0:  # across the web
                    continue
                bead(((0, y0, root), (leg, y0, root)), (0, y0, toe),
                     ((0, y1, root), (leg, y1, root)), (0, y1, toe))
        if around:
            for z0, z1 in zip(zf, zf[1:]):
                if _between(i2, min(s * z0, s * z1), d2) and _between(i2, max(s * z0, s * z1), d2):
                    for e in (1, -1):
                        bead(((0, e * bf2, z0), (leg, e * bf2, z0)), (0, e * around[0], z0),
                             ((0, e * bf2, z1), (leg, e * bf2, z1)), (0, e * around[0], z1))
    if around:
        for z0, z1 in zip(zf, zf[1:]):
            if max(abs(z0), abs(z1)) <= under + EPS:
                for e in (1, -1):
                    bead(((0, e * tw2, z0), (leg, e * tw2, z0)), (0, e * around[1], z0),
                         ((0, e * tw2, z1), (leg, e * tw2, z1)), (0, e * around[1], z1))
    return out


def _tee_mesh(nodes: list, on_tube, near, ys, mid, zf, stem: tuple[float, float],
              flange: list[float], sign: int, tf: float, d: float, half: float, in2: float,
              H: float, top: bool) -> tuple[_Grid, PlateMesh]:
    """One WT: its flange against the front edges of the walls and its stem on the beam flange.
    ``flange`` are the heights of the edges of the flange, ``stem`` those of the stem."""
    grid = _Grid(nodes, len(nodes) + 1)

    def gx(x: float) -> float:
        return x if sign > 0 else -H - x

    lo, hi = sorted(v if top else -v for v in flange)
    x_all = sorted({0.0, tf / 2, tf, *(v for v in near if tf - EPS <= v <= d + EPS)})
    # two elements through the flange, and no thin slices of the lines of the beam
    lines = sorted(round(gx(v), 4) for i, v in enumerate(x_all) if not i or v - x_all[i - 1] > EPS)
    y_all = sorted({*(v for v in ys if abs(v) <= half + EPS), *mid})
    grid.fill(lines, y_all, [v for v in zf if _between(lo, v, hi)],
              lambda cx, cy, cz: (cx if sign > 0 else -H - cx) < tf or stem[0] < cz < stem[1])
    weld: dict[str, list[tuple[int, int]]] = {}
    for node in grid.ids.values():
        x, y, _z = nodes[node - 1]
        if abs(x - gx(0.0)) > EPS or abs(y) < in2 - EPS:
            continue
        partner = on_tube(node)
        if partner is not None:
            weld.setdefault("right" if y > 0 else "left", []).append((node, partner))
    return grid, PlateMesh(top, np.array(grid.cells, int), np.zeros((0, 6), int), weld, sign)
