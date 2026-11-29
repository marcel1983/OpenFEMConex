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
* the **bolts**: the nodes of each hole (plate and web) are rigid bodies, joined by
  springs in the plane of the plate (along x and z) that follow the load-deformation
  curve of the bolt group method of AISC Manual Part 7, R = R_d (1 − e^(−10Δ))^0.55
  with Δ in inches, the same law behind the instantaneous centre. R_d is the
  available strength of one bolt, φ R_ult or R_ult/Ω, with R_ult the least of shear
  and bearing on the plate and on the web; along the beam the bolt first slides
  through the clearance of the holes (bolt centred). A stiff spring across the joint
  (y) stands for the clamping of the bolt;
* the floor braces the top flange laterally (its centre line is held in y);
* steel elastic-plastic (bilinear, as in the other models).

Axes: x along the beam from the support face, y across (the plate on the +y side of
the web), z up with z = 0 at the top of the beam. Units: N, mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.core.materials import ELECTRODES
from openconex.kernel.design import Resistance, available
from openconex.units import Kind

from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line
from openfemconex.model import Steel
from openfemconex.shear_tab_project import ShearTab
from openfemconex.st_scene import plate_width

__all__ = ["STRAIN_LIMIT", "FemModel", "FemResult", "FemSide", "bolt_curve", "build_model",
           "fem_checks", "solve_combination", "write_inp"]

STRAIN_LIMIT = 0.05
INCH = 25.4
PLATE, BEAM = 1, 2
"""Part numbers (cell data ``part`` of the .vtu)."""
DELTA_MAX = 0.34 * INCH
"""Deformation of a bolt at its ultimate strength (AISC Manual Part 7) [mm]."""
K_CLAMP = 1.0e6
"""Stiffness of the bolt across the joint (y) [N/mm]."""
EPS = 1e-3
"""Tolerance on coordinates (the nodes are rounded to 1e-4 mm)."""


# ------------------------------------------------------------------------- the bolt law
GAP_STIFFNESS = 0.01
"""Stiffness inside the hole clearance, as a fraction of the first secant of the law
(a small value keeps the model from being a mechanism before the bolt bears)."""


def bolt_curve(r: float, gap: float = 0.0, points: int = 12) -> list[tuple[float, float]]:
    """(force, deformation) of one bolt, symmetric: the free slip ``gap`` of the hole
    clearance, then the Part 7 law with strength ``r``, flat past Δ_max so the solver
    can go on after the bolt reaches its strength. The first segment of the law is a
    secant (the law has an infinite slope at zero, which the solver cannot follow)."""
    law = []
    for k in range(1, points + 1):
        d = DELTA_MAX * (k / points) ** 1.5
        law.append((r * (1 - math.exp(-10 * d / INCH)) ** 0.55, d))
    out = []
    if gap > 0:
        f0 = GAP_STIFFNESS * law[0][0] / law[0][1] * gap
        out.append((f0, gap))
        law = [(f0 + f * (1 - f0 / r), d + gap) for f, d in law]
    out += law
    out.append((r * 1.001, 10 * DELTA_MAX + gap))
    return [(-f, -d) for f, d in reversed(out)] + [(0.0, 0.0)] + out


def bolt_force(r: float, delta: float, gap: float = 0.0) -> float:
    """Force of the Part 7 law at the relative displacement ``delta`` [mm] (magnitude),
    past the hole clearance ``gap``."""
    d = min(max(abs(delta) - gap, 0.0), DELTA_MAX)
    return r * (1 - math.exp(-10 * d / INCH)) ** 0.55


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


def _bolt_r_ult(st: ShearTab) -> float:
    p = st.plate
    b = p.bolt
    shear = b.Fnv * b.area
    k = 2.4 if st.conn.element.deformation_considered else 3.0
    fu_web = p.beam_Fu
    return min(shear, k * b.diameter * p.thickness * p.plate_Fu,
               k * b.diameter * p.beam_tw * fu_web)


