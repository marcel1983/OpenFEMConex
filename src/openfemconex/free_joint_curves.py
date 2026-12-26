# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Curve of each loaded member of a free joint, from the CalculiX model of
:mod:`openfemconex.free_joint.fem`.

The end of one member moves in the direction of one of its forces with no other load:

* **Moment-rotation** (``Mx``, ``My`` or ``Mz``): the rotation of the end less the elastic one of
  the member between the joint and that end;
* **Force-displacement** (``N``, ``Vy`` or ``Vz``): the displacement of the end, along the axis
  less the elastic stretch of the member.

As in :mod:`.ar_curves`, they describe the behaviour, with nominal strengths and no resistance
factors: they are not a design strength. If the plates can buckle under the largest force of the
curve, it is that of the joint with their initial bow (:mod:`openfemconex.free_joint.buckling`).
The bending of the member that holds the joint, between
its supports, is part of the displacement.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.units import Kind

from openfemconex.ar_curves import DISPLACEMENT, INCREMENT, ROTATION, ARCurve
from openfemconex.ch_curves import WELDED
from openfemconex.free_joint import FreeJoint, resolve
from openfemconex.free_joint.buckling import with_bow
from openfemconex.free_joint.fem import (
    Drive,
    bolt_forces,
    bolt_slips,
    drive_curve,
    weld_lines,
    weld_strength,
    write_inp,
    write_vtu,
)
from openfemconex.free_joint.mesh import FreeMesh
from openfemconex.free_joint.mesh import build as mesh
from openfemconex.free_joint.model import COMPONENTS, Forces
from openfemconex.free_joint.pieces import lengths, shape_of
from openfemconex.free_joint.steels import grade_of
from openfemconex.free_joint_checks import weld_windows, whole_welds
from openfemconex.model import E_STEEL
from openfemconex.shear_tab_fem import DELTA_MAX

__all__ = ["FreeCurve", "curve_blocks", "curve_figures", "curve_keys", "curve_title", "solve_curve"]

SEPARATOR = "|"


@dataclass
class FreeCurve(ARCurve):
    """``key`` is ``<member>|<force>|<+ or ->``; ``bolt``, the largest deformation of a shear
    plane over its ultimate one, and ``weld``, the largest force or deformation of a fillet over
    its nominal strength or its deformation at fracture."""

    tension: list[float] = field(default_factory=list)
    """Largest tension of a bolt over its nominal strength, by point."""

    @property
    def member(self) -> str:
        return self.key.split(SEPARATOR)[0]

    @property
    def turns(self) -> bool:
        """Moment-rotation; otherwise force-displacement."""
        return self.key.split(SEPARATOR)[1].startswith("M")

    @property
    def tension_mark(self) -> float | None:
        return self._crossing(self.tension)

    @property
    def end(self) -> float:
        mark = self.tension_mark
        return super().end if mark is None else min(super().end, mark)

    @property
    def limit(self) -> str:
        if self.tension_mark == self.end:
            return TENSION_LIMIT
        if self.weld_mark == self.end:
            return WELD_LIMIT
        return super().limit


TENSION_LIMIT = "primer perno en su resistencia a tracción"
BOLT_LIMIT = "primer perno en su deformación última"
WELD_LIMIT = "primer filete en su resistencia o deformación última"
NAMES = {"N": "fuerza axial", "Vy": "cortante Vy", "Vz": "cortante Vz", "Mx": "torsión Mx",
         "My": "momento My", "Mz": "momento Mz"}


def strengths(joint: FreeJoint, member: str) -> dict[str, float]:
    """Yield strength of a member for each of its forces [N, N·mm], to scale them: F_y A,
    0.6 F_y of the walls along the force, F_y Z. For the torsion, F_y Z about z or, in a tube,
    0.6 F_y of its walls."""
    m = joint.member(member)
    s, Fy = shape_of(m), grade_of(m.grade).Fy
    return {"N": Fy * s.area, "Vy": 0.6 * Fy * s.shear_area("y"),
            "Vz": 0.6 * Fy * s.shear_area("z"), "Mx": Fy * s.torsion,
            "My": Fy * s.plastic("y"), "Mz": Fy * s.plastic("z")}


def curve_keys(joint: FreeJoint, combos: Iterable) -> list[str]:
    """The curve of each loaded member: of its largest moment or, without one, of its largest
    force, both over the strength of the member, in the sense of the load."""
    out = []
    for m in joint.members:
        if m.supported:
            continue
        own = [c.forces[m.name] for c in combos if m.name in c.forces]
        top = strengths(joint, m.name)
        found = [(k.startswith("M"), abs(getattr(f, k)) / top[k], k, getattr(f, k))
                 for f in own for k in COMPONENTS if k in m.carries and getattr(f, k)]
        if found:
            _, _, k, value = max(found)
            out.append(SEPARATOR.join((m.name, k, "+" if value > 0 else "-")))
    return out


