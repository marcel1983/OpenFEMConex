# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the beam and column splices.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the end plate and the
simple shear connection: its ribbon (the same stages as the other connection
types), the pages of data in the Properties dock, the 3D view, the calculation
behind "Resolver", the report and its branch of the project tree. The window keeps
one :class:`SpliceEditor` in ``self.sp`` and edits it while ``self.mode`` is
``splice``. "Resolver" runs the analytic checks of every combination and the bolt
layout, then CalculiX (:mod:`openfemconex.splice_fem`) for the combinations ticked in
Cargas, bolted and welded, and the moment-rotation curve (always for beams, when
asked for columns).
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from openconex.report.builder import fmt
from openconex.units import Kind
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import splice_project as spp
from openfemconex.checks import EDITIONS
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.connection_picker import type_icon, type_title
from openfemconex.gui.help import about, find_section
from openfemconex.gui.icons import icon
from openfemconex.gui.ribbon import Ribbon
from openfemconex.gui.stages import (
    StageActions,
    add_analysis_tab,
    add_loads_tab,
    add_report_tab,
)
from openfemconex.i18n import tr
from openfemconex.report import check_title
from openfemconex.runner import CcxError, find_ccx

MODE = spp.TYPE
"""``MainWindow.mode`` while a splice is edited."""

SP_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Modelo")
"""Results of the CalculiX model shown in the 3D view."""
FEM_CONFIGURATIONS = tuple(spp.CONFIGURATIONS)
"""Configurations with a CalculiX model: all of them."""

GEOMETRY_PAGES = (("Miembros", "column"), ("Cubreplacas de ala", "plate"),
                  ("Pernos de ala", "anchor"), ("Cubreplacas de alma", "plate"),
                  ("Pernos de alma", "anchor"), ("Placas de extremo", "plate"),
                  ("Placa de tope", "plate"), ("Atiezadores", "plate"),
                  ("Soldaduras", "weld"),
                  ("Diseño sísmico", "check"))


