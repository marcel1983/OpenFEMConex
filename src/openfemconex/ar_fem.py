# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the braces at a beam-column joint bolted to a column flange.

The mesh is that of :mod:`.ar_mesh`: a segment of the column, a segment of the beam, the
gussets, their single plates or double angles and the real end of each brace. This module
writes the deck, reads the results and checks them.

* **Steel** elastic-plastic; the column, the beam and the braces stay elastic away from
  the joint (their design is not part of the connection).
* **Bolts**: each shear plane is a block of an elastic-plastic "bolt material" that
  follows the load-deformation law of AISC Manual Part 7 with the available strength of
  the plane (shear, or bearing on either part), as in :mod:`.shear_tab_fem`, without
  clearance in the holes. Along the bolt a spring: the clamping of the parts or, on the
  column or beam flange, the bolt in tension (E A_b / grip), with the prying that comes from the
  contact of the angles.
* **Fillets**: stiff springs along the welded edges, whose forces are checked with the
  directional strength.
* **Contact** without friction between plates or angles and gussets, beam web and column.
* **Large displacements** and an initial out-of-plane bow of each gusset
  (:func:`.ar_mesh.imperfection`), so a gusset that buckles under a brace in compression
  shows it: the load stops growing.

Loads, all together: the axial force of each brace at the end of its segment, along its
axis; the shear and the axial force of the beam at the end of its segment, with the moment
that puts the resultant at the column face, as the uniform force method assumes; and the
axial force of the column on its top end. The end of a brace moves freely but does not
turn out of plane nor twist (a gusset can buckle sideways with it); the end of the beam is
held sideways; the ends of the column are pinned. The shear of the column (``Vc``) is that
of the frame: it stays in the analytic check of the panel zone.

An **HSS column** (:mod:`.bracing_hss`) also takes its moment ``Mc`` at both ends, with the
loaded face in compression. The displacement of its wall at each plate, relative to the side
walls, is limited to 3 % of the width of the face (IIW and CIDECT), as in :mod:`.hc_fem`. That
limit and the plastic strain are strength limits, so an ASD combination is solved with 1.5
times its loads against the LRFD strengths: the same safety, because Ω φ = 1.5. A column that
ends near the joint has its upper end free, with its axial force and moment as stresses, and
its lower end fixed.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

import numpy as np
from openconex.connections.bracing.corner import (
    BeamColumnBrace,
    BracingForces,
    GussetShear,
    joint_forces,
)
from openconex.connections.moment.fr_moment import MomentConnection
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.units import Kind

from openfemconex.ar_mesh import ARModel, Bolt, JointModel, Weld, build_model
from openfemconex.cb_fem import _fit_ends
from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line, rod_combined
from openfemconex.model import E_STEEL
from openfemconex.shear_tab_fem import (
    _CUBE,
    BOLT_RESISTANCE,
    DELTA_MAX,
    STRAIN_LIMIT,
    _strain,
    bolt_force,
    bolt_material,
    design_strength,
)
from openfemconex.splice_fem import _set
from openfemconex.verdict import unconverged

__all__ = ["ARFemResult", "ARFemSide", "build_model", "fem_checks",
           "read_result", "solve_combination", "write_inp", "write_vtu"]

P = "bracing"
TIE_STIFFNESS = 20.0
"""Stiffness of a weld spring over E × element size."""
BLOCK = 200.0
"""Side of the block of bolt material [mm]: large next to its deformation, so the large
displacements do not change its law."""
SMOOTH = 2e-5
"""Smoothing of the contact gaps [mm], as in :mod:`.shear_face_fem`."""
CJP = "beam.cjp"
"""CJP welds of the beam flanges: as strong as the flange, they are not checked."""
PART_CODES = {"beam": 1, "column": 2, "gusset": 3, "link": 4, "lap": 4, "stiffener": 4,
              "web_part": 4, "claw": 4, "brace": 5, "concrete": 6}
"""Part numbers (cell data ``part`` of the .vtu)."""
PART_NAMES = {1: "viga", 2: "columna", 3: "cartela", 4: "placas o ángulos", 5: "arriostre"}


INDENTATION = 0.03
"""Displacement of the wall of a tube at its ultimate load over the width of its face."""
ASD_FACTOR = 1.5
"""Ω φ: loads of an ASD combination in the model of a joint at an HSS column."""


def tie_stiffness(m: JointModel) -> float:
    return TIE_STIFFNESS * E_STEEL * m.size


# ------------------------------------------------------------------------- the deck
@dataclass
class Numbering:
    """Extra nodes of the deck, after those of the mesh and the auxiliary ones."""

    column: tuple[int, int, int, int]
    """Reference and rotation of the lower end, then of the upper end."""
    beam: tuple[int, int]
    braces: dict[str, tuple[int, int, int]]
    """Reference, rotation and control (displacement along the brace)."""
    blocks: int
    """First node of the bolt blocks, eight per shear plane."""


def numbering(m: ARModel) -> Numbering:
    n = len(m.nodes)
    k = n + 7
    braces = {}
    for role in m.brace_ends:
        braces[role] = (k, k + 1, k + 2)
        k += 3
    return Numbering((n + 1, n + 2, n + 3, n + 4), (n + 5, n + 6), braces, k)


@dataclass
class Curve:
    """A run with an imposed displacement instead of the loads."""

    role: str = ""
    """Brace that is pulled or pushed (empty: the end of the beam turns)."""
    amount: float = 0.0
    """Displacement along the brace [mm], tension positive, or rotation [rad]."""


