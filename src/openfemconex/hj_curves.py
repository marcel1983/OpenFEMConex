# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Curves of the welded HSS truss joints, from the CalculiX model of :mod:`.hj_fem`.

* **Force-indentation**: the end of the branch is moved along its axis with the chord held
  at both ends and without other load; in a cross both branches move the same amount.
  In a K joint the first branch is moved with the end of the other one held: the forces of
  both balance on the face of the chord, which gives axial force only on one side.
* **Moment-rotation**, in and out of the plane: the end of the branch turns under pure
  moment. The rotation is that of its foot relative to the chord, so the bending of the
  branch and of the chord does not count.

They describe the behaviour of the joint, without resistance factors. The indentations of
1 % and 3 % of the width of the chord (service and ultimate limits of the IIW and CIDECT
rules) and the plastic strain limit are marked, and the useful curve ends at the first of the
last two or at its peak. The rupture of the weld or of the wall is not modelled.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from openconex.connections.truss.hss_joint import (
    BranchForces,
    ChordForces,
    HSSJoint,
    JointForces,
    check_hss_joint,
    chord_side_forces,
)
from openconex.core.loads import Method
from openconex.core.model import HSSKind, HSSShape
from openconex.units import Kind

from openfemconex.ar_fem import _size, solve_deck
from openfemconex.hj_fem import (
    INDENTATION,
    SERVICE,
    Push,
    build_model,
    foot_motion,
    numbering,
    peeq_by_part,
    steels,
    write_deck,
    write_vtu,
)
from openfemconex.hj_mesh import HJModel
from openfemconex.model import E_STEEL
from openfemconex.shear_tab_fem import STRAIN_LIMIT

__all__ = ["HJCurve", "code_strength", "curve_blocks", "curve_figures", "curve_title",
           "run_keys", "solve_run"]

COMPRESSION, TENSION = "axial.compression", "axial.tension"
IN_PLANE, OUT_OF_PLANE = "moment.ip", "moment.op"
TITLES = {COMPRESSION: "Curva fuerza-indentación, diagonal en compresión",
          TENSION: "Curva fuerza-indentación, diagonal en tracción",
          IN_PLANE: "Curva momento-giro en el plano",
          OUT_OF_PLANE: "Curva momento-giro fuera del plano"}
FILES = {COMPRESSION: "curva_compresion.png", TENSION: "curva_traccion.png",
         IN_PLANE: "curva_plano.png", OUT_OF_PLANE: "curva_fuera.png"}
REACH = 0.05
"""Indentation aimed at, over the width of the chord."""
INCREMENT = 0.05


def is_moment(key: str) -> bool:
    return key.startswith("moment")


def curve_title(key: str) -> str:
    """Spanish name of a curve."""
    return TITLES[key]


@dataclass
class HJCurve:
    key: str
    points: list[tuple[float, float]]
    """(indentation [mm], axial force [N]) or (rotation [rad], moment [N·mm]), from (0, 0)
    and positive."""
    indentation: list[float]
    """Largest indentation of the foot over the width of the chord, by point."""
    strain: list[float]
    """Largest plastic strain, by point."""
    code: float
    """Design strength (LRFD) of the joint under this force alone, AISC 360-22 [N, N·mm]."""
    EI: float
    """Of the branch, in the plane of the moment [N·mm²]."""
    converged: bool
    vtu: Path | None = None

    def crossing(self, values: list[float], limit: float) -> float | None:
        """Position (point number, with its fraction) where ``values`` reach ``limit``."""
        for i, (a, b) in enumerate(zip(values, values[1:], strict=False)):
            if a < limit <= b:
                return i + (limit - a) / (b - a)
        return None

    def at(self, position: float) -> tuple[float, float]:
        i = min(int(position), len(self.points) - 2)
        (x0, y0), (x1, y1) = self.points[i:i + 2]
        f = position - i
        return x0 + f * (x1 - x0), y0 + f * (y1 - y0)

    @property
    def service_mark(self) -> float | None:
        return self.crossing(self.indentation, SERVICE)

    @property
    def ultimate_mark(self) -> float | None:
        return self.crossing(self.indentation, INDENTATION)

    @property
    def strain_mark(self) -> float | None:
        return self.crossing(self.strain, STRAIN_LIMIT)

    @property
    def _end(self) -> tuple[float, str]:
        peak = max(range(len(self.points)), key=lambda i: self.points[i][1])
        found = [(p, text) for p, text in (
            (self.ultimate_mark, "indentación de 3 % del ancho del cordón"),
            (self.strain_mark, "deformación plástica límite")) if p is not None]
        last = len(self.points) - 1
        found.append((float(peak), "resistencia máxima" if peak < last else
                      "fin de la curva" if self.converged else "el modelo no avanzó más"))
        return min(found, key=lambda v: v[0])

    @property
    def end(self) -> float:
        """End of the useful curve."""
        return self._end[0]

    @property
    def limit(self) -> str:
        return self._end[1]

    @property
    def x_u(self) -> float:
        return self.at(self.end)[0]

    @property
    def y_u(self) -> float:
        return self.at(self.end)[1]

    @property
    def K_i(self) -> float:
        """Initial stiffness: secant at a third of ``y_u``."""
        target = self.y_u / 3
        for (x0, y0), (x1, y1) in zip(self.points, self.points[1:], strict=False):
            if y0 <= target <= y1 and y1 > y0:
                x = x0 + (x1 - x0) * (target - y0) / (y1 - y0)
                return target / x if x > 0 else math.inf
        return math.inf


