# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a column supported on a beam.

The model follows the load path of the analytic design
(:mod:`openconex.connections.column_on_beam.support`) with the joint and a short piece
of each member:

* the **beam**: flanges and web of the W shape, one hexahedron (C3D8I) through each
  flange and through the web, a beam depth and a half on each side of the column. The
  **bearing stiffeners** share the nodes of the web and of the flanges (welded all
  along). Past half a beam depth beyond the plate the beam stays elastic;
* the **base plate** (A-1, A-2, A-4) pressed against the beam flange by node-to-surface
  contact (linear penalty, no friction: compression goes by contact, as in the analytic
  design); in A-4 a second plate under the bottom flange;
* the **bolts**: each bolt joins the steel of the plate and of the flange around its real
  holes (:mod:`.holes`) by a linear spring along the bolt, E A_b / grip (snug tight, as
  in the strength models of AISC Manual Part 9: the bolt tension includes prying), and
  two springs across it (the first stiffness of the Part 7 law of a bolt in shear);
* the **column** (W or HSS), a column depth and a half long, plastic near
  the plate and elastic past one depth; its **weld** to the plate (or to the flange in
  A-3) ties the end of the column to the plate node by node with stiff springs, grouped
  in stations along the welded outline (all around a W, the outside of an HSS); the
  force of each station gives the line force of the weld;
* the two ends of the beam are fixed; the top of the column is a rigid section loaded on
  its axis with the forces of the combination, with the moments that give M_x and M_y at
  the top of the plate (the forces of the analytic design). In A-4 the bottom of the
  column below is loaded in the same way with its own forces (or those of the upper
  column).

On a rectangular **HSS beam** (B-1) the tube has sharp corners, one hexahedron through
each wall; the column is welded to its top face, or stands on a plate pressed against the
face by contact and tied to it along the weld of the plate (its edges on the face, or the
corners of the tube when the plate reaches them), checked as a second weld (``plate``).

A **round HSS** (or pipe) column has a polar mesh, one hexahedron through its wall, which
does not match the grid of the part under it: each node of its end is tied to a guide
node, kept on the face of the plate (or flange, or tube) by the bilinear shape functions
of the element face it falls on (``*EQUATION``). An inclined one stands on the ellipse of
its cut. Axes of
:mod:`cb_scene`: x along the beam, y across it, z up, origin on the top of the flange on
the web plane. Units: N, mm.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.column_on_beam.hss_beam import ColumnOnHSSBeam
from openconex.connections.column_on_beam.support import ColumnOnBeam, ColumnSection
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS
from openconex.kernel import hss
from openconex.units import Kind

from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line
from openfemconex.holes import EDGE, Hole, follow, hole_diameter, live_pairs, open_holes, reindex
from openfemconex.model import E_STEEL, Steel, footprint_matrix
from openfemconex.shear_tab_fem import (
    CONTACT_TENSION,
    STRAIN_LIMIT,
    _graded,
    _Grid,
    _lines,
    _strain,
    bolt_stiffness,
    design_strength,
)
from openfemconex.splice_fem import _set

__all__ = ["CBFemModel", "FemLoads", "FemResult", "FemSide", "build_model", "fem_checks",
           "fem_loads", "solve_combination", "write_inp", "write_vtu"]

EPS = 1e-3
BEAM, COLUMN, PLATE, STIFFENER = 1, 2, 3, 4
"""Part numbers (cell data ``part`` of the .vtu)."""
PART_NAMES = {BEAM: "viga", COLUMN: "columna", PLATE: "placa", STIFFENER: "atiezadores"}
CONTACT_STIFFNESS = 1 / 20
"""Penalty slope of the contact, times E per mm (as in the other models)."""
TIE_STIFFNESS = 20.0
"""Stiffness of the springs of a weld, in each direction, times E·h."""
BEAM_REACH = 1.5
"""Beam modelled on each side of the column, in beam depths (at least half the plate
plus one depth)."""
ROUND_DIVISIONS = 32
"""Fewest elements around a round column (a multiple of 4)."""
COLUMN_REACH = 1.5
"""Column modelled, in its largest footprint dimension."""
P = "column_on_beam"


@dataclass
class Bolt:
    x: float
    y: float
    side: str
    """``top`` (plate over the top flange) or ``bottom`` (A-4, under the bottom flange)."""
    plate: np.ndarray
    """Nodes under the head in the plate."""
    flange: np.ndarray
    """Nodes under the head in the beam flange."""
    k_axial: float
    """E A_b / grip [N/mm]."""
    r_ult: float
    """Nominal strength of the bolt in shear [N]: its shear plane or bearing."""


@dataclass
class Weld:
    """The weld of one column to its plate (or to the flange): (column, plate) node pairs
    tied by stiff springs, grouped by station along the welded outline."""

    side: str
    pairs: list[tuple[int, int]]
    stations: list[list[int]]
    """Indices into ``pairs`` of each station."""
    lengths: list[float]
    """Weld length of each station along the outline [mm]."""
    neighbours: list[list[int]]
    """Stations next to each station along the outline."""
    sign: float
    """+1 when the column is above its plate (tension pulls it up), −1 below."""
    size: float
    FEXX: float
    faces: list[int] = field(default_factory=list)
    """Plate element of the column section (flange, web, wall) of each station."""
    position: list[float] = field(default_factory=list)
    """Coordinate of each station along its face [mm]."""
    dihedral: float = 90.0
    """Acute dihedral angle between the walls and the plate (inclined column)."""
    round: bool = False
    """A round tube: ``position`` is the angle [rad] around it and its line force is
    fitted with harmonics instead of a line per face."""
    both_sides: bool = True
    """Fillets on both faces of each wall (a W); an HSS is welded from outside."""


@dataclass
class CBFemModel:
    """Mesh, sets and data of the CalculiX model of one column on a beam."""

    nodes: np.ndarray
    beam: np.ndarray
    """Connectivity (one-based node ids) of the beam hexahedra."""
    beam_elastic: np.ndarray
    """Mask over ``beam``: the cells kept elastic."""
    stiffeners: np.ndarray
    plates: np.ndarray
    columns: np.ndarray
    column_elastic: np.ndarray
    bolts: list[Bolt]
    welds: list[Weld]
    contact: list[tuple[int, int]]
    """(plate, flange) node pairs on the faying surfaces (to measure their opening)."""
    surfaces: list[tuple[str, str, np.ndarray, int]]
    """(name, body, cell indices, face) of the contact surfaces."""
    beam_ends: tuple[np.ndarray, np.ndarray]
    column_ends: dict[str, tuple[np.ndarray, tuple[float, float, float], float]]
    """Side -> (nodes of the loaded end, point of the plate on the column axis, signed
    distance from that point to the end along z)."""
    beam_x: tuple[float, float]
    size: float
    beam_steel: Steel
    column_steel: Steel
    plate_steel: Steel
    welded: bool = True
    """False for a CJP weld (no weld check)."""
    milled: bool = False
    lean: tuple[float, float] = (0.0, 0.0)
    """(tan tilt_x, tan tilt_y) of the upper column: its axis is (lean_x, lean_y, 1)."""
    guides: list[tuple[int, list[tuple[int, float]]]] = field(default_factory=list)
    """Round columns: (guide node, [(face node, weight)]); the guide node moves with the
    face of the plate, flange or tube under the column."""

    @property
    def ties(self) -> list[tuple[int, int]]:
        return [p for w in self.welds for p in w.pairs]


def _ids(grid: _Grid) -> np.ndarray:
    return np.array(sorted(grid.ids.values()), dtype=int)


def _cells(grid: _Grid) -> np.ndarray:
    return np.array(grid.cells, dtype=int).reshape(-1, 8)


_hole = hole_diameter


def _rects(col: ColumnSection, e: float) -> list[tuple[float, float, float, float]]:
    """Rectangles (x0, x1, y0, y1) of the column section in beam axes."""
    out = []
    for x0, x1, y0, y1 in col._rects():
        if not col.web_along_beam:
            x0, x1, y0, y1 = y0, y1, x0, x1
        out.append((x0, x1, e + y0, e + y1))
    return out


def _footprint(conn: ColumnOnBeam, side: str) -> np.ndarray:
    """Map from the section of a round column to its cut by the plate (2 × 2): the
    identity, or an ellipse when it is inclined."""
    tx, ty = getattr(conn, "tilt_x", 0.0), getattr(conn, "tilt_y", 0.0)
    if side != "top" or not (tx or ty):
        return np.eye(2)
    return np.array(footprint_matrix(tx, ty))


def _ring(grid: _Grid, col: ColumnSection, e: float, cut: np.ndarray, zs: list[float],
          h: float) -> np.ndarray:
    """Fill ``grid`` with the hexahedra of a round tube; returns the angles of its
    divisions."""
    R, t = col.shape.d / 2, col.shape.t
    n = max(ROUND_DIVISIONS, 4 * math.ceil(2 * math.pi * R / (4 * h)))
    theta = 2 * math.pi * np.arange(n) / n
    circle = np.array([np.cos(theta), np.sin(theta)])
    rings = [(cut @ (rad * circle)).T + (0.0, e) for rad in (R - t, R)]
    for z0, z1 in zip(zs, zs[1:]):
        for i in range(n):
            j = (i + 1) % n
            corners = [rings[0][i], rings[1][i], rings[1][j], rings[0][j]]
            grid.cells.append([grid.node(x, y, z) for z in (z0, z1) for x, y in corners])
    return theta


