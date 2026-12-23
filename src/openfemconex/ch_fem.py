# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the chevron braces (V, inverted V and two-storey X).

The parts, bolts, fillets, contacts, bow of the gussets and checks are those of the braces
at a beam-column joint (:mod:`.ar_fem`); the mesh is that of :mod:`.ch_mesh`. The joint is a
segment of the beam in equilibrium with the frame:

* each brace is loaded at the end of its segment, along its axis; it moves freely sideways
  but does not turn out of plane nor twist;
* the left cut of the beam is pinned and the right one slides along the beam. Each one takes
  the moment of the beam there, by statics: that of the braces in a simply supported span
  (none without the span) and that of the loads of the beam. The shears are the reactions;
* the axial force of the beam goes on the right cut. Without it in the data, half of the
  horizontal force of the braces goes to each side;
* the flanges are held sideways at the work point, where the design assumes a lateral brace,
  and the cuts do not twist.

So the model finds by itself how the couple of the gusset enters the beam web, which the
analytic design has to assume (uniform or concentrated stress).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from openconex.connections.bracing.chevron import (
    ChevronForces,
    ChevronJoint,
    _oriented,
    edge_forces,
)
from openconex.core.loads import Method

from openfemconex.ar_fem import (
    ARFemResult,
    ARFemSide,
    _size,
    fem_checks,
    plane_forces,
    read_joint,
    solve_model,
    weld_pair_forces,
    write_joint,
)
from openfemconex.ch_mesh import CHModel, build_model
from openfemconex.checks import CURRENT, Edition
from openfemconex.chevron_seismic import expected_joint
from openfemconex.splice_fem import _set

__all__ = ["CHNumbering", "Push", "end_moments", "interface_comparison",
           "interface_results", "numbering", "read_result", "solve_combination", "write_inp"]


# ------------------------------------------------------------------------- statics
def end_moments(joint: ChevronJoint, f: ChevronForces, x: float
                ) -> tuple[float, float, float]:
    """(moment at −x, moment at +x, axial force at +x) of the beam at the distance ``x`` of
    the work point; moments positive with tension at the bottom, the axial force in tension."""
    up = across = couple = 0.0
    for role, g in joint.gussets():
        sign = 1.0 if role == "upper" else -1.0
        level = sign * (joint.beam.d / 2 - joint.e(g))  # height of the work point
        for P, side, brace in zip(f.of(role), (1.0, -1.0), (g.right, g.left), strict=True):
            a = np.radians(brace.angle)
            up += sign * P * np.sin(a)
            across += side * P * np.cos(a)
            couple += level * side * P * np.cos(a)
    left = right = 0.0
    if joint.span is not None:
        a, b = joint.at, joint.span - joint.at
        r1 = -(b * up + couple) / joint.span
        left, right = r1 * max(a - x, 0.0), (-up - r1) * max(b - x, 0.0)
    # the shear of the loads of the beam, with the sign that adds to that of the braces
    turn = sum(e.M for e in _oriented(edge_forces(joint, f)).values())
    V = abs(f.beam_shear) * (1.0 if turn <= 0 else -1.0)
    axial = across / 2 if f.beam_axial is None else f.beam_axial
    return (float(left + f.beam_moment - V * x), float(right + f.beam_moment + V * x),
            float(axial - across))


# ------------------------------------------------------------------------- the deck
@dataclass
class CHNumbering:
    """Extra nodes of the deck, after those of the mesh and the auxiliary ones."""

    left: tuple[int, int]
    """Reference and rotation of a cut section of the beam."""
    right: tuple[int, int]
    braces: dict[str, tuple[int, int, int]]
    """Reference, rotation and control (displacement along the brace)."""
    blocks: int


def numbering(m: CHModel) -> CHNumbering:
    k = len(m.nodes) + 5
    braces = {}
    for role in m.brace_ends:
        braces[role] = (k, k + 1, k + 2)
        k += 3
    return CHNumbering((k0 := len(m.nodes) + 1, k0 + 1), (k0 + 2, k0 + 3), braces, k)