def run_keys(joint: HSSJoint, moments: bool = True, forces: Iterable[float] = ()) -> list[str]:
    """Curves of a joint: the axial one in the sense of the ``forces`` of its branches (in
    compression without them) and, where §K4 has moments, the two of moment."""
    values = [v for v in forces if abs(v) > 1e-6]
    out = [COMPRESSION] if not values or min(values) < 0 else []
    if values and max(values) > 0:
        out.append(TENSION)
    return out + ([IN_PLANE, OUT_OF_PLANE] if moments else [])


def inertia(shape: HSSShape, in_plane: bool) -> float:
    if shape.kind is HSSKind.ROUND:
        return math.pi / 64 * (shape.d ** 4 - (shape.d - 2 * shape.t) ** 4)
    h, b = (shape.d, shape.bf) if in_plane else (shape.bf, shape.d)
    return (b * h ** 3 - (b - 2 * shape.t) * (h - 2 * shape.t) ** 3) / 12


def _forces(joint: HSSJoint, key: str, value: float) -> JointForces:
    one = {COMPRESSION: BranchForces(-value), TENSION: BranchForces(value),
           IN_PLANE: BranchForces(0.0, value), OUT_OF_PLANE: BranchForces(0.0, 0.0, value)}[key]
    pair = [one] * len(joint.branches)
    if key == IN_PLANE and len(pair) == 2:
        pair[1] = BranchForces(0.0, -value)
    if joint.kind == "K":  # the branches balance across the chord
        a, b = joint.branches
        pair[1] = BranchForces(-one.N * a.sin / b.sin)
    left = ChordForces()
    return JointForces(tuple(pair), left, chord_side_forces(joint, tuple(pair), left))


STRENGTH_IDS = ("hss_joint.weld", "hss_joint.chord_section", "hss_joint.limit_",
                "hss_joint.end_distance")
"""Checks that are not the strength of the walls of the joint."""


def code_strength(joint: HSSJoint, key: str) -> float:
    """Design strength (LRFD) of the walls of the joint with this force alone; 0 when the
    code gives none."""
    shape = joint.branches[0].shape
    value = shape.material.Fy * shape.area / 2
    if is_moment(key):
        value *= shape.d / 4
    for _ in range(8):  # the stress of the chord depends on the force
        checks = check_hss_joint(joint, _forces(joint, key, value), Method.LRFD, "")
        ratio = max((c.ratio for c in checks if c.applicable
                     and not c.id.startswith(STRENGTH_IDS)), default=0.0)
        if not 0 < ratio < math.inf:
            return 0.0
        value /= ratio
    return value


def _push(joint: HSSJoint, m: HJModel, key: str) -> Push:
    """Displacements or rotations of the ends that take the feet to ``REACH``."""
    out = []
    for i, (b, leg, mesh) in enumerate(zip(joint.branches, m.legs, m.branches, strict=True)):
        foot = np.array([leg.x, 0.0, leg.face * joint.H / 2])
        length = float(np.linalg.norm(np.array(mesh.centre) - foot))
        eps = 1.2 * b.Fy / E_STEEL
        if not is_moment(key):
            way = -1.0 if key == COMPRESSION else 1.0
            out.append(way * (REACH * joint.B / b.sin + eps * length))
        else:
            side = b.H if key == IN_PLANE else b.B
            turn = REACH * joint.B / (side / 2) + 2 * eps * length / side
            # in a cross, both moments with the two faces in balance
            out.append(-turn if key == IN_PLANE and i else turn)
    if joint.kind == "K":  # the first one also takes up the displacements of the other
        out = [out[0] + out[1] * joint.branches[1].sin / joint.branches[0].sin, 0.0]
    values = tuple(out)
    if not is_moment(key):
        return Push(axial=values)
    return Push(ip=values) if key == IN_PLANE else Push(op=values)