def write_inp(path: str | Path, m: ARModel, forces: BracingForces, ec: float, *,
              method: Method = Method.LRFD, increments: int = 300, initial: float = 0.1,
              max_increment: float = 0.2, min_increment: float = 1e-5,
              curve: Curve | None = None) -> Path:
    """The CalculiX deck of one combination, or of a ``curve`` (bolts with their nominal
    strength, no loads, every increment printed)."""
    path = Path(path)
    num = numbering(m)
    zs = [float(m.nodes[ids - 1, 2].mean()) for ids in m.column_ends]
    points = {**{i: (0.0, 0.0, z) for i, z in zip(num.column, (zs[0], zs[0], zs[1], zs[1]),
                                                  strict=True)},
              **{i: (m.beam_x, 0.0, 0.0) for i in num.beam}}
    ends = [("COLLOW", m.column_ends[0], num.column[0:2]),
            *([] if m.free_top else [("COLTOP", m.column_ends[1], num.column[2:4])]),
            ("BEAMEND", m.beam_end, num.beam)]
    with path.open("w") as f:
        write_joint(f, m, num, points, ends, "braces at a beam-column joint",
                    None if curve is not None else method)
        _step(f, m, num, forces, ec, increments, initial, max_increment, min_increment, curve)
    return path


def write_joint(f, m: JointModel, num, points: dict[int, tuple[float, float, float]],
                ends: list, title: str, method: Method | None) -> None:
    """The deck up to its step: mesh, ties, bolts and materials. ``num`` gives the extra
    nodes of the ``braces`` and the first one of the ``blocks``; ``points`` are the other
    extra nodes and ``ends`` the sections they hold, as (set, nodes, (reference,
    rotation)). ``method`` None: bolts with their nominal strength."""
    from openfemconex.inp import _material

    k_tie = tie_stiffness(m)
    f.write(f"** OpenFEMConex: {title}\n*NODE, NSET=NALL\n")
    for i, (x, y, z) in enumerate(m.nodes, start=1):
        f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
    for i, (x, y, z) in points.items():
        f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
    for role, ids in num.braces.items():
        x, y, z = m.brace_points[role]
        for i in ids:
            f.write(f"{i}, {x:.5f}, {y:.5f}, {z:.5f}\n")
    for k, b in enumerate(m.bolts):
        for j, corner in enumerate(_CUBE):
            p = _block_point(b.axis, corner)
            f.write(f"{num.blocks + 8 * k + j}, {p[0]:.3f}, {p[1]:.3f}, {p[2]:.3f}\n")
    for k, b in enumerate(m.bolts):
        if b.frame is not None:
            for i in _axial_nodes(m, num, k):
                f.write(f"{i}, " + ", ".join(f"{v:.5f}" for v in b.point) + "\n")
    eid = _elements(f, m, num)
    _springs(f, m, num, eid)
    _constraints(f, m, num, ends)
    for k, p in enumerate(m.parts):
        _material(f, f"STEEL{k + 1}", p.steel.E, p.steel.nu, p.steel.plastic_curve())
    _material(f, "ELASTIC", E_STEEL, 0.3)
    for k, p in enumerate(m.parts):
        if not p.elastic.all():
            f.write(f"*SOLID SECTION, ELSET=P{k + 1}, MATERIAL=STEEL{k + 1}\n\n")
        if p.elastic.any():
            f.write(f"*SOLID SECTION, ELSET=F{k + 1}, MATERIAL=ELASTIC\n\n")
    for k, (r, _) in enumerate(_laws(m)):
        strength = r if method is None else design_strength(r, method)
        E, law = bolt_material(strength, BLOCK)
        _material(f, f"BOLTLAW{k + 1}", E, 0.0, law)
        f.write(f"*SOLID SECTION, ELSET=BLOCKS{k + 1}, MATERIAL=BOLTLAW{k + 1}\n\n")
    for k, ((axis, ka), _) in enumerate(_axial(m)):
        f.write(f"*SPRING, ELSET=AXIAL{k + 1}\n{axis + 1}, {axis + 1}\n{ka:.6e}\n")
    if m.welds:
        for dof in (1, 2, 3):
            f.write(f"*SPRING, ELSET=TIE{dof}\n{dof}, {dof}\n{k_tie:.6e}\n")
    for k, ((axis, sign, kc), _) in enumerate(_gaps(m)):
        n = ["0", "0", "0"]
        if isinstance(axis, tuple):
            n = [f"{-sign * v:.8f}" for v in axis]
        else:
            n[axis] = str(-sign)
        f.write(f"*GAP, ELSET=GAP{k + 1}\n0.0, {', '.join(n)}, , {kc:.6e}, "
                f"{kc * SMOOTH:.6e}\n")


def _block_point(axis: int, corner) -> tuple[float, float, float]:
    """Corner of a block: its layers along the bolt."""
    a, u, v = (BLOCK / 2 * c for c in corner)
    # keep the same handedness as in shear_tab_fem, where the bolt goes along y
    return ((a, v, u), (u, a, v), (v, u, a))[axis]


def _laws(m: JointModel) -> list[tuple[float, list[int]]]:
    """Shear planes by nominal strength."""
    out: dict[float, list[int]] = {}
    for k, b in enumerate(m.bolts):
        out.setdefault(round(b.r_ult, 3), []).append(k)
    return sorted(out.items())


def _axial(m: JointModel) -> list[tuple[tuple[int, float], list[int]]]:
    out: dict[tuple[int, float], list[int]] = {}
    for k, b in enumerate(m.bolts):
        out.setdefault((b.axis, round(b.k_axial, 3)), []).append(k)
    return sorted(out.items())


def _gaps(m: JointModel) -> list[tuple[tuple[Any, int, float], list[tuple[int, int]]]]:
    """Contact pairs by direction and stiffness (three figures are enough for it)."""
    out: dict[tuple[Any, int, float], list[tuple[int, int]]] = {}
    for a, g, axis, sign, k, _ in m.contacts:
        out.setdefault((axis, sign, float(f"{k:.2e}")), []).append((a, g))
    return sorted(out.items(), key=lambda q: (isinstance(q[0][0], tuple), q[0]))


