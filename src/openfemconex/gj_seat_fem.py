# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the support of a truss on a seat, and its curves.

The bolts, fillets, contacts and most checks are those of :mod:`.gj_fem`; the mesh is that of
:mod:`.gj_seat_mesh`. The end of the truss stands on its support in contact, without friction:

* each member is loaded at the end of its segment, as in :mod:`.gj_fem`;
* the cut of the chord on the right takes its axial force, shear and moment, by statics, so
  that the reaction acts at the middle of the seat, as in the calculation. The members that
  take a part of the moment of the reaction have it at their cuts;
* a fixed seat passes the horizontal force through its bolts or anchors. In a **sliding** one
  the chord is held along its axis at the cut and the seat is pushed by the larger of that
  force and the friction, in the direction that adds to the moment;
* in **uplift** the cut of the chord is held across it: the bolts of a seat with one row are a
  hinge;
* the cut of the chord does not move sideways nor twist.

The curves push down, or lift, one member with the cut of the chord pinned.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from openconex.connections.truss.gusset_joint import GussetJointForces, _sum, edge_forces
from openconex.connections.truss.seat import (
    Reaction,
    SeatConcrete,
    SeatForces,
    TrussSeat,
    _anchor_checks,
    _shape,
    seat_joint_forces,
    seat_reaction,
)
from openconex.core.checks import CheckResult
from openconex.core.loads import Method

from openfemconex import gj_fem
from openfemconex.ar_curves import COMPRESSION, DISPLACEMENT, INCREMENT, TENSION
from openfemconex.ar_fem import (
    SMOOTH,
    ARFemSide,
    _named,
    _size,
    plane_forces,
    solve_deck,
    solve_model,
    write_joint,
    write_vtu,
)
from openfemconex.ch_curves import WELDED
from openfemconex.ch_fem import numbering
from openfemconex.checks import (
    CURRENT,
    Edition,
    concrete_bearing,
    fillet_weld_line,
    rod_combined,
)
from openfemconex.gj_fem import GJFemResult, Push, _bolts
from openfemconex.gj_seat_mesh import (
    BOLTS,
    COLUMN_WELD,
    PLATE_WELD,
    SLIDING,
    STIFFENER_WELD,
    SeatModel,
    build_model,
    level_of,
    up_of,
)
from openfemconex.shear_tab_fem import STRAIN_LIMIT, _strain
from openfemconex.splice_fem import _set

__all__ = ["SeatFemResult", "build_model", "comparison", "cut_actions", "fem_checks",
           "read_result", "runs", "solve_combination", "solve_run", "write_inp"]

P = "truss_seat"


@dataclass
class SeatFemResult(GJFemResult):
    reaction: float = 0.0
    """Of the support on the truss, compression positive: contact less the pull of the bolts
    [N]."""
    horizontal: float = 0.0
    """Of the bolts on the truss along the chord [N]."""
    centre: tuple[float, float] = (0.0, 0.0)
    """Resultant of the contact from the middle of the seat, along the chord and across it."""
    pressed: float = 0.0
    """Force of the contact [N]."""
    seat_bolts: list[tuple[float, float]] | None = None
    """(tension, shear) of each bolt of the seat [N]."""


# ------------------------------------------------------------------------- statics
@dataclass(frozen=True)
class Actions:
    """What the model takes besides the axial forces of its members, in its axes."""

    N: float
    V: float
    """Along x and z on the cut of the chord."""
    M: float
    """About y on that cut."""
    turns: dict[str, float]
    """About y on the cut of the members that take a part of the moment of the reaction."""
    push: float
    """On the seat along x, from the friction or the force of a seat that is not fixed."""
    uplift: bool


def _pushed(seat: TrussSeat, f: SeatForces, r: Reaction) -> float:
    """Force along the chord on the seat: the one that gives the moment of ``r``."""
    if seat.slide is None:
        return r.H
    largest = max(abs(r.H), r.friction)
    return max((largest, -largest), key=lambda H: abs(node_moment(seat, f, H)))


def node_moment(seat: TrussSeat, f: SeatForces, H: float) -> float:
    """Moment about the node of the members and of the reaction with a horizontal force H,
    counter-clockwise seen from the front."""
    j = seat.joint
    node = (0.0, -j.chord.e)
    _, w, m = _sum(j, GussetJointForces(f.left, f.middle, f.right), j.members, node)
    W = -(w - f.chord_shear)
    return m + seat.offset * W - (seat.level - node[1]) * H


