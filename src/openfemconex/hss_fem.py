# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the splice of round, rectangular or square HSS.

The model follows the load path of the analytic design
(:mod:`openconex.connections.splice.hss`), with nothing but the joint in it. It covers
the configurations with plates between the tubes (:data:`FEM_CONFIGURATIONS`):

* the **tubes**: the walls of tube A and tube B, one hexahedron (C3D8I) through the
  wall, one tube depth long on each side of the joint. Rectangular tubes are meshed on
  a tensor grid (sharp corners); round tubes on a polar grid. Past a quarter of a depth
  beyond the plates the tubes stay elastic: the model is about the joint, not about the
  member away from it;
* the **plates**: the two end plates of a flange splice (R-1, C-1, C-2), one
  hexahedron through each, pressed against each other by node-to-surface contact
  (linear penalty, no friction: compression goes by contact, as in the analytic design);
  or the butt plate (P-1) between the tubes;
* the **welds** of the tubes to the plates: the end of each tube is tied to its plate
  node by node with stiff springs (the fillet all around the tube, plus the bearing of a
  finished end); the force of each spring gives the line force of the weld;
* the **bolts** (flanges): each bolt joins the steel of the two plates under the head and under the
  nut, around its real holes (:mod:`.holes`), by a linear spring along the bolt,
  E A_b / grip (snug tight, as in the strength models of AISC Manual Part 9: the bolt
  tension includes prying) and two springs across it (the first stiffness of the Part 7
  law of a bolt in shear);
* the far end of tube A is fixed; the far end of tube B is a rigid section loaded at
  the axis with the forces of the combination, with the end moments that give M_y and
  M_z at the joint (N, V, T and M are the forces at the joint, as in the analytic
  design).

Axes as in :mod:`hss_scene`: x along the member (the joint at x = 0, tube A at x < 0),
y along the width B and z along the depth H. Units: N, mm.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.splice.hss import HSSSplice, bolt_positions, stiffener_layout
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import BOLTS
from openconex.core.model import HSSKind, HSSShape
from openconex.units import Kind

from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line
from openfemconex.holes import EDGE, Hole, follow, hole_diameter, live_pairs, open_holes, reindex
from openfemconex.model import E_STEEL, Steel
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

__all__ = ["FEM_CONFIGURATIONS", "FemLoads", "FemResult", "FemSide", "HSSFemModel",
           "build_model", "fem_checks", "fem_loads", "solve_combination", "write_inp",
           "write_vtu"]

FEM_CONFIGURATIONS = ("round_flange", "flange_two_sides", "flange_four_sides", "butt_plate",
                      "side_plates")
"""Configurations with a CalculiX model; the direct groove weld (W-1) and the through
plate (K-1) are analytic only."""
EPS = 1e-3
TUBE_A, TUBE_B, PLATE_A, PLATE_B, RIBS = 1, 2, 3, 4, 5
"""Part numbers (cell data ``part`` of the .vtu); the butt plate is ``PLATE_A``."""
PART_NAMES = {TUBE_A: "tubo A", TUBE_B: "tubo B", PLATE_A: "placa A", PLATE_B: "placa B",
              RIBS: "atiezadores"}
CONTACT_STIFFNESS = 1 / 20
"""Penalty slope of the contact, times E per mm (as in the truss support)."""
TIE_STIFFNESS = 20.0
PRYING_GOVERNS = True
"""Whether the FEM bolt tension (elastic prying) is a check or only information."""
"""Stiffness of the springs of a weld, in each direction, times E·h."""
HOLE_REACH = 1.5
"""Reach of the patch of a hole over its radius: to the corners of its square, which in the polar
grid of a round flange are a little farther than √2."""
REACH = 1.0
"""Tube modelled beyond each plate, in tube depths."""
NEAR = 0.25
"""The tubes stay elastic past this many depths beyond the plates."""


@dataclass
class Bolt:
    y: float
    z: float
    a: np.ndarray
    """Nodes under the head in plate A (or in the side plate)."""
    b: np.ndarray
    """Nodes under the head in plate B (or in the wall of the tube)."""
    k_axial: float
    """E A_b / grip [N/mm]."""
    r_ult: float
    """Nominal strength of the bolt in shear [N]: its shear plane or bearing."""
    x: float = 0.0
    axis: int = 0
    """Axis of the bolt (0: x, a flange; 1: y and 2: z, a side plate)."""
    sign: float = 1.0
    """Tension is ``sign`` times the displacement of the ``b`` hole minus that of the
    ``a`` hole along the axis, times ``k_axial``."""


@dataclass
class Weld:
    """The weld of one tube to its plate: node pairs (tube, plate) tied by stiff springs,
    grouped by station along the perimeter."""

    side: str
    """``a`` or ``b``."""
    pairs: list[tuple[int, int]]
    stations: list[list[int]]
    """Indices into ``pairs`` of each station."""
    lengths: list[float]
    """Tributary length of each station along the outer perimeter [mm]."""
    sign: float
    """+1 when the plate is on the +x side of the tube end (tube A), −1 otherwise."""
    size: float
    FEXX: float
    faces: list[int] = field(default_factory=list)
    """Face of each station (0-3: +y, +z, −y, −z; quadrants of a round tube)."""
    position: list[float] = field(default_factory=list)
    """Coordinate of each station along its face [mm] (arc length on a round tube)."""


@dataclass
class RibWeld:
    """The weld of one stiffener to the plate: (stiffener, plate) node pairs tied by
    stiff springs along its height."""

    side: str
    pairs: list[tuple[int, int]]
    length: float
    """Weld length on the plate (the stiffener height h_st) [mm]."""
    sign: float
    """+1 when the plate is on the +x side of the stiffener (tube A), −1 otherwise."""
    size: float
    """Fillet on each side (0: CJP)."""
    FEXX: float


@dataclass
class HSSFemModel:
    """Mesh, sets and data of the CalculiX model of one HSS splice."""

    nodes: np.ndarray
    tube_a: np.ndarray
    """Connectivity (one-based node ids) of the hexahedra of tube A."""
    tube_b: np.ndarray
    plate_a: np.ndarray
    plate_b: np.ndarray
    """Empty for a butt plate."""
    elastic: np.ndarray
    """Mask over ``tubes``: the cells kept elastic."""
    bolts: list[Bolt]
    welds: list[Weld]
    contact: list[tuple[int, int]]
    """(plate A, plate B) node pairs on the faying surface (to measure its opening)."""
    surfaces: dict
    fixed_end: np.ndarray
    loaded_end: np.ndarray
    ends: tuple[float, float]
    """x of the fixed and of the loaded end [mm]."""
    size: float
    steel_a: Steel
    steel_b: Steel
    plate_steel: Steel
    pretension: float = 0.0
    """Bolt pretension T_b [N] applied in a first step (0: snug tight)."""
    ribs: np.ndarray = field(default_factory=lambda: np.zeros((0, 8), dtype=int))
    """Connectivity of the hexahedra of the stiffeners (one through their thickness)."""
    rib_ties: list[tuple[int, int]] = field(default_factory=list)
    """(stiffener, tube or plate) node pairs: the welds of the stiffeners."""
    rib_welds: list[RibWeld] = field(default_factory=list)
    rib_steel: Steel | None = None
    pairs: list[tuple[str, str]] = field(default_factory=lambda: [("PBBACK", "PAFRONT")])
    """(slave, master) surfaces of each contact pair."""

    @property
    def steps(self) -> int:
        return 2 if self.pretension > 0 and self.bolts else 1

    @property
    def tubes(self) -> np.ndarray:
        return np.vstack([self.tube_a, self.tube_b])

    @property
    def ties(self) -> list[tuple[int, int]]:
        return [p for w in self.welds for p in w.pairs] + self.rib_ties


class _PolarGrid(_Grid):
    """A tensor grid in (x, ρ, θ) mapped to (x, ρ cos θ, ρ sin θ): nodes at θ = 2π fall
    on those at θ = 0 and are shared."""

    def node(self, x: float, r: float, th: float) -> int:  # type: ignore[override]
        return super().node(x, r * math.cos(th), r * math.sin(th))


def _ids(grid: _Grid) -> np.ndarray:
    return np.array(sorted(grid.ids.values()), dtype=int)


def _cells(grid: _Grid) -> np.ndarray:
    return np.array(grid.cells, dtype=int).reshape(-1, 8)


def _tube_steel(t: HSSShape) -> Steel:
    g = t.material
    return Steel(Fy=g.Fy, Fu=g.Fu)


_hole = hole_diameter