def curve_title(key: str) -> str:
    from openfemconex.i18n import tr

    member, force, sign = key.split(SEPARATOR)
    kind = "Curva momento-giro de {member}, {force}" if force.startswith("M") \
        else "Curva fuerza-desplazamiento de {member}, {force}"
    return tr(kind, member=member, force=tr(NAMES[force]) + (" +" if sign == "+" else " −"))


def _elastic(m: FreeMesh, member: str, force: str) -> float:
    """Elastic displacement or rotation of the end of a member by unit of its force, over its
    length outside the joint; 0 where it is not taken out."""
    joint = m.source.joint
    b = joint.member(member)
    s, x = shape_of(b), b.axes()[0]
    start = max(0.0, min(float(p.world(q) @ x) for p in m.source.pieces.values()
                         if p.member == member for q in p.outline))
    L = lengths(b)[1] - start
    if force == "N":
        return L / (E_STEEL * s.area)
    if force in ("My", "Mz") and s.straight(force[1]):
        return L / (E_STEEL * s.inertia(force[1]))
    return 0.0


def read_curve(dat: Path, m: FreeMesh, key: str, points: list[tuple[float, float]]) -> dict:
    """Data of a curve from the tables that ccx prints at each increment."""
    from openfemconex.results import read_dat_history

    member, force, sign = key.split(SEPARATOR)
    way, elastic = 1.0 if sign == "+" else -1.0, _elastic(m, member, force)

    def tables(name: str) -> list[dict]:
        return [t for _, t in read_dat_history(dat, name)]

    n = len(points) - 1
    bolt, tension, weld = [0.0], [0.0], [0.0]
    if m.planes:
        shears = tables("stresses/BOLTS")
        for k, u in enumerate(tables("displacements/BOLTPOINTS")[:n]):
            bolt.append(max(float(np.linalg.norm(v)) for v in bolt_slips(m, u)) / DELTA_MAX)
            pulls = bolt_forces(m, shears[k], u, None)[1]
            # the spring yields at the strength: a millesimal less is already the plateau
            tension.append(max(T / (0.999 * p.bolt.Fnt * p.bolt.area)
                               for T, p in zip(pulls, m.planes, strict=True)))
    if any(w.face for w in m.fillets):
        stresses = tables("stresses/WELDS")
        for k, u in enumerate(tables("displacements/WELDPOINTS")[:n]):
            worst = 0.0
            for w in whole_welds(m, weld_lines(m, stresses[k], u, None)):
                for q, angle, moved in weld_windows(w):
                    worst = max(worst, moved, float(np.linalg.norm(q))
                                / weld_strength(w.size, w.FEXX,
                                                0.0 if w.groove else angle))
            weld.append(worst)
    curve = [(way * (x - F * elastic), way * F) for x, F in points]
    return {"points": curve, "bolt": bolt if m.planes else [0.0] * (n + 1),
            "tension": tension if m.planes else [0.0] * (n + 1),
            "weld": weld if len(weld) > 1 else [0.0] * (n + 1),
            "reference": strengths(m.source.joint, member)[force]}


def solve_curve(joint: FreeJoint, key: str, workdir: str | Path, *, ccx: str | None = None,
                threads: int | None = None, reuse: bool = True, cancel=None, progress=None,
                fast: bool = False, settings=None, started=None) -> FreeCurve:
    """Solve the curve ``key`` of :func:`curve_keys`."""
    from openfemconex.ar_fem import solve_deck
    from openfemconex.free_joint_project import mesh_size
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    m = mesh(resolve(joint), mesh_size(settings, fast))
    member, force, sign = key.split(SEPARATOR)
    amount = DISPLACEMENT if m.planes else WELDED
    if force.startswith("M"):
        amount = ROTATION + strengths(joint, member)[force] * _elastic(m, member, force)
    drive = Drive(member, force, amount if sign == "+" else -amount)
    stem = file_stem("curva " + key.replace(SEPARATOR, " ").replace("-", "neg"))
    inp = workdir / f"{stem}.inp"

    def solve(path: Path, write):
        run = solve_deck(path, write, ccx=ccx, threads=threads, reuse=reuse, cancel=cancel,
                         stage=stage)
        path.with_suffix(".json").write_text("{}")  # marks the deck as solved
        return run

    def solve_drive(path: Path, model: FreeMesh):
        if started is not None:
            started(curve_title(key), path.with_suffix(".sta"))
        run = solve(path, lambda p: write_inp(
            p, model, [], method=None, drive=drive, initial=0.02, largest=INCREMENT, least=1e-4,
            history=True))
        if run.step == 0:
            path.with_suffix(".json").unlink()
            raise RuntimeError(f"CalculiX no convergió en el primer incremento; vea {run.log}")
        return run, drive_curve(run.base.with_suffix(".dat"), model)

    run, points = solve_drive(inp, m)
    largest = max((F for _, F in points), key=abs)
    stage("Buscando la carga crítica de pandeo")
    buckling, m = with_bow(m, [Forces(member, **{force: largest})], run.base, None, solve)
    if buckling.bow:
        stage("Resolviendo con la curvatura inicial de pandeo")
        run, points = solve_drive(inp.with_name(f"{inp.stem}_curva.inp"), m)
    stage("Leyendo los resultados")
    data = read_curve(run.base.with_suffix(".dat"), m, key, points)
    inp.with_suffix(".json").write_text(json.dumps(data, indent=1))
    vtu = write_vtu(inp.with_suffix(".vtu"), m, run.base.with_suffix(".frd"))
    return FreeCurve(key, converged=run.converged, vtu=vtu, **data)


