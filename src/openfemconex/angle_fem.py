# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a bolted splice of single or double angles.

The model reproduces the load path the analytic checks assume, with nothing but the
splice in it:

* the **two members** (one angle, or the two angles of a 2L, on each side of the joint),
  hexahedra (C3D8I, one element through the thickness) on tensor grids, from the joint
  to two leg lengths past the splice. The members touch only through the splice
  elements; past a quarter of a leg beyond the plates they stay elastic: the model is
  about the splice, not about the members away from it;
* the **splice elements**: the plates on the outer faces of the legs, the central plate
  between the backs of a 2L (the fillers are not meshed: they reduce the bolt strength as
  in §J5.2) or the nested splice angle in the inner corner;
* the **bolts**: as in the beam splice (:mod:`splice_fem`), each bolt is a small cube of
  a "bolt material" sheared between the steel around the hole in the angle and that around the
  hole in the splice element (:mod:`.holes`), whose shear follows the load-
  deformation law of AISC Manual Part 7 with the available strength of one bolt (shear
  of one plane, reduced for fillers, and bearing on the angle and on the element). A
  central-plate bolt in double shear is one cube for each angle. A stiff spring along
  the bolt holds the plies together;
* the far end of member A is fixed; the far end of member B is a rigid section that
  carries the forces of the combination at the centroid of the member, with the end
  moments that give M_y and M_z at the joint line (N, V and M are the forces at the
  joint, as in the analytic checks).

Axes as in :mod:`angle_scene`: x along the member (joint at x = 0, member A at x < 0),
y along the horizontal legs, z along the vertical legs. Units: N, mm.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.splice.angle import AngleSplice
from openconex.connections.splice.splice import filler_factor
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.units import Kind

from openfemconex import angle_scene
from openfemconex.checks import CURRENT, Edition, _calc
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
from openfemconex.splice_fem import _set
from openfemconex.verdict import unconverged

__all__ = ["AngleModel", "FemLoads", "FemResult", "FemSide", "build_model", "fem_checks",
           "solve_combination", "write_inp"]

