# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Force-displacement curves of the truss joints with a gusset plate, from the CalculiX model
of :mod:`.gj_fem`.

Two members work against each other in a truss: one pulls while the other pushes. Each run
moves the ends of two members by the same amount along their axes, one in tension and the
other in compression, with no other load, and gives a curve for each. In a KT joint they are
the two diagonals and the post is free; in a T joint the post works alone, pulled in one run
and pushed in the other. When the right diagonal repeats the left one, one run is enough.

The displacement is that of the joint: the motion of the axis of the chord at the node and
the elastic stretch of the segment of the member are taken out. As in :mod:`.ar_curves`, the
curves describe the behaviour, with nominal strengths: they are not a design strength.

With an HSS chord the curve also ends where its face has moved 3 % of its width, the limit of
the IIW and CIDECT that the checks use.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from openconex.connections.bracing.brace import steel_grade
from openconex.connections.truss.gusset_joint import (
    GussetJoint,
    GussetJointForces,
    HSSChord,
)
from openconex.units import Kind

from openfemconex.ar_curves import (
    COMPRESSION,
    DISPLACEMENT,
    INCREMENT,
    TENSION,
    ARCurve,
    _bolt_ratio,
    _stiffness,
)
from openfemconex.ar_fem import CJP, _size, solve_deck, weld_line, write_vtu
from openfemconex.ch_curves import WELDED
from openfemconex.gj_column_mesh import COLUMN_WELD, PLATE_WELD
from openfemconex.gj_fem import (
    Push,
    axis_motion,
    build_model,
    chord_weld_line,
    edge_weld_line,
    indentation,
    numbering,
    write_inp,
)
from openfemconex.gj_mesh import CHORD_WELD, GJModel
from openfemconex.gusset_joint_project import MEMBER_TITLES
from openfemconex.hj_fem import INDENTATION
from openfemconex.model import E_STEEL

__all__ = ["GJCurve", "curve_blocks", "curve_figures", "curve_title", "run_keys", "run_title",
           "runs", "solve_run"]


FACE_LIMIT = "indentación de 3 % del ancho del cordón"


@dataclass
class GJCurve(ARCurve):
    face: list[float] = field(default_factory=list)
    """Movement of the face of an HSS chord over its limit, by point."""

    @property
    def face_mark(self) -> float | None:
        return self._crossing(self.face)

    @property
    def end(self) -> float:
        mark = self.face_mark
        return super().end if mark is None else min(super().end, mark)

    @property
    def limit(self) -> str:
        return FACE_LIMIT if self.face_mark == self.end else super().limit


def spliced(joint) -> bool:
    """The chord is in two pieces: its curves are those of :mod:`.gj_splice_fem`."""
    from openconex.connections.truss.chord_splice import SplicedChordJoint

    return isinstance(joint, SplicedChordJoint)


def seated(joint) -> bool:
    """The truss ends on a seat: its curves are those of :mod:`.gj_seat_fem`."""
    from openconex.connections.truss.seat import TrussSeat

    return isinstance(joint, TrussSeat)


def against_column(joint) -> bool:
    """The gusset is joined to a column: its curves are those of :mod:`.gj_column_fem`."""
    from openconex.connections.truss.column_gusset import TrussColumnGusset

    return isinstance(joint, TrussColumnGusset)


def runs(joint: GussetJoint) -> dict[str, dict[str, float]]:
    """Runs of a joint: the sense, 1 (tension) or -1, in which each one moves its members.
    The key is ``<member>.<tension, compression>`` of the first of them."""
    names = [s for s in joint.members if s != "middle"] or ["middle"]
    if len(names) == 1:
        names = list(joint.members)
    if len(names) == 1:
        return {f"{names[0]}.{TENSION}": {names[0]: 1.0},
                f"{names[0]}.{COMPRESSION}": {names[0]: -1.0}}
    a, b = names
    out = {f"{a}.{TENSION}": {a: 1.0, b: -1.0}, f"{b}.{TENSION}": {b: 1.0, a: -1.0}}
    if joint.members[a] == joint.members[b] and joint.middle is None \
            and math.isclose(joint.left_edge, joint.right_edge):
        del out[f"{b}.{TENSION}"]
    return out


def run_keys(joint) -> list[str]:
    if spliced(joint):
        return [f"chord.{TENSION}", f"chord.{COMPRESSION}"]
    if seated(joint):
        from openfemconex import gj_seat_fem

        return list(gj_seat_fem.runs(joint))
    if against_column(joint):
        from openfemconex import gj_column_fem

        return list(gj_column_fem.runs(joint))
    return list(runs(joint))


TITLES = {**MEMBER_TITLES, "chord": "Cordón", "lower": "Diagonal inferior", "tie": "Cordón",
          "upper": "Diagonal superior"}
"""By member; ``chord`` is the spliced one and ``tie`` the one that ends at a column."""


def _way(way: str) -> str:
    return "en tracción" if way == TENSION else "en compresión"


def curve_title(key: str) -> str:
    """Spanish name of the curve of a member, ``<member>.<tension, compression>``."""
    side, way = key.split(".")
    return f"{TITLES[side]} {_way(way)}"