def _on_face(coords: np.ndarray, quads: np.ndarray, x: float, y: float
             ) -> list[tuple[int, float]]:
    """(node, weight) of the bilinear interpolation at (x, y) on a face of rectangular
    element faces ``quads``."""
    c = coords[quads - 1][:, :, :2]
    lo, hi = c.min(axis=1), c.max(axis=1)
    p = np.array([x, y])
    inside = np.nonzero(np.all((lo - 1e-2 <= p) & (p <= hi + 1e-2), axis=1))[0]
    if not len(inside):
        from openfemconex.i18n import tr

        raise ValueError(tr("La huella de la columna redonda se sale de la placa o del ala "
                            "donde se apoya."))
    q = int(inside[0])
    f = np.clip((p - lo[q]) / (hi[q] - lo[q]), 0.0, 1.0)
    upper = c[q] > (lo[q] + hi[q]) / 2
    w = np.where(upper, f, 1 - f).prod(axis=1)
    return [(int(n), float(v)) for n, v in zip(quads[q], w) if v > 1e-9]


def _round_weld(conn: ColumnOnBeam, side: str, sgn: float, theta: np.ndarray,
                nodes: list, gc: _Grid, base: np.ndarray, z0: float) -> tuple[Weld, list]:
    """Weld of a round column: the nodes of its end (both faces of the wall) tied to
    guide nodes on the face of ``base`` (cells of the part under it), one station per
    division of the tube. The guide nodes are added to ``nodes``."""
    coords = np.array(nodes, dtype=float)
    quads = base[:, 4:] if sgn > 0 else base[:, :4]
    quads = quads[np.all(np.abs(coords[quads - 1, 2] - z0) < EPS, axis=1)]
    n = len(theta)
    cells = _cells(gc)
    # the first layer of the ring touches the plate above it, the last one below it
    end = cells[:n, :4] if sgn > 0 else cells[-n:, 4:]
    pairs, guides = [], []
    for i in [int(v) for v in end[:, 0]] + [int(v) for v in end[:, 1]]:
        x, y = coords[i - 1, :2]
        nodes.append((x, y, z0))
        guides.append((len(nodes), _on_face(coords, quads, x, y)))
        pairs.append((i, len(nodes)))
    outer = coords[end[:, 1] - 1, :2]
    side_length = np.linalg.norm(np.roll(outer, -1, axis=0) - outer, axis=1)
    lengths = (side_length + np.roll(side_length, 1)) / 2
    w = conn.weld
    weld = Weld(side, pairs, [[k, k + n] for k in range(n)], [float(v) for v in lengths],
                [[(k - 1) % n, (k + 1) % n] for k in range(n)], sgn,
                getattr(conn, "weld_size", 0.0) or w.size, w.FEXX, [0] * n,
                [float(v) for v in theta],
                getattr(conn, "weld_dihedral", 90.0) if side == "top" else 90.0,
                round=True, both_sides=False)
    return weld, guides


def _snap(values: list[float], fixed: list[float], tol: float) -> list[float]:
    """``values`` moved onto the nearest of ``fixed`` when closer than ``tol``."""
    out = []
    for v in values:
        near = min(fixed, key=lambda f: abs(f - v), default=None)
        out.append(near if near is not None and abs(near - v) < tol else v)
    return out


def _steel(material) -> Steel:
    return Steel(Fy=material.Fy, Fu=material.Fu)


def _bolt_r_ult(conn: ColumnOnBeam) -> float:
    """Nominal shear strength of one bolt: one shear plane or bearing on the thinner ply
    (§J3.7, §J3.11, deformation at the hole considered)."""
    b = conn.bolts
    p = conn.plate
    assert b is not None and p is not None
    d = b.bolt.diameter
    beam = conn.beam.shape
    shear = b.bolt.Fnv * math.pi * d * d / 4
    bearing = 2.4 * d * min(p.thickness * p.Fu, beam.tf * beam.material.Fu)
    return min(shear, bearing)


def stiffener_x(conn: ColumnOnBeam) -> list[float]:
    """x of the bearing stiffeners (one pair under the column axis or one under each
    face of the column that crosses the beam)."""
    st = conn.stiffeners
    if st is None:
        return []
    col = conn.column
    if st.pairs == 1:
        return [0.0]
    a = col.length / 2 - col.face_thickness / 2
    return [-a, a]


def _plate_weld(conn, coords: np.ndarray, pc: np.ndarray, beam_ids: np.ndarray,
                face: float) -> Weld:
    """B-1: the weld of the plate to the tube. Its bottom face is tied to the top of the
    tube along the boundary of their overlap (the plate edges on the face, or the corners
    of the tube): stations along that outline, as the column weld."""
    p, b = conn.plate, conn.beam
    B = b.shape.bf
    bottom = pc[np.abs(coords[pc[:, 0] - 1, 2] - face) < EPS][:, :4]
    on = [q for q in bottom if np.all(np.abs(coords[q - 1, 1]) <= B / 2 + EPS)]
    edges: dict[tuple[int, int], int] = {}
    for q in on:
        for a_, b_ in zip(q, np.roll(q, -1)):
            key = (int(min(a_, b_)), int(max(a_, b_)))
            edges[key] = edges.get(key, 0) + 1
    outline = [k for k, n in edges.items() if n == 1]
    top = {tuple(np.round(coords[i - 1], 3)): int(i)
           for i in beam_ids[np.abs(coords[beam_ids - 1, 2] - face) < EPS]}
    length: dict[int, float] = {}
    neigh: dict[int, set[int]] = {}
    for a_, b_ in outline:
        ln = float(np.linalg.norm(coords[a_ - 1] - coords[b_ - 1]))
        length[a_] = length.get(a_, 0.0) + ln / 2
        length[b_] = length.get(b_, 0.0) + ln / 2
        neigh.setdefault(a_, set()).add(b_)
        neigh.setdefault(b_, set()).add(a_)
    nodes_ = sorted(length)
    index = {n_: k for k, n_ in enumerate(nodes_)}
    pairs = [(n_, top[tuple(np.round(coords[n_ - 1], 3))]) for n_ in nodes_]
    faces, position = [], []
    for n_ in nodes_:
        x, y = coords[n_ - 1, :2]
        along = abs(abs(x) - p.length / 2) > EPS  # on a long edge (or a corner)
        faces.append(0 if along and y > 0 else 1 if along else 2 if x > 0 else 3)
        position.append(float(x if along else y))
    throat = min(p.weld_size / math.sqrt(2), hss.flare_bevel_throat(b.t)
                 if p.width > B - 4 * b.t else p.weld_size)
    return Weld("plate", pairs, [[k] for k in range(len(pairs))],
                [length[n_] for n_ in nodes_], [[index[j] for j in neigh[n_]] for n_ in nodes_],
                1.0, throat * math.sqrt(2), p.FEXX, faces, position, 90.0, False)