@dataclass
class Push:
    """A run with imposed displacements instead of the loads: the end of each brace along its
    axis [mm], tension positive."""

    amounts: dict[str, float]


def write_inp(path: str | Path, m: CHModel, joint: ChevronJoint, forces: ChevronForces, *,
              method: Method = Method.LRFD, increments: int = 300, initial: float = 0.1,
              max_increment: float = 0.2, min_increment: float = 1e-5,
              push: Push | None = None) -> Path:
    """The CalculiX deck of one combination, or of a ``push`` (bolts with their nominal
    strength, no loads, every increment printed)."""
    path = Path(path)
    num = numbering(m)
    cuts = ((num.left, -m.beam_x), (num.right, m.beam_x))
    points = {i: (x, 0.0, 0.0) for ids, x in cuts for i in ids}
    ends = [("BEAMLEFT", m.beam_ends[0], num.left), ("BEAMRIGHT", m.beam_ends[1], num.right)]
    with path.open("w") as f:
        write_joint(f, m, num, points, ends, "chevron braces",
                    None if push is not None else method)
        f.write(f"*BOUNDARY\n{num.left[0]}, 1, 3\n{num.right[0]}, 2, 3\n")
        for _, rot in (num.left, num.right):
            f.write(f"{rot}, 1, 1\n{rot}, 3, 3\n")
        _set(f, "LATERAL", m.lateral)
        f.write("*BOUNDARY\nLATERAL, 2, 2\n")
        for _, turn, control in num.braces.values():
            f.write(f"{turn}, 1, 1\n{turn}, 3, 3\n{control}, 2, 3\n")
        _set(f, "JOINTS", sorted({v for w in m.welds for q in w.pairs for v in q}
                                 | {v for b in m.bolts for v in (b.a, b.b)}))
        if m.contacts:
            _set(f, "CONTACTS", sorted({v for c in m.contacts for v in c[:2]}))
        _set(f, "ENDS", [*num.left, *num.right, *[v for q in num.braces.values() for v in q]])
        _set(f, "BEAMAXIS", m.beam_axis)
        f.write(f"*STEP, NLGEOM, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
                "8, 10, 9, 30, 15, 4, 0, 10\n")
        every = ""
        if push is None:
            left, right, axial = end_moments(joint, forces, m.beam_x)
            loads = [(num.braces[f"{role}.{side}"][2], 1, P) for role, _ in joint.gussets()
                     for side, P in zip(("right", "left"), forces.of(role), strict=True)]
            loads += [(num.left[1], 2, left), (num.right[1], 2, -right), (num.right[0], 1, axial)]
            f.write("*CLOAD\n")
            for node, dof, v in loads:
                if abs(v) > 1e-9:
                    f.write(f"{node}, {dof}, {v:.6e}\n")
        else:
            f.write("*BOUNDARY\n")
            for role, amount in push.amounts.items():
                f.write(f"{num.braces[role][2]}, 1, 1, {amount:.6e}\n")
            every = ", FREQUENCY=1"
        f.write(f"*NODE PRINT, NSET=JOINTS{every}\nU\n*NODE PRINT, NSET=ENDS{every}\nU, RF\n"
                f"*NODE PRINT, NSET=BEAMAXIS{every}\nU\n")
        if m.contacts:
            f.write("*NODE PRINT, NSET=CONTACTS\nU\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- results
def edge_profile(u: dict, m: CHModel, role: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(position, length, force (n, 3)) of the stations of the edge of a gusset on the beam:
    the force of the gusset on the beam [N]."""
    w = next(w for w in m.welds if w.group == f"{role}.beam")
    F = np.zeros((len(w.position), 3))
    np.add.at(F, w.station, weld_pair_forces(u, m, w))
    return w.position, w.lengths, F


def edge_forces_fem(u: dict, m: CHModel, joint: ChevronJoint, role: str, method: Method | None
                    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(x, moment arm from the flange, force (n, 3)) of the forces of a gusset on the beam:
    those of the stations of its fillets, or of its bolts to the angles."""
    if dict(joint.gussets())[role].angles is None:
        x, _, F = edge_profile(u, m, role)
        return x, np.zeros(len(x)), F
    rows = [(b.point[0], abs(b.point[2]) - joint.beam.d / 2, -f)
            for (f, _, _), b in zip(plane_forces(u, m, method), m.bolts, strict=True)
            if b.group == f"{role}.beam_link"]
    x, arm, F = zip(*rows, strict=True)
    return np.array(x), np.array(arm), np.array(F)


def interface_results(u: dict, m: CHModel, joint: ChevronJoint, method: Method | None
                      ) -> dict[str, dict[str, float]]:
    """``N``, ``V`` and ``M`` on the edge of each gusset with the signs of
    :func:`openconex.connections.bracing.chevron.edge_forces`, and the normal force of its
    ``left`` and ``right`` halves."""
    out = {}
    for role, g in joint.gussets():
        sign = 1.0 if role == "upper" else -1.0
        x, arm, F = edge_forces_fem(u, m, joint, role, method)
        normal = sign * F[:, 2]
        xc = g.contact[0]
        half = np.where(np.abs(x - xc) < 1e-3, 0.5, (x > xc).astype(float))
        out[role] = {"N": float(normal.sum()), "V": float(F[:, 0].sum()),
                     "M": float((normal * (x - xc) - F[:, 0] * arm).sum()),
                     "right": float(normal @ half), "left": float(normal @ (1.0 - half))}
    return out


def read_result(base: Path, m: CHModel, joint: ChevronJoint, run,
                method: Method = Method.LRFD) -> ARFemResult:
    """Results of a combination; the displacements of the braces are measured from the axis
    of the beam at the work point."""
    from openfemconex.results import read_dat

    res = read_joint(base, m, numbering(m), run, method,
                     lambda u: interface_results(u, m, joint, method))
    axis = read_dat(base.with_suffix(".dat")).get("displacements/BEAMAXIS", {})
    if axis:
        moved = np.mean([axis[i] for i in m.beam_axis], axis=0)
        for who, (ex, ez) in m.brace_axes.items():
            res.axial[who] -= float(moved[0] * ex + moved[2] * ez)
    return res


def solve_combination(joint: ChevronJoint, combo, workdir: str | Path, *,
                      ed: Edition = CURRENT, fast: bool = False, size: float | None = None,
                      settings=None, **options) -> list[ARFemSide]:
    """Solve one combination (``chevron_project.Combination``) with CalculiX. For the
    ``options`` see :func:`.ar_fem.solve_model`."""
    if not combo.any_load():
        return []
    forces = combo.fem_forces()
    if combo.capacity:
        joint = expected_joint(joint)
    return solve_model(
        lambda: build_model(joint, _size(size, settings), fast), combo, workdir,
        lambda path, m: write_inp(path, m, joint, forces, method=combo.method),
        lambda base, m, run: read_result(base, m, joint, run, combo.method),
        lambda res, m, limit: fem_checks(joint, res, m, ed, combo.name, combo.method, limit),
        **options)


def interface_comparison(joint: ChevronJoint, forces: ChevronForces, res: ARFemResult,
                         method: Method = Method.LRFD) -> list[tuple[str, str, float, float]]:
    """(gusset, component, analytic, FEM) of the edge of each gusset at the beam: ``V``,
    ``N``, ``M`` and the normal force of its ``left`` and ``right`` halves."""
    out = []
    for role, e in edge_forces(joint, forces, method).items():
        halves = {"right": 0.0, "left": 0.0}
        for a, b, n in e.segments():
            halves["left"] += n * max(min(b, e.xc) - a, 0.0)
            halves["right"] += n * max(b - max(a, e.xc), 0.0)
        values = {"V": e.V, "N": e.N, "M": e.M, **halves}
        out += [(role, k, float(values[k]), res.interfaces[role][k])
                for k in ("V", "N", "M", "left", "right")]
    return out
