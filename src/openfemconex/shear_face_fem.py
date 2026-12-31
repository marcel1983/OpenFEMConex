# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a shear end plate (:mod:`openfemconex.shear_tab_fem` for the rest).

The plate is welded to the end of the beam web and bolted to the face of the support,
so the model differs from the single plate where the plate meets the support:

* the **end plate**, x ∈ [0, t_p], with the support face at x = 0. Each node of that
  face rests on the support through a gap element (contact without friction: it
  presses, it does not pull);
* the **beam** from x = t_p to midspan, as in the single plate (cope, bracing of the
  top flange, midspan held by symmetry). The web shares its nodes with the plate over
  the plate length: the fillet welds are taken as rigid (they are checked analytically);
* each **bolt to the support** takes the steel of the plate around its hole (:mod:`.holes`), held
  by a spring along x (the bolt in tension, stiffness E A_b / grip; where the face
  presses next to the bolt the contact takes the compression) and, across the face
  (y, z), by a cube of an elastic-plastic "bolt material" that follows the
  load-deformation law of AISC Manual Part 7 with the available strength of one bolt
  (shear, or bearing on the plate or the support). That steel, the cube and the support
  meet at the faying surface (x = 0), where the bolt is cut: the shear crosses there, so
  the moment V·e of the beam end reaches the tension of the bolts and the contact whole.
  The support itself is rigid; the contact gaps are smoothed (SMOOTH) so that Newton
  follows them.

The angles welded to an HSS column have no bolts to the support: stiff springs tie the
toe of each leg (or, with flare-bevel-groove welds, the leg at the corners of the tube) to
the wall, the rest of the leg presses on it through the contact gaps, and the force of the
springs per unit length is checked against the weld (:class:`WeldedModel`). One angle is
modelled alone on its side of the web, welded along its toe and its bottom edge.

Same axes and units as the single plate: x along the beam from the support face, y
across, z up from the top of the beam; N, mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.shear.hss_face import flare_equivalent_fillet
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import ELECTRODES
from openconex.units import Kind

from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line, rod_combined
from openfemconex.holes import EDGE, Hole, follow, hole_diameter, open_holes
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_support_fem import (
    WELD_STIFFNESS,
    build_support,
    uses_real_support,
)
from openfemconex.shear_tab_fem import (
    _CUBE,
    BLOCK,
    BOLT_RESISTANCE,
    DELTA_MAX,
    EPS,
    GAP_PENALTY,
    GAP_SOFT,
    K_CLAMP,
    STRAIN_LIMIT,
    FemLoads,
    FemModel,
    FemResult,
    _beam_grid,
    _beam_sets,
    _beam_step,
    _flange_sets,
    _Grid,
    _lines,
    _strain,
    bolt_force,
    bolt_material,
    bolt_stiffness,
    design_strength,
    flange_support,
    line_flow,
)
from openfemconex.shear_tab_project import ShearTab
from openfemconex.verdict import unconverged

__all__ = ["FaceModel", "bolt_shears", "build_angles_model", "build_model", "fem_checks",
           "read_result", "write_inp"]

CONTACT = 1.0
"""Stiffness of a closed contact gap per unit area of the face, as a multiple of E/t_p
(the support is much stiffer than the plate) [-]."""
SMOOTH = 2e-5
"""Smoothing of the contact gaps [mm]: an open gap still pulls with k·SMOOTH at the
contact (CalculiX f_inf), a few newtons per node, enough for Newton to follow the
contact opening and closing."""
BOLT_NODES = 13
"""Extra nodes of each bolt to the support: hole ref, hole rot, tension ground, cube
ref, cube rot and the 8 corners of the cube (the first 4 fixed)."""
WEB_NODES = 14
"""Extra nodes of each bolt through the beam web (double angle), as in the single
plate: angles ref, angles rot, web ref, web rot, cube ref, cube rot and the 8 corners
of the cube (the first 4 on the web side)."""


@dataclass
class FaceModel(FemModel):
    """The single-plate model plus what a plate or angles bolted to the support face
    add: the contact of the face, the bolts to the support and (double angle) the
    bolts through the beam web (``bolt_xz``, ``web_holes``, ``leg_holes``)."""

    face_nodes: np.ndarray | None = None
    """Plate nodes on the support face (x = 0), each with its contact gap."""
    face_areas: np.ndarray | None = None
    """Tributary area of each node of ``face_nodes`` [mm²]."""
    bolt_yz: list[tuple[float, float]] | None = None
    """Bolt centres on the support face (y, z)."""
    bolt_d: float = 0.0
    bolt_Fnt: float = 0.0
    bolt_Fnv: float = 0.0
    grip: float = 0.0
    """Plate plus support thickness [mm]."""
    thickness: float = 0.0
    """Thickness of the plate or of the angles [mm]."""
    leg_holes: list | None = None
    """Double angle: nodes under the head of each web bolt, one list per angle."""
    web_r_ult: float = 0.0
    """Double angle: nominal strength of one web bolt (double shear) [N]."""
    support_holes: list | None = None
    """Real support: nodes of the support under the nut of each bolt, which the bolt pulls on
    and the cube of the bolt shears against."""
    bolt_r: list[float] | None = None
    """Nominal strength of each bolt to the support when they differ (a seat and its
    top angle); None: ``r_ult`` for all."""

    def r_of(self, k: int) -> float:
        """Nominal strength of bolt ``k`` to the support [N]."""
        return self.bolt_r[k] if self.bolt_r else self.r_ult

    @property
    def legs(self) -> int:
        """Angles that each web bolt crosses."""
        return len(self.leg_holes) // len(self.bolt_xz) if self.leg_holes else 1

    def alive(self) -> set[int]:
        """Nodes that belong to some element: those inside the holes do not."""
        cells = [self.plate, self.beam, *([self.support] if self.support is not None else [])]
        return set(np.unique(np.concatenate([c.ravel() for c in cells])).tolist())

    def hole_parts(self) -> dict[str, np.ndarray]:
        """Elements that the bolts cross, by the name of their attribute."""
        return {"plate": self.plate, "beam": self.beam}

    def hole_lists(self) -> list[tuple[list, list]]:
        """(patches, (part, centre, axis) of each one) of the bolts."""
        web = [(x, 0.0, z) for x, z in self.bolt_xz]
        return [(self.plate_holes, [("plate", (0.0, y, -z), 0) for y, z in self.bolt_yz]),
                (self.web_holes, [("beam", p, 1) for p in web]),
                (self.leg_holes or [], [("plate", p, 1) for p in web for _ in range(self.legs)])]

    # hooks of the seats (:mod:`openfemconex.shear_seat_fem`): parts, contacts and bolts
    # the face model does not have
    def write_extra_elements(self, f, eid: int, grounds: np.ndarray) -> int:
        return eid

    def write_extra_sections(self, f, rotation: float | None, method: Method) -> None:
        return None

    def extra_prints(self) -> str:
        return ""

    def extra_results(self, dat: dict, peeq: np.ndarray, method: Method) -> dict:
        return {}

    def bolt_ids(self, k: int) -> list[int]:
        """Extra nodes of bolt ``k`` to the support (see BOLT_NODES)."""
        first = self.mesh_nodes + len(self.face_nodes) + BOLT_NODES * k + 1
        return list(range(first, first + BOLT_NODES))

    def web_bolt_ids(self, k: int) -> list[int]:
        """Extra nodes of web bolt ``k`` (see WEB_NODES)."""
        first = (self.mesh_nodes + len(self.face_nodes) + BOLT_NODES * len(self.bolt_yz)
                 + WEB_NODES * k + 1)
        return list(range(first, first + WEB_NODES))

    def support_rot(self, k: int) -> int:
        """Real support: rotation node of the support patch of bolt ``k`` (after the
        web bolts)."""
        return (self.mesh_nodes + len(self.face_nodes) + BOLT_NODES * len(self.bolt_yz)
                + WEB_NODES * len(self.bolt_xz) + k + 1)

    @property
    def tension_stiffness(self) -> float:
        return E_STEEL * math.pi * self.bolt_d ** 2 / 4 / max(self.grip, 1.0)


