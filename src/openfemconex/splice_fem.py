# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a bolted beam or column splice.

The model reproduces the load path the analytic checks assume, with nothing but the
splice in it:

* the **two members**, hexahedra (C3D8I) on tensor grids, from the splice to one and a
  half depths past the plates. Each member is its own mesh: the members touch only
  through the plates and, in a column splice with finished ends, through the bearing of
  their ends (unilateral gap elements between the nodes of the two end faces, no
  friction). Past a quarter of a depth beyond the plates the members stay elastic: the
  model is about the splice, not about the members away from it;
* the **splice plates**: an outer plate on each flange (on the deeper member: the
  fillers are not meshed, they reduce the bolt strength as in §J5.2), the inner plates
  of a beam splice and the two web plates;
* the **bolts**: as in the single-plate model (:mod:`shear_tab_fem`), each bolt is a
  small cube of a "bolt material" sheared between the steel around the hole in the
  member and that around the holes in its plates (:mod:`.holes`), whose shear follows the load-
  deformation law of AISC Manual Part 7, R = R_d (1 − e^(−10Δ))^0.55, with R_d the
  available strength of one bolt (φ R_ult or R_ult/Ω: shear of all its planes, reduced
  for fillers, and bearing on the member and on the plates). A stiff spring along the
  bolt holds the plies together. The bolts bear from the start (no hole clearance): the
  analytic checks assume the same;
* the far end of the lower (left) member is fixed; the far end of the upper (right)
  member is a rigid section that carries the forces of the combination, applied at the
  centre of the splice: V, M and P (and V_weak, M_weak in a column) are exactly the
  forces at the splice line, as in the analytic checks.

