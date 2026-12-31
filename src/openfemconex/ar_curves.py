# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Curves of the braces at a beam-column joint, from the CalculiX model of :mod:`.ar_fem`.

* **Force-displacement** of each brace, in tension and in compression: the end of its
  segment is moved along its axis with no other load. The displacement is that of the
  joint: the elastic stretch of the segment past the joint and the motion of the column
  axis are taken out.
* **Moment-rotation** of the joint: the end of the beam turns under pure moment, with the
  braces free. The gussets stiffen the corner, so a "simple" beam connection with a gusset
  takes moment. The rotation is that of the beam over the column, without the elastic
  bending of the beam segment.

  A joint of a special concentrically braced frame (SCBF) with a simple beam connection has
  to turn 0.025 rad (AISC 341-22 F2.6b(a)): it is solved in both senses and
  :func:`rotation_checks` compares the rotation that each curve reaches before a failure.

At an HSS column the curve also ends where the wall moves 3 % of the width of its face
(IIW and CIDECT) relative to the side walls: past that yield line mechanism it hangs like a
membrane and the force keeps growing.

They describe the behaviour of the joint, not its design strength: bolts with their nominal
strength and no resistance factors. The first bolt that reaches its ultimate deformation
(0.34 in, AISC Manual Part 7) and the first fillet that reaches its nominal strength are
marked and limit the curve; their rupture is not modelled.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from openconex.connections.bracing.corner import BeamColumnBrace, BracingForces
from openconex.core.checks import CheckResult
from openconex.core.loads import Method
from openconex.kernel.design import Calc
from openconex.units import Kind

from openfemconex.ar_fem import (
    CJP,
    INDENTATION,
    STRAIN_LIMIT,
    Curve,
    _peeq_by_part,
    bolt_results,
    build_model,
    expected_beam,
    indentations,
    numbering,
    solve_deck,
    weld_line,
    write_inp,
    write_vtu,
)
from openfemconex.ar_mesh import ARModel
from openfemconex.model import E_STEEL
from openfemconex.shear_tab_fem import DELTA_MAX

__all__ = ["ARCurve", "curve_blocks", "curve_figures", "curve_keys", "curve_title",
           "rotation_checks", "solve_curve"]

MOMENT = "moment"
MOMENT_BACK = "moment.negative"
"""The beam turned in the other sense: its top flange in compression."""
ROTATION_KEYS = (MOMENT, MOMENT_BACK)
REQUIRED_ROTATION = 0.025
"""AISC 341-22 F2.6b(a) [rad]."""
TENSION, COMPRESSION = "tension", "compression"
DISPLACEMENT = 16.0
"""Displacement of the end of a brace [mm]: past the ultimate deformation of a bolt."""
ROTATION = 0.04
"""Rotation of the joint aimed at [rad], besides the bending of the beam segment."""
INCREMENT = 0.05
WALL_LIMIT = "pared de la columna HSS desplazada 3 % de su ancho"


