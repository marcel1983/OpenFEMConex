# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a truss joint whose chord is spliced at the gusset, and its curves.

The bolts, fillets, contacts and most checks are those of :mod:`.gj_fem`; the mesh is that of
:mod:`.gj_splice_mesh`. The joint is a segment of the chord in equilibrium with the truss:

* the outer cut of each piece takes its axial force, shear and moment, by statics
  (``piece_actions`` of the engine: the moment left at the node goes by halves to both pieces).
  The left one is pinned and the right one is held across the chord: those supports only close
  the equilibrium;
* each member is loaded at the end of its segment, as in :mod:`.gj_fem`, and the load applied at
  the node goes on the gusset there;
* the cuts do not move sideways nor twist. The gusset may;
* the ends of both pieces do not touch: the gusset and the plate carry the whole chord.

The curve pulls, or pushes, the two pieces along the chord with no other load.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.bracing.brace import steel_grade
from openconex.connections.truss.chord_splice import (
    SplicedChordJoint,
    _axes,
    cut_forces,
    piece_actions,
)
from openconex.connections.truss.gusset_joint import AngleChord, GussetJointForces
from openconex.core.checks import CheckResult
from openconex.core.loads import Method

from openfemconex.ar_curves import COMPRESSION, TENSION, _bolt_ratio
from openfemconex.ar_fem import (
    CJP,
    SMOOTH,
    ARFemResult,
    ARFemSide,
    _named,
    _size,
    plane_forces,
    read_joint,
    solve_deck,
    solve_model,
    weld_line,
    weld_pair_forces,
    write_joint,
    write_vtu,
)
from openfemconex.checks import CURRENT, Edition, fillet_weld_line, rod_combined
from openfemconex.gj_fem import (
    _bolts,
    _groove_check,
    _ids,
    axis_motion,
    chord_weld_line,
    member_checks,
)
from openfemconex.gj_splice_mesh import (
    PLATE,
    SpliceModel,
    build_model,
    plate_group,
    stations,
    web_group,
)
from openfemconex.model import E_STEEL
from openfemconex.shear_tab_fem import STRAIN_LIMIT, _strain
from openfemconex.splice_fem import _set
from openfemconex.verdict import unconverged

__all__ = ["CHORD", "SpliceFemResult", "build_model", "comparison", "end_actions",
           "fem_checks", "numbering", "read_result", "read_run", "solve_combination",
           "solve_run", "write_inp"]

P = "chord_splice"
CHORD = "chord"
"""Of the keys of the curves: ``chord.tension`` and ``chord.compression``."""
STRETCH = 10.0
"""Displacement of one piece from the other aimed at in a curve [mm]."""


@dataclass
class SpliceFemResult(ARFemResult):
    plate: float = 0.0
    """Force of the plate across the cut, tension positive [N]."""
    plate_bolts: dict[str, list[tuple[float, float]]] = field(default_factory=dict)
    """(tension, shear) of each bolt of the plate, by piece."""


@dataclass
class Numbering:
    """Extra nodes of the deck, after those of the mesh and the auxiliary ones."""

    chord: dict[str, tuple[int, int]]
    """Reference and rotation of the outer cut of each piece."""
    braces: dict[str, tuple[int, int, int]]
    blocks: int


def numbering(m: SpliceModel) -> Numbering:
    n = len(m.nodes)
    k = n + 5
    braces = {}
    for role in m.brace_ends:
        braces[role] = (k, k + 1, k + 2)
        k += 3
    return Numbering({"left": (n + 1, n + 2), "right": (n + 3, n + 4)}, braces, k)


# ------------------------------------------------------------------------- statics
def end_actions(joint: SplicedChordJoint, f: GussetJointForces, m: SpliceModel
                ) -> dict[str, tuple[float, float, float]]:
    """(force along x, force along z, moment about y) on the outer cut of each piece."""
    # the engine turns from x to z and a rotation about y goes from z to x
    return {side: (a.H, a.W, -a.moment(m.beam_points[side]))
            for side, a in piece_actions(joint, f)[0].items()}


