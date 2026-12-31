# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a moment connection to a square or rectangular HSS column: beam flanges
welded to its face (with or without plates inside the tube), external diaphragms, through plates
or WTs.

The mesh is that of :mod:`.hc_mesh`. This module writes the deck, reads the results and checks
them.

* **Steel** elastic-plastic (bilinear, as in the other models), with large displacements: the
  face of a tube gains strength as a membrane when it bends, and the strips of a diaphragm may
  buckle. The beams stay elastic away from the joint.
* **Column**: a piece above and below the beam. Its ends do not move sideways and turn freely in
  the plane of the beams; the bottom one carries the vertical load. The axial force ``P_c`` of
  the load case goes in at the top, less the shear of the beams, since it is the one of the more
  compressed side. The unbalanced moment of the beams splits evenly above and below the joint;
  when the moment ``M_c`` of the load case is larger than that half, a uniform moment makes up
  the difference. With the end of the column close to the beam, the top is free, the bottom does
  not turn and the unbalanced moment goes down.
* **Welds**: the fillets of the plates and of the web plate are stiff springs between nodes
  at the same place. Their demand is the resultant of each edge over its length: a fillet yields
  and spreads the peaks at its ends before it breaks. The fillets of a flange welded to the face
  are part of the mesh; their demand is the largest mean over a quarter of the flange width of
  the force that the flange brings, which is what the effective length of AISC 360-22 §K5 is
  about. The weld of an internal diaphragm to the loaded face counts on the width of the plate that
  the flange reaches, as in the analytical check. A WT is held by its flare-bevel welds alone: the
  model has no contact between its flange and the face.
* **Bolts**: the steel under the head of each bolt, around its real hole (:mod:`.holes`), joined
  by springs with the first stiffness of the law of AISC Manual
  Part 7 in the plane of the joint and a stiff clamp through it.
* **Indentation** (flanges welded to the face): displacement of the face at the middle of each
  flange relative to the side walls. Its limit is 3 % of the width of the face, the ultimate
  deformation limit of the IIW and CIDECT rules; AISC 360-22 has no such limit in numbers.