def build_model(conn: ColumnOnBeam, size: float | None = None,
                fast: bool = False) -> CBFemModel:
    """Hexahedra of the beam, stiffeners, plates and columns on one set of grid lines
    (so that the tied and contact faces share coordinates), the bolts, the welds and the
    ends."""
    s = conn.beam.shape
    tube = isinstance(conn, ColumnOnHSSBeam)
    if tube:
        d, bf, tf = s.d, s.bf, s.t
        tw = bf - 2 * tf  # the clear width between the sidewalls (grid lines)
    else:
        d, bf, tf, tw = s.d, s.bf, s.tf, s.tw
    e = conn.eccentricity
    ep = getattr(conn, "plate_offset", e)  # the plate and its bolts, on the column axis
    plate, lay = conn.plate, conn.bolts
    tp = plate.thickness if plate is not None else 0.0
    sides: list[tuple[str, ColumnSection, float]] = [("top", conn.column, 1.0)]
    if conn.through:
        sides.append(("bottom", conn.lower_column or conn.column, -1.0))
    db = lay.bolt.diameter if lay is not None else 0.0
    r = _hole(db) / 2 if db else 0.0
    cols = [c for _, c, _ in sides]
    big = max([d] + [max(c.length, c.width) for c in cols])
    h = size or max(min(0.06 * big, 25.0), 6.0, 0.5 * hole_diameter(db))
    if fast:
        h *= 1.6
    st = conn.stiffeners
    sx = stiffener_x(conn)
    bolts_xy = ([(x, ep + y) for x in lay.xs() for y in lay.ys()]
                if lay is not None and plate is not None else [])

    # ------------------------------------------------------------- grid lines
    half = max([plate.length / 2 if plate is not None else 0.0]
               + [c.length / 2 for c in cols])
    core = half + 0.5 * d
    reach = max(BEAM_REACH * d, half + d)
    left, right = getattr(conn, "beam_reach", None) or (reach, reach)
    xkeys = [0.0, half, -half, core, -core]
    xkeys += [v for v in (-left, right) if abs(v) < core]
    if plate is not None:
        xkeys += [plate.length / 2, -plate.length / 2]
    ykeys = [0.0, bf / 2, -bf / 2, tw / 2, -tw / 2]
    if plate is not None:
        ykeys += [ep - plate.width / 2, ep + plate.width / 2]
    for side, c, _ in sides:
        if c.is_round:
            # half axes of the box of the (elliptical) cut
            a, b = c.shape.d / 2 * np.linalg.norm(_footprint(conn, side), axis=1)
            xkeys += [-a, a]
            ykeys += [e - b, e + b]
            continue
        for x0, x1, y0, y1 in _rects(c, e):
            xkeys += [x0, x1]
            ykeys += [y0, y1]
    # bolt holes and stiffeners: snapped to the faces of the column, plate and beam
    # when they nearly meet them (a merged line must never move those faces)
    xs2, ys2 = [], []
    for x, y in bolts_xy:
        xs2 += [x - r, x, x + r]
        ys2 += [y - r, y, y + r]
    if st is not None:
        for x in sx:
            xs2 += [x - st.thickness / 2, x + st.thickness / 2]
        ys2 += [tw / 2 + st.width, -tw / 2 - st.width]
    xkeys += _snap(xs2, xkeys, 0.1 * h)
    ykeys += _snap(ys2, ykeys, 0.1 * h)
    # a beam of variable depth (bc_fem.Varying): its lines, its section and its shape
    varying = getattr(conn, "varying", None)
    zkeys: list[float] = []
    if varying is not None:
        kx, ky, zkeys = varying.keys()
        xkeys += _snap([v for v in kx if abs(v) < core], xkeys, 0.1 * h)
        ykeys += _snap(ky, ykeys, 0.1 * h)
    X = _lines(xkeys, -core, core, h)
    out = _graded(0.0, reach - core, h, largest=max(d / 3, 2 * h))
    X = sorted(set(X) | {core + v for v in out} | {-core - v for v in out})
    Xb = sorted({v for v in X if -left < v < right} | {-left, right})
    # no sliver between the end of the beam and the line before it
    Xb = [v for k, v in enumerate(Xb) if k in (0, len(Xb) - 1)
          or min(v - Xb[0], Xb[-1] - v) > 0.05 * h]
    ylo, yhi = min(ykeys), max(ykeys)
    Y = _lines(ykeys, ylo, yhi, h)
    z_stiff = -d + tf if (st is None or st.full_depth or conn.through) else -d / 2
    if varying is not None and z_stiff < -d / 2:
        z_stiff = -d + varying.upper[1]
    Zb = _lines([-d, -d + tf, -tf, 0.0, z_stiff, *zkeys] if varying is None
                else [-d, -tf, 0.0, z_stiff, *zkeys], -d, 0.0, h)
    nodes: list = []

    def grid() -> _Grid:
        return _Grid(nodes, len(nodes) + 1)

    def within(values, lo, hi):
        # lines closer than 0.05 h were merged by _lines: keep the one just outside
        tol = 0.06 * h
        return [v for v in values if lo - tol <= v <= hi + tol]

    # ------------------------------------------------------------- beam and stiffeners
    gb = grid()

    def in_beam(cx, cy, cz) -> bool:
        if varying is not None:
            return varying.inside(cy, cz)
        if abs(cy) > bf / 2:
            return False
        if tube:
            return cz > -tf or cz < -d + tf or abs(cy) > bf / 2 - tf
        return cz > -tf or cz < -d + tf or abs(cy) < tw / 2

    gb.fill(Xb, Y, Zb, in_beam)
    n_beam = len(gb.cells)
    if st is not None or varying is not None:
        def in_stiff(cx, cy, cz) -> bool:
            if varying is not None:
                if varying.inside(cy, cz):
                    return False
                if varying.stiffener(cx, cy, cz):
                    return True
            return (st is not None and any(abs(cx - x) < st.thickness / 2 for x in sx)
                    and tw / 2 < abs(cy) < tw / 2 + st.width and z_stiff < cz < -tf)

        gb.fill(Xb, Y, Zb, in_stiff)
    beam_cells = _cells(gb)
    stiff_cells, beam_cells = beam_cells[n_beam:], beam_cells[:n_beam]

    # ------------------------------------------------------------- plates and columns
    plate_grids, col_grids = [], []
    ends: dict = {}
    angles: dict[str, np.ndarray] = {}
    for side, col, sgn in sides:
        face = 0.0 if side == "top" else -d
        if plate is not None:
            gp = grid()
            xs = within(X, -plate.length / 2, plate.length / 2)
            ys = within(Y, ep - plate.width / 2, ep + plate.width / 2)
            zs = _lines([face, face + sgn * tp], min(face, face + sgn * tp),
                        max(face, face + sgn * tp), h)
            gp.fill(xs, ys, zs, lambda cx, cy, cz: True)
            plate_grids.append((side, gp, face))
        z0 = face + sgn * tp
        H = COLUMN_REACH * max(col.length, col.width)
        zc = [z0 + sgn * v for v in [0.0] + _graded(0.0, H, h, largest=max(H / 4, 2 * h))]
        zc = sorted(zc)
        if col.is_round:
            gc = grid()
            angles[side] = _ring(gc, col, e, _footprint(conn, side), zc, h)
            col_grids.append((side, col, sgn, gc, z0, z0 + sgn * H))
            continue
        rects = _rects(col, e)
        xs = within(X, min(r_[0] for r_ in rects), max(r_[1] for r_ in rects))
        ys = within(Y, min(r_[2] for r_ in rects), max(r_[3] for r_ in rects))
        gc = grid()
        gc.fill(xs, ys, zc, lambda cx, cy, cz, rects=rects: any(
            x0 < cx < x1 and y0 < cy < y1 for x0, x1, y0, y1 in rects))
        col_grids.append((side, col, sgn, gc, z0, z0 + sgn * H))
    coords = np.array(nodes, dtype=float)
    if varying is not None:
        ids = _ids(gb) - 1
        coords[ids, 2] += varying.shift(coords[ids, 0], coords[ids, 2])
    # an inclined upper column: its vertical prism (the footprint stretched by the cut)
    # sheared along its axis, so its section across the axis is the true one
    lean = (math.tan(math.radians(getattr(conn, "tilt_x", 0.0))),
            math.tan(math.radians(getattr(conn, "tilt_y", 0.0))))
    for side, _, _, gc, z0, _ in col_grids:
        if side == "top" and any(lean):
            ids = _ids(gc) - 1
            rise = coords[ids, 2] - z0
            coords[ids, 0] += lean[0] * rise
            coords[ids, 1] += lean[1] * rise
    beam_ids = _ids(gb)

    def at_z(ids: np.ndarray, z: float) -> dict:
        sel = ids[np.abs(coords[ids - 1, 2] - z) < EPS]
        return {tuple(np.round(coords[i - 1], 3)): int(i) for i in sel}

    # ------------------------------------------------------------- welds
    welds: list[Weld] = []
    guides: list = []
    for side, col, sgn, gc, z0, _ in col_grids:
        if col.is_round:
            base = (_cells(next(g for s_, g, _ in plate_grids if s_ == side))
                    if plate is not None else beam_cells)
            weld, on = _round_weld(conn, side, sgn, angles[side], nodes, gc, base, z0)
            welds.append(weld)
            guides += on
            continue
        base_ids = (_ids(next(g for s_, g, _ in plate_grids if s_ == side))
                    if plate is not None else beam_ids)
        below = at_z(base_ids, z0)
        cids = _ids(gc)
        rects = _rects(col, e)
        pairs = [(i, below[key]) for key, i in at_z(cids, z0).items() if key in below]
        # the welded outline: boundary edges of the footprint (outside only for an HSS)
        cells = _cells(gc)
        bottom = cells[np.abs(coords[cells[:, 0] - 1, 2] - z0) < EPS] \
            if sgn > 0 else cells[np.abs(coords[cells[:, 4] - 1, 2] - z0) < EPS]
        quad = bottom[:, :4] if sgn > 0 else bottom[:, 4:]
        edges: dict[tuple[int, int], int] = {}
        for q in quad:
            for a, b in zip(q, np.roll(q, -1)):
                key = (min(a, b), max(a, b))
                edges[key] = edges.get(key, 0) + 1
        outline = [k for k, n in edges.items() if n == 1]
        if not col.is_w:
            hx, hy = col.length / 2, col.width / 2

            def outer(i: int) -> bool:
                x, y = coords[i - 1, 0], coords[i - 1, 1] - e
                return abs(abs(x) - hx) < EPS or abs(abs(y) - hy) < EPS

            outline = [k for k in outline if outer(k[0]) and outer(k[1])]
        length: dict[int, float] = {}
        neigh: dict[int, set[int]] = {}
        for a, b in outline:
            ln = float(np.linalg.norm(coords[a - 1] - coords[b - 1]))
            length[a] = length.get(a, 0.0) + ln / 2
            length[b] = length.get(b, 0.0) + ln / 2
            neigh.setdefault(a, set()).add(b)
            neigh.setdefault(b, set()).add(a)
        station_nodes = sorted(length)
        index = {n_: k for k, n_ in enumerate(station_nodes)}
        pts = coords[np.array(station_nodes) - 1, :2]
        stations: list[list[int]] = [[] for _ in station_nodes]
        for k, (i, _) in enumerate(pairs):
            if i in index:
                stations[index[i]].append(k)
            else:
                dist = np.hypot(*(pts - coords[i - 1, :2]).T)
                stations[int(np.argmin(dist))].append(k)
        # each station belongs to a plate element of the section (both faces of a
        # flange together): the least-squares line of its line force is checked
        faces, position = [], []
        for x, y in pts:
            k = next((k for k, (x0, x1, y0, y1) in enumerate(rects)
                      if x0 - EPS <= x <= x1 + EPS and y0 - EPS <= y <= y1 + EPS), 0)
            x0, x1, y0, y1 = rects[k]
            faces.append(k)
            position.append(float(x if x1 - x0 >= y1 - y0 else y))
        w = conn.weld
        size = getattr(conn, "weld_size", 0.0) or w.size
        welds.append(Weld(side, pairs, stations, [length[n_] for n_ in station_nodes],
                          [[index[j] for j in neigh[n_]] for n_ in station_nodes], sgn,
                          size, w.FEXX, faces, position,
                          getattr(conn, "weld_dihedral", 90.0) if side == "top" else 90.0,
                          col.is_w))

    # the guide nodes of the round columns were added after the mesh
    coords = np.vstack([coords, np.array(nodes[len(coords):], dtype=float).reshape(-1, 3)])

    # ------------------------------------------------------------- contact and bolts
    contact: list[tuple[int, int]] = []
    bolts: list[Bolt] = []
    surfaces: list = []
    plate_cells_list = []
    for side, gp, face in plate_grids:
        pc = _cells(gp)
        if tube:
            welds.append(_plate_weld(conn, coords, pc, beam_ids, face))
        offset = sum(len(c) for c in plate_cells_list)
        plate_cells_list.append(pc)
        pids = _ids(gp)
        fl = at_z(beam_ids, face)
        for key, i in at_z(pids, face).items():
            j = fl.get(key)
            if j is not None:
                contact.append((i, j))
        # plate face on the flange: S1 (z0) on top, S2 (z1) under the bottom flange
        if side == "top":
            pf = np.nonzero(np.abs(coords[pc[:, 0] - 1, 2] - face) < EPS)[0]
            bfc = np.nonzero(np.abs(coords[beam_cells[:, 4] - 1, 2] - face) < EPS)[0]
            surfaces += [(f"PL{side.upper()}", "PLATES", pf + offset, 1),
                         (f"FL{side.upper()}", "BEAMALL", bfc, 2)]
        else:
            pf = np.nonzero(np.abs(coords[pc[:, 4] - 1, 2] - face) < EPS)[0]
            bfc = np.nonzero(np.abs(coords[beam_cells[:, 0] - 1, 2] - face) < EPS)[0]
            surfaces += [(f"PL{side.upper()}", "PLATES", pf + offset, 2),
                         (f"FL{side.upper()}", "BEAMALL", bfc, 1)]
        if lay is None:
            continue
        grip = tp + tf
        area = math.pi * db * db / 4
        r_ult = _bolt_r_ult(conn)
        zf = (-tf, 0.0) if side == "top" else (-d, -d + tf)
        fl_ids = beam_ids[(coords[beam_ids - 1, 2] >= zf[0] - EPS)
                          & (coords[beam_ids - 1, 2] <= zf[1] + EPS)]

        def hole(ids: np.ndarray, x: float, y: float) -> np.ndarray:
            c = coords[ids - 1]
            return ids[(np.abs(c[:, 0] - x) <= r + EDGE) & (np.abs(c[:, 1] - y) <= r + EDGE)]

        for x, y in bolts_xy:
            hp, hf = hole(pids, x, y), hole(fl_ids, x, y)
            if not len(hp) or not len(hf):
                raise RuntimeError(f"agujero sin nodos en x = {x:.0f}, y = {y:.0f} mm")
            bolts.append(Bolt(x, y, side, hp, hf, E_STEEL * area / grip, r_ult))

    # ------------------------------------------------------------- ends and zones
    x0, x1 = Xb[0], Xb[-1]
    ends_beam = (beam_ids[np.abs(coords[beam_ids - 1, 0] - x0) < EPS],
                 beam_ids[np.abs(coords[beam_ids - 1, 0] - x1) < EPS])
    cx = coords[beam_cells - 1, 0].mean(axis=1)
    beam_elastic = np.abs(cx) > core
    col_cells_list, col_elastic = [], []
    for side, col, sgn, gc, z0, zend in col_grids:
        cc = _cells(gc)
        cz = coords[cc - 1, 2].mean(axis=1)
        col_cells_list.append(cc)
        col_elastic.append(sgn * (cz - z0) > max(col.length, col.width))
        cids = _ids(gc)
        loaded = cids[np.abs(coords[cids - 1, 2] - zend) < EPS]
        ends[side] = (loaded, (0.0, e, z0), zend - z0)
    beam_steel = _steel(s.material)
    col_steel = _steel(conn.column.shape.material)
    pst = (Steel(Fy=plate.Fy, Fu=plate.Fu) if plate is not None
           else Steel(Fy=st.Fy, Fu=max(1.1 * st.Fy, 400.0)) if st is not None
           else beam_steel)
    return _cut_holes(CBFemModel(
        coords, beam_cells, beam_elastic, stiff_cells,
        np.vstack(plate_cells_list) if plate_cells_list else np.zeros((0, 8), dtype=int),
        np.vstack(col_cells_list), np.concatenate(col_elastic), bolts, welds, contact,
        surfaces, ends_beam, ends, (x0, x1), h, beam_steel, col_steel, pst,
        conn.weld.kind == "fillet", conn.milled, lean, guides), db)