@dataclass
class WeldLine:
    """A weld of the angles to the support: its nodes and their length of weld."""

    nodes: np.ndarray
    partners: np.ndarray
    """Node of the support at each of ``nodes``."""
    along: int
    """Direction of the weld: 1 (y) or 2 (z)."""


@dataclass
class WeldedModel(FaceModel):
    """Angles welded to an HSS column: stiff springs between the weld lines of the legs
    and the wall take the place of the bolts to the support."""

    weld_lines: list[WeldLine] = field(default_factory=list)

    def _pairs(self) -> list[tuple[int, int]]:
        return sorted({(int(a), int(b)) for line in self.weld_lines
                       for a, b in zip(line.nodes, line.partners)})

    def write_extra_elements(self, f, eid: int, grounds: np.ndarray) -> int:
        pairs = self._pairs()
        for axis in "XYZ":
            f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=WELD{axis}\n")
            for a, b in pairs:
                eid += 1
                f.write(f"{eid}, {a}, {b}\n")
        f.write("*NSET, NSET=WLINE\n" + ",\n".join(str(v) for p in pairs for v in p) + "\n")
        return eid

    def write_extra_sections(self, f, rotation: float | None, method: Method) -> None:
        for dof, axis in enumerate("XYZ", start=1):
            f.write(f"*SPRING, ELSET=WELD{axis}\n{dof}, {dof}\n{self.weld_k:.6e}\n")

    def extra_prints(self) -> str:
        return "*NODE PRINT, NSET=WLINE\nU\n"

    def extra_results(self, dat: dict, peeq: np.ndarray, method: Method) -> dict:
        return {"weld": weld_flow(dat.get("displacements/WLINE", {}), self)}


def weld_flow(u: dict, m: WeldedModel) -> tuple[float, float]:
    """(across, along) force per unit length [N/mm] where the resultant is largest, from
    the springs of each weld line (:func:`openfemconex.shear_tab_fem.line_flow`). A node
    where two lines meet gives half its force to each."""
    zero = (0.0, 0.0, 0.0)
    shared: dict[int, int] = {}
    for line in m.weld_lines:
        for n in line.nodes.tolist():
            shared[n] = shared.get(n, 0) + 1
    worst = (0.0, 0.0)
    for line in m.weld_lines:
        forces = np.array([m.weld_k * np.subtract(u.get(b, zero), u.get(a, zero)) / shared[a]
                           for a, b in zip(line.nodes.tolist(), line.partners.tolist())])
        for flow in line_flow(m.nodes[line.nodes - 1, line.along], forces):
            along = abs(float(flow[line.along]))
            across = float(math.hypot(*np.delete(flow, line.along)))
            if math.hypot(across, along) > math.hypot(*worst):
                worst = (across, along)
    return worst


def _r_ult(st: ShearTab) -> float:
    """Nominal strength of one bolt across the face: shear, or bearing on the plate or
    on the support (deformation at the hole a design consideration: 2.4 d t F_u, AISC
    360-22 J3.11a)."""
    p = st.plate
    b = p.bolt
    k = 2.4 if p.deformation_considered else 3.0
    return min(b.Fnv * b.area, k * b.diameter * p.thickness * p.plate_Fu,
               k * b.diameter * p.support_t * p.support_Fu)


