# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""One project with its analysis settings: solve a combination and check it.

Shared by the graphical interface; it has no Qt dependency.
"""

from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from openconex.connections.base_plate.check import check_base_plate
from openconex.core.loads import LoadCombination
from openconex.io.project import Project
from openconex.report.builder import fmt
from openconex.units import Kind

from openfemconex import own_sections
from openfemconex.advice import advise
from openfemconex.checks import EDITIONS, Edition, analytic_scope, check_fem
from openfemconex.extras import Extras
from openfemconex.i18n import tr
from openfemconex.mesh import Mesh, build_mesh
from openfemconex.model import BasePlateModel, Loads, MeshSettings
from openfemconex.openconex_bridge import (
    column_forces,
    dg1_bending,
    model_of,
    plate_forces,
    project_loads,
    tilted_base_plate,
)
from openfemconex.report import ComboReport, render_report, report_blocks
from openfemconex.runner import CcxCancelled
from openfemconex.solve import solve
from openfemconex.units import display_units

__all__ = ["Settings", "Study"]

BRACE_DIR = "arriostres"
"""Folder of the CalculiX models of the W-shape braces, inside that of the results."""


@dataclass
class Settings:
    size: float | None = None
    """Fine mesh size [mm]; None = automatic."""
    layers: int = 4
    fast: bool = False
    """Automatic mesh that favours solution time."""
    edition: str = "current"
    weld_size: float | None = None
    strain_limit: float = 0.05
    leveling_nuts: bool = False
    mu: float | None = None
    threads: int = field(default_factory=lambda: max(1, (os.cpu_count() or 2) // 2))
    """Most threads of one CalculiX run."""
    parallel: int = 0
    """CalculiX runs at the same time; 0 = automatic (see openfemconex.parallel.plan)."""
    solver: str = "spooles"
    """Equation solver of CalculiX: "spooles" or "pastix" (see openfemconex.runner)."""
    ccx: str | None = None


@dataclass
class Study:
    project: Project
    settings: Settings = field(default_factory=Settings)
    extras: Extras = field(default_factory=Extras)
    _solved_braces: set[Path] = field(default_factory=set, init=False, repr=False)
    """Decks of the W-shape braces solved by this object (combinations share them)."""

    @property
    def edition(self) -> Edition:
        return EDITIONS[self.settings.edition]

    def model(self) -> BasePlateModel:
        model = model_of(self.project, leveling_nuts=self.settings.leveling_nuts,
                         mu=self.settings.mu, extras=self.extras)
        model.validate()
        bp = self.project.base_plate
        if self.extras.pedestal and not (bp.pedestal_N and bp.pedestal_B):
            raise ValueError("defina las dimensiones del pedestal para usar su refuerzo")
        return model

    def mesh(self, model: BasePlateModel | None = None) -> Mesh:
        return build_mesh(model or self.model(),
                          MeshSettings(size_fine=self.settings.size,
                                       plate_layers=self.settings.layers,
                                       fast=self.settings.fast))

    def combinations(self) -> list[tuple[LoadCombination, Loads]]:
        """The combinations, in the plate axes (projected for an inclined column)."""
        model = None
        if any(self.extras.tilt):
            model = model_of(self.project, extras=self.extras)
        return project_loads(self.project, self.extras, model)

    def run(self, combo: LoadCombination, loads: Loads, out: Path, *, mesh: Mesh | None = None,
            model: BasePlateModel | None = None, reuse: bool = True, cancel=None,
            progress=None, threads: int | None = None) -> ComboReport:
        """Solve ``combo`` with ccx and evaluate the code checks."""
        model = model or self.model()
        mesh = mesh or self.mesh(model)
        st = self.settings
        res = solve(model, loads, out, mesh=mesh, threads=threads or st.threads, ccx=st.ccx,
                    reuse=reuse, cancel=cancel, progress=progress)
        if progress is not None:
            progress(tr("Verificaciones de AISC y ACI"))
        if mesh.settings.fast:
            res.warnings.append(tr(
                "Resuelto con la malla rápida: las fuerzas en anclajes y el aplastamiento "
                "difieren menos de 3 % de la malla normal, pero la soldadura columna-placa puede "
                "quedar hasta 10 % por debajo y la deformación plástica bastante por debajo. "
                "Confirme con la malla normal antes de la memoria final."))
        # an inclined column: the DG1 checks with its footprint and the forces in the
        # plate axes
        bp = tilted_base_plate(self.project.base_plate_model(), model)
        reference: dict[str, float] = {}
        free = self.no_rigid_plate
        if not (free or loads.Mx or loads.Vx or loads.Vy):
            ref = dg1_bending(bp, loads, combo.method)
            if ref.case != "not_possible":
                reference = {"T": ref.T, "Y": ref.Y, "fp": ref.fp_max}
        checks = check_fem(bp, res, self.edition, combo.method, weld_size=st.weld_size,
                           strain_limit=st.strain_limit, extras=self.extras,
                           mu=model.contact.mu, seismic=combo.seismic)
        analytical = []
        if self.edition.key == "current" and not free:
            try:
                analytical = self._dg1_checks(bp, combo, loads, model)
            except Exception:  # the analytical path must not hide the FEM result
                analytical = []
        braces = self.brace_checks(combo)
        # FEM and analytic checks decide together (openfemconex.verdict): advice for both
        advice = advise(bp, res, checks + analytical, display_units(self.project.info),
                        self.edition, self.extras)
        runs = self.brace_runs(combo, out, reuse=reuse, cancel=cancel, progress=progress,
                               threads=threads)
        for r in runs:
            from openfemconex.brace import brace_advice

            checks += r.checks
            advice |= brace_advice(r.checks)
        return ComboReport(res, combo.method.value, checks, analytical, reference, advice,
                           braces, runs)

    @property
    def no_rigid_plate(self) -> bool:
        """Free anchors or a cruciform column: the DG1 rigid-plate path does not apply."""
        return (bool(self.extras.anchors) or self.extras.cross is not None
                or bool(self.extras.rows_weak))

    def _dg1_checks(self, bp, combo: LoadCombination, loads: Loads,
                    model: BasePlateModel) -> list:
        forces = (plate_forces(loads) if model.tilted
                  else column_forces(self.project, combo, self.extras))
        return analytic_scope(check_base_plate(bp, forces, combo.method, combo.name),
                              self.extras)

    def preliminary_checks(self, combo: LoadCombination, loads: Loads,
                           model: BasePlateModel | None = None) -> list | None:
        """Analytic checks of ``combo`` before any CalculiX model, to find the combinations
        that govern; None when the DG1 path does not apply and they cannot be compared.
        With the 2nd edition of DG1 they only order the combinations: the report of that
        edition has no analytic path."""
        if self.no_rigid_plate:
            return None
        model = model or self.model()
        bp = tilted_base_plate(self.project.base_plate_model(), model)
        return self._dg1_checks(bp, combo, loads, model) + self.brace_checks(combo)

    def unsolved(self, solved) -> list[tuple[str, list]]:
        """Name and analytic checks of the combinations that are not among the ``solved``
        (names); without checks when the edition or the geometry has no analytic path."""
        solved = set(solved)
        rest = [(c, ld) for c, ld in self.combinations() if c.name not in solved]
        if not rest:
            return []
        model = self.model()

        def checks(combo, loads) -> list:
            if self.edition.key == "current":
                try:
                    own = self.preliminary_checks(combo, loads, model)
                except Exception:  # as in run(): the rest of the report goes on
                    own = None
                if own is not None:
                    return own
            return self.brace_checks(combo)

        return [(c.name, checks(c, ld)) for c, ld in rest]

    def w_braces(self) -> list[tuple[Any, float, bool]]:
        """(brace, e_c, welded to the column) of the W-shape braces."""
        if not any(b.w_end is not None for b in self.extras.braces):
            return []
        from openfemconex.brace import column_edge

        column = self.project.base_plate_model().column
        out = []
        for b in self.extras.braces:
            if b.w_end is not None:
                ec, _, welded = column_edge(column, b.face, b.gusset)
                out.append((b, ec, welded))
        return out

    def _solver(self, threads: int | None = None) -> dict[str, Any]:
        st = self.settings
        return {"library": self.project.material_library(), "fast": st.fast, "ccx": st.ccx,
                "threads": threads or st.threads}

    def brace_runs(self, combo: LoadCombination, out: Path, *, reuse: bool = True, cancel=None,
                   progress=None, threads: int | None = None) -> list:
        """CalculiX models of the ends of the W-shape braces that carry force in ``combo``
        (:mod:`openfemconex.brace_w_fem`)."""
        braces = self.w_braces()
        if not braces:
            return []
        from openfemconex.brace import brace_axial
        from openfemconex.brace_w_fem import failed_run, solve_brace

        seismic, runs = self.extras.brace_seismic, []
        for b, ec, welded in braces:
            P = seismic.axial(b, combo) if seismic is not None else brace_axial(b, combo)
            if abs(P) < 1.0:
                continue
            try:
                runs.append(solve_brace(
                    b, ec, welded, P, Path(out) / BRACE_DIR, combo=combo.name,
                    method=combo.method, ed=self.edition, reuse=reuse, cancel=cancel,
                    expected=seismic is not None and seismic.applies(combo),
                    progress=progress, strain_limit=self.settings.strain_limit,
                    solved=self._solved_braces,
                    **self._solver(threads)))
            except CcxCancelled:
                raise
            except Exception as exc:  # a brace without results does not pass
                runs.append(failed_run(b.face, P, f"{type(exc).__name__}: {exc}", combo.name,
                                       combo.method))
        return runs

    def curve_tasks(self, out: Path) -> list[tuple[str, Any]]:
        """(Spanish title, function that solves it) of the force-displacement curves of the
        W-shape braces; the functions take ``reuse``, ``cancel``, ``progress`` and
        ``threads``."""
        braces = self.w_braces() if self.extras.brace_curves else []
        if not braces:
            return []
        from openfemconex.ar_curves import COMPRESSION, TENSION
        from openfemconex.brace_w_fem import curve_title, solve_curve

        def task(b, ec, welded, way):
            def solve_it(threads=None, **options):
                return solve_curve(b, ec, welded, way, Path(out) / BRACE_DIR,
                                   **self._solver(threads), **options)
            return solve_it

        return [(curve_title(f"{b.face}.{way}"), task(b, ec, welded, way))
                for b, ec, welded in braces for way in (TENSION, COMPRESSION)]

    def brace_checks(self, combo: LoadCombination) -> list:
        """Checks of the braces and their gussets (:mod:`openfemconex.brace`)."""
        if not self.extras.braces:
            return []
        from openfemconex.brace import braces_of_model

        return braces_of_model(self.extras.braces, combo,
                               self.project.base_plate_model().column, self.model(),
                               self.project.material_library(), self.extras.brace_seismic)

    def column_text(self) -> str:
        col = self.project.base_plate_model().column
        cross = self.extras.cross
        if cross is not None:
            return tr("cruciforme {main} + {cross} ({grade})", main=col.name, cross=cross.name,
                      grade=col.grade)
        return f"{col.name} ({col.grade})"

    def inputs(self, model: BasePlateModel, mesh: Mesh | None = None) -> list[tuple[str, str]]:
        bp = self.project.base_plate_model()
        u = display_units(self.project.info)
        cracked = tr("fisurado") if bp.cracked else tr("no fisurado")
        rows = [
            (tr("Columna"), self.column_text()),
            (tr("Placa"), f"{fmt(bp.N, Kind.LENGTH, u)} × {fmt(bp.B, Kind.LENGTH, u)} × "
                          f"{fmt(bp.tp, Kind.THICKNESS, u)} ({bp.plate_grade})"),
            (tr("Anclajes"), tr("{n} de {d} ({grade}), hef = {hef}", n=bp.rods,
                                d=fmt(bp.rod.diameter, Kind.LENGTH, u), grade=bp.rod.grade,
                                hef=fmt(bp.hef, Kind.LENGTH, u))),
            (tr("Concreto"), f"f'c = {fmt(bp.fc, Kind.STRESS, u)}, A2/A1 = {bp.A2_over_A1:g}, "
                             + cracked),
            (tr("Fricción"), f"μ = {model.contact.mu:g}"),
        ]
        if model.tilted:
            psi = min(model.wall_dihedrals().values())
            rows.insert(1, (tr("Columna inclinada"), tr(
                "{x}° en x-z y {y}° en y-z respecto a la vertical; cargas en los ejes de la "
                "columna; ángulo diedro mínimo columna-placa {psi}°",
                x=f"{model.tilt_x:g}", y=f"{model.tilt_y:g}", psi=f"{psi:.1f}")))
        anchors_row = 3 if model.tilted else 2
        if self.extras.anchors:
            rows[anchors_row] = (tr("Anclajes"), tr(
                "{n} de {d} ({grade}) en posiciones libres, hef = {hef}",
                n=len(self.extras.anchors),
                d=fmt(bp.rod.diameter, Kind.LENGTH, u),
                grade=bp.rod.grade, hef=fmt(bp.hef, Kind.LENGTH, u)))
        r = self.extras.pedestal
        if r is not None and bp.pedestal_N and bp.pedestal_B:
            rows.append((tr("Pedestal"), f"{fmt(bp.pedestal_N, Kind.LENGTH, u)} × "
                                         f"{fmt(bp.pedestal_B, Kind.LENGTH, u)}, " + tr(
                "{n} barras de {d}, estribos de {t} cada {s}, fy = {fy}", n=r.bars,
                d=self.length_text(r.bar_diameter), t=self.length_text(r.tie_diameter),
                s=self.length_text(r.tie_spacing), fy=fmt(r.fy, Kind.STRESS, u))))
        h = self.extras.hairpins
        if h is not None:
            rows.append((tr("Horquillas en U"), tr(
                "{n} por anclaje de {d}, patas a {o} del anclaje, largo {L}, fy = {fy}",
                n=h.count, d=self.length_text(h.diameter), o=self.length_text(h.offset),
                L=self.length_text(h.leg_length), fy=fmt(h.fy, Kind.STRESS, u))))
        s = self.extras.stiffeners
        if s is not None:
            L = self.length_text
            rows.append((tr("Rigidizadores"), f"{tr(s.layout)}: {L(s.length)} × {L(s.height)} × "
                                              f"{L(s.thickness)} ({s.grade})"))
        for b in self.extras.braces:
            L = self.length_text
            g = b.gusset
            joint = (self._w_text(b) if b.w_end is not None else
                     tr("ranurado, 4 filetes de {w} × {l}", w=L(b.weld), l=L(b.weld_length))
                     if b.bolts is None else
                     tr("{n} pernos de {d} ({grade})", n=b.bolts.rows * b.bolts.lines,
                        d=L(b.bolts.bolt.diameter), grade=b.bolts.bolt.grade))
            fixed = (tr("soldada a la placa y a la columna") if g.to_column
                     else tr("soldada solo a la placa"))
            rows.append((tr("Arriostre {face}", face=b.face), tr(
                "{section} ({grade}) a {angle}° de la horizontal, {joint}; cartela de {t} "
                "({ggrade}), {fixed}", section=("2" if b.section.kind.value == "double_angle"
                                                else "") + b.section.label,
                grade=b.grade, angle=f"{b.angle:g}", joint=joint, t=L(g.thickness),
                ggrade=g.grade, fixed=fixed) + self._reinforcement_text(b)))
        seismic = self.extras.brace_seismic
        if seismic is not None and self.extras.braces:
            rows.append((tr("Diseño sísmico de los arriostres"), tr(
                "{system} (AISC 341-22): fuerzas de capacidad de los arriostres; anclajes "
                "con 0.75 en tracción del concreto (ACI 318-19 17.10.5.4)",
                system=seismic.system)))
        if mesh is not None:
            rows.append((tr("Malla"), tr("{nodes} nodos, {elements} hexaedros C3D8I",
                                         nodes=len(mesh.nodes), elements=mesh.element_count)
                         + (" " + tr("(malla rápida)") if mesh.settings.fast else "")))
        return rows

    def _w_text(self, brace) -> str:
        """The parts of a W-shape brace."""
        from openfemconex.bracing_w import texts_of

        L = self.length_text
        bolt = (brace.w_end.flanges or brace.w_end.web).gusset.bolt
        return texts_of(brace, L, tr("{d} ({grade})", d=L(bolt.diameter), grade=bolt.grade))

    def _reinforcement_text(self, brace) -> str:
        from openfemconex.brace import reinforcement_layout

        lay = reinforcement_layout(brace)
        if lay is None:
            return ""
        r, L = brace.reinforcement, self.length_text
        text = ("; refuerzo de la sección neta: {n} barras de {t} × {b} × {L} ({grade}), "
                "filete {w}" if brace.section.round else
                "; refuerzo de la sección neta: {n} placas de {t} × {b} × {L} ({grade}), "
                "filete {w}")
        return tr(text, n=lay.count, t=L(r.thickness), b=L(r.width), L=L(lay.length),
                  grade=r.grade, w=L(r.weld))

    def force_unit(self) -> tuple[float, str]:
        """(factor from N, label) of the force unit used for presentation."""
        sample = fmt(1000.0, Kind.FORCE, display_units(self.project.info), 6).split()
        return float(sample[0]) / 1000.0, sample[-1]

    def length_text(self, value: float) -> str:
        """A dimension in the project units (mm or in)."""
        return fmt(value, Kind.THICKNESS, display_units(self.project.info), 4)

    def callouts(self, model: BasePlateModel) -> dict[str, str]:
        """Texts of the callouts of the plan and elevation drawings: element and material."""
        bp = self.project.base_plate_model()
        u = display_units(self.project.info)
        L = self.length_text
        ex = self.extras
        col = bp.column
        out = {
            "column": tr("Columna {name} — {grade}", name=model.section.name, grade=col.grade),
            "plate": tr("Placa base {n} × {b} × {t} — {grade}", n=L(bp.N), b=L(bp.B), t=L(bp.tp),
                        grade=bp.plate_grade),
            "anchor": tr("{n} anclajes Ø {d} — {grade}, hef = {hef}", n=len(model.anchors),
                         d=L(bp.rod.diameter), grade=bp.rod.grade,
                         hef=L(model.anchor.hef)),
            "concrete": (tr("Pedestal {n} × {b}, f'c = {fc}", n=L(bp.pedestal_N),
                            b=L(bp.pedestal_B), fc=fmt(bp.fc, Kind.STRESS, u))
                         if bp.pedestal_N and bp.pedestal_B else
                         tr("Concreto f'c = {fc}", fc=fmt(bp.fc, Kind.STRESS, u))),
        }
        if model.concrete.grout > 0:
            out["grout"] = tr("Mortero de nivelación {t}", t=L(model.concrete.grout))
        if ex.cjp:
            out["weld"] = tr("Soldadura de penetración completa (CJP) columna-placa")
        else:
            electrode = bp.electrode
            out["weld"] = tr("Soldadura de filete {w} ({e}) todo alrededor", w=L(model.weld),
                             e=electrode)
        if ex.stiffeners and model.stiffeners:
            out["stiffener"] = tr("{n} rigidizadores PL {t} — {grade}", n=len(model.stiffeners),
                                  t=L(ex.stiffeners.thickness), grade=ex.stiffeners.grade)
            out["stiffener_weld"] = tr("Filete {w} a ambos lados del rigidizador",
                                       w=L(model.stiffener_weld))
        if model.lug is not None and bp.shear_lug is not None:
            out["lug"] = tr("Llave de cortante PL {w} × {t}, empotrada {e} — {grade}",
                            w=L(model.lug.width), t=L(model.lug.thickness),
                            e=L(model.lug.embedment), grade=bp.shear_lug.grade)
        return out

    def figures(self, out: Path, reports: list[ComboReport], model: BasePlateModel,
                mesh: Mesh, curves: list | None = None) -> dict[str, list[tuple[str, str]]]:
        """Render the report figures into ``out`` (empty without PyVista or OpenGL)."""
        from openfemconex.scenes import render_figures
        from openfemconex.solve import file_stem

        factor, label = self.force_unit()
        solved = [(r.results.load, out / f"{file_stem(r.results.load)}.vtu", r.results)
                  for r in reports]
        solved = [s for s in solved if s[1].exists()]
        self.figure_errors: list[str] = []
        figures = render_figures(out, model, mesh, solved, unit_force=factor, force_label=label,
                                 length=self.length_text, callouts=self.callouts(model),
                                 errors=self.figure_errors)
        # add the peak value of each figure to its caption
        u = display_units(self.project.info)
        for r in reports:
            res = r.results
            top = max(abs(v) for v in res.column_top_displacement)
            peaks = {
                "von_Mises": tr("máx. placa {p}, columna {c}",
                                p=fmt(res.plate_von_mises_max, Kind.STRESS, u),
                                c=fmt(res.column_von_mises_max, Kind.STRESS, u)),
                "PEEQ": tr("máx. placa {p}, columna {c}", p=f"{100 * res.plate_peeq_max:.2f} %",
                           c=f"{100 * res.column_peeq_max:.2f} %"),
                "_U": tr("cabeza de la columna {d}", d=fmt(top, Kind.THICKNESS, u, 3)),
                "CPRESS": tr("máx. {m}, media {a}",
                             m=fmt(res.bearing_pressure_max, Kind.STRESS, u),
                             a=fmt(res.bearing_pressure_mean, Kind.STRESS, u)),
            }
            figures[res.load] = [
                (caption + next((f": {text}" for key, text in peaks.items()
                                 if name and name.endswith(f"{key.lstrip('_')}.png")), ""), name)
                for caption, name in figures.get(res.load, [])]
        runs = [run for r in reports for run in r.brace_runs]
        if runs or curves:
            from openfemconex.brace_w_fem import render_curves
            from openfemconex.brace_w_fem import render_figures as render_runs

            figures |= render_runs(out / BRACE_DIR, runs, BRACE_DIR, self.figure_errors)
            figures["curvas"] = render_curves(out / BRACE_DIR, curves or [], u, BRACE_DIR)
        return figures

    def ficha(self) -> list[tuple[str, str]]:
        """Identification card at the head of the report."""
        info = self.project.info
        rows = [(tr("Proyecto"), info.name), (tr("Número de proyecto"), info.number),
                (tr("Cliente"), info.client), (tr("Conexión"), self.extras.connection),
                (tr("Ingeniero"), info.engineer), (tr("Revisión"), info.revision),
                (tr("Fecha"), info.date or dt.date.today().isoformat())]
        return [(k, v) for k, v in rows if v]

    def installation(self, model: BasePlateModel) -> list[str]:
        """Installation requirements that make the assumptions of the analysis valid."""
        from openfemconex.advice import installation_notes

        names = {"column": self.project.base_plate.column, "cross": self.extras.cross and
                 self.extras.cross.name, "braces": [b.section.label for b in self.extras.braces]}
        return [*installation_notes(model, display_units(self.project.info)),
                *own_sections.notes(names)]

    def report_title(self) -> str:
        name = self.extras.connection or self.project.info.name
        return tr("Memoria de cálculo: {name}", name=name) if name else tr("Memoria de cálculo")

    def report_blocks(self, reports: list[ComboReport], model: BasePlateModel,
                      mesh: Mesh | None = None, traces: bool = True,
                      figures: dict | None = None, curves: list | None = None) -> list:
        return report_blocks(self.report_title(), self.edition,
                             display_units(self.project.info), reports,
                             self.inputs(model, mesh), traces=traces, figures=figures,
                             ficha=self.ficha(), installation=self.installation(model),
                             curves=curves, unsolved=self._others(reports))

    def _others(self, reports: list[ComboReport]) -> list[tuple[str, list]]:
        return self.unsolved(r.results.load for r in reports)

    def report_html(self, reports: list[ComboReport], model: BasePlateModel,
                    mesh: Mesh | None = None, image: str | None = None,
                    traces: bool = True, figures: dict | None = None,
                    figure_base: str = "", curves: list | None = None) -> str:
        return render_report(self.report_title(), self.edition,
                             display_units(self.project.info), reports,
                             self.inputs(model, mesh), image=image, traces=traces,
                             figures=figures, figure_base=figure_base, ficha=self.ficha(),
                             installation=self.installation(model), curves=curves,
                             unsolved=self._others(reports))

    def report_docx(self, path: Path, reports: list[ComboReport], model: BasePlateModel,
                    mesh: Mesh | None = None, figures: dict | None = None,
                    figure_dir: Path | None = None, curves: list | None = None) -> Path:
        """Editable Word report; the figures are read from ``figure_dir``."""
        from openfemconex.report_docx import write_docx

        blocks = self.report_blocks(reports, model, mesh, traces=True, figures=figures,
                                    curves=curves)
        return write_docx(blocks, path, figure_dir or Path(path).parent)