def build_model(st: ShearTab, size: float | None = None, fast: bool = False) -> FemModel:
    """Hexahedra of the plate and of the beam to midspan, with the bolt holes, the
    fixed weld line and the loaded faces."""
    p, b = st.plate, st.beam
    d, bf, tf, tw = b.d, b.bf, b.tf, b.tw
    db = p.bolt.diameter
    h = size or max(db / 3.0, 5.0)
    if fast:
        h *= 1.6
    r = db / 2
    W = plate_width(st)
    pts = st.bolt_points()
    bx = sorted({x for x, _ in pts})
    bz = sorted({-z for _, z in pts})
    z_top, z_bot = -st.plate_top, -st.plate_bottom
    cope = st.cope
    c_len = cope.length if cope else 0.0
    c_top = max(cope.top, tf) if cope and cope.top > 0 else 0.0
    c_bot = max(cope.bottom, tf) if cope and cope.bottom > 0 else 0.0
    span = st.span if st.span > 0 else 24 * d
    x_mid = max(span / 2, st.setback + W + 3 * d)
    nodes: list = []
    # ---------------------------------------------------------------- plate
    plate = _Grid(nodes, 1)
    xs = _lines([v + f * r for v in bx for f in (-1, 0, 1)], 0.0, W, h)
    zs = _lines([v + f * r for v in bz for f in (-1, 0, 1)], z_bot, z_top, h)
    ys = _lines([], tw / 2, tw / 2 + p.thickness, p.thickness / 2 + 1e-6)
    plate.fill(xs, ys, zs, lambda cx, cy, cz: True)
    # ---------------------------------------------------------------- beam
    beam = _Grid(nodes, len(nodes) + 1)
    x0 = st.setback
    x_fine = x0 + max(W - x0, 0) + d / 2
    near = [x0, x0 + c_len, W] + [v + f * r for v in bx for f in (-1, 0, 1)]
    xb = _lines(near + [x_fine], x0, x_fine, h)
    xb += _graded(x_fine, x_mid, 1.5 * h, largest=max(2 * d / 3, 4 * h))
    zw = _lines([v + f * r for v in bz for f in (-1, 0, 1)]
                + [z_top, z_bot, -c_top if c_top else -tf, -d + c_bot if c_bot else -d + tf],
                -d + tf, -tf, h)
    zb = [-d] + zw + [0.0]
    half = (bf - tw) / 2
    yb = sorted({round(v, 4) for v in
                 [-bf / 2, -bf / 2 + half / 3, -bf / 2 + 2 * half / 3, -tw / 2, 0.0, tw / 2,
                  tw / 2 + half / 3, tw / 2 + 2 * half / 3, bf / 2]})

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
    coords = np.array(nodes, dtype=float)
    plate_cells = np.array(plate.cells, dtype=int)
    beam_cells = np.array(beam.cells, dtype=int)
    plate_ids = np.array(sorted(plate.ids.values()))
    beam_ids = np.array(sorted(beam.ids.values()))
    weld = plate_ids[np.abs(coords[plate_ids - 1, 0]) < EPS]
    # holes: the nodes within the bolt radius (a 3 x 3 patch on each face)
    tol = r + 1e-3

    def hole(ids: np.ndarray, x: float, z: float) -> np.ndarray:
        c = coords[ids - 1]
        return ids[(np.abs(c[:, 0] - x) <= tol) & (np.abs(c[:, 2] - z) <= tol)]

    web_ids = beam_ids[np.abs(coords[beam_ids - 1, 1]) <= tw / 2 + EPS]
    web_ids = web_ids[(coords[web_ids - 1, 2] < -tf + EPS)
                      & (coords[web_ids - 1, 2] > -d + tf - EPS)]
    plate_holes = [hole(plate_ids, x, -z) for x, z in pts]
    web_holes = [hole(web_ids, x, -z) for x, z in pts]
    # gravity load on the top flange faces
    top_faces = []
    for cell in beam.cells:
        top = [n for n in cell[4:] if abs(coords[n - 1, 2]) < EPS]
        if len(top) == 4:
            c = coords[np.array(top) - 1]
            area = (c[:, 0].max() - c[:, 0].min()) * (c[:, 1].max() - c[:, 1].min())
            top_faces.append((top, area))
    mid = beam_ids[np.abs(coords[beam_ids - 1, 0] - x_mid) < EPS]
    # rotation of the beam end: the web just past the plate, near both flanges
    xr = min(xb, key=lambda v: abs(v - (W + d / 4)))
    at_x = web_ids[np.abs(coords[web_ids - 1, 0] - xr) < EPS]
    zt, zbm = coords[at_x - 1, 2].max(), coords[at_x - 1, 2].min()
    top_n = at_x[np.abs(coords[at_x - 1, 2] - zt) < EPS]
    bot_n = at_x[np.abs(coords[at_x - 1, 2] - zbm) < EPS]
    plate_steel = Steel(p.plate_Fy, p.plate_Fu)
    beam_steel = Steel(st.beam.material.Fy, st.beam.material.Fu)
    return FemModel(coords, plate_cells, beam_cells, weld, top_faces, mid, plate_holes,
                    web_holes, [(x, -z) for x, z in pts], _bolt_r_ult(st), (top_n, bot_n),
                    zt - zbm, span, plate_steel, beam_steel, z_top - z_bot,
                    (z_top + z_bot) / 2, hole_clearance(st))