Axes: x along the member with the splice line at x = 0 (a column is turned afterwards
so that x is up, the upper column on top), y across the flanges, z along the web; the
flanges are at ±z. Units: N, mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.splice.splice import BeamSplice, ColumnSplice, filler_factor
from openconex.connections.splice.welded import (
    WeldedBeamSplice,
    WeldedColumnSplice,
    butt_ribs,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.kernel.design import Resistance
from openconex.units import Kind

from openfemconex import sp_scene
from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line
from openfemconex.holes import EDGE, Hole, follow, hole_diameter, open_holes
from openfemconex.model import Steel
from openfemconex.shear_tab_fem import (
    BLOCK,
    BOLT_RESISTANCE,
    DELTA_MAX,
    K_CLAMP,
    STRAIN_LIMIT,
    _graded,
    _Grid,
    _lines,
    _strain,
    bolt_force,
    bolt_material,
    design_strength,
)
from openfemconex.splice_end_plate import EndPlateSplice
from openfemconex.verdict import unconverged

__all__ = ["FemLoads", "FemResult", "FemSide", "SpliceModel", "build_model", "fem_checks",
           "solve_combination", "write_inp"]

EPS = 1e-3
LOWER, UPPER, FLANGE_PLATES, WEB_PLATES, RIBS = 1, 2, 3, 4, 5
"""Part numbers (cell data ``part`` of the .vtu): the lower (left) member, the upper
(right) member, the flange plates (or the butt plate), the web plates and the
stiffeners of a butt plate."""
BOLT_NODES = 12
"""Extra nodes of each bolt: member ref, member rot, plate ref, plate rot and the 8
corners of the cube (the first 4 on the member side)."""
_CUBE = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
         (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
"""Corners of the cube as (u, v, a) signs, a along the bolt from the member to the
plate, in the C3D8 order."""
CONTACT_STIFFNESS = 1.0
"""Stiffness of a closed gap element between the column ends, times E·h."""
TIE_STIFFNESS = 20.0
"""Stiffness of the springs of a weld, in each direction, times E·h."""


@dataclass
class Bolt:
    kind: str
    """``flange`` or ``web``."""
    center: tuple[float, float, float]
    """Centre of the cube: on the bolt axis, at the face of the member."""
    frame: tuple[tuple[float, float, float], ...]
    """(u, v, a): a along the bolt from the member towards the plate."""
    member: np.ndarray
    """Nodes under the head in the member (flange or web)."""
    plates: list[np.ndarray]
    """Nodes under the head in each of its plates (outer and inner plate, or both web plates)."""
    r_ult: float
    """Nominal strength of the bolt [N]: shear of its planes or bearing."""
    side: int
    """−1 on the lower (left) member, +1 on the upper (right) one."""

    @property
    def axis_dof(self) -> int:
        return int(np.argmax(np.abs(self.frame[2]))) + 1


@dataclass
class SpliceModel:
    """Mesh, sets and data of the CalculiX model of one splice."""

    nodes: np.ndarray
    lower: np.ndarray
    """Connectivity (one-based node ids) of the lower (left) member hexahedra."""
    upper: np.ndarray
    flange_plates: np.ndarray
    web_plates: np.ndarray
    elastic: np.ndarray
    """Mask over ``vstack(lower, upper)``: the cells kept elastic, far from the splice."""
    bolts: list[Bolt]
    fixed_end: np.ndarray
    loaded_end: np.ndarray
    contact: list[tuple[int, int]]
    """(lower, upper) node pairs on the bearing end faces."""
    size: float
    lower_steel: Steel
    upper_steel: Steel
    plate_steel: Steel
    column: bool
    reach: float
    """Distance from the splice line to each far end [mm]."""
    sections: tuple = ()
    """Nodes of the flanges at the two measuring sections, a quarter of a depth past the
    plates: (lower top, lower bottom, upper top, upper bottom)."""
    arms: tuple[float, float] = (1.0, 1.0)
    """Distance between the flange centres of the lower and of the upper member [mm]."""
    measure: float = 0.0
    """|x| of the measuring sections [mm]."""
    welds: list = field(default_factory=list)
    """``WeldLine`` of the model (fillets of the plates and groove welds)."""
    ties: list[tuple[int, int]] = field(default_factory=list)
    """Node pairs joined by stiff springs (every weld)."""
    ribs: np.ndarray = field(default_factory=lambda: np.zeros((0, 8), dtype=int))
    """Hexahedra of the stiffeners of a butt plate (staircase triangles)."""
    rib_steel: Steel | None = None

    @property
    def members(self) -> np.ndarray:
        return np.vstack([self.lower, self.upper])


# ------------------------------------------------------------------------- the mesh
def _bearing_k(splice) -> float:
    return 2.4 if splice.deformation_considered else 3.0


def _mirror(lines: list[float]) -> list[float]:
    return sorted(-v for v in lines)


def _member(nodes: list, shape, xs: list[float], ykeys, zkeys, h: float,
            access: tuple[float, float] | None = None) -> _Grid:
    """Hexahedra of one member; ``access`` (length, height) cuts the access holes of a
    CJP weld out of the web next to the splice line."""
    d, bf, tf, tw = shape.d, shape.bf, shape.tf, shape.tw
    grid = _Grid(nodes, len(nodes) + 1)
    ys = _lines(ykeys, -bf / 2, bf / 2, h)
    zs = _lines(zkeys, -d / 2, d / 2, h)

    def steel(cx: float, cy: float, cz: float) -> bool:
        if abs(cz) > d / 2 - tf:
            return True
        if access and abs(cx) < access[0] and abs(cz) > d / 2 - tf - access[1]:
            return False
        return abs(cy) < tw / 2

    grid.fill(xs, ys, zs, steel)
    return grid


def _plate(nodes: list, xs, ys, zs) -> _Grid:
    grid = _Grid(nodes, len(nodes) + 1)
    grid.fill(xs, ys, zs, lambda cx, cy, cz: True)
    return grid


def _ids(grid: _Grid) -> np.ndarray:
    return np.array(sorted(grid.ids.values()), dtype=int)


@dataclass
class WeldLine:
    """A weld of the model: node pairs (plate or upper member, then lower member or
    member) joined by stiff springs, whose forces give the weld demand."""

    kind: str
    """``fillet`` (along the force), ``transverse`` (fillet across the force),
    ``groove`` (a flange groove weld at the splice line) or ``butt`` (the fillets of one
    flange or of the web of a column all around it on a butt plate: x is normal to
    them)."""
    label: str
    pairs: list[tuple[int, int]]
    length: float
    """Length of a fillet [mm]; for a groove weld, the flange width."""
    size: float
    """Leg of a fillet, or effective throat of a PJP groove weld (0 for CJP) [mm]."""
    FEXX: float
    area: float = 0.0
    """Groove weld: area of the flange it joins [mm²] (CJP: base metal)."""
    Fy: float = 0.0
    """Groove weld: yield stress of the thinner joined flange [MPa]."""


@dataclass
class _Layout:
    """What the mesh needs from any splice type."""

    left: object
    right: object
    gap: float
    plate: tuple | None
    """(width, thickness, Fy, Fu) of the outer flange plates, or None."""
    plate_lengths: tuple[float, float]
    """Plate length past the gap on the left (lower) and on the right (upper) side."""
    fillets: tuple
    """PlateWeld of the left and of the right side (None: bolted or no plate)."""
    joint: str
    """At the splice line: ``""`` (nothing), ``contact``, ``cjp`` or ``pjp``."""
    flange_throat: float = 0.0
    web_throat: float = 0.0
    web_welded: bool = False
    FEXX: float = 0.0
    access: tuple[float, float] = (0.0, 0.0)
    """Length and height of the access holes of a CJP beam."""
    butt: object = None
    """``ButtPlate`` of a butt-plate column splice (the gap is its thickness)."""
    ribs: tuple = ()
    """``ButtRib`` of the butt plate."""


def _layout(splice) -> _Layout:
    left, right = sp_scene._shapes(splice)
    if isinstance(splice, BeamSplice):
        fl = splice.flange
        return _Layout(left, right, splice.gap, (fl.width, fl.thickness, fl.Fy, fl.Fu),
                       (fl.length, fl.length), (None, None), "")
    if isinstance(splice, ColumnSplice):
        fl = splice.flange
        joint = "contact" if splice.finished_ends and splice.gap < EPS else ""
        return _Layout(left, right, splice.gap, (fl.width, fl.thickness, fl.Fy, fl.Fu),
                       (fl.length, fl.length), (None, None), joint)
    if isinstance(splice, WeldedBeamSplice):
        if splice.joint == "cjp":
            a = splice.access_hole
            return _Layout(left, right, 0.0, None, (0.0, 0.0), (None, None), "cjp",
                           web_welded=True, access=(a.length, a.height))
        p, wd = splice.plate, splice.plate.weld
        L = wd.setback + wd.length
        return _Layout(left, right, splice.gap, (p.width, p.thickness, p.Fy, p.Fu), (L, L),
                       (wd, wd), "")
    # WeldedColumnSplice
    if splice.joint == "butt_plate":
        bp = splice.butt
        return _Layout(left, right, bp.thickness, None, (0.0, 0.0), (None, None), "butt",
                       FEXX=bp.FEXX, butt=bp, ribs=tuple(butt_ribs(splice)))
    if splice.joint == "shop_welded":
        fl, wd = splice.flange, splice.weld
        joint = "contact" if splice.finished_ends and splice.gap < EPS else ""
        return _Layout(left, right, splice.gap, (fl.width, fl.thickness, fl.Fy, fl.Fu),
                       (max(fl.length, wd.setback + wd.length), fl.length), (wd, None), joint)
    pjp = splice.joint == "pjp"
    return _Layout(left, right, 0.0, None, (0.0, 0.0), (None, None), splice.joint,
                   flange_throat=splice.flange_throat if pjp else 0.0,
                   web_throat=splice.web_throat if pjp else 0.0,
                   web_welded=not pjp or splice.web_throat > 0, FEXX=splice.FEXX)


def _flange_spec(splice):
    """The bolted flange plates (``FlangeSplice``) of the splice, or None."""
    return getattr(splice, "flange", None)


def build_model(splice, size: float | None = None, fast: bool = False) -> SpliceModel:
    """Hexahedra of the two members and of the plates, the bolts with their holes, the
    welds as stiff springs, the two far ends and the bearing of the ends, for every
    splice type (bolted, welded plates, CJP and PJP groove welds, shop-welded)."""
    lay = _layout(splice)
    left, right, g = lay.left, lay.right, lay.gap
    fl = _flange_spec(splice)
    w = splice.web
    fb = sp_scene.flange_bolts(splice)
    wb = sp_scene.web_bolts(splice)
    diameters = ([fl.bolt.diameter] if fb else []) + ([w.bolt.diameter] if wb else [])
    dmax = max(left.d, right.d)
    h = size or max(hole_diameter(min(diameters)) / 2.0 if diameters else dmax / 40, 8.0)
    if fast:
        h *= 1.6
    r_fl = hole_diameter(fl.bolt.diameter) / 2 if fb else 0.0
    r_web = hole_diameter(w.bolt.diameter) / 2 if wb else 0.0
    column = isinstance(splice, (ColumnSplice, WeldedColumnSplice))
    L_left, L_right = lay.plate_lengths
    Lw = w.length if w is not None else 0.0
    rib_length = max((rib.length for rib in lay.ribs), default=0.0)
    fine = g / 2 + max(L_left, L_right, Lw, lay.access[0], rib_length) + dmax / 4
    reach = fine + 1.25 * dmax

    # ------------------------------------------------------------- grid lines
    def xkeys(sign: int) -> list[float]:
        """Lines of one side, as distances from the splice line."""
        L = L_right if sign > 0 else L_left
        keys = [g / 2, fine] + ([g / 2 + L] if lay.plate else [])
        keys += [abs(x) + f * r_fl for x, _ in fb if x * sign > 0 for f in (-1, 0, 1)]
        if w is not None:
            keys += [g / 2 + Lw] + [abs(x) + f * r_web for x, _ in wb if x * sign > 0
                                    for f in (-1, 0, 1)]
        wd = lay.fillets[0 if sign < 0 else 1]
        if wd is not None:
            keys += [g / 2 + wd.setback, g / 2 + wd.setback + wd.length]
        if lay.access[0]:
            keys.append(lay.access[0])
        keys += [g / 2 + rib.length for rib in lay.ribs if rib.upper == (sign > 0)]
        out = _lines(keys, g / 2, fine, h)
        return out + _graded(fine, reach, 1.5 * h, largest=max(dmax / 3, 4 * h))

    xs_r = xkeys(1)
    xs_l = _mirror(xkeys(-1))
    width = lay.plate[0] if lay.plate else 0.0
    ykeys = [width / 2, -width / 2] if lay.plate else []
    for s in (left, right):
        ykeys += [s.bf / 2, -s.bf / 2, s.tw / 2, -s.tw / 2]
        if lay.web_throat:
            ykeys += [s.tw / 2 - lay.web_throat, -s.tw / 2 + lay.web_throat]
    ykeys += [y + f * r_fl for _, y in fb for f in (-1, 0, 1)]
    bp = lay.butt
    ts = bp.stiffeners.thickness if bp is not None and bp.stiffeners is not None else 0.0
    if bp is not None:
        ykeys += [bp.width / 2, -bp.width / 2] + [rib.y + f * ts / 2 for rib in lay.ribs
                                                  for f in (-1, 1)]
    inner = fl is not None and fl.inner and isinstance(splice, BeamSplice)
    if inner:
        ykeys += [s * (fl.gage / 2 + f * fl.inner_width / 2) for s in (-1, 1) for f in (-1, 1)]
    zkeys = [0.0]
    for s in (left, right):
        for zs in (1, -1):
            zkeys += [zs * s.d / 2, zs * (s.d / 2 - s.tf)]
            if lay.flange_throat:
                zkeys.append(zs * (s.d / 2 - lay.flange_throat))
            if lay.access[1]:
                zkeys.append(zs * (s.d / 2 - s.tf - lay.access[1]))
    if inner:
        for zs in (1, -1):
            zkeys.append(zs * (left.d / 2 - left.tf - fl.inner_thickness))
    if w is not None:
        zkeys += [w.height / 2, -w.height / 2] + [z + f * r_web for _, z in wb for f in (-1, 0, 1)]
    if bp is not None:
        zkeys += [bp.depth / 2, -bp.depth / 2] + [rib.z + rib.sign * rib.height
                                                  for rib in lay.ribs]
    nodes: list = []
    # ------------------------------------------------------------- members
    hole = lay.access if lay.access[0] else None
    lower = _member(nodes, left, xs_l, ykeys, zkeys, h, hole)
    upper = _member(nodes, right, xs_r, ykeys, zkeys, h, hole)

    # ------------------------------------------------------------- plates
    def span(length_left: float, length_right: float) -> list[float]:
        a = [v for v in xs_r if v <= g / 2 + length_right + EPS]
        b = [v for v in xs_l if v >= -g / 2 - length_left - EPS]
        mid = _lines([], -g / 2, g / 2, h) if g > EPS else [0.0]
        return sorted(set(a) | set(mid) | set(b))

    half = dmax / 2
    flange_grids = []
    if lay.plate:
        t = lay.plate[1]
        xf = span(L_left, L_right)
        yf = _lines(ykeys, -width / 2, width / 2, h)
        for zs in (1, -1):
            flange_grids.append(_plate(nodes, xf, yf, sorted([zs * half, zs * (half + t)])))
    inner_grids = []
    if inner:
        z_in, ti = left.d / 2 - left.tf, fl.inner_thickness
        xf = span(fl.length, fl.length)
        for zs in (1, -1):
            zz = sorted([zs * (z_in - ti), zs * z_in])
            for ys in (1, -1):
                yc = ys * fl.gage / 2
                yy = _lines(ykeys, yc - fl.inner_width / 2, yc + fl.inner_width / 2, h)
                inner_grids.append((zs, _plate(nodes, xf, yy, zz)))
    if bp is not None:  # the butt plate between the two column ends
        flange_grids.append(_plate(nodes, _lines([], -g / 2, g / 2, h),
                                   _lines(ykeys, -bp.width / 2, bp.width / 2, h),
                                   _lines(zkeys, -bp.depth / 2, bp.depth / 2, h)))
    rib_grids = []
    for rib in lay.ribs:  # staircase triangles on the outer face of the shallower flange
        side = 1 if rib.upper else -1
        xr = [v for v in (xs_r if side > 0 else xs_l)
              if g / 2 - EPS <= side * v <= g / 2 + rib.length + EPS]
        z0, z1 = rib.z, rib.z + rib.sign * rib.height
        zr = _lines(zkeys, min(z0, z1), max(z0, z1), h)
        yr = _lines(ykeys, rib.y - ts / 2, rib.y + ts / 2, h)

        def keep(cx, cy, cz, rib=rib):
            return (abs(cx) - g / 2) / rib.length + (abs(cz) - abs(rib.z)) / rib.height \
                <= 1.0 + EPS

        grid = _Grid(nodes, len(nodes) + 1)
        grid.fill(sorted(xr), yr, zr, keep)
        rib_grids.append((rib, grid))
    web_grids = []
    tw_max = max(left.tw, right.tw)
    if w is not None:
        xw = span(Lw, Lw)
        zw = _lines(zkeys, -w.height / 2, w.height / 2, h)
        for ys in (1, -1):
            yy = sorted([ys * tw_max / 2, ys * (tw_max / 2 + w.thickness)])
            web_grids.append(_plate(nodes, xw, yy, zw))
    coords = np.array(nodes, dtype=float)

    # ------------------------------------------------------------- holes and bolts
    def patch(ids: np.ndarray, centre: dict[int, float], tol: float) -> np.ndarray:
        c = coords[ids - 1]
        keep = np.ones(len(ids), dtype=bool)
        for axis, value in centre.items():
            keep &= np.abs(c[:, axis] - value) <= tol
        return ids[keep]

    k = _bearing_k(splice)
    shallow = splice.shallow if column else None
    developed = getattr(splice, "filler_developed", False)
    bolts: list[Bolt] = []
    for x, y in fb:
        side = 1 if x > 0 else -1
        shape, grid = (right, upper) if side > 0 else (left, lower)
        ids = _ids(grid)
        cz = coords[ids - 1, 2]
        db = fl.bolt.diameter
        for zs in (1, -1):
            flange = ids[zs * cz >= shape.d / 2 - shape.tf - EPS]
            member = patch(flange, {0: x, 1: y}, r_fl + EDGE)
            plate_grid = flange_grids[0 if zs > 0 else 1]
            plates = [patch(_ids(plate_grid), {0: x, 1: y}, r_fl + EDGE)]
            t_plates = fl.thickness
            for zi, gi in inner_grids:
                if zi == zs:
                    hole_ids = patch(_ids(gi), {0: x, 1: y}, r_fl + EDGE)
                    if len(hole_ids):
                        plates.append(hole_ids)
                        t_plates += fl.inner_thickness
            planes = 2 if inner else 1
            factor = filler_factor(splice.filler, developed) \
                if column and shape is shallow else 1.0
            mat = shape.material
            r_ult = min(planes * fl.bolt.Fnv * fl.bolt.area * factor,
                        k * db * shape.tf * mat.Fu, k * db * t_plates * fl.Fu)
            frame = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)) if zs > 0 else \
                ((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0))
            bolts.append(Bolt("flange", (x, y, zs * shape.d / 2), frame, member,
                              plates, r_ult, side))
    for x, z in wb:
        side = 1 if x > 0 else -1
        shape, grid = (right, upper) if side > 0 else (left, lower)
        ids = _ids(grid)
        web = ids[np.abs(coords[ids - 1, 1]) <= shape.tw / 2 + EPS]
        member = patch(web, {0: x, 2: z}, r_web + EDGE)
        plates = [patch(_ids(gw), {0: x, 2: z}, r_web + EDGE) for gw in web_grids]
        mat = shape.material
        r_ult = min(2 * w.bolt.Fnv * w.bolt.area, k * w.bolt.diameter * shape.tw * mat.Fu,
                    k * w.bolt.diameter * 2 * w.thickness * w.Fu)
        frame = ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        bolts.append(Bolt("web", (x, shape.tw / 2, z), frame, member, plates, r_ult, side))
    for b in bolts:
        if not len(b.member) or not all(len(p) for p in b.plates):
            raise RuntimeError(f"agujero sin nodos en {b.center}")

    # ------------------------------------------------------------- welds of the plates
    lo_ids, up_ids = _ids(lower), _ids(upper)

    def by_position(ids) -> dict:
        return {tuple(np.round(coords[i - 1], 3)): int(i) for i in ids}

    welds: list[WeldLine] = []
    for side, wd in ((-1, lay.fillets[0]), (1, lay.fillets[1])):
        if wd is None:
            continue
        shape, ids = (right, up_ids) if side > 0 else (left, lo_ids)
        member_at = by_position(ids)
        x0, x1 = g / 2 + wd.setback, g / 2 + wd.setback + wd.length
        y_edge = min(width, shape.bf) / 2
        for zs, grid in zip((1, -1), flange_grids):
            name = ("inferior" if column else "izquierda") if side < 0 else \
                ("superior" if column else "derecha")
            face = "+" if zs > 0 else "−"
            for ys in (1, -1):
                pairs = []
                for i in _ids(grid):
                    x, y, z = coords[i - 1]
                    if abs(y - ys * y_edge) < EPS and abs(z - zs * half) < EPS and \
                            x0 - EPS <= side * x <= x1 + EPS:
                        j = member_at.get((round(x, 3), round(y, 3), round(zs * shape.d / 2, 3)))
                        if j is not None:
                            pairs.append((int(i), j))
                welds.append(WeldLine("fillet", f"filete {name}, ala {face}, borde "
                                                f"{'+' if ys > 0 else '−'}", pairs, wd.length,
                                      wd.size, wd.FEXX))
            if wd.transverse:
                xe = g / 2 + lay.plate_lengths[0 if side < 0 else 1]
                pairs = []
                for i in _ids(grid):
                    x, y, z = coords[i - 1]
                    if abs(side * x - xe) < EPS and abs(z - zs * half) < EPS and \
                            abs(y) <= y_edge + EPS:
                        j = member_at.get((round(x, 3), round(y, 3), round(zs * shape.d / 2, 3)))
                        if j is not None:
                            pairs.append((int(i), j))
                welds.append(WeldLine("transverse", f"filete transversal {name}, ala {face}",
                                      pairs, 2 * y_edge, wd.size, wd.FEXX))

    # ------------------------------------------------------------- the splice line
    contact: list[tuple[int, int]] = []
    ties: list[tuple[int, int]] = []
    if g < EPS and lay.joint:
        face = {tuple(np.round(coords[i - 1, 1:], 3)): int(i)
                for i in lo_ids[np.abs(coords[lo_ids - 1, 0]) < EPS]}
        groove = {1: [], -1: []}
        d_min = min(left.d, right.d)
        tf_min = min(left.tf, right.tf)
        tw_min = min(left.tw, right.tw)
        for i in up_ids[np.abs(coords[up_ids - 1, 0]) < EPS]:
            j = face.get(tuple(np.round(coords[i - 1, 1:], 3)))
            if j is None:
                continue
            _, y, z = coords[i - 1]
            in_flange = abs(z) >= d_min / 2 - tf_min - EPS and abs(z) <= d_min / 2 + EPS
            welded = False
            if lay.joint in ("cjp", "pjp"):
                if in_flange:
                    welded = lay.joint == "cjp" or abs(z) >= d_min / 2 - lay.flange_throat - EPS
                elif lay.web_welded:
                    welded = lay.joint == "cjp" or abs(y) >= tw_min / 2 - lay.web_throat - EPS
            if welded:
                ties.append((int(i), j))
                if in_flange:
                    groove[1 if z > 0 else -1].append((int(i), j))
            elif lay.joint == "contact" or (lay.joint == "pjp" and splice.finished_ends):
                contact.append((j, int(i)))
        if lay.joint in ("cjp", "pjp"):
            thin = left if left.tf * left.bf <= right.tf * right.bf else right
            for zs in (1, -1):
                welds.append(WeldLine("groove", f"ranura del ala {'+' if zs > 0 else '−'}",
                                      groove[zs], min(left.bf, right.bf), lay.flange_throat,
                                      lay.FEXX, thin.bf * thin.tf, thin.material.Fy))
    if bp is not None:
        welds += _butt_welds(coords, lo_ids, up_ids, flange_grids[-1], left, right, bp, g)
        plate_at = by_position(_ids(flange_grids[-1]))
        for rib, grid in rib_grids:
            shape, ids = (right, up_ids) if rib.upper else (left, lo_ids)
            member_at = by_position(ids)
            x_face = (1 if rib.upper else -1) * g / 2
            for i in _ids(grid):
                x, y, z = (round(v, 3) for v in coords[i - 1])
                if abs(x - x_face) < EPS and (x, y, z) in plate_at:
                    ties.append((int(i), plate_at[(x, y, z)]))
                elif abs(z - round(rib.z, 3)) < EPS and (x, y, z) in member_at:
                    ties.append((int(i), member_at[(x, y, z)]))
    for wl in welds:
        if wl.kind != "groove":
            ties += wl.pairs

    # ------------------------------------------------------------- ends and sections
    fixed = lo_ids[np.abs(coords[lo_ids - 1, 0] + reach) < EPS]
    loaded = up_ids[np.abs(coords[up_ids - 1, 0] - reach) < EPS]
    sections = []
    for ids, shape, sign in ((lo_ids, left, -1), (up_ids, right, 1)):
        c = coords[ids - 1]
        at = ids[np.abs(c[:, 0] - sign * fine) < EPS]
        z = coords[at - 1, 2]
        sections += [at[z > shape.d / 2 - shape.tf - EPS], at[z < -shape.d / 2 + shape.tf + EPS]]
    lower_cells = np.array(lower.cells, dtype=int)
    upper_cells = np.array(upper.cells, dtype=int)
    members = np.vstack([lower_cells, upper_cells])
    elastic = np.abs(coords[members - 1, 0].mean(axis=1)) > fine
    plates = [gr.cells for gr in flange_grids] + [gr.cells for _, gr in inner_grids]
    flange_cells = np.array([c for cells in plates for c in cells], dtype=int).reshape(-1, 8)
    web_cells = np.array([c for gr in web_grids for c in gr.cells], dtype=int).reshape(-1, 8)
    plate_steel = Steel(lay.plate[2], lay.plate[3]) if lay.plate else \
        Steel(bp.Fy, bp.Fu) if bp is not None else Steel(left.material.Fy, left.material.Fu)
    rib_cells = np.array([c for _, gr in rib_grids for c in gr.cells],
                         dtype=int).reshape(-1, 8)
    rib_steel = None
    if bp is not None and bp.stiffeners is not None:
        from openconex.core.materials import STEELS

        Fy = bp.stiffeners.Fy
        Fu = next((m.Fu for m in STEELS.values() if abs(m.Fy - Fy) < 1e-6), bp.Fu)
        rib_steel = Steel(Fy, Fu)
    m = SpliceModel(coords, lower_cells, upper_cells, flange_cells, web_cells, elastic,
                       bolts, fixed, loaded, contact, h,
                       Steel(left.material.Fy, left.material.Fu),
                       Steel(right.material.Fy, right.material.Fu), plate_steel, column,
                       reach, tuple(sections), (left.d - left.tf, right.d - right.tf), fine,
                       welds, ties, rib_cells, rib_steel)
    return _cut_holes(m, {"flange": fl, "web": w})


