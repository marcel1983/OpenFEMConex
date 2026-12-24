# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the support of a truss against a column, and its curves.

The bolts, fillets, contacts and most checks are those of :mod:`.gj_fem` and :mod:`.ar_fem`; the
mesh is that of :mod:`.gj_column_mesh`.

* The members are loaded at the end of their segments, as in :mod:`.gj_fem`. One gusset takes
  them all, so the forces of its edge come from statics.
* The column is pinned at both ends of its segment, without its own axial force. When it ends at
  the joint, the nodes of its back flange (of both flanges, in a joint to the web) hold its
  upper end.
* With another truss on the other side of a web, the middle of the web does not move.

The curves pull one member and push another, as those of :mod:`.gj_curves`.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from openconex.connections.truss.column_gusset import TrussColumnGusset
from openconex.connections.truss.gusset_joint import GussetJointForces, edge_forces
from openconex.core.checks import CheckResult
from openconex.core.loads import Method

from openfemconex.ar_curves import DISPLACEMENT, INCREMENT
from openfemconex.ar_fem import (
    ARFemResult,
    ARFemSide,
    _named,
    _size,
    _tension_check,
    plane_forces,
    read_joint,
    solve_deck,
    solve_model,
    weld_pair_forces,
    write_joint,
    write_vtu,
)
from openfemconex.ch_curves import WELDED
from openfemconex.ch_fem import numbering
from openfemconex.checks import CURRENT, Edition, fillet_weld_line
from openfemconex.gj_column_mesh import (
    COLUMN_WELD,
    LINK,
    PLATE_WELD,
    SUPPORT,
    ColumnModel,
    build_model,
)
from openfemconex.gj_fem import Push, _bolts, axis_motion, edge_weld_line, member_checks
from openfemconex.shear_tab_fem import STRAIN_LIMIT, _strain
from openfemconex.splice_fem import _set
from openfemconex.verdict import unconverged

__all__ = ["build_model", "comparison", "fem_checks", "read_result", "runs",
           "solve_combination", "solve_run", "write_inp"]

P = "truss_column"
ROLES = {"left": "lower", "middle": "tie", "right": "upper"}
"""Names of the members in the keys of the curves; ``chord`` is there the spliced chord."""