def _bolt_r_ult(s: HSSSplice) -> float:
    """Nominal shear strength of one bolt: one shear plane or bearing on the thinner
    plate (§J3.7, §J3.11, deformation at the hole considered)."""
    f = s.flange
    assert f is not None
    bolt = f.bolt
    d = bolt.diameter
    shear = bolt.Fnv * math.pi * d * d / 4
    t = min(f.plate_a.thickness, f.plate_b.thickness)
    bearing = 2.4 * d * t * min(f.plate_a.Fu, f.plate_b.Fu)
    return min(shear, bearing)


def bolt_pretension(s: HSSSplice) -> float:
    """T_b of Table J3.1 for the flange bolts [N] (0 without bolts)."""
    if s.flange is None:
        return 0.0
    from openconex.connections.splice.angle import _pretension
    try:
        return _pretension(s.flange.bolt)
    except ValueError:
        return 0.0


def build_model(s: HSSSplice, size: float | None = None, fast: bool = False,
                pretension: bool = False) -> HSSFemModel:
    """Hexahedra of the tubes and plates on one set of grid lines (so that the welded
    faces share coordinates), the bolts, the welds and the two ends."""
    if s.kind.value not in FEM_CONFIGURATIONS:
        raise ValueError(f"sin modelo CalculiX para la configuración {s.kind.value}")
    if s.kind.value == "side_plates":
        return _side_model(s, size, fast)
    a, b = s.tube_a, s.tube_b
    rnd = a.kind is HSSKind.ROUND
    flange = s.kind.flange
    if flange:
        f = s.flange
        assert f is not None
        d = f.bolt.diameter
        ta, tb = f.plate_a.thickness, f.plate_b.thickness
        width, depth = f.width, (f.width if rnd else f.depth)
        x_plates = (-ta, 0.0, tb)
        bolts_yz = bolt_positions(s)
    else:
        p = s.butt
        assert p is not None
        d = 0.0
        tp = p.plate.thickness
        width, depth = p.width, (p.width if rnd else p.depth)
        x_plates = (-tp / 2, tp / 2)
        bolts_yz = []
    big = max(a.d, a.bf, b.d, b.bf)
    # about a twelfth of the tube depth (four to six elements along a wall of the
    # usual sizes), never below half a bolt diameter: the hole patches need nodes
    h = size or max(min(0.08 * big, 25.0), 6.0, 0.5 * hole_diameter(d))
    if fast:
        h *= 1.6
    r = _hole(d) / 2 if d else 0.0
    reach = REACH * big
    xa, xb = x_plates[0], x_plates[-1]
    xs_a = sorted({xa - v for v in _graded(0.0, reach, min(h, 0.5 * big),
                                           largest=max(big / 3, 2 * h))} | {xa})
    xs_b = sorted({xb + v for v in _graded(0.0, reach, min(h, 0.5 * big),
                                           largest=max(big / 3, 2 * h))} | {xb})
    nodes: list = []
    joint = s.flange if flange else s.butt
    stiff = getattr(joint, "stiffeners", None)
    ribs = stiffener_layout(s) if stiff is not None else []
    ts = stiff.thickness if stiff is not None else 0.0
    if rnd:
        Ra, Rb = a.d / 2, b.d / 2
        r0 = 0.5 * min(Ra - a.t, Rb - b.t)
        rho_b = math.hypot(*bolts_yz[0]) if bolts_yz else 0.0
        rkeys = [Ra - a.t, Ra, Rb - b.t, Rb, r0, width / 2]
        if bolts_yz:
            rkeys += [rho_b - r, rho_b, rho_b + r]
        rib_dth = {}
        for rb in ribs:
            R = (a if rb.side == "a" else b).d / 2
            rkeys.append(R + rb.height)
            rib_dth[id(rb)] = ts / (2 * (R + rb.height / 2))
        rs = _lines(rkeys, r0, width / 2, h)
        n_th = max(24, math.ceil(2 * math.pi * max(Ra, rho_b) / h))
        th_keys = [2 * math.pi * i / n_th for i in range(n_th + 1)]
        for y, z in bolts_yz:
            th = math.atan2(z, y) % (2 * math.pi)
            dth = r / rho_b
            th_keys += [th - dth, th, th + dth]
        for rb in ribs:
            th = math.atan2(rb.z, rb.y) % (2 * math.pi)
            th_keys += [th - rib_dth[id(rb)], th + rib_dth[id(rb)]]
        ths = _lines([t % (2 * math.pi) for t in th_keys], 0.0, 2 * math.pi,
                     2 * math.pi / n_th)

        def grid() -> _Grid:
            return _PolarGrid(nodes, len(nodes) + 1)

        def ring(t: HSSShape):
            R = t.d / 2
            return lambda cx, cr, ct: R - t.t <= cr <= R

        def disc(cx, cr, ct) -> bool:
            return True

        Y, Z = rs, ths
    else:
        ykeys = [0.0, width / 2, -width / 2]
        zkeys = [0.0, depth / 2, -depth / 2]
        for t in (a, b):
            ykeys += [t.bf / 2, -t.bf / 2, t.bf / 2 - t.t, -t.bf / 2 + t.t]
            zkeys += [t.d / 2, -t.d / 2, t.d / 2 - t.t, -t.d / 2 + t.t]
        for y, z in bolts_yz:
            ykeys += [y - r, y, y + r]
            zkeys += [z - r, z, z + r]
        for rb in ribs:
            if abs(rb.uz) > 0.5:  # on a ±z face: thickness along y
                ykeys += [rb.y - ts / 2, rb.y + ts / 2]
                zkeys.append(rb.z + rb.uz * rb.height)
            else:
                zkeys += [rb.z - ts / 2, rb.z + ts / 2]
                ykeys.append(rb.y + rb.uy * rb.height)
        Y = _lines(ykeys, -width / 2, width / 2, h)
        Z = _lines(zkeys, -depth / 2, depth / 2, h)

        def grid() -> _Grid:
            return _Grid(nodes, len(nodes) + 1)

        def ring(t: HSSShape):
            B2, H2 = t.bf / 2, t.d / 2
            return lambda cx, cy, cz: (abs(cy) <= B2 and abs(cz) <= H2
                                       and (abs(cy) >= B2 - t.t or abs(cz) >= H2 - t.t))

        def disc(cx, cy, cz) -> bool:
            return True

    def inside(t: HSSShape, values: list[float], axis: str) -> list[float]:
        if rnd:
            return values
        lim = (t.bf if axis == "y" else t.d) / 2
        return [v for v in values if abs(v) <= lim + EPS]

    ga, gb = grid(), grid()
    ga.fill(xs_a, inside(a, Y, "y"), inside(a, Z, "z"), ring(a))
    gb.fill(xs_b, inside(b, Y, "y"), inside(b, Z, "z"), ring(b))
    gpa, gpb = grid(), grid()
    if flange:
        gpa.fill([x_plates[0], x_plates[1]], Y, Z, disc)
        gpb.fill([x_plates[1], x_plates[2]], Y, Z, disc)
    else:
        gpa.fill([x_plates[0], x_plates[1]], Y, Z, disc)
    rib_grids = []
    for rb in ribs:
        tube = a if rb.side == "a" else b
        face = xa if rb.side == "a" else xb
        sgn = -1.0 if rb.side == "a" else 1.0
        g = grid()

        def keep(cx, c1, c2, rb=rb, tube=tube, face=face, sgn=sgn) -> bool:
            dx = sgn * (cx - face)
            if rnd:
                sv = c1 - tube.d / 2
                th = math.atan2(rb.z, rb.y)
                lat_ok = abs((c2 - th + math.pi) % (2 * math.pi) - math.pi) < rib_dth[id(rb)]
            else:
                dy, dz = c1 - rb.y, c2 - rb.z
                sv = dy * rb.uy + dz * rb.uz
                lat_ok = abs(-dy * rb.uz + dz * rb.uy) < ts / 2
            return (lat_ok and 0.0 < sv < rb.height
                    and 0.0 < dx < rb.length * (1.0 - sv / rb.height) + 0.5 * h)

        g.fill(xs_a if rb.side == "a" else xs_b, Y, Z, keep)
        rib_grids.append((rb, g))
    coords = np.array(nodes, dtype=float)
    ida, idb, idpa = _ids(ga), _ids(gb), _ids(gpa)
    idpb = _ids(gpb) if gpb.ids else np.array([], dtype=int)

    def at(ids: np.ndarray, x: float) -> dict:
        sel = ids[np.abs(coords[ids - 1, 0] - x) < EPS]
        return {tuple(np.round(coords[i - 1], 3)): int(i) for i in sel}

    # ------------------------------------------------------------- welds
    def weld(side: str, tube_ids, plate_ids, x: float, t: HSSShape, size: float,
             fexx: float, sign: float) -> Weld:
        plate_at = at(plate_ids, x)
        pairs = []
        for key, i in at(tube_ids, x).items():
            j = plate_at.get(key)
            if j is not None:
                pairs.append((i, j))
        # stations: the outer nodes, in perimeter order; each pair to the nearest one
        def angle(i: int) -> float:
            y, z = coords[i - 1, 1], coords[i - 1, 2]
            return math.atan2(z, y)

        def outer(i: int) -> bool:
            y, z = coords[i - 1, 1], coords[i - 1, 2]
            if rnd:
                return abs(math.hypot(y, z) - t.d / 2) < 1e-2
            return abs(abs(y) - t.bf / 2) < EPS or abs(abs(z) - t.d / 2) < EPS

        outs = sorted((k for k, (i, _) in enumerate(pairs) if outer(i)),
                      key=lambda k: angle(pairs[k][0]))
        stations: list[list[int]] = [[k] for k in outs]
        ang = np.array([angle(pairs[k][0]) for k in outs])
        for k, (i, _) in enumerate(pairs):
            if outer(i):
                continue
            diff = np.abs((ang - angle(i) + math.pi) % (2 * math.pi) - math.pi)
            stations[int(np.argmin(diff))].append(k)
        pts = [coords[pairs[k][0] - 1, 1:] for k in outs]
        n = len(pts)
        lengths = [0.5 * (float(np.linalg.norm(pts[k] - pts[k - 1]))
                          + float(np.linalg.norm(pts[(k + 1) % n] - pts[k])))
                   for k in range(n)]
        faces, position = [], []
        for p_ in pts:
            y, z = float(p_[0]), float(p_[1])
            u, v = (y, z) if rnd else (y / t.bf, z / t.d)
            face = (0 if u > 0 else 2) if abs(u) >= abs(v) else (1 if v > 0 else 3)
            faces.append(face)
            if rnd:
                position.append(t.d / 2 * ((math.atan2(z, y) - face * math.pi / 2 + math.pi)
                                           % (2 * math.pi) - math.pi))
            else:
                position.append(z if face in (0, 2) else y)
        return Weld(side, pairs, stations, lengths, sign, size, fexx, faces, position)

    if flange:
        f = s.flange
        welds = [weld("a", ida, idpa, xa, a, f.weld_a.size, f.weld_a.FEXX, 1.0),
                 weld("b", idb, idpb, xb, b, f.weld_b.size, f.weld_b.FEXX, -1.0)]
    else:
        p = s.butt
        welds = [weld("a", ida, idpa, xa, a, p.weld_a.size, p.weld_a.FEXX, 1.0),
                 weld("b", idb, idpa, xb, b, p.weld_b.size, p.weld_b.FEXX, -1.0)]

    # ------------------------------------------------------------- stiffeners
    rib_cells: list[np.ndarray] = []
    rib_ties: list[tuple[int, int]] = []
    rib_welds: list[RibWeld] = []
    for rb, g in rib_grids:
        if not g.cells:
            continue
        rib_cells.append(_cells(g))
        tube_ids = (ga if rb.side == "a" else gb).ids
        face = xa if rb.side == "a" else xb
        plate = gpa if (rb.side == "a" or not flange) else gpb
        to_plate = []
        for key, i in g.ids.items():
            j = tube_ids.get(key)
            if j is not None:
                rib_ties.append((i, j))
            if abs(key[0] - face) < EPS:
                k = plate.ids.get(key)
                if k is not None:
                    rib_ties.append((i, k))
                    to_plate.append((i, k))
        rib_welds.append(RibWeld(rb.side, to_plate, rb.height,
                                 1.0 if rb.side == "a" else -1.0, stiff.plate_weld,
                                 stiff.FEXX))

    # ------------------------------------------------------------- contact and bolts
    contact: list[tuple[int, int]] = []
    bolts: list[Bolt] = []
    pa_cells, pb_cells = _cells(gpa), _cells(gpb)
    surfaces: dict = {}
    if flange:
        f = s.flange
        pb_at = at(idpb, 0.0)
        for key, i in at(idpa, 0.0).items():
            j = pb_at.get(key)
            if j is not None:
                contact.append((i, j))
        grip = ta + tb
        area = math.pi * d * d / 4
        r_ult = _bolt_r_ult(s)

        def hole(ids: np.ndarray, y: float, z: float) -> np.ndarray:
            c = coords[ids - 1]
            return ids[np.hypot(c[:, 1] - y, c[:, 2] - z) <= HOLE_REACH * r]

        for y, z in bolts_yz:
            ha, hb = hole(idpa, y, z), hole(idpb, y, z)
            if not len(ha) or not len(hb):
                raise RuntimeError(f"agujero sin nodos en y = {y:.0f}, z = {z:.0f} mm")
            bolts.append(Bolt(y, z, ha, hb, E_STEEL * area / grip, r_ult))

        # faces of the C3D8 of _Grid: 4 on x = x1 (nodes 2, 3, 7, 6), 6 on x = x0
        def faces(c: np.ndarray, x: float, node: int) -> np.ndarray:
            return np.nonzero(np.abs(coords[c[:, node] - 1, 0] - x) < EPS)[0]

        surfaces = {"PAFRONT": ("PLATEA", faces(pa_cells, 0.0, 1), 4),
                    "PBBACK": ("PLATEB", faces(pb_cells, 0.0, 0), 6)}

    # ------------------------------------------------------------- ends
    x0, x1 = xa - reach, xb + reach
    fixed = ida[np.abs(coords[ida - 1, 0] - x0) < EPS]
    loaded = idb[np.abs(coords[idb - 1, 0] - x1) < EPS]
    ca, cb = _cells(ga), _cells(gb)
    tubes = np.vstack([ca, cb])
    cx = coords[tubes - 1, 0].mean(axis=1)
    margin = NEAR * big
    elastic = (cx < xa - margin) | (cx > xb + margin)
    steel = (s.flange.plate_a if flange else s.butt.plate)  # type: ignore[union-attr]
    rib_steel = (Steel(Fy=stiff.Fy, Fu=max(steel.Fu, 1.1 * stiff.Fy)) if stiff is not None
                 else None)
    m = HSSFemModel(coords, ca, cb, pa_cells, pb_cells, elastic, bolts, welds, contact,
                       surfaces, fixed, loaded, (x0, x1), h, _tube_steel(a), _tube_steel(b),
                       Steel(Fy=steel.Fy, Fu=steel.Fu),
                    bolt_pretension(s) if pretension and flange else 0.0,
                    np.vstack(rib_cells) if rib_cells else np.zeros((0, 8), dtype=int),
                    rib_ties, rib_welds, rib_steel)
    return _cut_holes(m, d, _hole(d)) if bolts else m