def _cut_holes(m: SpliceModel, layers: dict) -> SpliceModel:
    """The holes of the bolts in the members and in their plates."""
    parts = {"members": m.members, "flange": m.flange_plates, "web": m.web_plates}
    holes = []
    for b in m.bolts:
        d = layers[b.kind].bolt.diameter
        holes += [Hole(part, ids, b.center, b.axis_dof - 1, d, hole_diameter(d))
                  for part, ids in (("members", b.member), *((b.kind, p) for p in b.plates))]
    keep, heads = open_holes(m.nodes, parts, holes)
    low, up = np.split(keep["members"], [len(m.lower)])
    m.lower, m.upper = m.lower[low], m.upper[up]
    m.elastic = m.elastic[keep["members"]]
    m.flange_plates = m.flange_plates[keep["flange"]]
    m.web_plates = m.web_plates[keep["web"]]
    under = iter(heads)
    for b in m.bolts:
        b.member = next(under)
        b.plates = [next(under) for _ in b.plates]
    return m


def _butt_welds(coords, lo_ids, up_ids, plate, left, right, bp, g) -> list[WeldLine]:
    """Fillets of each column all around it on the butt plate: the end-face nodes of each
    flange and of the web tied to the plate. Pairs are ordered so that the force along x
    is the tension of the weld."""
    plate_at = {tuple(np.round(coords[i - 1], 3)): int(i) for i in _ids(plate)}
    out = []
    for shape, ids, sign, size, name in ((left, lo_ids, -1, bp.weld_lower, "inferior"),
                                         (right, up_ids, 1, bp.weld_upper, "superior")):
        face = ids[np.abs(coords[ids - 1, 0] - sign * g / 2) < EPS]
        groups = {"+": [], "−": [], "alma": []}
        for i in face:
            key = tuple(np.round(coords[i - 1], 3))
            j = plate_at.get(key)
            if j is None:
                continue
            z = coords[i - 1, 2]
            part = "alma" if abs(z) < shape.d / 2 - shape.tf - EPS else ("+" if z > 0 else "−")
            groups[part].append((int(i), j) if sign > 0 else (j, int(i)))
        for part, pairs in groups.items():
            web = part == "alma"
            length = 2 * (shape.d - 2 * shape.tf) if web else 2 * shape.bf - shape.tw
            label = f"columna {name}, " + ("alma" if web else f"ala {part}")
            out.append(WeldLine("butt", label, pairs, length, size, bp.FEXX))
    return out