def cut_actions(seat: TrussSeat, f: SeatForces, m: SeatModel) -> Actions:
    """Forces on the cut of the chord that leave the reaction at the middle of the seat."""
    r = seat_reaction(seat, f)
    H = _pushed(seat, f, r)
    x1, z0 = m.beam_x[1], level_of(seat)
    loads = [(seat.offset, z0, H, up_of(seat) * r.R)]
    for side, (ex, ez) in m.brace_axes.items():
        x, _, z = m.brace_points[side]
        loads.append((x, z, f.of(side) * ex, f.of(side) * ez))
    # about y, from z to x
    turn = sum(z * Fx - (x - x1) * Fz for x, z, Fx, Fz in loads)
    # the moments of the engine turn from x to z
    shares = {side: node_moment(seat, f, H) * k for side, k in seat.member_shares.items() if k}
    return Actions(-sum(q[2] for q in loads), -sum(q[3] for q in loads),
                   -turn - sum(shares.values()), shares, 0.0 if _fixed(seat) else H,
                   r.R <= 0.01 * max(abs(f.of(s)) for s in seat.joint.members))


def _fixed(seat: TrussSeat) -> bool:
    """The bolts take the force along the chord."""
    return seat.slide is None and seat.bolts is not None


# ------------------------------------------------------------------------- the deck
def write_inp(path: str | Path, m: SeatModel, seat: TrussSeat, forces: SeatForces, *,
              method: Method = Method.LRFD, increments: int = 300, initial: float = 0.1,
              max_increment: float = 0.2, min_increment: float = 1e-5,
              push: Push | None = None) -> Path:
    """The CalculiX deck of one combination, or of a ``push`` (bolts with their nominal
    strength, no loads, every increment printed)."""
    path = Path(path)
    num = numbering(m)
    ref, rot = num.right
    points = {i: (x, 0.0, 0.0) for ids, x in zip((num.left, num.right), m.beam_x, strict=True)
              for i in ids}
    with path.open("w") as f:
        write_joint(f, m, num, points, [("CHORDRIGHT", m.beam_ends[1], num.right)],
                    "support of a truss on a seat", None if push is not None else method)
        act = cut_actions(seat, forces, m)
        _set(f, "SUPPORTED", m.held)
        f.write("*BOUNDARY\nSUPPORTED, 1, 3\n")
        f.write(f"{ref}, 2, 2\n{rot}, 1, 1\n{rot}, 3, 3\n")
        if push is not None or not _fixed(seat):
            f.write(f"{ref}, 1, 1\n")
        if push is not None or act.uplift:
            f.write(f"{ref}, 3, 3\n")
        for _, turn, control in num.braces.values():
            f.write(f"{turn}, 1, 1\n{turn}, 3, 3\n{control}, 2, 3\n")
        _set(f, "JOINTS", sorted({v for w in m.welds for q in w.pairs for v in q}
                                 | {v for b in m.bolts for v in (b.a, b.b)}))
        _set(f, "CONTACTS", sorted({v for c in m.contacts for v in c[:2]}))
        _set(f, "ENDS", [*num.right, *[v for q in num.braces.values() for v in q]])
        _set(f, "CHORDAXIS", [i for i, _ in m.axis])
        if len(m.face):
            _set(f, "FACE", sorted({int(i) for i in m.face.ravel()}))
        f.write(f"*STEP, NLGEOM, INC={increments}\n*STATIC\n{initial}, 1.0, {min_increment:g}, "
                f"{max_increment}\n*CONTROLS, PARAMETERS=TIME INCREMENTATION\n"
                "8, 10, 9, 30, 15, 4, 0, 10\n")
        every = ""
        if push is None:
            loads = [(num.braces[side][2], 1, forces.of(side)) for side in num.braces]
            loads += [(num.braces[side][1], 2, M) for side, M in act.turns.items()]
            loads += [(rot, 2, act.M)]
            if _fixed(seat):
                loads.append((ref, 1, act.N))
            if not act.uplift:
                loads.append((ref, 3, act.V))
            pairs = m.contacts[slice(*m.bearing)]
            area = sum(c[5] for c in pairs)
            loads += [(c[0], 1, act.push * c[5] / area) for c in pairs]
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
        f.write("*NODE PRINT, NSET=CONTACTS\nU\n*NODE FILE\nU\n*EL FILE\nS, PEEQ\n*END STEP\n")
    return path