# ------------------------------------------------------------------------- the deck
@dataclass(frozen=True)
class FemLoads:
    name: str
    V: float
    """Beam reaction at the connection [N], positive downwards."""
    P: float = 0.0
    """Axial force [N], positive in compression."""
    method: Method = Method.LRFD


def write_inp(path: str | Path, m: FemModel, loads: FemLoads, *, increments: int = 200,
              initial: float = 0.1, max_increment: float = 0.2) -> Path:
    from openfemconex.inp import _material

    path = Path(path)
    n = len(m.nodes)
    extra = n
    with path.open("w") as f:
        f.write("** OpenFEMConex: single-plate shear connection\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
        refs = []
        for k, (x, z) in enumerate(m.bolt_xz):
            ids = []
            for _ in range(4):  # plate ref, plate rot, web ref, web rot
                extra += 1
                ids.append(extra)
                f.write(f"{extra}, {x:.5f}, 0.0, {z:.5f}\n")
            refs.append(ids)
        extra += 1
        mid_ref = extra
        extra += 1
        mid_rot = extra
        xm = float(m.nodes[m.mid_nodes[0] - 1, 0])
        for nid in (mid_ref, mid_rot):
            f.write(f"{nid}, {xm:.5f}, 0.0, {float(m.nodes[m.mid_nodes - 1, 2].mean()):.5f}\n")
        eid = 0
        for name, cells in (("PLATE", m.plate), ("BEAM", m.beam)):
            f.write(f"*ELEMENT, TYPE=C3D8I, ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        for axis, dof in (("X", 1), ("Z", 3), ("Y", 2)):
            f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=BOLT{axis}\n")
            for ids in refs:
                eid += 1
                f.write(f"{eid}, {ids[2]}, {ids[0]}\n")
        for k, ids in enumerate(refs):
            for side, holes, ref, rot in (("P", m.plate_holes, ids[0], ids[1]),
                                          ("W", m.web_holes, ids[2], ids[3])):
                f.write(f"*NSET, NSET=H{side}{k + 1}\n")
                f.write(",\n".join(str(v) for v in holes[k]) + "\n")
                f.write(f"*RIGID BODY, NSET=H{side}{k + 1}, REF NODE={ref}, ROT NODE={rot}\n")
        f.write("*NSET, NSET=MID\n" + ",\n".join(str(v) for v in m.mid_nodes) + "\n")
        f.write(f"*RIGID BODY, NSET=MID, REF NODE={mid_ref}, ROT NODE={mid_rot}\n")
        f.write("*NSET, NSET=WELD\n" + ",\n".join(str(v) for v in m.weld_nodes) + "\n")
        f.write("*NSET, NSET=BOLTREF\n" + ",\n".join(f"{i[0]}, {i[2]}" for i in refs) + "\n")
        f.write("*NSET, NSET=ROT\n" + ",\n".join(
            str(v) for v in np.concatenate(m.rotation_nodes)) + "\n")
        f.write(f"*NSET, NSET=MIDREF\n{mid_ref}\n")
        _material(f, "PLATESTEEL", m.plate_steel.E, m.plate_steel.nu,
                  m.plate_steel.plastic_curve())
        _material(f, "BEAMSTEEL", m.beam_steel.E, m.beam_steel.nu, m.beam_steel.plastic_curve())
        f.write("*SOLID SECTION, ELSET=PLATE, MATERIAL=PLATESTEEL\n\n")
        f.write("*SOLID SECTION, ELSET=BEAM, MATERIAL=BEAMSTEEL\n\n")
        r = design_strength(m.r_ult, loads.method)
        for axis, dof, gap in (("X", 1, m.gap), ("Z", 3, 0.0)):
            f.write(f"*SPRING, ELSET=BOLT{axis}, NONLINEAR\n{dof}, {dof}\n")
            for force, delta in bolt_curve(r, gap):
                f.write(f"{force:.6e}, {delta:.6e}\n")
        f.write(f"*SPRING, ELSET=BOLTY\n2, 2\n{K_CLAMP:.6e}\n")
        # the floor braces the top flange laterally (a beam with a slab or a deck)
        ids = np.unique(m.beam)
        c = m.nodes[ids - 1]
        brace = np.setdiff1d(ids[(np.abs(c[:, 1]) < EPS) & (np.abs(c[:, 2]) < EPS)],
                             m.mid_nodes)
        f.write("*NSET, NSET=BRACE\n" + ",\n".join(str(v) for v in brace) + "\n")
        f.write("*BOUNDARY\nWELD, 1, 3\nBRACE, 2, 2\n")
        f.write(f"{mid_ref}, 2, 2\n{mid_rot}, 1, 3\n")
        f.write(f"*STEP, INC={increments}\n*STATIC\n{initial}, 1.0, 1e-6, {max_increment}\n")
        # more iterations before a cutback: the bolt springs soften along the way
        f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n8, 10, 9, 30, 15, 4, 0, 10\n")
        f.write("*CLOAD\n")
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
        f.write("*NODE PRINT, NSET=BOLTREF\nU\n*NODE PRINT, NSET=ROT\nU\n"
                "*NODE PRINT, NSET=WELD, TOTALS=NO\nRF\n*NODE PRINT, NSET=MIDREF\nU\n")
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

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def read_result(base: Path, m: FemModel, run, method: Method = Method.LRFD) -> FemResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    u = dat.get("displacements/BOLTREF", {})
    forces, defs = [], []
    n = len(m.nodes)
    for k in range(len(m.bolt_xz)):
        plate_ref, web_ref = n + 4 * k + 1, n + 4 * k + 3
        up, uw = u.get(plate_ref), u.get(web_ref)
        if up is None or uw is None:
            forces.append(0.0)
            defs.append(0.0)
            continue
        dx, dz = uw[0] - up[0], uw[2] - up[2]
        r = design_strength(m.r_ult, method)
        fx, fz = bolt_force(r, dx, m.gap), bolt_force(r, dz)
        forces.append(math.hypot(fx, fz))
        defs.append(math.hypot(max(abs(dx) - m.gap, 0.0), dz))
    rf = dat.get("forces/WELD", {})
    V = N = M = 0.0
    for nid, f in rf.items():
        z = m.nodes[nid - 1, 2]
        V += f[2]
        N += -f[0]  # the support pulls on the plate: reaction -x is tension in the plate
        M += -f[0] * (z - m.plate_center_z)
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
    return FemResult(run.converged, run.step_time if run.step else 0.0, forces, defs,
                     abs(V), N, M, fn, fv, rotation, plate_peeq, beam_peeq, run.seconds,
                     run.increments)


def _weld_flow(rf: dict, m: FemModel, parts: int = 10) -> tuple[float, float]:
    """(normal, shear) force per unit length on the stretch of weld where the resultant
    is largest; the reactions are summed over stretches of a tenth of the plate length
    (one node alone would show the stress peak at the corner of a fixed edge)."""
    if not rf:
        return 0.0, 0.0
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
    conn = np.vstack([m.plate, m.beam]) - 1
    part = np.concatenate([np.full(len(m.plate), PLATE), np.full(len(m.beam), BEAM)])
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
    label = f"{combo} · FEM"
    out = [_bolt_check(st, res, m, ed, label, method),
           _weld_check(st, res, m, ed, label, method),
           _strain("shear_tab.fem_plate_strain", res.plate_peeq, strain_limit, label),
           _strain("shear_tab.fem_beam_strain", res.beam_peeq, strain_limit, label)]
    if not res.converged:
        c = _calc(method, label)
        c.step(r"\lambda", "fracción de la carga alcanzada", res.fraction)
        out.append(c.result("shear_tab.fem_converged", "FEM", 1.0, res.fraction,
                            Kind.DIMENSIONLESS))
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
    write_inp(inp, m, FemLoads(combo.name, abs(combo.V), combo.P, combo.method))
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