# ------------------------------------------------------------------------- side plates
def _side_r_ult(s: HSSSplice, pl, wall: float, filler: float) -> float:
    """Nominal strength of one side-plate bolt at one face: its shear plane (or the
    blind bolt's, from the manufacturer) or bearing on the plate or the tube wall."""
    sp = s.side
    assert sp is not None
    d = sp.bolt.diameter
    shear = (sp.blind.shear if sp.blind is not None
             else sp.bolt.Fnv * math.pi * d * d / 4)
    tube_fu = min(s.tube_a.material.Fu, s.tube_b.material.Fu)
    bearing = 2.4 * d * min(pl.plate.thickness * pl.plate.Fu, wall * tube_fu)
    return min(shear, bearing)


def _side_model(s: HSSSplice, size: float | None, fast: bool) -> HSSFemModel:
    """S-1: the two tubes end to end (``gap`` apart), a splice plate on each face of
    the pairs ±z and/or ±y lapping both, a filler merged with the plate where a tube is
    smaller, and one connector per bolt and face between the hole of the plate and the
    hole of the wall: a spring along the bolt (E A_b / grip) and two across it (the
    bolt law, as in the flanges). A through bolt is two such connectors, one per face
    (one shear plane each, as in the analytic design). The plates bear on the walls by
    node-to-surface contact; with finished ends and no gap the tube ends bear on each
    other too."""
    from openconex.connections.splice.hss import _side_hole, side_bolt_positions, side_filler

    sp = s.side
    assert sp is not None
    a, b = s.tube_a, s.tube_b
    pairs = [(p, pl) for p, pl in (("z", sp.plates_z), ("y", sp.plates_y)) if pl is not None]
    B, H = max(a.bf, b.bf), max(a.d, b.d)
    d = sp.bolt.diameter
    r = _side_hole(s) / 2
    big = max(B, H)
    h = size or max(min(0.08 * big, 25.0), 6.0, 0.5 * hole_diameter(d))
    if fast:
        h *= 1.6
    reach = REACH * big
    g2 = sp.gap / 2
    extent = {p: g2 + pl.length / 2 for p, pl in pairs}
    Xp = max(extent.values())
    tp = {p: pl.plate.thickness for p, pl in pairs}
    xkeys = [-g2, g2, *[sg * e for e in extent.values() for sg in (1, -1)]]
    ykeys, zkeys = [0.0], [0.0]
    for t in (a, b):
        ykeys += [t.bf / 2, -t.bf / 2, t.bf / 2 - t.t, -t.bf / 2 + t.t]
        zkeys += [t.d / 2, -t.d / 2, t.d / 2 - t.t, -t.d / 2 + t.t]
    bolts_xu = {p: side_bolt_positions(s, p) for p, _ in pairs}
    for p, pl in pairs:
        across, normal = (ykeys, zkeys) if p == "z" else (zkeys, ykeys)
        across += [pl.width / 2, -pl.width / 2]
        out = (H if p == "z" else B) / 2 + tp[p]
        normal += [out, -out]
        for x, u in bolts_xu[p]:
            xkeys += [sg * v for v in (x - r, x, x + r) for sg in (1, -1)]
            across += [u - r, u, u + r]
    X = _lines(xkeys, -Xp, Xp, h)
    lo_y = min(ykeys)
    lo_z = min(zkeys)
    Y = _lines(ykeys, lo_y, -lo_y, h)
    Z = _lines(zkeys, lo_z, -lo_z, h)
    grade = dict(largest=max(big / 3, 2 * h))
    beyond = _graded(0.0, reach, min(h, 0.5 * big), **grade)
    xs_a = sorted({-Xp - v for v in beyond} | {x for x in X if x <= -g2 + EPS})
    xs_b = sorted({Xp + v for v in beyond} | {x for x in X if x >= g2 - EPS})
    nodes: list = []

    def grid() -> _Grid:
        return _Grid(nodes, len(nodes) + 1)

    def ring(t: HSSShape):
        B2, H2 = t.bf / 2, t.d / 2
        return lambda cx, cy, cz: (abs(cy) <= B2 and abs(cz) <= H2
                                   and (abs(cy) >= B2 - t.t or abs(cz) >= H2 - t.t))

    def inside(t: HSSShape, values: list[float], axis: str) -> list[float]:
        lim = (t.bf if axis == "y" else t.d) / 2
        return [v for v in values if abs(v) <= lim + EPS]

    ga, gb = grid(), grid()
    ga.fill(xs_a, inside(a, Y, "y"), inside(a, Z, "z"), ring(a))
    gb.fill(xs_b, inside(b, Y, "y"), inside(b, Z, "z"), ring(b))
    plates = []  # (pair, sign, pl, grid)
    for p, pl in pairs:
        outer = (H if p == "z" else B) / 2
        fill = {side: side_filler(s, p, side) for side in ("a", "b")}
        for sg in (1.0, -1.0):
            g = grid()

            def keep(cx, cy, cz, p=p, pl=pl, sg=sg, outer=outer, fill=fill) -> bool:
                n_, u_ = (cz, cy) if p == "z" else (cy, cz)
                if abs(u_) > pl.width / 2 or abs(cx) > extent[p]:
                    return False
                v = sg * n_
                if outer <= v <= outer + tp[p]:
                    return True
                if abs(cx) < g2:
                    return False
                f_ = fill["a" if cx < 0 else "b"]
                return f_ > EPS and outer - f_ <= v <= outer

            g.fill(X, Y, Z, keep)
            plates.append((p, sg, pl, g))
    coords = np.array(nodes, dtype=float)
    ida, idb = _ids(ga), _ids(gb)
    ca, cb = _cells(ga), _cells(gb)
    tubes = np.vstack([ca, cb])
    z_cells = [_cells(g) for p, _, _, g in plates if p == "z"]
    y_cells = [_cells(g) for p, _, _, g in plates if p == "y"]
    plate_a = np.vstack(z_cells) if z_cells else np.zeros((0, 8), dtype=int)
    plate_b = np.vstack(y_cells) if y_cells else np.zeros((0, 8), dtype=int)

    # ------------------------------------------------------------- bolts
    area = math.pi * d * d / 4
    bolts: list[Bolt] = []
    for p, sg, pl, g in plates:
        ax = 2 if p == "z" else 1
        uax = 1 if p == "z" else 2
        pid = _ids(g)
        for x0, u in bolts_xu[p]:
            for x in (x0, -x0):
                tube = b if x > 0 else a
                fill = side_filler(s, p, "b" if x > 0 else "a")
                face = (tube.d if p == "z" else tube.bf) / 2

                def hole(ids: np.ndarray, wall: bool) -> np.ndarray:
                    c = coords[ids - 1]
                    # the square of the hole: a circle through its corners would take lines of
                    # the staggered bolts of the other pair of plates
                    near = ((np.abs(c[:, 0] - x) <= r + EDGE) & (np.abs(c[:, uax] - u) <= r + EDGE))
                    if wall:
                        near &= sg * c[:, ax] >= face - 1.5 * tube.t
                    return ids[near]

                hp, hw = hole(pid, False), hole(ida if x < 0 else idb, True)
                if not len(hp) or not len(hw):
                    raise RuntimeError(f"agujero sin nodos en x = {x:.0f}, u = {u:.0f} mm")
                grip = tp[p] + fill + tube.t
                yz = [0.0, 0.0, 0.0]
                yz[ax], yz[uax] = sg * face, u
                bolts.append(Bolt(yz[1], yz[2], hp, hw, E_STEEL * area / grip,
                                  _side_r_ult(s, pl, tube.t, fill), x, ax, -sg))

    # ------------------------------------------------------------- contact
    # C3D8 faces of _Grid: S1 z = z0, S2 z = z1, S3 y = y0, S5 y = y1, S4 x = x1, S6 x = x0
    def faces(cells: np.ndarray, node: int, axis: int, values) -> np.ndarray:
        c = coords[cells[:, node] - 1]
        return np.nonzero(values(c[:, axis], c[:, 0]))[0]

    surfaces: dict = {}
    contact_pairs: list[tuple[str, str]] = []
    offset = {"PLATEA": 0, "PLATEB": 0}
    tube_x = coords[tubes - 1, 0].mean(axis=1)
    for k, (p, sg, pl, g) in enumerate(plates):
        cells = _cells(g)
        body = "PLATEA" if p == "z" else "PLATEB"
        ax = 2 if p == "z" else 1
        # inner face of the plate: S1/S2 (z), S3/S5 (y); outer face of the wall opposite
        f_in, n_in = ((1, 0) if sg > 0 else (2, 4)) if p == "z" else \
            ((3, 0) if sg > 0 else (5, 2))
        f_out, n_out = ((2, 4) if sg > 0 else (1, 0)) if p == "z" else \
            ((5, 2) if sg > 0 else (3, 0))

        def wall(v, x, ax=ax, sg=sg):
            face = np.where(x < 0, (a.d if ax == 2 else a.bf) / 2, (b.d if ax == 2 else b.bf) / 2)
            return (np.abs(sg * v - face) < EPS) & (np.abs(x) > g2 - EPS)

        cx = coords[cells - 1, 0].mean(axis=1)
        inner = faces(cells, n_in, ax, lambda v, _x, cx=cx: wall(v, cx))
        u_ax = 1 if p == "z" else 2
        cu = coords[tubes - 1, u_ax].mean(axis=1)
        outer = np.nonzero(wall(coords[tubes[:, n_out] - 1, ax], tube_x)
                           & (np.abs(cu) <= pl.width / 2 + h)
                           & (np.abs(tube_x) <= extent[p] + h))[0]
        surfaces[f"SP{k + 1}"] = (body, offset[body] + inner, f_in)
        surfaces[f"ST{k + 1}"] = ("TUBES", outer, f_out)
        contact_pairs.append((f"SP{k + 1}", f"ST{k + 1}"))
        offset[body] += len(cells)
    if s.finished_ends and sp.gap <= EPS:
        surfaces["TAEND"] = ("TUBES", faces(ca, 1, 0, lambda v, _x: np.abs(v) < EPS), 4)
        surfaces["TBEND"] = ("TUBES", len(ca) + faces(cb, 0, 0, lambda v, _x: np.abs(v) < EPS),
                             6)
        contact_pairs.append(("TBEND", "TAEND"))

    # ------------------------------------------------------------- ends
    x0, x1 = -Xp - reach, Xp + reach
    fixed = ida[np.abs(coords[ida - 1, 0] - x0) < EPS]
    loaded = idb[np.abs(coords[idb - 1, 0] - x1) < EPS]
    margin = NEAR * big
    elastic = (tube_x < -Xp - margin) | (tube_x > Xp + margin)
    steel = pairs[0][1].plate
    m = HSSFemModel(coords, ca, cb, plate_a, plate_b, elastic, bolts, [], [], surfaces,
                       fixed, loaded, (x0, x1), h, _tube_steel(a), _tube_steel(b),
                       Steel(Fy=steel.Fy, Fu=steel.Fu), pairs=contact_pairs)
    return _cut_holes(m, d, 2 * r)