def _cut_holes(m: CBFemModel, d: float) -> CBFemModel:
    """The holes of the bolts in the plates and in the flanges of the beam."""
    if not m.bolts:
        return m
    parts = {"PLATES": m.plates, "BEAMALL": m.beam}
    holes = [Hole(part, ids, (b.x, b.y, 0.0), 2, d, _hole(d), part == "PLATES") for b in m.bolts
             for part, ids in (("PLATES", b.plate), ("BEAMALL", b.flange))]
    keep, heads = open_holes(m.nodes, parts, holes)
    m.plates, m.beam = m.plates[keep["PLATES"]], m.beam[keep["BEAMALL"]]
    m.beam_elastic = m.beam_elastic[keep["BEAMALL"]]
    m.surfaces = [(name, body, reindex(rows, keep[body]), face)
                  for name, body, rows, face in m.surfaces]
    m.contact = live_pairs(m.contact, m.plates, m.beam)
    under = iter(heads)
    for b in m.bolts:
        b.plate, b.flange = next(under), next(under)
    return m


# ------------------------------------------------------------------------- loads
@dataclass
class FemLoads:
    """Column forces at the top of the plate, beam axes (tension positive), and those of
    the column below in A-4 (the same when not given)."""

    name: str
    top: tuple[float, ...] = (0.0,) * 6
    """N, V_x, V_y, M_x, M_y, T."""
    bottom: tuple[float, ...] | None = None
    method: Method = Method.LRFD


KEYS = ("N", "Vx", "Vy", "Mx", "My", "T")


def fem_loads(combo, conn: ColumnOnBeam | None = None) -> FemLoads:
    """Forces of a ``column_on_beam_project.Combination`` in beam axes (those of an
    inclined column, given in its axes, projected with ``conn``)."""
    v = combo.values
    top = tuple(v.get(k, 0.0) for k in KEYS)
    if conn is not None and (getattr(conn, "tilt_x", 0.0) or getattr(conn, "tilt_y", 0.0)):
        from openconex.connections.column_on_beam.support import ColumnBaseForces

        from openfemconex.column_on_beam_project import beam_axes

        f = beam_axes(conn, ColumnBaseForces(**dict(zip(KEYS, top))))
        top = (f.N, f.Vx, f.Vy, f.Mx, f.My, f.T)
    bottom = (tuple(v.get(f"{k}i", 0.0) for k in KEYS) if getattr(combo, "lower_forces",
                                                                   False) else top)
    return FemLoads(combo.name, top, bottom, combo.method)


def end_loads(forces: tuple[float, ...], sgn: float, H: float,
              lean: tuple[float, float] = (0.0, 0.0)) -> dict[tuple[str, int], float]:
    """Forces (``ref``) and moments (``rot``) at the loaded end of a column, a signed
    distance ``H`` along z from the plate (and ``lean`` · H across it for an inclined column),
    that give ``forces`` at the plate.

    Above the beam (``sgn`` +1) N pulls the column up; below it (−1) it pulls it down,
    and the moments are mirrored (M_x and M_y change sign under z → −z)."""
    N, Vx, Vy, Mx, My, T = forces
    F = np.array([Vx, Vy, sgn * N])
    M = np.array([sgn * Mx, sgn * My, T])
    # moment at the plate = moment at the end + (end − plate) × F
    lever = np.cross(np.array([lean[0] * H, lean[1] * H, H]), F)
    Mend = M - lever
    out = {("ref", 1): F[0], ("ref", 2): F[1], ("ref", 3): F[2],
           ("rot", 1): Mend[0], ("rot", 2): Mend[1], ("rot", 3): Mend[2]}
    return {k: float(v) for k, v in out.items()}


def _joint(m: CBFemModel, b: Bolt) -> float:
    """z of the faying surface that a bolt crosses."""
    z = m.nodes[b.plate - 1, 2]
    return float(z.min() if b.side == "top" else z.max())


def tie_stiffness(m: CBFemModel) -> float:
    return TIE_STIFFNESS * E_STEEL * m.size