The behaviour of the face is not linear, so the loads of ASD combinations are taken 1.5 times
larger and their forces divided by 1.5 for the checks of bolts and welds.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.moment.hss_column import (
    FLANGES_ON_THE_FACE,
    HSSDetail,
    HSSMomentConnection,
    HSSMomentForces,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.kernel.design import Resistance
from openconex.kernel.hss import flare_bevel_throat
from openconex.units import Kind

from openfemconex.ar_fem import _size, solve_deck
from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line
from openfemconex.hc_mesh import Bolt, HCModel, build_mesh, has_fem
from openfemconex.hj_fem import ASD_FACTOR, INDENTATION, _nodal, read_foot_stress
from openfemconex.holes import follow
from openfemconex.hss_moment_scene import Layout
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import (
    K_CLAMP,
    STRAIN_LIMIT,
    _strain,
    bolt_stiffness,
    design_strength,
)
from openfemconex.splice_fem import _set
from openfemconex.verdict import unconverged
from openfemconex.wm_fem import WELD_STIFFNESS

__all__ = ["HCFemResult", "HCFemSide", "Push", "build_mesh", "fem_checks", "has_fem",
           "moment_rotation", "solve_combination", "write_deck", "write_vtu"]

P = "hss_moment"
CURVE = "curva_momento_rotacion"
CURVE_END = 0.06
"""Rotation of the end of the beam at the end of the curve [rad]."""
DIAPHRAGM_END = 0.025
"""The same with plates: the beam is already plastic, and past it only its flange buckles."""
WELD_PART = 0.25
"""Part of the flange width over which the force of its weld is averaged."""
PARTS = {"COLUMN": 1, "NEARBEAM": 2, "FARBEAM": 2, "DIAPHRAGM": 3, "DIAPHRAGM6": 3, "WEBPLATE": 4,
         "FILLET": 5}
"""Cell data ``part`` of the pictures: column, beam, diaphragms, web plate, fillets."""
PLATE_NAMES = {HSSDetail.EXTERNAL_DIAPHRAGM: "diaphragm", HSSDetail.THROUGH_PLATE: "through_plate",
               HSSDetail.WT: "tee", HSSDetail.INTERNAL_DIAPHRAGM: "internal"}
"""What the plates of the model are, by detail: key of their strain."""
MATERIALS = {"COLUMN": "COLSTEEL", "NEARBEAM": "BEAMSTEEL", "FARBEAM": "ELASTIC",
             "DIAPHRAGM": "PLATESTEEL", "DIAPHRAGM6": "PLATESTEEL", "WEBPLATE": "TABSTEEL",
             "FILLET": "WELDSTEEL"}


@dataclass(frozen=True)
class Push:
    """Turning the end of every beam instead of loading it: the curve past its peak."""

    rotation: float
    opposite: bool = True
    """The opposite beam turns the other way, as under gravity load, instead of staying free."""


# ---------------------------------------------------------------------------- the deck
def steels(mc: HSSMomentConnection) -> dict[str, Steel]:
    w, plate = mc.web, (mc.plate_Fy or 345.0, mc.plate_Fu or 450.0)
    if mc.tee is not None:
        plate = (mc.tee.Fy, mc.tee.Fu)
    out = {"COLSTEEL": Steel(mc.column.material.Fy, mc.column.material.Fu),
           "BEAMSTEEL": Steel(mc.beam.material.Fy, mc.beam.material.Fu),
           "PLATESTEEL": Steel(*plate),
           "TABSTEEL": Steel(w.Fy, w.Fu) if w else Steel(345.0, 450.0),
           "WELDSTEEL": Steel(0.83 * mc.FEXX, mc.FEXX)}
    return out


def _r_ult(mc: HSSMomentConnection, bolt: Bolt) -> float:
    """Nominal strength of one bolt: shear, or bearing on the thinner side."""
    k = 2.4 if mc.deformation_considered else 3.0
    beam = mc.beam
    if bolt.flange == 0:
        w = mc.web
        assert w is not None
        b, t, Fu, tb = w.bolt, w.thickness, w.Fu, beam.tw
    else:
        assert mc.bolt is not None
        b, tb = mc.bolt, beam.tf
        if mc.tee is not None:
            t, Fu = mc.tee.tw, mc.tee.Fu
        else:
            t, Fu = mc.plates[0 if bolt.flange > 0 else 1].thickness, mc.plate_Fu
    return min(b.Fnv * b.area, k * b.diameter * t * Fu, k * b.diameter * tb * beam.material.Fu)


def _stiffness(mc: HSSMomentConnection, bolt: Bolt) -> float:
    # LRFD in both methods: the loads of ASD are taken 1.5 times larger
    return bolt_stiffness(design_strength(_r_ult(mc, bolt), Method.LRFD))


def column_loads(mc: HSSMomentConnection, f: HSSMomentForces) -> tuple[float, float]:
    """(axial force at the top [N], uniform moment [N·mm]) of the piece of column."""
    two = mc.two_sided
    V = f.V + (f.V_opposite if two else 0.0)
    axial = f.column.P
    if axial > 0:
        axial = max(axial - max(V, 0.0), 0.0)
    joint = f.M - (f.M_opposite if two else 0.0) \
        + (f.V - (f.V_opposite if two else 0.0)) * mc.H / 2
    more = max(abs(f.column.M) - abs(joint) / 2, 0.0)
    return axial, math.copysign(more, joint) if joint else more


def write_deck(path: str | Path, m: HCModel, mc: HSSMomentConnection, forces: HSSMomentForces, *,
               factor: float = 1.0, curve: bool = False, push: Push | None = None) -> Path:
    """The CalculiX deck. ``factor`` multiplies the loads (ASD); ``curve`` prints every
    increment, in small ones; ``push`` turns the ends of the beams instead of loading them."""
    from openfemconex.inp import _material

    path = Path(path)
    H = mc.H
    extra = len(m.nodes)
    with path.open("w") as f:
        f.write("** OpenFEMConex: moment connection to an HSS column\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(m.nodes, start=1):
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")

        def pair(x: float, y: float, z: float) -> tuple[int, int]:
            nonlocal extra
            for _ in range(2):
                extra += 1
                f.write(f"{extra}, {x:.5f}, {y:.5f}, {z:.5f}\n")
            return extra - 1, extra

        bolts = [b for s in m.sides for b in s.bolts]
        holes = [(pair(b.x, b.y, b.z), pair(b.x, b.y, b.z)) for b in bolts]
        ends = [pair(s.length if s.sign > 0 else -H - s.length, 0.0, 0.0) for s in m.sides]
        bottom = pair(-H / 2, 0.0, m.ends[0])
        top = None if m.free_top else pair(-H / 2, 0.0, m.ends[1])
        eid = 0
        cells = m.cells()
        for name, rows in cells.items():
            if not len(rows):
                continue
            kind = "C3D6" if rows.shape[1] == 6 else "C3D8" if name == "FARBEAM" else "C3D8I"
            f.write(f"*ELEMENT, TYPE={kind}, ELSET={name}\n")
            for c in rows:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
        _feet(f, m, cells)
        welds = weld_pairs(m)
        if welds:
            for dof in (1, 2, 3):
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=WELD{dof}\n")
                for a, b in welds:
                    eid += 1
                    f.write(f"{eid}, {a}, {b}\n")
        for i, h in enumerate(holes, start=1):
            for dof in (1, 2, 3):
                eid += 1
                f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=BOLT{i}D{dof}\n{eid}, {h[0][0]}, "
                        f"{h[1][0]}\n")

        def rigid(name: str, ids, ref: tuple[int, int]) -> None:
            _set(f, name, ids)
            f.write(f"*RIGID BODY, NSET={name}, REF NODE={ref[0]}, ROT NODE={ref[1]}\n")

        for b, h in zip(bolts, holes, strict=True):
            follow(f, m.nodes, [b.plate], [(h[0][0], (b.x, b.y, b.z))])
            follow(f, m.nodes, [b.beam], [(h[1][0], (b.x, b.y, b.z))])
        for i, (s, ref) in enumerate(zip(m.sides, ends), start=1):
            rigid(f"BEAMEND{i}", s.end, ref)
            _set(f, f"BRACE{i}", s.brace)
        rigid("BOTTOM", m.bottom, bottom)
        if top:
            rigid("TOP", m.top, top)
        _set(f, "JOINT", sorted({int(v) for s in m.sides for ids in s.points.values()
                                 for v in ids}))
        _set(f, "ENDS", [v for ref in ends for v in ref])
        if holes:
            _set(f, "BOLTS", [v[0] for h in holes for v in h])
        if welds:
            _set(f, "WELDS", sorted({v for p in welds for v in p}))
        for name, steel in steels(mc).items():
            _material(f, name, steel.E, steel.nu, steel.plastic_curve())
        _material(f, "ELASTIC", E_STEEL, 0.3)
        for name, rows in cells.items():
            if len(rows):
                f.write(f"*SOLID SECTION, ELSET={name}, MATERIAL={MATERIALS[name]}\n\n")
        if welds:
            k = WELD_STIFFNESS * E_STEEL * m.size
            for dof in (1, 2, 3):
                f.write(f"*SPRING, ELSET=WELD{dof}\n{dof}, {dof}\n{k:.6e}\n")
        for i, b in enumerate(bolts, start=1):
            for dof in (1, 2, 3):
                k = K_CLAMP if dof == b.axis else _stiffness(mc, b)
                f.write(f"*SPRING, ELSET=BOLT{i}D{dof}\n{dof}, {dof}\n{k:.6e}\n")
        f.write(f"*BOUNDARY\n{bottom[0]}, 1, 3\n{bottom[1]}, 1, 1\n{bottom[1]}, 3, 3\n")
        if top:
            f.write(f"{top[0]}, 1, 2\n{top[1]}, 1, 1\n{top[1]}, 3, 3\n")
        else:
            f.write(f"{bottom[1]}, 2, 2\n")
        for i, ref in enumerate(ends, start=1):
            f.write(f"BRACE{i}, 2, 2\n{ref[0]}, 2, 2\n{ref[1]}, 1, 1\n{ref[1]}, 3, 3\n")
        first, largest = (0.02, 0.05 if m.plates else 0.10) if curve or push else (0.1, 0.25)
        f.write(f"*STEP, NLGEOM, INC=400\n*STATIC\n{first}, 1.0, 1e-5, {largest}\n")
        # divergence is looked for after 4 iterations and not 8 as in the models with contact:
        # these can blow up in between, and then ccx never comes back from the overflow
        f.write("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n4, 8, 9, 30, 15, 4, 0, 10\n")
        if push:
            f.write("*BOUNDARY\n")
            for s, ref in zip(m.sides if push.opposite else m.sides[:1], ends):
                f.write(f"{ref[1]}, 2, 2, {s.sign * push.rotation:.6e}\n")
        else:
            _cload(f, m, mc, forces, factor, ends, bottom, top)
        every = ", FREQUENCY=1"
        f.write(f"*NODE PRINT, NSET=JOINT{every}\nU\n")
        f.write(f"*NODE PRINT, NSET=ENDS{every}\nU, RF\n")
        for name in (["BOLTS"] if holes else []) + (["WELDS"] if welds else []):
            f.write(f"*NODE PRINT, NSET={name}{every}\nU\n")
        for name in _foot_names(m):
            f.write(f"*EL PRINT, ELSET={name}{every}\nS\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


def _cload(f, m: HCModel, mc: HSSMomentConnection, forces: HSSMomentForces, factor: float, ends,
           bottom, top) -> None:
    f.write("*CLOAD\n")

    def load(node: int, dof: int, value: float) -> None:
        if abs(value) > 1e-9:
            f.write(f"{node}, {dof}, {factor * value:.6e}\n")

    for s, ref in zip(m.sides, ends):
        V, M, N = (forces.V, forces.M, forces.P) if s.sign > 0 else \
            (forces.V_opposite, forces.M_opposite, 0.0)
        load(ref[0], 3, -V)
        load(ref[0], 1, -N)
        load(ref[1], 2, s.sign * (M - V * s.length))
    axial, moment = column_loads(mc, forces)
    if top:
        load(top[0], 3, -axial)
        load(top[1], 2, -moment)
        load(bottom[1], 2, moment)


def _foot_names(m: HCModel) -> list[str]:
    return [f"FOOT{i + 1}{k + 1}" for i, s in enumerate(m.sides) for k in range(len(s.feet))]


def _feet(f, m: HCModel, cells: dict[str, np.ndarray]) -> None:
    """Element sets of the flanges just past their welds."""
    offset = len(cells["COLUMN"])
    number = {tuple(c): offset + i for i, c in enumerate(cells["NEARBEAM"], start=1)}
    for name, foot in zip(_foot_names(m), (v for s in m.sides for v in s.feet)):
        f.write(f"*ELSET, ELSET={name}\n")
        f.write("".join(f"{number[tuple(c)]},\n" for c in foot))


def end_nodes(m: HCModel) -> list[tuple[int, int]]:
    """(translation, rotation) nodes of the end of each beam, as ``write_deck`` numbers them."""
    n = len(m.nodes) + 4 * sum(len(s.bolts) for s in m.sides)
    return [(n + 2 * i + 1, n + 2 * i + 2) for i in range(len(m.sides))]


def weld_pairs(m: HCModel) -> list[tuple[int, int]]:
    out = [p for plate in m.plates for edge in plate.column_weld.values() for p in edge]
    for s in m.sides:
        out += s.web_weld + [p for pairs in s.beam_weld for p in pairs]
    return out


# -------------------------------------------------------------------------- the results
@dataclass
class HCFemResult:
    converged: bool
    fraction: float
    """Part of the load reached."""
    indentation: list[float]
    """Displacement [mm] of the face at each flange (top, bottom) of each beam, relative to
    the side walls; positive out of the tube."""
    peeq: dict[str, float]
    """Largest plastic strain (mean of an element) of each part."""
    web_bolt: float
    """Shear of the most loaded bolt of the web plates [N]."""
    flange_bolts: list[float]
    """Shear of the most loaded bolt of the top and of the bottom flanges [N]."""
    web_weld: tuple[float, float]
    """(normal, shear) force per length of the weld of the web plate [N/mm]."""
    column_weld: tuple[float, float] = (0.0, 0.0)
    """The same of the most loaded edge of the diaphragms welded to the tube."""
    beam_weld: tuple[float, float] = (0.0, 0.0)
    """The same of the lap welds of the diaphragms to the flanges."""
    flange_weld: tuple[float, float] = (0.0, 0.0)
    """The same that a flange brings to its fillets on the face."""
    seconds: float = 0.0
    increments: int = 0

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def _worse(*flows: tuple[float, float]) -> tuple[float, float]:
    """The largest one; compression counts as bearing."""
    return max(flows, key=lambda q: math.hypot(max(q[0], 0.0), q[1]), default=(0.0, 0.0))


def _edge(u: dict, m: HCModel, pairs, along: int, normal: int, out: float) -> tuple[float, float]:
    """(normal, shear) force per length of a straight weld, from its springs. ``along`` and
    ``normal`` are axes; ``out`` is the sense of the normal in which the plate pulls."""
    if not pairs:
        return 0.0, 0.0
    k = WELD_STIFFNESS * E_STEEL * m.size
    force = sum((k * (u[a] - u[b]) for a, b in pairs), np.zeros(3))
    x = m.nodes[[a - 1 for a, _ in pairs], along]
    length = max(float(np.ptp(x)), 1e-6)
    shear = math.hypot(*(force[i] for i in range(3) if i != normal))
    return float(out * force[normal]) / length, shear / length


_EDGES = {"left": (0, 1, -1.0), "right": (0, 1, 1.0), "front": (1, 0, 1.0),
          "back": (1, 0, -1.0)}
"""Direction, normal and sense of the pull of each edge of a plate around the tube."""


def _column_edges(u: dict, m: HCModel, mc: HSSMomentConnection) -> tuple[float, float]:
    """The most loaded edge of the plates welded to the tube."""
    flows = []
    for p in m.plates:
        for name, pairs in p.column_weld.items():
            side, _, piece = name.partition("_")
            along, normal, out = _EDGES[side]
            if mc.detail is HSSDetail.THROUGH_PLATE:  # the tube pulls away from the plate
                normal, out = 2, -1.0 if piece == "up" else 1.0
            elif mc.detail is HSSDetail.WT:
                along, normal, out = 2, 0, float(p.sign)
            elif mc.detail is HSSDetail.INTERNAL_DIAPHRAGM:  # it pulls the walls inwards
                out = -out
            flow = _edge(u, m, pairs, along, normal, out)
            if mc.detail is HSSDetail.INTERNAL_DIAPHRAGM and normal == 0:
                y = m.nodes[[a - 1 for a, _ in pairs], 1]
                part = max(float(np.ptp(y)) / min(mc.beam.bf + 5 * mc.column.t,
                                                  mc.B - 3 * mc.column.t), 1.0)
                flow = flow[0] * part, flow[1] * part
            flows.append(flow)
    return _worse(*flows)


def _lap_welds(u: dict, m: HCModel) -> tuple[float, float]:
    """The lap fillets share the force of each flange over their whole length."""
    k, flows = WELD_STIFFNESS * E_STEEL * m.size, []
    for s in m.sides:
        for pairs in s.beam_weld:
            if not pairs:
                continue
            force = sum((k * (u[a] - u[b]) for a, b in pairs), np.zeros(3))
            xyz = m.nodes[[a - 1 for a, _ in pairs]]
            edge = np.abs(xyz[:, 1]) >= np.abs(xyz[:, 1]).max() - 1e-3
            length = 2 * float(np.ptp(xyz[edge, 0]))
            if (~edge).any():
                length += 2 * float(np.abs(xyz[:, 1]).max())
            flows.append((0.0, math.hypot(*force) / max(length, 1e-6)))
    return _worse(*flows)


def _foot_flow(m: HCModel, foot: np.ndarray, stress: np.ndarray) -> tuple[float, float]:
    """(normal, shear) force per length that a flange brings to its weld, on the most loaded
    ``WELD_PART`` of its width. Compression counts too: the fillets carry it."""
    p = m.nodes[foot - 1]
    y0, y1 = p[:, :, 1].min(axis=1), p[:, :, 1].max(axis=1)
    dz = np.ptp(p[:, :, 2], axis=1)
    rows = sorted({(round(a, 3), round(b, 3)) for a, b in zip(y0, y1)})
    q = np.zeros((len(rows), 3))
    for i, (a, _) in enumerate(rows):
        on = np.abs(y0 - a) < 1e-2
        q[i] = (stress[on][:, [0, 3, 4]] * dz[on][:, None]).sum(axis=0)
    width = np.array([b - a for a, b in rows])
    window, worst = WELD_PART * width.sum(), (0.0, 0.0)
    for i in range(len(rows)):
        j, total = i, 0.0
        while j < len(rows) and total < window - 1e-6:
            total += width[j]
            j += 1
        if total < window - 1e-6:
            break
        mean = (q[i:j] * width[i:j, None]).sum(axis=0) / total
        worst = max(worst, (abs(float(mean[0])), math.hypot(*mean[1:])), key=lambda v:
                    math.hypot(*v))
    return worst


def _mean(u: dict, ids, dof: int) -> float:
    return float(np.mean([u[int(i)][dof] for i in ids]))


def indentations(u: dict, m: HCModel) -> list[float]:
    return [s.sign * (_mean(u, s.points[f"face_{k}"], 0) - _mean(u, s.points[f"wall_{k}"], 0))
            for s in m.sides for k in ("top", "bottom")]


def _bolt_shears(u: dict, m: HCModel, mc: HSSMomentConnection) -> tuple[float, list[float]]:
    web, flange = 0.0, {1: 0.0, -1: 0.0}
    n = len(m.nodes)
    for i, b in enumerate(b for s in m.sides for b in s.bolts):
        slip = u[n + 4 * i + 1] - u[n + 4 * i + 3]
        force = _stiffness(mc, b) * math.hypot(*(slip[k] for k in range(3) if k != b.axis - 1))
        if b.flange:
            flange[b.flange] = max(flange[b.flange], force)
        else:
            web = max(web, force)
    return web, [flange[1], flange[-1]] if any(flange.values()) else []


def read_result(base: Path, m: HCModel, mc: HSSMomentConnection, run) -> HCFemResult:
    from openfemconex.results import read_dat, read_frd

    path = base.with_suffix(".dat")
    dat = read_dat(path)
    peeq = _nodal(read_frd(base.with_suffix(".frd")), "PE", 1, len(m.nodes))[:, 0]
    cells = m.cells()

    def worst(*names: str) -> float:
        return max((float(peeq[c - 1].mean(axis=1).max()) for c in (cells[k] for k in names)
                    if len(c)), default=0.0)

    strains = {"column": worst("COLUMN"), "beam": worst("NEARBEAM")}
    if m.plates:
        strains[PLATE_NAMES[mc.detail]] = worst("DIAPHRAGM", "DIAPHRAGM6")
    if mc.web is not None:
        strains["web_plate"] = worst("WEBPLATE")
    web_bolt, flange_bolts = _bolt_shears(dat["displacements/BOLTS"], m, mc) \
        if "displacements/BOLTS" in dat else (0.0, [])
    u = dat.get("displacements/WELDS", {})
    feet = [v for s in m.sides for v in s.feet]
    flange = _worse(*(_foot_flow(m, foot, read_foot_stress(path, name)[-1])
                      for name, foot in zip(_foot_names(m), feet))) if mc.flange_weld > 0 else \
        (0.0, 0.0)
    return HCFemResult(
        run.converged, run.step_time if run.step else 0.0,
        indentations(dat["displacements/JOINT"], m), strains, web_bolt, flange_bolts,
        _worse(*(_edge(u, m, s.web_weld, 2, 0, s.sign) for s in m.sides)),
        _column_edges(u, m, mc), _lap_welds(u, m), flange, run.seconds, run.increments)


def write_vtu(path: Path, m: HCModel, frd: Path | None) -> Path:
    """Mesh and nodal results for PyVista (``PARTS``)."""
    from openfemconex.results import read_frd, von_mises
    from openfemconex.vtk import _array

    n = len(m.nodes)
    groups = [(c, PARTS[k], k != "FARBEAM") for k, c in m.cells().items() if len(c)]
    sizes = np.concatenate([np.full(len(c), c.shape[1]) for c, _, _ in groups])
    fields: dict[str, np.ndarray] = {}
    if frd is not None and Path(frd).exists():
        blocks = read_frd(frd)
        fields["U"] = _nodal(blocks, "DISP", 3, n)
        fields["von_Mises"] = von_mises(_nodal(blocks, "STRESS", 6, n))
        fields["PEEQ"] = _nodal(blocks, "PE", 1, n)[:, 0]
    with path.open("w") as f:
        f.write('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" '
                'byte_order="LittleEndian">\n<UnstructuredGrid>\n')
        f.write(f'<Piece NumberOfPoints="{n}" NumberOfCells="{len(sizes)}">\n<Points>\n')
        _array(f, "Points", m.nodes, "%.6f")
        f.write("</Points>\n<Cells>\n")
        _array(f, "connectivity", np.concatenate([c.ravel() for c, _, _ in groups]) - 1, "%d",
               "Int64", components=1)
        _array(f, "offsets", np.cumsum(sizes), "%d", "Int64")
        _array(f, "types", np.where(sizes == 8, 12, 13), "%d", "UInt8")
        f.write("</Cells>\n<CellData>\n")
        for name, k in (("part", 1), ("near", 2)):
            _array(f, name, np.concatenate([np.full(len(g[0]), int(g[k])) for g in groups]),
                   "%d", "Int32")
        f.write("</CellData>\n<PointData>\n")
        for name, data in fields.items():
            _array(f, name, data, "%.6e")
        f.write("</PointData>\n</Piece>\n</UnstructuredGrid>\n</VTKFile>\n")
    return path


# --------------------------------------------------------------------------- the checks
def _named(r: CheckResult, key: str) -> CheckResult:
    return r.model_copy(update={"id": f"{P}.{key}", "text_id": f"check.{P}.{key}"})


def _bolt_check(key: str, V: float, rn: float, ed: Edition, combo: str, method: Method
                ) -> CheckResult:
    clause = f"{ed.aisc} J3.7, J3.11; FEM"
    c = _calc(method, combo)
    c.step("V", r"\text{FEM: cortante del perno más exigido}", V, Kind.FORCE, "FEM")
    c.step("R_n", r"\min(F_{nv}A_b,\ 2.4 d t F_u)", rn, Kind.FORCE, clause)
    cap = c.available(rn, Resistance(0.75, 2.00), Kind.FORCE, clause, "R_n")
    return _named(c.result("x", clause, V, cap, Kind.FORCE), key)


def _flare_check(mc: HSSMomentConnection, flow: tuple[float, float], scale: float, ed: Edition,
                 combo: str, method: Method) -> CheckResult:
    """Flare-bevel weld of a WT to the corner of the tube, with its whole force as normal."""
    clause = f"{ed.aisc} J2.4, Tables J2.2 and J2.5; FEM"
    c = _calc(method, combo)
    q = c.step("q", r"\text{FEM}", math.hypot(*flow) / scale, Kind.FORCE_PER_LENGTH, "FEM")
    throat = c.step("E", r"\text{Table J2.2}", flare_bevel_throat(mc.column.t, mc.weld_process),
                    Kind.THICKNESS, clause)
    rn = c.step("R_n", "0.60 F_{EXX} E", 0.60 * mc.FEXX * throat, Kind.FORCE_PER_LENGTH, clause)
    cap = c.available(rn, Resistance(0.80, 1.88), Kind.FORCE_PER_LENGTH, clause, "R_n")
    return _named(c.result("x", clause, q, cap, Kind.FORCE_PER_LENGTH), "fem_column_weld")


def fem_checks(mc: HSSMomentConnection, res: HCFemResult, m: HCModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    label = f"{combo} · FEM"
    scale = ASD_FACTOR if method is Method.ASD else 1.0
    out = []
    if not res.converged:
        out.append(_named(unconverged("x", res.fraction, label, method), "fem_convergence"))
    on_face = mc.detail in FLANGES_ON_THE_FACE
    if on_face:
        clause = "FEM criterion (IIW, CIDECT: 3 %)"
        c = _calc(method, label)
        demand = c.step(r"\delta", r"\text{FEM}", max(abs(v) for v in res.indentation),
                        Kind.LENGTH, "FEM")
        limit = c.step(r"\delta_{lim}", r"0.03\,B", INDENTATION * mc.B, Kind.LENGTH, clause)
        out.append(_named(c.result("x", clause, demand, limit, Kind.LENGTH), "fem_indentation"))
    for key, strain in res.peeq.items():
        out.append(_named(_strain("x", strain, strain_limit, label), f"fem_strain_{key}"))
    bolts = [b for s in m.sides for b in s.bolts]
    web = [b for b in bolts if not b.flange]
    if web:
        out.append(_bolt_check("fem_web_bolts", res.web_bolt / scale, _r_ult(mc, web[0]), ed,
                               label, method))
    if res.flange_bolts:
        rows = [(V / scale, _r_ult(mc, next(b for b in bolts if b.flange == s)))
                for V, s in zip(res.flange_bolts, (1, -1))]
        V, rn = max(rows, key=lambda r: r[0] / r[1])
        out.append(_bolt_check("fem_flange_bolts", V, rn, ed, label, method))

    def weld(key: str, flow: tuple[float, float], size: float, fillets: int) -> None:
        if size > 0:
            normal, shear = (v / scale for v in flow)
            out.append(_named(fillet_weld_line(normal, shear, size, mc.FEXX, fillets, ed, method,
                                               label), key))

    if mc.web is not None:
        weld("fem_web_weld", res.web_weld, mc.web.weld, 2)
    if mc.detail is HSSDetail.WT:
        out.append(_flare_check(mc, res.column_weld, scale, ed, label, method))
    elif m.plates:
        # a through plate has one fillet under each end of the tube
        weld("fem_column_weld", res.column_weld, min(p.weld_to_column for p in mc.plates),
             1 if mc.detail is HSSDetail.THROUGH_PLATE else mc.diaphragm_weld_sides)
        if any(s.beam_weld for s in m.sides):
            weld("fem_plate_weld", res.beam_weld, min(p.weld_to_beam for p in mc.plates), 1)
    if on_face:
        weld("fem_flange_weld", res.flange_weld, mc.flange_weld, 2)
    return out


# --------------------------------------------------------------------------- the solution
@dataclass
class HCFemSide:
    """FEM of one combination (the name keeps the shape of the other connections)."""

    side: str
    combo: str
    results: HCFemResult
    model: HCModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def _stage(progress):
    from openfemconex.i18n import tr

    return lambda text: progress(tr(text)) if progress is not None else None


def solve_combination(mc: HSSMomentConnection, at: Layout, combo, workdir: str | Path, *,
                      ed: Edition = CURRENT, fast: bool = False, size: float | None = None,
                      settings=None, ccx: str | None = None, threads: int | None = None,
                      reuse: bool = True, cancel=None, progress=None,
                      strain_limit: float = STRAIN_LIMIT, started=None) -> list[HCFemSide]:
    """Solve one combination (``hss_moment_project.Combination``) with CalculiX."""
    from openfemconex.solve import file_stem

    if not combo.any_load() or not has_fem(mc):
        return []
    stage = _stage(progress)
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_mesh(mc, at, _size(size, settings), fast or bool(getattr(settings, "fast", False)))
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    if started is not None:
        started(combo.name, workdir / f"{stem}.sta")
    factor = ASD_FACTOR if combo.method is Method.ASD else 1.0
    run = solve_deck(inp, lambda path: write_deck(path, m, mc, combo.forces(), factor=factor),
                     ccx=ccx, threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage("Leyendo los resultados")
    res = read_result(run.base, m, mc, run)
    inp.with_suffix(".json").write_text(json.dumps(res.to_dict(), indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return [HCFemSide("unión", combo.name, res, m,
                      fem_checks(mc, res, m, ed, combo.name, combo.method, strain_limit), vtu)]


# ------------------------------------------------------------------------------ the curve
def push_curve(mc: HSSMomentConnection, m: HCModel, inp: Path, rotation: float = CURVE_END, *,
               opposite: bool = True, ccx=None, threads=None, reuse=True, cancel=None,
               stage=lambda text: None):
    """Turn the ends of the beams by ``rotation``, with no other load. Returns the run and, for
    each increment, (moment of the first beam, displacements of the joint)."""
    from openfemconex.results import read_dat_history

    run = solve_deck(inp, lambda path: write_deck(path, m, mc, HSSMomentForces(V=0.0, M=0.0),
                                                  push=Push(rotation, opposite)),
                     ccx=ccx, threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    dat = inp.with_suffix(".dat")
    if run.step == 0 or not dat.exists():
        return run, []
    turn = end_nodes(m)[0][1]
    forces = dict(read_dat_history(dat, "forces/ENDS"))
    return run, [(float(forces[t][turn][1]), u)
                 for t, u in read_dat_history(dat, "displacements/JOINT") if t in forces]


def rotations(m: HCModel, u: dict) -> tuple[float, float, float]:
    """(beam, column at its axis, side walls at the flanges) rotations [rad] on the first beam,
    positive with its top flange pulling away."""
    s = m.sides[0]

    def z(name: str) -> float:
        return float(m.nodes[s.points[name][0] - 1, 2])

    def slope(a: str, b: str) -> float:
        return (_mean(u, s.points[a], 0) - _mean(u, s.points[b], 0)) / (z(a) - z(b))

    x = [float(m.nodes[s.points[k][0] - 1, 0]) for k in ("near", "far")]
    column = -(_mean(u, s.points["near"], 2) - _mean(u, s.points["far"], 2)) / (x[0] - x[1])
    return slope("top", "bottom"), column, slope("wall_top", "wall_bottom")


def beam_stiffness(mc: HSSMomentConnection) -> float:
    """EI of the beam as meshed, without its fillets [N·mm²]."""
    b = mc.beam
    return E_STEEL * (b.bf * b.d**3 - (b.bf - b.tw) * (b.d - 2 * b.tf) ** 3) / 12


def moment_rotation(mc: HSSMomentConnection, at: Layout, span: float, combos,
                    workdir: str | Path, *, ccx: str | None = None, threads: int | None = None,
                    reuse: bool = True, cancel=None, progress=None, fast: bool = False,
                    settings=None, size: float | None = None, started=None,
                    rotation: float | None = None):
    """Moment-rotation curve (``end_plate_fem.MomentRotation``): the end of the beam is turned
    up to ``rotation`` (``CURVE_END`` or ``DIAPHRAGM_END``), with no other
    load; with two beams, both, as under gravity load. The rotation is that of the beam just past
    the connection, less its own elastic bending, from the axis of the column; ``other`` takes it
    from its side walls instead."""
    from openfemconex.end_plate_fem import MomentRotation, service_moment
    from openfemconex.solve import file_stem

    stage = _stage(progress)
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_mesh(mc, at, _size(size, settings), fast or bool(getattr(settings, "fast", False)))
    stem = file_stem(CURVE)
    if started is not None:
        started(CURVE, workdir / f"{stem}.sta")
    if rotation is None:
        rotation = DIAPHRAGM_END if m.plates and mc.tee is None else CURVE_END
    run, history = push_curve(mc, m, workdir / f"{stem}.inp", rotation, ccx=ccx,
                              threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    if not history:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    EI = beam_stiffness(mc)
    axis, walls = [(0.0, 0.0)], [(0.0, 0.0)]
    for M, u in history:
        beam, column, wall = rotations(m, u)
        theta = beam - M * m.sides[0].rotation_x / EI
        # a stiff joint can turn less than the bare beam would: rigid, not negative
        axis.append((max(theta - column, 0.0), M))
        walls.append((max(theta - wall, 0.0), M))
    frd = workdir / f"{stem}.frd"
    vtu = write_vtu(workdir / f"{stem}.vtu", m, frd if frd.exists() else None)
    (workdir / f"{stem}.json").write_text(json.dumps({"points": axis}))
    return MomentRotation(points=axis, target=max(M for _, M in axis), converged=run.converged,
                          span=span, EI=EI, Ms=service_moment(combos), pretension=0.0, vtu=vtu,
                          other=walls)