@dataclass
class ARCurve:
    key: str
    """``<role>.tension``, ``<role>.compression`` or ``moment``."""
    points: list[tuple[float, float]]
    """(displacement [mm], force [N]) or (rotation [rad], moment [N·mm]), from (0, 0),
    positive in the direction of the run."""
    bolt: list[float]
    """Largest deformation of a bolt over its ultimate one, by point."""
    weld: list[float]
    """Largest force of a fillet over its nominal strength, by point."""
    reference: float
    """Yield strength of the brace, F_y A_g [N], or plastic moment of the beam [N·mm]."""
    converged: bool
    vtu: Path | None = None
    EI: float = 0.0
    """Of the beam (moment curve) [N·mm²]."""
    sideways: list[float] = field(default_factory=list)
    """Out-of-plane displacement of the end of the brace, by point [mm]."""
    other_weld: list[float] = field(default_factory=list)
    """As ``weld`` without the fillets of the gussets (moment curves)."""
    strain: list[float] = field(default_factory=list)
    """Largest plastic strain of a part other than the beam over ``STRAIN_LIMIT``, by point
    (moment curves)."""

    wall: list[float] = field(default_factory=list)
    """HSS column: largest displacement of its wall over its limit, by point."""

    def _crossing(self, values: list[float]) -> float | None:
        """Position (point number, with its fraction) where ``values`` reach 1."""
        for i, (v0, v1) in enumerate(zip(values, values[1:], strict=False)):
            if v0 < 1.0 <= v1:
                return i + (1.0 - v0) / (v1 - v0)
        return None

    def at(self, position: float) -> tuple[float, float]:
        """(x, y) at a position; a rigid joint has several points at the same x."""
        i = min(int(position), len(self.points) - 2)
        (x0, y0), (x1, y1) = self.points[i:i + 2]
        f = position - i
        return x0 + f * (x1 - x0), y0 + f * (y1 - y0)

    @property
    def bolt_mark(self) -> float | None:
        """Position of the first bolt at its ultimate deformation."""
        return self._crossing(self.bolt)

    @property
    def weld_mark(self) -> float | None:
        """Position of the first fillet at its nominal strength."""
        return self._crossing(self.weld)

    @property
    def wall_mark(self) -> float | None:
        """Position where the wall of an HSS column reaches its displacement limit."""
        return self._crossing(self.wall)

    @property
    def end(self) -> float:
        """End of the useful curve: the first bolt, fillet or wall of a tube at its limit,
        or the peak."""
        marks = [v for v in (self.bolt_mark, self.weld_mark, self.wall_mark) if v is not None]
        peak = max(range(len(self.points)), key=lambda i: self.points[i][1])
        return min([*marks, float(peak)])

    @property
    def x_u(self) -> float:
        return self.at(self.end)[0]

    @property
    def y_u(self) -> float:
        """Largest force or moment up to ``end``."""
        end = self.end
        return max([y for _, y in self.points[:int(end) + 1]] + [self.at(end)[1]])

    @property
    def rotation(self) -> tuple[float, str]:
        """Rotation of the joint before a failure, and the failure. The fillets of the
        gussets do not count: AISC 341-22 F2.6c.4 makes them stronger than the gusset, which
        yields next to them, and has its own check. The moment may stop growing, but not lose
        a fifth of its largest value."""
        marks = [(self.bolt_mark, "primer perno en su deformación última"),
                 (self._crossing(self.other_weld or self.weld),
                  "primer filete en su resistencia nominal"),
                 (self._crossing(self.strain), "deformación plástica límite de una pieza")]
        found = [(p, text) for p, text in marks if p is not None]
        peak = 0.0
        for i, (_, y) in enumerate(self.points):
            peak = max(peak, y)
            if y < 0.8 * peak:
                found.append((float(i), "pérdida de resistencia"))
                break
        last = "fin de la curva" if self.converged else "el modelo no avanzó más"
        position, text = min([*found, (float(len(self.points) - 1), last)], key=lambda v: v[0])
        return self.at(position)[0], text

    @property
    def limit(self) -> str:
        end = self.end
        if self.bolt_mark == end:
            return "primer perno en su deformación última"
        if self.weld_mark == end:
            return "primer filete en su resistencia nominal"
        if self.wall_mark == end:
            return WALL_LIMIT
        if self.points[-1][0] > 1.02 * self.x_u:
            return "pandeo de la cartela" if self.key.endswith(COMPRESSION) \
                else "resistencia máxima"
        return "fin de la curva" if self.converged else "el modelo no avanzó más"

    @property
    def K_i(self) -> float:
        """Initial stiffness: secant at a third of ``y_u``."""
        target = self.y_u / 3
        for (x0, y0), (x1, y1) in zip(self.points, self.points[1:], strict=False):
            if y0 <= target <= y1 and y1 > y0:
                x = x0 + (x1 - x0) * (target - y0) / (y1 - y0)
                return target / x if x > 0 else math.inf
        return math.inf


def curve_keys(conn: BeamColumnBrace) -> list[str]:
    """Curves of a joint: two per brace and the moment-rotation."""
    return [f"{role}.{way}" for role, _ in conn.sides()
            for way in (TENSION, COMPRESSION)] + [MOMENT]