# ------------------------------------------------------------------------- results
def bearing_force(u: dict, m: SeatModel, seat: TrussSeat) -> tuple[float, float, float]:
    """(force, x and y of its resultant from the middle of the seat) of the contact of the seat,
    with the smooth law of the gaps of CalculiX."""
    zero, width = np.zeros(3), math.pi * SMOOTH
    rows = []
    for i, g, _, sign, k, _ in m.contacts[slice(*m.bearing)]:
        du = np.asarray(u.get(i, zero))[:3] - np.asarray(u.get(g, zero))[:3]
        closed = -sign * float(du[2])
        x, y, _ = m.nodes[i - 1]
        rows.append((k * closed * (0.5 + math.atan(closed / width) / math.pi), x, y))
    q = np.array(rows)
    F = float(q[:, 0].sum())
    if F <= 1.0:
        return F, 0.0, 0.0
    push = np.maximum(q[:, 0], 0.0)
    return (F, float(push @ q[:, 1] / push.sum()) - seat.offset, float(push @ q[:, 2] / push.sum()))


def read_result(base: Path, m: SeatModel, seat: TrussSeat, run,
                method: Method = Method.LRFD) -> SeatFemResult:
    from openfemconex.results import read_dat

    res = gj_fem.read_result(base, m, seat.joint, run, method)
    dat = read_dat(base.with_suffix(".dat"))
    F, x, y = bearing_force(dat.get("displacements/CONTACTS", {}), m, seat)
    planes = [(force, axial) for (force, _, axial), b in zip(
        plane_forces(dat.get("displacements/JOINTS", {}), m, method), m.bolts, strict=True)
        if b.group in (BOLTS, SLIDING)]
    pull = sum(axial for _, axial in planes)
    slides = any(b.group == SLIDING for b in m.bolts)
    return SeatFemResult(
        **res.to_dict(), reaction=F - pull, centre=(x, y), pressed=F,
        horizontal=0.0 if slides else -sum(float(force[0]) for force, _ in planes),
        seat_bolts=[(max(float(axial), 0.0), 0.0 if slides else math.hypot(force[0], force[1]))
                    for force, axial in planes])


def comparison(seat: TrussSeat, f: SeatForces, res: SeatFemResult
               ) -> list[tuple[str, float, float]]:
    """(component, statics, FEM) of the reaction, of the horizontal force of a fixed seat and of
    the edge of the gusset at the chord."""
    r = seat_reaction(seat, f)
    out = [("R", r.R, res.reaction)]
    if _fixed(seat):
        out.append(("H", r.H, res.horizontal))
    e = edge_forces(seat.joint, seat_joint_forces(seat, f))
    # a member that takes a part of the moment hands it to the gusset
    more = node_moment(seat, f, _pushed(seat, f, r)) * sum(seat.member_shares.values())
    found = res.interfaces["chord"]
    return [*out, ("N", e.N, found["N"]), ("V", e.V, found["V"]),
            ("M", e.M - more, found["M"])]


# ------------------------------------------------------------------------- checks
def _own(key: str) -> tuple[str, str]:
    return f"{P}.fem_{key}", f"check.{P}.fem_{key}"


STRAINS = {"seat.link": "plate", "seat.stiffener": "stiffener", "cap.link": "cap",
           "column": "support"}
WELDS = {PLATE_WELD: "plate_weld", STIFFENER_WELD: "stiffener_weld", COLUMN_WELD: "column_weld"}


def _anchors(seat: TrussSeat, sup: SeatConcrete, res: SeatFemResult, label: str, method: Method
             ) -> list[CheckResult]:
    """Anchors to ACI 318-19 Chapter 17 with the forces of the model: all as the most loaded
    one, so that the prying of the plate counts."""
    bolts, n = res.seat_bolts or [], len(res.seat_bolts or [])
    if not n or method is not Method.LRFD:
        return []
    T, V = (max(q[k] for q in bolts) for k in (0, 1))
    # the elongation of a compressed seat is not a tension
    T = 0.0 if T * n < 0.01 * res.pressed else T
    out: dict[str, CheckResult] = {}
    for c in _anchor_checks(seat, sup, Reaction(-n * T, n * V, 0.0, 0.0), method, label):
        key = c.id.split(".")[-1]
        kind = "interaction" if "interaction" in key else "shear" if key in (
            "anchor_steel_shear", "anchor_pryout", "anchor_concrete_breakout_shear") else "tension"
        old = out.get(kind)
        if c.applicable and (old is None or c.ratio > old.ratio):
            out[kind] = c
    return [_named(c, _own(f"anchor_{kind}")).model_copy(
        update={"clause": f"{c.clause}; FEM"}) for kind, c in out.items()]