def build_model(st: ShearTab, size: float | None = None, fast: bool = False) -> FaceModel:
    """Hexahedra of the end plate and of the beam to midspan, sharing the web nodes,
    plus the contact grounds and the bolts (extra nodes after the mesh)."""
    p, b = st.plate, st.beam
    d, tw = b.d, b.tw
    tp = p.thickness
    db = p.bolt.diameter
    h = size or max(hole_diameter(db) / 3.0, 5.0)
    if fast:
        h *= 1.6
    r = hole_diameter(db) / 2
    width = st.width
    pts = st.support_bolt_points()
    by = sorted({y for y, _ in pts})
    bz = sorted({-z for _, z in pts})
    z_top, z_bot = -st.plate_top, -st.plate_bottom
    span = st.span if st.span > 0 else 24 * d
    x_mid = max(span / 2, tp + 3 * d)
    nodes: list = []
    # ---------------------------------------------------------------- beam first: the
    # plate takes the z lines of its web
    zh = [v + f * r for v in bz for f in (-1, 0, 1)] + [z_top, z_bot]
    probe, _, zw = _beam_grid(st, [], h, tp, tp, [], zh, x_mid)
    zs = [z for z in zw if z_bot - EPS <= z <= z_top + EPS]
    plate = _Grid(nodes, 1)
    ys = _lines([-width / 2, width / 2, -tw / 2, 0.0, tw / 2] +
                [v + f * r for v in by for f in (-1, 0, 1)], -width / 2, width / 2, h)
    ys = sorted({round(y, 4) for y in ys if abs(y) >= tw / 2 - EPS} | {round(-tw / 2, 4), 0.0,
                                                                     round(tw / 2, 4)})
    xs = _lines([], 0.0, tp, tp / 2 + 1e-6)
    plate.fill(xs, ys, zs, lambda cx, cy, cz: True)
    shared = {k: v for k, v in plate.ids.items()
              if abs(k[0] - tp) < EPS and abs(k[1]) <= tw / 2 + EPS}
    beam, xb, _ = _beam_grid(st, nodes, h, tp, tp, [], zh, x_mid, shared)
    del probe
    sup = build_support(st, nodes, ys, zs, h) if uses_real_support(st) else None
    coords = np.array(nodes, dtype=float)
    plate_ids = np.array(sorted(plate.ids.values()))
    face = plate_ids[np.abs(coords[plate_ids - 1, 0]) < EPS]
    areas = _tributary(coords[face - 1], ys, zs)
    tol = r + EDGE
    holes = []
    for y, z in pts:
        c = coords[plate_ids - 1]
        holes.append(plate_ids[(np.abs(c[:, 1] - y) <= tol) & (np.abs(c[:, 2] + z) <= tol)])
    bs = _beam_sets(st, coords, beam, xb, tp, x_mid)
    mesh_n = len(coords)
    # ---------------------------------------------------------------- extra nodes
    # the contact grounds, on the face nodes, then the bolts
    extra = [coords[face - 1], *_support_bolt_nodes(pts)]
    coords = np.vstack([coords, *extra, *_support_rot_nodes(sup, pts)])
    plate_steel = Steel(p.plate_Fy, p.plate_Fu)
    beam_steel = Steel(b.material.Fy, b.material.Fu)
    return _with_support(FaceModel(
        coords, np.array(plate.cells, dtype=int), np.array(beam.cells, dtype=int),
        np.array([], dtype=int), bs.top_faces, bs.mid, holes, [], [],
        _r_ult(st), (bs.top, bs.bottom), bs.arm, span, plate_steel, beam_steel,
        z_top - z_bot, (z_top + z_bot) / 2, 0.0, bs.flange_end, bs.x_end,
        face_nodes=face, face_areas=areas, mesh_nodes=mesh_n, bolt_yz=list(pts),
        bolt_d=db, bolt_Fnt=p.bolt.material.Fnt, bolt_Fnv=p.bolt.Fnv, grip=tp + p.support_t,
        thickness=tp), sup, r)


def _support_rot_nodes(sup, pts) -> list[np.ndarray]:
    """Real support: the rotation node of the support patch of each bolt (the last
    extra nodes)."""
    if sup is None:
        return []
    return [np.array([(0.0, y, -z) for y, z in pts]).reshape(-1, 3)]


def _with_support(m: FaceModel, sup, r: float) -> FaceModel:
    """The fixed nodes of ``m`` and, with a real support ``sup``
    (:class:`shear_support_fem.SupportMesh`), its cells, the support node facing each
    node of the face and the support patch of each bolt. With a rigid support the
    contact grounds and the bolts hold on fixed nodes; with a real one the contact
    gaps and the bolts hold on the support, and its ends are fixed."""
    n_face = len(m.face_nodes)
    grounds = np.arange(m.mesh_nodes + 1, m.mesh_nodes + n_face + 1)
    fixed = [grounds]
    if sup is None:
        for k in range(len(m.bolt_yz)):
            first = m.mesh_nodes + n_face + BOLT_NODES * k + 1
            fixed.append(np.array([first + 2, *range(first + 5, first + 9)]))
        m.weld_nodes = np.concatenate(fixed)
        _cut_holes(m)
        return m
    m.support = sup.cells
    m.support_steel = sup.steel
    m.support_ends = sup.ends
    m.support_mesh = sup
    m.partners = sup.match(m.nodes[m.face_nodes - 1, 1:])
    m.support_holes = [sup.patch(m.nodes, y, -z, r + EDGE) for y, z in m.bolt_yz]
    m.weld_nodes = np.concatenate([grounds, sup.ends])
    m.flange_support = flange_support(sup, m, 2 * r)
    _cut_holes(m)
    return m


def _cut_holes(m: FaceModel) -> None:
    """The holes of the bolts in the connection, the beam and the support (not in a plate embedded
    in concrete, which has no nuts behind)."""
    parts = m.hole_parts()
    d, diameter = m.bolt_d, hole_diameter(m.bolt_d)
    lists = m.hole_lists()
    if m.support_holes and m.anchorage is None:
        parts["support"] = m.support
        lists.append((m.support_holes, [("support", (0.0, y, -z), 0) for y, z in m.bolt_yz]))
    holes = [Hole(part, ids, point, axis, d, diameter) for patches, places in lists
             for ids, (part, point, axis) in zip(patches, places, strict=True)]
    keep, heads = open_holes(m.nodes, parts, holes)
    gone = [set(h.patch.tolist()) for h in holes]
    for name, cells in parts.items():
        setattr(m, name, cells[keep[name]])
    m.top_faces = [(ids, a) for ids, a in m.top_faces if not any(set(ids) <= g for g in gone)]
    under = iter(heads)
    for patches, _ in lists:
        patches[:] = [next(under) for _ in patches]


def _support_bolt_nodes(pts) -> list[np.ndarray]:
    """Extra nodes of the bolts to the support (BOLT_NODES each): the references of the
    hole, of the support and of the cube, all at the faying surface (x = 0), and the cube
    behind it. An equation or a spring between references at different x would pass the
    shear of the bolt without its couple."""
    extra = []
    hb = BLOCK / 2
    for y, z in pts:
        zc = -z
        extra.append(np.array([(0.0, y, zc)] * 5))
        # the cube of bolt material behind the face: (x, z, y) signs, first 4 fixed
        extra.append(np.array([(-BLOCK + dx * hb, y + dy * hb, zc + dz * hb)
                               for dx, dz, dy in _CUBE]))
    return extra


