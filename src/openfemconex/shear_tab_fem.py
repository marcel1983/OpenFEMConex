# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a single-plate shear connection.

Unlike the other connections, this one does not map onto the base plate model: the
plate is welded by its edge to the support and the beam web is bolted to its face.
The model is its own, made of hexahedra (C3D8I) on tensor grids:

* the **plate**, welded to a rigid support: the nodes of its edge at x = 0 are fixed
  (the support flexibility is left out: local bending of a column or girder web is a
  separate check);
* the **beam**, as an I-shape with its cope, from its end (x = setback) to midspan.
  The midspan section is a rigid face (plane sections) held by symmetry: no rotation,
  no lateral displacement; it is free along the beam so the axial force P is applied
  there. The gravity load is spread on the top flange so that the reaction at the
  connection is V. With the beam to midspan the moment the connection takes comes
  from its own stiffness, not from an assumed inflection point;
* the **bolts**: the steel around each hole (plate and web, :mod:`.holes`) is joined by
  springs in the plane of the plate (along x and z) that follow the load-deformation
  curve of the bolt group method of AISC Manual Part 7, R = R_d (1 − e^(−10Δ))^0.55
  with Δ in inches, the same law behind the instantaneous centre. R_d is the
  available strength of one bolt, φ R_ult or R_ult/Ω, with R_ult the least of shear
  and bearing on the plate and on the web; along the beam the bolt first slides
  through the clearance of the holes (bolt centred). A stiff spring across the joint
  (y) stands for the clamping of the bolt;
* a **through plate** crosses the HSS column: it goes on through the slots of the
  front and the back wall, and each wall holds both faces of the plate with the springs
  of its fillets, along the edges of its slot;
* the floor braces the top flange laterally (its centre line is held in y);
* steel elastic-plastic (bilinear, as in the other models).

Axes: x along the beam from the support face, y across (the plate on the +y side of
the web), z up with z = 0 at the top of the beam. Units: N, mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import ELECTRODES
from openconex.kernel.design import Resistance, available
from openconex.units import Kind

from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line
from openfemconex.holes import EDGE, Hole, follow, hole_diameter, open_holes
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_support_fem import (
    SUPPORT,
    WELD_STIFFNESS,
    build_support,
    uses_real_support,
)
from openfemconex.shear_tab_project import ShearTab
from openfemconex.st_scene import plate_width
from openfemconex.verdict import unconverged

__all__ = ["STRAIN_LIMIT", "FemModel", "FemResult", "FemSide", "bolt_curve", "build_model",
           "fem_checks", "solve_combination", "write_inp"]

STRAIN_LIMIT = 0.05
CONTACT_TENSION = 0.02
"""σ∞ of the linear pressure-overclosure law of the plates that bolts clamp [MPa]: the
tension that a contact holds before it opens. Over a whole plate it adds up, and it
unloads the bolts: with 0.5 MPa a lightly loaded joint gave bolts with no tension."""
INCH = 25.4
PLATE, BEAM = 1, 2
"""Part numbers (cell data ``part`` of the .vtu)."""
DELTA_MAX = 0.34 * INCH
"""Deformation of a bolt at its ultimate strength (AISC Manual Part 7) [mm]."""
K_CLAMP = 1.0e6
"""Stiffness of the bolt across the joint (y) [N/mm]."""
EPS = 1e-3
"""Tolerance on coordinates (the nodes are rounded to 1e-4 mm)."""
BLOCK = 10.0
"""Side of the cube of bolt material [mm] (the model is geometrically linear, so the
size only scales the material)."""
BOLT_NODES = 14
"""Extra nodes of each bolt: plate ref, plate rot, web ref, web rot, cube ref, cube rot
and the 8 corners of the cube (the first 4 on the web side)."""
_CUBE = [(-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1),
         (1, -1, -1), (1, -1, 1), (1, 1, 1), (1, 1, -1)]
"""Corners of the cube as (y, x, z) signs, in the C3D8 order."""


# ------------------------------------------------------------------------- the bolt law
# Each bolt is a small cube of an elastic-plastic "bolt material" sheared between the
# web hole and the plate hole: its shear force follows the Part 7 law on the resultant
# slip (x, z), and the solver gets the consistent tangent of plasticity. (CalculiX
# follows a nonlinear spring with its secant stiffness, which does not converge where
# the bolt starts to bear after the hole clearance.) The clearance along the beam is a
# pair of gap elements between the cube and the plate hole.
GAP_PENALTY = 20.0
"""Stiffness of a closed gap, as a multiple of the first stiffness of the bolt."""
GAP_SOFT = 0.01
"""Stiffness of the spring across an open gap, as a fraction of the first stiffness of
the bolt (it keeps the bolt from being a mechanism inside the hole)."""


def bolt_deformation(delta: float, gap: float = 0.0) -> float:
    """Deformation of the bolt past the hole clearance [mm] for a relative slip
    ``delta``: |delta| − gap, zero inside the clearance."""
    return max(abs(delta) - gap, 0.0)


FIRST = DELTA_MAX * (1 / 12) ** 1.5
"""End of the elastic segment of the law, taken as a secant [mm] (the law has an
infinite slope at zero, which the solver cannot follow)."""


def _law(r: float, deformation: float) -> float:
    d = min(abs(deformation), DELTA_MAX)
    if d < FIRST:
        return r * (1 - math.exp(-10 * FIRST / INCH)) ** 0.55 * d / FIRST
    return r * (1 - math.exp(-10 * d / INCH)) ** 0.55


def bolt_curve(r: float, points: int = 24) -> list[tuple[float, float]]:
    """(force, deformation) of one bolt from zero, AISC Manual Part 7:
    R = r (1 − e^{−10Δ})^0.55 with Δ in inches, up to Δ_max = 0.34 in; a secant from
    zero to FIRST, flat past Δ_max."""
    law = [FIRST] + [DELTA_MAX * (k / points) ** 1.5 for k in range(1, points + 1)
                     if DELTA_MAX * (k / points) ** 1.5 > 1.5 * FIRST]
    return [(0.0, 0.0)] + [(_law(r, d), d) for d in law]


def bolt_stiffness(r: float) -> float:
    """First (elastic) stiffness of one bolt [N/mm]."""
    return _law(r, FIRST) / FIRST


def bolt_material(r: float, side: float) -> tuple[float, list[tuple[float, float]]]:
    """(E, plastic curve) of the cube of side ``side`` that follows the bolt law with
    strength ``r`` in shear (ν = 0, G = E/2): F = τ b², Δ = γ b, von Mises
    σ = √3 τ and ε_p = γ_p/√3."""
    k1 = bolt_stiffness(r)
    G = k1 / side
    curve = []
    for force, delta in bolt_curve(r)[1:]:
        tau = force / side ** 2
        gamma_p = max(delta / side - tau / G, 0.0)
        curve.append((math.sqrt(3) * tau, gamma_p / math.sqrt(3)))
    curve[0] = (curve[0][0], 0.0)
    return 2 * G, curve


def bolt_force(r: float, delta: float, gap: float = 0.0) -> float:
    """Force of the Part 7 law at the relative slip ``delta`` [mm] (magnitude), past
    the hole clearance ``gap``."""
    return _law(r, bolt_deformation(delta, gap))


def design_strength(r_ult: float, method: Method) -> float:
    """The strength of one bolt in the spring law: φ R_ult (LRFD) or R_ult/Ω (ASD), so
    that the group reaches its available strength when the critical bolt reaches Δ_max,
    as in the instantaneous center of rotation method (AISC Manual Part 7)."""
    return available(r_ult, BOLT_RESISTANCE, method)


BOLT_RESISTANCE = Resistance(0.75, 2.00)
"""φ and Ω of bolt shear and bearing (AISC 360-22 J3.7, J3.11)."""


def hole_clearance(st: ShearTab) -> float:
    """Free horizontal slip between the plate and the web with the bolt centred in both
    holes [mm]: half the clearance of the plate hole (standard or short slot along the
    beam) plus half the clearance of the standard hole of the web. Vertically the beam
    hangs on the bolts from erection, so there is no free slip."""
    from openconex.core.bolting import HoleType
    from openconex.core.model import BoltSpec

    b = st.plate.bolt
    web = BoltSpec(diameter=b.diameter, grade=b.grade, threads=b.threads,
                   hole=HoleType.STANDARD)
    plate_length = b.hole_dimensions[1]
    web_length = web.hole_dimensions[1]
    return max((plate_length - b.diameter) / 2 + (web_length - b.diameter) / 2, 0.0)


