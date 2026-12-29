# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the embedded plate.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the other connections: its
ribbon (the same stages), the pages of data in the Properties dock, the 3D view, the
calculation behind "Resolver", the report and its branch of the project tree. The window
keeps one :class:`EmbeddedPlateEditor` in ``self.pe`` and edits it while ``self.mode`` is
``embedded_plate``. "Resolver" runs the analytic checks of every combination and the
layout, then CalculiX for the combinations ticked in Cargas and the moment-rotation curve.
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

from openfemconex import embedded_plate_project as epp
from openfemconex import shear_tab_fem
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.connection_picker import type_icon, type_title
from openfemconex.gui.embedded_plate_panel import pages_used
from openfemconex.gui.help import about, find_section
from openfemconex.gui.icons import icon
from openfemconex.gui.ribbon import Ribbon
from openfemconex.gui.shear_tab_window import ST_FIELDS
from openfemconex.gui.stages import (
    StageActions,
    add_analysis_tab,
    add_loads_tab,
    add_report_tab,
)
from openfemconex.i18n import tr
from openfemconex.report import check_title
from openfemconex.runner import CcxError, find_ccx

MODE = epp.TYPE
"""``MainWindow.mode`` while an embedded plate is edited."""

GEOMETRY_PAGES = (("Viga y configuración", "column"), ("Placa simple", "plate"),
                  ("Pernos de la viga", "anchor"), ("Placa embebida", "plate"),
                  ("Pernos de cabeza", "anchor"), ("Concreto", "column"),
                  ("Barras del muro o columna", "anchor"), ("Refuerzo de anclaje", "anchor"),
                  ("Giro", "view"))
HELP_TOPIC = "18"