def curve_title(key: str) -> str:
    """Spanish name of a curve; also that of its files."""
    if key in ROTATION_KEYS:
        return "Curva momento-giro" + (" en el otro sentido" if key == MOMENT_BACK else "")
    role, way = key.split(".")
    return ("Curva del arriostre " + ("superior" if role == "upper" else "inferior")
            + (" en tracción" if way == TENSION else " en compresión"))


def _beam(conn: BeamColumnBrace) -> tuple[float, float]:
    """(M_p, E I) of the beam, from its rectangles."""
    s = conn.beam
    hw = s.d - 2 * s.tf
    Z = s.bf * s.tf * (s.d - s.tf) + s.tw * hw ** 2 / 4
    inertia = (s.bf * s.d ** 3 - (s.bf - s.tw) * hw ** 3) / 12
    return s.material.Fy * Z, E_STEEL * inertia


GUSSET_WELDS = (".beam", ".column", ".column_back")
"""End of the names of the groups of fillets that join a gusset to the beam or the column."""


def weld_ratio(u: dict, m: ARModel, gussets: bool = True) -> float:
    """Largest force of a fillet over its nominal strength (AISC 360-22 J2.4), with those of
    the gussets to the beam and the column or without them."""
    worst = 0.0
    for w in m.welds:
        if w.group == CJP or not gussets and w.group.endswith(GUSSET_WELDS):
            continue
        normal, shear = weld_line(u, m, w)
        r = math.hypot(normal, shear)
        if r > 0:
            kd = 1.0 + 0.5 * math.sin(math.atan2(normal, shear)) ** 1.5
            worst = max(worst, r / (0.6 * w.FEXX * kd * w.size / math.sqrt(2)))
    return worst


def _bolt_ratio(u: dict, m: ARModel) -> float:
    return max((d / DELTA_MAX for rows in bolt_results(u, m, None).values()
                for _, d, _ in rows), default=0.0)


def read_curve(dat: Path, m: ARModel, conn: BeamColumnBrace, key: str) -> dict:
    """Points of a curve and the state of its bolts and fillets, from the .dat file."""
    from openfemconex.results import read_dat_history

    num = numbering(m)
    back = -1.0 if key == MOMENT_BACK else 1.0
    joints = read_dat_history(dat, "displacements/JOINTS")
    ends = read_dat_history(dat, "displacements/ENDS")
    forces = read_dat_history(dat, "forces/ENDS")
    column = read_dat_history(dat, "displacements/COLUMNLINE")
    Mp, EI = _beam(conn)
    out: dict = {"points": [(0.0, 0.0)], "bolt": [0.0], "weld": [0.0], "sideways": [0.0],
                 "reference": Mp, "EI": EI}
    if key in ROTATION_KEYS:
        out["other_weld"], out["strain"] = [0.0], _strains(dat.with_suffix(".frd"), m)
    if key not in ROTATION_KEYS:
        role, way = key.split(".")
        sign = 1.0 if way == TENSION else -1.0
        brace = dict(conn.sides())[role].brace
        from openconex.connections.bracing.brace import steel_grade

        area = brace.section.area
        out.update(reference=steel_grade(brace.grade, conn.library).Fy * area, EI=0.0)
        ref, _, control = num.braces[role]
        ex, ez = m.brace_axes[role]
    for (_, u), (_, ue), (_, rf), (_, uc) in zip(joints, ends, forces, column, strict=False):
        if key in ROTATION_KEYS:
            top = np.mean([uc[i][0] for i in m.column_line[0]])
            low = np.mean([uc[i][0] for i in m.column_line[1]])
            M = float(rf[num.beam[1]][1])
            x = float(ue[num.beam[1]][1]) - float(top - low) / conn.beam.d
            x = back * (x - M * (m.beam_x - conn.ec) / EI)
            # the gusset stiffens the beam segment: a rigid joint does not turn back
            x = max(x, out["points"][-1][0])
            y, side = back * M, 0.0
        else:
            axis = np.mean([uc[i] for i in m.column_axis], axis=0)
            F = float(rf[control][0])
            x = sign * (float(ue[control][0]) - float(axis[0] * ex + axis[2] * ez)
                        - F * m.brace_lengths[role] / (E_STEEL * area))
            y, side = sign * F, float(ue[ref][1])
        out["points"].append((x, y))
        out["bolt"].append(_bolt_ratio(u, m))
        out["weld"].append(weld_ratio(u, m))
        if key in ROTATION_KEYS:
            out["other_weld"].append(weld_ratio(u, m, gussets=False))
        out["sideways"].append(side)
        if m.wall:
            worst = max(abs(v) for v in indentations(uc, m).values())
            out.setdefault("wall", [0.0]).append(worst / (INDENTATION * conn.column.bf))
    if key in ROTATION_KEYS:  # the last increment may be in only one of the two files
        n = len(out["points"])
        out["strain"] = (out["strain"] + out["strain"][-1:] * n)[:n]
    return out