def _angles_r_ult(st: ShearTab) -> tuple[float, float]:
    """Nominal strength of one bolt (support legs: single shear; beam web: double
    shear) with bearing on the angles, on the support and on the web (2.4 d t F_u,
    AISC 360-22 J3.7, J3.11a). One angle has its web bolts in single shear."""
    p = st.plate
    b = p.bolt
    k = 2.4 if p.deformation_considered else 3.0
    shear = b.Fnv * b.area
    support = min(shear, k * b.diameter * p.thickness * p.angle_Fu,
                  k * b.diameter * p.support_t * p.support_Fu)
    n = p.angles
    web = min(n * shear, n * k * b.diameter * p.thickness * p.angle_Fu,
              k * b.diameter * p.beam_tw * p.beam_Fu)
    return support, web


def build_angles_model(st: ShearTab, size: float | None = None,
                       fast: bool = False) -> FaceModel:
    """Double angle: the two angles (each a leg on the beam web and a leg on the
    support face), the beam to midspan, the contact of the support legs, the bolts to
    the support and the bolts through the web, in double shear (extra nodes after the
    mesh). Welded to an HSS column, the welds instead of the bolts to the support; one
    angle, on the +y side of the web."""
    from openfemconex.shear_tab_fem import hole_clearance

    p, b = st.plate, st.beam
    d, tw = b.d, b.tw
    t = p.thickness
    db = p.bolt.diameter
    h = size or max(hole_diameter(db) / 3.0, 5.0)
    if fast:
        h *= 1.6
    r = hole_diameter(db) / 2
    lw, ls = st.legs  # leg on the beam web (along x), leg on the support (along y)
    a = st.a
    pts = st.support_bolt_points()
    web_pts = st.bolt_points()
    welded = st.welded_angles
    if welded:  # the toe of the leg, or the corner of the tube it goes past
        toe = min(ls, st.tube[0] / 2 - tw / 2) if st.corner_weld else ls
        yb = [toe]
    else:
        gs = abs(pts[0][0]) - tw / 2  # web face to the support bolt line
        yb = [gs - r, gs, gs + r]
    bz = sorted({-z for _, z in (web_pts if welded else pts)})
    z_top, z_bot = -st.plate_top, -st.plate_bottom
    span = st.span if st.span > 0 else 24 * d
    x_mid = max(span / 2, lw + 3 * d)
    nodes: list = []
    angles = _Grid(nodes, 1)
    xs = _lines([t / 2, t, a - r, a, a + r], 0.0, lw, h)
    yl = _lines([t / 2, t, *yb], 0.0, ls, h)
    zs = _lines([v + f * r for v in bz for f in (-1, 0, 1)], z_bot, z_top, h)
    side_lines = {}
    sides = (1,) if st.single_angle else (1, -1)
    for s in sides:
        ys = sorted(s * (tw / 2 + v) for v in yl)
        side_lines[s] = ys
        angles.fill(xs, ys, zs, lambda cx, cy, cz: cx < t or abs(cy) - tw / 2 < t)
    zh = [v + f * r for v in bz for f in (-1, 0, 1)] + [z_top, z_bot]
    near = [lw] + [x + f * r for x, _ in web_pts for f in (-1, 0, 1)]
    beam, xb, _ = _beam_grid(st, nodes, h, lw, st.setback, near, zh, x_mid)
    sup = (build_support(st, nodes, [y for ys in side_lines.values() for y in ys], zs, h)
           if uses_real_support(st) else None)
    coords = np.array(nodes, dtype=float)
    ids = np.array(sorted(angles.ids.values()))
    c = coords[ids - 1]
    face = ids[np.abs(c[:, 0]) < EPS]
    areas = np.concatenate([_tributary(coords[face[np.sign(coords[face - 1, 1]) == s] - 1],
                                       side_lines[s], zs) for s in sides])
    face = np.concatenate([face[np.sign(coords[face - 1, 1]) == s] for s in sides])
    weld_lines = []
    if welded:
        facing = sup.match(coords[face - 1, 1:])
        cf = coords[face - 1]
        lines = [(np.abs(cf[:, 1] - s * (tw / 2 + toe)) < EPS, 2) for s in sides]
        if st.single_angle:
            lines.append((np.abs(cf[:, 2] - z_bot) < EPS, 1))
        weld_lines = [WeldLine(face[on], facing[on], along) for on, along in lines]
        # the rest of the leg presses on the wall, where there is a wall behind it
        free = (facing > 0) & ~np.any([on for on, _ in lines], axis=0)
        face, areas = face[free], areas[free]
    tol = r + EDGE
    holes = [ids[(c[:, 0] <= t + EPS) & (np.abs(c[:, 1] - y) <= tol) & (np.abs(c[:, 2] + z) <= tol)]
             for y, z in pts]
    on_web_leg = np.abs(c[:, 1]) - tw / 2 <= t + EPS
    leg_holes = [ids[on_web_leg & (np.sign(c[:, 1]) == s) & (np.abs(c[:, 0] - x) <= tol)
                     & (np.abs(c[:, 2] + z) <= tol)] for x, z in web_pts for s in sides]
    bs = _beam_sets(st, coords, beam, xb, lw, x_mid)
    cw = coords[bs.web - 1]
    web_holes = [bs.web[(np.abs(cw[:, 0] - x) <= tol) & (np.abs(cw[:, 2] + z) <= tol)]
                 for x, z in web_pts]
    mesh_n = len(coords)
    extra = [coords[face - 1], *_support_bolt_nodes(pts)]
    hb = BLOCK / 2
    for x, z in web_pts:  # as in the single plate
        extra.append(np.array([(x, 0.0, -z)] * 6))
        extra.append(np.array([(x + dx * hb, dy * hb, -z + dz * hb) for dy, dx, dz in _CUBE]))
    coords = np.vstack([coords, *extra, *_support_rot_nodes(sup, pts)])
    r_support, r_web = _angles_r_ult(st)
    extras = ({"weld_lines": weld_lines, "weld_k": WELD_STIFFNESS * E_STEEL * h}
              if welded else {})
    return _with_support((WeldedModel if welded else FaceModel)(
        coords, np.array(angles.cells, dtype=int), np.array(beam.cells, dtype=int),
        np.array([], dtype=int), bs.top_faces, bs.mid, holes, web_holes,
        [(x, -z) for x, z in web_pts], r_support, (bs.top, bs.bottom), bs.arm, span,
        Steel(p.angle_Fy, p.angle_Fu), Steel(b.material.Fy, b.material.Fu),
        z_top - z_bot, (z_top + z_bot) / 2, hole_clearance(st), bs.flange_end, bs.x_end,
        face_nodes=face, face_areas=areas, mesh_nodes=mesh_n, bolt_yz=list(pts),
        bolt_d=db, bolt_Fnt=p.bolt.material.Fnt, bolt_Fnv=p.bolt.Fnv, grip=t + p.support_t,
        thickness=t, leg_holes=leg_holes, web_r_ult=r_web, **extras), sup, r)