def _cut_holes(m: HSSFemModel, d: float, hole: float) -> HSSFemModel:
    """The holes of the bolts: in the two plates of a flange splice, or in the side plates and the
    walls of the tubes."""
    parts = {"PLATEA": m.plate_a, "PLATEB": m.plate_b, "TUBES": m.tubes}
    holes = []
    for b in m.bolts:
        a, other = ("PLATEA", "PLATEB") if b.axis == 0 else \
            ("PLATEA" if b.axis == 2 else "PLATEB", "TUBES")
        holes += [Hole(part, ids, (b.x, b.y, b.z), b.axis, d, hole,
                       slave=part == ("PLATEB" if b.axis == 0 else a))
                  for part, ids in ((a, b.a), (other, b.b))]
    keep, heads = open_holes(m.nodes, parts, holes)
    in_a, in_b = np.split(keep["TUBES"], [len(m.tube_a)])
    m.tube_a, m.tube_b = m.tube_a[in_a], m.tube_b[in_b]
    m.plate_a, m.plate_b = m.plate_a[keep["PLATEA"]], m.plate_b[keep["PLATEB"]]
    m.elastic = m.elastic[keep["TUBES"]]
    m.surfaces = {name: (body, reindex(rows, keep[body]), face)
                  for name, (body, rows, face) in m.surfaces.items()}
    m.contact = live_pairs(m.contact, m.tubes, m.plate_a, m.plate_b)
    under = iter(heads)
    for b in m.bolts:
        b.a, b.b = next(under), next(under)
    return m


