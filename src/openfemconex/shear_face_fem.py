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
* each **bolt to the support** is a rigid patch of the plate around the hole, held by
  a spring along x (the bolt in tension, stiffness E A_b / grip; where the face
  presses next to the bolt the contact takes the compression) and, across the face
  (y, z), by a cube of an elastic-plastic "bolt material" that follows the
  load-deformation law of AISC Manual Part 7 with the available strength of one bolt
  (shear, or bearing on the plate or the support). The support itself is rigid; the
  contact gaps are smoothed (SMOOTH) so that Newton follows them.

Same axes and units as the single plate: x along the beam from the support face, y
across, z up from the top of the beam; N, mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.units import Kind

from openfemconex.checks import CURRENT, Edition, _calc, rod_combined
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import (
    _CUBE,
    BLOCK,
    BOLT_RESISTANCE,
    DELTA_MAX,
    EPS,
    STRAIN_LIMIT,
    FemLoads,
    FemModel,
    FemResult,
    _beam_grid,
    _beam_sets,
    _beam_step,
    _Grid,
    _lines,
    _strain,
    bolt_force,
    bolt_material,
    design_strength,
)
from openfemconex.shear_tab_project import ShearTab

__all__ = ["FaceModel", "bolt_shears", "build_model", "fem_checks", "read_result",
           "write_inp"]

CONTACT = 1.0
"""Stiffness of a closed contact gap per unit area of the face, as a multiple of E/t_p
(the support is much stiffer than the plate) [-]."""
SMOOTH = 2e-5
"""Smoothing of the contact gaps [mm]: an open gap still pulls with k·SMOOTH at the
contact (CalculiX f_inf), a few newtons per node, enough for Newton to follow the
contact opening and closing."""
BOLT_NODES = 13
"""Extra nodes of each bolt: hole ref, hole rot, tension ground, cube ref, cube rot and
the 8 corners of the cube (the first 4 fixed)."""