def _tributary(c: np.ndarray, ys: list[float], zs: list[float]) -> np.ndarray:
    def half(lines: list[float], v: float) -> float:
        i = int(np.argmin([abs(v - w) for w in lines]))
        lo = (lines[i] - lines[i - 1]) / 2 if i > 0 else 0.0
        hi = (lines[i + 1] - lines[i]) / 2 if i < len(lines) - 1 else 0.0
        return lo + hi

    return np.array([half(ys, y) * half(zs, z) for _, y, z in c])


def write_inp(path: str | Path, m: FaceModel, loads: FemLoads, *, increments: int = 200,
              initial: float = 0.1, max_increment: float = 0.2,
              rotation: float | None = None) -> Path:
    """The CalculiX deck of one combination (``rotation``: the moment-rotation run, as
    in :func:`openfemconex.shear_tab_fem.write_inp`)."""
    from openfemconex.inp import _material

    path = Path(path)
    initial = min(initial, 0.025)  # the contact settles in the first increment
    n = len(m.nodes)
    mid_ref, mid_rot = n + 1, n + 2
    tp = float(m.nodes[m.plate - 1, 0].max())
    with path.open("w") as f:
        f.write("** OpenFEMConex: shear connection bolted to the support face\n"
                "*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
        xm = float(m.nodes[m.mid_nodes[0] - 1, 0])
        zm = float(m.nodes[m.mid_nodes - 1, 2].mean())
        for nid in (mid_ref, mid_rot):
            f.write(f"{nid}, {xm:.5f}, 0.0, {zm:.5f}\n")
        eid = 0
        # the beam stays elastic past the connection, also in the combinations: its
        # flexure at midspan is not part of the connection (and a plastic hinge there
        # would make the model a mechanism)
        far = m.nodes[m.beam - 1, 0].mean(axis=1) > tp + m.plate_length
        real = m.real_support
        for name, cells in (("PLATE", m.plate), ("BEAM", m.beam[~far]),
                            ("BEAMFAR", m.beam[far]),
                            ("SUPPORT", m.support if real else [])):
            if not len(cells):
                continue
            f.write(f"*ELEMENT, TYPE=C3D8I, ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        bolts = [m.bolt_ids(k) for k in range(len(m.bolt_yz))]
        laws = _bolt_laws(m)
        for name, ks in laws:
            f.write(f"*ELEMENT, TYPE=C3D8, ELSET={name}\n")
            for k in ks:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in bolts[k][5:]) + "\n")
        webs = [m.web_bolt_ids(k) for k in range(len(m.bolt_xz))]
        eid = _web_bolt_elements(f, m, webs, eid, mid_rot)
        # contact of the face on the support: plate node, support node (a fixed ground
        # with a rigid support, or where the real support has no node); the gap closes
        # when the plate moves towards the support (-x)
        grounds = np.arange(m.mesh_nodes + 1, m.mesh_nodes + len(m.face_nodes) + 1)
        if real:
            grounds = np.where(m.partners > 0, m.partners, grounds)
        groups: dict[float, list[tuple[int, int]]] = {}
        alive = m.alive()
        for node, ground, area in zip(m.face_nodes, grounds, m.face_areas):
            if node not in alive or (0 < ground <= m.mesh_nodes and ground not in alive):
                continue  # in the hole of a bolt
            groups.setdefault(round(float(area), 3), []).append((int(node), int(ground)))
        for k, (area, pairs) in enumerate(sorted(groups.items())):
            f.write(f"*ELEMENT, TYPE=GAPUNI, ELSET=CONTACT{k + 1}\n")
            for a, g in pairs:
                eid += 1
                f.write(f"{eid}, {a}, {g}\n")
        if bolts:
            f.write("*ELEMENT, TYPE=SPRING2, ELSET=TENSION\n")
        for ids in bolts:  # the bolt holds the hole patch on the support
            eid += 1
            f.write(f"{eid}, {ids[0]}, {ids[2]}\n")
        for k, ids in enumerate(bolts):
            joint = m.nodes[ids[0] - 1]
            follow(f, m.nodes, [m.plate_holes[k]], [(ids[0], joint)], rotation=ids[1])
            f.write(f"*NSET, NSET=B{k + 1}\n" + ", ".join(str(v) for v in ids[9:]) + "\n")
            f.write(f"*RIGID BODY, NSET=B{k + 1}, REF NODE={ids[3]}, ROT NODE={ids[4]}\n")
            f.write("*EQUATION\n")
            for dof in (2, 3):  # the cube shears with the hole across the face
                f.write(f"2\n{ids[3]}, {dof}, 1.0, {ids[0]}, {dof}, -1.0\n")
            if real:  # the bolt pulls on and the cube bears against the support
                corners = [(i, m.nodes[i - 1]) for i in ids[5:9]]
                follow(f, m.nodes, [m.support_holes[k]], [(ids[2], joint), *corners],
                       rotation=m.support_rot(k))
                f.write("*EQUATION\n")
                for dof in (1, 2, 3):
                    f.write(f"2\n{ids[4]}, {dof}, 1.0, {m.support_rot(k)}, {dof}, -1.0\n")
        eid = m.write_extra_elements(f, eid, grounds)
        f.write("*NSET, NSET=MID\n" + ",\n".join(str(v) for v in m.mid_nodes) + "\n")
        f.write(f"*RIGID BODY, NSET=MID, REF NODE={mid_ref}, ROT NODE={mid_rot}\n")
        f.write("*NSET, NSET=WELD\n" + ",\n".join(str(v) for v in m.weld_nodes) + "\n")
        if bolts or webs:
            f.write("*NSET, NSET=BOLTREF\n" + ",\n".join(
                [f"{i[2]}, {i[3]}" for i in bolts] + [f"{i[0]}, {i[2]}, {i[4]}" for i in webs])
                + "\n")
        if bolts:
            f.write("*NSET, NSET=TENS\n" + ",\n".join(f"{i[0]}, {i[2]}" for i in bolts)
                    + "\n")
            f.write("*NSET, NSET=CUBEROT\n" + ",\n".join(f"{i[4]}" for i in bolts) + "\n")
        f.write("*NSET, NSET=ROT\n" + ",\n".join(
            str(v) for v in np.concatenate(m.rotation_nodes)) + "\n")
        f.write(f"*NSET, NSET=MIDREF\n{mid_ref}\n*NSET, NSET=MIDROT\n{mid_rot}\n")
        flange_prints = _flange_sets(f, m)
        _material(f, "PLATESTEEL", m.plate_steel.E, m.plate_steel.nu,
                  m.plate_steel.plastic_curve())
        _material(f, "BEAMSTEEL", m.beam_steel.E, m.beam_steel.nu, m.beam_steel.plastic_curve())
        f.write("*SOLID SECTION, ELSET=PLATE, MATERIAL=PLATESTEEL\n\n")
        f.write("*SOLID SECTION, ELSET=BEAM, MATERIAL=BEAMSTEEL\n\n")
        if real:
            _material(f, "SUPPORTSTEEL", m.support_steel.E, m.support_steel.nu,
                      m.support_steel.plastic_curve())
            f.write("*SOLID SECTION, ELSET=SUPPORT, MATERIAL=SUPPORTSTEEL\n\n")
        if far.any():
            _material(f, "BEAMELASTIC", m.beam_steel.E, m.beam_steel.nu)
            f.write("*SOLID SECTION, ELSET=BEAMFAR, MATERIAL=BEAMELASTIC\n\n")
        for name, ks in laws:
            r_k = m.r_of(ks[0])
            r = r_k if rotation is not None else design_strength(r_k, loads.method)
            E, curve = bolt_material(r, BLOCK)
            law = name.replace("BOLTS", "BOLTLAW")
            _material(f, law, E, 0.0, curve)
            f.write(f"*SOLID SECTION, ELSET={name}, MATERIAL={law}\n\n")
        m.write_extra_sections(f, rotation, loads.method)
        if webs:
            r_web = (m.web_r_ult if rotation is not None
                     else design_strength(m.web_r_ult, loads.method))
            E, curve = bolt_material(r_web, BLOCK)
            _material(f, "WEBLAW", E, 0.0, curve)
            f.write("*SOLID SECTION, ELSET=WEBBOLTS, MATERIAL=WEBLAW\n\n")
            f.write(f"*SPRING, ELSET=CLAMP\n2, 2\n{K_CLAMP:.6e}\n")
            if m.gap > 0:
                k1 = bolt_stiffness(r_web)
                for name, sign in (("GAPPOS", 1), ("GAPNEG", -1)):
                    f.write(f"*GAP, ELSET={name}\n{m.gap:.6e}, {sign}, 0, 0, , "
                            f"{GAP_PENALTY * k1:.6e}\n")
                f.write(f"*SPRING, ELSET=FREE\n1, 1\n{GAP_SOFT * k1:.6e}\n")
        k_face = CONTACT * m.plate_steel.E / m.thickness
        for k, (area, _) in enumerate(sorted(groups.items())):
            kc = k_face * area
            f.write(f"*GAP, ELSET=CONTACT{k + 1}\n0.0, -1, 0, 0, , {kc:.6e}, "
                    f"{kc * SMOOTH:.6e}\n")
        if bolts:
            f.write(f"*SPRING, ELSET=TENSION\n1, 1\n{m.tension_stiffness:.6e}\n")
        if bolts and not real:
            f.write("*BOUNDARY\nCUBEROT, 1, 3\n")
        _beam_step(f, m, loads, mid_ref, mid_rot, rotation, increments, initial,
                   max_increment)
        prints = ("*NODE PRINT, NSET=BOLTREF\nU\n" if bolts or webs else "") + \
            "*NODE PRINT, NSET=ROT\nU\n*NODE PRINT, NSET=WELD\nRF\n" + \
            ("*NODE PRINT, NSET=TENS\nU\n" if bolts else "") + "*NODE PRINT, NSET=MIDREF\nU\n" + \
            "*NODE PRINT, NSET=MIDROT\nRF\n"  # the moment at midspan, for the equilibrium
        f.write(prints + flange_prints + m.extra_prints())
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