def write_inp(path: str | Path, m: CBFemModel, loads: FemLoads, *, increments: int = 200,
              initial: float = 0.25, max_increment: float = 0.5,
              min_increment: float = 1e-6, rotation: tuple[int, float] | None = None,
              ref_z: float = 0.0, history=None) -> Path:
    """The CalculiX deck of one combination. With ``rotation`` (dof, angle [rad]) it is
    the deck of the moment-rotation curve: no forces, the top of the column turned about
    x (dof 1) or y (dof 2) and every increment printed. ``ref_z``: height of the
    reference nodes of the beam ends. ``history(f, beam_refs, col_refs)`` writes the
    supports and the steps instead of those of this connection."""
    from openfemconex.inp import _material

    path = Path(path)
    extra = len(m.nodes)
    with path.open("w") as f:
        f.write("** OpenFEMConex: column on beam\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")

        def node(x: float, y: float, z: float) -> int:
            nonlocal extra
            extra += 1
            f.write(f"{extra}, {x:.5f}, {y:.5f}, {z:.5f}\n")
            return extra

        bolt_refs = [[node(b.x, b.y, 0.0) for _ in range(4)] for b in m.bolts]
        beam_refs = [(node(x, 0.0, ref_z), node(x, 0.0, ref_z)) for x in m.beam_x]
        col_refs = {}
        for side, (_, (px, py, pz), H) in m.column_ends.items():
            lx, ly = m.lean if side == "top" else (0.0, 0.0)
            point = (px + lx * H, py + ly * H, pz + H)
            col_refs[side] = (node(*point), node(*point))
        groups = (("NEARBEAM", m.beam[~m.beam_elastic]), ("FARBEAM", m.beam[m.beam_elastic]),
                  ("STIFF", m.stiffeners), ("PLATES", m.plates),
                  ("NEARCOL", m.columns[~m.column_elastic]),
                  ("FARCOL", m.columns[m.column_elastic]))
        start = {}
        eid = 0
        for name, cells in groups:
            if not len(cells):
                continue
            start[name] = eid
            f.write(f"*ELEMENT, TYPE={'C3D8' if name.startswith('FAR') else 'C3D8I'}, "
                    f"ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        if m.bolts:
            for dof in (1, 2, 3):
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=BOLT{dof}\n")
                for ids in bolt_refs:
                    eid += 1
                    f.write(f"{eid}, {ids[0]}, {ids[2]}\n")
        ties = m.ties
        for dof in (1, 2, 3):
            f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=TIE{dof}\n")
            for a, b in ties:
                eid += 1
                f.write(f"{eid}, {a}, {b}\n")
        for guide, face in m.guides:
            for dof in (1, 2, 3):
                terms = [(guide, -1.0), *face]
                f.write(f"*EQUATION\n{len(terms)}\n")
                for k in range(0, len(terms), 4):
                    f.write(", ".join(f"{i}, {dof}, {c:.9f}" for i, c in terms[k:k + 4])
                            + "\n")
        for b, ids in zip(m.bolts, bolt_refs, strict=True):
            for under, ref in ((b.plate, ids[0]), (b.flange, ids[2])):
                follow(f, m.nodes, [under], [(ref, (b.x, b.y, _joint(m, b)))])
        for k, ids in enumerate(m.beam_ends):
            _set(f, f"BEAMEND{k + 1}", ids)
            ref, rot = beam_refs[k]
            f.write(f"*RIGID BODY, NSET=BEAMEND{k + 1}, REF NODE={ref}, ROT NODE={rot}\n")
        for side, (ids, _, _) in m.column_ends.items():
            name = f"COL{side.upper()}"
            _set(f, name, ids)
            ref, rot = col_refs[side]
            f.write(f"*RIGID BODY, NSET={name}, REF NODE={ref}, ROT NODE={rot}\n")
        if m.bolts:
            _set(f, "BOLTREF", [v for ids in bolt_refs for v in (ids[0], ids[2])])
        _set(f, "COLREF", [v for pair in col_refs.values() for v in pair])
        _set(f, "BEAMREF", [v for pair in beam_refs for v in pair])
        _set(f, "WELDNODES", sorted({v for pair in ties for v in pair}))
        if m.contact:
            _set(f, "CONTACTNODES", sorted({v for pair in m.contact for v in pair}))
        for name, steel in (("BEAMSTEEL", m.beam_steel), ("COLSTEEL", m.column_steel),
                            ("PLSTEEL", m.plate_steel)):
            _material(f, name, steel.E, steel.nu, steel.plastic_curve())
        _material(f, "ELASTIC", m.beam_steel.E, m.beam_steel.nu)
        mats = {"NEARBEAM": "BEAMSTEEL", "FARBEAM": "ELASTIC", "STIFF": "PLSTEEL",
                "PLATES": "PLSTEEL", "NEARCOL": "COLSTEEL", "FARCOL": "ELASTIC"}
        for name, cells in groups:
            if len(cells):
                f.write(f"*SOLID SECTION, ELSET={name}, MATERIAL={mats[name]}\n\n")
        if m.bolts:
            k_sh = bolt_stiffness(design_strength(m.bolts[0].r_ult, loads.method))
            f.write(f"*SPRING, ELSET=BOLT3\n3, 3\n{m.bolts[0].k_axial:.6e}\n")
            for dof in (1, 2):
                f.write(f"*SPRING, ELSET=BOLT{dof}\n{dof}, {dof}\n{k_sh:.6e}\n")
        for dof in (1, 2, 3):
            f.write(f"*SPRING, ELSET=TIE{dof}\n{dof}, {dof}\n{tie_stiffness(m):.6e}\n")
        if m.surfaces:
            # the beam cells are written as NEARBEAM then FARBEAM: map the indices
            near_idx = np.nonzero(~m.beam_elastic)[0]
            far_idx = np.nonzero(m.beam_elastic)[0]
            beam_eid = np.zeros(len(m.beam), dtype=int)
            beam_eid[near_idx] = start.get("NEARBEAM", 0) + np.arange(1, len(near_idx) + 1)
            beam_eid[far_idx] = start.get("FARBEAM", 0) + np.arange(1, len(far_idx) + 1)
            for name, body, cells, face in m.surfaces:
                f.write(f"*SURFACE, NAME={name}, TYPE=ELEMENT\n")
                for c in cells:
                    e_ = (beam_eid[int(c)] if body == "BEAMALL"
                          else start["PLATES"] + int(c) + 1)
                    f.write(f"{e_}, S{face}\n")
            f.write("*SURFACE INTERACTION, NAME=STEEL\n"
                    "*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n"
                    f"{CONTACT_STIFFNESS * E_STEEL:.6e}, {CONTACT_TENSION:.6e}\n")
            sides = sorted({n[2:] for n, *_ in m.surfaces})
            for side in sides:
                f.write("*CONTACT PAIR, INTERACTION=STEEL, TYPE=NODE TO SURFACE\n"
                        f"PL{side}, FL{side}\n")
        if history is not None:
            history(f, beam_refs, col_refs)
            return path
        f.write("*BOUNDARY\n")
        for ref, rot in beam_refs:
            f.write(f"{ref}, 1, 3\n{rot}, 1, 3\n")
        if rotation is not None:
            dof, angle = rotation
            ref, rot = col_refs["top"]
            f.write(f"*STEP, INC={max(increments, 400)}\n*STATIC\n"
                    f"{CURVE_INCREMENT / 2}, 1.0, {CURVE_MIN_INCREMENT:g}, {CURVE_INCREMENT}\n"
                    "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
                    "8, 10, 9, 30, 15, 4, 0, 10\n"
                    f"*BOUNDARY\n{rot}, {dof}, {dof}, {angle:.6e}\n"
                    "*NODE PRINT, NSET=COLREF, FREQUENCY=1\nU, RF\n")
            if m.bolts:
                f.write("*NODE PRINT, NSET=BOLTREF, FREQUENCY=1\nU\n")
            f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
            return path
        f.write(f"*STEP, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n")
        f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 30, 15, 4, 0, 10\n")
        f.write("*CLOAD\n")
        for side, (_, _, H) in m.column_ends.items():
            forces = loads.top if side == "top" else (loads.bottom or loads.top)
            ref, rot = col_refs[side]
            sgn = 1.0 if side == "top" else -1.0
            lean = m.lean if side == "top" else (0.0, 0.0)
            for (which, dof), v in end_loads(forces, sgn, H, lean).items():
                if abs(v) > 1e-9:
                    f.write(f"{ref if which == 'ref' else rot}, {dof}, {v:.6e}\n")
        if m.bolts:
            f.write("*NODE PRINT, NSET=BOLTREF\nU\n")
        f.write("*NODE PRINT, NSET=COLREF\nU\n*NODE PRINT, NSET=WELDNODES\nU\n")
        if m.contact:
            f.write("*NODE PRINT, NSET=CONTACTNODES\nU\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- results
@dataclass
class FemResult:
    """What the checks and the report need from one CalculiX run."""

    converged: bool
    fraction: float
    bolt_tension: list[float]
    """Tension of each bolt [N] (order of ``CBFemModel.bolts``), prying included."""
    bolt_shear: list[float]
    weld: dict[str, tuple[float, float]]
    """Side -> (normal, shear) line force of the most loaded point of its weld [N/mm],
    tension positive (compression too when the end is not milled), averaged with the
    next stations along the outline."""
    peeq: dict[str, float]
    """Largest equivalent plastic strain (element mean) of each part near the joint."""
    gap: float = 0.0
    """Largest opening between a plate and the flange [mm]."""
    seconds: float = 0.0
    increments: int = 0
    weld_peak: dict = field(default_factory=dict)
    """Side -> (normal, shear) of the most loaded single station (informative)."""

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def bolt_forces(u: dict, m: CBFemModel, method: Method) -> tuple[list, list]:
    n = len(m.nodes)
    k_sh = bolt_stiffness(design_strength(m.bolts[0].r_ult, method)) if m.bolts else 0.0
    tensions, shears = [], []
    for k, b in enumerate(m.bolts):
        a, c = u.get(n + 4 * k + 1), u.get(n + 4 * k + 3)
        if a is None or c is None:
            tensions.append(0.0)
            shears.append(0.0)
            continue
        du = np.asarray(a[:3]) - np.asarray(c[:3])  # plate − flange
        stretch = du[2] if b.side == "top" else -du[2]
        tensions.append(float(max(b.k_axial * stretch, 0.0)))
        shears.append(float(k_sh * math.hypot(du[0], du[1])))
    return tensions, shears


def weld_stations(u: dict, m: CBFemModel, w: Weld) -> list[np.ndarray]:
    """Force of each station of a weld [N]: z normal with tension positive, x, y."""
    k = tie_stiffness(m)
    out = []
    for st in w.stations:
        force = np.zeros(3)
        for i in st:
            a, b = w.pairs[i]  # column, plate
            if a in u and b in u:
                force += np.asarray(u[a][:3]) - np.asarray(u[b][:3])
        force *= k
        out.append(np.array([force[0], force[1], w.sign * force[2]]))
    return out


def _load(p: tuple[float, float], milled: bool) -> float:
    n = p[0] if milled else abs(p[0])
    return math.hypot(max(n, 0.0), p[1])


def _worst(pairs: list[tuple[float, float]], milled: bool) -> tuple[float, float]:
    return max(pairs, key=lambda p: _load(p, milled), default=(0.0, 0.0))


def _fit_ends(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[float, float]:
    """Values at the two ends of the weighted least-squares line of y(x)."""
    xm = float(np.average(x, weights=w))
    ym = float(np.average(y, weights=w))
    sxx = float(np.sum(w * (x - xm) ** 2))
    slope = float(np.sum(w * (x - xm) * (y - ym))) / sxx if sxx > EPS else 0.0
    return ym + slope * (x.min() - xm), ym + slope * (x.max() - xm)


def _fit_ring(theta: np.ndarray, q: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Least-squares fit of the line force around a round tube at its stations:
    1, cos θ and sin θ (the linear distribution of the elastic method) plus cos 2θ and
    sin 2θ (the walls over the web of the beam stiffer than those beside it)."""
    A = np.column_stack([np.ones_like(theta), np.cos(theta), np.sin(theta),
                         np.cos(2 * theta), np.sin(2 * theta)])
    root = np.sqrt(w)[:, None]
    return A @ np.linalg.lstsq(A * root, q * root, rcond=None)[0]


def weld_forces(u: dict, m: CBFemModel, peak: bool = False) -> dict[str, tuple[float, float]]:
    """(normal, shear) line force [N/mm] of each weld at its most loaded point.

    Along each plate element of the column (a flange with both its faces, the web, a
    wall of an HSS) the station line forces are replaced by their least-squares line:
    the linear distribution of the elastic method, without the local peak over the beam
    web or at a stiff corner, which a fillet weld redistributes. The check takes the
    worst end of those lines. Around a round tube the fit is that of ``_fit_ring`` and the
    check takes its worst station. With ``peak`` the most loaded single station is
    returned."""
    out = {}
    for w in m.welds:
        forces = weld_stations(u, m, w)
        lengths = np.maximum(np.asarray(w.lengths), EPS)
        q = np.array([f / ln for f, ln in zip(forces, lengths)]).reshape(-1, 3)
        # the plate of B-1 bears on the tube: its weld takes no compression
        milled = m.milled or w.side == "plate"
        if w.round and not peak:
            q = _fit_ring(np.asarray(w.position), q, lengths)
        if peak or w.round or not w.faces:
            out[w.side] = _worst([(float(r[2]), math.hypot(r[0], r[1])) for r in q], milled)
            continue
        cands = []
        faces, pos = np.asarray(w.faces), np.asarray(w.position)
        for face in sorted(set(w.faces)):
            sel = faces == face
            if sel.sum() < 2:
                cands += [(float(r[2]), math.hypot(r[0], r[1])) for r in q[sel]]
                continue
            ends = [_fit_ends(pos[sel], q[sel, k], lengths[sel]) for k in range(3)]
            cands += [(float(ends[2][j]), float(math.hypot(ends[0][j], ends[1][j])))
                      for j in (0, 1)]
        out[w.side] = _worst(cands, milled)
    return out


def _peeq(frd: dict, m: CBFemModel) -> dict[str, float]:
    n = len(m.nodes)
    peeq = np.zeros(n)
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= n
        peeq[ids[keep] - 1] = values[keep][:, 0]

    def worst(cells: np.ndarray) -> float:
        return float(peeq[cells - 1].mean(axis=1).max()) if len(cells) else 0.0

    out = {"beam": worst(m.beam[~m.beam_elastic]),
           "column": worst(m.columns[~m.column_elastic])}
    if len(m.plates):
        out["plate"] = worst(m.plates)
    if len(m.stiffeners):
        out["stiffeners"] = worst(m.stiffeners)
    return out


def read_result(base: Path, m: CBFemModel, run, method: Method = Method.LRFD,
                steps: int = 1) -> FemResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    tensions, shears = bolt_forces(dat.get("displacements/BOLTREF", {}), m, method)
    uw = dat.get("displacements/WELDNODES", {})
    frd = read_frd(base.with_suffix(".frd"))
    gap = 0.0
    u = dat.get("displacements/CONTACTNODES", {})
    for a, b in m.contact:
        if a in u and b in u:
            gap = max(gap, abs(float(u[a][2] - u[b][2])))
    return FemResult(run.converged, run.step_time if run.step == steps else 0.0, tensions,
                     shears, weld_forces(uw, m), _peeq(frd, m), gap, run.seconds,
                     run.increments, weld_forces(uw, m, peak=True))


def write_vtu(path: Path, m: CBFemModel, frd: Path | None,
              turn: np.ndarray | None = None) -> Path:
    """Results for the viewer; ``turn``: signs of the axes of a model solved turned, or the
    matrix from its axes to the real ones."""
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    turn = np.ones(3) if turn is None else np.asarray(turn)
    real = turn if turn.ndim == 2 else np.diag(turn)
    blocks_ = [(m.beam, BEAM), (m.columns, COLUMN), (m.plates, PLATE),
               (m.stiffeners, STIFFENER)]
    conn = np.vstack([c for c, _ in blocks_ if len(c)]) - 1
    part = np.concatenate([np.full(len(c), p) for c, p in blocks_ if len(c)])
    near = np.concatenate([~m.beam_elastic, ~m.column_elastic,
                           np.ones(len(m.plates) + len(m.stiffeners), bool)]).astype(int)
    fields: dict[str, np.ndarray] = {}
    if frd is not None and Path(frd).exists():
        blocks = read_frd(frd)

        def nodal(name: str, width: int) -> np.ndarray:
            out = np.zeros((n, width))
            if name in blocks:
                ids, values = blocks[name]
                keep = ids <= n
                out[ids[keep] - 1] = values[keep][:, :width]
            return out

        fields["U"] = nodal("DISP", 3) @ real.T
        fields["von_Mises"] = von_mises(nodal("STRESS", 6))
        fields["PEEQ"] = nodal("PE", 1)[:, 0]
    with path.open("w") as f:
        f.write('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" '
                'byte_order="LittleEndian">\n<UnstructuredGrid>\n')
        f.write(f'<Piece NumberOfPoints="{n}" NumberOfCells="{len(conn)}">\n<Points>\n')
        _array(f, "Points", m.nodes @ real.T, "%.6f")
        f.write("</Points>\n<Cells>\n")
        _array(f, "connectivity", conn, "%d", "Int64", components=1)
        _array(f, "offsets", 8 * np.arange(1, len(conn) + 1), "%d", "Int64")
        _array(f, "types", np.full(len(conn), 12), "%d", "UInt8")
        f.write("</Cells>\n<CellData>\n")
        _array(f, "part", part, "%d", "Int32")
        _array(f, "near", near, "%d", "Int32")
        f.write("</CellData>\n<PointData>\n")
        for name, data in fields.items():
            _array(f, name, data, "%.6e")
        f.write("</PointData>\n</Piece>\n</UnstructuredGrid>\n</VTKFile>\n")
    return path


# ------------------------------------------------------------------------- checks
def _bolt_check(conn: ColumnOnBeam, res: FemResult, m: CBFemModel, side: str,
                ed: Edition, combo: str, method: Method) -> CheckResult | None:
    """The bolt of one plate with the largest tension (prying included) with its shear:
    F'nt A_b of §J3.7. It governs with the analytic checks (the larger of the two
    decides)."""
    ks = [k for k, b in enumerate(m.bolts) if b.side == side and k < len(res.bolt_tension)]
    if not ks:
        return None
    i = max(ks, key=lambda k: (res.bolt_tension[k], res.bolt_shear[k]))
    bolt = conn.bolts.bolt  # type: ignore[union-attr]
    clause = f"{ed.aisc} J3.6, J3.7; FEM"
    c = _calc(method, combo)
    ab = c.step("A_b", r"\pi d_b^2/4", math.pi * bolt.diameter ** 2 / 4, Kind.AREA, clause)
    T = c.step("T", r"\text{FEM: tracción del perno (con palanca)}", res.bolt_tension[i],
               Kind.FORCE, "FEM")
    V = c.step("V", r"\text{FEM: cortante del perno}", res.bolt_shear[i], Kind.FORCE, "FEM")
    fnt, fnv = BOLTS[bolt.grade].Fnt, bolt.Fnv
    frv = c.step("f_{rv}", "V/A_b", V / ab, Kind.STRESS, clause)
    phi = ed.steel_tension.phi if method is Method.LRFD else 1.0
    omega = 1.0 if method is Method.LRFD else ed.steel_tension.omega
    f_prime = 1.3 * fnt - (fnt / (phi * fnv) if method is Method.LRFD
                           else omega * fnt / fnv) * frv
    f_prime = c.step("F'_{nt}", r"1.3F_{nt}-\frac{F_{nt}}{\phi F_{nv}}f_{rv}\le F_{nt}",
                     min(max(f_prime, 0.0), fnt), Kind.STRESS, clause,
                     F_nt=(fnt, Kind.STRESS), F_nv=(fnv, Kind.STRESS))
    rn = c.step("R_n", r"F'_{nt} A_b", f_prime * ab, Kind.FORCE, clause)
    cap = c.available(rn, ed.steel_tension, Kind.FORCE, clause, "R_n")
    id_ = f"{P}.fem_bolt_tension" if side == "top" else f"{P}.lower.fem_bolt_tension"
    r = c.result(id_, clause, T, cap, Kind.FORCE)
    return r.model_copy(update={"text_id": f"check.{P}.fem_bolt_tension"})


def _bolt_shear_check(conn: ColumnOnBeam, res: FemResult, m: CBFemModel, side: str,
                      ed: Edition, combo: str, method: Method) -> CheckResult | None:
    values = [res.bolt_shear[k] for k, b in enumerate(m.bolts)
              if b.side == side and k < len(res.bolt_shear)]
    if not values:
        return None
    bolt = conn.bolts.bolt  # type: ignore[union-attr]
    clause = f"{ed.aisc} J3.7; FEM"
    c = _calc(method, combo)
    V = c.step("V", r"\text{FEM: cortante del perno más exigido}", max(values),
               Kind.FORCE, "FEM")
    ab = c.step("A_b", r"\pi d_b^2/4", math.pi * bolt.diameter ** 2 / 4, Kind.AREA, clause)
    rn = c.step("R_n", r"F_{nv} A_b", bolt.Fnv * ab, Kind.FORCE, clause,
                F_nv=(bolt.Fnv, Kind.STRESS))
    cap = c.available(rn, ed.steel_tension, Kind.FORCE, clause, "R_n")
    id_ = f"{P}.fem_bolt_shear" if side == "top" else f"{P}.lower.fem_bolt_shear"
    r = c.result(id_, clause, V, cap, Kind.FORCE)
    return r.model_copy(update={"text_id": f"check.{P}.fem_bolt_shear"})


def _weld_check(w: Weld, res: FemResult, m: CBFemModel, ed: Edition, combo: str,
                method: Method) -> CheckResult:
    """The most loaded point of the column weld: its line force (one fillet on each
    welded face) with the directional strength (§J2.4). With a milled end the
    compression goes in bearing; otherwise the weld takes it too."""
    normal, shear = res.weld.get(w.side, (0.0, 0.0))
    if w.side == "plate":
        normal = max(normal, 0.0)
    elif not m.milled:
        normal = abs(normal)
    if abs(w.dihedral - 90.0) > 0.05:
        # skewed T-joint: two fillets per wall of a W (the mean throat) or one outside
        # an HSS (the smaller); the line force is that of the wall
        n = 2 if w.both_sides else 1
        r = fillet_weld_line(n * normal, n * shear, w.size, w.FEXX, n, ed, method, combo,
                             dihedral=w.dihedral)
    else:
        r = fillet_weld_line(normal, shear, w.size, w.FEXX, 1, ed, method, combo)
    if w.side == "plate":
        return r.model_copy(update={"id": f"{P}.fem_plate_weld",
                                    "text_id": f"check.{P}.fem_plate_weld"})
    id_ = f"{P}.fem_column_weld" if w.side == "top" else f"{P}.lower.fem_column_weld"
    return r.model_copy(update={"id": id_, "text_id": f"check.{P}.fem_column_weld"})


def fem_checks(conn: ColumnOnBeam, res: FemResult, m: CBFemModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    label = f"{combo} · FEM"
    sides = sorted({b.side for b in m.bolts}, key=lambda v: v != "top")
    out = [c for side in sides
           for c in (_bolt_check(conn, res, m, side, ed, label, method),
                     _bolt_shear_check(conn, res, m, side, ed, label, method))
           if c is not None]
    if m.welded:
        out += [_weld_check(w, res, m, ed, label, method) for w in m.welds]
    for key, part in (("beam", "beam"), ("column", "column"), ("plate", "plate"),
                      ("stiffeners", "stiffener")):
        if key in res.peeq:
            out.append(_strain(f"{P}.fem_{part}_strain", res.peeq[key], strain_limit, label))
    if not res.converged:
        c = _calc(method, label)
        c.step(r"\lambda", "fracción de la carga alcanzada", res.fraction)
        out.append(c.result(f"{P}.fem_converged", "FEM", 1.0, res.fraction,
                            Kind.DIMENSIONLESS))
    return out


# ------------------------------------------------------------------------- solve
@dataclass
class FemSide:
    """FEM of one combination (the name keeps the shape of the other connections)."""

    side: str
    combo: str
    results: FemResult
    model: CBFemModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def solve_combination(conn: ColumnOnBeam, combo, workdir: str | Path, *,
                      ed: Edition = CURRENT, ccx: str | None = None,
                      threads: int | None = None, reuse: bool = True, cancel=None,
                      progress=None, fast: bool = False, size: float | None = None,
                      strain_limit: float = STRAIN_LIMIT, started=None,
                      settings=None) -> list[FemSide]:
    """Solve one combination (``column_on_beam_project.Combination``) with CalculiX."""
    from openfemconex.i18n import tr
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    if size is None and settings is not None and getattr(settings, "size_fine", None):
        size = settings.size_fine

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if not combo.any_load():
        return []
    stage(tr("Generando la malla"))
    m = build_model(conn, size, fast)
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    stage(tr("Escribiendo el archivo de CalculiX (.inp)"))
    write_inp(inp, m, fem_loads(combo, conn))
    done = workdir / f"{stem}.json"
    if started is not None:
        started(combo.name, workdir / f"{stem}.sta")
    frd = inp.with_suffix(".frd")
    solved = done.exists() and frd.exists() and done.stat().st_mtime >= frd.stat().st_mtime
    if reuse and solved and previous == inp.read_text():
        stage(tr("Los datos no cambiaron: se reutiliza la solución anterior"))
        run = read_run(inp, 1)
    else:
        stage(tr("CalculiX resolviendo"))
        run = run_ccx(inp, steps=1, threads=threads, executable=ccx, cancel=cancel)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage(tr("Leyendo los resultados"))
    res = read_result(run.base, m, run, combo.method)
    done.write_text(json.dumps(res.to_dict(), indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd)
    return [FemSide("columna", combo.name, res, m,
                    fem_checks(conn, res, m, ed, combo.name, combo.method, strain_limit),
                    vtu)]


# ------------------------------------------------------------------------- the curve
CURVE_INCREMENT = 0.05
CURVE_MIN_INCREMENT = 2e-4
CURVE = "Curva momento-giro"
CURVE_AXES = ("y", "x")
"""Axes of the curves: y (the column moment M_y, across the beam span) and x."""


@dataclass
class CBCurve:
    """Moment-rotation curve of the joint from CalculiX: the top of the column turned
    about one beam axis with no other force (pure moment), the bolts with their linear
    law. Their rupture is marked where the most loaded one reaches F_nt A_b (nominal),
    not modelled. The rotation is that of the top of the column: the joint (plate, bolts,
    flange, beam twist or bending) plus the elastic bending of the column length of the
    model."""

    axis: str
    points: list[tuple[float, float]]
    """(rotation [rad], moment [N·mm]) from (0, 0), one per increment."""
    bolt_tensions: list[float]
    bolt_rupture: float
    """F_nt A_b of one bolt [N] (0 without bolts)."""
    Mp: float
    """Plastic moment of the column about the axis, F_y Z [N·mm]."""
    EI: float
    length: float
    """Column length of the model [mm]."""
    converged: bool
    vtu: Path | None = None

    @property
    def theta_bolt(self) -> float | None:
        if self.bolt_rupture <= 0:
            return None
        values, thetas = self.bolt_tensions, [t for t, _ in self.points]
        for (v0, t0), (v1, t1) in zip(zip(values, thetas), zip(values[1:], thetas[1:])):
            if v0 < self.bolt_rupture <= v1:
                return t0 + (t1 - t0) * (self.bolt_rupture - v0) / (v1 - v0)
        return None

    def moment_at(self, theta: float) -> float | None:
        for (t0, m0), (t1, m1) in zip(self.points, self.points[1:]):
            if t0 <= theta <= t1 and t1 > t0:
                return m0 + (m1 - m0) * (theta - t0) / (t1 - t0)
        return None

    @property
    def M_max(self) -> float:
        return max((abs(m) for _, m in self.points), default=0.0)

    @property
    def M_u(self) -> float:
        """Moment the joint reaches: at the rupture of the first bolt, or the largest."""
        if self.theta_bolt is not None:
            at = self.moment_at(self.theta_bolt)
            if at is not None:
                return abs(at)
        return self.M_max

    @property
    def limit(self) -> str:
        if self.theta_bolt is not None:
            return "rotura del primer perno a tracción"
        if self.converged:
            return "fin de la curva"
        if self.M_max >= 0.95 * self.Mp:
            return "momento plástico de la columna"
        return "el modelo no avanzó más"

    @property
    def K_i(self) -> float:
        """Initial stiffness of the joint alone, secant to a third of the plastic moment,
        with the elastic rotation of the column length of the model taken out
        [N·mm/rad]."""
        target = self.Mp / 3
        theta = None
        for (t0, m0), (t1, m1) in zip(self.points, self.points[1:]):
            if abs(m0) <= target <= abs(m1) and t1 > t0:
                theta = t0 + (t1 - t0) * (target - abs(m0)) / (abs(m1) - abs(m0))
                break
        if theta is None:
            t, mm = self.points[-1] if self.points else (0.0, 0.0)
            target, theta = abs(mm), t
        joint = theta - target * self.length / self.EI if self.EI > 0 else theta
        return target / joint if joint > 0 else math.inf

    @property
    def stiffness_ratio(self) -> float:
        """K_i over EI/L of the column over the model length."""
        return self.K_i * self.length / self.EI if self.EI > 0 else 0.0


def _bending(conn: ColumnOnBeam, axis: str) -> tuple[float, float]:
    """(M_p, EI) of the upper column about the beam axis ``axis`` [N·mm, N·mm²], from its
    rectangles (no fillets or corner radii) or its ring."""
    col = getattr(conn, "true_column", None) or conn.column
    if col.is_round:
        D, d = col.shape.d, col.shape.d - 2 * col.shape.t
        return col.Fy * (D ** 3 - d ** 3) / 6, E_STEEL * math.pi * (D ** 4 - d ** 4) / 64
    Z = I_ = 0.0
    for x0, x1, y0, y1 in _rects(col, 0.0):
        a0, a1, b = (x0, x1, y1 - y0) if axis == "y" else (y0, y1, x1 - x0)
        # ∫|a| b da and ∫a² b da over [a0, a1]
        Z += b * abs(a1 * abs(a1) - a0 * abs(a0)) / 2
        I_ += b * (a1 ** 3 - a0 ** 3) / 3
    return col.Fy * Z, E_STEEL * I_


def curve_target(m: CBFemModel, Mp: float, EI: float) -> float:
    """Turn of the top of the column: one and a half times the elastic rotation of the
    column at its plastic moment, plus 0.03 rad for the joint."""
    return 1.5 * Mp * abs(m.column_ends["top"][2]) / EI + 0.03


def wants_curve(data: dict) -> bool:
    """The curve is optional (``curve`` in the data), only with a CalculiX model."""
    return bool(data.get("curve"))


def curve_axes(data: dict) -> tuple[str, ...]:
    """Axes asked for: ``curve_axes`` "y", "x" or "xy" (y by default)."""
    axes = str(data.get("curve_axes") or "y")
    return tuple(a for a in CURVE_AXES if a in axes) or ("y",)


def moment_rotation(conn: ColumnOnBeam, workdir: str | Path, *, axis: str = "y",
                    ccx: str | None = None, threads: int | None = None,
                    reuse: bool = True, cancel=None, progress=None, fast: bool = False,
                    size: float | None = None, settings=None, started=None,
                    model: CBFemModel | None = None, turn: np.ndarray | None = None
                    ) -> CBCurve:
    """Solve the moment-rotation curve about ``axis`` (see CBCurve), with the mesh ``model``
    when it is given."""
    from openfemconex.results import read_dat_history
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    if size is None and settings is not None and getattr(settings, "size_fine", None):
        size = settings.size_fine
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = model or build_model(conn, size, fast)
    Mp, EI = _bending(conn, axis)
    dof = 2 if axis == "y" else 1
    name = f"{CURVE} {axis}"
    stem = file_stem(name)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    write_inp(inp, m, FemLoads(name), rotation=(dof, curve_target(m, Mp, EI)))
    if started is not None:
        started(name, workdir / f"{stem}.sta")
    frd, dat = inp.with_suffix(".frd"), inp.with_suffix(".dat")
    if reuse and previous == inp.read_text() and frd.exists() and dat.exists():
        stage("Los datos no cambiaron: se reutiliza la solución anterior")
        run = read_run(inp)
    else:
        stage("CalculiX resolviendo")
        run = run_ccx(inp, threads=threads, executable=ccx, cancel=cancel)
    stage("Leyendo los resultados")
    ends = read_dat_history(dat, "displacements/COLREF")
    forces = read_dat_history(dat, "forces/COLREF")
    bolts = read_dat_history(dat, "displacements/BOLTREF")
    rot = len(m.nodes) + 4 * len(m.bolts) + 2 * len(m.beam_x) + 2
    points, tensions = [(0.0, 0.0)], [0.0]
    for k, (_, rf) in enumerate(forces):
        u = ends[k][1] if k < len(ends) else {}
        theta = abs(float(u[rot][dof - 1])) if rot in u else 0.0
        moment = abs(float(rf[rot][dof - 1])) if rot in rf else 0.0
        points.append((theta, moment))
        ts, _ = bolt_forces(bolts[k][1], m, Method.LRFD) if k < len(bolts) else ([], [])
        tensions.append(max(ts, default=0.0))
    rupture = 0.0
    if conn.bolts is not None and m.bolts:
        b = conn.bolts.bolt
        rupture = BOLTS[b.grade].Fnt * math.pi * b.diameter ** 2 / 4
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd, turn)
    return CBCurve(axis, points, tensions, rupture, Mp, EI,
                   abs(m.column_ends["top"][2]), run.converged, vtu)


def curve_figure(curve: CBCurve, path: str | Path, units=None,
                 size: tuple[float, float] = (6.4, 4.2)) -> Path:
    """PNG of the curve with the plastic moment of the column and the rupture of the
    first bolt."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from openconex.report.builder import fmt
    from openconex.units import UnitSystem

    from openfemconex.i18n import tr

    units = units or UnitSystem()
    value, unit = fmt(1e6, Kind.MOMENT, units, 6).split(maxsplit=1)
    k = float(value) / 1e6
    th = [1000 * t for t, _ in curve.points]
    ms = [k * mm for _, mm in curve.points]
    fig, ax = plt.subplots(figsize=size, dpi=150)
    try:
        ax.plot(th, ms, color="#1f5fa8", lw=2, marker="o", ms=2.5, label="CalculiX")
        ax.axhline(k * curve.Mp, color="#2e9e4f", lw=1.2, ls="--",
                   label=tr("momento plástico de la columna M_p"))
        if curve.theta_bolt is not None:
            ax.axvline(1000 * curve.theta_bolt, color="#d03040", lw=1,
                       label=tr("rotura del primer perno {t} rad",
                                t=f"{curve.theta_bolt:.4f}"))
        ax.set_xlabel(tr("Giro de la cabeza de la columna [mrad]"))
        ax.set_ylabel(tr("Momento [{unit}]", unit=unit))
        ax.set_xlim(left=0)
        ax.set_ylim(bottom=0, top=max(ms + [k * curve.Mp]) * 1.15)
        ax.grid(True, color="#dddddd", lw=0.6)
        ax.legend(fontsize=7, loc="lower right")
        fig.tight_layout()
        fig.savefig(path)
    finally:
        plt.close(fig)
    return Path(path)


def curve_blocks(curve: CBCurve, units, figure: str = "") -> list:
    """Report blocks of one curve: what limits it, M_u against M_p and the stiffness."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    M = Kind.MOMENT
    k_i = (fmt(curve.K_i, M, units) + " / rad" if math.isfinite(curve.K_i)
           else "rígida (giro de la junta despreciable)")
    rows = [["Momento máximo de la curva", fmt(curve.M_max, M, units)],
            [tr("Momento alcanzado M_u ({limit})", limit=tr(curve.limit)),
             fmt(curve.M_u, M, units)],
            ["Momento plástico de la columna M_p = F_y Z", fmt(curve.Mp, M, units)],
            ["M_u / M_p", f"{curve.M_u / curve.Mp:.2f}" if curve.Mp > 0 else "—"],
            ["Giro con la rotura del primer perno (F_nt A_b)",
             f"{curve.theta_bolt:.4f} rad" if curve.theta_bolt is not None
             else "no se alcanza"],
            ["Rigidez inicial de la junta K_i (secante a M_p/3, sin la columna)", k_i],
            ["K_i · L / EI (L de columna del modelo)",
             f"{curve.stiffness_ratio:.2f}" if math.isfinite(curve.K_i) else "—"]]
    title = f"{tr(CURVE)} (M_{curve.axis})"
    out = [("h2", title),
           ("p", tr("Giro de la cabeza de la columna alrededor del eje {axis} de la viga "
                    "bajo momento puro, sin factores (el comportamiento de la junta, no su "
                    "resistencia de diseño). K_i descuenta la flexión elástica del tramo de "
                    "columna del modelo; la rotura del primer perno se marca cuando su "
                    "tracción llega a F_nt A_b. Da el resorte de giro del apoyo para el "
                    "modelo de la estructura.", axis=curve.axis), "note"),
           ("table", ["Resultado", "Valor"], rows, {1})]
    if not curve.converged:
        out.append(("p", "La curva se detuvo antes del giro previsto: el último punto es el "
                         "último incremento resuelto.", "ng"))
    if figure:
        out.append(("figs", title, [(title, figure)], False))
    return out