def _axial_nodes(m: JointModel, num, i: int) -> tuple[int, int]:
    """Ends of the spring along bolt ``i``: its two nodes or, in an inclined bolt, two extra
    nodes after the blocks whose displacement is the one along the bolt."""
    if m.bolts[i].frame is None:
        return m.bolts[i].a, m.bolts[i].b
    first = num.blocks + 8 * len(m.bolts) + 2 * sum(b.frame is not None for b in m.bolts[:i])
    return first, first + 1


def _elements(f, m: JointModel, num) -> int:
    eid = 0
    for k, p in enumerate(m.parts):
        for name, cells in ((f"P{k + 1}", p.cells[~p.elastic]), (f"F{k + 1}", p.cells[p.elastic])):
            if not len(cells):
                continue
            f.write(f"*ELEMENT, TYPE=C3D8I, ELSET={name}\n")
            for c in cells:
                eid += 1
                f.write(f"{eid}, " + ", ".join(str(v) for v in c) + "\n")
    for k, (_, planes) in enumerate(_laws(m)):
        f.write(f"*ELEMENT, TYPE=C3D8, ELSET=BLOCKS{k + 1}\n")
        for i in planes:
            eid += 1
            first = num.blocks + 8 * i
            f.write(f"{eid}, " + ", ".join(str(first + j) for j in range(8)) + "\n")
    return eid


def _springs(f, m: JointModel, num, eid: int) -> int:
    for k, (_, planes) in enumerate(_axial(m)):
        f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=AXIAL{k + 1}\n")
        for i in planes:
            eid += 1
            a, b = _axial_nodes(m, num, i)
            f.write(f"{eid}, {a}, {b}\n")
    pairs = [q for w in m.welds for q in w.pairs]
    for dof in (1, 2, 3) if pairs else ():
        f.write(f"*ELEMENT, TYPE=SPRING2, ELSET=TIE{dof}\n")
        for a, b in pairs:
            eid += 1
            f.write(f"{eid}, {a}, {b}\n")
    for k, (_, gaps) in enumerate(_gaps(m)):
        f.write(f"*ELEMENT, TYPE=GAPUNI, ELSET=GAP{k + 1}\n")
        for a, g in gaps:
            eid += 1
            f.write(f"{eid}, {a}, {g}\n")
    return eid


def _equation(f, terms: list[tuple[int, int, float]]) -> None:
    f.write(f"{len(terms)}\n")
    for k in range(0, len(terms), 4):
        f.write(", ".join(f"{i}, {dof}, {c:.10f}" for i, dof, c in terms[k:k + 4]) + "\n")


def _along(node: int, b: Bolt, axis: int) -> list[tuple[int, int, float]]:
    """Terms of minus the displacement of ``node`` along a direction of the bolt: the block
    of an inclined bolt works in its own axes."""
    return [(node, k + 1, -float(c)) for k, c in enumerate(b.directions[axis]) if abs(c) > 1e-9]


def _constraints(f, m: JointModel, num, sections: list) -> None:
    f.write("*EQUATION\n")
    for node, terms in m.equations:
        for dof in (1, 2, 3):
            _equation(f, [(node, dof, -1.0), *[(i, dof, w) for i, w in terms]])
    for k, b in enumerate(m.bolts):  # the two faces of each block move with its two parts
        for j in range(8):
            for axis in range(3):
                if axis != b.axis:
                    _equation(f, [(num.blocks + 8 * k + j, axis + 1, 1.0),
                                  *_along(b.a if j < 4 else b.b, b, axis)])
        if b.frame is not None:
            for i, node in zip(_axial_nodes(m, num, k), (b.a, b.b), strict=True):
                _equation(f, [(i, b.axis + 1, 1.0), *_along(node, b, b.axis)])
    for role, (ref, _, control) in num.braces.items():
        ex, ez = m.brace_axes[role]
        # the first term is the dependent one: a member along z has none in x
        _equation(f, [*[(ref, dof, v) for dof, v in ((1, ex), (3, ez)) if abs(v) > 1e-9],
                      (control, 1, -1.0)])
    ends = sections + [(f"BRACE{role.upper().replace('.', '')}", ids, num.braces[role][:2])
                       for role, ids in m.brace_ends.items()]
    for name, ids, (ref, rot) in ends:
        _set(f, name, ids)
        f.write(f"*RIGID BODY, NSET={name}, REF NODE={ref}, ROT NODE={rot}\n")
    # the block carries shear alone
    f.write("*BOUNDARY\n")
    for k, b in enumerate(m.bolts):
        first = num.blocks + 8 * k
        for i in range(first, first + 8):
            f.write(f"{i}, {b.axis + 1}, {b.axis + 1}\n")
        if b.frame is not None:
            for i in _axial_nodes(m, num, k):
                f.writelines(f"{i}, {n}, {n}\n" for n in (1, 2, 3) if n != b.axis + 1)