# ------------------------------------------------------------------------- the deck
def write_inp(path: str | Path, m: ColumnModel, joint: TrussColumnGusset,
              forces: GussetJointForces, *, method: Method = Method.LRFD, increments: int = 300,
              initial: float = 0.1, max_increment: float = 0.2, min_increment: float = 1e-5,
              push: Push | None = None) -> Path:
    """The CalculiX deck of one combination, or of a ``push`` (bolts with their nominal
    strength, no loads, every increment printed)."""
    path = Path(path)
    num = numbering(m)
    (low, low_rot), (top, top_rot) = num.left, num.right
    points = {i: (0.0, 0.0, z) for ids, z in zip((num.left, num.right), m.beam_x, strict=True)
              for i in ids}
    ends = [("COLLOW", m.beam_ends[0], num.left), ("COLTOP", m.beam_ends[1], num.right)]
    with path.open("w") as f:
        write_joint(f, m, num, points, [q for q in ends if len(q[1])],
                    "support of a truss against a column", None if push is not None else method)
        f.write(f"*BOUNDARY\n{low}, 1, 3\n{low_rot}, 3, 3\n")
        if len(m.top_held):
            _set(f, "TOPHELD", m.top_held)
            f.write("*BOUNDARY\nTOPHELD, 1, 2\n")
        else:
            f.write(f"{top}, 1, 2\n{top_rot}, 3, 3\n")
        if len(m.web_fixed):
            _set(f, "WEBFIXED", m.web_fixed)
            f.write("*BOUNDARY\nWEBFIXED, 1, 1\n")
        for _, turn, control in num.braces.values():
            f.write(f"{turn}, 1, 1\n{turn}, 3, 3\n{control}, 2, 3\n")
        _set(f, "JOINTS", sorted({v for w in m.welds for q in w.pairs for v in q}
                                 | {v for b in m.bolts for v in (b.a, b.b)}))
        if m.contacts:
            _set(f, "CONTACTS", sorted({v for c in m.contacts for v in c[:2]}))
        _set(f, "ENDS", [v for q in num.braces.values() for v in q])
        _set(f, "CHORDAXIS", [i for i, _ in m.axis])
        f.write(f"*STEP, NLGEOM, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
                "8, 10, 9, 30, 15, 4, 0, 10\n")
        every = ""
        if push is None:
            f.write("*CLOAD\n")
            for side, ids in num.braces.items():
                if abs(forces.of(side)) > 1e-9:
                    f.write(f"{ids[2]}, 1, {forces.of(side):.6e}\n")
        else:
            f.write("*BOUNDARY\n")
            for side, amount in push.amounts.items():
                f.write(f"{num.braces[side][2]}, 1, 1, {amount:.6e}\n")
            every = ", FREQUENCY=1"
        f.write(f"*NODE PRINT, NSET=JOINTS{every}\nU\n*NODE PRINT, NSET=ENDS{every}\nU, RF\n"
                f"*NODE PRINT, NSET=CHORDAXIS{every}\nU\n")
        if m.contacts:
            f.write("*NODE PRINT, NSET=CONTACTS\nU\n")
        f.write("*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- results
def interface_results(u: dict, m: ColumnModel, joint: TrussColumnGusset, method: Method | None
                      ) -> dict[str, dict[str, float]]:
    """``N``, ``V`` and ``M`` on the edge of the gusset at the column, with the signs of
    :func:`openconex.connections.truss.gusset_joint.edge_forces`."""
    rows = [(b.point, -f) for (f, _, _), b in zip(plane_forces(u, m, method), m.bolts, strict=True)
            if b.group == LINK]
    for w in m.welds:
        if w.group in (COLUMN_WELD, PLATE_WELD):
            rows += [(m.nodes[a - 1], f) for (a, _), f in zip(
                w.pairs, weld_pair_forces(u, m, w), strict=True)]
    q, F = np.array([p for p, _ in rows]), np.array([f for _, f in rows])
    middle, x0 = (joint.top_edge - joint.bottom_edge) / 2, joint.axis + joint.setback
    arm = (q[:, 2] - middle) * F[:, 0] - (q[:, 0] - x0) * F[:, 2]
    return {"column": {"N": float(F[:, 0].sum()), "V": float(F[:, 2].sum()),
                       "M": float(arm.sum())}}


def read_result(base: Path, m: ColumnModel, joint: TrussColumnGusset, run,
                method: Method = Method.LRFD) -> ARFemResult:
    """Results of a combination; the displacements of the members are measured from the axis
    of the column at the node."""
    from openfemconex.results import read_dat

    res = read_joint(base, m, numbering(m), run, method,
                     lambda u: interface_results(u, m, joint, method))
    dat = read_dat(base.with_suffix(".dat"))
    u = dat.get("displacements/JOINTS", {})
    for w in m.welds:  # along the column the shear is the mean, as in the elastic method
        if w.group in (COLUMN_WELD, PLATE_WELD):
            res.welds[w.group] = edge_weld_line(u, m, w)
    moved = axis_motion(dat.get("displacements/CHORDAXIS", {}), m)
    for who, (ex, ez) in m.brace_axes.items():
        res.axial[who] -= float(moved[0] * ex + moved[2] * ez)
    return res


def comparison(joint: TrussColumnGusset, forces: GussetJointForces, res: ARFemResult
               ) -> list[tuple[str, float, float]]:
    """(component, statics, FEM) of the edge of the gusset at the column."""
    e = edge_forces(joint.joint, forces)
    return [(k, float(getattr(e, k)), res.interfaces["column"][k]) for k in ("N", "V", "M")]


# ------------------------------------------------------------------------- checks
WELDS = {COLUMN_WELD: "column_weld", PLATE_WELD: "plate_weld", LINK: "link_weld"}
STRAINS = {"column.link": "link", "column": "column"}


def _own(key: str) -> tuple[str, str]:
    return f"{P}.fem_{key}", f"check.{P}.fem_{key}"


def fem_checks(joint: TrussColumnGusset, res: ARFemResult, m: ColumnModel,
               ed: Edition = CURRENT, combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    """Bolts, welds and plastic strain of every part, and the load that was reached."""
    label = f"{combo} · FEM"
    out = member_checks(res, m, ed, label, method)
    if LINK in res.bolts:
        out.append(_named(_bolts(res, m, LINK, ed, label, method), _own("link_bolt")))
    if SUPPORT in res.bolts:
        out.append(_named(_bolts(res, m, SUPPORT, ed, label, method), _own("support_bolt")))
        bolt = next(b for b in m.bolts if b.group == SUPPORT)
        out.append(_named(_tension_check(SUPPORT, res.bolts[SUPPORT], bolt, ed, label, method),
                          _own("support_bolt_tension")))
    for group, key in WELDS.items():
        if group in res.welds:
            w = next(w for w in m.welds if w.group == group)
            out.append(_named(fillet_weld_line(*res.welds[group], w.size, w.FEXX, 1, ed, method,
                                               label), _own(key)))
    for key, strain in res.peeq.items():
        who, _, kind = key.rpartition(".")
        if key in STRAINS:
            ids = _own(f"{STRAINS[key]}_strain")
        elif kind == "gusset":
            ids = _own("gusset_strain")
        else:
            ids = f"gusset_joint.{who}.fem_{kind}_strain", f"check.gusset_joint.fem_{kind}_strain"
        out.append(_named(_strain(ids[0], strain, strain_limit, label), ids))
    if not res.converged:
        out.append(unconverged(f"{P}.fem_converged", res.fraction, label, method))
    return out


# ------------------------------------------------------------------------- solve
def solve_combination(joint: TrussColumnGusset, combo, workdir: str | Path, *,
                      ed: Edition = CURRENT, fast: bool = False, size: float | None = None,
                      settings=None, **options) -> list[ARFemSide]:
    """Solve one combination (``gusset_joint_project.Combination``) with CalculiX. For the
    ``options`` see :func:`.ar_fem.solve_model`."""
    from openfemconex.truss_end_project import _named as named_members

    if not combo.any_load():
        return []
    forces = combo.forces(joint)
    return solve_model(
        lambda: build_model(joint, _size(size, settings), fast), combo, workdir,
        lambda path, m: write_inp(path, m, joint, forces, method=combo.method),
        lambda base, m, run: read_result(base, m, joint, run, combo.method),
        lambda res, m, limit: named_members(joint, fem_checks(
            joint, res, m, ed, combo.name, combo.method, limit)),
        **options)


# ------------------------------------------------------------------------- curves
def runs(joint: TrussColumnGusset) -> dict[str, str]:
    """Key of each run and that of :func:`.gj_curves.runs`."""
    from openfemconex.gj_curves import runs as joint_runs

    return {f"{ROLES[side]}.{way}": key for key in joint_runs(joint.joint)
            for side, way in [key.split(".")]}


def solve_run(joint: TrussColumnGusset, key: str, workdir: str | Path, *, ccx: str | None = None,
              threads: int | None = None, reuse: bool = True, cancel=None, progress=None,
              fast: bool = False, size: float | None = None, settings=None,
              started=None) -> list:
    """Solve one run: the curves of its members."""
    from openfemconex.gj_curves import GJCurve, read_run, run_title
    from openfemconex.gj_curves import runs as joint_runs
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    inner = runs(joint)[key]
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_model(joint, _size(size, settings), fast)
    amount = DISPLACEMENT if m.bolts else WELDED
    push = Push({side: sign * amount for side, sign in joint_runs(joint.joint)[inner].items()})
    stem = file_stem(f"curva {key}")
    inp = workdir / f"{stem}.inp"
    if started is not None:
        started(run_title(key), workdir / f"{stem}.sta")
    run = solve_deck(
        inp, lambda path: write_inp(path, m, joint, GussetJointForces(), push=push, initial=0.02,
                                    max_increment=INCREMENT, min_increment=1e-4),
        ccx=ccx, threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage("Leyendo los resultados")
    data = {f"{ROLES[side]}.{way}": v for k, v in read_run(
        inp.with_suffix(".dat"), m, joint.joint, inner).items() for side, way in [k.split(".")]}
    inp.with_suffix(".json").write_text(json.dumps(data, indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return [GJCurve(k, converged=run.converged, vtu=vtu, **v) for k, v in data.items()]