# ------------------------------------------------------------------------- loads
@dataclass
class FemLoads:
    name: str
    N: float = 0.0
    Vy: float = 0.0
    Vz: float = 0.0
    T: float = 0.0
    My: float = 0.0
    """∫σ z dA [N·mm]."""
    Mz: float = 0.0
    """∫σ y dA [N·mm]."""
    method: Method = Method.LRFD


def fem_loads(combo) -> FemLoads:
    """Forces of a ``hss_splice_project.Combination``."""
    v = combo.values
    return FemLoads(combo.name, *(v.get(k, 0.0) for k in ("N", "Vy", "Vz", "T", "My", "Mz")),
                    method=combo.method)


def tie_stiffness(m: HSSFemModel) -> float:
    return TIE_STIFFNESS * E_STEEL * m.size


def write_inp(path: str | Path, m: HSSFemModel, loads: FemLoads, *, increments: int = 200,
              initial: float = 0.25, max_increment: float = 0.5,
              min_increment: float = 1e-6, rotation: float | None = None) -> Path:
    """The CalculiX deck of one combination. With ``rotation`` [rad] it is the deck of
    the moment-rotation curve: no forces, the loaded end turned about y (the sense of a
    positive M_y) and every increment printed."""
    from openfemconex.inp import _material

    path = Path(path)
    extra = len(m.nodes)
    with path.open("w") as f:
        f.write("** OpenFEMConex: HSS splice\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")

        def node(x: float, y: float, z: float) -> int:
            nonlocal extra
            extra += 1
            f.write(f"{extra}, {x:.5f}, {y:.5f}, {z:.5f}\n")
            return extra

        bolt_refs = [[node(b.x, b.y, b.z) for _ in range(4)] for b in m.bolts]
        flange = all(b.axis == 0 for b in m.bolts)
        ends = {name: (node(x, 0.0, 0.0), node(x, 0.0, 0.0))
                for name, x in (("FIXED", m.ends[0]), ("LOADED", m.ends[1]))}
        near, far = m.tubes[~m.elastic], m.tubes[m.elastic]
        groups = (("NEARTUBE", near), ("FARTUBE", far), ("PLATEA", m.plate_a),
                  ("PLATEB", m.plate_b), ("RIBS", m.ribs))
        start = {}
        eid = 0
        for name, cells in groups:
            if not len(cells):
                continue
            start[name] = eid
            f.write(f"*ELEMENT, TYPE={'C3D8' if name == 'FARTUBE' else 'C3D8I'}, "
                    f"ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        if m.bolts and flange:
            for dof in (1, 2, 3):
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=BOLT{dof}\n")
                for ids in bolt_refs:
                    eid += 1
                    f.write(f"{eid}, {ids[0]}, {ids[2]}\n")
        elif m.bolts:  # side plates: bolts along y or z, each with its own springs
            for k, ids in enumerate(bolt_refs):
                for dof in (1, 2, 3):
                    eid += 1
                    f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=B{k + 1}D{dof}\n"
                            f"{eid}, {ids[0]}, {ids[2]}\n")
        ties = m.ties
        for dof in (1, 2, 3) if ties else ():
            f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=TIE{dof}\n")
            for a, b in ties:
                eid += 1
                f.write(f"{eid}, {a}, {b}\n")
        for b, ids in zip(m.bolts, bolt_refs, strict=True):
            for under, ref in ((b.a, ids[0]), (b.b, ids[2])):
                follow(f, m.nodes, [under], [(ref, (b.x, b.y, b.z))])
        for name, ids in (("FIXED", m.fixed_end), ("LOADED", m.loaded_end)):
            _set(f, name, ids)
            ref, rot = ends[name]
            f.write(f"*RIGID BODY, NSET={name}, REF NODE={ref}, ROT NODE={rot}\n")
        if m.bolts:
            _set(f, "BOLTREF", [v for ids in bolt_refs for v in (ids[0], ids[2])])
        _set(f, "ENDREF", [ends["LOADED"][0], ends["LOADED"][1]])
        if ties:
            _set(f, "WELDNODES", sorted({v for pair in ties for v in pair}))
        if m.contact:
            _set(f, "CONTACTNODES", sorted({v for pair in m.contact for v in pair}))
        for name, steel in (("STEELA", m.steel_a), ("PLSTEEL", m.plate_steel),
                            ("RIBSTEEL", m.rib_steel)):
            if steel is not None:
                _material(f, name, steel.E, steel.nu, steel.plastic_curve())
        _material(f, "ELASTIC", m.steel_a.E, m.steel_a.nu)
        mats = {"NEARTUBE": "STEELA", "FARTUBE": "ELASTIC", "PLATEA": "PLSTEEL",
                "PLATEB": "PLSTEEL", "RIBS": "RIBSTEEL"}
        for name, cells in groups:
            if len(cells):
                f.write(f"*SOLID SECTION, ELSET={name}, MATERIAL={mats[name]}\n\n")
        if m.bolts and flange:
            f.write(f"*SPRING, ELSET=BOLT1\n1, 1\n{m.bolts[0].k_axial:.6e}\n")
            k_sh = bolt_stiffness(design_strength(m.bolts[0].r_ult, loads.method))
            for dof in (2, 3):
                f.write(f"*SPRING, ELSET=BOLT{dof}\n{dof}, {dof}\n{k_sh:.6e}\n")
        elif m.bolts:
            for k, b in enumerate(m.bolts):
                k_sh = bolt_stiffness(design_strength(b.r_ult, loads.method))
                for dof in (1, 2, 3):
                    k_ = b.k_axial if dof == b.axis + 1 else k_sh
                    f.write(f"*SPRING, ELSET=B{k + 1}D{dof}\n{dof}, {dof}\n{k_:.6e}\n")
        for dof in (1, 2, 3) if ties else ():
            f.write(f"*SPRING, ELSET=TIE{dof}\n{dof}, {dof}\n{tie_stiffness(m):.6e}\n")
        if m.surfaces:
            order = {"PLATEA": start.get("PLATEA", 0), "PLATEB": start.get("PLATEB", 0)}
            # tube cells (indices into m.tubes) are numbered among the near cells
            rank = np.cumsum(~m.elastic) - 1
            for name, (body, cells, face) in m.surfaces.items():
                f.write(f"*SURFACE, NAME={name}, TYPE=ELEMENT\n")
                for c in cells:
                    if body == "TUBES":
                        if m.elastic[int(c)]:
                            continue
                        e_ = start["NEARTUBE"] + int(rank[int(c)]) + 1
                    else:
                        e_ = order[body] + int(c) + 1
                    f.write(f"{e_}, S{face}\n")
            f.write("*SURFACE INTERACTION, NAME=STEEL\n"
                    "*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n"
                    f"{CONTACT_STIFFNESS * E_STEEL:.6e}, {CONTACT_TENSION:.6e}\n")
            for slave, master in m.pairs:
                f.write("*CONTACT PAIR, INTERACTION=STEEL, TYPE=NODE TO SURFACE\n"
                        f"{slave}, {master}\n")
        fref, frot = ends["FIXED"]
        lref, lrot = ends["LOADED"]
        f.write(f"*BOUNDARY\n{fref}, 1, 3\n{frot}, 1, 3\n")
        _set(f, "FIXREF", [fref, frot])
        if rotation is not None:
            f.write(f"*STEP, INC={max(increments, 400)}\n*STATIC\n"
                    f"{CURVE_INCREMENT / 2}, 1.0, {CURVE_MIN_INCREMENT:g}, {CURVE_INCREMENT}\n"
                    "*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
                    "8, 10, 9, 30, 15, 4, 0, 10\n"
                    f"*BOUNDARY\n{lrot}, 2, 2, {rotation:.6e}\n"
                    "*NODE PRINT, NSET=FIXREF, FREQUENCY=1\nRF\n"
                    "*NODE PRINT, NSET=ENDREF, FREQUENCY=1\nU\n")
            if m.bolts:
                f.write("*NODE PRINT, NSET=BOLTREF, FREQUENCY=1\nU\n")
            f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
            return path
        if m.steps == 2:
            # Bolt pretension: a pair of forces T_b on the two hole rigid bodies, alone in
            # a first step; the bolt spring adds k·δ once the plates separate (T_b + k·δ,
            # the force of a pretensioned bolt). The loads of the second step add to it.
            f.write("*STEP, INC=50\n*STATIC\n1.0, 1.0, 1e-4, 1.0\n*CLOAD\n")
            for ids in bolt_refs:
                f.write(f"{ids[0]}, 1, {m.pretension:.6e}\n{ids[2]}, 1, {-m.pretension:.6e}\n")
            f.write("*END STEP\n")
        f.write(f"*STEP, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n")
        f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 30, 15, 4, 0, 10\n")
        reach = m.ends[1]
        # at the far end: the moments that give M_y and M_z at the joint
        values = {(lref, 1): loads.N, (lref, 2): loads.Vy, (lref, 3): loads.Vz,
                  (lrot, 1): loads.T, (lrot, 2): loads.My + reach * loads.Vz,
                  (lrot, 3): -loads.Mz - reach * loads.Vy}
        f.write("*CLOAD\n")
        for (n_, dof), v in values.items():
            if v:
                f.write(f"{n_}, {dof}, {v:.6e}\n")
        if m.bolts:
            f.write("*NODE PRINT, NSET=BOLTREF\nU\n")
        f.write("*NODE PRINT, NSET=ENDREF\nU\n")
        if ties:
            f.write("*NODE PRINT, NSET=WELDNODES\nU\n")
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
    """Tension of each bolt [N] (order of ``HSSFemModel.bolts``), prying included."""
    bolt_shear: list[float]
    weld: dict[str, tuple[float, float]]
    """Side -> (normal, shear) line force of the most loaded station of its weld
    [N/mm]: tension positive."""
    peeq: dict[str, float]
    """Largest equivalent plastic strain (element mean) of the tubes and the plates."""
    gap: float = 0.0
    """Largest opening between the two flanges [mm]."""
    seconds: float = 0.0
    increments: int = 0
    weld_peak: dict = field(default_factory=dict)
    """Side -> (normal, shear) of the most loaded station (informative)."""
    rib_weld: dict = field(default_factory=dict)
    """Side -> (normal, shear) mean line force of the most loaded stiffener-to-plate
    weld [N/mm]: tension positive."""

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def bolt_forces(u: dict, m: HSSFemModel, method: Method) -> tuple[list, list]:
    n = len(m.nodes)
    tensions, shears = [], []
    for k, b in enumerate(m.bolts):
        a, c = u.get(n + 4 * k + 1), u.get(n + 4 * k + 3)
        if a is None or c is None:
            tensions.append(0.0)
            shears.append(0.0)
            continue
        k_sh = bolt_stiffness(design_strength(b.r_ult, method))
        du = np.asarray(c[:3]) - np.asarray(a[:3])
        across = [du[i] for i in range(3) if i != b.axis]
        tensions.append(float(max(m.pretension + b.sign * b.k_axial * du[b.axis], 0.0)))
        shears.append(float(k_sh * math.hypot(*across)))
    return tensions, shears