def pair_force(joint: HSSJoint, reaction: float) -> float:
    """Axial force of the first branch of a K joint from the ``reaction`` of the chord, which
    takes both branches: across the chord they balance. CalculiX does not print the whole
    reaction of a node that is held in inclined axes."""
    a, b = joint.branches
    return abs(reaction) * b.sin / math.sin(a.theta + b.theta)


def read_run(base: Path, m: HJModel, joint: HSSJoint, key: str) -> dict:
    """Points, indentation and strain of a run: those of the branch that sinks the most; in a
    K joint the force of the first one and the largest indentation of both."""
    from openfemconex.results import read_dat_history, read_frd_history

    dat, num = base.with_suffix(".dat"), numbering(m)
    feet, axis, forces = (read_dat_history(dat, k) for k in (
        "displacements/FEET", "displacements/AXIS", "forces/ENDS"))
    rows = [(foot_motion(m, f, a), r) for (_, f), (_, a), (_, r) in
            zip(feet, axis, forces, strict=False)]
    if not rows:
        raise RuntimeError("the run gave no results")
    pair = joint.kind == "K"
    i = 0 if pair else int(np.argmax(rows[-1][0][1]))
    ref, rot = num.branches[i]
    points, sunk = [(0.0, 0.0)], [0.0]
    for (motion, deepest), rf in rows:
        mean, ip, op = motion[i]
        if is_moment(key):
            x = abs(ip) if key == IN_PLANE else abs(op)
            y = abs(float(rf[rot][1 if key == IN_PLANE else 0]))
        elif pair:
            x, y = abs(mean), pair_force(joint, float(rf[num.right[0]][0]))
        else:
            dx, dz = m.branches[i].axis
            x, y = abs(mean), abs(float(rf[ref][0]) * dx + float(rf[ref][2]) * dz)
        points.append((x, y))
        sunk.append((max(deepest) if pair else deepest[i]) / joint.B)
    strain = [0.0]
    frd = base.with_suffix(".frd")
    for ids, values in read_frd_history(frd, "PE") if frd.exists() else []:
        peeq, keep = np.zeros(len(m.nodes)), ids <= len(m.nodes)
        peeq[ids[keep] - 1] = values[keep]
        strain.append(max(peeq_by_part(peeq, m).values()))
    n = len(points)  # the last increment may be in only one of the two files
    return {"points": points, "indentation": sunk,
            "strain": (strain + strain[-1:] * n)[:n],
            "EI": E_STEEL * inertia(joint.branches[i].shape, key != OUT_OF_PLANE)}