def run_title(key: str) -> str:
    """Spanish name of a run."""
    return {f"{side}.{way}": f"Curva con {name} {_way(way)}"
            for side, name in (("left", "la diagonal izquierda"), ("middle", "el montante"),
                               ("right", "la diagonal derecha"),
                               ("chord", "el cordón"), ("tie", "el cordón"),
                               ("lower", "la diagonal inferior"),
                               ("upper", "la diagonal superior"))
            for way in (TENSION, COMPRESSION)}[key]


def weld_ratio(u: dict, m: GJModel, joint: GussetJoint) -> float:
    """Largest force of a weld over its nominal strength: J2.4 for the fillets, and the
    shear on the throat for the PJP grooves of a WT."""
    worst = 0.0
    for w in m.welds:
        if w.group == CJP:
            continue
        chord = w.group == CHORD_WELD
        line = chord_weld_line if chord else \
            edge_weld_line if w.group in (COLUMN_WELD, PLATE_WELD) else weld_line
        normal, shear = line(u, m, w)
        if (r := math.hypot(normal, shear)) <= 0:
            continue
        if chord and getattr(joint.chord, "throat", 0.0) > 0:
            worst = max(worst, r / (0.6 * w.FEXX * w.size))
        else:
            kd = 1.0 + 0.5 * math.sin(math.atan2(normal, shear)) ** 1.5
            worst = max(worst, r / (0.6 * w.FEXX * kd * w.size / math.sqrt(2)))
    return worst


def read_run(dat: Path, m: GJModel, joint: GussetJoint, key: str) -> dict[str, dict]:
    """Points of the curves of a run, by key, and the state of the bolts and welds."""
    from openfemconex.results import read_dat_history

    num = numbering(m)
    joints = read_dat_history(dat, "displacements/JOINTS")
    ends = read_dat_history(dat, "displacements/ENDS")
    forces = read_dat_history(dat, "forces/ENDS")
    axis = [axis_motion(u, m) for _, u in read_dat_history(dat, "displacements/CHORDAXIS")]
    face = [indentation(u, m) for _, u in read_dat_history(dat, "displacements/FACE")] \
        if len(m.face) else []
    out = {}
    for side, sign in runs(joint)[key].items():
        member = joint.members[side]
        area = member.section.area
        ref, _, control = num.braces[side]
        ex, ez = m.brace_axes[side]
        points, sideways = [(0.0, 0.0)], [0.0]
        for (_, ue), (_, rf), moved in zip(ends, forces, axis, strict=False):
            F = float(rf[control][0])
            x = sign * (float(ue[control][0]) - float(moved[0] * ex + moved[2] * ez)
                        - F * m.brace_lengths[side] / (E_STEEL * area))
            points.append((x, sign * F))
            sideways.append(float(ue[ref][1]))
        out[f"{side}.{TENSION if sign > 0 else COMPRESSION}"] = {
            "points": points, "sideways": sideways,
            "reference": steel_grade(member.grade, joint.library).Fy * area}
    n = min(len(v["points"]) for v in out.values())
    bolt = [0.0, *(_bolt_ratio(u, m) for _, u in joints)][:n]  # type: ignore[arg-type]
    weld = [0.0, *(weld_ratio(u, m, joint) for _, u in joints)][:n]
    more = {"bolt": bolt, "weld": weld}
    if isinstance(joint.chord, HSSChord) and face:
        limit = INDENTATION * joint.chord.shape.width
        more["face"] = [0.0, *(v / limit for v in face)][:n]
    return {k: {**v, **more} for k, v in out.items()}