def _bolt_laws(m: FaceModel) -> list[tuple[str, list[int]]]:
    """Element sets of the bolts to the support, one per nominal strength: BOLTS, then
    BOLTS2, BOLTS3... (a seat and its top angle bear on different thicknesses)."""
    groups: dict[float, list[int]] = {}
    for k in range(len(m.bolt_yz)):
        groups.setdefault(round(m.r_of(k), 3), []).append(k)
    return [("BOLTS" if i == 0 else f"BOLTS{i + 1}", ks)
            for i, ks in enumerate(groups.values())]


def _web_bolt_elements(f, m: FaceModel, webs: list[list[int]], eid: int, extra: int) -> int:
    """Double angle: the bolts through the web, as in the single plate (a cube of bolt
    material between the web hole and the holes of the angles, the clamp across the
    joint and the gaps of the hole clearance along the beam)."""
    if not webs:
        return eid
    gap = m.gap > 0
    f.write("*ELEMENT, TYPE=C3D8, ELSET=WEBBOLTS\n")
    for ids in webs:
        eid += 1
        f.write(f"{eid}, " + ", ".join(str(v) for v in ids[6:]) + "\n")
    f.write("*ELEMENT, TYPE=SPRING2, ELSET=CLAMP\n")
    for ids in webs:
        eid += 1
        f.write(f"{eid}, {ids[2]}, {ids[0]}\n")
    if gap:
        for name in ("GAPPOS", "GAPNEG"):
            f.write(f"*ELEMENT, TYPE=GAPUNI, ELSET={name}\n")
            for ids in webs:
                eid += 1
                f.write(f"{eid}, {ids[0]}, {ids[4]}\n")
        f.write("*ELEMENT, TYPE=SPRING2, ELSET=FREE\n")
        for ids in webs:
            eid += 1
            f.write(f"{eid}, {ids[0]}, {ids[4]}\n")
    for k, ids in enumerate(webs):
        joint = m.nodes[ids[0] - 1]
        legs = m.leg_holes[m.legs * k:m.legs * (k + 1)]
        for plies, ref, rot, block in ((legs, ids[0], ids[1], [] if gap else ids[10:]),
                                       ([m.web_holes[k]], ids[2], ids[3], ids[6:10])):
            follow(f, m.nodes, plies, [(ref, joint), *((i, m.nodes[i - 1]) for i in block)],
                   rotation=rot)
        if len(legs) == 2:  # the bolt keeps the two angles together, on the web
            first = extra + 4 * k + 1
            f.write("*NODE\n")
            for i in range(first, first + 4):
                f.write(f"{i}, " + ", ".join(f"{v:.5f}" for v in joint) + "\n")
            for j, leg in enumerate(legs):
                follow(f, m.nodes, [leg], [(first + 2 * j, joint)], rotation=first + 2 * j + 1)
            for name, dof, node, stiffness in (("GRIP", 2, first, K_CLAMP),
                                               ("TILTX", 1, first + 1, K_CLAMP * BLOCK ** 2),
                                               ("TILTZ", 3, first + 1, K_CLAMP * BLOCK ** 2)):
                eid += 1
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET={name}{k + 1}\n{eid}, {node}, {node + 2}\n"
                        f"*SPRING, ELSET={name}{k + 1}\n{dof}, {dof}\n{stiffness:.6e}\n")
        if gap:  # the far face of the cube slides in the holes of the angles along x
            f.write(f"*NSET, NSET=WB{k + 1}\n" + ", ".join(str(v) for v in ids[10:]) + "\n")
            f.write(f"*RIGID BODY, NSET=WB{k + 1}, REF NODE={ids[4]}, ROT NODE={ids[5]}\n")
            f.write("*EQUATION\n")
            for a, b, dofs in ((ids[4], ids[0], (2, 3)), (ids[5], ids[1], (1, 2, 3))):
                for dof in dofs:
                    f.write(f"2\n{a}, {dof}, 1.0, {b}, {dof}, -1.0\n")
    return eid


