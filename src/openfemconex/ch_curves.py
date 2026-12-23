# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Force-displacement curves of the chevron braces, from the CalculiX model of
:mod:`.ch_fem`.

The two braces of a gusset work together: one pulls while the other pushes. Each run moves
the ends of both by the same amount along their axes, one in tension and the other in
compression, with no other load, and gives a curve for each brace. When the left brace
repeats the right one a single run is enough; otherwise each brace is pulled in turn.

The displacement is that of the joint: the motion of the beam axis at the work point and the
elastic stretch of the brace segment are taken out. As in :mod:`.ar_curves`, the curves
describe the behaviour, with nominal strengths: they are not a design strength.
"""

from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
from openconex.connections.bracing.brace import steel_grade
from openconex.connections.bracing.chevron import ChevronForces, ChevronJoint
from openconex.units import Kind

from openfemconex.ar_curves import (
    COMPRESSION,
    DISPLACEMENT,
    INCREMENT,
    TENSION,
    ARCurve,
    _bolt_ratio,
    _stiffness,
    weld_ratio,
)
from openfemconex.ar_fem import _size, solve_deck, write_vtu
from openfemconex.ch_fem import Push, build_model, numbering, write_inp
from openfemconex.ch_mesh import CHModel
from openfemconex.model import E_STEEL

__all__ = ["curve_blocks", "curve_title", "run_keys", "run_title", "solve_run"]

WELDED = 8.0
"""Displacement of the runs of welded braces [mm]; bolts need more to reach their limit."""
OTHER = {"right": "left", "left": "right"}


def run_keys(joint: ChevronJoint) -> list[str]:
    """Runs of a joint, ``<role>.<brace in tension>``."""
    out = []
    for role, g in joint.gussets():
        right, left = (replace(b, face="") for b in (g.right, g.left))
        twin = right == left and math.isclose(g.right_edge, g.left_edge)
        out += [f"{role}.right"] + ([] if twin else [f"{role}.left"])
    return out


def run_title(key: str) -> str:
    """Spanish name of a run."""
    return {"lower.right": "Curva de la cartela inferior, arriostre derecho en tracción",
            "lower.left": "Curva de la cartela inferior, arriostre izquierdo en tracción",
            "upper.right": "Curva de la cartela superior, arriostre derecho en tracción",
            "upper.left": "Curva de la cartela superior, arriostre izquierdo en tracción"}[key]


def curve_title(key: str) -> str:
    """Spanish name of the curve of a brace, ``<role>.<side>.<tension, compression>``."""
    role, side, way = key.split(".")
    where = "inferior" if role == "lower" else "superior"
    which = "derecho" if side == "right" else "izquierdo"
    return (f"Arriostre {where} {which} "
            + ("en tracción" if way == TENSION else "en compresión"))


def read_run(dat: Path, m: CHModel, joint: ChevronJoint, key: str) -> dict[str, dict]:
    """Points of the two curves of a run, by key, and the state of the bolts and fillets."""
    from openfemconex.results import read_dat_history

    num = numbering(m)
    role, side = key.split(".")
    g = dict(joint.gussets())[role]
    joints = read_dat_history(dat, "displacements/JOINTS")
    ends = read_dat_history(dat, "displacements/ENDS")
    forces = read_dat_history(dat, "forces/ENDS")
    axis = read_dat_history(dat, "displacements/BEAMAXIS")
    out = {}
    for name, way, sign in ((side, TENSION, 1.0), (OTHER[side], COMPRESSION, -1.0)):
        brace = g.right if name == "right" else g.left
        area = brace.section.area
        who = f"{role}.{name}"
        ref, _, control = num.braces[who]
        ex, ez = m.brace_axes[who]
        points, sideways = [(0.0, 0.0)], [0.0]
        for (_, ue), (_, rf), (_, ub) in zip(ends, forces, axis, strict=False):
            moved = np.mean([ub[i] for i in m.beam_axis], axis=0)
            F = float(rf[control][0])
            x = sign * (float(ue[control][0]) - float(moved[0] * ex + moved[2] * ez)
                        - F * m.brace_lengths[who] / (E_STEEL * area))
            points.append((x, sign * F))
            sideways.append(float(ue[ref][1]))
        out[f"{who}.{way}"] = {
            "points": points, "sideways": sideways,
            "reference": steel_grade(brace.grade, joint.library).Fy * area}
    n = len(points)
    bolt = [0.0, *(_bolt_ratio(u, m) for _, u in joints)][:n]
    weld = [0.0, *(weld_ratio(u, m) for _, u in joints)][:n]
    return {k: {**v, "bolt": bolt, "weld": weld} for k, v in out.items()}


def solve_run(joint: ChevronJoint, key: str, workdir: str | Path, *, ccx: str | None = None,
              threads: int | None = None, reuse: bool = True, cancel=None, progress=None,
              fast: bool = False, size: float | None = None, settings=None,
              started=None) -> list[ARCurve]:
    """Solve one run (see :func:`run_keys`): the curves of its two braces."""
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_model(joint, _size(size, settings), fast)
    role, side = key.split(".")
    amount = DISPLACEMENT if m.bolts else WELDED
    push = Push({f"{role}.{side}": amount, f"{role}.{OTHER[side]}": -amount})
    stem = file_stem(f"curva {key}")
    inp = workdir / f"{stem}.inp"
    if started is not None:
        started(run_title(key), workdir / f"{stem}.sta")
    run = solve_deck(
        inp, lambda path: write_inp(path, m, joint, ChevronForces(), push=push, initial=0.02,
                                    max_increment=INCREMENT, min_increment=1e-4),
        ccx=ccx, threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage("Leyendo los resultados")
    data = read_run(inp.with_suffix(".dat"), m, joint, key)
    inp.with_suffix(".json").write_text(json.dumps(data, indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return [ARCurve(k, converged=run.converged, vtu=vtu, **v) for k, v in data.items()]


# ------------------------------------------------------------------------- the report
def curve_blocks(curves: list[ARCurve], units, figures: dict[str, str] | None = None) -> list:
    """Report blocks of the curves; ``figures``: those of :func:`.ar_curves.curve_figures`,
    by gusset."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    if not curves:
        return []
    rows = [[tr(curve_title(c.key)), fmt(c.y_u, Kind.FORCE, units), tr(c.limit),
             fmt(c.x_u, Kind.LENGTH, units),
             f"{c.y_u / c.reference:.2f}" if c.reference > 0 else "—", _stiffness(c, units),
             fmt(abs(c.sideways[-1]), Kind.LENGTH, units)] for c in curves]
    out: list = [
        ("h2", "Curvas fuerza-desplazamiento de los arriostres"),
        ("p", "Los dos arriostres de cada cartela a la vez, uno tirado y el otro empujado la misma "
              "distancia, hasta pasar la resistencia de la unión y sin factores: describe el "
              "comportamiento, no la resistencia de diseño. El desplazamiento es el de la unión: "
              "descuenta el alargamiento elástico del tramo de arriostre y el movimiento del eje "
              "de la viga. K_i (la secante a un tercio de P_u) da el resorte axial de la unión "
              "para el modelo de la estructura.", "note"),
        ("table", ["Curva", "P_u", "Límite", "Desplazamiento en P_u", "P_u / F_y A_g",
                   "Rigidez K_i", "Desplazamiento lateral final"], rows, set())]
    for role, title in (("lower", "Cartela inferior"), ("upper", "Cartela superior")):
        if role in (figures or {}):
            out.append(("figs", title, [(title, figures[role])], False))
    if any(not c.converged for c in curves):
        out.append(("p", "Una curva que se detuvo antes del final previsto termina en el último "
                         "incremento resuelto.", ""))
    return out