class EmbeddedPlateWindow:
    """Ribbon, pages, view, calculation, report and tree of the embedded plate."""

    # ------------------------------------------------------------------ construction
    def _build_pe_ribbon(self) -> None:
        self.pe_ribbon = Ribbon()
        self.ribbons.addWidget(self.pe_ribbon)
        tab = self.pe_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.pe_units_box = QComboBox()
        self.pe_units_box.addItems(unit_presets())
        self.pe_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.pe_units_box)

        tab = self.pe_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_pe_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_pe_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.pe.combinations),
                           self.pe.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.pe.combinations),
                                  self.pe.combinations.combos.setFocus()),
            edit_combinations=lambda: self.pe.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_pe, stop=self.stop_pe, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_pe_report, open_report=self.open_pe_report,
            pdf=self.export_pe_pdf, docx=self.export_pe_docx,
            ficha=lambda: self.show_pe_page("Identificación"),
            settings_tip="Malla, hilos y solver de CalculiX, y corridas en paralelo",
            solve_tip="Calcula las verificaciones de ACI 318-19 (Capítulo 17) y de AISC 360-22 "
                      "para todas las combinaciones y la disposición de los pernos, y resuelve con "
                      "CalculiX las combinaciones marcadas en Cargas y la curva momento-giro",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.pe_ribbon, actions)
        buttons = add_analysis_tab(self.pe_ribbon, actions)
        self.pe_solve_button, self.pe_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.pe_fem_box = QComboBox()
        self.pe_fem_box.setMinimumWidth(170)
        self.pe_fem_box.textActivated.connect(self.show_pe_fem)
        g.add_widget("Combinación", self.pe_fem_box)
        self.pe_field_box = QComboBox()
        for name in ST_FIELDS:
            self.pe_field_box.addItem(tr(name), name)
        self.pe_field_box.activated.connect(lambda _: self.show_pe_fem())
        g.add_widget("Resultado", self.pe_field_box)
        g.add_button("Curva M-θ", icon("view"), self.show_pe_curve,
                     "Curva momento-giro de la conexión: giro disponible contra el requerido "
                     "y rigidez (simple, PR o FR)")
        tab = self.pe_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_pe_checks)
        add_report_tab(self.pe_ribbon, actions)
        tab = self.pe_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Placa embebida", icon("help"),
                     lambda: self.show_help(self._pe_topic()),
                     "Pernos de cabeza, roturas del concreto, tolerancia y refuerzo de la "
                     "placa embebida (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.pe_ribbon.tab_changed.connect(self._pe_ribbon_tab)

    def _add_pe_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.pe.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.pe.trace)
        self.bottom.addTab(self.pe.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_pe_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.pe.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _pe_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.pe.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.pe.pages.values():
                self.properties.setCurrentWidget(self.pe.pages["Viga y configuración"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_pe_checks()

    def _show_pe_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.pe.index < 0:
            return
        self._view = "pe"
        self._update_status()
        try:
            conn = self.pe.connection()
        except Exception:
            return
        self.viewer.show_embedded_plate(conn, reset=reset)

    def show_pe_checks(self) -> None:
        self.bottom.setCurrentWidget(self.pe.checks)
        self.properties.setCurrentWidget(self.pe.trace)
        if self.pe.checks.rowCount() and not self.pe.checks.selectedItems():
            self.pe.checks.selectRow(0)

    def _on_pe_results(self) -> None:
        current = self.pe_fem_box.currentText()
        labels = [label for label, _ in self.pe.fem_sides()]
        self.pe_fem_box.clear()
        self.pe_fem_box.addItems(labels)
        if current in labels:
            self.pe_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_pe_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.pe.fem_sides())
        label = label or self.pe_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        try:
            st = self.pe.connection().tab
        except Exception:
            return
        self.pe_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "pe_fem"
        self.viewer.show_shear_tab_results(side.vtu, st, str(self.pe_field_box.currentData()),
                                           label)

    @staticmethod
    def _pe_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_pe(self) -> None:
        """Analytic checks of every combination and the layout, then CalculiX for the
        combinations ticked in Cargas and the moment-rotation curve."""
        if getattr(self, "pe_worker", None) is not None:
            return
        if not self.pe.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
                                           error=self.pe.error))
            return
        n = len([r for r in self.pe.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Placa embebida: {n} combinaciones calculadas.",
                                    n=n))
        bad = [c for c in self.pe.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición no cumple los mínimos de AISC "
                                        "360-22 (pernos o soldaduras): revise el bloque "
                                        "{block}.", block=DETAIL_COMBO))
        self.show_pe_checks()
        if not self.pe.blocked:
            self._solve_pe_fem()

    def _solve_pe_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas and, always, the
        moment-rotation curve."""
        from openfemconex.checks import EDITIONS
        from openfemconex.gui.shear_tab_panel import ShearTabFemWorker
        from openfemconex.model import MeshSettings

        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.pe.combinations.selected())
        every = self.pe.combination_list()
        solvable = epp.fem_combinations(every)
        combos = [c for c in solvable if c.name in chosen]
        upward = [c.name for c in every if c.name in chosen and c.V < 0]
        if upward:
            self.log.appendPlainText(tr("El modelo CalculiX no cubre reacciones hacia arriba: "
                                        "{names} solo tiene verificaciones analíticas.",
                                        names=", ".join(upward)))
        if not any(c.V for c in solvable) or self.pe.rotation is None:
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = ShearTabFemWorker(epp.fem_model(self.pe.connection(), every),
                                   combos, self.pe.fem_dir(),
                                   EDITIONS["current"], all_combos=solvable,
                                   required=self.pe.rotation.required, ccx=st.ccx,
                                   fast=st.fast, threads=st.threads, parallel=st.parallel,
                                   settings=mesh, strain_limit=st.strain_limit)
        worker.curve_done.connect(self._pe_curve_done)
        worker.curve_failed.connect(self._pe_curve_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._pe_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._pe_solve_finished)
        self.pe_worker = worker
        self._cancelled_run = False
        self.pe_solve_button.setEnabled(False)
        self.pe_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.pe.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        self.log.appendPlainText(tr("Además, la curva momento-giro (un modelo más)."))
        self.solve_progress.start(len(combos) + 1, 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _pe_combo_done(self, name: str, sides: list) -> None:
        self.pe.attach_fem(name, sides)
        units = self.state.units
        res = sides[0].results if sides else None
        checks = [c for s in sides for c in s.checks if c.applicable]
        worst = max(checks, key=lambda r: r.ratio, default=None)
        if res is None:
            summary = f"{name}: " + tr("sin carga")
        else:
            summary = (
                f"{name}: " + (tr("convergió") if res.converged else
                               tr("NO convergió ({pct} % de la carga)",
                                  pct=f"{100 * res.fraction:.0f}"))
                + tr(" en {s} s. Momento en la soldadura {m}, giro {r} rad.",
                     s=f"{res.seconds:.0f}", m=fmt(res.M, Kind.MOMENT, units),
                     r=f"{res.rotation:.4f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _pe_curve_done(self, curve) -> None:
        self.pe.set_curve(curve)
        name = {"FR": tr("totalmente restringida (FR)"),
                "PR": tr("parcialmente restringida (PR)"),
                "simple": tr("simple")}[curve.classification]
        text = tr("Curva momento-giro: giro disponible {t} rad ({limit}), requerido {r} rad; "
                  "K_s·L/EI = {k}: {name}.", t=f"{curve.theta_available:.4f}",
                  limit=tr(curve.limit), r=f"{curve.required:.4f}",
                  k=f"{curve.stiffness_ratio:.2f}", name=name)
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, shear_tab_fem.CURVE)

    def _pe_curve_failed(self, msg: str) -> None:
        text = tr("Curva momento-giro: no se pudo resolver: {error}", error=msg)
        self._log_failure(text)
        self.solve_progress.combo_finished(text, shear_tab_fem.CURVE)

    def show_pe_curve(self) -> None:
        """The moment-rotation curve in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

        from openfemconex.shear_tab_fem import curve_figure

        curve = self.pe.curve
        if curve is None:
            QMessageBox.information(self, tr("Curva momento-giro"), tr(
                "La curva se calcula con CalculiX: use Análisis › Resolver."))
            return
        path = curve_figure(curve, self.pe.fem_dir() / "curva_momento_giro.png",
                            self.state.units)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curva momento-giro"))
        layout = QVBoxLayout(dialog)
        picture = QLabel()
        picture.setPixmap(QPixmap(str(path)))
        layout.addWidget(picture)
        dialog.show()
        self._curve_dialog = dialog

    def stop_pe(self) -> None:
        if getattr(self, "pe_worker", None) is not None:
            self.pe_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _pe_solve_finished(self) -> None:
        self.pe_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.pe_solve_button.setEnabled(True)
        self.pe_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.pe.fem_sides():
            self.pe_ribbon.select("Análisis")
            self.show_pe_fem(self.pe.fem_sides()[0][0])
            self.show_pe_checks()


    # ------------------------------------------------------------------ report
    def _pe_report_ready(self) -> bool:
        if not self.pe.results or self.pe.stale:
            if not self.pe.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
                                              error=self.pe.error))
                return False
        return True

    def _pe_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.pe.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _pe_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_pe_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def _pe_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models (model, mesh, stresses, strains and
        displacements) rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import st_scene

        figures: dict = {}
        if self.pe.curve is not None:  # a matplotlib picture: no OpenGL needed
            from openfemconex.shear_tab_fem import curve_figure

            curve_figure(self.pe.curve, folder / "curva_momento_giro.png", self.state.units)
            figures["curva"] = "curva_momento_giro.png"
        sides = [s for _, s in self.pe.fem_sides()]
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return figures
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(st_scene.render_figures(folder, sides, self.pe.connection().tab,
                                               errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_pe_report(self) -> Path | None:
        if not self._pe_report_ready():
            return None
        folder = self._pe_report_dir()
        picture = self._pe_picture(folder)
        figures = self._pe_fem_figures(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.pe.help_dir()).glob("pe_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.pe.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=figures)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_pe_report(self) -> None:
        path = self.generate_pe_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_pe_docx(self, path: str | None = None) -> Path | None:
        if not self._pe_report_ready():
            return None
        folder = self._pe_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._pe_picture(folder)
        figures = self._pe_fem_figures(folder)
        out = self.pe.report_docx(Path(path), folder, picture=picture, fem_figures=figures)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_pe_pdf(self, path: str | None = None) -> Path | None:
        if not self._pe_report_ready():
            return None
        folder = self._pe_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._pe_picture(folder)
        figures = self._pe_fem_figures(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.pe.report_html(figure_base=base, picture=picture, fem_figures=figures)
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
    def _fill_pe(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.pe.index == index
        kind = epp.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, epp.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + epp.summary(conn)])
        for name in pages_used(conn):
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("pe_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("pe_loads", index))
        results = self.pe.results if current else []
        try:
            names = [DETAIL_COMBO] + [c.name for c in epp.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = [DETAIL_COMBO]
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.pe.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("pe_checks", index))
        item.setExpanded(current)

    def _pe_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "pe_page" else name
        if self.mode != MODE or self.pe.index != index:
            self.set_mode(MODE, index)
        if kind == "pe_page":
            self.pe_ribbon.select("Geometría")
            self.show_pe_page(name[1])
        elif kind == "pe_loads":
            self.pe_ribbon.select("Cargas")
        else:
            self.pe_ribbon.select("Verificación")