@dataclass
class FaceModel(FemModel):
    """The single-plate model plus what the end plate adds on the support face."""

    face_nodes: np.ndarray | None = None
    """Plate nodes on the support face (x = 0), each with its contact gap."""
    face_areas: np.ndarray | None = None
    """Tributary area of each node of ``face_nodes`` [mm²]."""
    mesh_nodes: int = 0
    """Nodes of the mesh; the extra nodes (grounds, bolts) come after them."""
    bolt_yz: list[tuple[float, float]] | None = None
    """Bolt centres on the support face (y, z)."""
    bolt_d: float = 0.0
    bolt_Fnt: float = 0.0
    bolt_Fnv: float = 0.0
    grip: float = 0.0
    """Plate plus support thickness [mm]."""

    def bolt_ids(self, k: int) -> list[int]:
        """Extra nodes of bolt ``k`` (see BOLT_NODES)."""
        first = self.mesh_nodes + len(self.face_nodes) + BOLT_NODES * k + 1
        return list(range(first, first + BOLT_NODES))

    @property
    def tension_stiffness(self) -> float:
        return E_STEEL * math.pi * self.bolt_d ** 2 / 4 / max(self.grip, 1.0)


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
    h = size or max(db / 3.0, 5.0)
    if fast:
        h *= 1.6
    r = db / 2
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
    coords = np.array(nodes, dtype=float)
    plate_ids = np.array(sorted(plate.ids.values()))
    face = plate_ids[np.abs(coords[plate_ids - 1, 0]) < EPS]
    areas = _tributary(coords[face - 1], ys, zs)
    tol = r + 1e-3
    holes = []
    for y, z in pts:
        c = coords[plate_ids - 1]
        holes.append(plate_ids[(np.abs(c[:, 1] - y) <= tol) & (np.abs(c[:, 2] + z) <= tol)])
    bs = _beam_sets(st, coords, beam, xb, tp, x_mid)
    mesh_n = len(coords)
    # ---------------------------------------------------------------- extra nodes
    extra = [coords[face - 1]]  # the contact grounds, on the face nodes
    hb = BLOCK / 2
    for y, z in pts:
        zc = -z
        extra.append(np.array([(tp, y, zc)] * 3 + [(-BLOCK, y, zc)] * 2))
        # the cube of bolt material behind the face: (x, z, y) signs, first 4 fixed
        extra.append(np.array([(-BLOCK + dx * hb, y + dy * hb, zc + dz * hb)
                               for dx, dz, dy in _CUBE]))
    coords = np.vstack([coords, *extra])
    n_face = len(face)
    grounds = np.arange(mesh_n + 1, mesh_n + n_face + 1)
    fixed = [grounds]
    for k in range(len(pts)):
        first = mesh_n + n_face + BOLT_NODES * k + 1
        fixed.append(np.array([first + 2, *range(first + 5, first + 9)]))
    plate_steel = Steel(p.plate_Fy, p.plate_Fu)
    beam_steel = Steel(b.material.Fy, b.material.Fu)
    return FaceModel(
        coords, np.array(plate.cells, dtype=int), np.array(beam.cells, dtype=int),
        np.concatenate(fixed), bs.top_faces, bs.mid, holes, [], [(y, -z) for y, z in pts],
        _r_ult(st), (bs.top, bs.bottom), bs.arm, span, plate_steel, beam_steel,
        z_top - z_bot, (z_top + z_bot) / 2, 0.0, bs.flange_end, bs.x_end,
        face_nodes=face, face_areas=areas, mesh_nodes=mesh_n, bolt_yz=list(pts),
        bolt_d=db, bolt_Fnt=p.bolt.material.Fnt, bolt_Fnv=p.bolt.Fnv, grip=tp + p.support_t)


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
        f.write("** OpenFEMConex: shear end plate\n*NODE, NSET=NALL\n")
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
        for name, cells in (("PLATE", m.plate), ("BEAM", m.beam[~far]),
                            ("BEAMFAR", m.beam[far])):
            if not len(cells):
                continue
            f.write(f"*ELEMENT, TYPE=C3D8I, ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        bolts = [m.bolt_ids(k) for k in range(len(m.bolt_yz))]
        f.write("*ELEMENT, TYPE=C3D8, ELSET=BOLTS\n")
        for ids in bolts:
            eid += 1
            f.write(f"{eid}, " + ", ".join(str(v) for v in ids[5:]) + "\n")
        # contact of the face on the support: plate node, ground node; the gap closes
        # when the plate moves towards the support (-x)
        grounds = np.arange(m.mesh_nodes + 1, m.mesh_nodes + len(m.face_nodes) + 1)
        groups: dict[float, list[tuple[int, int]]] = {}
        for node, ground, area in zip(m.face_nodes, grounds, m.face_areas):
            groups.setdefault(round(float(area), 3), []).append((int(node), int(ground)))
        for k, (area, pairs) in enumerate(sorted(groups.items())):
            f.write(f"*ELEMENT, TYPE=GAPUNI, ELSET=CONTACT{k + 1}\n")
            for a, g in pairs:
                eid += 1
                f.write(f"{eid}, {a}, {g}\n")
        f.write("*ELEMENT, TYPE=SPRING2, ELSET=TENSION\n")
        for ids in bolts:  # the bolt holds the hole patch on the support
            eid += 1
            f.write(f"{eid}, {ids[0]}, {ids[2]}\n")
        for k, ids in enumerate(bolts):
            f.write(f"*NSET, NSET=H{k + 1}\n" + ",\n".join(str(v) for v in m.plate_holes[k])
                    + "\n")
            f.write(f"*RIGID BODY, NSET=H{k + 1}, REF NODE={ids[0]}, ROT NODE={ids[1]}\n")
            f.write(f"*NSET, NSET=B{k + 1}\n" + ", ".join(str(v) for v in ids[9:]) + "\n")
            f.write(f"*RIGID BODY, NSET=B{k + 1}, REF NODE={ids[3]}, ROT NODE={ids[4]}\n")
            f.write("*EQUATION\n")
            for dof in (2, 3):  # the cube shears with the hole across the face
                f.write(f"2\n{ids[3]}, {dof}, 1.0, {ids[0]}, {dof}, -1.0\n")
        f.write("*NSET, NSET=MID\n" + ",\n".join(str(v) for v in m.mid_nodes) + "\n")
        f.write(f"*RIGID BODY, NSET=MID, REF NODE={mid_ref}, ROT NODE={mid_rot}\n")
        f.write("*NSET, NSET=WELD\n" + ",\n".join(str(v) for v in m.weld_nodes) + "\n")
        f.write("*NSET, NSET=BOLTREF\n" + ",\n".join(f"{i[3]}" for i in bolts) + "\n")
        f.write("*NSET, NSET=TENS\n" + ",\n".join(f"{i[2]}" for i in bolts) + "\n")
        f.write("*NSET, NSET=CUBEROT\n" + ",\n".join(f"{i[4]}" for i in bolts) + "\n")
        f.write("*NSET, NSET=ROT\n" + ",\n".join(
            str(v) for v in np.concatenate(m.rotation_nodes)) + "\n")
        f.write(f"*NSET, NSET=MIDREF\n{mid_ref}\n")
        if m.flange_nodes is not None and len(m.flange_nodes):
            f.write("*NSET, NSET=FLANGE\n" + ",\n".join(str(v) for v in m.flange_nodes)
                    + "\n")
        _material(f, "PLATESTEEL", m.plate_steel.E, m.plate_steel.nu,
                  m.plate_steel.plastic_curve())
        _material(f, "BEAMSTEEL", m.beam_steel.E, m.beam_steel.nu, m.beam_steel.plastic_curve())
        f.write("*SOLID SECTION, ELSET=PLATE, MATERIAL=PLATESTEEL\n\n")
        f.write("*SOLID SECTION, ELSET=BEAM, MATERIAL=BEAMSTEEL\n\n")
        if far.any():
            _material(f, "BEAMELASTIC", m.beam_steel.E, m.beam_steel.nu)
            f.write("*SOLID SECTION, ELSET=BEAMFAR, MATERIAL=BEAMELASTIC\n\n")
        r = m.r_ult if rotation is not None else design_strength(m.r_ult, loads.method)
        E, curve = bolt_material(r, BLOCK)
        _material(f, "BOLTLAW", E, 0.0, curve)
        f.write("*SOLID SECTION, ELSET=BOLTS, MATERIAL=BOLTLAW\n\n")
        k_face = CONTACT * m.plate_steel.E / tp
        for k, (area, _) in enumerate(sorted(groups.items())):
            kc = k_face * area
            f.write(f"*GAP, ELSET=CONTACT{k + 1}\n0.0, -1, 0, 0, , {kc:.6e}, "
                    f"{kc * SMOOTH:.6e}\n")
        f.write(f"*SPRING, ELSET=TENSION\n1, 1\n{m.tension_stiffness:.6e}\n")
        f.write("*BOUNDARY\nCUBEROT, 1, 3\n")
        _beam_step(f, m, loads, mid_ref, mid_rot, rotation, increments, initial,
                   max_increment)
        prints = ("*NODE PRINT, NSET=BOLTREF\nU\n*NODE PRINT, NSET=ROT\nU\n"
                  "*NODE PRINT, NSET=WELD\nRF\n*NODE PRINT, NSET=TENS\nRF\n"
                  "*NODE PRINT, NSET=MIDREF\nU\n")
        if m.flange_nodes is not None and len(m.flange_nodes):
            prints += "*NODE PRINT, NSET=FLANGE\nU\n"
        f.write(prints)
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


def bolt_shears(u: dict, m: FaceModel) -> list[float]:
    """Deformation of each bolt across the face [mm]: the slip (y, z) of the free face
    of its cube (the other face is fixed)."""
    out = []
    for k in range(len(m.bolt_yz)):
        v = u.get(m.bolt_ids(k)[3])
        out.append(math.hypot(v[1], v[2]) if v is not None else 0.0)
    return out


def bolt_tensions(rf: dict, m: FaceModel) -> list[float]:
    """Tension of each bolt [N] from the reaction of its ground (none in compression:
    the face then bears on the support next to the bolt)."""
    return [max(-rf.get(m.bolt_ids(k)[2], (0.0, 0.0, 0.0))[0], 0.0)
            for k in range(len(m.bolt_yz))]


def tension_rupture(m: FaceModel) -> float:
    """Nominal tensile strength of one bolt, F_nt A_b (AISC 360-22 J3.6) [N]."""
    return m.bolt_Fnt * math.pi * m.bolt_d ** 2 / 4


@dataclass
class FaceResult(FemResult):
    bolt_tensions: list[float] | None = None
    """Tension of each bolt [N]."""


def read_result(base: Path, m: FaceModel, run, method: Method = Method.LRFD) -> FaceResult:
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    defs = bolt_shears(dat.get("displacements/BOLTREF", {}), m)
    r = design_strength(m.r_ult, method)
    forces = [bolt_force(r, d) for d in defs]
    tensions = bolt_tensions(dat.get("forces/TENS", {}), m)
    rf = dat.get("forces/WELD", {})
    V = N = M = 0.0
    for nid, f in rf.items():
        z = m.nodes[nid - 1, 2]
        V += f[2]
        N += -f[0]
        M += -f[0] * (z - m.plate_center_z)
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
    return FaceResult(run.converged, run.step_time if run.step else 0.0, forces, defs,
                      abs(V), N, M, 0.0, 0.0, rotation, plate_peeq, beam_peeq, run.seconds,
                      run.increments, tensions)


def _bolt_check(res: FaceResult, m: FaceModel, ed: Edition, combo: str,
                method: Method) -> CheckResult:
    """The most deformed bolt across the face against Δ_max = 0.34 in (the cube follows
    the Part 7 law with the available strength of one bolt)."""
    clause = f"{ed.aisc} J3.7, J3.11; AISC Manual Parte 7; FEM"
    c = _calc(method, combo)
    rn = c.step(r"R_{ult}", r"\min(F_{nv}A_b,\ k\,d\,t\,F_u)", m.r_ult, Kind.FORCE,
                f"{ed.aisc} J3.7, J3.11")
    c.available(rn, BOLT_RESISTANCE, Kind.FORCE, f"{ed.aisc} J3.7", "R_{ult}")
    worst = max(range(len(res.bolt_deformations)), key=lambda i: res.bolt_deformations[i])
    c.step("r_u", r"\phi R_{ult}(1 - e^{-10\Delta})^{0.55}", res.bolt_forces[worst], Kind.FORCE,
           "AISC Manual Parte 7")
    delta = c.step(r"\Delta", r"\text{FEM}", res.bolt_deformations[worst], Kind.LENGTH, "FEM")
    cap = c.step(r"\Delta_{max}", "0.34 in", DELTA_MAX, Kind.LENGTH, "AISC Manual Parte 7")
    return c.result("shear_tab.fem_bolt", clause, delta, cap, Kind.LENGTH)


def _tension_check(res: FaceResult, m: FaceModel, ed: Edition, combo: str,
                   method: Method) -> CheckResult:
    """The bolt with the largest tension (prying of the end plate included, from the
    contact of the face), with its shear: combined tension and shear, AISC 360-22
    J3.9."""
    tensions = res.bolt_tensions or [0.0]
    k = max(range(len(tensions)), key=lambda i: tensions[i])
    r = rod_combined(tensions[k], res.bolt_forces[k], m.bolt_d, m.bolt_Fnt, m.bolt_Fnv, 0.0,
                     ed, method, combo)
    return r.model_copy(update={"id": "shear_tab.fem_bolt_tension",
                                "text_id": "check.shear_tab.fem_bolt_tension"})


def fem_checks(st: ShearTab, res: FaceResult, m: FaceModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    label = f"{combo} · FEM"
    out = [_bolt_check(res, m, ed, label, method),
           _tension_check(res, m, ed, label, method),
           _strain("shear_tab.fem_plate_strain", res.plate_peeq, strain_limit, label),
           _strain("shear_tab.fem_beam_strain", res.beam_peeq, strain_limit, label)]
    if not res.converged:
        c = _calc(method, label)
        c.step(r"\lambda", "fracción de la carga alcanzada", res.fraction)
        out.append(c.result("shear_tab.fem_converged", "FEM", 1.0, res.fraction,
                            Kind.DIMENSIONLESS))
    return out