# ------------------------------------------------------------------------- the deck
@dataclass(frozen=True)
class FemLoads:
    name: str
    V: float = 0.0
    """Shear along the web (strong axis) [N]."""
    M: float = 0.0
    """Strong-axis moment at the splice line [N·mm]."""
    P: float = 0.0
    """Axial force [N], compression positive."""
    Vw: float = 0.0
    Mw: float = 0.0
    """Weak-axis shear and moment (columns)."""
    method: Method = Method.LRFD


def _set(f, name: str, ids) -> None:
    ids = [int(v) for v in ids]
    f.write(f"*NSET, NSET={name}\n")
    for i in range(0, len(ids), 12):
        f.write(", ".join(str(v) for v in ids[i:i + 12]) + ",\n")


def _cube(b: Bolt) -> list[np.ndarray]:
    """Corners of the block of bolt material: four at the face of the member, four behind it."""
    c, (u, v, a) = np.array(b.center), (np.array(e) for e in b.frame)
    return [c + BLOCK / 2 * (su * u + sv * v + (sa + 1) * a) for su, sv, sa in _CUBE]


def tie_stiffness(m: SpliceModel) -> float:
    """Stiffness of one weld spring [N/mm]."""
    return TIE_STIFFNESS * m.lower_steel.E * m.size