def weld_stations(u: dict, m: HSSFemModel, w: Weld) -> list[np.ndarray]:
    """Force of each station of a weld [N] (x normal with tension positive, y, z)."""
    k = tie_stiffness(m)
    out = []
    for st in w.stations:
        force = np.zeros(3)
        for i in st:
            a, b = w.pairs[i]
            if a in u and b in u:
                force += np.asarray(u[b][:3]) - np.asarray(u[a][:3])
        force *= k
        force[0] *= w.sign
        out.append(force)
    return out


def rib_weld_forces(u: dict, m: HSSFemModel) -> dict[str, tuple[float, float]]:
    """(normal, shear) mean line force of the most loaded stiffener-to-plate weld of
    each side [N/mm]: the force of its springs over the stiffener height."""
    k = tie_stiffness(m)
    out: dict[str, tuple[float, float]] = {}
    for w in m.rib_welds:
        force = np.zeros(3)
        for a, b in w.pairs:
            if a in u and b in u:
                force += np.asarray(u[b][:3]) - np.asarray(u[a][:3])
        force *= k / max(w.length, EPS)
        pair = (float(w.sign * force[0]), float(math.hypot(force[1], force[2])))
        out[w.side] = _worst([out.get(w.side, (0.0, 0.0)), pair])
    return out


def _worst(pairs: list[tuple[float, float]]) -> tuple[float, float]:
    worst = (0.0, 0.0)
    for normal, shear in pairs:
        if math.hypot(max(normal, 0.0), shear) > math.hypot(max(worst[0], 0.0), worst[1]):
            worst = (float(normal), float(shear))
    return worst