# ------------------------------------------------------------------------- the mesh
def _lines(points: list[float], lo: float, hi: float, size: float) -> list[float]:
    """Sorted grid lines through ``points`` within [lo, hi], no cell wider than
    ``size``."""
    keys = sorted({round(min(max(p, lo), hi), 4) for p in points} | {round(lo, 4),
                                                                   round(hi, 4)})
    keys = [k for i, k in enumerate(keys) if i == 0 or k - keys[i - 1] > 0.05 * size]
    out = [keys[0]]
    for a, b in zip(keys, keys[1:]):
        n = max(1, math.ceil((b - a) / size - 1e-9))
        out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return out


def _graded(a: float, b: float, first: float, ratio: float = 1.25,
            largest: float = 1e9) -> list[float]:
    """Lines from a to b, growing from ``first`` by ``ratio`` (b included)."""
    out, x, h = [], a, first
    while x + h < b - 0.3 * h:
        x += h
        out.append(x)
        h = min(h * ratio, largest)
    out.append(b)
    return out


class _Grid:
    """Hexahedra of one body on a tensor grid, with nodes shared between its cells."""

    def __init__(self, nodes: list, first_id: int) -> None:
        self.nodes = nodes  # shared list of coordinates of the whole model
        self.first = first_id
        self.ids: dict[tuple[float, float, float], int] = {}
        self.cells: list[list[int]] = []

    def node(self, x: float, y: float, z: float) -> int:
        key = (round(x, 4), round(y, 4), round(z, 4))
        if key not in self.ids:
            self.nodes.append(key)
            self.ids[key] = len(self.nodes)
        return self.ids[key]

    def fill(self, xs, ys, zs, keep) -> None:
        for i in range(len(xs) - 1):
            for j in range(len(ys) - 1):
                for k in range(len(zs) - 1):
                    cx, cy, cz = ((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2,
                                  (zs[k] + zs[k + 1]) / 2)
                    if not keep(cx, cy, cz):
                        continue
                    x0, x1, y0, y1, z0, z1 = xs[i], xs[i + 1], ys[j], ys[j + 1], zs[k], \
                        zs[k + 1]
                    self.cells.append([self.node(x0, y0, z0), self.node(x1, y0, z0),
                                       self.node(x1, y1, z0), self.node(x0, y1, z0),
                                       self.node(x0, y0, z1), self.node(x1, y0, z1),
                                       self.node(x1, y1, z1), self.node(x0, y1, z1)])


@dataclass
class FemModel:
    """Mesh, sets and data of the CalculiX model of one connection."""

    nodes: np.ndarray
    plate: np.ndarray
    """Connectivity (one-based node ids) of the plate hexahedra."""
    beam: np.ndarray
    weld_nodes: np.ndarray
    """Plate nodes on the support face (fixed)."""
    top_faces: list[tuple[list[int], float]]
    """Top-flange faces loaded by the gravity load: (4 node ids, area)."""
    mid_nodes: np.ndarray
    """Beam nodes of the midspan section."""
    plate_holes: list[np.ndarray]
    web_holes: list[np.ndarray]
    bolt_xz: list[tuple[float, float]]
    r_ult: float
    """Nominal strength of one bolt [N] (shear, or bearing on the plate or the web)."""
    rotation_nodes: tuple[np.ndarray, np.ndarray]
    """Web nodes near the top and the bottom of the web just past the plate, whose
    horizontal displacements give the rotation of the beam end."""
    rotation_arm: float
    span: float
    plate_steel: Steel
    beam_steel: Steel
    plate_length: float
    plate_center_z: float
    gap: float = 0.0
    """Free horizontal slip of each bolt (hole clearance) [mm]."""
    flange_nodes: np.ndarray | None = None
    """Nodes of the end of the bottom flange, the part that moves towards the support
    when the beam end rotates."""
    flange_gap: float = 0.0
    """Distance from the end of the bottom flange to the support face [mm]."""
    support: np.ndarray | None = None
    """Connectivity of the support hexahedra (:mod:`shear_support_fem`); None for a
    rigid support."""
    support_steel: Steel | None = None
    support_ends: np.ndarray | None = None
    """Nodes of the fixed ends of the support segment."""
    partners: np.ndarray | None = None
    """Support node facing each node of ``weld_nodes`` (single plate) or of
    ``face_nodes`` (end plate, double angle); 0 where the support has none."""
    mesh_nodes: int = 0
    """Nodes of the mesh (plate, beam, support); the extra nodes come after them."""
    weld_k: float = 0.0
    """Stiffness of each weld spring between the plate and the support [N/mm]."""
    flange_support: np.ndarray | None = None
    """Real support: face nodes in front of the end of the bottom flange (the flange
    closes the gap on them, which move too)."""
    support_mesh: Any = None
    """The real support (:class:`shear_support_fem.SupportMesh`); an HSS column carries
    the column load through it."""

    @property
    def real_support(self) -> bool:
        return self.support is not None

    @property
    def anchorage(self) -> Any:
        """The support when it is a plate embedded in concrete
        (:class:`.embedded_plate_fem.AnchorMesh`), else None."""
        return self.support_mesh if hasattr(self.support_mesh, "concrete") else None


def _bolt_r_ult(st: ShearTab) -> float:
    p = st.plate
    b = p.bolt
    shear = b.Fnv * b.area
    k = 2.4 if st.conn.element.deformation_considered else 3.0
    fu_web = p.beam_Fu
    return min(shear, k * b.diameter * p.thickness * p.plate_Fu,
               k * b.diameter * p.beam_tw * fu_web)


@dataclass
class _BeamSets:
    web: np.ndarray
    """Web nodes between the flanges."""
    top_faces: list
    mid: np.ndarray
    top: np.ndarray
    bottom: np.ndarray
    arm: float
    flange_end: np.ndarray
    x_end: float


def _beam_grid(st: ShearTab, nodes: list, h: float, W: float, x0: float, near_x: list,
               web_z: list, x_mid: float, shared: dict | None = None,
               near_y: list | None = None) -> tuple[_Grid, list[float], list[float]]:
    """Hexahedra of the beam from its end (x0) to midspan, with its cope: fine up to
    half a depth past the connection (width ``W``), graded beyond. ``near_x`` and
    ``web_z`` are grid lines the connection needs. Returns the grid, its x lines and
    the z lines of the web. ``shared`` maps coordinates to ids of nodes the beam shares
    with a part built before it (the web welded to an end plate). ``near_y`` are extra
    lines across the flanges (the edges and the bolts of a seat or of a top angle)."""
    b = st.beam
    d, bf, tf, tw = b.d, b.bf, b.tf, b.tw
    cope = st.cope
    c_len = cope.length if cope else 0.0
    c_top = max(cope.top, tf) if cope and cope.top > 0 else 0.0
    c_bot = max(cope.bottom, tf) if cope and cope.bottom > 0 else 0.0
    beam = _Grid(nodes, len(nodes) + 1)
    if shared:
        beam.ids.update(shared)
    x_fine = x0 + max(W - x0, 0) + d / 2
    xb = _lines([x0, x0 + c_len, *near_x, x_fine], x0, x_fine, h)
    xb += _graded(x_fine, x_mid, 1.5 * h, largest=max(2 * d / 3, 4 * h))
    zw = _lines(list(web_z) + [-c_top if c_top else -tf, -d + c_bot if c_bot else -d + tf],
                -d + tf, -tf, h)
    zb = [-d] + zw + [0.0]
    half = (bf - tw) / 2
    yb = sorted({round(v, 4) for v in
                 [-bf / 2, -bf / 2 + half / 3, -bf / 2 + 2 * half / 3, -tw / 2, 0.0, tw / 2,
                  tw / 2 + half / 3, tw / 2 + 2 * half / 3, bf / 2]})
    if near_y:  # the extra lines replace the thirds of the flange outstand, the same on
        # both sides; none closer than a tenth of a cell to another
        gap = 0.1 * half / 3
        kept = [tw / 2, bf / 2]
        for v in sorted({abs(v) for v in near_y}):
            if tw / 2 < v < bf / 2 and all(abs(v - k) > gap for k in kept):
                kept.append(v)
        lines = [s * v for v in kept for s in (-1, 1)] + [0.0]
        yb = sorted({round(v, 4) for v in _lines(lines, -bf / 2, bf / 2, half / 3)})

    def steel(cx: float, cy: float, cz: float) -> bool:
        if cz > -tf:  # top flange
            return abs(cy) < bf / 2 and not (c_top and cx < x0 + c_len)
        if cz < -d + tf:  # bottom flange
            return abs(cy) < bf / 2 and not (c_bot and cx < x0 + c_len)
        if abs(cy) > tw / 2:
            return False
        if cx < x0 + c_len and ((c_top and cz > -c_top) or (c_bot and cz < -d + c_bot)):
            return False
        return True

    beam.fill(xb, yb, zb, steel)
    return beam, xb, zw


def _beam_sets(st: ShearTab, coords: np.ndarray, beam: _Grid, xb: list[float], W: float,
               x_mid: float) -> _BeamSets:
    """Web nodes, loaded top faces, midspan section, rotation nodes (the web just past
    the connection, near both flanges) and the end of the bottom flange."""
    b = st.beam
    d, tf, tw = b.d, b.tf, b.tw
    beam_ids = np.array(sorted(beam.ids.values()))
    web = beam_ids[np.abs(coords[beam_ids - 1, 1]) <= tw / 2 + EPS]
    web = web[(coords[web - 1, 2] < -tf + EPS) & (coords[web - 1, 2] > -d + tf - EPS)]
    top_faces = []
    for cell in beam.cells:
        top = [n for n in cell[4:] if abs(coords[n - 1, 2]) < EPS]
        if len(top) == 4:
            c = coords[np.array(top) - 1]
            area = (c[:, 0].max() - c[:, 0].min()) * (c[:, 1].max() - c[:, 1].min())
            top_faces.append((top, area))
    mid = beam_ids[np.abs(coords[beam_ids - 1, 0] - x_mid) < EPS]
    xr = min(xb, key=lambda v: abs(v - (W + d / 4)))
    at_x = web[np.abs(coords[web - 1, 0] - xr) < EPS]
    zt, zbm = coords[at_x - 1, 2].max(), coords[at_x - 1, 2].min()
    top_n = at_x[np.abs(coords[at_x - 1, 2] - zt) < EPS]
    bot_n = at_x[np.abs(coords[at_x - 1, 2] - zbm) < EPS]
    bottom = beam_ids[np.abs(coords[beam_ids - 1, 2] + d) < EPS]
    x_end = coords[bottom - 1, 0].min()
    flange_end = bottom[np.abs(coords[bottom - 1, 0] - x_end) < EPS]
    return _BeamSets(web, top_faces, mid, top_n, bot_n, float(zt - zbm), flange_end,
                     float(x_end))


def build_model(st: ShearTab, size: float | None = None, fast: bool = False) -> FemModel:
    """Hexahedra of the plate and of the beam to midspan, with the bolt holes, the
    fixed weld line and the loaded faces (the end plate: :mod:`shear_face_fem`)."""
    if st.seat:
        from openfemconex import shear_seat_fem

        return shear_seat_fem.build_model(st, size, fast)
    if st.end_plate or st.double_angle:
        from openfemconex import shear_face_fem

        if st.double_angle:
            return shear_face_fem.build_angles_model(st, size, fast)
        return shear_face_fem.build_model(st, size, fast)
    p, b = st.plate, st.beam
    d, tw = b.d, b.tw
    db = p.bolt.diameter
    h = size or max(hole_diameter(db) / 3.0, 5.0)
    if fast:
        h *= 1.6
    r = hole_diameter(db) / 2
    W = plate_width(st)
    pts = st.bolt_points()
    bx = sorted({x for x, _ in pts})
    bz = sorted({-z for _, z in pts})
    z_top, z_bot = -st.plate_top, -st.plate_bottom
    span = st.span if st.span > 0 else 24 * d
    x_mid = max(span / 2, st.setback + W + 3 * d)
    nodes: list = []
    # ---------------------------------------------------------------- plate
    plate = _Grid(nodes, 1)
    xs = _lines([v + f * r for v in bx for f in (-1, 0, 1)], 0.0, W, h)
    if st.through:  # across the tube, as far as its back fillets need
        D, wall = st.tube[1], st.support.t
        xs = (_lines([-D, -D + wall], -D - through_overhang(st), -D + wall, h)
              + _lines([], -D + wall, -wall, 2 * h)[1:] + _lines([], -wall, 0.0, h)[1:]
              + xs[1:])
    zs = _lines([v + f * r for v in bz for f in (-1, 0, 1)], z_bot, z_top, h)
    ys = _lines([], tw / 2, tw / 2 + p.thickness, p.thickness / 2 + 1e-6)
    plate.fill(xs, ys, zs, lambda cx, cy, cz: True)
    # ---------------------------------------------------------------- beam
    zh = [v + f * r for v in bz for f in (-1, 0, 1)] + [z_top, z_bot]
    near = [W] + [v + f * r for v in bx for f in (-1, 0, 1)]
    beam, xb, _ = _beam_grid(st, nodes, h, W, st.setback, near, zh, x_mid)
    sup = None
    if uses_real_support(st):
        sup = build_support(st, nodes, ys, zs, h)
    coords = np.array(nodes, dtype=float)
    plate_cells = np.array(plate.cells, dtype=int)
    beam_cells = np.array(beam.cells, dtype=int)
    plate_ids = np.array(sorted(plate.ids.values()))
    weld = plate_ids[np.abs(coords[plate_ids - 1, 0]) < EPS]
    if st.through:  # both faces of the plate, at the outer face of each wall
        c = coords[plate_ids - 1]
        side = np.minimum(np.abs(c[:, 1] - ys[0]), np.abs(c[:, 1] - ys[-1])) < EPS
        at_wall = np.minimum(np.abs(c[:, 0]), np.abs(c[:, 0] + st.tube[1])) < EPS
        weld = plate_ids[side & at_wall]
    tol = r + EDGE  # a patch of 3 x 3 nodes on each face

    def hole(ids: np.ndarray, x: float, z: float) -> np.ndarray:
        c = coords[ids - 1]
        return ids[(np.abs(c[:, 0] - x) <= tol) & (np.abs(c[:, 2] - z) <= tol)]

    bs = _beam_sets(st, coords, beam, xb, W, x_mid)
    plate_holes = [hole(plate_ids, x, -z) for x, z in pts]
    web_holes = [hole(bs.web, x, -z) for x, z in pts]
    plate_steel = Steel(p.plate_Fy, p.plate_Fu)
    beam_steel = Steel(st.beam.material.Fy, st.beam.material.Fu)
    m = FemModel(coords, plate_cells, beam_cells, weld, bs.top_faces, bs.mid, plate_holes,
                 web_holes, [(x, -z) for x, z in pts], _bolt_r_ult(st),
                 (bs.top, bs.bottom), bs.arm, span, plate_steel, beam_steel, z_top - z_bot,
                 (z_top + z_bot) / 2, hole_clearance(st), bs.flange_end, bs.x_end,
                 mesh_nodes=len(coords))
    if sup is not None:
        # the weld: a stiff spring (x, y, z) between each node of the plate edge and the
        # support node at the same place
        m.support, m.support_steel, m.support_ends = sup.cells, sup.steel, sup.ends
        m.support_mesh = sup
        m.partners = (sup.at(coords[weld - 1]) if st.through
                      else sup.match(coords[weld - 1, 1:]))
        m.weld_k = WELD_STIFFNESS * E_STEEL * h
        m.flange_support = flange_support(sup, m, h)
    return _cut_holes(m, db)


def _cut_holes(m: FemModel, d: float) -> FemModel:
    """The holes of the bolts in the plate and in the web of the beam."""
    holes = [Hole(part, ids, (x, 0.0, z), 1, d, hole_diameter(d))
             for part, patches in (("plate", m.plate_holes), ("beam", m.web_holes))
             for (x, z), ids in zip(m.bolt_xz, patches, strict=True)]
    keep, heads = open_holes(m.nodes, {"plate": m.plate, "beam": m.beam}, holes)
    m.plate, m.beam = m.plate[keep["plate"]], m.beam[keep["beam"]]
    m.plate_holes, m.web_holes = heads[:len(m.bolt_xz)], heads[len(m.bolt_xz):]
    return m


def through_overhang(st: ShearTab) -> float:
    """How far a through plate goes past the back face of the tube [mm]: the leg of its
    fillet and 1/4 in."""
    return st.plate.weld + 0.25 * INCH


def flange_support(sup, m: FemModel, h: float) -> np.ndarray:
    """Face nodes of the support in front of the end of the bottom flange (empty when
    the support does not reach that far, as a girder web above the flange)."""
    if m.flange_nodes is None or not len(m.flange_nodes):
        return np.array([], dtype=int)
    return sup.nearest(m.nodes[m.flange_nodes - 1, 1:], 2 * h)


def _flange_sets(f, m: FemModel) -> str:
    """NSETs of the end of the bottom flange and of the support in front of it; the
    NODE PRINT lines that go with them."""
    prints = ""
    if m.flange_nodes is not None and len(m.flange_nodes):
        f.write("*NSET, NSET=FLANGE\n" + ",\n".join(str(v) for v in m.flange_nodes) + "\n")
        prints += "*NODE PRINT, NSET=FLANGE\nU\n"
    if m.flange_support is not None and len(m.flange_support):
        f.write("*NSET, NSET=FLANGESUP\n" + ",\n".join(str(v) for v in m.flange_support)
                + "\n")
        prints += "*NODE PRINT, NSET=FLANGESUP\nU\n"
    return prints


def fixed_nodes(m: FemModel) -> np.ndarray:
    """Single plate: the fixed nodes, the weld line on a rigid support or, on a real
    one, the ends of the support segment (and any node of the weld line the support
    does not face)."""
    if not m.real_support:
        return m.weld_nodes
    return np.concatenate([m.support_ends, m.weld_nodes[m.partners == 0]])


def weld_reactions(m: FemModel, rf: dict, u: dict) -> dict:
    """Single plate: force of the support on each node of the weld line [N]: the
    reaction of the fixed node on a rigid support, the force of the weld springs on a
    real one (k times the displacement of the support node relative to the plate)."""
    if not m.real_support:
        return {nid: f for nid, f in rf.items() if nid in set(m.weld_nodes.tolist())}
    out = {}
    zero = (0.0, 0.0, 0.0)
    for nid, partner in zip(m.weld_nodes.tolist(), m.partners.tolist()):
        if partner:
            a, b = u.get(nid, zero), u.get(partner, zero)
            out[nid] = tuple(m.weld_k * (b[i] - a[i]) for i in range(3))
        elif nid in rf:
            out[nid] = rf[nid]
    return out


# ------------------------------------------------------------------------- the deck
@dataclass(frozen=True)
class FemLoads:
    name: str
    V: float
    """Beam reaction at the connection [N], positive downwards."""
    P: float = 0.0
    """Axial force [N], positive in compression."""
    method: Method = Method.LRFD
    Nc: float = 0.0
    """HSS column: axial force of the column at the connection [N], compression
    positive."""
    Mc: float = 0.0
    """HSS column: moment of the column that compresses the loaded face [N·mm]."""


def write_inp(path: str | Path, m: FemModel, loads: FemLoads, *, increments: int = 200,
              initial: float = 0.1, max_increment: float = 0.2,
              rotation: float | None = None) -> Path:
    """The CalculiX deck of one combination. With ``rotation`` the deck is the one of
    the moment-rotation curve: the bolts with their nominal strength R_ult, the load of
    ``loads`` in a first step, and in a second step the midspan section turned by
    ``rotation`` [rad] with the load held, which turns the beam end on the
    connection; every increment is printed."""
    from openfemconex.inp import _material

    face = _face(m)
    if face is not None:
        return face.write_inp(path, m, loads, increments=increments, initial=initial,
                              max_increment=max_increment, rotation=rotation)

    path = Path(path)
    n = len(m.nodes)
    extra = n
    with path.open("w") as f:
        f.write("** OpenFEMConex: single-plate shear connection\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
        refs = []
        h = BLOCK / 2
        for k, (x, z) in enumerate(m.bolt_xz):
            ids = list(range(extra + 1, extra + BOLT_NODES + 1))
            for _ in range(6):  # plate ref, plate rot, web ref, web rot, bolt ref, rot
                extra += 1
                f.write(f"{extra}, {x:.5f}, 0.0, {z:.5f}\n")
            for dy, dx, dz in _CUBE:  # the cube of the bolt material
                extra += 1
                f.write(f"{extra}, {x + dx * h:.5f}, {dy * h:.5f}, {z + dz * h:.5f}\n")
            refs.append(ids)
        extra += 1
        mid_ref = extra
        extra += 1
        mid_rot = extra
        xm = float(m.nodes[m.mid_nodes[0] - 1, 0])
        for nid in (mid_ref, mid_rot):
            f.write(f"{nid}, {xm:.5f}, 0.0, {float(m.nodes[m.mid_nodes - 1, 2].mean()):.5f}\n")
        anchorage = m.anchorage
        if anchorage is not None:
            extra = anchorage.write_nodes(f, extra)
        eid = 0
        # the curve keeps the beam elastic past the connection: its own plastic hinge
        # is not part of the connection (and would stop the rotation)
        far = np.zeros(len(m.beam), dtype=bool)
        if rotation is not None:
            reach = float(m.nodes[m.plate - 1, 0].max()) + m.plate_length
            far = m.nodes[m.beam - 1, 0].mean(axis=1) > reach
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
        if real:  # the weld joins the edge of the plate to the face of the support
            pairs = [(a, b) for a, b in zip(m.weld_nodes.tolist(), m.partners.tolist()) if b]
            for axis in "XYZ":
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=WELD{axis}\n")
                for a, b in pairs:
                    eid += 1
                    f.write(f"{eid}, {a}, {b}\n")
        if anchorage is not None:
            eid = anchorage.write_elements(f, eid)
        gap = m.gap > 0
        f.write("*ELEMENT, TYPE=C3D8, ELSET=BOLTS\n")
        for ids in refs:
            eid += 1
            f.write(f"{eid}, " + ", ".join(str(v) for v in ids[6:]) + "\n")
        f.write("*ELEMENT, TYPE=SPRING2, ELSET=CLAMP\n")
        for ids in refs:  # the bolt clamps the plate on the web (y)
            eid += 1
            f.write(f"{eid}, {ids[2]}, {ids[0]}\n")
        if gap:
            for name in ("GAPPOS", "GAPNEG"):
                f.write(f"*ELEMENT, TYPE=GAPUNI, ELSET={name}\n")
                for ids in refs:
                    eid += 1
                    f.write(f"{eid}, {ids[0]}, {ids[4]}\n")
            f.write("*ELEMENT, TYPE=SPRING2, ELSET=FREE\n")
            for ids in refs:
                eid += 1
                f.write(f"{eid}, {ids[0]}, {ids[4]}\n")
        for k, ((x, z), ids) in enumerate(zip(m.bolt_xz, refs, strict=True)):
            corners = [(i, (x + dx * h, dy * h, z + dz * h))
                       for i, (dy, dx, dz) in zip(ids[6:], _CUBE, strict=True)]
            for under, ref, rot, block in ((m.plate_holes[k], ids[0], ids[1],
                                            [] if gap else corners[4:]),
                                           (m.web_holes[k], ids[2], ids[3], corners[:4])):
                follow(f, m.nodes, [under], [(ref, (x, 0.0, z)), *block], rotation=rot)
            if gap:  # the far face of the cube slides in the plate hole along x
                f.write(f"*NSET, NSET=HB{k + 1}\n" + ", ".join(str(v) for v in ids[10:])
                        + "\n")
                f.write(f"*RIGID BODY, NSET=HB{k + 1}, REF NODE={ids[4]}, "
                        f"ROT NODE={ids[5]}\n")
                f.write("*EQUATION\n")
                for a, b, dofs in ((ids[4], ids[0], (2, 3)), (ids[5], ids[1], (1, 2, 3))):
                    for dof in dofs:
                        f.write(f"2\n{a}, {dof}, 1.0, {b}, {dof}, -1.0\n")
        f.write("*NSET, NSET=MID\n" + ",\n".join(str(v) for v in m.mid_nodes) + "\n")
        f.write(f"*RIGID BODY, NSET=MID, REF NODE={mid_ref}, ROT NODE={mid_rot}\n")
        f.write("*NSET, NSET=WELD\n" + ",\n".join(str(v) for v in fixed_nodes(m)) + "\n")
        if real:
            line = np.concatenate([m.weld_nodes, m.partners[m.partners > 0]])
            f.write("*NSET, NSET=WLINE\n" + ",\n".join(str(v) for v in line) + "\n")
        f.write("*NSET, NSET=BOLTREF\n" + ",\n".join(f"{i[0]}, {i[2]}, {i[4]}" for i in refs)
                + "\n")
        f.write("*NSET, NSET=ROT\n" + ",\n".join(
            str(v) for v in np.concatenate(m.rotation_nodes)) + "\n")
        f.write(f"*NSET, NSET=MIDREF\n{mid_ref}\n")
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
            for k, axis in enumerate("XYZ", start=1):
                f.write(f"*SPRING, ELSET=WELD{axis}\n{k}, {k}\n{m.weld_k:.6e}\n")
        if anchorage is not None:
            anchorage.write_sections(f)
        if far.any():
            _material(f, "BEAMELASTIC", m.beam_steel.E, m.beam_steel.nu)
            f.write("*SOLID SECTION, ELSET=BEAMFAR, MATERIAL=BEAMELASTIC\n\n")
        r = m.r_ult if rotation is not None else design_strength(m.r_ult, loads.method)
        E, curve = bolt_material(r, BLOCK)
        _material(f, "BOLTLAW", E, 0.0, curve)
        f.write("*SOLID SECTION, ELSET=BOLTS, MATERIAL=BOLTLAW\n\n")
        f.write(f"*SPRING, ELSET=CLAMP\n2, 2\n{K_CLAMP:.6e}\n")
        if gap:
            k1 = bolt_stiffness(r)
            for name, sign in (("GAPPOS", 1), ("GAPNEG", -1)):
                f.write(f"*GAP, ELSET={name}\n{m.gap:.6e}, {sign}, 0, 0, , "
                        f"{GAP_PENALTY * k1:.6e}\n")
            f.write(f"*SPRING, ELSET=FREE\n1, 1\n{GAP_SOFT * k1:.6e}\n")
        _beam_step(f, m, loads, mid_ref, mid_rot, rotation, increments, initial,
                   max_increment)
        prints = ("*NODE PRINT, NSET=BOLTREF\nU\n*NODE PRINT, NSET=ROT\nU\n"
                  "*NODE PRINT, NSET=WELD\nRF\n*NODE PRINT, NSET=MIDREF\nU\n")
        if real:
            prints += "*NODE PRINT, NSET=WLINE\nU\n"
        if anchorage is not None:
            prints += anchorage.PRINTS
        f.write(prints + flange_prints)
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


def _beam_step(f, m: FemModel, loads: FemLoads, mid_ref: int, mid_rot: int,
               rotation: float | None, increments: int, initial: float,
               max_increment: float) -> None:
    """Bracing of the top flange, boundary conditions of the support (set WELD) and of
    the midspan, the step and the gravity load; with ``rotation``, the single step of
    the moment-rotation curve (the load up to LOADED, then the turn)."""
    # the floor braces the top flange laterally (a beam with a slab or a deck)
    ids = np.unique(m.beam)
    c = m.nodes[ids - 1]
    brace = np.setdiff1d(ids[(np.abs(c[:, 1]) < EPS) & (np.abs(c[:, 2]) < EPS)],
                         m.mid_nodes)
    f.write("*NSET, NSET=BRACE\n" + ",\n".join(str(v) for v in brace) + "\n")
    f.write("*BOUNDARY\nWELD, 1, 3\nBRACE, 2, 2\n")
    f.write(f"{mid_ref}, 2, 2\n{mid_rot}, 1, 3\n")
    amplitude = ""
    if rotation is not None:
        # one step (CalculiX does not carry the gap elements into a second step):
        # the load up to LOADED, then the turn of the midspan with the load held
        f.write(f"*AMPLITUDE, NAME=LOAD\n0, 0, {LOADED}, 1, 1, 1\n"
                f"*AMPLITUDE, NAME=TURN\n0, 0, {LOADED}, 0, 1, 1\n")
        amplitude = ", AMPLITUDE=LOAD"
        increments, initial, max_increment = 4 * increments, 0.02, TURN_INCREMENT
    f.write(f"*STEP, INC={increments}\n*STATIC\n{initial}, 1.0, 1e-6, {max_increment}\n")
    # more iterations before a cutback: the bolts soften along the way
    f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 30, 15, 4, 0, 10\n")
    if rotation is not None:
        f.write(f"*BOUNDARY, AMPLITUDE=TURN\n{mid_rot}, 2, 2, {rotation:.6e}\n")
    f.write(f"*CLOAD{amplitude}\n")
    total = sum(a for _, a in m.top_faces)
    q = loads.V / total if total > 0 else 0.0
    load: dict[int, float] = {}
    for ids, area in m.top_faces:
        for nid in ids:
            load[nid] = load.get(nid, 0.0) - q * area / 4
    for nid, value in sorted(load.items()):
        f.write(f"{nid}, 3, {value:.6e}\n")
    if loads.P:
        f.write(f"{mid_ref}, 1, {-loads.P:.6e}\n")
    sup = m.support_mesh
    push = (sup.column_push(m.nodes, loads.Nc, abs(loads.Mc), m.support_steel.E)
            if sup is not None else {})
    if push:  # the HSS column load: the upper end pushed down (shear_support_fem)
        f.write(f"*BOUNDARY{amplitude}\n")
        for nid, value in sorted(push.items()):
            f.write(f"{nid}, 3, 3, {value:.6e}\n")


# ------------------------------------------------------------------------- results
@dataclass
class FemResult:
    """What the checks and the report need from one CalculiX run."""

    converged: bool
    fraction: float
    """Fraction of the load reached."""
    bolt_forces: list[float]
    """Resultant force of each bolt [N] (order of ``ShearTab.bolt_points``)."""
    bolt_deformations: list[float]
    """Deformation of each bolt past the hole clearance [mm]."""
    V: float
    N: float
    M: float
    """Forces at the weld line from the reactions: shear, axial (tension positive) and
    moment about the centre of the plate [N, N, N·mm]."""
    weld_normal: float
    weld_shear: float
    """Forces per unit length of weld [N/mm] where they are largest, from the reactions
    of the weld line averaged over a tenth of the plate length (normal tension
    positive)."""
    rotation: float
    """Rotation of the beam end relative to the support [rad]."""
    plate_peeq: float
    beam_peeq: float
    seconds: float = 0.0
    increments: int = 0
    support_peeq: float = 0.0
    """Largest plastic strain of the real support (0 with a rigid support)."""
    anchorage: Any = None
    """Plate embedded in concrete: forces of the studs and of the contact
    (:class:`.embedded_plate_fem.AnchorResult`)."""

    def to_dict(self) -> dict:
        out = dict(self.__dict__)
        if self.anchorage is not None:
            out["anchorage"] = self.anchorage.to_dict()
        return out


def bolt_shears(u: dict, m: FemModel) -> list[float]:
    """Deformation of each bolt [mm]: the resultant shear (x, z) of its cube, between
    the web hole and the face that bears on the plate hole past the clearance."""
    face = _face(m)
    if face is not None:
        return face.bolt_shears(u, m)
    n = len(m.nodes)
    out = []
    for k in range(len(m.bolt_xz)):
        base = n + BOLT_NODES * k
        far = base + 5 if m.gap > 0 else base + 1
        uw, ub = u.get(base + 3), u.get(far)
        if uw is None or ub is None:
            out.append(0.0)
            continue
        out.append(math.hypot(ub[0] - uw[0], ub[2] - uw[2]))
    return out


def _face(m: FemModel):
    """The module of the end-plate model (or of the seat model) when ``m`` is one, else
    None."""
    from openfemconex import shear_face_fem, shear_seat_fem

    if isinstance(m, shear_seat_fem.SeatModel):
        return shear_seat_fem
    return shear_face_fem if isinstance(m, shear_face_fem.FaceModel) else None


def read_result(base: Path, m: FemModel, run, method: Method = Method.LRFD) -> FemResult:
    face = _face(m)
    if face is not None:
        return face.read_result(base, m, run, method)
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    n = len(m.nodes)
    defs = bolt_shears(dat.get("displacements/BOLTREF", {}), m)
    r = design_strength(m.r_ult, method)
    forces = [bolt_force(r, d) for d in defs]
    rf = weld_reactions(m, dat.get("forces/WELD", {}), dat.get("displacements/WLINE", {}))
    V, N, M = _weld_forces(rf, m)
    fn, fv = _weld_flow(rf, m)
    ur = dat.get("displacements/ROT", {})
    top, bot = m.rotation_nodes
    ux_t = np.mean([ur[i][0] for i in top if i in ur]) if ur else 0.0
    ux_b = np.mean([ur[i][0] for i in bot if i in ur]) if ur else 0.0
    rotation = float((ux_t - ux_b) / m.rotation_arm)
    frd = read_frd(base.with_suffix(".frd"))
    peeq = np.zeros(n)
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= n
        peeq[ids[keep] - 1] = values[keep][:, 0]
    plate_peeq = float(peeq[m.plate - 1].mean(axis=1).max()) if len(m.plate) else 0.0
    beam_peeq = float(peeq[m.beam - 1].mean(axis=1).max()) if len(m.beam) else 0.0
    support_peeq = (float(peeq[m.support - 1].mean(axis=1).max())
                    if m.real_support and len(m.support) else 0.0)
    anchorage = None
    if m.anchorage is not None:
        from openfemconex.embedded_plate_fem import anchor_result

        anchorage = anchor_result(m.anchorage, m.nodes, dat.get("displacements/STUDREF", {}),
                                  dat.get("displacements/PRESSED", {}))
    return FemResult(run.converged, run.step_time if run.step else 0.0, forces, defs,
                     abs(V), N, M, fn, fv, rotation, plate_peeq, beam_peeq, run.seconds,
                     run.increments, support_peeq, anchorage)


def _weld_forces(rf: dict, m: FemModel) -> tuple[float, float, float]:
    """(V, N, M) at the weld line from the forces of the support on its nodes: shear,
    axial (tension positive: the support pulls on the plate) and moment about the
    centre of the plate at the face of the support [N, N, N·mm]."""
    V = N = M = 0.0
    for nid, f in rf.items():
        x, _, z = m.nodes[nid - 1]
        V += f[2]
        N += -f[0]
        M += -f[0] * (z - m.plate_center_z) + f[2] * x  # x: back wall of a through plate
    return V, N, M


def line_flow(s, forces: np.ndarray) -> np.ndarray:
    """Force per unit length (x, y, z) on both halves of a weld line that balances the
    ``forces`` of its nodes, at the coordinates ``s`` along it: the mean force and, for the
    couple, one block on each half, f = F/L ± 4M/L² (plastic distribution).

    The stiff springs of the model give an elastic peak at the ends of the line. A fillet
    has the ductility to level it (AISC Manual Part 8 designs weld groups at their ultimate
    strength, with the instantaneous center of rotation), so what is checked is a
    distribution in equilibrium with the force and the couple that the line takes."""
    s, forces = np.asarray(s, dtype=float), np.asarray(forces, dtype=float)
    length = float(np.ptp(s))
    mean = forces.sum(axis=0) / length
    couple = ((s - (s.max() + s.min()) / 2)[:, None] * forces).sum(axis=0) * 4 / length**2
    return np.array([mean + couple, mean - couple])


def _weld_flow(rf: dict, m: FemModel, parts: int = 10) -> tuple[float, float]:
    """(normal, shear) force per unit length on the stretch of weld where the resultant
    is largest; the reactions are summed over stretches of a tenth of the plate length
    (one node alone would show the stress peak at the corner of a fixed edge). The front
    and the back welds of a through plate are two lines, each with :func:`line_flow`."""
    if not rf:
        return 0.0, 0.0
    back = {nid: f for nid, f in rf.items() if m.nodes[nid - 1, 0] < -EPS}
    if back:
        front = {nid: f for nid, f in rf.items() if nid not in back}
        flows = np.vstack([line_flow([m.nodes[n - 1, 2] for n in line],
                                     np.array(list(line.values())))
                           for line in (front, back)])
        k = int(np.argmax(np.hypot(flows[:, 0], flows[:, 2])))
        return float(-flows[k, 0]), float(abs(flows[k, 2]))
    top = m.plate_center_z + m.plate_length / 2
    width = m.plate_length / parts
    sums = np.zeros((parts, 2))
    for nid, f in rf.items():
        k = min(int((top - m.nodes[nid - 1, 2]) / width), parts - 1)
        sums[max(k, 0)] += (-f[0], f[2])
    flows = sums / width
    k = int(np.argmax(np.hypot(flows[:, 0], flows[:, 1])))
    return float(flows[k, 0]), float(abs(flows[k, 1]))


def write_vtu(path: Path, m: FemModel, frd: Path | None) -> Path:
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    blocks_ = [(m.plate, PLATE), (m.beam, BEAM)]
    top = getattr(m, "top_cells", None)
    if top is not None and len(top):  # the top angle of a seat
        blocks_.append((top, PLATE))
    if m.real_support:
        blocks_.append((m.support, SUPPORT))
    if m.anchorage is not None:
        from openfemconex.embedded_plate_fem import CONCRETE

        blocks_.append((m.anchorage.concrete, CONCRETE))
    conn = np.vstack([c for c, _ in blocks_]) - 1
    part = np.concatenate([np.full(len(c), k) for c, k in blocks_])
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
        f.write("</CellData>\n<PointData>\n")
        for name, data in fields.items():
            _array(f, name, data, "%.6e")
        f.write("</PointData>\n</Piece>\n</UnstructuredGrid>\n</VTKFile>\n")
    return path


# ------------------------------------------------------------------------- checks
def _strain(id_: str, strain: float, limit: float, combo: str) -> CheckResult:
    clause = "FEM criterion (EN 1993-1-5 C.8: 5 %)"
    c = _calc(Method.LRFD, combo)
    c.step(r"\varepsilon_{pl,lim}", "", limit, clause=clause)
    return c.result(id_, clause, strain, limit, Kind.DIMENSIONLESS)


def _bolt_check(st: ShearTab, res: FemResult, m: FemModel, ed: Edition, combo: str,
                method: Method) -> CheckResult:
    """The most deformed bolt against the deformation at its strength, Δ_max = 0.34 in.

    The springs follow the Part 7 law with the available strength of one bolt (φ R_ult
    or R_ult/Ω, shear and bearing on the plate and on the web), so the bolt group
    reaches its available strength when the critical bolt reaches Δ_max, the same
    criterion as the instantaneous center of rotation method. Tearout stays analytic."""
    clause = f"{ed.aisc} J3.7, J3.11; AISC Manual Parte 7; FEM"
    c = _calc(method, combo)
    rn = c.step(r"R_{ult}", r"\min(F_{nv}A_b,\ k\,d\,t\,F_u)", m.r_ult, Kind.FORCE,
                f"{ed.aisc} J3.7, J3.11")
    c.available(rn, BOLT_RESISTANCE, Kind.FORCE, f"{ed.aisc} J3.7", "R_{ult}")
    c.step(r"g", "holgura del agujero (horizontal)", m.gap, Kind.LENGTH,
           f"{ed.aisc} Tabla J3.3")
    worst = max(range(len(res.bolt_deformations)), key=lambda i: res.bolt_deformations[i])
    c.step("r_u", r"\phi R_{ult}(1 - e^{-10\Delta})^{0.55}", res.bolt_forces[worst], Kind.FORCE,
           "AISC Manual Parte 7")
    delta = c.step(r"\Delta", r"\text{FEM, más allá de } g", res.bolt_deformations[worst],
                   Kind.LENGTH, "FEM")
    cap = c.step(r"\Delta_{max}", "0.34 in", DELTA_MAX, Kind.LENGTH, "AISC Manual Parte 7")
    return c.result("shear_tab.fem_bolt", clause, delta, cap, Kind.LENGTH)


def _weld_check(st: ShearTab, res: FemResult, m: FemModel, ed: Edition, combo: str,
                method: Method) -> CheckResult:
    """The two fillets with the largest force per unit length from the reactions of the
    FEM along the weld line (the shear, the axial force and the moment the connection
    actually takes)."""
    fn, fv = res.weld_normal, res.weld_shear
    FEXX = ELECTRODES[st.electrode].FEXX
    r = fillet_weld_line(fn, fv, st.plate.weld, FEXX, 2, ed, method, combo)
    return r.model_copy(update={"id": "shear_tab.fem_weld", "text_id": "check.shear_tab.fem_weld"})


def fem_checks(st: ShearTab, res: FemResult, m: FemModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    face = _face(m)
    if face is not None:
        return face.fem_checks(st, res, m, ed, combo, method, strain_limit)
    label = f"{combo} · FEM"
    out = [_bolt_check(st, res, m, ed, label, method),
           _weld_check(st, res, m, ed, label, method),
           _strain("shear_tab.fem_plate_strain", res.plate_peeq, strain_limit, label),
           _strain("shear_tab.fem_beam_strain", res.beam_peeq, strain_limit, label)]
    if m.real_support:
        out.append(_strain("embedded_plate.fem_plate_strain" if m.anchorage is not None
                           else "shear_tab.fem_support_strain", res.support_peeq,
                           strain_limit, label))
    if m.anchorage is not None and res.anchorage is not None:
        from openfemconex.embedded_plate_fem import anchor_checks

        out += anchor_checks(m.anchorage, res.anchorage, label, method)
    if not res.converged:
        out.append(unconverged("shear_tab.fem_converged", res.fraction, label, method))
    return out


# ------------------------------------------------------------------------- solve
@dataclass
class FemSide:
    """FEM of one combination (the name keeps the shape of the other connections)."""

    side: str
    combo: str
    results: FemResult
    model: FemModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def solve_combination(st: ShearTab, combo, workdir: str | Path, *, ed: Edition = CURRENT,
                      ccx: str | None = None, threads: int | None = None,
                      reuse: bool = True, cancel=None, progress=None, fast: bool = False,
                      size: float | None = None, strain_limit: float = STRAIN_LIMIT,
                      started=None, settings=None) -> list[FemSide]:
    """Solve one combination (``shear_tab_project.Combination``) with CalculiX.
    ``settings`` (``model.MeshSettings``) gives the element size next to the holes when
    it sets one."""
    if size is None and settings is not None and settings.size_fine:
        size = settings.size_fine
    import json

    from openfemconex.i18n import tr
    from openfemconex.runner import read_run, run_ccx
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(text)

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if not (combo.V or combo.P):
        return []
    stage(tr("Generando la malla"))
    m = build_model(st, size, fast)
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    stage(tr("Escribiendo el archivo de CalculiX (.inp)"))
    write_inp(inp, m, FemLoads(combo.name, abs(combo.V), combo.P, combo.method,
                               getattr(combo, "Nc", 0.0), getattr(combo, "Mc", 0.0)))
    done = workdir / f"{stem}.json"
    if started is not None:
        started(combo.name, workdir / f"{stem}.sta")
    solved = done.exists() and inp.with_suffix(".frd").exists() and \
        done.stat().st_mtime >= inp.with_suffix(".frd").stat().st_mtime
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
    vtu = write_vtu(workdir / f"{stem}.vtu", m, run.base.with_suffix(".frd"))
    return [FemSide("viga", combo.name, res, m,
                    fem_checks(st, res, m, ed, combo.name, combo.method, strain_limit), vtu)]



# ------------------------------------------------------------------------- the curve
CURVE = "Curva momento-giro"
LOADED = 0.2
"""Step time at which the curve run reaches the full load and starts to turn."""
TURN_INCREMENT = 0.02
"""Largest increment of the curve run (a fiftieth of the step)."""
SIMPLE_LIMIT, FR_LIMIT = 2.0, 20.0
"""K_s·L/EI limits of a simple and of a fully restrained connection (AISC 360-22
Commentary B3.4)."""


@dataclass
class ShearTabCurve:
    """Moment-rotation curve of the connection from CalculiX.

    The load path: the beam loaded up to the largest reaction of the combinations, then
    the midspan section turned with that load held, so that the beam end keeps turning
    on the connection. The bolts carry their nominal strength R_ult (the behaviour of
    the connection, not its design strength)."""

    points: list[tuple[float, float]]
    """(rotation [rad], moment at the weld [N·mm]) from (0, 0), one per increment."""
    shears: list[float]
    """Reaction at the weld at each point [N]."""
    bolt_deformations: list[float]
    """Largest bolt deformation past the clearance at each point [mm]."""
    flange_closing: list[float]
    """How much the end of the bottom flange moved towards the support [mm]."""
    flange_gap: float
    V: float
    """Reaction held in the second step [N]."""
    Vs: float
    """Service reaction for the stiffness [N]."""
    span: float
    EI: float
    required: float
    """Required rotation [rad] (shear_tab_project.rotation_demand)."""
    converged: bool
    vtu: Path | None = None
    bolt_tensions: list[float] | None = None
    """End plate: largest bolt tension at each point [N]."""
    tension_limit: float = 0.0
    """End plate: tensile rupture of one bolt, F_nt A_b [N]."""
    anchor_ratios: list[float] | None = None
    """Plate embedded in concrete: demand of its studs over their nominal strength in ACI
    318-19 Chapter 17 at each point (:func:`.embedded_plate_fem.nominal_ratio`)."""

    @staticmethod
    def _cross(values: list[float], limit: float, thetas: list[float]) -> float | None:
        for (v0, t0), (v1, t1) in zip(zip(values, thetas), zip(values[1:], thetas[1:])):
            if v0 < limit <= v1:
                return t0 + (t1 - t0) * (limit - v0) / (v1 - v0)
        return None

    @property
    def thetas(self) -> list[float]:
        return [t for t, _ in self.points]

    @property
    def theta_bolt(self) -> float | None:
        """Rotation at which the first bolt reaches Δ_max (its rupture), None if never."""
        return self._cross(self.bolt_deformations, DELTA_MAX, self.thetas)

    @property
    def theta_tension(self) -> float | None:
        """End plate: rotation at which the first bolt reaches F_nt A_b in tension."""
        if not self.bolt_tensions or self.tension_limit <= 0:
            return None
        return self._cross(self.bolt_tensions, self.tension_limit, self.thetas)

    @property
    def theta_anchor(self) -> float | None:
        """Plate embedded in concrete: rotation at which its studs reach their nominal
        strength (the steel or the concrete breaks)."""
        if not self.anchor_ratios:
            return None
        return self._cross(self.anchor_ratios, 1.0, self.thetas)

    @property
    def theta_contact(self) -> float | None:
        """Rotation at which the bottom flange touches the support, None if never."""
        return self._cross(self.flange_closing, self.flange_gap, self.thetas)

    @property
    def theta_max(self) -> float:
        return max(self.thetas, default=0.0)

    @property
    def theta_available(self) -> float:
        """Rotation the connection reaches: the first of the bolt rupture and the
        flange contact, or the end of the curve."""
        events = [t for t in (self.theta_bolt, self.theta_contact, self.theta_tension,
                              self.theta_anchor)
                  if t is not None]
        return min(events) if events else self.theta_max

    @property
    def limit(self) -> str:
        """What ends the available rotation."""
        events = [(t, text) for t, text in (
            (self.theta_bolt, "rotura del primer perno"),
            (self.theta_tension, "rotura por tracción del primer perno"),
            (self.theta_anchor, "rotura de los pernos de cabeza o del concreto"),
            (self.theta_contact, "el ala inferior toca el apoyo")) if t is not None]
        if events:
            return min(events, key=lambda e: e[0])[1]
        return "fin de la curva" if self.converged else "el modelo no avanzó más"

    def moment_at(self, theta: float) -> float | None:
        for (t0, m0), (t1, m1) in zip(self.points, self.points[1:]):
            if t0 <= theta <= t1 and t1 > t0:
                return m0 + (m1 - m0) * (theta - t0) / (t1 - t0)
        return None

    @property
    def Ms(self) -> float:
        """Moment at the service reaction (first step) [N·mm]."""
        for (v0, (t0, m0)), (v1, (t1, m1)) in zip(zip(self.shears, self.points),
                                                    zip(self.shears[1:], self.points[1:])):
            if v0 <= self.Vs <= v1 and v1 > v0:
                return m0 + (m1 - m0) * (self.Vs - v0) / (v1 - v0)
        return 0.0

    @property
    def theta_s(self) -> float:
        for (v0, (t0, m0)), (v1, (t1, m1)) in zip(zip(self.shears, self.points),
                                                    zip(self.shears[1:], self.points[1:])):
            if v0 <= self.Vs <= v1 and v1 > v0:
                return t0 + (t1 - t0) * (self.Vs - v0) / (v1 - v0)
        return 0.0

    @property
    def Ks(self) -> float:
        """Secant stiffness at the service load [N·mm/rad]."""
        return self.Ms / self.theta_s if self.theta_s > 0 else 0.0

    @property
    def stiffness_ratio(self) -> float:
        return self.Ks * self.span / self.EI if self.EI > 0 else 0.0

    @property
    def classification(self) -> str:
        r = self.stiffness_ratio
        return "FR" if r >= FR_LIMIT else "simple" if r <= SIMPLE_LIMIT else "PR"

    @property
    def M_max(self) -> float:
        return max((abs(m) for _, m in self.points), default=0.0)


def curve_checks(curve: ShearTabCurve, method: Method = Method.LRFD) -> list[CheckResult]:
    """Rotation capacity against the required rotation, and the stiffness of a simple
    connection (K_s·L/EI ≤ 2)."""
    label = CURVE
    c = _calc(method, label)
    c.step(r"\theta_{req}", "", curve.required, Kind.DIMENSIONLESS, "AISC 360-22 B3.4a")
    if curve.theta_bolt is not None:
        c.step(r"\theta_{perno}", r"\Delta = 0.34\ in", curve.theta_bolt, Kind.DIMENSIONLESS,
               "AISC Manual Parte 7; FEM")
    if curve.theta_tension is not None:
        c.step(r"\theta_{T}", r"T = F_{nt}A_b", curve.theta_tension, Kind.DIMENSIONLESS,
               "AISC 360-22 J3.6; FEM")
    if curve.theta_anchor is not None:
        c.step(r"\theta_{anc}", "resistencia nominal de los pernos de cabeza",
               curve.theta_anchor, Kind.DIMENSIONLESS, "ACI 318-19 Cap. 17; FEM")
    if curve.theta_contact is not None:
        c.step(r"\theta_{ala}", "contacto del ala", curve.theta_contact, Kind.DIMENSIONLESS,
               "FEM")
    cap = c.step(r"\theta_u", curve.limit, curve.theta_available, Kind.DIMENSIONLESS, "FEM")
    rotation = c.result("shear_tab.rotation_capacity", "AISC 360-22 B3.4a; FEM",
                        curve.required, cap, Kind.DIMENSIONLESS)
    c = _calc(method, label)
    c.step("M_s", "momento con la reacción de servicio", curve.Ms, Kind.MOMENT, "FEM")
    c.step(r"\theta_s", "", curve.theta_s, Kind.DIMENSIONLESS, "FEM")
    c.step("K_s", r"M_s/\theta_s\ (por rad)", curve.Ks, Kind.MOMENT, "AISC 360-22 C-B3")
    ratio = c.step(r"K_s L/EI", "", curve.stiffness_ratio, Kind.DIMENSIONLESS,
                   "AISC 360-22 Comentario B3.4")
    stiffness = c.result("shear_tab.simple_stiffness", "AISC 360-22 Comentario B3.4",
                         ratio, SIMPLE_LIMIT, Kind.DIMENSIONLESS)
    return [rotation, stiffness]


def service_shear(combos) -> float:
    """Service reaction: the largest V of the ASD combinations or, with LRFD only, the
    largest V divided by 1.5 (a typical load factor)."""
    asd = [abs(c.V) for c in combos if c.method is Method.ASD]
    if asd:
        return max(asd)
    return max((abs(c.V) for c in combos), default=0.0) / 1.5


def moment_rotation(st: ShearTab, combos, workdir: str | Path, *, required: float,
                    ccx: str | None = None, threads: int | None = None, reuse: bool = True,
                    cancel=None, progress=None, fast: bool = False,
                    size: float | None = None, settings=None, started=None) -> ShearTabCurve:
    """Solve the moment-rotation curve (see ShearTabCurve) up to twice the required
    rotation (at least 0.06 rad)."""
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
    governing = max(combos, key=lambda c: abs(c.V), default=None)
    V = abs(governing.V) if governing is not None else 0.0
    if V <= 0:
        raise ValueError("sin reacción en las combinaciones: no hay curva")
    # an HSS column keeps the column load of that combination along the curve
    Nc, Mc = getattr(governing, "Nc", 0.0), getattr(governing, "Mc", 0.0)
    stage("Generando la malla")
    m = build_model(st, size, fast)
    target = max(2.0 * required, 0.06)
    stem = file_stem(CURVE)
    inp = workdir / f"{stem}.inp"
    previous = inp.read_text() if inp.exists() else None
    write_inp(inp, m, FemLoads(CURVE, V, Nc=Nc, Mc=Mc), rotation=target)
    if started is not None:
        started(CURVE, workdir / f"{stem}.sta")
    frd = inp.with_suffix(".frd")
    if reuse and previous == inp.read_text() and frd.exists() and \
            inp.with_suffix(".dat").exists():
        stage("Los datos no cambiaron: se reutiliza la solución anterior")
        run = read_run(inp)
    else:
        stage("CalculiX resolviendo")
        run = run_ccx(inp, threads=threads, executable=ccx, cancel=cancel)
    stage("Leyendo los resultados")
    dat = inp.with_suffix(".dat")
    bolts = read_dat_history(dat, "displacements/BOLTREF")
    rots = read_dat_history(dat, "displacements/ROT")
    welds = read_dat_history(dat, "forces/WELD")
    flanges = read_dat_history(dat, "displacements/FLANGE")
    fronts = read_dat_history(dat, "displacements/FLANGESUP") if m.real_support else []
    face = _face(m)
    tens = read_dat_history(dat, "displacements/TENS") if face is not None else []
    lines = (read_dat_history(dat, "displacements/WLINE")
             if face is None and m.real_support else [])
    anchorage = m.anchorage
    studs = read_dat_history(dat, "displacements/STUDREF") if anchorage is not None else []
    pressed = read_dat_history(dat, "displacements/PRESSED") if anchorage is not None else []
    ratios = [0.0]
    top, bot = m.rotation_nodes
    points, shears, defs, closing = [(0.0, 0.0)], [0.0], [0.0], [0.0]
    tensions = [0.0]
    # a welded seat has no bolt to the support (no set BOLTREF)
    count = min(len(rots), len(welds), *([len(bolts)] if bolts else []))
    for k in range(count):
        u = rots[k][1]
        ux_t = np.mean([u[i][0] for i in top if i in u])
        ux_b = np.mean([u[i][0] for i in bot if i in u])
        theta = float((ux_t - ux_b) / m.rotation_arm)
        if face is not None:
            Vk, _, M = face.connection_forces(welds[k][1], m)
        else:
            rf = weld_reactions(m, welds[k][1], lines[k][1] if k < len(lines) else {})
            Vk, _, M = _weld_forces(rf, m)
        worst = max(bolt_shears(bolts[k][1], m), default=0.0) if bolts else 0.0
        uf = flanges[k][1] if k < len(flanges) else {}
        us = fronts[k][1] if k < len(fronts) else {}
        close = -float(np.mean([v[0] for v in uf.values()])) if uf else 0.0
        if us:  # the real support moves too: the gap closes on it
            close += float(np.mean([v[0] for v in us.values()]))
        if theta <= points[-1][0]:
            continue  # the curve goes on with the rotation
        points.append((theta, float(M)))
        if face is not None:
            tensions.append(max(face.bolt_tensions(tens[k][1], m), default=0.0)
                            if k < len(tens) else 0.0)
        if anchorage is not None and k < min(len(studs), len(pressed)):
            from openfemconex.embedded_plate_fem import anchor_result, nominal_ratio

            found = anchor_result(anchorage, m.nodes, studs[k][1], pressed[k][1])
            ratios.append(nominal_ratio(anchorage, found) if found else 0.0)
        shears.append(abs(float(Vk)))
        defs.append(worst)
        closing.append(close)
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd if frd.exists() else None)
    EI = E_STEEL * st.beam_Ix
    return ShearTabCurve(points, shears, defs, closing, m.flange_gap, V, service_shear(combos),
                         st.span if st.span > 0 else 24 * st.beam.d, EI, required,
                         run.converged, vtu,
                         tensions if face is not None else None,
                         face.tension_rupture(m) if face is not None else 0.0,
                         ratios if anchorage is not None else None)


def curve_figure(curve: ShearTabCurve, path: str | Path, units=None,
                 size: tuple[float, float] = (6.4, 4.2)) -> Path:
    """PNG of the curve with the required rotation, the rupture of the first bolt, the
    flange contact and the limits of a simple and of a fully restrained connection."""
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
    top = max(ms + [1e-9]) * 1.25
    right = max(th + [1000 * curve.required]) * 1.1
    fig, ax = plt.subplots(figsize=size, dpi=150)
    try:
        ax.plot(th, ms, color="#1f5fa8", lw=2, marker="o", ms=2.5, label="CalculiX")
        for ratio, name, color in ((SIMPLE_LIMIT, "Simple: K·L/EI = 2", "#d03040"),
                                   (FR_LIMIT, "FR: K·L/EI = 20", "#2e9e4f")):
            K = ratio * curve.EI / curve.span
            t_end = min(right, top / (k * K) * 1000)
            ax.plot([0, t_end], [0, k * K * t_end / 1000], ls="--", lw=1, color=color,
                    label=name)
        ax.axvline(1000 * curve.required, color="#d08020", lw=1.2, ls="-.",
                   label=tr("giro requerido {t} rad", t=f"{curve.required:.3f}"))
        if curve.theta_bolt is not None:
            ax.axvline(1000 * curve.theta_bolt, color="#d03040", lw=1,
                       label=tr("rotura del primer perno {t} rad",
                                t=f"{curve.theta_bolt:.3f}"))
        if curve.theta_tension is not None:
            ax.axvline(1000 * curve.theta_tension, color="#8030c0", lw=1,
                       label=tr("rotura por tracción del primer perno {t} rad",
                                t=f"{curve.theta_tension:.3f}"))
        if curve.theta_anchor is not None:
            ax.axvline(1000 * curve.theta_anchor, color="#8030c0", lw=1,
                       label=tr("rotura del anclaje {t} rad", t=f"{curve.theta_anchor:.3f}"))
        if curve.theta_contact is not None:
            ax.axvline(1000 * curve.theta_contact, color="#555555", lw=1, ls=":",
                       label=tr("el ala toca el apoyo {t} rad", t=f"{curve.theta_contact:.3f}"))
        if curve.theta_s > 0:
            ax.plot([1000 * curve.theta_s], [k * curve.Ms], marker="s", color="#d08020",
                    ls="none", ms=5,
                    label=tr("servicio: K_s·L/EI = {k}", k=f"{curve.stiffness_ratio:.2f}"))
        ax.set_xlim(0, right)
        ax.set_ylim(0, top)
        ax.set_xlabel(tr("Giro θ [mrad]"))
        ax.set_ylabel(tr("Momento en la soldadura M [{unit}]", unit=unit))
        ax.grid(True, lw=0.3, alpha=0.6)
        ax.legend(fontsize=7, loc="lower right")
        fig.tight_layout()
        path = Path(path)
        fig.savefig(path)
    finally:
        plt.close(fig)
    return path