def _step(f, m: ARModel, num: Numbering, forces: BracingForces, ec: float, increments: int,
          initial: float, max_increment: float, min_increment: float,
          curve: Curve | None) -> None:
    low, low_rot, top, top_rot = num.column
    ref, rot = num.beam
    upper = f"{top}, 1, 2\n{top_rot}, 3, 3\n" if not m.free_top else ""
    f.write(f"*BOUNDARY\n{low}, 1, 3\n"
            f"{low_rot}, {1 if m.free_top else 3}, 3\n{upper}"
            f"{ref}, 2, 2\n{rot}, 1, 1\n{rot}, 3, 3\n")
    if len(m.web_fixed):
        _set(f, "WEBFIXED", m.web_fixed)
        f.write("*BOUNDARY\nWEBFIXED, 1, 1\n")
    for _, turn, control in num.braces.values():
        f.write(f"{turn}, 1, 1\n{turn}, 3, 3\n{control}, 2, 3\n")
    _set(f, "JOINTS", sorted({v for w in m.welds for q in w.pairs for v in q}
                             | {v for b in m.bolts for v in (b.a, b.b)}))
    if m.contacts:
        _set(f, "CONTACTS", sorted({v for c in m.contacts for v in c[:2]}))
    column = num.column[:2] if m.free_top else num.column
    _set(f, "ENDS", [*column, *num.beam, *[v for q in num.braces.values() for v in q]])
    _set(f, "COLUMNLINE", sorted({int(i) for q in (*m.column_line, m.column_axis, *[
        ids for rows in m.wall.values() for row in rows for ids in row[:2]]) for i in q}))
    f.write(f"*STEP, NLGEOM, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
            f"{max_increment}\n*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
            "8, 10, 9, 30, 15, 4, 0, 10\n")
    every = ""
    if curve is None:
        loads = []
        for role, P in (("upper", forces.upper), ("lower", forces.lower)):
            if role in num.braces and P:
                loads.append((num.braces[role][2], 1, P))
        R, N = forces.R_beam, forces.N_beam
        loads += [(ref, 1, N), (ref, 3, -R), (rot, 2, forces.M_beam - (m.beam_x - ec) * R)]
        Mc = abs(forces.column_moment)
        if m.free_top:
            loads += _end_stress(m, forces.column_axial, Mc)
        else:
            loads += [(top, 3, -abs(forces.column_axial) if not m.wall
                       else -forces.column_axial), (low_rot, 2, -Mc), (top_rot, 2, Mc)]
        f.write("*CLOAD\n")
        for node, dof, v in loads:
            if abs(v) > 1e-9:
                f.write(f"{node}, {dof}, {v:.6e}\n")
    else:
        node, dof = (num.braces[curve.role][2], 1) if curve.role else (rot, 2)
        f.write(f"*BOUNDARY\n{node}, {dof}, {dof}, {curve.amount:.6e}\n")
        every = ", FREQUENCY=1"
    f.write(f"*NODE PRINT, NSET=JOINTS{every}\nU\n*NODE PRINT, NSET=ENDS{every}\nU, RF\n"
            f"*NODE PRINT, NSET=COLUMNLINE{every}\nU\n")
    if m.contacts:
        f.write("*NODE PRINT, NSET=CONTACTS\nU\n")
    f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")


def _end_stress(m: ARModel, N: float, M: float) -> list[tuple[int, int, float]]:
    """Loads of the open end of the column: the stress of its axial force (compression
    positive) and of a moment that compresses the loaded face."""
    x = {i: float(m.nodes[i - 1, 0]) for i, _ in m.free_top}
    inertia = sum(a * x[i] ** 2 for i, a in m.free_top)
    return [(i, 3, -a * (N + M * x[i] / inertia)) for i, a in m.free_top]


# ------------------------------------------------------------------------- results
@dataclass
class ARFemResult:
    """What the checks and the report need from one CalculiX run."""

    converged: bool
    fraction: float
    bolts: dict[str, list[tuple[float, float, float]]]
    """Group -> (force, deformation, tension) of its bolts: the force of a bolt in double
    shear is that of its two planes, its deformation that of the worst."""
    welds: dict[str, tuple[float, float]]
    """Group -> (normal, shear) force of the most loaded fillet [N/mm]."""
    interfaces: dict[str, dict[str, float]]
    """Force on each edge of the gussets and on the beam connection, with the names and
    signs of :func:`openconex.connections.bracing.corner.joint_forces`."""
    peeq: dict[str, float]
    """Largest equivalent plastic strain (element mean) by part."""
    sideways: dict[str, float]
    """Out-of-plane displacement at the end of each brace [mm]."""
    axial: dict[str, float]
    """Displacement of the end of each brace along its axis [mm]."""
    pressure: float = 0.0
    """Largest contact pressure [MPa]."""
    seconds: float = 0.0
    increments: int = 0
    wall_indentation: dict[str, float] = field(default_factory=dict)
    """HSS column: largest displacement of its wall at each plate relative to the side
    walls, positive out of the tube [mm]."""

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def plane_forces(u: dict, m: JointModel, method: Method | None) -> list[tuple[np.ndarray, float,
                                                                          float]]:
    """(force of the plate or brace on the other part [N], slip [mm], tension [N]) of each
    shear plane; ``method`` None: the nominal strength of the curves."""
    zero = np.zeros(3)
    out = []
    for b in m.bolts:
        du = np.asarray(u.get(b.a, zero))[:3] - np.asarray(u.get(b.b, zero))[:3]
        n = b.directions[b.axis]
        axial = b.k_axial * float(du @ n)
        slip = du - (du @ n) * n
        d = float(np.linalg.norm(slip))
        r = b.r_ult if method is None else design_strength(b.r_ult, method)
        force = slip / d * bolt_force(r, d) if d > 1e-12 else zero.copy()
        force = force + axial * n
        out.append((force, d, b.sense * axial))
    return out


def _groups(m: JointModel) -> list[str]:
    return list(dict.fromkeys(b.group for b in m.bolts))


def bolt_results(u: dict, m: JointModel, method: Method | None
                 ) -> dict[str, list[tuple[float, float, float]]]:
    planes = plane_forces(u, m, method)
    out = {}
    for g in _groups(m):
        numbers = sorted({b.number for b in m.bolts if b.group == g})
        rows = []
        for n in numbers:
            q = [(f, d, a, b) for (f, d, a), b in zip(planes, m.bolts, strict=True)
                 if b.group == g and b.number == n]
            shear = [math.hypot(*np.delete(b.directions @ f, b.axis)) for f, _, _, b in q]
            # the bolts through a gusset or a brace work in shear: only those of the flange of
            # the column or the beam are checked in tension
            tension = max((max(a, 0.0) for _, _, a, b in q if b.axis != 1 and b.frame is None),
                          default=0.0)
            rows.append((float(sum(shear)), max(d for _, d, _, _ in q), float(tension)))
        out[g] = rows
    return out