def bolt_shears(u: dict, m: FaceModel) -> list[float]:
    """Deformation of each bolt [mm]: for the bolts to the support, the slip (y, z) of
    the free face of its cube against the other face (fixed, or moving with the patch
    of the real support); then, for the bolts through the web, the slip (x, z) of the
    cube past the hole clearance, as in the single plate."""
    out = []
    for k in range(len(m.bolt_yz)):
        ids = m.bolt_ids(k)
        v = u.get(ids[3])
        g = u.get(ids[2], (0.0, 0.0, 0.0)) if m.real_support else (0.0, 0.0, 0.0)
        out.append(math.hypot(v[1] - g[1], v[2] - g[2]) if v is not None else 0.0)
    for k in range(len(m.bolt_xz)):
        ids = m.web_bolt_ids(k)
        uw, ub = u.get(ids[2]), u.get(ids[4] if m.gap > 0 else ids[0])
        out.append(math.hypot(ub[0] - uw[0], ub[2] - uw[2])
                   if uw is not None and ub is not None else 0.0)
    return out


def bolt_tensions(u: dict, m: FaceModel) -> list[float]:
    """Tension of each bolt [N] from the stretch of its spring, between the hole patch
    of the plate and the support (a fixed node, or the patch of the real support);
    none in compression: the face then bears on the support next to the bolt."""
    out = []
    zero = (0.0, 0.0, 0.0)
    for k in range(len(m.bolt_yz)):
        ids = m.bolt_ids(k)
        stretch = u.get(ids[0], zero)[0] - u.get(ids[2], zero)[0]
        out.append(max(m.tension_stiffness * stretch, 0.0))
    return out


def connection_forces(rf: dict, m) -> tuple[float, float, float]:
    """(V, N, M) the support takes from the connection, from the reactions of the set
    WELD: shear, axial (tension positive) and moment about the centre of the plate at
    the support face [N, N, N·mm]. With a real support the reactions are those of the
    ends of its segment, so their arm along x counts too. With a rigid support the shear
    of the bolts acts at the face: the couple that its cube, which does not turn, takes
    on its fixed nodes is not a moment of the connection."""
    ends = set(m.support_ends.tolist()) if m.support_ends is not None else set()
    cubes = (set() if m.real_support else
             {i for k in range(len(m.bolt_yz)) for i in m.bolt_ids(k)[5:9]})
    V = N = M = 0.0
    for nid, f in rf.items():
        x, _, z = m.nodes[nid - 1]
        V += f[2]
        N += -f[0]
        if nid in cubes:
            continue
        M += -f[0] * (z - m.plate_center_z) + (f[2] * x if nid in ends else 0.0)
    return V, N, M


def tension_rupture(m: FaceModel) -> float:
    """Nominal tensile strength of one bolt to the support, F_nt A_b (AISC 360-22 J3.6)
    [N]; 0 without bolts to the support."""
    if not m.bolt_yz:
        return 0.0
    return m.bolt_Fnt * math.pi * m.bolt_d ** 2 / 4


@dataclass
class FaceResult(FemResult):
    bolt_tensions: list[float] | None = None
    """Tension of each bolt [N]."""
    extra: dict | None = None
    """What a seat adds (:meth:`FaceModel.extra_results`)."""