def _strains(frd: Path, m: ARModel) -> list[float]:
    """Largest plastic strain of a part over its limit, by point from zero. The beam does not
    count: a plastic hinge of the beam next to the gussets is not a failure of the joint."""
    from openfemconex.results import read_frd_history

    out = [0.0]
    for ids, values in read_frd_history(frd, "PE") if frd.exists() else []:
        peeq, keep = np.zeros(m.mesh_nodes), ids <= m.mesh_nodes
        peeq[ids[keep] - 1] = values[keep]
        parts = _peeq_by_part(peeq, m)
        parts.pop("beam", None)
        out.append(max(parts.values(), default=0.0) / STRAIN_LIMIT)
    return out


def solve_curve(conn: BeamColumnBrace, key: str, workdir: str | Path, *, ccx: str | None = None,
                threads: int | None = None, reuse: bool = True, cancel=None, progress=None,
                fast: bool = False, size: float | None = None, settings=None, started=None,
                seismic: bool = False) -> ARCurve:
    """Solve one curve (see :func:`curve_keys`). ``seismic`` gives the beam its expected
    strength in the moment curves (:func:`openfemconex.ar_fem.expected_beam`)."""
    from openfemconex.i18n import tr
    from openfemconex.solve import file_stem

    def stage(text: str) -> None:
        if progress is not None:
            progress(tr(text))

    if size is None and settings is not None and getattr(settings, "size_fine", None):
        size = settings.size_fine
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    stage("Generando la malla")
    turned = seismic and key in ROTATION_KEYS
    m = build_model(expected_beam(conn) if turned else conn, size, fast)
    if key in ROTATION_KEYS:
        Mp, EI = _beam(conn)
        amount = ROTATION + Mp * (m.beam_x - conn.ec) / EI
        run_of = Curve("", -amount if key == MOMENT_BACK else amount)
    else:
        role, way = key.split(".")
        amount = max(DISPLACEMENT, 1.5 * INDENTATION * conn.column.bf if m.wall else 0.0)
        run_of = Curve(role, amount if way == TENSION else -amount)
    stem = file_stem(f"curva {key}")
    inp = workdir / f"{stem}.inp"
    if started is not None:
        started(curve_title(key), workdir / f"{stem}.sta")
    run = solve_deck(
        inp, lambda path: write_inp(path, m, BracingForces(), conn.ec, curve=run_of,
                                    initial=0.02, max_increment=INCREMENT, min_increment=1e-4),
        ccx=ccx, threads=threads, reuse=reuse, cancel=cancel, stage=stage)
    if run.step == 0:
        raise RuntimeError(f"ccx did not converge on the first increment; see {run.log}")
    stage("Leyendo los resultados")
    data = read_curve(inp.with_suffix(".dat"), m, conn, key)
    inp.with_suffix(".json").write_text(json.dumps(data, indent=1))
    vtu = write_vtu(workdir / f"{stem}.vtu", m, inp.with_suffix(".frd"))
    return ARCurve(key, converged=run.converged, vtu=vtu, **data)


def rotation_checks(curves: list[ARCurve]) -> list[CheckResult]:
    """Required rotation of a simple beam connection of an SCBF against the one that each
    curve reaches before a failure (:attr:`ARCurve.rotation`)."""
    out = []
    for c in curves:
        if c.key not in ROTATION_KEYS:
            continue
        clause = "AISC 341-22 F2.6b(a); FEM"
        t = Calc(Method.LRFD, "AISC 341-22 · FEM")
        need = t.step(r"\theta_r", r"0.025\ \text{rad}", REQUIRED_ROTATION, clause=clause)
        have = t.step(r"\theta_u", r"\text{FEM}", c.rotation[0], clause="FEM")
        name = "fem_rotation" if c.key == MOMENT else "fem_rotation_negative"
        r = t.result(f"bracing.beam_column.{name}", clause, need, have, Kind.DIMENSIONLESS)
        out.append(r.model_copy(update={"text_id": f"check.bracing.{name}"}))
    return out