def weld_pair_forces(u: dict, m: JointModel, w: Weld) -> np.ndarray:
    """Force of the welded edge on the other part at each pair (n, 3) [N]."""
    k, zero = tie_stiffness(m), np.zeros(3)
    return k * np.array([np.asarray(u.get(a, zero))[:3] - np.asarray(u.get(b, zero))[:3]
                         for a, b in w.pairs])


def weld_line(u: dict, m: JointModel, w: Weld) -> tuple[float, float]:
    """(normal, shear) force per length of the most loaded fillet of ``w`` [N/mm]: its
    mean along the slot of a tube; along the other edges, the worst end of the line fitted
    to the force of the stations (the elastic method, without the local peaks that a
    fillet redistributes).

    Along a tube (``plastic``) it is a distribution in equilibrium with the force and the
    couple of each fillet: the shear along the weld uniform (AISC 360-22 J2.2b(d): the whole
    length of a longitudinal fillet is effective) and, across it, f = F/L ± 4M/L², one block
    on each half. The wall bends between the side walls, and the stiff springs would give the
    ends of the fillets an elastic peak and, across the plate, equal and opposite forces that
    balance each other: neither is needed to carry the load (AISC Manual Part 8 also takes
    weld groups at their ultimate strength)."""
    F = weld_pair_forces(u, m, w)
    if w.plastic:
        return _plastic_line(F, w)
    n = len(w.position)
    worst = (0.0, 0.0)
    for share in (w.face, 1.0 - w.face):
        if share.sum() < 1e-9:
            continue
        q = np.zeros((n, 3))
        np.add.at(q, w.station, F * share[:, None])
        if w.mean:
            values = [q.sum(axis=0) / w.lengths.sum()]
        else:
            ends = [_fit_ends(w.position, q[:, k] / w.lengths, w.lengths) for k in range(3)]
            values = [np.array([e[j] for e in ends]) for j in (0, 1)]
        for v in values:
            shear = float(v @ w.along)
            normal = float(np.linalg.norm(v - shear * w.along))
            if math.hypot(normal, shear) > math.hypot(*worst):
                worst = (normal, abs(shear))
    return worst


def _plastic_line(F: np.ndarray, w: Weld) -> tuple[float, float]:
    """See :func:`weld_line`: (normal, shear) of the most loaded half of a fillet."""
    L = float(w.lengths.sum())
    arm = (w.position - (w.position[0] + w.position[-1]) / 2)[w.station]
    worst = (0.0, 0.0)
    for share in (w.face, 1.0 - w.face):
        q = F * share[:, None]
        q[:, 1] = F[:, 1] / 2  # the pair of fillets, without what they balance
        mean, couple = q.sum(axis=0) / L, 4 * (arm[:, None] * q).sum(axis=0) / L**2
        couple = couple - (couple @ w.along) * w.along
        for v in (mean + couple, mean - couple):
            shear = float(v @ w.along)
            normal = float(np.linalg.norm(v - shear * w.along))
            if math.hypot(normal, shear) > math.hypot(*worst):
                worst = (normal, abs(shear))
    return worst


def interface_results(u: dict, m: ARModel, conn: BeamColumnBrace, method: Method | None
                      ) -> dict[str, dict[str, float]]:
    """Force on the edges of each gusset (with the signs of the uniform force method:
    normal forces positive in tension, shears along the pull of the brace) and on the
    connection of the beam (``V`` upward on the beam, ``T`` in tension)."""
    from openfemconex.ar_mesh import _place

    planes = plane_forces(u, m, method)
    ec, eb = conn.ec, conn.eb
    out: dict[str, dict[str, float]] = {}
    for role, side in conn.sides():
        sign = 1.0 if role == "upper" else -1.0
        p, _ = _place(conn, role)
        row = {}
        if side.beam_angles is None:
            w = next(w for w in m.welds if w.group == f"{role}.beam")
            F = weld_pair_forces(u, m, w)
            x = m.nodes[np.array([a for a, _ in w.pairs]) - 1, 0]
            middle = (w.position[0] + w.position[-1]) / 2
            row["Hb"], row["Vb"] = float(F[:, 0].sum()), float(sign * F[:, 2].sum())
            row["Mb"] = float(sign * (F[:, 2] * (x - middle)).sum())
        else:  # force of the gusset on the angles, about their middle on the flange
            on_beam = [(-f, b.point) for (f, _, _), b in zip(planes, m.bolts, strict=True)
                       if b.group == f"{role}.beam_link"]
            middle = ec + side.beam_angles.start + side.beam_angles.connection.element.length / 2
            row["Hb"] = float(sum(f[0] for f, _ in on_beam))
            row["Vb"] = float(sign * sum(f[2] for f, _ in on_beam))
            row["Mb"] = float(sum(sign * f[2] * (q[0] - middle) - f[0] * (sign * q[2] - eb)
                                  for f, q in on_beam))
        Vc = Hc = Mc = beta = 0.0
        if isinstance(side.column, GussetShear):
            beta = side.column.bottom + side.column.connection.element.length / 2
        for w in m.welds:
            if w.group in (f"{role}.column", f"{role}.column_back"):
                F = weld_pair_forces(u, m, w)
                x, _, z = m.nodes[np.array([a for a, _ in w.pairs]) - 1].T
                z = sign * z
                Hc += float(F[:, 0].sum())
                Vc += float(sign * F[:, 2].sum())
                Mc += float((F[:, 0] * (z - (z.min() + z.max()) / 2)).sum())
                if w.group.endswith("_back"):  # about the loaded face
                    Mc -= float((sign * F[:, 2] * (x - ec)).sum())
        for (f, _, _), b in zip(planes, m.bolts, strict=True):
            if b.group == f"{role}.link":  # force of the gusset on the plate or angle
                fx, fw = -float(f[0]), -sign * float(f[2])
                Hc += fx
                Vc += fw
                Mc += fx * (sign * b.point[2] - eb - beta) - fw * (b.point[0] - ec)
        row.update(Vc=Vc, Hc=Hc, Mc=Mc)
        out[role] = row
    V = sum(float(f[2]) for (f, _, _), b in zip(planes, m.bolts, strict=True)
            if b.group == "beam.link")
    T = -sum(float(f[0]) for (f, _, _), b in zip(planes, m.bolts, strict=True)
             if b.group == "beam.link")
    M = 0.0
    if isinstance(conn.beam_column, MomentConnection):
        # top flange in tension: positive, as the moment of the loads
        M = -sum(float(f[0]) * b.point[2] - float(f[2]) * (b.point[0] - ec)
                 for (f, _, _), b in zip(planes, m.bolts, strict=True) if b.group == "beam.link")
        # at a column web the plates take the beam flanges and the end of the gusset welds
        group = f"beam.{'plate' if conn.on_web else 'cjp'}"
        for w in m.welds:
            if w.group == group:  # force of the flanges or of their plates on the column
                F = weld_pair_forces(u, m, w)
                x, _, z = m.nodes[np.array([a for a, _ in w.pairs]) - 1].T
                V -= float(F[:, 2].sum())
                T += float(F[:, 0].sum())
                M += float((F[:, 0] * z - F[:, 2] * (x - ec)).sum())
    out["beam"] = {"V": V, "T": T, "M": M}
    return out