class SpliceWindow:
    """Ribbon, pages, view, calculation, report and tree of the splices."""

    # ------------------------------------------------------------------ construction
    def _build_sp_ribbon(self) -> None:
        self.sp_ribbon = Ribbon()
        self.ribbons.addWidget(self.sp_ribbon)
        tab = self.sp_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.sp_units_box = QComboBox()
        self.sp_units_box.addItems(unit_presets())
        self.sp_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.sp_units_box)

        tab = self.sp_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_sp_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_sp_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.sp.combinations),
                           self.sp.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.sp.combinations),
                                  self.sp.combinations.combos.setFocus()),
            edit_combinations=lambda: self.sp.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_sp, stop=self.stop_sp, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_sp_report, open_report=self.open_sp_report,
            pdf=self.export_sp_pdf, docx=self.export_sp_docx,
            ficha=lambda: self.show_sp_page("Identificación"),
            settings_tip="Tamaño de malla, malla rápida, hilos de CalculiX y límite de "
                         "deformación plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 y del Manual (Partes 7, 11 "
                      "y 14) para todas las combinaciones y la disposición de pernos, y "
                      "resuelve con CalculiX las combinaciones marcadas en Cargas "
                      "(miembros, cubreplacas, pernos y soldaduras) y la curva "
                      "momento-giro",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.sp_ribbon, actions)
        buttons = add_analysis_tab(self.sp_ribbon, actions)
        self.sp_solve_button, self.sp_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.sp_fem_box = QComboBox()
        self.sp_fem_box.setMinimumWidth(170)
        self.sp_fem_box.textActivated.connect(self.show_sp_fem)
        g.add_widget("Combinación", self.sp_fem_box)
        self.sp_field_box = QComboBox()
        for name in SP_FIELDS:
            self.sp_field_box.addItem(tr(name), name)
        self.sp_field_box.activated.connect(lambda _: self.show_sp_fem())
        g.add_widget("Resultado", self.sp_field_box)
        g.add_button("Curva M-θ", icon("view"), self.show_sp_curve,
                     "Curva momento-giro del empalme (siempre en vigas; en columnas si se "
                     "marca en Miembros)")
        tab = self.sp_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_sp_checks)
        add_report_tab(self.sp_ribbon, actions)
        tab = self.sp_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Empalmes", icon("help"), lambda: self.show_help(self._sp_topic()),
                     "Configuraciones, camino de las fuerzas y estados límite de los "
                     "empalmes (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.sp_ribbon.tab_changed.connect(self._sp_ribbon_tab)

    def _add_sp_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.sp.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.sp.trace)
        self.bottom.addTab(self.sp.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_sp_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.sp.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _sp_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.sp.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.sp.pages.values():
                self.properties.setCurrentWidget(self.sp.pages["Miembros"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_sp_checks()

    def _show_sp_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.sp.index < 0:
            return
        self._view = "sp"
        self._update_status()
        try:
            splice = self.sp.connection()
        except Exception:
            return
        self.viewer.show_splice(splice, reset=reset)

    def show_sp_checks(self) -> None:
        self.bottom.setCurrentWidget(self.sp.checks)
        self.properties.setCurrentWidget(self.sp.trace)
        if self.sp.checks.rowCount() and not self.sp.checks.selectedItems():
            self.sp.checks.selectRow(0)

    def _on_sp_results(self) -> None:
        current = self.sp_fem_box.currentText()
        labels = [label for label, _ in self.sp.fem_sides()]
        self.sp_fem_box.clear()
        self.sp_fem_box.addItems(labels)
        if current in labels:
            self.sp_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_sp_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.sp.fem_sides())
        label = label or self.sp_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        try:
            splice = self.sp.connection()
        except Exception:
            return
        self.sp_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "sp_fem"
        if spp.is_end_plate_side(side):  # the half model of the end-plate engine
            from openfemconex.scenes import FIELDS

            field = str(self.sp_field_box.currentData())
            sample = fmt(1000.0, Kind.FORCE, self.state.units, 6).split()
            self.viewer.show_results(side.vtu, side.model, side.results,
                                     field if field in FIELDS else "von Mises", 20.0,
                                     unit_force=float(sample[0]) / 1000.0,
                                     force_label=sample[-1], reset=True, face="front")
            return
        self.viewer.show_splice_results(side.vtu, splice, str(self.sp_field_box.currentData()),
                                        label)

    @staticmethod
    def _sp_topic() -> int:
        return find_section("10")[0]

    # ------------------------------------------------------------------ calculation
    def solve_sp(self) -> None:
        """Analytic checks of every combination and the bolt layout, then CalculiX for
        the combinations ticked in Cargas."""
        if getattr(self, "sp_worker", None) is not None:
            return
        if not self.sp.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
                                           error=self.sp.error))
            return
        n = len([r for r in self.sp.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Empalme: {n} combinaciones calculadas.", n=n))
        bad = [c for c in self.sp.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición de pernos no cumple los mínimos de "
                                        "AISC 360-22 §J3.4/§J3.5: revise el bloque {block}.",
                                        block=DETAIL_COMBO))
        self.show_sp_checks()
        self._solve_sp_fem()

    def _solve_sp_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas and the moment-rotation curve
        (always for beams, for columns when it is ticked)."""
        from openfemconex.gui.splice_panel import SpliceFemWorker
        from openfemconex.model import MeshSettings

        conf = self.sp.data.get("configuration") or "bolted"
        if conf not in FEM_CONFIGURATIONS:
            self.log.appendPlainText(tr(
                "{c}: verificaciones analíticas listas; su modelo CalculiX llega en una fase "
                "posterior.", c=tr(spp.CONFIGURATIONS[conf])))
            return
        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.sp.combinations.selected())
        combos = [c for c in self.sp.combination_list() if c.name in chosen
                  and any((c.V, c.M, c.P, c.Vw, c.Mw))]
        curve = self.sp.wants_curve()
        if not combos and not curve:
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = SpliceFemWorker(self.sp.connection(), combos, self.sp.fem_dir(),
                                 EDITIONS["current"], curve=curve, ccx=st.ccx, fast=st.fast,
                                 threads=st.threads, parallel=st.parallel, settings=mesh,
                                 strain_limit=st.strain_limit)
        worker.curve_done.connect(self._sp_curve_done)
        worker.curve_failed.connect(self._sp_curve_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._sp_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._sp_solve_finished)
        self.sp_worker = worker
        self._cancelled_run = False
        self.sp_solve_button.setEnabled(False)
        self.sp_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.sp.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        if curve:
            self.log.appendPlainText(tr("Además, la curva momento-rotación (un modelo más)."))
        self.solve_progress.start(len(combos) + int(curve), 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _sp_combo_done(self, name: str, sides: list) -> None:
        self.sp.attach_fem(name, sides)
        res = sides[0].results if sides else None
        checks = [c for s in sides for c in s.checks if c.applicable]
        worst = max(checks, key=lambda r: r.ratio, default=None)
        if res is None:
            summary = f"{name}: " + tr("sin carga")
        elif spp.is_end_plate_side(sides[0]):
            summary = (
                f"{name}: " + (tr("convergió") if res.converged else
                               tr("NO convergió ({pct} % de la carga)",
                                  pct=f"{100 * res.load_fraction:.0f}"))
                + tr(". Perno más traccionado {t}.", t=fmt(
                    max((a.tension for a in res.anchors), default=0.0), Kind.FORCE,
                    self.state.units))
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        else:
            summary = (
                f"{name}: " + (tr("convergió") if res.converged else
                               tr("NO convergió ({pct} % de la carga)",
                                  pct=f"{100 * res.fraction:.0f}"))
                + tr(" en {s} s. Perno más deformado {d} mm, giro {r} rad.",
                     s=f"{res.seconds:.0f}",
                     d=f"{max(res.bolt_deformations, default=0.0):.3f}",
                     r=f"{res.rotation:.5f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _sp_curve_done(self, curve) -> None:
        from openfemconex.splice_fem import CURVE

        self.sp.set_curve(curve)
        text = tr("Curva momento-giro: {n} puntos; M_u = {m} ({limit}), M_u/M_p = {r}, "
                  "K_i·L/EI = {k}.", n=len(curve.points) - 1,
                  m=fmt(curve.M_u, Kind.MOMENT, self.state.units), limit=tr(curve.limit),
                  r=f"{curve.M_u / curve.Mp:.2f}" if curve.Mp > 0 else "—",
                  k=f"{curve.stiffness_ratio:.2f}")
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, CURVE)

    def _sp_curve_failed(self, msg: str) -> None:
        from openfemconex.splice_fem import CURVE

        text = tr("Curva momento-giro: no se pudo resolver: {error}", error=msg)
        self._log_failure(text)
        self.solve_progress.combo_finished(text, CURVE)

    def show_sp_curve(self) -> None:
        """The moment-rotation curve in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

        from openfemconex.splice_fem import curve_figure

        curve = self.sp.curve
        if curve is None:
            QMessageBox.information(self, tr("Curva momento-giro"), tr(
                "La curva se calcula con CalculiX: use Análisis › Resolver (en columnas, "
                "márquela antes en Miembros)."))
            return
        path = curve_figure(curve, self.sp.fem_dir() / "curva_momento_giro.png",
                            self.state.units)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curva momento-giro"))
        layout = QVBoxLayout(dialog)
        picture = QLabel()
        picture.setPixmap(QPixmap(str(path)))
        layout.addWidget(picture)
        dialog.show()
        self._curve_dialog = dialog

    def stop_sp(self) -> None:
        if getattr(self, "sp_worker", None) is not None:
            self.sp_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _sp_solve_finished(self) -> None:
        self.sp_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.sp_solve_button.setEnabled(True)
        self.sp_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.sp.fem_sides():
            self.sp_ribbon.select("Análisis")
            self.show_sp_fem(self.sp.fem_sides()[0][0])
            self.show_sp_checks()

    # ------------------------------------------------------------------ report
    def _sp_report_ready(self) -> bool:
        if not self.sp.results or self.sp.stale:
            if not self.sp.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
                                              error=self.sp.error))
                return False
        return True

    def _sp_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.sp.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _sp_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_sp_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def _sp_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models (model, mesh, stresses, strains and
        displacements) and of the moment-rotation curve (key ``curva``) rendered into
        ``folder``."""
        figures = self._sp_model_figures(folder)
        if self.sp.curve is not None:
            from openfemconex.splice_fem import curve_figure

            name = "curva_momento_giro.png"
            curve_figure(self.sp.curve, folder / name, self.state.units)
            figures["curva"] = name
        return figures

    def _sp_model_figures(self, folder: Path) -> dict:
        from PySide6.QtWidgets import QApplication

        from openfemconex import sp_scene

        every = [s for _, s in self.sp.fem_sides()]
        sides = [s for s in every if not spp.is_end_plate_side(s)]
        plates = [s for s in every if spp.is_end_plate_side(s)]
        if not every:
            return {}
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return {}
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures = sp_scene.render_figures(folder, sides, self.sp.connection(),
                                          errors=errors) if sides else {}
        if plates:
            from openfemconex.scenes import render_through_bolt_figures

            sample = fmt(1000.0, Kind.FORCE, self.state.units, 6).split()
            figures.update(render_through_bolt_figures(
                folder, plates, unit_force=float(sample[0]) / 1000.0, force_label=sample[-1],
                errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_sp_report(self) -> Path | None:
        if not self._sp_report_ready():
            return None
        folder = self._sp_report_dir()
        picture = self._sp_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.sp.help_dir()).glob("empalme_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.sp.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=self._sp_fem_figures(folder))
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_sp_report(self) -> None:
        path = self.generate_sp_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_sp_docx(self, path: str | None = None) -> Path | None:
        if not self._sp_report_ready():
            return None
        folder = self._sp_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._sp_picture(folder)
        out = self.sp.report_docx(Path(path), folder, picture=picture,
                                  fem_figures=self._sp_fem_figures(folder))
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_sp_pdf(self, path: str | None = None) -> Path | None:
        if not self._sp_report_ready():
            return None
        folder = self._sp_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._sp_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.sp.report_html(figure_base=base, picture=picture,
                                   fem_figures=self._sp_fem_figures(folder))
        html = html.replace("<details>", "<details open>")
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageOrientation(QPageLayout.Orientation.Portrait)
        document = QTextDocument()
        document.setHtml(html.replace('width="470"', 'width="330"')
                         .replace('width="940"', 'width="660"'))
        document.print_(printer)
        self.status_label.setText(tr("PDF escrito en {path}", path=path))
        return Path(path)

    # ------------------------------------------------------------------ project tree
    def _fill_sp(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.sp.index == index
        kind = spp.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, spp.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + spp.summary(conn)])
        for name, _ in GEOMETRY_PAGES:
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("sp_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("sp_loads", index))
        results = self.sp.results if current else []
        try:
            names = [c.name for c in spp.all_combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = []
        if spp.uses(conn) & {"flange_bolts", "butt"} or spp.has_web(conn):
            names.insert(0, DETAIL_COMBO)  # bolt layout, or the size of a butt plate
        if (conn.get("seismic") or {}).get("system"):
            names.append(spp.SEISMIC_COMBO)
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    f" · {tr(res.governs)}") + (
                    tr(" (desactualizado)") if self.sp.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("sp_checks", index))
        item.setExpanded(current)

    def _sp_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "sp_page" else name
        if self.mode != MODE or self.sp.index != index:
            self.set_mode(MODE, index)
        if kind == "sp_page":
            self.sp_ribbon.select("Geometría")
            self.show_sp_page(name[1])
        elif kind == "sp_loads":
            self.sp_ribbon.select("Cargas")
        else:
            self.sp_ribbon.select("Verificación")