# ------------------------------------------------------------------------- the report
def curve_figures(curves: list[ARCurve], folder: str | Path, units=None,
                  size: tuple[float, float] = (6.4, 4.2)) -> dict[str, str]:
    """PNG files of the curves: one per brace, with tension and compression, under its
    role, and that of the moment under ``moment``."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from openconex.report.builder import fmt
    from openconex.units import UnitSystem

    from openfemconex.i18n import tr

    units = units or UnitSystem()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    groups: dict[str, list[ARCurve]] = {}
    for c in curves:
        groups.setdefault(c.key.split(".")[0], []).append(c)
    out = {}
    for group, items in groups.items():
        kind = Kind.MOMENT if group == MOMENT else Kind.FORCE
        value, unit = fmt(1e6, kind, units, 6).split(maxsplit=1)
        k = float(value) / 1e6
        fig, ax = plt.subplots(figsize=size, dpi=150)
        try:
            seen: set[str] = set()
            for c in items:
                sign = -1.0 if c.key.endswith(COMPRESSION) or c.key == MOMENT_BACK else 1.0
                sx = sign * (1000.0 if group == MOMENT else 1.0)
                ax.plot([sx * x for x, _ in c.points], [sign * k * y for _, y in c.points],
                        color="#1f5fa8", lw=2, marker="o", ms=2.5,
                        label=None if "c" in seen else "CalculiX")
                seen.add("c")
                for mark, colour, text in (
                        (c.bolt_mark, "#d03040", "primer perno en su deformación última"),
                        (c.weld_mark, "#c9883a", "primer filete en su resistencia nominal"),
                        (c.wall_mark, "#7a4fa3", WALL_LIMIT)):
                    if mark is not None:
                        x, y = c.at(mark)
                        ax.plot([sx * x], [sign * k * y], "D", color=colour, ms=7,
                                label=None if text in seen else tr(text))
                        seen.add(text)
                if c.reference <= 2.5 * max(y for _, y in c.points):
                    text = ("momento plástico de la viga M_p" if group == MOMENT
                            else "fluencia del arriostre F_y A_g")
                    ax.axhline(sign * k * c.reference, color="#2e9e4f", lw=1.2, ls="--",
                               label=None if text in seen else tr(text))
                    seen.add(text)
            if group == MOMENT:
                ax.set_xlabel(tr("Giro de la viga respecto a la columna [mrad]"))
                ax.set_ylabel(tr("Momento [{unit}]", unit=unit))
                if len(items) > 1:  # both senses: the rotation AISC 341-22 asks for
                    for x in (-REQUIRED_ROTATION, REQUIRED_ROTATION):
                        ax.axvline(1000 * x, color="#7a4fa3", lw=1.0, ls=":",
                                   label=tr("giro requerido, 0.025 rad") if x > 0 else None)
                    ax.axhline(0, color="#777777", lw=0.8)
                    ax.axvline(0, color="#777777", lw=0.8)
                else:
                    ax.set_xlim(left=0)
                    ax.set_ylim(bottom=0)
            else:
                ax.set_xlabel(tr("Desplazamiento de la unión en el eje del arriostre [mm]"))
                ax.set_ylabel(tr("Fuerza del arriostre, tracción + [{unit}]", unit=unit))
                ax.axhline(0, color="#777777", lw=0.8)
                ax.axvline(0, color="#777777", lw=0.8)
            ax.grid(True, color="#dddddd", lw=0.6)
            ax.legend(fontsize=7, loc="lower right")
            fig.tight_layout()
            name = f"curva_{group}.png"
            fig.savefig(folder / name)
        finally:
            plt.close(fig)
        out[group] = name
    return out


def _stiffness(c: ARCurve, units) -> str:
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    if not math.isfinite(c.K_i):
        return tr("rígida")
    if c.key in ROTATION_KEYS:
        return fmt(c.K_i, Kind.MOMENT, units) + " / rad"
    return fmt(c.K_i, Kind.FORCE, units) + " / mm"


def curve_blocks(curves: list[ARCurve], units, figures: dict[str, str] | None = None) -> list:
    """Report blocks of the curves: what limits each, its strength and its stiffness."""
    from openconex.report.builder import fmt

    from openfemconex.i18n import tr

    figures = figures or {}
    out: list = []
    pulls = [c for c in curves if c.key not in ROTATION_KEYS]
    if pulls:
        rows = []
        for c in pulls:
            side = c.sideways[-1] if c.sideways else 0.0
            rows.append([tr(curve_title(c.key)), fmt(c.y_u, Kind.FORCE, units), tr(c.limit),
                         fmt(c.x_u, Kind.LENGTH, units),
                         f"{c.y_u / c.reference:.2f}" if c.reference > 0 else "—",
                         _stiffness(c, units), fmt(abs(side), Kind.LENGTH, units)])
        out += [("h2", "Curvas fuerza-desplazamiento de los arriostres"),
                ("p", "Cada arriostre, solo, tirado y empujado hasta pasar la resistencia de la "
                      "unión, sin factores: describe el comportamiento, no la resistencia de "
                      "diseño. El desplazamiento es el de la unión: descuenta el alargamiento "
                      "elástico del tramo de arriostre y el movimiento de la columna. K_i (la "
                      "secante a un tercio de P_u) da el resorte axial de la unión para el "
                      "modelo de la estructura.", "note"),
                ("table", ["Curva", "P_u", "Límite", "Desplazamiento en P_u", "P_u / F_y A_g",
                           "Rigidez K_i", "Desplazamiento lateral final"], rows, set())]
        for role in ("upper", "lower"):
            if role in figures:
                title = tr("Arriostre superior" if role == "upper" else "Arriostre inferior")
                out.append(("figs", title, [(title, figures[role])], False))
    turns = [c for c in curves if c.key in ROTATION_KEYS]
    for c in turns:
        rows = [[tr("Momento alcanzado M_u ({limit})", limit=tr(c.limit)),
                 fmt(c.y_u, Kind.MOMENT, units)],
                ["Momento plástico de la viga M_p = F_y Z", fmt(c.reference, Kind.MOMENT, units)],
                ["M_u / M_p", f"{c.y_u / c.reference:.2f}"],
                ["Giro en M_u", f"{c.x_u:.4f} rad"],
                ["Rigidez inicial K_i (secante a M_u/3)", _stiffness(c, units)]]
        if len(turns) > 1:  # AISC 341-22
            rows.append([tr("Giro antes de una rotura ({limit}), sin contar los filetes de las "
                            "cartelas", limit=tr(c.rotation[1])), f"{c.rotation[0]:.4f} rad"])
        if math.isfinite(c.K_i) and c.EI > 0:
            rows.append(["Rígida (K_i L / EI ≥ 20) con vigas de más de",
                         fmt(20 * c.EI / c.K_i, Kind.LENGTH, units)])
            rows.append(["Simple (K_i L / EI ≤ 2) con vigas de menos de",
                         fmt(2 * c.EI / c.K_i, Kind.LENGTH, units)])
        out += [("h2", curve_title(c.key)),
                ("p", "Giro de la viga respecto a la columna bajo momento puro, con los "
                      "arriostres libres y sin factores. Las cartelas rigidizan la esquina: "
                      "aunque la unión de la viga sea de cortante, el nudo toma momento cuando el "
                      "pórtico se deforma. El giro descuenta la flexión elástica del tramo de "
                      "viga.", "note"),
                ("table", ["Resultado", "Valor"], rows, {1})]
        if MOMENT in figures and c is turns[-1]:
            out.append(("figs", "Curva momento-giro", [("Curva momento-giro",
                                                        figures[MOMENT])], False))
    if any(not c.converged for c in curves):
        out.append(("p", "Una curva que se detuvo antes del final previsto termina en el último "
                         "incremento resuelto.", ""))
    return out