def _fit_ends(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[float, float]:
    """Values at the two ends of the weighted least-squares line of y(x)."""
    xm = float(np.average(x, weights=w))
    ym = float(np.average(y, weights=w))
    sxx = float(np.sum(w * (x - xm) ** 2))
    slope = float(np.sum(w * (x - xm) * (y - ym))) / sxx if sxx > EPS else 0.0
    return ym + slope * (x.min() - xm), ym + slope * (x.max() - xm)


def weld_forces(u: dict, m: HSSFemModel, peak: bool = False) -> dict[str, tuple[float, float]]:
    """(normal, shear) line force [N/mm] of each weld at its most loaded point.

    Along each face the station line forces are replaced by their least-squares line
    (the linear distribution of the elastic section method, without the local peak at
    the stiff corners, which a fillet weld redistributes); the check takes the worst
    end of those lines. With ``peak`` the most loaded single station is returned."""
    out = {}
    for w in m.welds:
        forces = weld_stations(u, m, w)
        lengths = np.maximum(np.asarray(w.lengths), EPS)
        q = np.array([f / ln for f, ln in zip(forces, lengths)])
        if peak or not w.faces:
            out[w.side] = _worst([(float(r[0]), math.hypot(r[1], r[2])) for r in q])
            continue
        cands = []
        faces, pos = np.asarray(w.faces), np.asarray(w.position)
        for face in sorted(set(w.faces)):
            sel = faces == face
            if sel.sum() < 2:
                cands += [(float(r[0]), math.hypot(r[1], r[2])) for r in q[sel]]
                continue
            ends = [_fit_ends(pos[sel], q[sel, d], lengths[sel]) for d in range(3)]
            cands += [(ends[0][e], math.hypot(ends[1][e], ends[2][e])) for e in (0, 1)]
        out[w.side] = _worst(cands)
    return out


def _peeq(frd: dict, m: HSSFemModel) -> dict[str, float]:
    n = len(m.nodes)
    peeq = np.zeros(n)
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= n
        peeq[ids[keep] - 1] = values[keep][:, 0]

    def worst(cells: np.ndarray) -> float:
        return float(peeq[cells - 1].mean(axis=1).max()) if len(cells) else 0.0

    plates = np.vstack([c for c in (m.plate_a, m.plate_b) if len(c)])
    out = {"tubes": worst(m.tubes[~m.elastic]), "plates": worst(plates)}
    if len(m.ribs):
        out["stiffeners"] = worst(m.ribs)
    return out


def read_result(base: Path, m: HSSFemModel, run, method: Method = Method.LRFD) -> FemResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    tensions, shears = bolt_forces(dat.get("displacements/BOLTREF", {}), m, method)
    uw = dat.get("displacements/WELDNODES", {})
    welds, peaks = weld_forces(uw, m), weld_forces(uw, m, peak=True)
    frd = read_frd(base.with_suffix(".frd"))
    gap = 0.0
    u = dat.get("displacements/CONTACTNODES", {})
    for a, b in m.contact:
        if a in u and b in u:
            gap = max(gap, float(u[b][0] - u[a][0]))
    return FemResult(run.converged, run.step_time if run.step == m.steps else 0.0, tensions, shears,
                     welds, _peeq(frd, m), gap, run.seconds, run.increments, peaks,
                     rib_weld_forces(uw, m))


def write_vtu(path: Path, m: HSSFemModel, frd: Path | None) -> Path:
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    blocks_ = [(m.tube_a, TUBE_A), (m.tube_b, TUBE_B), (m.plate_a, PLATE_A),
               (m.plate_b, PLATE_B), (m.ribs, RIBS)]
    conn = np.vstack([c for c, _ in blocks_ if len(c)]) - 1
    part = np.concatenate([np.full(len(c), p) for c, p in blocks_ if len(c)])
    near = np.concatenate([~m.elastic, np.ones(len(conn) - len(m.tubes), bool)]).astype(int)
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

        fields["U"] = nodal("DISP", 3)
        fields["von_Mises"] = von_mises(nodal("STRESS", 6))
        fields["PEEQ"] = nodal("PE", 1)[:, 0]
    with path.open("w") as f:
        f.write('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" '
                'byte_order="LittleEndian">\n<UnstructuredGrid>\n')
        f.write(f'<Piece NumberOfPoints="{n}" NumberOfCells="{len(conn)}">\n<Points>\n')
        _array(f, "Points", m.nodes, "%.6f")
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
P = "hss_splice"


def _bolt_check(s: HSSSplice, res: FemResult, ed: Edition, combo: str,
                method: Method, governs: bool = PRYING_GOVERNS) -> CheckResult | None:
    """The bolt with the largest tension (prying included) with its shear: F'nt A_b of
    §J3.7. Informative unless ``governs``: the elastic prying of the model at the
    factored load exceeds that of the DG24 models (Thornton, Igarashi), calibrated
    with tests to failure, which the analytic checks apply."""
    if not res.bolt_tension:
        return None
    if s.side is not None and s.side.blind is not None:
        return None  # the manufacturer's tension strength is not in the data
    i = max(range(len(res.bolt_tension)),
            key=lambda k: (res.bolt_tension[k], res.bolt_shear[k]))
    bolt = s.flange.bolt if s.flange is not None else s.side.bolt  # type: ignore[union-attr]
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
    r = c.result(f"{P}.fem_bolt_tension", clause, T, cap, Kind.FORCE)
    return r if governs else r.model_copy(update={"applicable": False})


def _bolt_shear_check(s: HSSSplice, res: FemResult, ed: Edition, combo: str,
                      method: Method) -> CheckResult | None:
    if not res.bolt_shear:
        return None
    clause = f"{ed.aisc} J3.7; FEM"
    c = _calc(method, combo)
    V = c.step("V", r"\text{FEM: cortante del perno más exigido}", max(res.bolt_shear),
               Kind.FORCE, "FEM")
    if s.side is not None:
        from openconex.connections.splice.hss import _side_bolt_shear

        cap = _side_bolt_shear(s, method, c)
        return c.result(f"{P}.fem_bolt_shear", clause, V, cap, Kind.FORCE)
    bolt = s.flange.bolt  # type: ignore[union-attr]
    ab = c.step("A_b", r"\pi d_b^2/4", math.pi * bolt.diameter ** 2 / 4, Kind.AREA, clause)
    rn = c.step("R_n", r"F_{nv} A_b", bolt.Fnv * ab, Kind.FORCE, clause,
                F_nv=(bolt.Fnv, Kind.STRESS))
    cap = c.available(rn, ed.steel_tension, Kind.FORCE, clause, "R_n")
    return c.result(f"{P}.fem_bolt_shear", clause, V, cap, Kind.FORCE)


def _weld_check(w: Weld, res: FemResult, ed: Edition, combo: str,
                method: Method) -> CheckResult:
    """The most loaded point of the weld of one tube (``weld_forces``: the linear fit
    along each face): its line force with the directional strength (§J2.4, one
    fillet outside the tube; compression goes in bearing)."""
    normal, shear = res.weld.get(w.side, (0.0, 0.0))
    r = fillet_weld_line(normal, shear, w.size, w.FEXX, 1, ed, method, combo)
    id_ = f"{P}.fem_weld_{w.side}"
    return r.model_copy(update={"id": id_, "text_id": f"check.{id_}"})


def _rib_weld_check(side: str, size: float, FEXX: float, res: FemResult, ed: Edition,
                    combo: str, method: Method) -> CheckResult:
    """The stiffener-to-plate weld of the most loaded stiffener of one side: its mean
    line force over h_st on the two fillets (§J2.4)."""
    normal, shear = res.rib_weld.get(side, (0.0, 0.0))
    r = fillet_weld_line(normal, shear, size, FEXX, 2, ed, method, combo)
    id_ = f"{P}.fem_stiffener_weld_{side}"
    return r.model_copy(update={"id": id_, "text_id": f"check.{id_}"})


def fem_checks(s: HSSSplice, res: FemResult, m: HSSFemModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT,
               prying_governs: bool = PRYING_GOVERNS) -> list[CheckResult]:
    label = f"{combo} · FEM"
    out = [c for c in (_bolt_check(s, res, ed, label, method, prying_governs),
                       _bolt_shear_check(s, res, ed, label, method)) if c is not None]
    out += [_weld_check(w, res, ed, label, method) for w in m.welds]
    out += [_strain(f"{P}.fem_tube_strain", res.peeq["tubes"], strain_limit, label),
            _strain(f"{P}.fem_plate_strain", res.peeq["plates"], strain_limit, label)]
    if "stiffeners" in res.peeq:
        out.append(_strain(f"{P}.fem_stiffener_strain", res.peeq["stiffeners"],
                           strain_limit, label))
    fillets = {}
    for w in m.rib_welds:
        if w.size > 0:
            fillets[w.side] = (w.size, w.FEXX)
    out += [_rib_weld_check(side, size, fexx, res, ed, label, method)
            for side, (size, fexx) in sorted(fillets.items())]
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
    model: HSSFemModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def solve_combination(conn: HSSSplice, combo, workdir: str | Path, *,
                      ed: Edition = CURRENT, ccx: str | None = None,
                      threads: int | None = None, reuse: bool = True, cancel=None,
                      progress=None, fast: bool = False, size: float | None = None,
                      strain_limit: float = STRAIN_LIMIT, started=None,
                      settings=None) -> list[FemSide]:
    """Solve one combination (``hss_splice_project.Combination``) with CalculiX."""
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
    if not combo.any_load() or conn.kind.value not in FEM_CONFIGURATIONS:
        return []
    stage(tr("Generando la malla"))
    m = build_model(conn, size, fast)
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    stage(tr("Escribiendo el archivo de CalculiX (.inp)"))
    write_inp(inp, m, fem_loads(combo))
    done = workdir / f"{stem}.json"
    if started is not None:
        started(combo.name, workdir / f"{stem}.sta")
    frd = inp.with_suffix(".frd")
    solved = done.exists() and frd.exists() and done.stat().st_mtime >= frd.stat().st_mtime
    if reuse and solved and previous == inp.read_text():
        stage(tr("Los datos no cambiaron: se reutiliza la solución anterior"))
        run = read_run(inp, m.steps)
    else:
        stage(tr("CalculiX resolviendo"))
        run = run_ccx(inp, steps=m.steps, threads=threads, executable=ccx, cancel=cancel)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage(tr("Leyendo los resultados"))
    res = read_result(run.base, m, run, combo.method)
    done.write_text(json.dumps(res.to_dict(), indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd)
    return [FemSide("empalme", combo.name, res, m,
                    fem_checks(conn, res, m, ed, combo.name, combo.method, strain_limit),
                    vtu)]


# ------------------------------------------------------------------------- the curve
CURVE = "Curva momento-giro"
CURVE_INCREMENT = 0.05
"""Largest increment of the curve run (a twentieth of the turn)."""
CURVE_MIN_INCREMENT = 2e-4
"""Smallest increment of the curve run: the curve stops where the model cannot go on."""


@dataclass
class HSSCurve:
    """Moment-rotation curve of the splice from CalculiX: the loaded end turned about y
    with no other force (pure M_y), the bolts with their linear law. Their rupture is
    marked where the most loaded one reaches F_nt A_b (nominal), not modelled. The
    rotation is that of the loaded end: the joint plus the elastic bending of the two
    tube lengths of the model."""

    points: list[tuple[float, float]]
    """(rotation [rad], moment [N·mm]) from (0, 0), one per increment."""
    bolt_tensions: list[float]
    """Largest bolt tension at each point [N]."""
    bolt_rupture: float
    """F_nt A_b of one bolt [N] (0 without bolts)."""
    Mp: float
    """Plastic moment of the weaker tube about y, F_y Z [N·mm]."""
    EI: float
    """Flexural stiffness of the weaker tube about y [N·mm²]."""
    length: float
    """Length of the model between its two ends [mm]."""
    converged: bool
    vtu: Path | None = None
    shear: bool = False
    """The bolts work in shear (side plates): ``bolt_tensions`` are then the largest bolt
    shear and ``bolt_rupture`` its nominal strength (F_nv A_b, or the blind bolt's)."""

    @property
    def theta_bolt(self) -> float | None:
        """Rotation at which the first bolt reaches F_nt A_b, None if never."""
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
        """Moment the splice reaches: at the rupture of the first bolt, or the largest."""
        if self.theta_bolt is not None:
            at = self.moment_at(self.theta_bolt)
            if at is not None:
                return abs(at)
        return self.M_max

    @property
    def limit(self) -> str:
        if self.theta_bolt is not None:
            return ("rotura del primer perno a cortante" if self.shear
                    else "rotura del primer perno a tracción")
        if self.converged:
            return "fin de la curva"
        if self.M_max >= 0.95 * self.Mp:
            return "momento plástico del tubo"
        return "el modelo no avanzó más"

    @property
    def K_i(self) -> float:
        """Initial stiffness, secant to a third of the plastic moment [N·mm/rad]."""
        target = self.Mp / 3
        for (t0, m0), (t1, m1) in zip(self.points, self.points[1:]):
            if abs(m0) <= target <= abs(m1) and t1 > t0:
                theta = t0 + (t1 - t0) * (target - abs(m0)) / (abs(m1) - abs(m0))
                return target / theta if theta > 0 else 0.0
        t, mm = self.points[-1] if self.points else (0.0, 0.0)
        return abs(mm) / t if t > 0 else 0.0

    @property
    def stiffness_ratio(self) -> float:
        """K_i over EI/L of the uncut tube over the same length: 1 means the splice is as
        stiff as the tube."""
        return self.K_i * self.length / self.EI if self.EI > 0 else 0.0


def _bending(s: HSSSplice) -> tuple[float, float]:
    """(M_p, EI) about y of the weaker tube [N·mm, N·mm²]."""
    from openconex.kernel.hss_section import tube_section

    out = []
    for t in (s.tube_a, s.tube_b):
        sec = tube_section(t)
        out.append((sec.Fy * sec.Zy, E_STEEL * sec.Iy))
    return min(out)


def curve_target(m: HSSFemModel, Mp: float, EI: float) -> float:
    """Turn of the loaded end: one and a half times the elastic rotation of the tubes
    at the plastic moment, plus 0.03 rad for the joint."""
    return 1.5 * Mp * (m.ends[1] - m.ends[0]) / EI + 0.03


def wants_curve(data: dict) -> bool:
    """A beam splice always has its curve; a column splice when ``curve`` is set. Only
    the configurations with a CalculiX model."""
    if str(data.get("configuration")) not in FEM_CONFIGURATIONS:
        return False
    return data.get("member", "column") == "beam" or bool(data.get("curve"))


def moment_rotation(s: HSSSplice, workdir: str | Path, *, ccx: str | None = None,
                    threads: int | None = None, reuse: bool = True, cancel=None,
                    progress=None, fast: bool = False, size: float | None = None,
                    settings=None, started=None) -> HSSCurve:
    """Solve the moment-rotation curve (see HSSCurve)."""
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
    m = build_model(s, size, fast)
    Mp, EI = _bending(s)
    stem = file_stem(CURVE)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    write_inp(inp, m, FemLoads(CURVE, method=Method.LRFD), rotation=curve_target(m, Mp, EI))
    if started is not None:
        started(CURVE, workdir / f"{stem}.sta")
    frd, dat = inp.with_suffix(".frd"), inp.with_suffix(".dat")
    if reuse and previous == inp.read_text() and frd.exists() and dat.exists():
        stage("Los datos no cambiaron: se reutiliza la solución anterior")
        run = read_run(inp)
    else:
        stage("CalculiX resolviendo")
        run = run_ccx(inp, threads=threads, executable=ccx, cancel=cancel)
    stage("Leyendo los resultados")
    reactions = read_dat_history(dat, "forces/FIXREF")
    ends = read_dat_history(dat, "displacements/ENDREF")
    bolts = read_dat_history(dat, "displacements/BOLTREF")
    n = len(m.nodes) + 4 * len(m.bolts)
    frot, lrot = n + 2, n + 4
    points, tensions = [(0.0, 0.0)], [0.0]
    for k, (_, rf) in enumerate(reactions):
        u = ends[k][1] if k < len(ends) else {}
        theta = abs(float(u[lrot][1])) if lrot in u else 0.0
        moment = abs(float(rf[frot][1])) if frot in rf else 0.0
        points.append((theta, moment))
        ts, vs = bolt_forces(bolts[k][1], m, Method.LRFD) if k < len(bolts) else ([], [])
        tensions.append(max(vs if s.side is not None else ts, default=0.0))
    rupture = 0.0
    if s.flange is not None:
        b = s.flange.bolt
        rupture = BOLTS[b.grade].Fnt * math.pi * b.diameter ** 2 / 4
    elif s.side is not None:
        b = s.side.bolt
        rupture = (s.side.blind.shear if s.side.blind is not None
                   else b.Fnv * math.pi * b.diameter ** 2 / 4)
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd)
    return HSSCurve(points, tensions, rupture, Mp, EI, m.ends[1] - m.ends[0],
                    run.converged, vtu, s.side is not None)


def curve_figure(curve: HSSCurve, path: str | Path, units=None,
                 size: tuple[float, float] = (6.4, 4.2)) -> Path:
    """PNG of the curve with the plastic moment of the tube and the rupture of the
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
                   label=tr("momento plástico del tubo M_p"))
        if curve.theta_bolt is not None:
            ax.axvline(1000 * curve.theta_bolt, color="#d03040", lw=1,
                       label=tr("rotura del primer perno {t} rad",
                                t=f"{curve.theta_bolt:.4f}"))
        ax.set_xlabel(tr("Giro del extremo [mrad]"))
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


def curve_blocks(curve: HSSCurve, units, figure: str = "") -> list:
    """Report blocks of the curve: what limits it, M_u against M_p and the stiffness."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    M = Kind.MOMENT
    rows = [["Momento máximo de la curva", fmt(curve.M_max, M, units)],
            [tr("Momento alcanzado M_u ({limit})", limit=tr(curve.limit)),
             fmt(curve.M_u, M, units)],
            ["Momento plástico del tubo más débil M_p = F_y Z", fmt(curve.Mp, M, units)],
            ["M_u / M_p", f"{curve.M_u / curve.Mp:.2f}" if curve.Mp > 0 else "—"],
            ["Giro con la rotura del primer perno (F_nv A_b a cortante)" if curve.shear
             else "Giro con la rotura del primer perno (F_nt A_b)",
             f"{curve.theta_bolt:.4f} rad" if curve.theta_bolt is not None
             else "no se alcanza"],
            ["Rigidez inicial K_i (secante a M_p/3)", fmt(curve.K_i, M, units) + " / rad"],
            ["K_i · L / EI (L del modelo; 1 = tubo sin cortar)",
             f"{curve.stiffness_ratio:.2f}"]]
    out = [("h2", CURVE),
           ("p", "Giro del extremo del tubo B bajo momento puro M_y, sin factores (el "
                 "comportamiento del empalme, no su resistencia de diseño). Incluye la "
                 "flexión elástica de los dos tramos de tubo del modelo; la rotura del "
                 + ("primer perno se marca cuando su cortante llega a su resistencia nominal "
                    "(F_nv A_b, o la del fabricante en pernos ciegos). " if curve.shear else
                    "primer perno se marca cuando su tracción llega a F_nt A_b. ")
                 + "Da el resorte de giro del empalme para el modelo de la estructura.",
            "note"),
           ("table", ["Resultado", "Valor"], rows, {1})]
    if not curve.converged:
        out.append(("p", "La curva se detuvo antes del giro previsto: el último punto es el "
                         "último incremento resuelto.", "ng"))
    if figure:
        out.append(("figs", CURVE, [(CURVE, figure)], False))
    return out