def indentations(u: dict, m: ARModel) -> dict[str, float]:
    """See :attr:`ARFemResult.wall_indentation`; ``u``: displacements of the column nodes."""
    out = {}
    for name, rows in m.wall.items():
        values = [sign * float(np.mean([u[i][0] for i in face]) - np.mean([u[i][0]
                                                                           for i in side]))
                  for face, side, sign in rows if all(i in u for i in (*face, *side))]
        out[name] = max(values, key=abs, default=0.0)
    return out


def _peeq_by_part(peeq: np.ndarray, m: JointModel) -> dict[str, float]:
    out: dict[str, float] = {}
    for p in m.parts:
        cells = p.cells[~p.elastic]
        if not len(cells):
            continue
        key = p.kind if p.kind in ("link", "lap", "web_part", "claw", "brace", "gusset",
                                   "stiffener") else ""
        key = f"{p.role}.{key}" if key else p.kind
        out[key] = max(out.get(key, 0.0), float(peeq[cells - 1].mean(axis=1).max()))
    return out


def contact_pressures(u: dict, m: JointModel) -> np.ndarray:
    """Pressure of each contact pair [MPa]."""
    zero = np.zeros(3)
    out = np.zeros(len(m.contacts))
    for i, (a, g, axis, sign, k, area) in enumerate(m.contacts):
        du = np.asarray(u.get(a, zero))[:3] - np.asarray(u.get(g, zero))[:3]
        d = float(du @ np.array(axis)) if isinstance(axis, tuple) else float(du[axis])
        out[i] = k * max(-sign * d, 0.0) / area
    return out


def read_result(base: Path, m: ARModel, conn: BeamColumnBrace, run,
                method: Method = Method.LRFD) -> ARFemResult:
    res = read_joint(base, m, numbering(m), run, method,
                     lambda u: interface_results(u, m, conn, method))
    if m.wall:
        from openfemconex.results import read_dat

        res.wall_indentation = indentations(
            read_dat(base.with_suffix(".dat")).get("displacements/COLUMNLINE", {}), m)
    return res


def read_joint(base: Path, m: JointModel, num, run, method: Method, interfaces) -> ARFemResult:
    """``interfaces``: function of the displacements that gives the forces on the edges."""
    from openfemconex.results import read_dat, read_frd

    dat = read_dat(base.with_suffix(".dat"))
    u = dat.get("displacements/JOINTS", {})
    ends = dat.get("displacements/ENDS", {})
    frd = read_frd(base.with_suffix(".frd"))
    peeq = np.zeros(m.mesh_nodes)
    if "PE" in frd:
        ids, values = frd["PE"]
        keep = ids <= m.mesh_nodes
        peeq[ids[keep] - 1] = values[keep][:, 0]
    welds: dict[str, tuple[float, float]] = {}
    for w in m.welds:
        if w.group == CJP:
            continue
        line = weld_line(u, m, w)
        if math.hypot(*line) >= math.hypot(*welds.get(w.group, (0.0, 0.0))):
            welds[w.group] = line
    pressures = contact_pressures(dat.get("displacements/CONTACTS", {}), m)
    zero = (0.0, 0.0, 0.0)
    return ARFemResult(
        run.converged, run.step_time if run.step else 0.0, bolt_results(u, m, method), welds,
        interfaces(u), _peeq_by_part(peeq, m),
        {r: float(ends.get(i[0], zero)[1]) for r, i in num.braces.items()},
        {r: float(ends.get(i[2], zero)[0]) for r, i in num.braces.items()},
        float(pressures.max(initial=0.0)), run.seconds, run.increments)