# ------------------------------------------------------------------------- the deck
def write_inp(path: str | Path, m: SpliceModel, joint: SplicedChordJoint,
              forces: GussetJointForces, *, method: Method = Method.LRFD, increments: int = 300,
              initial: float = 0.1, max_increment: float = 0.2, min_increment: float = 1e-5,
              stretch: float | None = None) -> Path:
    """The CalculiX deck of one combination or, with ``stretch``, of a curve: the displacement
    of the outer cut of the right piece along x (bolts with their nominal strength, no loads,
    every increment printed)."""
    path = Path(path)
    num, node = numbering(m), joint.chord_left.chord.e
    points = {i: (m.beam_points[s][0], 0.0, node + m.beam_points[s][1])
              for s, ids in num.chord.items() for i in ids}
    ends = [(f"CHORD{s.upper()}", m.beam_ends[s], num.chord[s]) for s in m.beam_ends]
    (left, turn_left), (right, turn_right) = num.chord["left"], num.chord["right"]
    with path.open("w") as f:
        write_joint(f, m, num, points, ends, "truss joint with a spliced chord",
                    None if stretch is not None else method)
        f.write(f"*BOUNDARY\n{left}, 1, 3\n{right}, 2, 3\n")
        for rot in (turn_left, turn_right):
            f.write(f"{rot}, 1, 1\n{rot}, 3, 3\n")
        for _, turn, control in num.braces.values():
            f.write(f"{turn}, 1, 1\n{turn}, 3, 3\n{control}, 2, 3\n")
        _set(f, "JOINTS", sorted({v for w in m.welds for q in w.pairs for v in q}
                                 | {v for b in m.bolts for v in (b.a, b.b)}))
        if m.contacts:
            _set(f, "CONTACTS", sorted({v for c in m.contacts for v in c[:2]}))
        _set(f, "ENDS", [*[v for q in num.chord.values() for v in q],
                         *[v for q in num.braces.values() for v in q]])
        _set(f, "CHORDAXIS", [i for i, _ in m.axis])
        f.write(f"*STEP, NLGEOM, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
                "8, 10, 9, 30, 15, 4, 0, 10\n")
        every = ""
        if stretch is None:
            loads = [(num.braces[side][2], 1, forces.of(side)) for side in num.braces]
            for side, (H, W, M) in end_actions(joint, forces, m).items():
                ref, rot = num.chord[side]
                loads += [(ref, 1, H), (ref, 3, W), (rot, 2, M)]
            loads += [(i, dof, w * F) for dof, F in ((1, forces.load_axial),
                                                     (3, forces.load_normal))
                      for i, w in m.axis]
            f.write("*CLOAD\n")
            for node_, dof, v in loads:
                if abs(v) > 1e-9:
                    f.write(f"{node_}, {dof}, {v:.6e}\n")
        else:
            f.write(f"*BOUNDARY\n{right}, 1, 1, {stretch:.6e}\n")
            every = ", FREQUENCY=1"
        f.write(f"*NODE PRINT, NSET=JOINTS{every}\nU\n*NODE PRINT, NSET=ENDS{every}\nU, RF\n"
                f"*NODE PRINT, NSET=CHORDAXIS{every}\nU\n")
        if m.contacts:
            f.write("*NODE PRINT, NSET=CONTACTS\nU\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- results
def _plate_of(group: str) -> bool:
    return group.endswith(".plate")


def _rows(u: dict, m: SpliceModel, method: Method | None
          ) -> dict[str, list[tuple[np.ndarray, np.ndarray]]]:
    """(point, force of the piece on the gusset or on the plate) by group of fasteners."""
    out: dict[str, list[tuple[np.ndarray, np.ndarray]]] = {}
    for (force, _, _), b in zip(plane_forces(u, m, method), m.bolts, strict=True):
        if b.group.startswith("chord_"):
            out.setdefault(b.group, []).append((np.asarray(b.point), force))
    chord = np.unique(np.concatenate([p.cells.ravel() for p in m.parts if p.kind == "beam"]))
    for w in m.welds:
        first = w.pairs[0][0]
        group = w.group
        if group == CJP:  # the only grooves of the model are those of the stems of a WT
            group = web_group("left" if w.line == 0 else "right")
        if not group.startswith("chord_"):
            continue
        sign = 1.0 if np.isin(first, chord) else -1.0
        for (i, _), force in zip(w.pairs, sign * weld_pair_forces(u, m, w), strict=True):
            out.setdefault(group, []).append((m.nodes[i - 1], force))
    return out


def _piece_forces(joint: SplicedChordJoint, rows: dict, pressed: dict[str, np.ndarray]
                  ) -> dict[str, dict[str, float]]:
    """Force of each piece on the rest along (``N``) and across (``V``) its axis, and what of
    ``N`` goes to the plate (``F``)."""
    out = {}
    for side in joint.pieces:
        ax = _axes(joint, side)
        d, n = np.array([ax.d[0], 0.0, ax.d[1]]), np.array([ax.n[0], 0.0, ax.n[1]])
        total = {k: sum((f for _, f in rows.get(g, [])), np.zeros(3))
                 for k, g in (("web", web_group(side)), ("plate", plate_group(side)))}
        plate = total["plate"] + pressed[side]
        both = total["web"] + plate
        out[side] = {"N": float(both @ d), "V": float(both @ n), "F": float(plate @ d)}
    return out


def _pressed(joint: SplicedChordJoint, u: dict, m: SpliceModel) -> dict[str, np.ndarray]:
    """Push of the outstanding legs of each piece on the plate, with the smooth law of the gaps
    of CalculiX, which also pull a little when they are open."""
    out = {side: np.zeros(3) for side in joint.pieces}
    zero, width = np.zeros(3), math.pi * SMOOTH
    for i, g, axis, sign, k, _ in m.contacts:
        if axis == 1:  # the faces of the gusset
            continue
        n = np.array(axis) if isinstance(axis, tuple) else np.eye(3)[axis]
        du = np.asarray(u.get(i, zero))[:3] - np.asarray(u.get(g, zero))[:3]
        closed = -sign * float(du @ n)
        push = k * closed * (0.5 + math.atan(closed / width) / math.pi)
        out["left" if m.nodes[i - 1][0] < joint.cut else "right"] -= sign * push * n
    return out


def _bolt_pulls(u: dict, m: SpliceModel, method: Method | None
                ) -> dict[str, list[tuple[float, float]]]:
    out: dict[str, list[tuple[float, float]]] = {}
    for (force, _, axial), b in zip(plane_forces(u, m, method), m.bolts, strict=True):
        if _plate_of(b.group):
            n = b.directions[b.axis]
            shear = force - (force @ n) * n
            out.setdefault(b.group, []).append((max(float(axial), 0.0),
                                                float(np.linalg.norm(shear))))
    return out


def read_result(base: Path, m: SpliceModel, joint: SplicedChordJoint, run,
                method: Method = Method.LRFD) -> SpliceFemResult:
    from openfemconex.results import read_dat

    dat = read_dat(base.with_suffix(".dat"))
    pressed = _pressed(joint, dat.get("displacements/CONTACTS", {}), m)
    res = read_joint(base, m, numbering(m), run, method,
                     lambda u: _piece_forces(joint, _rows(u, m, method), pressed))
    u = dat.get("displacements/JOINTS", {})
    for group in [g for g in res.welds if g.endswith(".web")]:
        lines = [chord_weld_line(u, m, w) for w in m.welds if w.group == group]
        res.welds[group] = max(lines, key=lambda q: math.hypot(*q))
    moved = axis_motion(dat.get("displacements/CHORDAXIS", {}), m)
    for who, (ex, ez) in m.brace_axes.items():
        res.axial[who] -= float(moved[0] * ex + moved[2] * ez)
    plate = [v["F"] for v in res.interfaces.values()]
    return SpliceFemResult(**res.to_dict(), plate=sum(plate) / len(plate),
                           plate_bolts=_bolt_pulls(u, m, method))


def comparison(joint: SplicedChordJoint, f: GussetJointForces, res: SpliceFemResult
               ) -> list[tuple[str, str, float, float]]:
    """(piece or ``plate``, component, calculation, FEM). Statics alone gives the forces of the
    pieces; that of the plate is the one of the section at the cut (NCHRP 12-84)."""
    out = []
    for side, a in piece_actions(joint, f)[0].items():
        ax = _axes(joint, side)
        for key, e in (("N", ax.d), ("V", ax.n)):
            out.append((side, key, a.H * e[0] + a.W * e[1], res.interfaces[side][key]))
    if joint.plate is not None:
        area = joint.plate.width * joint.plate.thickness
        found = [x.stress(x.plate) * area for x in cut_forces(joint, f) if x.plate is not None]
        out.append((PLATE, "F", max(found, key=abs), res.plate))
    return out


# ------------------------------------------------------------------------- checks
def _own(part: str, key: str) -> tuple[str, str]:
    where = f"{P}.{part}" if part else P
    return f"{where}.fem_{key}", f"check.{P}.fem_{key}"


def _chord_checks(joint: SplicedChordJoint, res: SpliceFemResult, m: SpliceModel, ed: Edition,
                  label: str, method: Method) -> list[CheckResult]:
    out = []
    for group in res.bolts:
        if not group.startswith("chord_"):
            continue
        part, what = group.split(".")
        out.append(_named(_bolts(res, m, group, ed, label, method),
                          _own(part, f"{what}_bolts")))
        if what == "plate":
            pull, shear = max(res.plate_bolts[group])
            b = next(b for b in m.bolts if b.group == group)
            r = rod_combined(pull, shear, b.d, b.Fnt, b.Fnv, 0.0, ed, method, label)
            r = r.model_copy(update={"clause": r.clause.split(";")[0] + "; FEM"})
            out.append(_named(r, _own(part, "plate_bolts_tension")))
    for group, line in res.welds.items():
        if not group.startswith("chord_"):
            continue
        part, what = group.split(".")
        w = next(w for w in m.welds if w.group == group)
        if what == "web" and not isinstance(joint.chord_left.chord, AngleChord):
            r = _groove_check(joint.base, line, w.size, w.FEXX, ed, label, method)
        else:
            r = fillet_weld_line(*line, w.size, w.FEXX, 1, ed, method, label)
        out.append(_named(r, _own(part, f"{what}_weld")))
    return out


STRAINS = {"beam": "chord", "joint.gusset": "gusset", "chord_plate.link": "plate"}


def fem_checks(joint: SplicedChordJoint, res: SpliceFemResult, m: SpliceModel,
               ed: Edition = CURRENT, combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    """Bolts, welds and plastic strain of every part, and the load that was reached."""
    label = f"{combo} · FEM"
    out = _chord_checks(joint, res, m, ed, label, method)
    out += member_checks(res, m, ed, label, method)
    for key, strain in res.peeq.items():
        who, _, kind = key.rpartition(".")
        ids = _own("", f"{STRAINS[key]}_strain") if key in STRAINS \
            else _ids(who, f"{kind}_strain")
        out.append(_named(_strain(ids[0], strain, strain_limit, label), ids))
    if not res.converged:
        out.append(unconverged(f"{P}.fem_converged", res.fraction, label, method))
    return out


# ------------------------------------------------------------------------- solve
def solve_combination(joint: SplicedChordJoint, combo, workdir: str | Path, *,
                      ed: Edition = CURRENT, fast: bool = False, size: float | None = None,
                      settings=None, **options) -> list[ARFemSide]:
    """Solve one combination (``gusset_joint_project.Combination``) with CalculiX. For the
    ``options`` see :func:`.ar_fem.solve_model`."""
    if not combo.any_load():
        return []
    forces = combo.forces(joint)
    return solve_model(
        lambda: build_model(joint, _size(size, settings), fast), combo, workdir,
        lambda path, m: write_inp(path, m, joint, forces, method=combo.method),
        lambda base, m, run: read_result(base, m, joint, run, combo.method),
        lambda res, m, limit: fem_checks(joint, res, m, ed, combo.name, combo.method, limit),
        **options)


# ------------------------------------------------------------------------- curves
def _weld_ratio(u: dict, m: SpliceModel) -> float:
    """Largest force of a fillet, or of a PJP groove of a WT, over its nominal strength."""
    worst = 0.0
    for w in m.welds:
        if w.group == CJP:
            continue
        web = w.group.endswith(".web")
        normal, shear = (chord_weld_line if web else weld_line)(u, m, w)
        r = math.hypot(normal, shear)
        if r <= 0:
            continue
        # the grooves are tied by the nodes of the gusset, one line for each piece
        groove = web and len({v.line for v in m.welds if v.group == w.group}) == 1
        kd = 1.0 + 0.5 * math.sin(math.atan2(normal, shear)) ** 1.5
        rn = 0.6 * w.FEXX * w.size if groove else 0.6 * w.FEXX * kd * w.size / math.sqrt(2)
        worst = max(worst, r / rn)
    return worst


def read_run(dat: Path, m: SpliceModel, joint: SplicedChordJoint, sign: float) -> dict:
    """Points of the curve of a run and the state of its bolts and welds. The elastic stretch of
    both pieces beyond the gusset and the plate is taken out."""
    from openfemconex.results import read_dat_history

    num = numbering(m)
    ends = read_dat_history(dat, "displacements/ENDS")
    forces = read_dat_history(dat, "forces/ENDS")
    joints = read_dat_history(dat, "displacements/JOINTS")
    axis = read_dat_history(dat, "displacements/CHORDAXIS")
    right = num.chord["right"][0]
    flexible, strength = 0.0, math.inf
    for side, p in joint.pieces.items():
        area = p.chord.area
        ax, last = _axes(joint, side), stations(joint, side)[-1]
        length = math.dist(m.beam_points[side], ax.at(last, p.y))
        flexible += length / (E_STEEL * area)
        strength = min(strength, steel_grade(p.chord.grade, joint.library).Fy * area)
    points, sideways = [(0.0, 0.0)], [0.0]
    for (_, ue), (_, rf), (_, ua) in zip(ends, forces, axis, strict=False):
        F = float(rf[right][0])
        points.append((sign * (float(ue[right][0]) - F * flexible), sign * F))
        sideways.append(float(axis_motion(ua, m)[1]))
    n = len(points)
    return {"points": points, "sideways": sideways, "reference": strength,
            "bolt": [0.0, *(_bolt_ratio(u, m) for _, u in joints)][:n],  # type: ignore[arg-type]
            "weld": [0.0, *(_weld_ratio(u, m) for _, u in joints)][:n]}


def solve_run(joint: SplicedChordJoint, key: str, workdir: str | Path, *,
              ccx: str | None = None, threads: int | None = None, reuse: bool = True,
              cancel=None, progress=None, fast: bool = False, size: float | None = None,
              settings=None, started=None) -> list:
    """Solve one curve, ``chord.tension`` or ``chord.compression``."""
    from openfemconex.gj_curves import GJCurve, run_title
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    if key not in (f"{CHORD}.{TENSION}", f"{CHORD}.{COMPRESSION}"):
        raise ValueError(f"unknown curve: {key}")
    sign = 1.0 if key.endswith(TENSION) else -1.0
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_model(joint, _size(size, settings), fast)
    stem = file_stem(f"curva {key}")
    inp = workdir / f"{stem}.inp"
    if started is not None:
        started(run_title(key), workdir / f"{stem}.sta")
    run = solve_deck(
        inp, lambda path: write_inp(path, m, joint, GussetJointForces(), stretch=sign * STRETCH,
                                    initial=0.01, max_increment=0.05, min_increment=1e-4),
        ccx=ccx, threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage("Leyendo los resultados")
    data = read_run(inp.with_suffix(".dat"), m, joint, sign)
    inp.with_suffix(".json").write_text(json.dumps({key: data}, indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return [GJCurve(key, converged=run.converged, vtu=vtu, **data)]