EPS = 1e-3
MEMBER_A, MEMBER_B, ELEMENTS = 1, 2, 3
"""Part numbers (cell data ``part`` of the .vtu): member A, member B and the splice
elements (plates or splice angles)."""
BOLT_NODES = 12
"""Extra nodes of each bolt: member ref, member rot, element ref, element rot and the 8
corners of the cube (the first 4 on the member side)."""
_CUBE = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
         (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
"""Corners of the cube as (u, v, a) signs, a along the bolt from the member to the
element, in the C3D8 order."""


@dataclass
class Bolt:
    leg: str
    """``v`` or ``h``."""
    center: tuple[float, float, float]
    """Centre of the cube: on the bolt axis, at the faying face of the angle."""
    frame: tuple[tuple[float, float, float], ...]
    """(u, v, a): a along the bolt from the angle towards the element."""
    member: np.ndarray
    """Nodes under the head in the angle leg."""
    element: np.ndarray
    """Nodes under the head in the splice element."""
    r_ult: float
    """Nominal strength of the bolt in this shear plane [N]: shear or bearing."""
    side: int
    """−1 on member A, +1 on member B."""
    diameter: float = 0.0

    @property
    def axis_dof(self) -> int:
        return int(np.argmax(np.abs(self.frame[2]))) + 1


@dataclass
class AngleModel:
    """Mesh, sets and data of the CalculiX model of one angle splice."""

    nodes: np.ndarray
    member_a: np.ndarray
    """Connectivity (one-based node ids) of the hexahedra of member A."""
    member_b: np.ndarray
    elements: np.ndarray
    """Hexahedra of the plates or splice angles."""
    elastic: np.ndarray
    """Mask over ``vstack(member_a, member_b)``: the cells kept elastic."""
    bolts: list[Bolt]
    fixed_end: np.ndarray
    loaded_end: np.ndarray
    size: float
    steel_a: Steel
    steel_b: Steel
    element_steel: Steel
    reach: float
    """Distance from the joint to each far end [mm]."""
    centroid: tuple[float, float]
    """(y, z) of the member centroid, where the loads act."""
    sections: tuple = ()
    """Nodes of member A and of member B at the measuring sections, a quarter of a leg
    past the splice: their mean axial displacements give the elongation of the
    splice."""
    measure: float = 0.0
    """|x| of the measuring sections [mm]."""
    area: float = 1.0
    """Area of the member (both angles of a 2L) [mm²]."""

    @property
    def members(self) -> np.ndarray:
        return np.vstack([self.member_a, self.member_b])


# ------------------------------------------------------------------------- the mesh
def _bearing_k(s: AngleSplice) -> float:
    return 2.4 if s.deformation_considered else 3.0


def _mirror(lines: list[float]) -> list[float]:
    return sorted(-v for v in lines)


def build_model(s: AngleSplice, size: float | None = None, fast: bool = False) -> AngleModel:
    """Hexahedra of the two members and of the splice elements, the bolts with their
    holes and the two far ends."""
    legs = dict(s.legs())
    bolt = next(iter(legs.values())).bolt
    d = bolt.diameter
    h = size or max(hole_diameter(d) / 2.0, 6.0)
    if fast:
        h *= 1.6
    r = hole_diameter(d) / 2
    a_, b_ = s.member_a, s.member_b
    g = s.joint_gap / 2
    y0 = s.back_gap / 2 if s.kind.double else 0.0
    signs = [1.0, -1.0] if s.kind.double else [1.0]
    leg_max = max(a_.leg_v, a_.leg_h)
    half = angle_scene.plate_length(s)
    fine = half + leg_max / 4
    reach = fine + 2 * leg_max
    t_max = max(a_.t, b_.t)
    nested = s.kind.nested
    sa = s.splice_angle
    points = angle_scene.bolt_points(s)

    # ------------------------------------------------------------- grid lines
    xkeys = [g, fine]
    for _, sp in legs.items():
        xkeys += [g + sp.lev_member + sp.length]
    xkeys += [abs(x) + f * r for _, x, _, _ in points for f in (-1, 0, 1)]
    xs_b = _lines(xkeys, g, fine, h) + _graded(fine, reach, 1.5 * h, largest=max(4 * h,
                                                                                 leg_max / 4))
    xs_a = _mirror(xs_b)
    if g > EPS:
        mid = _lines([], -g, g, h)
    else:
        mid = [0.0]
    ykeys = [0.0]
    zkeys = [0.0]
    for m in (a_, b_):
        zkeys += [m.t, m.leg_v]
        for sg in signs:
            ykeys += [sg * y0, sg * (y0 + m.t), sg * (y0 + m.leg_h)]
    for leg, sp in legs.items():
        lines = [sp.gage + i * sp.gage2 for i in range(sp.lines)]
        if nested:
            assert sa is not None
            for sg in signs:
                ykeys += [sg * (y0 + t_max), sg * (y0 + t_max + sa.t),
                          sg * (y0 + t_max + sa.leg_h)]
            zkeys += [t_max, t_max + sa.t, t_max + sa.leg_v]
        else:
            lo = sp.gage - sp.plate_edge
            hi = lo + sp.width
            if leg == "v":
                zkeys += [lo, hi]
                if s.central("v"):
                    ykeys += [-sp.thickness / 2, sp.thickness / 2]
                else:
                    for sg in signs:
                        ykeys.append(sg * (y0 - sp.thickness))
            else:
                zkeys.append(-sp.thickness)
                for sg in signs:
                    ykeys += [sg * (y0 + lo), sg * (y0 + hi)]
        for u in lines:
            if leg == "v":
                zkeys += [u - r, u, u + r]
            else:
                for sg in signs:
                    ykeys += [sg * (y0 + u + f * r) for f in (-1, 0, 1)]
    ylo, yhi = min(ykeys), max(ykeys)
    zlo, zhi = min(zkeys), max(zkeys)
    ys = _lines(ykeys, ylo, yhi, h)
    zs = _lines(zkeys, zlo, zhi, h)
    nodes: list = []

    # ------------------------------------------------------------- members
    def angle_cell(m, cy: float, cz: float) -> bool:
        for sg in signs:
            u = sg * cy - y0
            if 0 < u < m.t and 0 < cz < m.leg_v:
                return True
            if 0 < u < m.leg_h and 0 < cz < m.t:
                return True
        return False

    grid_a = _Grid(nodes, len(nodes) + 1)
    grid_a.fill(xs_a, ys, zs, lambda cx, cy, cz: angle_cell(a_, cy, cz))
    grid_b = _Grid(nodes, len(nodes) + 1)
    grid_b.fill(xs_b, ys, zs, lambda cx, cy, cz: angle_cell(b_, cy, cz))

    # ------------------------------------------------------------- splice elements
    element_grids: dict[tuple[str, float], _Grid] = {}

    def span(L: float) -> list[float]:
        a = [v for v in xs_b if v <= g + L + EPS]
        b = [v for v in xs_a if v >= -g - L - EPS]
        return sorted(set(a) | set(mid) | set(b))

    for leg, sp in legs.items():
        L = sp.lev_member + sp.length
        xe = span(L)
        if nested:
            assert sa is not None
            for sg in signs:
                key = ("n", sg)
                if key in element_grids:
                    continue
                grid = _Grid(nodes, len(nodes) + 1)

                def nested_cell(cx, cy, cz, sg=sg):
                    u = sg * cy - y0 - t_max
                    w = cz - t_max
                    return (0 < u < sa.t and 0 < w < sa.leg_v) or \
                        (0 < u < sa.leg_h and 0 < w < sa.t)

                grid.fill(xe, ys, zs, nested_cell)
                element_grids[key] = grid
            continue
        lo = sp.gage - sp.plate_edge
        hi = lo + sp.width
        tp = sp.thickness
        if s.central(leg):
            grid = _Grid(nodes, len(nodes) + 1)
            grid.fill(xe, ys, zs, lambda cx, cy, cz: abs(cy) < tp / 2 and lo < cz < hi)
            element_grids[("c", 0.0)] = grid
            continue
        for sg in signs:
            grid = _Grid(nodes, len(nodes) + 1)
            if leg == "v":
                grid.fill(xe, ys, zs, lambda cx, cy, cz, sg=sg:
                          y0 - tp < sg * cy < y0 and lo < cz < hi)
            else:
                grid.fill(xe, ys, zs, lambda cx, cy, cz, sg=sg:
                          -tp < cz < 0 and y0 + lo < sg * cy < y0 + hi)
            element_grids[(leg, sg)] = grid
    coords = np.array(nodes, dtype=float)

    # ------------------------------------------------------------- holes and bolts
    tol = r + EDGE

    def ids_of(grid: _Grid) -> np.ndarray:
        return np.array(sorted(grid.ids.values()), dtype=int)

    def hole(ids: np.ndarray, x: float, leg: str, u: float, band: tuple[float, float],
             sg: float) -> np.ndarray:
        """Nodes of ``ids`` within the hole at (x, u) of ``leg`` and inside ``band``
        across the leg (y for a vertical leg, z for a horizontal one)."""
        c = coords[ids - 1]
        keep = np.abs(c[:, 0] - x) <= tol
        if leg == "v":
            keep &= np.abs(c[:, 2] - u) <= tol
            across = sg * c[:, 1]
        else:
            keep &= np.abs(sg * c[:, 1] - u) <= tol
            across = c[:, 2]
        keep &= (across >= band[0] - EPS) & (across <= band[1] + EPS)
        return ids[keep]

    k = _bearing_k(s)
    ids_a, ids_b = ids_of(grid_a), ids_of(grid_b)
    bolts: list[Bolt] = []
    for leg, x, y, z in points:
        sp = legs[leg]
        side = 1 if x > 0 else -1
        m = b_ if side > 0 else a_
        mids = ids_b if side > 0 else ids_a
        steel_fu = m.Fu
        t_el = s.element_thickness(leg)
        el_fu = s.element_material(leg)[1]
        filler = s.filler("b" if side > 0 else "a", leg)
        shear = sp.bolt.Fnv * sp.bolt.area * filler_factor(filler, s.filler_developed)
        if leg == "v" and s.central("v"):
            sides = signs
            el_bearing = k * d * t_el * el_fu / 2
        else:
            sides = [-1.0 if s.kind.double and y < 0 else 1.0]
            el_bearing = k * d * t_el * el_fu
        for sg in sides:
            u = z if leg == "v" else sg * y - y0
            u_abs = u if leg == "v" else y0 + u
            r_ult = min(shear, k * d * m.t * steel_fu, el_bearing)
            if leg == "v":
                member = hole(mids, x, "v", u, (y0, y0 + m.t), sg)
                if nested:
                    a_dir = (0.0, sg, 0.0)
                    center = (x, sg * (y0 + m.t), z)
                    el_ids = ids_of(element_grids[("n", sg)])
                    element = hole(el_ids, x, "v", u, (y0 + t_max, y0 + t_max + sa.t), sg)
                elif s.central("v"):
                    a_dir = (0.0, -sg, 0.0)
                    center = (x, sg * y0, z)
                    el_ids = ids_of(element_grids[("c", 0.0)])
                    element = hole(el_ids, x, "v", u, (-sp.thickness / 2, sp.thickness / 2),
                                   sg)
                else:
                    a_dir = (0.0, -sg, 0.0)
                    center = (x, sg * y0, z)
                    el_ids = ids_of(element_grids[("v", sg)])
                    element = hole(el_ids, x, "v", u, (y0 - sp.thickness, y0), sg)
            else:
                member = hole(mids, x, "h", u_abs, (0.0, m.t), sg)
                if nested:
                    a_dir = (0.0, 0.0, 1.0)
                    center = (x, sg * u_abs, m.t)
                    el_ids = ids_of(element_grids[("n", sg)])
                    element = hole(el_ids, x, "h", u_abs, (t_max, t_max + sa.t), sg)
                else:
                    a_dir = (0.0, 0.0, -1.0)
                    center = (x, sg * u_abs, 0.0)
                    el_ids = ids_of(element_grids[("h", sg)])
                    element = hole(el_ids, x, "h", u_abs, (-sp.thickness, 0.0), sg)
            if not len(member) or not len(element):
                raise RuntimeError(f"agujero sin nodos en {(x, y, z)}")
            ua = np.array(a_dir)
            uu = np.array((1.0, 0.0, 0.0))
            vv = np.cross(ua, uu)
            frame = (tuple(uu), tuple(float(v) for v in vv), a_dir)
            bolts.append(Bolt(leg, center, frame, member, element, r_ult, side, d))

    # ------------------------------------------------------------- ends and sections
    fixed = ids_a[np.abs(coords[ids_a - 1, 0] + reach) < EPS]
    loaded = ids_b[np.abs(coords[ids_b - 1, 0] - reach) < EPS]
    sections = (ids_a[np.abs(coords[ids_a - 1, 0] + fine) < EPS],
                ids_b[np.abs(coords[ids_b - 1, 0] - fine) < EPS])
    cells_a = np.array(grid_a.cells, dtype=int)
    cells_b = np.array(grid_b.cells, dtype=int)
    members = np.vstack([cells_a, cells_b])
    elastic = np.abs(coords[members - 1, 0].mean(axis=1)) > fine
    el_cells = np.array([c for gr in element_grids.values() for c in gr.cells],
                        dtype=int).reshape(-1, 8)
    if s.kind.double:
        centroid = (0.0, b_.centroid[1])
    else:
        centroid = b_.centroid
    if nested:
        assert sa is not None
        el_steel = Steel(sa.Fy, sa.Fu)
    else:
        fy, fu = s.element_material(next(iter(legs)))
        el_steel = Steel(fy, fu)
    m = AngleModel(coords, cells_a, cells_b, el_cells, elastic, bolts, fixed, loaded, h,
                      Steel(a_.Fy, a_.Fu), Steel(b_.Fy, b_.Fu), el_steel, reach, centroid,
                      sections, fine, b_.area * s.angles)
    return _cut_holes(m, d)


def _cut_holes(m: AngleModel, d: float) -> AngleModel:
    """The holes of the bolts in the angles and in the splice elements."""
    parts = {"members": m.members, "elements": m.elements}
    holes = [Hole(part, ids, b.center, b.axis_dof - 1, d, hole_diameter(d)) for b in m.bolts
             for part, ids in (("members", b.member), ("elements", b.element))]
    keep, heads = open_holes(m.nodes, parts, holes)
    in_a, in_b = np.split(keep["members"], [len(m.member_a)])
    m.member_a, m.member_b = m.member_a[in_a], m.member_b[in_b]
    m.elastic = m.elastic[keep["members"]]
    m.elements = m.elements[keep["elements"]]
    under = iter(heads)
    for b in m.bolts:
        b.member, b.element = next(under), next(under)
    return m


# ------------------------------------------------------------------------- the deck
@dataclass(frozen=True)
class FemLoads:
    name: str
    N: float = 0.0
    """Axial force [N], tension positive."""
    Vy: float = 0.0
    Vz: float = 0.0
    My: float = 0.0
    """∫σ z dA [N·mm]."""
    Mz: float = 0.0
    """∫σ y dA [N·mm]."""
    method: Method = Method.LRFD


def _cube(b: Bolt) -> list[np.ndarray]:
    """Corners of the block of bolt material: four at the face of the member, four behind it."""
    c, (u, v, a) = np.array(b.center), (np.array(e) for e in b.frame)
    return [c + BLOCK / 2 * (su * u + sv * v + (sa + 1) * a) for su, sv, sa in _CUBE]


def write_inp(path: str | Path, m: AngleModel, loads: FemLoads, *, increments: int = 200,
              initial: float = 0.1, max_increment: float = 0.2,
              elongation: float | None = None, hardening=None) -> Path:
    """The CalculiX deck of one combination. With ``elongation`` it is the deck of the
    force-elongation curve: the bolts with their nominal strength R_ult, no forces, and
    the loaded end pulled by ``elongation`` [mm] along the member (every increment
    printed). ``hardening`` (a function of the bolt curve) adds a tail to the bolt law."""
    from openfemconex.inp import _material

    path = Path(path)
    n = len(m.nodes)
    extra = n
    yc, zc = m.centroid
    with path.open("w") as f:
        f.write("** OpenFEMConex: angle splice\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
        refs = []
        for b in m.bolts:
            ids = list(range(extra + 1, extra + BOLT_NODES + 1))
            c = b.center
            for _ in range(4):
                extra += 1
                f.write(f"{extra}, {c[0]:.5f}, {c[1]:.5f}, {c[2]:.5f}\n")
            for p in _cube(b):
                extra += 1
                f.write(f"{extra}, {p[0]:.5f}, {p[1]:.5f}, {p[2]:.5f}\n")
            refs.append(ids)
        end = {}
        for name, x, y, z in (("FIXREF", -m.reach, yc, zc), ("FIXROT", -m.reach, yc, zc),
                              ("LOADREF", m.reach, yc, zc), ("LOADROT", m.reach, yc, zc)):
            extra += 1
            end[name] = extra
            f.write(f"{extra}, {x:.5f}, {y:.5f}, {z:.5f}\n")
        eid = 0
        na = len(m.member_a)
        sets = (("NEARA", m.member_a[~m.elastic[:na]]), ("NEARB", m.member_b[~m.elastic[na:]]),
                ("FAR", m.members[m.elastic]), ("ELEMENTS", m.elements))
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
        for dof in (1, 2, 3):  # the plies stay in contact: no relative tilt
            pairs = [ids for b, ids in zip(m.bolts, refs) if b.axis_dof != dof]
            if pairs:
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=TILT{dof}\n")
                for ids in pairs:
                    eid += 1
                    f.write(f"{eid}, {ids[1]}, {ids[3]}\n")
        for b, ids in zip(m.bolts, refs, strict=True):
            corners = list(zip(ids[4:], _cube(b), strict=True))
            for plies, ref, rot, block in (([b.member], ids[0], ids[1], corners[:4]),
                                           ([b.element], ids[2], ids[3], corners[4:])):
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
        for name, steel in (("STEELA", m.steel_a), ("STEELB", m.steel_b),
                            ("ELSTEEL", m.element_steel)):
            _material(f, name, steel.E, steel.nu, steel.plastic_curve())
        _material(f, "ELASTIC", m.steel_a.E, m.steel_a.nu)
        f.write("*SOLID SECTION, ELSET=NEARA, MATERIAL=STEELA\n\n")
        f.write("*SOLID SECTION, ELSET=NEARB, MATERIAL=STEELB\n\n")
        if m.elastic.any():
            f.write("*SOLID SECTION, ELSET=FAR, MATERIAL=ELASTIC\n\n")
        f.write("*SOLID SECTION, ELSET=ELEMENTS, MATERIAL=ELSTEEL\n\n")
        for k, r in enumerate(laws):
            strength = r if elongation is not None else design_strength(r, loads.method)
            E, curve = bolt_material(strength, BLOCK)
            if hardening is not None:
                curve = curve + [hardening(curve)]
            _material(f, f"BOLTLAW{k + 1}", E, 0.0, curve)
            f.write(f"*SOLID SECTION, ELSET=BOLTS{k + 1}, MATERIAL=BOLTLAW{k + 1}\n\n")
        for dof in (2, 3):
            if any(b.axis_dof == dof for b in m.bolts):
                f.write(f"*SPRING, ELSET=CLAMP{dof}\n{dof}, {dof}\n{K_CLAMP:.6e}\n")
        k_tilt = K_CLAMP * max(b.diameter for b in m.bolts) ** 2 if m.bolts else 0.0
        for dof in (1, 2, 3):
            if any(b.axis_dof != dof for b in m.bolts):
                f.write(f"*SPRING, ELSET=TILT{dof}\n{dof}, {dof}\n{k_tilt:.6e}\n")
        f.write(f"*BOUNDARY\n{end['FIXREF']}, 1, 3\n{end['FIXROT']}, 1, 3\n")
        least = 1e-6
        if elongation is not None:
            from openfemconex.splice_fem import CURVE_INCREMENT, CURVE_MIN_INCREMENT

            initial, max_increment = CURVE_INCREMENT / 2, CURVE_INCREMENT
            least = CURVE_MIN_INCREMENT
        f.write(f"*STEP, INC={increments}\n*STATIC\n{initial}, 1.0, {least}, "
                f"{max_increment}\n")
        f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 30, 15, 4, 0, 10\n")
        ref, rot = end["LOADREF"], end["LOADROT"]
        if elongation is not None:
            f.write(f"*BOUNDARY\n{ref}, 1, 1, {elongation:.6e}\n")
        else:
            f.write("*CLOAD\n")
            # at the far end: the moments that give M_y and M_z at the joint line
            my = loads.My + m.reach * loads.Vz
            mz = -loads.Mz - m.reach * loads.Vy
            for node, dof, value in ((ref, 1, loads.N), (ref, 2, loads.Vy), (ref, 3, loads.Vz),
                                     (rot, 2, my), (rot, 3, mz)):
                if value:
                    f.write(f"{node}, {dof}, {value:.6e}\n")
        f.write("*NODE PRINT, NSET=BOLTREF\nU\n*NODE PRINT, NSET=LOADREF\nU\n"
                "*NODE PRINT, NSET=FIXREF\nRF\n")
        if m.sections:
            f.write("*NODE PRINT, NSET=SECTIONS\nU\n")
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
    """Shear of each bolt cube from the Part 7 law [N] (order of ``AngleModel.bolts``)."""
    bolt_deformations: list[float]
    """Shear deformation of each bolt cube [mm]."""
    elongation: float
    """Elongation of the splice between the two measuring sections [mm]."""
    member_peeq: float
    element_peeq: float
    seconds: float = 0.0
    increments: int = 0

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def bolt_shears(u: dict, m: AngleModel) -> list[float]:
    """Shear deformation of each bolt: slip of the element side of its cube relative to
    the member side, across the bolt."""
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


def elongation(u: dict, m: AngleModel) -> float:
    """Mean axial displacement of the section of member B minus that of member A."""
    if not u or len(m.sections) != 2:
        return 0.0

    def mean(ids) -> float:
        values = [u[i][0] for i in ids if i in u]
        return float(np.mean(values)) if values else 0.0

    return mean(m.sections[1]) - mean(m.sections[0])


def _peeq(frd: dict, m: AngleModel) -> tuple[float, float]:
    n = len(m.nodes)
    peeq = np.zeros(n)
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= n
        peeq[ids[keep] - 1] = values[keep][:, 0]
    near = m.members[~m.elastic]
    member = float(peeq[near - 1].mean(axis=1).max()) if len(near) else 0.0
    element = float(peeq[m.elements - 1].mean(axis=1).max()) if len(m.elements) else 0.0
    return member, element


def read_result(base: Path, m: AngleModel, run, method: Method = Method.LRFD) -> FemResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    defs = bolt_shears(dat.get("displacements/BOLTREF", {}), m)
    forces = [bolt_force(design_strength(b.r_ult, method), d) for b, d in zip(m.bolts, defs)]
    member, element = _peeq(read_frd(base.with_suffix(".frd")), m)
    return FemResult(run.converged, run.step_time if run.step else 0.0, forces, defs,
                     elongation(dat.get("displacements/SECTIONS", {}), m), member, element,
                     run.seconds, run.increments)


def write_vtu(path: Path, m: AngleModel, frd: Path | None) -> Path:
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    blocks_ = [(m.member_a, MEMBER_A), (m.member_b, MEMBER_B), (m.elements, ELEMENTS)]
    conn = np.vstack([c for c, _ in blocks_ if len(c)]) - 1
    part = np.concatenate([np.full(len(c), p) for c, p in blocks_ if len(c)])
    near = np.concatenate([~m.elastic, np.ones(len(m.elements), bool)]).astype(int)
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
def _bolt_check(leg: str, res: FemResult, m: AngleModel, ed: Edition, combo: str,
                method: Method) -> CheckResult | None:
    """The most loaded bolt of a leg: its shear from the FEM against the available
    strength of one bolt in that shear plane (φ R_ult or R_ult/Ω). Past Δ_max the
    demand grows with Δ/Δ_max, so a bolt that ruptures shows a ratio above one."""
    idx = [i for i, b in enumerate(m.bolts) if b.leg == leg]
    if not idx:
        return None
    worst = max(idx, key=lambda i: res.bolt_deformations[i] / max(m.bolts[i].r_ult, 1.0))
    clause = f"{ed.aisc} J3.7, J3.11; AISC Manual Parte 7; FEM"
    c = _calc(method, combo)
    rn = c.step(r"R_{ult}", r"\min(F_{nv}A_b h_f,\ k\,d\,t\,F_u)", m.bolts[worst].r_ult,
                Kind.FORCE, f"{ed.aisc} J3.7, J3.11, J5.2")
    cap = c.available(rn, BOLT_RESISTANCE, Kind.FORCE, f"{ed.aisc} J3.7", "R_{ult}")
    delta = c.step(r"\Delta", "FEM", res.bolt_deformations[worst], Kind.LENGTH, "FEM")
    c.step(r"\Delta_{max}", "0.34 in", DELTA_MAX, Kind.LENGTH, "AISC Manual Parte 7")
    if delta <= DELTA_MAX:
        demand = c.step("r_u", r"\phi R_{ult}(1 - e^{-10\Delta})^{0.55}", res.bolt_forces[worst],
                        Kind.FORCE, "AISC Manual Parte 7")
    else:
        demand = c.step("r_u", r"\phi R_{ult}\,\Delta/\Delta_{max}", cap * delta / DELTA_MAX,
                        Kind.FORCE, "FEM")
    return c.result(f"angle_splice.fem_{leg}_bolt", clause, demand, cap, Kind.FORCE)


def fem_checks(s: AngleSplice, res: FemResult, m: AngleModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    label = f"{combo} · FEM"
    out = [c for c in (_bolt_check("v", res, m, ed, label, method),
                       _bolt_check("h", res, m, ed, label, method)) if c is not None]
    out.append(_strain("angle_splice.fem_element_strain", res.element_peeq, strain_limit,
                       label))
    out.append(_strain("angle_splice.fem_member_strain", res.member_peeq, strain_limit, label))
    if not res.converged:
        out.append(unconverged("angle_splice.fem_converged", res.fraction, label, method))
    return out


# ------------------------------------------------------------------------- solve
@dataclass
class FemSide:
    """FEM of one combination (the name keeps the shape of the other connections)."""

    side: str
    combo: str
    results: FemResult
    model: AngleModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def solve_combination(s: AngleSplice, combo, workdir: str | Path, *, ed: Edition = CURRENT,
                      ccx: str | None = None, threads: int | None = None,
                      reuse: bool = True, cancel=None, progress=None, fast: bool = False,
                      size: float | None = None, strain_limit: float = STRAIN_LIMIT,
                      started=None, settings=None) -> list[FemSide]:
    """Solve one combination (``angle_splice_project.Combination``) with CalculiX.
    ``settings`` (``model.MeshSettings``) gives the element size next to the holes when
    it sets one."""
    import json

    from openfemconex.i18n import tr
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    if size is None and settings is not None and settings.size_fine:
        size = settings.size_fine

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    f = combo.forces()
    if not any((f.N, f.Vy, f.Vz, f.My, f.Mz)):
        return []
    stage(tr("Generando la malla"))
    m = build_model(s, size, fast)
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    stage(tr("Escribiendo el archivo de CalculiX (.inp)"))
    write_inp(inp, m, FemLoads(combo.name, f.N, f.Vy, f.Vz, f.My, f.Mz, combo.method))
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
    return [FemSide("empalme", combo.name, res, m,
                    fem_checks(s, res, m, ed, combo.name, combo.method, strain_limit), vtu)]


# ------------------------------------------------------------------------- the curve
CURVE = "Curva fuerza-alargamiento"


@dataclass
class AngleCurve:
    """Axial force-elongation curve of the splice from CalculiX: the loaded end pulled
    along the member with no other force, the bolts with their nominal strength R_ult
    (the behaviour of the splice, not its design strength). The elongation is the one
    of the splice between the two measuring sections."""

    points: list[tuple[float, float]]
    """(elongation [mm], force [N]) from (0, 0), one per increment."""
    bolt_deformations: list[float]
    """Largest bolt deformation at each point [mm]."""
    Py: float
    """Yield force of the weaker member, F_y A_g [N]."""
    EA: float
    """Axial stiffness of the weaker member [N]."""
    length: float
    """Distance between the measuring sections [mm]."""
    converged: bool
    vtu: Path | None = None

    @property
    def delta_bolt(self) -> float | None:
        """Elongation at which the first bolt reaches Δ_max (its rupture), None if
        never."""
        values = self.bolt_deformations
        ds = [d for d, _ in self.points]
        for (v0, d0), (v1, d1) in zip(zip(values, ds), zip(values[1:], ds[1:])):
            if v0 < DELTA_MAX <= v1:
                return d0 + (d1 - d0) * (DELTA_MAX - v0) / (v1 - v0)
        return None

    def force_at(self, delta: float) -> float | None:
        for (d0, f0), (d1, f1) in zip(self.points, self.points[1:]):
            if d0 <= delta <= d1 and d1 > d0:
                return f0 + (f1 - f0) * (delta - d0) / (d1 - d0)
        return None

    @property
    def N_max(self) -> float:
        return max((abs(f) for _, f in self.points), default=0.0)

    @property
    def N_u(self) -> float:
        """Force the splice reaches: at the rupture of the first bolt, or the largest."""
        if self.delta_bolt is not None:
            at = self.force_at(self.delta_bolt)
            if at is not None:
                return abs(at)
        return self.N_max

    @property
    def limit(self) -> str:
        if self.delta_bolt is not None:
            return "rotura del primer perno"
        if self.converged:
            return "fin de la curva"
        if self.N_max >= 0.95 * self.Py:
            return "fluencia del miembro"
        return "el modelo no avanzó más"

    @property
    def K_i(self) -> float:
        """Initial stiffness, secant to a third of the yield force [N/mm]."""
        target = self.Py / 3
        for (d0, f0), (d1, f1) in zip(self.points, self.points[1:]):
            if abs(f0) <= target <= abs(f1) and d1 > d0:
                d = d0 + (d1 - d0) * (target - abs(f0)) / (abs(f1) - abs(f0))
                return target / d if d > 0 else 0.0
        d, f = self.points[-1] if self.points else (0.0, 0.0)
        return abs(f) / d if d > 0 else 0.0

    @property
    def stiffness_ratio(self) -> float:
        """K_i over the stiffness of the member between the measuring sections, EA/L:
        1 means the splice is as stiff as the uncut member over that length."""
        return self.K_i * self.length / self.EA if self.EA > 0 else 0.0


def curve_target(m: AngleModel, Py: float, EA: float) -> float:
    """Pull of the loaded end for the curve: one and a half times the elastic elongation
    of the members at the yield force, plus two and a half times Δ_max for the bolts."""
    return 1.5 * Py * 2 * m.reach / EA + 2.5 * DELTA_MAX


def force_elongation(s: AngleSplice, workdir: str | Path, *, ccx: str | None = None,
                     threads: int | None = None, reuse: bool = True, cancel=None,
                     progress=None, fast: bool = False, size: float | None = None,
                     settings=None, started=None) -> AngleCurve:
    """Solve the force-elongation curve (see AngleCurve)."""
    from openfemconex.model import E_STEEL
    from openfemconex.results import read_dat_history
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem
    from openfemconex.splice_fem import _hardening_tail

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    if size is None and settings is not None and settings.size_fine:
        size = settings.size_fine
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_model(s, size, fast)
    weak = min((s.member_a, s.member_b), key=lambda a: a.Fy * a.area)
    Py, EA = weak.Fy * weak.area * s.angles, E_STEEL * weak.area * s.angles
    stem = file_stem(CURVE)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    write_inp(inp, m, FemLoads(CURVE), elongation=curve_target(m, Py, EA),
              hardening=_hardening_tail)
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
    fixref = len(m.nodes) + BOLT_NODES * len(m.bolts) + 1
    points, deformations = [(0.0, 0.0)], [0.0]
    for k, (_, rf) in enumerate(reactions):
        d = elongation(sections[k][1] if k < len(sections) else {}, m)
        force = abs(float(rf[fixref][0])) if fixref in rf else 0.0
        points.append((d, force))
        defs = bolt_shears(bolts[k][1], m) if k < len(bolts) else []
        deformations.append(max(defs, default=0.0))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd)
    return AngleCurve(points, deformations, Py, EA, 2 * m.measure, run.converged, vtu)


def curve_figure(curve: AngleCurve, path: str | Path, units=None,
                 size: tuple[float, float] = (6.4, 4.2)) -> Path:
    """PNG of the curve with the yield force of the member and the rupture of the first
    bolt."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from openconex.report.builder import fmt
    from openconex.units import UnitSystem

    from openfemconex.i18n import tr

    units = units or UnitSystem()
    value, unit = fmt(1e3, Kind.FORCE, units, 6).split(maxsplit=1)
    k = float(value) / 1e3
    ds = [d for d, _ in curve.points]
    fs = [k * f for _, f in curve.points]
    fig, ax = plt.subplots(figsize=size, dpi=150)
    try:
        ax.plot(ds, fs, color="#1f5fa8", lw=2, marker="o", ms=2.5, label="CalculiX")
        ax.axhline(k * curve.Py, color="#2e9e4f", lw=1.2, ls="--",
                   label=tr("fluencia del miembro P_y = F_y A_g"))
        if curve.delta_bolt is not None:
            ax.axvline(curve.delta_bolt, color="#d03040", lw=1,
                       label=tr("rotura del primer perno {d} mm", d=f"{curve.delta_bolt:.1f}"))
        ax.set_xlabel(tr("Alargamiento del empalme [mm]"))
        ax.set_ylabel(tr("Fuerza axial [{unit}]", unit=unit))
        ax.set_xlim(left=0)
        ax.set_ylim(bottom=0, top=max(fs + [k * curve.Py]) * 1.15)
        ax.grid(True, color="#dddddd", lw=0.6)
        ax.legend(fontsize=7, loc="lower right")
        fig.tight_layout()
        fig.savefig(path)
    finally:
        plt.close(fig)
    return Path(path)


def curve_blocks(curve: AngleCurve, units, figure: str = "") -> list:
    """Report blocks of the curve: what limits it, N_u against P_y and the stiffness."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    F = Kind.FORCE
    rows = [["Fuerza máxima de la curva", fmt(curve.N_max, F, units)],
            [tr("Fuerza alcanzada N_u ({limit})", limit=tr(curve.limit)),
             fmt(curve.N_u, F, units)],
            ["Fluencia del miembro más débil P_y = F_y A_g", fmt(curve.Py, F, units)],
            ["N_u / P_y", f"{curve.N_u / curve.Py:.2f}" if curve.Py > 0 else "—"],
            ["Alargamiento con la rotura del primer perno",
             fmt(curve.delta_bolt, Kind.LENGTH, units) if curve.delta_bolt is not None
             else "no se alcanza"],
            ["Rigidez inicial K_i (secante a P_y/3)", fmt(curve.K_i, F, units) + " / mm"],
            ["K_i · L / EA (L entre las secciones de medida; 1 = miembro sin cortar)",
             f"{curve.stiffness_ratio:.2f}"]]
    out = [("h2", CURVE),
           ("p", "Alargamiento del empalme bajo tracción pura, con los pernos a su "
                 "resistencia nominal R_ult (el comportamiento del empalme, no su "
                 "resistencia de diseño). Se mide entre dos secciones a un cuarto de ala "
                 "más allá de las placas; incluye el alargamiento elástico de los ángulos "
                 "en ese tramo. Da el resorte axial del empalme para el modelo de la "
                 "estructura.", "note"),
           ("table", ["Resultado", "Valor"], rows, {1})]
    if not curve.converged:
        out.append(("p", "La curva se detuvo antes del alargamiento previsto: el último "
                         "punto es el último incremento resuelto.", "ng"))
    if figure:
        out.append(("figs", CURVE, [(CURVE, figure)], False))
    return out