def solve_run(joint: HSSJoint, key: str, workdir: str | Path, *, ccx: str | None = None,
              threads: int | None = None, reuse: bool = True, cancel=None, progress=None,
              fast: bool = False, size: float | None = None, settings=None, started=None
              ) -> list[HJCurve]:
    """Solve one curve (see :func:`run_keys`)."""
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = build_model(joint, _size(size, settings), fast)
    stem = file_stem(f"curva {key}")
    inp = workdir / f"{stem}.inp"
    if started is not None:
        started(curve_title(key), workdir / f"{stem}.sta")
    run = solve_deck(
        inp, lambda path: write_deck(path, m, steels(joint), push=_push(joint, m, key),
                                     initial=0.02, max_increment=INCREMENT, min_increment=1e-4),
        ccx=ccx, threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage("Leyendo los resultados")
    data = {**read_run(run.base, m, joint, key), "code": code_strength(joint, key)}
    inp.with_suffix(".json").write_text(json.dumps(data, indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return [HJCurve(key, converged=run.converged, vtu=vtu, **data)]


# ------------------------------------------------------------------------- the report
def curve_figures(curves: list[HJCurve], folder: str | Path, units=None,
                  size: tuple[float, float] = (6.4, 4.2)) -> dict[str, str]:
    """PNG file of each curve, by its key."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from openconex.report.builder import fmt
    from openconex.units import UnitSystem

    from openfemconex.i18n import tr

    units = units or UnitSystem()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for c in curves:
        kind = Kind.MOMENT if is_moment(c.key) else Kind.FORCE
        value, unit = fmt(1e6, kind, units, 6).split(maxsplit=1)
        k, sx = float(value) / 1e6, 1.0
        label = tr("Giro de la diagonal respecto al cordón [mrad]")
        if is_moment(c.key):
            sx = 1000.0
        else:
            value, length = fmt(100.0, Kind.LENGTH, units, 6).split(maxsplit=1)
            sx, label = float(value) / 100, tr("Indentación [{unit}]", unit=length)
        fig, ax = plt.subplots(figsize=size, dpi=150)
        try:
            ax.plot([sx * x for x, _ in c.points], [k * y for _, y in c.points],
                    color="#1f5fa8", lw=2, marker="o", ms=2.5, label="CalculiX")
            for mark, colour, text in (
                    (c.service_mark, "#2e9e4f", "indentación de 1 % (servicio)"),
                    (c.ultimate_mark, "#d03040", "indentación de 3 % (límite)"),
                    (c.strain_mark, "#c9883a", "deformación plástica de 5 %")):
                if mark is not None:
                    x, y = c.at(mark)
                    ax.plot([sx * x], [k * y], "D", color=colour, ms=7, label=tr(text))
            if c.code > 0:
                ax.axhline(k * c.code, color="#7a4fa3", lw=1.2, ls="--",
                           label=tr("resistencia de diseño analítica (LRFD)"))
            ax.set_xlabel(label)
            ax.set_ylabel(tr("Momento [{unit}]", unit=unit) if is_moment(c.key)
                          else tr("Fuerza de la diagonal [{unit}]", unit=unit))
            ax.set_xlim(left=0)
            ax.set_ylim(bottom=0)
            ax.grid(True, color="#dddddd", lw=0.6)
            ax.legend(fontsize=7, loc="lower right")
            fig.tight_layout()
            fig.savefig(folder / FILES[c.key])
        finally:
            plt.close(fig)
        out[c.key] = FILES[c.key]
    return out


def curve_blocks(curves: list[HJCurve], units, figures: dict[str, str] | None = None) -> list:
    """Report blocks of the curves."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    if not curves:
        return []

    def at(c: HJCurve, mark: float | None, kind: Kind) -> str:
        return "—" if mark is None else fmt(c.at(mark)[1], kind, units)

    rows = []
    for c in curves:
        kind = Kind.MOMENT if is_moment(c.key) else Kind.FORCE
        per = " / rad" if is_moment(c.key) else " / mm"
        rows.append([tr(curve_title(c.key)), at(c, c.service_mark, kind),
                     at(c, c.ultimate_mark, kind), fmt(c.y_u, kind, units), tr(c.limit),
                     fmt(c.code, kind, units) if c.code > 0 else "—",
                     fmt(c.K_i, kind, units) + per if math.isfinite(c.K_i) else tr("rígida")])
    out: list = [
        ("h2", "Curvas del nudo"),
        ("p", "La diagonal sola, empujada, tirada o girada hasta pasar la resistencia del nudo, "
              "con el cordón sujeto en sus dos extremos y sin factores: describe el "
              "comportamiento, no la resistencia de diseño. La indentación y el giro son los "
              "del pie de la diagonal respecto al cordón. En un nudo K se mueve la diagonal 1 "
              "con el extremo de la 2 sujeto: las dos fuerzas se equilibran en la cara del "
              "cordón y cuenta la mayor indentación. Las marcas de 1 % y 3 % del ancho del "
              "cordón son los límites de servicio y último del IIW y de CIDECT; AISC 360-22 no "
              "da ninguno en números. K_i es la secante a un tercio del último valor útil.",
         "note"),
        ("table", ["Curva", "Con 1 %", "Con 3 %", "Último valor útil", "Límite",
                   "Resistencia de diseño analítica", "Rigidez K_i"], rows, set())]
    turns = [[tr(curve_title(c.key)), fmt(20 * c.EI / c.K_i, Kind.LENGTH, units),
              fmt(2 * c.EI / c.K_i, Kind.LENGTH, units)]
             for c in curves if is_moment(c.key) and 0 < c.K_i < math.inf]
    if turns:
        out += [("p", "Con diagonales más largas que la primera columna el nudo se comporta como "
                      "rígido (K_i L / EI ≥ 20) y con las más cortas que la segunda, como simple "
                      "(K_i L / EI ≤ 2), con los límites del comentario de AISC 360-22 B3.4.", ""),
                ("table", ["Curva", "Rígido desde", "Simple hasta"], turns, {1, 2})]
    found = [(tr(curve_title(c.key)), figures[c.key]) for c in curves if c.key in (figures or {})]
    if found:
        out.append(("figs", "Curvas", found, False))
    if any(not c.converged for c in curves):
        out.append(("p", "Una curva que se detuvo antes del final previsto termina en el último "
                         "incremento resuelto.", ""))
    return out