def write_inp(path: str | Path, m: SpliceModel, loads: FemLoads, *, increments: int = 200,
              initial: float = 0.1, max_increment: float = 0.2,
              rotation: float | None = None) -> Path:
    """The CalculiX deck of one combination. With ``rotation`` it is the deck of the
    moment-rotation curve: the bolts with their nominal strength R_ult, no forces, and
    the loaded end turned by ``rotation`` [rad] about the strong axis (pure moment,
    every increment printed)."""
    from openfemconex.inp import _material

    path = Path(path)
    n = len(m.nodes)
    extra = n
    with path.open("w") as f:
        f.write("** OpenFEMConex: beam or column splice\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
        refs = []
        for b in m.bolts:
            ids = list(range(extra + 1, extra + BOLT_NODES + 1))
            c = b.center
            for _ in range(4):  # member ref, member rot, plate ref, plate rot
                extra += 1
                f.write(f"{extra}, {c[0]:.5f}, {c[1]:.5f}, {c[2]:.5f}\n")
            for p in _cube(b):
                extra += 1
                f.write(f"{extra}, {p[0]:.5f}, {p[1]:.5f}, {p[2]:.5f}\n")
            refs.append(ids)
        end = {}
        for name, x in (("FIXREF", -m.reach), ("FIXROT", -m.reach), ("LOADREF", 0.0),
                        ("LOADROT", 0.0)):
            extra += 1
            end[name] = extra
            f.write(f"{extra}, {x:.5f}, 0.0, 0.0\n")
        shared = []  # double shear: motion and rotation of each of the two plates of the bolt
        for b in m.bolts:
            if len(b.plates) > 1:
                shared.append((b, list(range(extra + 1, extra + 2 * len(b.plates) + 1))))
                for _ in shared[-1][1]:
                    extra += 1
                    f.write(f"{extra}, " + ", ".join(f"{v:.5f}" for v in b.center) + "\n")
        eid = 0
        nl = len(m.lower)
        sets = (("NEARLOWER", m.lower[~m.elastic[:nl]]), ("NEARUPPER", m.upper[~m.elastic[nl:]]),
                ("FAR", m.members[m.elastic]), ("FLANGEPL", m.flange_plates),
                ("WEBPL", m.web_plates), ("RIBS", m.ribs))
        for name, cells in sets:
            if not len(cells):
                continue
            kind = "C3D8" if name == "FAR" else "C3D8I"
            f.write(f"*ELEMENT, TYPE={kind}, ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        laws = sorted({round(b.r_ult, 3) for b in m.bolts})
        for k, r in enumerate(laws):
            f.write(f"*ELEMENT, TYPE=C3D8, ELSET=BOLTS{k + 1}\n")
            for b, ids in zip(m.bolts, refs):
                if round(b.r_ult, 3) == r:
                    eid += 1
                    f.write(f"{eid}, " + ", ".join(str(v) for v in ids[4:]) + "\n")
        for dof in (2, 3):
            pairs = [ids for b, ids in zip(m.bolts, refs) if b.axis_dof == dof]
            if pairs:
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=CLAMP{dof}\n")
                for ids in pairs:
                    eid += 1
                    f.write(f"{eid}, {ids[0]}, {ids[2]}\n")
        # the bolt keeps its two plates together, on the member. Without the springs across the
        # bolt nothing holds one plate against the other: the block follows the mean of both
        for dof in (1, 2, 3):
            for name, first in (("GRIP", 0), ("TILT", 1)):
                pairs = [(ids[first], v) for _, ids in shared for v in ids[first + 2::2]]
                if pairs:
                    f.write(f"*ELEMENT, TYPE=SPRING2, ELSET={name}{dof}\n")
                    for a, b_ in pairs:
                        eid += 1
                        f.write(f"{eid}, {a}, {b_}\n")
                    k = K_CLAMP * (1.0 if name == "GRIP" else BLOCK ** 2)
                    f.write(f"*SPRING, ELSET={name}{dof}\n{dof}, {dof}\n{k:.6e}\n")
        for b, ids in shared:
            for plate, ref, rot in zip(b.plates, ids[::2], ids[1::2], strict=True):
                follow(f, m.nodes, [plate], [(ref, b.center)], rotation=rot)
        for dof in (1, 2, 3):
            if m.ties:
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=TIE{dof}\n")
                for a, b in m.ties:
                    eid += 1
                    f.write(f"{eid}, {a}, {b}\n")
        if m.contact:
            f.write("*ELEMENT, TYPE=GAPUNI, ELSET=BEARING\n")
            for a, b in m.contact:
                eid += 1
                f.write(f"{eid}, {a}, {b}\n")
        for b, ids in zip(m.bolts, refs, strict=True):
            corners = list(zip(ids[4:], _cube(b), strict=True))
            for plies, ref, rot, block in (([b.member], ids[0], ids[1], corners[:4]),
                                           (b.plates, ids[2], ids[3], corners[4:])):
                follow(f, m.nodes, plies, [(ref, b.center), *block], rotation=rot)
        _set(f, "FIXED", m.fixed_end)
        f.write(f"*RIGID BODY, NSET=FIXED, REF NODE={end['FIXREF']}, "
                f"ROT NODE={end['FIXROT']}\n")
        _set(f, "LOADED", m.loaded_end)
        f.write(f"*RIGID BODY, NSET=LOADED, REF NODE={end['LOADREF']}, "
                f"ROT NODE={end['LOADROT']}\n")
        _set(f, "BOLTREF", [v for ids in refs for v in (ids[0], ids[2])])
        _set(f, "LOADREF", [end["LOADREF"], end["LOADROT"]])
        _set(f, "FIXREF", [end["FIXREF"], end["FIXROT"]])
        if m.sections:
            _set(f, "SECTIONS", np.concatenate(m.sections))
        if m.ties:
            _set(f, "WELDNODES", sorted({v for pair in m.ties for v in pair}))
        for name, steel in (("LOWERSTEEL", m.lower_steel), ("UPPERSTEEL", m.upper_steel),
                            ("PLATESTEEL", m.plate_steel)):
            _material(f, name, steel.E, steel.nu, steel.plastic_curve())
        if len(m.ribs):
            rib = m.rib_steel or m.plate_steel
            _material(f, "RIBSTEEL", rib.E, rib.nu, rib.plastic_curve())
        _material(f, "ELASTIC", m.lower_steel.E, m.lower_steel.nu)
        f.write("*SOLID SECTION, ELSET=NEARLOWER, MATERIAL=LOWERSTEEL\n\n")
        f.write("*SOLID SECTION, ELSET=NEARUPPER, MATERIAL=UPPERSTEEL\n\n")
        if m.elastic.any():
            f.write("*SOLID SECTION, ELSET=FAR, MATERIAL=ELASTIC\n\n")
        if len(m.flange_plates):
            f.write("*SOLID SECTION, ELSET=FLANGEPL, MATERIAL=PLATESTEEL\n\n")
        if len(m.web_plates):
            f.write("*SOLID SECTION, ELSET=WEBPL, MATERIAL=PLATESTEEL\n\n")
        if len(m.ribs):
            f.write("*SOLID SECTION, ELSET=RIBS, MATERIAL=RIBSTEEL\n\n")
        for k, r in enumerate(laws):
            strength = r if rotation is not None else design_strength(r, loads.method)
            E, curve = bolt_material(strength, BLOCK)
            if rotation is not None:
                curve = curve + [_hardening_tail(curve)]
            _material(f, f"BOLTLAW{k + 1}", E, 0.0, curve)
            f.write(f"*SOLID SECTION, ELSET=BOLTS{k + 1}, MATERIAL=BOLTLAW{k + 1}\n\n")
        for dof in (2, 3):
            if any(b.axis_dof == dof for b in m.bolts):
                f.write(f"*SPRING, ELSET=CLAMP{dof}\n{dof}, {dof}\n{K_CLAMP:.6e}\n")
        for dof in (1, 2, 3):
            if m.ties:
                f.write(f"*SPRING, ELSET=TIE{dof}\n{dof}, {dof}\n{tie_stiffness(m):.6e}\n")
        if m.contact:
            k_gap = CONTACT_STIFFNESS * m.lower_steel.E * m.size
            f.write(f"*GAP, ELSET=BEARING\n0.0, 1, 0, 0, , {k_gap:.6e}\n")
        f.write(f"*BOUNDARY\n{end['FIXREF']}, 1, 3\n{end['FIXROT']}, 1, 3\n")
        if rotation is not None:
            increments, initial, max_increment = increments, CURVE_INCREMENT / 2, CURVE_INCREMENT
        least = CURVE_MIN_INCREMENT if rotation is not None else 1e-6
        f.write(f"*STEP, INC={increments}\n*STATIC\n{initial}, 1.0, {least}, "
                f"{max_increment}\n")
        # with the first yielding beside the holes the iterations go up and down: shorter
        # increments do not help, more iterations do
        f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n20, 22, 9, 45, 30, 4, 0, 10\n")
        ref, rot = end["LOADREF"], end["LOADROT"]
        if rotation is not None:  # the loaded end turns (sagging, as a positive M)
            f.write(f"*BOUNDARY\n{rot}, 2, 2, {-rotation:.6e}\n")
        else:
            f.write("*CLOAD\n")
            for node, dof, value in ((ref, 1, -loads.P), (ref, 2, loads.Vw),
                                     (ref, 3, -loads.V), (rot, 2, -loads.M), (rot, 3, loads.Mw)):
                if value:
                    f.write(f"{node}, {dof}, {value:.6e}\n")
        f.write("*NODE PRINT, NSET=BOLTREF\nU\n*NODE PRINT, NSET=LOADREF\nU\n"
                "*NODE PRINT, NSET=FIXREF\nRF\n")
        if m.sections:
            f.write("*NODE PRINT, NSET=SECTIONS\nU\n")
        if m.ties:
            f.write("*NODE PRINT, NSET=WELDNODES\nU\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- results
@dataclass
class FemResult:
    """What the checks and the report need from one CalculiX run."""

    converged: bool
    fraction: float
    """Fraction of the load reached."""
    bolt_forces: list[float]
    """Shear of each bolt from the Part 7 law [N] (order of ``SpliceModel.bolts``)."""
    bolt_deformations: list[float]
    """Shear deformation of each bolt [mm]."""
    rotation: float
    """Strong-axis rotation of the splice [rad]: the upper (right) measuring section
    relative to the lower (left) one, a quarter of a depth past the plates."""
    shortening: float
    """Approach of the two measuring sections along the member [mm] (shortening
    positive)."""
    member_peeq: float
    plate_peeq: float
    seconds: float = 0.0
    increments: int = 0
    weld_forces: list = field(default_factory=list)
    """Force of each ``WeldLine`` of the model, (Fx, Fy, Fz) [N]: what the plate (or
    the upper member) pulls from the member (or the lower one)."""
    rib_peeq: float = 0.0
    """Largest element-mean plastic strain of the stiffeners of a butt plate."""

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def bolt_shears(u: dict, m: SpliceModel) -> list[float]:
    """Shear deformation of each bolt: the slip of the plate side of its cube relative
    to the member side, across the bolt."""
    n = len(m.nodes)
    out = []
    for k, b in enumerate(m.bolts):
        base = n + BOLT_NODES * k
        um, up = u.get(base + 1), u.get(base + 3)
        if um is None or up is None:
            out.append(0.0)
            continue
        slip = np.asarray(up[:3]) - np.asarray(um[:3])
        a = np.array(b.frame[2])
        out.append(float(np.linalg.norm(slip - slip.dot(a) * a)))
    return out


def _peeq(frd: dict, m: SpliceModel) -> tuple[float, float, float]:
    n = len(m.nodes)
    peeq = np.zeros(n)
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= n
        peeq[ids[keep] - 1] = values[keep][:, 0]
    near = m.members[~m.elastic]
    member = float(peeq[near - 1].mean(axis=1).max()) if len(near) else 0.0
    plates = [c for c in (m.flange_plates, m.web_plates) if len(c)]
    plate = max((float(peeq[c - 1].mean(axis=1).max()) for c in plates), default=0.0)
    ribs = float(peeq[m.ribs - 1].mean(axis=1).max()) if len(m.ribs) else 0.0
    return member, plate, ribs


def read_result(base: Path, m: SpliceModel, run, method: Method = Method.LRFD) -> FemResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    defs = bolt_shears(dat.get("displacements/BOLTREF", {}), m)
    forces = [bolt_force(design_strength(b.r_ult, method), d) for b, d in zip(m.bolts, defs)]
    rotation, shortening = section_motion(dat.get("displacements/SECTIONS", {}), m)
    member, plate, ribs = _peeq(read_frd(base.with_suffix(".frd")), m)
    welds = weld_forces(dat.get("displacements/WELDNODES", {}), m)
    return FemResult(run.converged, run.step_time if run.step else 0.0, forces, defs,
                     rotation, shortening, member, plate, run.seconds, run.increments, welds,
                     ribs)


def weld_forces(u: dict, m: SpliceModel) -> list[tuple[float, float, float]]:
    """Resultant of the springs of each weld line, k Σ(u_a − u_b)."""
    k = tie_stiffness(m)
    out = []
    for wl in m.welds:
        total = np.zeros(3)
        for a, b in wl.pairs:
            if a in u and b in u:
                total += np.asarray(u[a][:3]) - np.asarray(u[b][:3])
        out.append(tuple(float(v) for v in k * total))
    return out


def section_motion(u: dict, m: SpliceModel) -> tuple[float, float]:
    """(rotation [rad], shortening [mm]) of the splice from the displacements along the
    member of the flanges at the two measuring sections: each section turns by
    (u_bottom − u_top)/arm; the rotation of the splice is the difference, the
    shortening the approach of the centres."""
    if not u or len(m.sections) != 4:
        return 0.0, 0.0

    def mean(ids) -> float:
        values = [u[i][0] for i in ids if i in u]
        return float(np.mean(values)) if values else 0.0

    lt, lb, ut, ub = (mean(ids) for ids in m.sections)
    theta_l = (lb - lt) / m.arms[0]
    theta_u = (ub - ut) / m.arms[1]
    return float(theta_u - theta_l), float((lt + lb) / 2 - (ut + ub) / 2)


def _turn(points: np.ndarray, column: bool) -> np.ndarray:
    """A column stands up: x (its axis) becomes z, as in :mod:`sp_scene`."""
    if not column:
        return points
    x, y, z = points.T
    return np.column_stack([-z, y, x])


def write_vtu(path: Path, m: SpliceModel, frd: Path | None) -> Path:
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    blocks_ = [(m.lower, LOWER), (m.upper, UPPER), (m.flange_plates, FLANGE_PLATES),
               (m.web_plates, WEB_PLATES), (m.ribs, RIBS)]
    conn = np.vstack([c for c, _ in blocks_ if len(c)]) - 1
    part = np.concatenate([np.full(len(c), p) for c, p in blocks_ if len(c)])
    near = np.concatenate([~m.elastic, np.ones(len(m.flange_plates) + len(m.web_plates)
                                                + len(m.ribs), bool)]).astype(int)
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

        fields["U"] = _turn(nodal("DISP", 3), m.column)
        fields["von_Mises"] = von_mises(nodal("STRESS", 6))
        fields["PEEQ"] = nodal("PE", 1)[:, 0]
    with path.open("w") as f:
        f.write('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" '
                'byte_order="LittleEndian">\n<UnstructuredGrid>\n')
        f.write(f'<Piece NumberOfPoints="{n}" NumberOfCells="{len(conn)}">\n<Points>\n')
        _array(f, "Points", _turn(m.nodes, m.column), "%.6f")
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
def _bolt_check(kind: str, res: FemResult, m: SpliceModel, ed: Edition, combo: str,
                method: Method) -> CheckResult | None:
    """The most loaded bolt of a group: its shear from the FEM against the available
    strength of one bolt (φ R_ult or R_ult/Ω). The law of each bolt reaches that strength
    at Δ_max = 0.34 in. and stays there; past Δ_max the demand grows with Δ/Δ_max, so a
    bolt that ruptures shows a ratio above one."""
    idx = [i for i, b in enumerate(m.bolts) if b.kind == kind]
    if not idx:
        return None
    worst = max(idx, key=lambda i: res.bolt_deformations[i])
    clause = f"{ed.aisc} J3.7, J3.10; AISC Manual Parte 7; FEM"
    c = _calc(method, combo)
    rn = c.step(r"R_{ult}", r"\min(n_s F_{nv}A_b h_f,\ k\,d\,t\,F_u)", m.bolts[worst].r_ult,
                Kind.FORCE, f"{ed.aisc} J3.7, J3.10, J5.2")
    cap = c.available(rn, BOLT_RESISTANCE, Kind.FORCE, f"{ed.aisc} J3.7", "R_{ult}")
    delta = c.step(r"\Delta", "FEM", res.bolt_deformations[worst], Kind.LENGTH, "FEM")
    c.step(r"\Delta_{max}", "0.34 in", DELTA_MAX, Kind.LENGTH, "AISC Manual Parte 7")
    if delta <= DELTA_MAX:
        demand = c.step("r_u", r"\phi R_{ult}(1 - e^{-10\Delta})^{0.55}", res.bolt_forces[worst],
                        Kind.FORCE, "AISC Manual Parte 7")
    else:
        demand = c.step("r_u", r"\phi R_{ult}\,\Delta/\Delta_{max}", cap * delta / DELTA_MAX,
                        Kind.FORCE, "FEM")
    return c.result(f"splice.fem_{kind}_bolt", clause, demand, cap, Kind.FORCE)


GROOVE_CJP = Resistance(0.90, 1.67)
"""CJP groove weld in tension: the base metal yields (Table J2.5)."""
GROOVE_PJP = Resistance(0.80, 1.88)
"""PJP groove weld in tension normal to its axis: the weld metal (Table J2.5)."""


def _weld_checks(res: FemResult, m: SpliceModel, ed: Edition, combo: str,
                 method: Method) -> list[CheckResult]:
    """The most loaded fillet of the plates (directional strength, J2.4) and the most
    loaded flange groove weld, from the forces of the weld springs."""
    out = []
    fillets = []
    butt = []
    for wl, (fx, fy, fz) in zip(m.welds, res.weld_forces):
        if wl.kind == "butt" and wl.length > 0:  # x normal to the weld, tension only
            butt.append(fillet_weld_line(fx / wl.length, math.hypot(fy, fz) / wl.length,
                                         wl.size, wl.FEXX, 1, ed, method, combo))
            continue
        if wl.kind == "groove" or wl.length <= 0:
            continue
        if wl.kind == "fillet":  # along x: the force along the weld is shear
            shear, normal = fx, math.hypot(fy, fz)
        else:  # across the plate end: along y
            shear, normal = fy, math.hypot(fx, fz)
        r = fillet_weld_line(normal / wl.length, shear / wl.length, wl.size, wl.FEXX, 1, ed,
                             method, combo)
        fillets.append(r)
    if fillets:
        worst = max(fillets, key=lambda r: r.ratio)
        out.append(worst.model_copy(update={"id": "splice.fem_fillet_weld",
                                            "text_id": "check.splice.fem_fillet_weld"}))
    if butt:
        worst = max(butt, key=lambda r: r.ratio)
        out.append(worst.model_copy(update={"id": "splice.fem_butt_weld",
                                            "text_id": "check.splice.fem_butt_weld"}))
    grooves = [(wl, f) for wl, f in zip(m.welds, res.weld_forces) if wl.kind == "groove"]
    if grooves:
        wl, (fx, _, _) = max(grooves, key=lambda g: g[1][0])
        c = _calc(method, combo)
        T = c.step("T", r"\text{FEM: tracción en la soldadura del ala}", max(fx, 0.0),
                   Kind.FORCE, "FEM")
        if wl.size > 0:  # PJP: the weld metal on the effective throat
            clause = f"{ed.aisc} Tabla J2.5 (PJP)"
            rn = c.step("R_n", r"0.6 F_{EXX} E\,b", 0.6 * wl.FEXX * wl.size * wl.length,
                        Kind.FORCE, clause)
            cap = c.available(rn, GROOVE_PJP, Kind.FORCE, clause)
        else:  # CJP: the base metal of the flange
            clause = f"{ed.aisc} Tabla J2.5 (CJP)"
            rn = c.step("R_n", r"F_y\,b_f t_f", wl.Fy * wl.area, Kind.FORCE, clause)
            cap = c.available(rn, GROOVE_CJP, Kind.FORCE, clause)
        out.append(c.result("splice.fem_groove_weld", clause, T, cap, Kind.FORCE))
    return out


def fem_checks(splice, res: FemResult, m: SpliceModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    label = f"{combo} · FEM"
    out = [c for c in (_bolt_check("flange", res, m, ed, label, method),
                       _bolt_check("web", res, m, ed, label, method)) if c is not None]
    if res.weld_forces:
        out += _weld_checks(res, m, ed, label, method)
    if len(m.flange_plates) or len(m.web_plates):
        out.append(_strain("splice.fem_plate_strain", res.plate_peeq, strain_limit, label))
    if len(m.ribs):
        out.append(_strain("splice.fem_stiffener_strain", res.rib_peeq, strain_limit, label))
    out.append(_strain("splice.fem_member_strain", res.member_peeq, strain_limit, label))
    if not res.converged:
        out.append(unconverged("splice.fem_converged", res.fraction, label, method))
    return out


# ------------------------------------------------------------------------- solve
@dataclass
class FemSide:
    """FEM of one combination (the name keeps the shape of the other connections)."""

    side: str
    combo: str
    results: FemResult
    model: SpliceModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def solve_combination(splice, combo, workdir: str | Path, *, ed: Edition = CURRENT,
                      ccx: str | None = None, threads: int | None = None,
                      reuse: bool = True, cancel=None, progress=None, fast: bool = False,
                      size: float | None = None, strain_limit: float = STRAIN_LIMIT,
                      started=None, settings=None) -> list[FemSide]:
    """Solve one combination (``splice_project.Combination``) with CalculiX.
    ``settings`` (``model.MeshSettings``) gives the element size next to the holes when
    it sets one."""
    import json

    from openfemconex.i18n import tr
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    if isinstance(splice, EndPlateSplice):  # the half model of the end-plate engine
        from openfemconex import end_plate_fem
        from openfemconex.model import MeshSettings

        return end_plate_fem.solve_combination(
            splice.mc, combo, workdir, ed=ed, ccx=ccx, threads=threads, reuse=reuse,
            cancel=cancel, progress=progress, fast=fast,
            settings=settings or MeshSettings(fast=fast), strain_limit=strain_limit,
            started=started, symmetric=True)
    if size is None and settings is not None and settings.size_fine:
        size = settings.size_fine

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if not any((combo.V, combo.M, combo.P, combo.Vw, combo.Mw)):
        return []
    stage(tr("Generando la malla"))
    m = build_model(splice, size, fast)
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    stage(tr("Escribiendo el archivo de CalculiX (.inp)"))
    column = m.column
    write_inp(inp, m, FemLoads(combo.name, combo.V, combo.M, combo.P,
                               combo.Vw if column else 0.0, combo.Mw if column else 0.0,
                               combo.method))
    done = workdir / f"{stem}.json"
    if started is not None:
        started(combo.name, workdir / f"{stem}.sta")
    frd = inp.with_suffix(".frd")
    solved = done.exists() and frd.exists() and done.stat().st_mtime >= frd.stat().st_mtime
    if reuse and solved and previous == inp.read_text():
        stage(tr("Los datos no cambiaron: se reutiliza la solución anterior"))
        run = read_run(inp)
    else:
        stage(tr("CalculiX resolviendo"))
        run = run_ccx(inp, threads=threads, executable=ccx, cancel=cancel)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage(tr("Leyendo los resultados"))
    res = read_result(run.base, m, run, combo.method)
    done.write_text(json.dumps(res.to_dict(), indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd)
    side = "columna" if column else "viga"
    return [FemSide(side, combo.name, res, m,
                    fem_checks(splice, res, m, ed, combo.name, combo.method, strain_limit),
                    vtu)]



# ------------------------------------------------------------------------- the curve
CURVE = "Curva momento-giro"
CURVE_INCREMENT = 0.05
"""Largest increment of the curve run (a twentieth of the turn)."""
CURVE_MIN_INCREMENT = 2e-4
"""Smallest increment of the curve run: the curve stops where the model cannot go on."""
CURVE_HARDENING = 0.05
"""Curve run: past the end of the Part 7 law the bolt still gains 5 % of its strength
over 2 Δ_max, so that a splice whose bolts all reach R_ult together keeps a little
stiffness and the turn goes on (a plateau leaves no stiffness against it)."""


def _hardening_tail(curve: list[tuple[float, float]]) -> tuple[float, float]:
    """Last point of the bolt cube's plastic curve for the moment-rotation run."""
    sigma, eps = curve[-1]
    return sigma * (1 + CURVE_HARDENING), eps + 2 * DELTA_MAX / BLOCK / math.sqrt(3)


def section_properties(shape) -> tuple[float, float]:
    """(I, Z) about the strong axis of an I-shape from its plates [mm⁴, mm³]."""
    d, bf, tf, tw = shape.d, shape.bf, shape.tf, shape.tw
    hw = d - 2 * tf
    I = 2 * (bf * tf ** 3 / 12 + bf * tf * ((d - tf) / 2) ** 2) + tw * hw ** 3 / 12
    Z = bf * tf * (d - tf) + tw * hw ** 2 / 4
    return I, Z


@dataclass
class SpliceCurve:
    """Moment-rotation curve of the splice from CalculiX: the loaded end turned with no
    other force (pure moment), the bolts with their nominal strength R_ult (the
    behaviour of the splice, not its design strength). The rotation is the one of the
    splice between the two measuring sections."""

    points: list[tuple[float, float]]
    """(rotation [rad], moment [N·mm]) from (0, 0), one per increment."""
    bolt_deformations: list[float]
    """Largest bolt deformation at each point [mm]."""
    Mp: float
    """Plastic moment of the weaker member, F_y Z [N·mm]."""
    EI: float
    """Flexural stiffness of the weaker member [N·mm²]."""
    length: float
    """Distance between the measuring sections [mm]."""
    converged: bool
    vtu: Path | None = None
    bolt_limit: float = DELTA_MAX
    """Value of ``bolt_deformations`` at which the first bolt breaks: Δ_max [mm] of the
    bolts in shear, or the nominal tensile strength F_nt·A_b [N] of the bolts of an
    end-plate splice (then ``bolt_deformations`` holds the largest bolt tension)."""
    end_plate: bool = False
    """Curve of an end-plate splice (half model, pretensioned bolts in tension)."""

    @property
    def thetas(self) -> list[float]:
        return [t for t, _ in self.points]

    @property
    def theta_bolt(self) -> float | None:
        """Rotation at which the first bolt breaks (``bolt_limit``), None if never."""
        values, thetas, limit = self.bolt_deformations, self.thetas, self.bolt_limit
        for (v0, t0), (v1, t1) in zip(zip(values, thetas), zip(values[1:], thetas[1:])):
            if v0 < limit <= v1:
                return t0 + (t1 - t0) * (limit - v0) / (v1 - v0)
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
            return "rotura del primer perno"
        if self.converged:
            return "fin de la curva"
        if self.M_max >= 0.95 * self.Mp:
            return "momento plástico del miembro"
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
        """K_i over the stiffness of the member between the measuring sections, EI/L:
        1 means the splice is as stiff as the uncut member over that length."""
        return self.K_i * self.length / self.EI if self.EI > 0 else 0.0


def curve_target(m: SpliceModel, Mp: float, EI: float) -> float:
    """Turn of the loaded end for the curve: one and a half times the elastic rotation
    of the members at the plastic moment, plus 0.03 rad for the splice."""
    return 1.5 * Mp * 2 * m.reach / EI + 0.03


def moment_rotation(splice, workdir: str | Path, *, ccx: str | None = None,
                    threads: int | None = None, reuse: bool = True, cancel=None,
                    progress=None, fast: bool = False, size: float | None = None,
                    settings=None, started=None) -> SpliceCurve:
    """Solve the moment-rotation curve (see SpliceCurve)."""
    if isinstance(splice, EndPlateSplice):
        return end_plate_curve(splice, workdir, ccx=ccx, threads=threads, reuse=reuse,
                               cancel=cancel, progress=progress, fast=fast,
                               settings=settings, started=started)
    from openfemconex.model import E_STEEL
    from openfemconex.results import read_dat_history
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    if size is None and settings is not None and settings.size_fine:
        size = settings.size_fine
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_model(splice, size, fast)
    left, right = sp_scene._shapes(splice)
    weak = min((left, right), key=lambda s: s.material.Fy * section_properties(s)[1])
    I, Z = section_properties(weak)
    Mp, EI = weak.material.Fy * Z, E_STEEL * I
    stem = file_stem(CURVE)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    write_inp(inp, m, FemLoads(CURVE), rotation=curve_target(m, Mp, EI))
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
    sections = read_dat_history(dat, "displacements/SECTIONS")
    bolts = read_dat_history(dat, "displacements/BOLTREF")
    fixrot = len(m.nodes) + BOLT_NODES * len(m.bolts) + 2
    points, deformations = [(0.0, 0.0)], [0.0]
    for k, (_, rf) in enumerate(reactions):
        theta, _ = section_motion(sections[k][1] if k < len(sections) else {}, m)
        moment = abs(float(rf[fixrot][1])) if fixrot in rf else 0.0
        points.append((abs(theta), moment))
        defs = bolt_shears(bolts[k][1], m) if k < len(bolts) else []
        deformations.append(max(defs, default=0.0))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd)
    return SpliceCurve(points, deformations, Mp, EI, 2 * m.measure, run.converged, vtu)


END_PLATE_CURVE_FACTOR = 1.2
"""Curve of an end-plate splice: the moment goes up to 1.2 M_p of the beam (the run stops
earlier where the joint cannot take more)."""


def end_plate_curve(splice: EndPlateSplice, workdir: str | Path, *, ccx: str | None = None,
                    threads: int | None = None, reuse: bool = True, cancel=None,
                    progress=None, fast: bool = False, settings=None,
                    started=None) -> SpliceCurve:
    """Moment-rotation curve of an end-plate splice with the half model of the end-plate
    engine (``end_plate_fem.splice_half_model``): the plate bears on the plane of
    symmetry, the bolts are pretensioned (Table J3.1, or the snug-tight share of the
    data) and elastic, and a moment alone grows in steps of 5 % up to 1.2 M_p.

    The rotation of the splice is twice that of the half model at the loaded end of the
    beam stub, a length L_c from the plate: it includes the elastic bending of the beam
    over 2 L_c, the length between the measuring sections. The first bolt breaks when
    its tension (pretension plus the force of its spring once the plate lifts) reaches
    F_nt·A_b."""
    from openconex.core.materials import BOLTS

    from openfemconex import end_plate_fem
    from openfemconex.model import E_STEEL, Loads, MeshSettings
    from openfemconex.results import read_dat_history
    from openfemconex.solve import file_stem, solve

    workdir = Path(workdir)
    settings = settings or MeshSettings(fast=fast)
    model = end_plate_fem.fem_model(splice.mc, pretension=True, symmetric=True)
    model.validate()
    beam = splice.beam
    I, Z = section_properties(beam)
    Mp, EI = beam.material.Fy * Z, E_STEEL * I
    bolt = splice.end_plate.bolt
    capacity = BOLTS[bolt.grade].Fnt * math.pi * bolt.diameter ** 2 / 4
    if started is not None:
        started(CURVE, workdir / f"{file_stem(CURVE)}.sta")
    res = solve(model, Loads(My=-END_PLATE_CURVE_FACTOR * Mp, name=CURVE), workdir,
                settings=settings, ccx=ccx, threads=threads, reuse=reuse, cancel=cancel,
                progress=progress, max_increment=CURVE_INCREMENT, history=True,
                min_increment=1e-3, retry=False)
    dat = workdir / f"{file_stem(CURVE)}.dat"
    table = read_dat_history(dat, "displacements/LOADNODES")
    ground = dict(read_dat_history(dat, "forces/ANCHORGND"))
    rot_node = max(table[-1][1]) if table else 0  # the rotation node of the rigid body
    T0 = model.bolt_pretension
    rows = []  # (time, beam-end rotation, largest bolt tension)
    for t, n in table:
        if rot_node not in n:
            continue
        rf = ground.get(t, {})
        tension = max((T0 - float(v[2]) for v in rf.values()), default=T0)
        rows.append((t, -float(n[rot_node][1]), tension))
    if T0 > 0 and rows:
        # the first step only pretensions the bolts: the curve starts from its end
        t0, b0, _ = rows[0]
        rows = rows[1:]
        total = max((t for t, *_ in rows), default=0.0) > 1.0 + 1e-9
        rows = [(t - 1.0 if total else t, b - b0, f) for t, b, f in rows]
    target = END_PLATE_CURVE_FACTOR * Mp
    points, tensions = [(0.0, 0.0)], [T0]
    for time, rot, tension in rows:
        if time <= 0 or time * target <= points[-1][1] + 1e-9:
            continue
        points.append((2 * abs(rot), time * target))
        tensions.append(tension)
    return SpliceCurve(points, tensions, Mp, EI, 2 * model.Lc, res.converged,
                       workdir / f"{file_stem(CURVE)}.vtu", bolt_limit=capacity,
                       end_plate=True)


def curve_figure(curve: SpliceCurve, path: str | Path, units=None,
                 size: tuple[float, float] = (6.4, 4.2)) -> Path:
    """PNG of the curve with the plastic moment of the member and the rupture of the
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
                   label=tr("momento plástico del miembro M_p"))
        if curve.theta_bolt is not None:
            ax.axvline(1000 * curve.theta_bolt, color="#d03040", lw=1,
                       label=tr("rotura del primer perno {t} rad",
                                t=f"{curve.theta_bolt:.4f}"))
        ax.set_xlabel(tr("Giro del empalme [mrad]"))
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


def curve_blocks(curve: SpliceCurve, units, figure: str = "") -> list:
    """Report blocks of the curve: what limits it, M_u against M_p and the stiffness."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    rows = [["Momento máximo de la curva", fmt(curve.M_max, Kind.MOMENT, units)],
            [tr("Momento alcanzado M_u ({limit})", limit=tr(curve.limit)),
             fmt(curve.M_u, Kind.MOMENT, units)],
            ["Momento plástico del miembro más débil M_p", fmt(curve.Mp, Kind.MOMENT, units)],
            ["M_u / M_p", f"{curve.M_u / curve.Mp:.2f}" if curve.Mp > 0 else "—"],
            ["Giro con la rotura del primer perno", f"{curve.theta_bolt:.4f} rad"
             if curve.theta_bolt is not None else "no se alcanza"],
            ["Rigidez inicial K_i (secante a M_p/3)", fmt(curve.K_i, Kind.MOMENT, units)
             + " / rad"],
            ["K_i · L / EI (L entre las secciones de medida; 1 = miembro sin cortar)",
             f"{curve.stiffness_ratio:.2f}"]]
    note = ("Giro del empalme bajo momento puro, con los pernos pretensados y elásticos; "
            "el primer perno se rompe cuando su tracción llega a la resistencia nominal "
            "F_nt·A_b (el comportamiento del empalme, no su resistencia de diseño). Modelo "
            "de media unión: el giro es el doble del de una placa sobre el plano de "
            "simetría, medido a L_c de la placa en cada pieza; incluye la flexión elástica "
            "de la viga en ese tramo. La viga del modelo es elástica: un M_u mayor que M_p "
            "indica que la unión es más resistente que la viga." if curve.end_plate else
            "Giro del empalme bajo momento puro, con los pernos a su resistencia "
            "nominal R_ult (el comportamiento del empalme, no su resistencia de "
            "diseño). El giro se mide entre dos secciones a d/4 más allá de las "
            "cubreplacas; incluye la flexión elástica de los miembros en ese tramo.")
    out = [("h2", CURVE),
           ("p", note, "note"),
           ("table", ["Resultado", "Valor"], rows, {1})]
    if not curve.converged:
        out.append(("p", "La curva se detuvo antes del giro previsto: el último punto es el "
                         "último incremento resuelto.", "ng"))
    if figure:
        out.append(("figs", "Curva momento-giro", [(CURVE, figure)], False))
    return out