def fem_checks(seat: TrussSeat, res: SeatFemResult, m: SeatModel, ed: Edition = CURRENT,
               combo: str = "", method: Method = Method.LRFD,
               strain_limit: float = STRAIN_LIMIT) -> list[CheckResult]:
    """Those of the gusset with its chord and members, and those of the seat: bolts or anchors,
    welds, plastic strain, and the pressure on the concrete."""
    label = f"{combo} · FEM"
    inner = replace(res, peeq={k: v for k, v in res.peeq.items()
                               if k not in STRAINS and k != "concrete"})
    out = gj_fem.fem_checks(seat.joint, inner, m, ed, combo, method, strain_limit)
    sup = seat.support
    if isinstance(sup, SeatConcrete):
        out += _anchors(seat, sup, res, label, method)
        if res.pressed > 0.01 * max(abs(res.reaction), 1.0) and res.reaction > 0:
            width = seat.plate.width if seat.plate is not None else 2 * _shape(seat.joint).half
            r = concrete_bearing(res.pressed, res.centre, seat.length, width, sup.fc,
                                 sup.area_ratio, ed, method, label)
            r = r.model_copy(update={"clause": f"{ed.aisc} J8; FEM"})
            out.append(_named(r, _own("concrete_bearing")))
    elif res.seat_bolts:
        b = next(b for b in m.bolts if b.group in (BOLTS, SLIDING))
        if b.group == BOLTS:
            out.append(_named(_bolts(res, m, BOLTS, ed, label, method), _own("bolt")))
        pull, shear = max(res.seat_bolts)
        r = rod_combined(pull, shear, b.d, b.Fnt, b.Fnv, 0.0, ed, method, label)
        r = r.model_copy(update={"clause": r.clause.split(";")[0] + "; FEM"})
        out.append(_named(r, _own("bolt_tension")))
    for group, key in WELDS.items():
        if group in res.welds:
            w = next(w for w in m.welds if w.group == group)
            out.append(_named(fillet_weld_line(*res.welds[group], w.size, w.FEXX, 1, ed, method,
                                               label), _own(key)))
    for key, name in STRAINS.items():
        if key in res.peeq:
            ids = _own(f"{name}_strain")
            out.append(_named(_strain(ids[0], res.peeq[key], strain_limit, label), ids))
    return out


# ------------------------------------------------------------------------- solve
def solve_combination(seat: TrussSeat, combo, workdir: str | Path, *, ed: Edition = CURRENT,
                      fast: bool = False, size: float | None = None, settings=None,
                      **options) -> list[ARFemSide]:
    """Solve one combination (``gusset_joint_project.Combination``) with CalculiX. Nothing holds
    a seat without bolts in uplift: that combination has no model and its check fails."""
    if not combo.any_load():
        return []
    forces = combo.forces(seat)
    if seat.bolts is None and seat_reaction(seat, forces).R <= 0:
        return []
    return solve_model(
        lambda: build_model(seat, _size(size, settings), fast), combo, workdir,
        lambda path, m: write_inp(path, m, seat, forces, method=combo.method),
        lambda base, m, run: read_result(base, m, seat, run, combo.method),
        lambda res, m, limit: fem_checks(seat, res, m, ed, combo.name, combo.method, limit),
        **options)


# ------------------------------------------------------------------------- curves
def runs(seat: TrussSeat) -> dict[str, dict[str, float]]:
    """Those of :func:`.gj_curves.runs`. Without bolts nothing holds the truss down."""
    from openfemconex.gj_curves import runs as joint_runs

    out, lift = joint_runs(seat.joint), TENSION if up_of(seat) > 0 else COMPRESSION
    if seat.bolts is None and len(seat.joint.members) == 1:
        out = {k: v for k, v in out.items() if not k.endswith(f".{lift}")}
    return out


def solve_run(seat: TrussSeat, key: str, workdir: str | Path, *, ccx: str | None = None,
              threads: int | None = None, reuse: bool = True, cancel=None, progress=None,
              fast: bool = False, size: float | None = None, settings=None,
              started=None) -> list:
    """Solve one run: the curves of its members, with the truss on its seat."""
    from openfemconex.gj_curves import GJCurve, read_run, run_title
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_model(seat, _size(size, settings), fast)
    joined = any(b.group.endswith(".brace") for b in m.bolts)
    push = Push({side: sign * (DISPLACEMENT if joined else WELDED)
                 for side, sign in runs(seat)[key].items()})
    stem = file_stem(f"curva {key}")
    inp = workdir / f"{stem}.inp"
    if started is not None:
        started(run_title(key), workdir / f"{stem}.sta")
    run = solve_deck(
        inp, lambda path: write_inp(path, m, seat, SeatForces(), push=push, initial=0.02,
                                    max_increment=INCREMENT, min_increment=1e-4),
        ccx=ccx, threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage("Leyendo los resultados")
    data = read_run(inp.with_suffix(".dat"), m, seat.joint, key)
    inp.with_suffix(".json").write_text(json.dumps(data, indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return [GJCurve(k, converged=run.converged, vtu=vtu, **v) for k, v in data.items()]
