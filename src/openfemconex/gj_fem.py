# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the truss joints with a gusset plate, with a chord of two angles, of a
WT or of a rectangular HSS.

The bolts, fillets, contacts, bow of the gusset and most checks are those of the braces at a
beam-column joint (:mod:`.ar_fem`); the mesh is that of :mod:`.gj_mesh`. The joint is a
segment of the chord in equilibrium with the truss:

* each member is loaded at the end of its segment, along its centroidal axis; it moves
  freely sideways but does not turn out of plane nor twist;
* the left cut of the chord is pinned and the right one slides along the chord. Each one
  takes the moment of the chord there and the right one its axial force, by statics; the
  shears are the reactions. The moment of the members about the axis of the chord goes by
  halves to each side, as in the analytic checks;
* the load applied at the node goes on the section of the chord at the node, on its axis;
* the cuts of the chord do not move sideways nor twist. The node may;
* an HSS chord that ends next to the gusset, without forces there, is held at its other cut
  alone and its end is open.

The face of an HSS chord may not move into the tube, or out of it, more than 3 % of its width
(IIW, CIDECT), also where the moment of the gusset pushes one of its ends.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from openconex.connections.truss.gusset_joint import (
    GussetJoint,
    GussetJointForces,
    HSSChord,
    chord_right,
    edge_forces,
    node_moment,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.units import Kind

from openfemconex.ar_fem import (
    CJP,
    ARFemResult,
    ARFemSide,
    _bolt_check,
    _named,
    _size,
    plane_forces,
    read_joint,
    solve_model,
    weld_pair_forces,
    write_joint,
)
from openfemconex.ar_mesh import JointModel, Weld
from openfemconex.cb_fem import _fit_ends
from openfemconex.ch_fem import Push, numbering
from openfemconex.checks import CURRENT, Edition, _calc, fillet_weld_line
from openfemconex.gj_mesh import CHORD_BOLTS, CHORD_WELD, GJModel, build_model
from openfemconex.hj_fem import INDENTATION
from openfemconex.shear_tab_fem import STRAIN_LIMIT, _strain
from openfemconex.splice_fem import _set
from openfemconex.verdict import unconverged

__all__ = ["ARFemSide", "GJFemResult", "Push", "build_model", "cut_forces", "fem_checks",
           "indentation", "interface_comparison", "interface_results", "member_checks", "numbering",
           "open_end",
           "read_result", "solve_combination", "write_inp"]

P = "gusset_joint"


@dataclass
class GJFemResult(ARFemResult):
    indentation: float = 0.0
    """Largest movement of the face of an HSS chord with respect to its sides [mm]."""


# ------------------------------------------------------------------------- statics
def cut_forces(joint: GussetJoint, f: GussetJointForces, cuts: tuple[float, float]
               ) -> tuple[float, float, float]:
    """(moment at the left cut, moment at the right cut, axial force at the right cut) of
    the chord; moments positive when they compress the side of the gusset."""
    right, half = chord_right(joint, f), node_moment(joint, f) / 2
    left, x1 = cuts
    # the moment changes with the shear from the node to each cut
    return (f.chord.M + half + f.chord.V * left, right.M - half + right.V * x1, right.N)


def open_end(joint: GussetJoint, f: GussetJointForces | None) -> int:
    """-1 or +1: the side of an HSS chord that ends next to the gusset, without forces; 0 when
    the chord goes on to both sides (:func:`.hj_fem.open_side`)."""
    if f is None or not isinstance(joint.chord, HSSChord) or joint.chord.end is None:
        return 0
    scale = max((abs(f.of(s)) for s in joint.members), default=0.0) + 1.0
    for side, c in ((1, chord_right(joint, f)), (-1, f.chord)):
        if max(abs(c.N), abs(c.V)) < 1e-6 * scale and abs(c.M) < 1e-3 * scale:
            return side
    return 0


# ------------------------------------------------------------------------- the deck
def write_inp(path: str | Path, m: GJModel, joint: GussetJoint, forces: GussetJointForces, *,
              method: Method = Method.LRFD, increments: int = 300, initial: float = 0.1,
              max_increment: float = 0.2, min_increment: float = 1e-5,
              push: Push | None = None) -> Path:
    """The CalculiX deck of one combination, or of a ``push`` (bolts with their nominal
    strength, no loads, every increment printed)."""
    path = Path(path)
    num = numbering(m)
    cuts = (num.left, num.right)
    points = {i: (x, 0.0, 0.0) for ids, x in zip(cuts, m.beam_x, strict=True) for i in ids}
    ends = [("CHORDLEFT", m.beam_ends[0], num.left), ("CHORDRIGHT", m.beam_ends[1], num.right)]
    if m.open_end:
        del ends[0 if m.open_end < 0 else 1]
        held = num.right if m.open_end < 0 else num.left
    with path.open("w") as f:
        write_joint(f, m, num, points, ends, "truss joint with a gusset plate",
                    None if push is not None else method)
        if m.open_end:
            f.write(f"*BOUNDARY\n{held[0]}, 1, 3\n{held[1]}, 1, 3\n")
        else:
            f.write(f"*BOUNDARY\n{num.left[0]}, 1, 3\n{num.right[0]}, 2, 3\n")
            for _, rot in cuts:
                f.write(f"{rot}, 1, 1\n{rot}, 3, 3\n")
        for _, turn, control in num.braces.values():
            f.write(f"{turn}, 1, 1\n{turn}, 3, 3\n{control}, 2, 3\n")
        _set(f, "JOINTS", sorted({v for w in m.welds for q in w.pairs for v in q}
                                 | {v for b in m.bolts for v in (b.a, b.b)}))
        if m.contacts:
            _set(f, "CONTACTS", sorted({v for c in m.contacts for v in c[:2]}))
        _set(f, "ENDS", [*num.left, *num.right, *[v for q in num.braces.values() for v in q]])
        _set(f, "CHORDAXIS", [i for i, _ in m.axis])
        if len(m.face):
            _set(f, "FACE", sorted({int(i) for i in m.face.ravel()}))
        f.write(f"*STEP, NLGEOM, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
                "8, 10, 9, 30, 15, 4, 0, 10\n")
        every = ""
        if push is None:
            left, right, axial = cut_forces(joint, forces, m.beam_x)
            loads = [(num.braces[side][2], 1, forces.of(side)) for side in num.braces]
            if not m.open_end:  # the reactions of the cut that is held give them
                loads += [(num.left[1], 2, left), (num.right[1], 2, -right),
                          (num.right[0], 1, axial)]
            loads += [(i, dof, w * F) for dof, F in ((1, forces.load_axial),
                                                     (3, forces.load_normal))
                      for i, w in m.axis]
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
                f"*NODE PRINT, NSET=CHORDAXIS{every}\nU\n")
        if len(m.face):
            f.write(f"*NODE PRINT, NSET=FACE{every}\nU\n")
        if m.contacts:
            f.write("*NODE PRINT, NSET=CONTACTS\nU\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- results
def axis_motion(u: dict, m) -> np.ndarray:
    """Displacement of the axis of the chord at the node."""
    return sum((w * np.asarray(u.get(i, (0.0, 0.0, 0.0)))[:3] for i, w in m.axis), np.zeros(3))


def indentation(u: dict, m: GJModel) -> float:
    """Largest movement of the middle of a welded face of an HSS chord, along the gusset, with
    respect to the middle of the sides of the same section."""
    if not len(m.face) or not u:
        return 0.0
    z = np.array([[u[int(i)][2] for i in row] for row in m.face])
    return float(np.abs(z[:, 0] - z[:, 1:].mean(axis=1)).max())


def interface_results(u: dict, m: GJModel, joint: GussetJoint, method: Method | None
                      ) -> dict[str, dict[str, float]]:
    """``N``, ``V`` and ``M`` on the edge of the gusset at the chord, with the signs of
    :func:`openconex.connections.truss.gusset_joint.edge_forces`."""
    points, forces = [], []  # of the gusset on the chord
    for w in m.welds:
        if w.group in (CJP, CHORD_WELD):
            nodes = np.array([a for a, _ in w.pairs])
            # the welded edge is that of the gusset in a WT and that of the angles in a 2L
            sign = 1.0 if m.parts[0].cells.min() <= nodes[0] <= m.parts[0].cells.max() else -1.0
            points.append(m.nodes[nodes - 1])
            forces.append(sign * weld_pair_forces(u, m, w))
    rows = [(b.point, -f) for (f, _, _), b in zip(plane_forces(u, m, method), m.bolts, strict=True)
            if b.group == CHORD_BOLTS]
    if rows:
        points.append(np.array([p for p, _ in rows]))
        forces.append(np.array([f for _, f in rows]))
    q, F = np.vstack(points), np.vstack(forces)
    arm = (q[:, 0] - joint.middle_edge) * F[:, 2] - (q[:, 2] - joint.chord.e) * F[:, 0]
    return {"chord": {"N": float(F[:, 2].sum()), "V": float(F[:, 0].sum()),
                      "M": float(arm.sum())}}


def chord_weld_line(u: dict, m, w: Weld) -> tuple[float, float]:
    """(normal, shear) force per length of a weld line of the gusset at the chord [N/mm]: the
    mean along the weld, and across it the worst end of the line fitted to its stations.
    That is what the elastic method gives to a line along the chord; the rest of the elastic
    peak next to the loaded end of a long fillet is redistributed (AISC 360-22 J2.2b(d)).

    On an HSS the two fillets also push against each other across the gusset, because it keeps
    the face of the tube from turning between them: that pair carries no load of the joint and
    only the transverse force that both take in the same sense counts."""
    def stations(line: Weld) -> np.ndarray:
        out = np.zeros((len(line.position), 3))
        np.add.at(out, line.station, weld_pair_forces(u, m, line))
        return out

    q = stations(w)
    if len(getattr(m, "face", ())):
        other = next(v for v in m.welds if v.group == w.group and v.line == w.line ^ 1)
        q[:, 1] = (q[:, 1] + stations(other)[:, 1]) / 2
    return _along_and_across(w, q)


def _along_and_across(w: Weld, q: np.ndarray) -> tuple[float, float]:
    shear = float((q @ w.along).sum() / w.lengths.sum())
    rest = q - np.outer(q @ w.along, w.along)
    ends = np.array([_fit_ends(w.position, rest[:, k] / w.lengths, w.lengths) for k in range(3)])
    return float(max(np.linalg.norm(ends, axis=0))), abs(shear)


def edge_weld_line(u: dict, m, w: Weld) -> tuple[float, float]:
    """Like :func:`chord_weld_line`, for a line that stands for the fillets of both faces of the
    gusset (its edge at a column or at an end plate): the most loaded of the two. The plate that
    bends between its supports makes them push against each other as the face of an HSS does, so
    each takes half of the net transverse force."""
    F, lines = weld_pair_forces(u, m, w), []
    for share in (w.face, 1.0 - w.face):
        q = np.zeros((len(w.position), 3))
        np.add.at(q, w.station, F * np.reshape(share, (-1, 1)))
        lines.append(q)
    across = (lines[0][:, 1] + lines[1][:, 1]) / 2
    for q in lines:
        q[:, 1] = across
    return max((_along_and_across(w, q) for q in lines), key=lambda r: math.hypot(*r))


def read_result(base: Path, m: GJModel, joint: GussetJoint, run,
                method: Method = Method.LRFD) -> GJFemResult:
    """Results of a combination; the displacements of the members are measured from the axis
    of the chord at the node."""
    from openfemconex.results import read_dat

    res = read_joint(base, m, numbering(m), run, method,
                     lambda u: interface_results(u, m, joint, method))
    dat = read_dat(base.with_suffix(".dat"))
    lines = [chord_weld_line(dat.get("displacements/JOINTS", {}), m, w) for w in m.welds
             if w.group == CHORD_WELD]
    if lines:
        res.welds[CHORD_WELD] = max(lines, key=lambda q: math.hypot(*q))
    moved = axis_motion(dat.get("displacements/CHORDAXIS", {}), m)
    for who, (ex, ez) in m.brace_axes.items():
        res.axial[who] -= float(moved[0] * ex + moved[2] * ez)
    return GJFemResult(**res.to_dict(),
                       indentation=indentation(dat.get("displacements/FACE", {}), m))


def interface_comparison(joint: GussetJoint, forces: GussetJointForces, res: ARFemResult
                         ) -> list[tuple[str, float, float]]:
    """(component, statics, FEM) of the edge of the gusset at the chord. Statics alone gives
    them: they show that the model is in equilibrium with the loads."""
    e = edge_forces(joint, forces)
    return [(k, float(getattr(e, k)), res.interfaces["chord"][k]) for k in ("N", "V", "M")]


# ------------------------------------------------------------------------- checks
def _groove_check(joint: GussetJoint, line: tuple[float, float], throat: float, FEXX: float,
                  ed: Edition, combo: str, method: Method) -> CheckResult:
    """PJP grooves of a WT chord: the resultant on the throat, as the analytic check."""
    from openconex.kernel.design import WELD

    clause = f"{ed.aisc} J2.4, Tabla J2.5; FEM"
    c = _calc(method, combo)
    f = c.step("f", r"\text{FEM}", math.hypot(*line), Kind.FORCE_PER_LENGTH, "FEM")
    rn = c.step("r_n", "0.60 F_{EXX} E", 0.6 * FEXX * throat, Kind.FORCE_PER_LENGTH, clause,
                E=(throat, Kind.THICKNESS))
    return c.result("x", clause, f, c.available(rn, WELD, Kind.FORCE_PER_LENGTH, clause, "r_n"),
                    Kind.FORCE_PER_LENGTH)


def _face_check(chord: HSSChord, moved: float, combo: str, method: Method) -> CheckResult:
    clause = "FEM criterion (IIW, CIDECT: 3 %)"
    c = _calc(method, combo)
    demand = c.step(r"\delta", r"\text{FEM}", moved, Kind.LENGTH, "FEM")
    limit = c.step(r"\delta_{lim}", r"0.03\,B", INDENTATION * chord.shape.width, Kind.LENGTH,
                   clause)
    return c.result("x", clause, demand, limit, Kind.LENGTH)


def _ids(who: str, key: str) -> tuple[str, str]:
    """(check id, title id) of a check of a member or, without ``who``, of the joint."""
    return (f"{P}.{who}.fem_{key}" if who else f"{P}.fem_{key}"), f"check.{P}.fem_{key}"


def _bolts(res: ARFemResult, m: JointModel, group: str, ed: Edition, label: str,
           method: Method) -> CheckResult:
    """The most deformed bolt of a group."""
    same = [b for b in m.bolts if b.group == group]
    planes = sum(b.number == same[0].number for b in same)
    # the common check takes its name from a group of bolts of a brace
    return _bolt_check("x.brace", res.bolts[group], same[0], planes, ed, label, method)


def member_checks(res: ARFemResult, m: JointModel, ed: Edition, label: str, method: Method
                  ) -> list[CheckResult]:
    """Bolts and welds of the members."""
    out = []
    for group in res.bolts:
        if group.endswith(".brace"):
            out.append(_named(_bolts(res, m, group, ed, label, method),
                              _ids(group.split(".")[0], "brace_bolt")))
    for group, line in res.welds.items():
        if group.endswith(".brace"):
            w = next(w for w in m.welds if w.group == group)
            r = fillet_weld_line(*line, w.size, w.FEXX, 1, ed, method, label)
            out.append(_named(r, _ids(group.split(".")[0], "brace_weld")))
    return out


def fem_checks(joint: GussetJoint, res: ARFemResult, m: GJModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    """Bolts, welds and plastic strain of every part, and the load that was reached."""
    label = f"{combo} · FEM"
    out = member_checks(res, m, ed, label, method)
    if CHORD_BOLTS in res.bolts:
        out.append(_named(_bolts(res, m, CHORD_BOLTS, ed, label, method), _ids("", "chord_bolt")))
    if CHORD_WELD in res.welds:
        line = res.welds[CHORD_WELD]
        w = next(w for w in m.welds if w.group == CHORD_WELD)
        if getattr(joint.chord, "throat", 0.0) > 0:
            r = _groove_check(joint, line, w.size, w.FEXX, ed, label, method)
        else:
            r = fillet_weld_line(*line, w.size, w.FEXX, 1, ed, method, label)
        out.append(_named(r, _ids("", "chord_weld")))
    if isinstance(joint.chord, HSSChord) and isinstance(res, GJFemResult):
        out.append(_named(_face_check(joint.chord, res.indentation, label, method),
                          _ids("", "chord_indentation")))
    for key, strain in res.peeq.items():
        who, _, kind = key.rpartition(".")
        ids = _ids("", {"beam": "chord", "gusset": "gusset"}[kind] + "_strain") \
            if kind in ("beam", "gusset") else _ids(who, f"{kind}_strain")
        out.append(_named(_strain(ids[0], strain, strain_limit, label), ids))
    if not res.converged:
        out.append(unconverged(f"{P}.fem_converged", res.fraction, label, method))
    return out


# ------------------------------------------------------------------------- solve
def solve_combination(joint: GussetJoint, combo, workdir: str | Path, *, ed: Edition = CURRENT,
                      fast: bool = False, size: float | None = None, settings=None,
                      **options) -> list[ARFemSide]:
    """Solve one combination (``gusset_joint_project.Combination``) with CalculiX. For the
    ``options`` see :func:`.ar_fem.solve_model`."""
    if not combo.any_load():
        return []
    forces = combo.forces(joint)
    return solve_model(
        lambda: build_model(joint, _size(size, settings), fast,
                            open_end(joint, forces)), combo, workdir,
        lambda path, m: write_inp(path, m, joint, forces, method=combo.method),
        lambda base, m, run: read_result(base, m, joint, run, combo.method),
        lambda res, m, limit: fem_checks(joint, res, m, ed, combo.name, combo.method, limit),
        **options)