def read_result(base: Path, m: FaceModel, run, method: Method = Method.LRFD) -> FaceResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    defs = bolt_shears(dat.get("displacements/BOLTREF", {}), m)
    ns = len(m.bolt_yz)
    r_web = design_strength(m.web_r_ult, method)
    forces = [bolt_force(design_strength(m.r_of(k), method) if k < ns else r_web, d)
              for k, d in enumerate(defs)]
    tensions = bolt_tensions(dat.get("displacements/TENS", {}), m)
    V, N, M = connection_forces(dat.get("forces/WELD", {}), m)
    ur = dat.get("displacements/ROT", {})
    top, bot = m.rotation_nodes
    ux_t = np.mean([ur[i][0] for i in top if i in ur]) if ur else 0.0
    ux_b = np.mean([ur[i][0] for i in bot if i in ur]) if ur else 0.0
    rotation = float((ux_t - ux_b) / m.rotation_arm)
    frd = read_frd(base.with_suffix(".frd"))
    n = m.mesh_nodes
    peeq = np.zeros(len(m.nodes))
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= n
        peeq[ids[keep] - 1] = values[keep][:, 0]
    plate_peeq = float(peeq[m.plate - 1].mean(axis=1).max()) if len(m.plate) else 0.0
    beam_peeq = float(peeq[m.beam - 1].mean(axis=1).max()) if len(m.beam) else 0.0
    support_peeq = (float(peeq[m.support - 1].mean(axis=1).max())
                    if m.real_support and len(m.support) else 0.0)
    return FaceResult(run.converged, run.step_time if run.step else 0.0, forces, defs,
                      abs(V), N, M, 0.0, 0.0, rotation, plate_peeq, beam_peeq, run.seconds,
                      run.increments, support_peeq=support_peeq, bolt_tensions=tensions,
                      extra=m.extra_results(dat, peeq, method))


def _bolt_check(res: FaceResult, m: FaceModel, ed: Edition, combo: str, method: Method,
                web: bool = False, single: bool = False) -> CheckResult:
    """The most deformed bolt against Δ_max = 0.34 in (the cube follows the Part 7 law
    with the available strength of one bolt): the bolts to the support or, with
    ``web``, the bolts through the beam web (double shear, or ``single`` with one angle,
    past the hole clearance)."""
    clause = f"{ed.aisc} J3.7, J3.11; AISC Manual Parte 7; FEM"
    ns = len(m.bolt_yz)
    picks = range(ns, len(res.bolt_deformations)) if web else range(ns)
    c = _calc(method, combo)
    if web:
        rn = c.step(r"R_{ult}", r"\min(F_{nv}A_b,\ k\,d\,t\,F_u,\ k\,d\,t_w\,F_u)" if single
                    else r"\min(2F_{nv}A_b,\ 2k\,d\,t\,F_u,\ k\,d\,t_w\,F_u)",
                    m.web_r_ult, Kind.FORCE, f"{ed.aisc} J3.7, J3.11")
    else:
        rn = c.step(r"R_{ult}", r"\min(F_{nv}A_b,\ k\,d\,t\,F_u)", m.r_ult, Kind.FORCE,
                    f"{ed.aisc} J3.7, J3.11")
    c.available(rn, BOLT_RESISTANCE, Kind.FORCE, f"{ed.aisc} J3.7", "R_{ult}")
    if web:
        c.step(r"g", "holgura del agujero (horizontal)", m.gap, Kind.LENGTH,
               f"{ed.aisc} Tabla J3.3")
    worst = max(picks, key=lambda i: res.bolt_deformations[i])
    c.step("r_u", r"\phi R_{ult}(1 - e^{-10\Delta})^{0.55}", res.bolt_forces[worst], Kind.FORCE,
           "AISC Manual Parte 7")
    delta = c.step(r"\Delta", r"\text{FEM}", res.bolt_deformations[worst], Kind.LENGTH, "FEM")
    cap = c.step(r"\Delta_{max}", "0.34 in", DELTA_MAX, Kind.LENGTH, "AISC Manual Parte 7")
    # the end plate has only bolts to the support: they keep the single-plate id
    key = "shear_tab.fem_bolt" if web or not m.bolt_xz else "shear_tab.fem_bolt_support"
    return c.result(key, clause, delta, cap, Kind.LENGTH)


def _tension_check(res: FaceResult, m: FaceModel, ed: Edition, combo: str,
                   method: Method) -> CheckResult:
    """The bolt with the largest tension (prying of the end plate included, from the
    contact of the face), with its shear: combined tension and shear, AISC 360-22
    J3.8."""
    tensions = res.bolt_tensions or [0.0]
    k = max(range(len(tensions)), key=lambda i: tensions[i])
    r = rod_combined(tensions[k], res.bolt_forces[k], m.bolt_d, m.bolt_Fnt, m.bolt_Fnv, 0.0,
                     ed, method, combo)
    # every configuration, the double angle too: the FEM tension enters the verdict with
    # the analytic checks and the larger governs (openfemconex.verdict). For the double
    # angle the Manual designs these bolts for shear only; the model adds the prying of
    # the legs, local to the thin angles (the real support hardly lowers it).
    return r.model_copy(update={"id": "shear_tab.fem_bolt_tension",
                                "text_id": "check.shear_tab.fem_bolt_tension",
                                "clause": r.clause.split(";")[0] + "; FEM"})


def _weld_check(st: ShearTab, res: FaceResult, m: WeldedModel, ed: Edition, combo: str,
                method: Method) -> CheckResult:
    """The welds of the angles to the HSS column where their force per unit length is
    largest. The flare-bevel-groove weld counts as the fillet with its throat, without the
    directional increase of the fillets."""
    across, along = (res.extra or {}).get("weld") or (0.0, 0.0)
    p = st.plate
    size = p.support_weld
    if st.corner_weld:
        size = flare_equivalent_fillet(p.hss.t, p.flare_process, p.support_Fu, p.FEXX)
        across, along = 0.0, math.hypot(across, along)
    r = fillet_weld_line(across, along, size, ELECTRODES[st.electrode].FEXX, 1, ed, method,
                         combo)
    return r.model_copy(update={"id": "shear_tab.fem_weld", "text_id": "check.shear_tab.fem_weld"})


def fem_checks(st: ShearTab, res: FaceResult, m: FaceModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    label = f"{combo} · FEM"
    out = [_bolt_check(res, m, ed, label, method)] if m.bolt_yz else []
    if m.bolt_xz:
        out.append(_bolt_check(res, m, ed, label, method, web=True, single=st.single_angle))
    if m.bolt_yz:
        out.append(_tension_check(res, m, ed, label, method))
    if isinstance(m, WeldedModel):
        out.append(_weld_check(st, res, m, ed, label, method))
    out += [_strain("shear_tab.fem_plate_strain", res.plate_peeq, strain_limit, label),
            _strain("shear_tab.fem_beam_strain", res.beam_peeq, strain_limit, label)]
    if m.real_support:
        out.append(_strain("shear_tab.fem_support_strain", res.support_peeq, strain_limit,
                           label))
    if not res.converged:
        out.append(unconverged("shear_tab.fem_converged", res.fraction, label, method))
    return out