def solve_run(joint: GussetJoint, key: str, workdir: str | Path, *, ccx: str | None = None,
              threads: int | None = None, reuse: bool = True, cancel=None, progress=None,
              fast: bool = False, size: float | None = None, settings=None,
              started=None) -> list[GJCurve]:
    """Solve one run (see :func:`runs`): the curves of its members."""
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    if spliced(joint) or seated(joint) or against_column(joint):
        from openfemconex import gj_column_fem, gj_seat_fem, gj_splice_fem

        return (gj_splice_fem if spliced(joint) else
                gj_seat_fem if seated(joint) else gj_column_fem).solve_run(
            joint, key, workdir, ccx=ccx, threads=threads, reuse=reuse, cancel=cancel,
            progress=progress, fast=fast, size=size, settings=settings, started=started)

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_model(joint, _size(size, settings), fast)
    amount = DISPLACEMENT if m.bolts else WELDED
    push = Push({side: sign * amount for side, sign in runs(joint)[key].items()})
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
    data = read_run(inp.with_suffix(".dat"), m, joint, key)
    inp.with_suffix(".json").write_text(json.dumps(data, indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return [GJCurve(k, converged=run.converged, vtu=vtu, **v) for k, v in data.items()]


# ------------------------------------------------------------------------- the report
def curve_figures(curves: list[GJCurve], folder: str | Path, units=None,
                  size: tuple[float, float] = (6.4, 4.2)) -> dict[str, str]:
    """PNG files of the curves, one per member with its tension and its compression."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from openconex.report.builder import fmt
    from openconex.units import UnitSystem

    from openfemconex.i18n import tr

    units = units or UnitSystem()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    value, unit = fmt(1e6, Kind.FORCE, units, 6).split(maxsplit=1)
    k = float(value) / 1e6
    out = {}
    for side in dict.fromkeys(c.key.split(".")[0] for c in curves):
        chord = side == "chord"
        fig, ax = plt.subplots(figsize=size, dpi=150)
        try:
            seen: set[str] = set()

            def label(text: str, seen: set[str] = seen) -> str | None:
                """The legend names each thing once."""
                if text in seen:
                    return None
                seen.add(text)
                return text

            for c in (c for c in curves if c.key.startswith(f"{side}.")):
                s = -1.0 if c.key.endswith(COMPRESSION) else 1.0
                ax.plot([s * x for x, _ in c.points], [s * k * y for _, y in c.points],
                        color="#1f5fa8", lw=2, marker="o", ms=2.5, label=label("CalculiX"))
                for mark, colour, text in (
                        (c.face_mark, "#7a4fb0", FACE_LIMIT),
                        (c.bolt_mark, "#d03040", "primer perno en su deformación última"),
                        (c.weld_mark, "#c9883a", "primer filete en su resistencia nominal")):
                    if mark is not None:
                        x, y = c.at(mark)
                        ax.plot([s * x], [s * k * y], "D", color=colour, ms=7,
                                label=label(tr(text)))
                if c.reference <= 2.5 * max(y for _, y in c.points):
                    ax.axhline(s * k * c.reference, color="#2e9e4f", lw=1.2, ls="--",
                               label=label(tr("fluencia del tramo menor del cordón F_y A_g"
                                          if chord else "fluencia de la barra F_y A_g")))
            ax.set_xlabel(tr("Alargamiento del cordón en la unión [mm]" if chord else
                             "Desplazamiento de la unión en el eje de la barra [mm]"))
            ax.set_ylabel(tr("Fuerza del cordón, tracción + [{unit}]" if chord else
                             "Fuerza de la barra, tracción + [{unit}]", unit=unit))
            ax.axhline(0, color="#777777", lw=0.8)
            ax.axvline(0, color="#777777", lw=0.8)
            ax.grid(True, color="#dddddd", lw=0.6)
            ax.legend(fontsize=7, loc="lower right")
            fig.tight_layout()
            out[side] = f"curva_{side}.png"
            fig.savefig(folder / out[side])
        finally:
            plt.close(fig)
    return out


BARS = (
    "Dos barras a la vez, una tirada y la otra empujada la misma distancia, hasta pasar "
    "la resistencia de la unión y sin factores (en un nudo KT las dos diagonales, con el "
    "montante libre; en uno T, el montante solo). Describe el comportamiento, no la "
    "resistencia de diseño. El desplazamiento es el de la unión: descuenta el "
    "alargamiento elástico del tramo de barra y el movimiento del eje del cordón. K_i "
    "(la secante a un tercio de P_u) da el resorte axial de la unión para el modelo de "
    "la armadura.")


def curve_blocks(curves: list[GJCurve], units, figures: dict[str, str] | None = None) -> list:
    """Report blocks of the curves; ``figures``: those of :func:`curve_figures`."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    if not curves:
        return []
    rows = [[tr(curve_title(c.key)), fmt(c.y_u, Kind.FORCE, units), tr(c.limit),
             fmt(c.x_u, Kind.LENGTH, units),
             f"{c.y_u / c.reference:.2f}" if c.reference > 0 else "—", _stiffness(c, units),
             fmt(abs(c.sideways[-1]), Kind.LENGTH, units)] for c in curves]
    if curves[0].key.startswith("chord."):
        title, about = "Curvas fuerza-desplazamiento del cordón", (
            "Los dos tramos del cordón, tirados o empujados sobre su eje sin otra carga, hasta "
            "pasar la resistencia de la unión y sin factores. Describe el comportamiento, no la "
            "resistencia de diseño. El desplazamiento es el alargamiento entre los extremos de la "
            "cartela o de la placa. K_i (la secante a un tercio de P_u) da el resorte axial de la "
            "unión para el modelo de la armadura, en lugar de ese largo de cordón.")
    else:
        title, about = "Curvas fuerza-desplazamiento de las barras", BARS
    out: list = [
        ("h2", title),
        ("p", about, "note"),
        ("table", ["Curva", "P_u", "Límite", "Desplazamiento en P_u", "P_u / F_y A_g",
                   "Rigidez K_i", "Desplazamiento lateral final"], rows, set())]
    figs = [(tr(TITLES[side]), name) for side, name in (figures or {}).items()]
    if figs:
        out.append(("figs", title.replace("fuerza-desplazamiento ", ""), figs, False))
    if len({c.key.split(".")[0] for c in curves}) == 2 and len(curves) == 2:
        out.append(("p", "Las dos diagonales son iguales: la curva en tracción de una y la de "
                         "compresión de la otra valen para las dos.", ""))
    if any(not c.converged for c in curves):
        out.append(("p", "Una curva que se detuvo antes del final previsto termina en el último "
                         "incremento resuelto.", ""))
    return out