# ------------------------------------------------------------------------- the report
def curve_figures(curves: list[FreeCurve], folder: str | Path, units=None,
                  size: tuple[float, float] = (6.4, 4.2)) -> dict[str, str]:
    """PNG files of the curves, by key."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from openconex.report.builder import fmt
    from openconex.units import UnitSystem

    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    units, folder = units or UnitSystem(), Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for n, c in enumerate(curves, start=1):
        kind = Kind.MOMENT if c.turns else Kind.FORCE
        value, unit = fmt(1e8, kind, units, 6).split(maxsplit=1)
        k, across = float(value) / 1e8, 1000.0 if c.turns else 1.0
        fig, ax = plt.subplots(figsize=size, dpi=150)
        try:
            ax.plot([across * x for x, _ in c.points], [k * y for _, y in c.points],
                    color="#1f5fa8", lw=2, marker="o", ms=2.5, label="CalculiX")
            for mark, colour, text in ((c.bolt_mark, "#d03040", BOLT_LIMIT),
                                       (c.tension_mark, "#7a4fb0", TENSION_LIMIT),
                                       (c.weld_mark, "#c9883a", WELD_LIMIT)):
                if mark is not None:
                    x, y = c.at(mark)
                    ax.plot([across * x], [k * y], "D", color=colour, ms=7, label=tr(text))
            if c.reference <= 2.5 * max(y for _, y in c.points):
                ax.axhline(k * c.reference, color="#2e9e4f", lw=1.2, ls="--",
                           label=tr("fluencia de la barra"))
            ax.set_xlabel(tr("Giro de la unión [mrad]") if c.turns
                          else tr("Desplazamiento del extremo de la barra [mm]"))
            ax.set_ylabel(tr("Momento [{unit}]", unit=unit) if c.turns
                          else tr("Fuerza [{unit}]", unit=unit))
            ax.set_xlim(left=0)
            ax.set_ylim(bottom=0)
            ax.grid(True, color="#dddddd", lw=0.6)
            ax.legend(fontsize=7, loc="lower right")
            fig.tight_layout()
            out[c.key] = f"{file_stem(f'curva_{n}')}.png"
            fig.savefig(folder / out[c.key])
        finally:
            plt.close(fig)
    return out


def curve_blocks(curves: list[FreeCurve], units, figures: dict[str, str] | None = None) -> list:
    """Report blocks of the curves."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    if not curves:
        return []
    rows = []
    for c in curves:
        kind = Kind.MOMENT if c.turns else Kind.FORCE
        stiffness = tr("rígida") if not math.isfinite(c.K_i) else \
            fmt(c.K_i, kind, units) + (" / rad" if c.turns else " / mm")
        rows.append([curve_title(c.key), fmt(c.y_u, kind, units), tr(c.limit),
                     f"{1000 * c.x_u:.1f} mrad" if c.turns else fmt(c.x_u, Kind.LENGTH, units),
                     f"{c.y_u / c.reference:.2f}", stiffness])
    out: list = [
        ("h2", "Curvas de las barras"),
        ("p", "El extremo de una barra se mueve o gira en el sentido de su carga mayor, sin otras "
              "cargas y sin factores, hasta pasar la resistencia de la unión. Describe el "
              "comportamiento, no la resistencia de diseño. Del giro y del desplazamiento axial "
              "se descuenta lo elástico de la barra; incluyen lo que se deforma la barra que "
              "sostiene el nudo. K_i es la secante a un tercio del máximo.", "note"),
        ("table", ["Curva", "Máximo", "Límite", "Giro o desplazamiento", "Máximo / fluencia",
                   "Rigidez K_i"], rows, set())]
    figs = [(curve_title(k), name) for k, name in (figures or {}).items()]
    if figs:
        out.append(("figs", "Curvas", figs, False))
    if any(not c.converged for c in curves):
        out.append(("p", "Una curva que se detuvo antes del final previsto termina en el último "
                         "incremento resuelto.", ""))
    return out