def write_vtu(path: Path, m: JointModel, frd: Path | None) -> Path:
    from openfemconex.results import read_dat, read_frd, von_mises
    from openfemconex.vtk import _array

    n = m.mesh_nodes
    conn = np.vstack([p.cells for p in m.parts]) - 1
    part = np.concatenate([np.full(len(p.cells), PART_CODES[p.kind]) for p in m.parts])
    near = np.concatenate([~p.elastic for p in m.parts]).astype(int)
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

        fields["U"] = nodal("DISP", 3) * m.turn
        fields["von_Mises"] = von_mises(nodal("STRESS", 6))
        fields["PEEQ"] = nodal("PE", 1)[:, 0]
        u = read_dat(Path(frd).with_suffix(".dat")).get("displacements/CONTACTS", {})
        pressure = np.zeros(n)
        for (a, *_), value in zip(m.contacts, contact_pressures(u, m), strict=True):
            pressure[a - 1] = max(pressure[a - 1], value)
        fields["CPRESS"] = pressure
    with path.open("w") as f:
        f.write('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" '
                'byte_order="LittleEndian">\n<UnstructuredGrid>\n')
        f.write(f'<Piece NumberOfPoints="{n}" NumberOfCells="{len(conn)}">\n<Points>\n')
        _array(f, "Points", m.nodes[:n] * m.turn, "%.6f")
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
WELD_IDS = {"part_weld": "web_part_weld", "claw_weld": "claw_weld", "beam": "beam_weld",
            "link": "link_weld", "brace": "brace_weld", "column": "column_weld",
            "link_back": "link_back_weld", "column_back": "column_back_weld",
            "plate": "plate_weld", "stiffener": "stiffener_weld",
            "stiffener_flange": "stiffener_flange_weld"}
BOLT_IDS = {"part_gusset": "web_part_gusset_bolt", "part_brace": "web_part_brace_bolt",
            "claw_gusset": "claw_gusset_bolt", "claw_brace": "claw_brace_bolt",
            "link": "link_bolt", "brace": "brace_bolt", "support": "support_bolt",
            "beam_link": "beam_link_bolt", "beam_support": "beam_support_bolt"}


def _id(group: str, key: str) -> tuple[str, str]:
    """(check id, title id) of ``<role>.<what>`` or ``beam.<what>``; the role of a chevron
    brace has two parts, as ``lower.right``."""
    who = group.rsplit(".", 1)[0]
    return f"{P}.{'beam_column' if who == 'beam' else who}.fem_{key}", f"check.{P}.fem_{key}"


def _named(r: CheckResult, ids: tuple[str, str]) -> CheckResult:
    return r.model_copy(update={"id": ids[0], "text_id": ids[1]})


def _bolt_check(group: str, rows: list[tuple[float, float, float]], bolt: Bolt, planes: int,
                ed: Edition, combo: str, method: Method) -> CheckResult:
    """The most deformed bolt against the deformation at its strength, Δ_max = 0.34 in."""
    clause = f"{ed.aisc} J3.7, J3.11; AISC Manual Parte 7; FEM"
    c = _calc(method, combo)
    rn = c.step(r"R_{ult}", r"\min(F_{nv}A_b,\ 2.4\,d\,t\,F_u)", planes * bolt.r_ult,
                Kind.FORCE, f"{ed.aisc} J3.7, J3.11")
    c.available(rn, BOLT_RESISTANCE, Kind.FORCE, f"{ed.aisc} J3.7", "R_{ult}")
    force, slip, _ = max(rows, key=lambda q: q[1])
    c.step("r_u", r"\phi R_{ult}(1 - e^{-10\Delta})^{0.55}", force, Kind.FORCE,
           "AISC Manual Parte 7")
    delta = c.step(r"\Delta", r"\text{FEM}", slip, Kind.LENGTH, "FEM")
    cap = c.step(r"\Delta_{max}", "0.34 in", DELTA_MAX, Kind.LENGTH, "AISC Manual Parte 7")
    ids = _id(group, BOLT_IDS[group.split(".")[-1]])
    return _named(c.result(ids[0], clause, delta, cap, Kind.LENGTH), ids)


def _tension_check(group: str, rows: list[tuple[float, float, float]], bolt: Bolt, ed: Edition,
                   combo: str, method: Method) -> CheckResult:
    """Tension (with prying) and shear of the most pulled bolt of a flange (column or beam)."""
    force, _, tension = max(rows, key=lambda q: (q[2], q[0]))
    r = rod_combined(tension, force, bolt.d, bolt.Fnt, bolt.Fnv, 0.0, ed, method, combo)
    r = r.model_copy(update={"clause": r.clause.split(";")[0] + "; FEM"})
    return _named(r, _id(group, f"{BOLT_IDS[group.split('.')[-1]]}_tension"))


def fem_checks(conn, res: ARFemResult, m: JointModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    """Bolts, fillets and plastic strain of every part, and the load that was reached."""
    label = f"{combo} · FEM"
    out = []
    for group, rows in res.bolts.items():
        same = [b for b in m.bolts if b.group == group]
        planes = sum(b.number == same[0].number for b in same)
        out.append(_bolt_check(group, rows, same[0], planes, ed, label, method))
        if group.endswith("support"):
            out.append(_tension_check(group, rows, same[0], ed, label, method))
    for group, (normal, shear) in res.welds.items():
        w = next(w for w in m.welds if w.group == group)
        r = fillet_weld_line(normal, shear, w.size, w.FEXX, 1, ed, method, label)
        out.append(_named(r, _id(group, WELD_IDS[group.split(".")[-1]])))
    for key, strain in res.peeq.items():
        ids = (_id(key, f"{key.split('.')[-1]}_strain") if "." in key
               else (f"{P}.fem_{key}_strain", f"check.{P}.fem_{key}_strain"))
        out.append(_named(_strain(ids[0], strain, strain_limit, label), ids))
    for name, value in res.wall_indentation.items():
        clause = "FEM criterion (IIW, CIDECT: 3 %)"
        c = _calc(method, label)
        demand = c.step(r"\delta", r"\text{FEM}", abs(value), Kind.LENGTH, "FEM")
        cap = c.step(r"\delta_{lim}", r"0.03\,B", INDENTATION * conn.column.bf, Kind.LENGTH,
                     clause)
        ids = _id(f"{name}.wall", "indentation")
        out.append(_named(c.result(ids[0], clause, demand, cap, Kind.LENGTH), ids))
    if not res.converged:
        out.append(unconverged(f"{P}.fem_converged", res.fraction, label, method))
    return out


# ------------------------------------------------------------------------- solve
@dataclass
class ARFemSide:
    """FEM of one combination (the name keeps the shape of the other connections)."""

    side: str
    combo: str
    results: ARFemResult
    model: ARModel
    checks: list[CheckResult] = field(default_factory=list)
    vtu: Path | None = None


def expected_joint(conn: BeamColumnBrace) -> BeamColumnBrace:
    """The joint with its braces of expected strength, R_y F_y and R_t F_u, for the
    capacity-design combinations (AISC 341-22 A3.2)."""
    from openconex.connections.bracing.seismic import expected_steel

    library = dict(conn.library or {})
    sides = {}
    for role, side in conn.sides():
        name = f"{side.brace.grade} (R_y F_y)"  # the gusset may have the same grade
        library[name] = expected_steel(side.brace, conn.library)
        sides[role] = replace(side, brace=replace(side.brace, grade=name))
    return replace(conn, library=library, **sides)


def expected_beam(conn: BeamColumnBrace) -> BeamColumnBrace:
    """The joint with a beam of expected strength, R_y F_y and R_t F_u. When the gussets are
    stiffer than the beam it yields next to them, and what the joint must take is its real
    strength, not the specified one."""
    from openconex.connections.bracing.seismic import expected_ratios

    s = conn.beam
    Ry, Rt = expected_ratios(s.grade)
    steel = s.material.model_copy(update={"Fy": Ry * s.material.Fy, "Fu": Rt * s.material.Fu})
    return replace(conn, beam=s.model_copy(
        update={"materials": {**s.materials, s.grade: steel}}))


def solve_deck(inp: Path, write, *, ccx: str | None = None, threads: int | None = None,
               reuse: bool = True, cancel=None, stage=lambda text: None):
    """Write the deck with ``write(path)`` and solve it, unless it is the one solved
    before. Returns the run; the caller writes the ``.json`` that marks it as solved."""
    from openfemconex.runner import read_run, run_ccx

    previous = inp.read_text() if inp.exists() else None
    stage("Escribiendo el archivo de CalculiX (.inp)")
    write(inp)
    done, frd = inp.with_suffix(".json"), inp.with_suffix(".frd")
    solved = done.exists() and frd.exists() and done.stat().st_mtime >= frd.stat().st_mtime
    if reuse and solved and previous == inp.read_text():
        stage("Los datos no cambiaron: se reutiliza la solución anterior")
        return read_run(inp, 1)
    done.unlink(missing_ok=True)
    stage("CalculiX resolviendo")
    return run_ccx(inp, steps=1, threads=threads, executable=ccx, cancel=cancel)


def solve_combination(conn: BeamColumnBrace, combo, workdir: str | Path, *,
                      ed: Edition = CURRENT, fast: bool = False, size: float | None = None,
                      settings=None, **options) -> list[ARFemSide]:
    """Solve one combination (``bracing_project.Combination``) with CalculiX. For the
    ``options`` see :func:`solve_model`."""
    if not combo.any_load():
        return []
    joint = expected_joint(conn) if combo.capacity else conn
    forces, method, factor = combo.forces(), combo.method, 1.0
    if joint.on_hss and method is Method.ASD:
        factor, method = ASD_FACTOR, Method.LRFD
        forces = BracingForces(**{f.name: factor * getattr(forces, f.name)
                                  for f in fields(forces)})

    def read(base: Path, m: ARModel, run) -> ARFemResult:
        res = read_result(base, m, joint, run, method)
        res.interfaces = {edge: {k: v / factor for k, v in row.items()}
                          for edge, row in res.interfaces.items()}
        return res

    return solve_model(
        lambda: build_model(joint, _size(size, settings), fast), combo, workdir,
        lambda path, m: write_inp(path, m, forces, joint.ec, method=method), read,
        lambda res, m, limit: fem_checks(joint, res, m, ed, combo.name, method, limit),
        **options)


def _size(size: float | None, settings) -> float | None:
    """Element size: the one given, or that of the Análisis tab."""
    return size if size is not None else getattr(settings, "size_fine", None) or None


def solve_model(build, combo, workdir: str | Path, write, read, check, *,
                ccx: str | None = None, threads: int | None = None, reuse: bool = True,
                cancel=None, progress=None, strain_limit: float = STRAIN_LIMIT,
                started=None) -> list[ARFemSide]:
    """Mesh (``build()``), solve and check one combination: ``write(path, model)`` gives
    its deck, ``read(base, model, run)`` its result and ``check(result, model, strain
    limit)`` its checks."""
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build()
    stem = file_stem(combo.name)
    inp = workdir / f"{stem}.inp"
    if started is not None:
        started(combo.name, workdir / f"{stem}.sta")
    run = solve_deck(inp, lambda path: write(path, m), ccx=ccx, threads=threads, reuse=reuse,
                     cancel=cancel, stage=stage)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage("Leyendo los resultados")
    res = read(run.base, m, run)
    inp.with_suffix(".json").write_text(json.dumps(res.to_dict(), indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return [ARFemSide("unión", combo.name, res, m, check(res, m, strain_limit), vtu)]


def interface_comparison(conn: BeamColumnBrace, forces: BracingForces, res: ARFemResult
                         ) -> list[tuple[str, str, float, float]]:
    """(edge, component, uniform force method, FEM) of every edge of the gussets and of the
    beam connection, with the signs of the analytic interface forces."""
    jf = joint_forces(conn, forces)
    out = []
    for role, _ in conn.sides():
        out += [(role, k, float(jf.interfaces[role][k]), res.interfaces[role][k])
                for k in ("Hb", "Vb", "Mb", "Vc", "Hc", "Mc")]
    keys = ("V", "T", "M") if isinstance(conn.beam_column, MomentConnection) else ("V", "T")
    return out + [("beam", k, float(getattr(jf, k)), res.interfaces["beam"][k]) for k in keys]
