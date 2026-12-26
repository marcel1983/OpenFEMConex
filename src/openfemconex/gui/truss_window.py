# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the truss support on an HSS or W column.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the splices: its ribbon (the
same stages as the other connection types), the pages of data in the Properties dock,
the 3D view, the calculation behind "Resolver", the report and its branch of the
project tree. The window keeps one :class:`TrussEditor` in ``self.tr`` and edits it
while ``self.mode`` is ``truss_support``. "Resolver" runs the analytic checks of every
combination and the bolt layout, then CalculiX (:mod:`openfemconex.truss_fem`) for the
combinations ticked in Cargas.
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

from openfemconex import truss_project as trp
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

MODE = trp.TYPE
"""``MainWindow.mode`` while a truss support is edited."""

TR_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Modelo")
"""Results of the CalculiX model shown in the 3D view."""

GEOMETRY_PAGES = (("Columna", "column"), ("Placa de columna", "plate"),
                  ("Placa de armadura", "plate"), ("Pernos", "anchor"),
                  ("Atiezadores", "plate"),
                  *[(title, "column") for _, title in trp.ROLES.values()])


class TrussWindow:
    """Ribbon, pages, view, calculation, report and tree of the truss supports."""

    # ------------------------------------------------------------------ construction
    def _build_tr_ribbon(self) -> None:
        self.tr_ribbon = Ribbon()
        self.ribbons.addWidget(self.tr_ribbon)
        tab = self.tr_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.tr_units_box = QComboBox()
        self.tr_units_box.addItems(unit_presets())
        self.tr_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.tr_units_box)

        tab = self.tr_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_tr_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_tr_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.tr.combinations),
                           self.tr.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.tr.combinations),
                                  self.tr.combinations.combos.setFocus()),
            edit_combinations=lambda: self.tr.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_tr, stop=self.stop_tr, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_tr_report, open_report=self.open_tr_report,
            pdf=self.export_tr_pdf, docx=self.export_tr_docx,
            ficha=lambda: self.show_tr_page("Identificación"),
            settings_tip="Tamaño de malla, malla rápida, hilos de CalculiX y límite de "
                         "deformación plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulos J y K) y del "
                      "Manual (Partes 7, 9 y 13) para todas las combinaciones y la "
                      "disposición de pernos, y resuelve con CalculiX las combinaciones "
                      "marcadas en Cargas (columna, placas, atiezadores y pernos)",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.tr_ribbon, actions)
        buttons = add_analysis_tab(self.tr_ribbon, actions)
        self.tr_solve_button, self.tr_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.tr_fem_box = QComboBox()
        self.tr_fem_box.setMinimumWidth(170)
        self.tr_fem_box.textActivated.connect(self.show_tr_fem)
        g.add_widget("Combinación", self.tr_fem_box)
        self.tr_field_box = QComboBox()
        for name in TR_FIELDS:
            self.tr_field_box.addItem(tr(name), name)
        self.tr_field_box.activated.connect(lambda _: self.show_tr_fem())
        g.add_widget("Resultado", self.tr_field_box)
        g.add_button("Curva M-θ", icon("view"), self.show_tr_curve,
                     "Curva momento-giro del apoyo (si se marca en Identificación)")
        tab = self.tr_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_tr_checks)
        add_report_tab(self.tr_ribbon, actions)
        tab = self.tr_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Apoyo de armadura", icon("help"), lambda: self.show_help(self._tr_topic()),
                     "Camino de las fuerzas y estados límite del apoyo de armadura (F1 en "
                     "un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.tr_ribbon.tab_changed.connect(self._tr_ribbon_tab)

    def _add_tr_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.tr.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.tr.trace)
        self.bottom.addTab(self.tr.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_tr_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.tr.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _tr_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.tr.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.tr.pages.values():
                self.properties.setCurrentWidget(self.tr.pages["Columna"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_tr_checks()

    def _show_tr_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.tr.index < 0:
            return
        self._view = "tr"
        self._update_status()
        try:
            conn, geometry = self.tr.connection(), self.tr.geometry()
        except Exception:
            return
        self.viewer.show_truss(conn, geometry, reset=reset)

    def show_tr_checks(self) -> None:
        self.bottom.setCurrentWidget(self.tr.checks)
        self.properties.setCurrentWidget(self.tr.trace)
        if self.tr.checks.rowCount() and not self.tr.checks.selectedItems():
            self.tr.checks.selectRow(0)

    def _on_tr_results(self) -> None:
        current = self.tr_fem_box.currentText()
        labels = [label for label, _ in self.tr.fem_sides()]
        self.tr_fem_box.clear()
        self.tr_fem_box.addItems(labels)
        if current in labels:
            self.tr_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_tr_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.tr.fem_sides())
        label = label or self.tr_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        self.tr_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "tr_fem"
        self.viewer.show_truss_results(side.vtu, str(self.tr_field_box.currentData()), label)

    @staticmethod
    def _tr_topic() -> int:
        return find_section("11")[0]

    # ------------------------------------------------------------------ calculation
    def solve_tr(self) -> None:
        """Analytic checks of every combination and the bolt layout, then CalculiX for
        the combinations ticked in Cargas."""
        if getattr(self, "tr_worker", None) is not None:
            return
        if not self.tr.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
                                           error=self.tr.error))
            return
        n = len([r for r in self.tr.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Apoyo de armadura: {n} combinaciones calculadas.", n=n))
        bad = [c for c in self.tr.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición de pernos no cumple los mínimos de "
                                        "AISC 360-22 §J3.4/§J3.5: revise el bloque {block}.",
                                        block=DETAIL_COMBO))
        self.show_tr_checks()
        self._solve_tr_fem()

    def _solve_tr_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas and, when it is ticked, the
        moment-rotation curve."""
        from openfemconex.gui.truss_panel import TrussFemWorker
        from openfemconex.model import MeshSettings

        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.tr.combinations.selected())
        combos = [c for c in self.tr.combination_list() if c.name in chosen and c.any_load()]
        curve = None
        if self.tr.wants_curve():
            try:
                curve = trp.curve_combination(self.tr.data, self.state.units)
            except ValueError as exc:
                self.log.appendPlainText(tr("Curva momento-giro: {error}", error=exc))
        if not combos and curve is None:
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = TrussFemWorker(trp.fem_connection(self.tr.data, self.state.units), combos,
                                self.tr.fem_dir(), EDITIONS["current"], curve=curve,
                                ccx=st.ccx, fast=st.fast, threads=st.threads,
                                parallel=st.parallel, settings=mesh,
                                strain_limit=st.strain_limit)
        worker.curve_done.connect(self._tr_curve_done)
        worker.curve_failed.connect(self._tr_curve_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._tr_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._tr_solve_finished)
        self.tr_worker = worker
        self._cancelled_run = False
        self.tr_solve_button.setEnabled(False)
        self.tr_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.tr.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        if curve is not None:
            self.log.appendPlainText(tr("Además, la curva momento-giro con {c} (un modelo "
                                        "más).", c=curve.name))
        self.solve_progress.start(len(combos) + int(curve is not None), 0, 0,
                                  worker.plan.threads, runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _tr_combo_done(self, name: str, sides: list) -> None:
        self.tr.attach_fem(name, sides)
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
                + tr(" en {s} s. Perno más traccionado {t}; deformación plástica de la "
                     "columna {p} %.", s=f"{res.seconds:.0f}",
                     t=fmt(max(res.bolt_tension, default=0.0), Kind.FORCE, self.state.units),
                     p=f"{100 * res.peeq['column']:.2f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _tr_curve_done(self, curve) -> None:
        from openfemconex.truss_fem import CURVE

        self.tr.set_curve(curve)
        text = tr("Curva momento-giro ({c}): {n} puntos; K_s = {k} / rad; λ_u = {l} ({limit}).",
                  c=curve.combo, n=len(curve.points) - 1,
                  k=fmt(curve.K_s, Kind.MOMENT, self.state.units),
                  l=f"{curve.lambda_u:.2f}", limit=tr(curve.limit))
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, CURVE)

    def _tr_curve_failed(self, msg: str) -> None:
        from openfemconex.truss_fem import CURVE

        text = tr("Curva momento-giro: no se pudo resolver: {error}", error=msg)
        self._log_failure(text)
        self.solve_progress.combo_finished(text, CURVE)

    def show_tr_curve(self) -> None:
        """The moment-rotation curve in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

        from openfemconex.truss_fem import curve_figure

        curve = self.tr.curve
        if curve is None:
            QMessageBox.information(self, tr("Curva momento-giro"), tr(
                "La curva se calcula con CalculiX: márquela en Identificación y use "
                "Análisis › Resolver."))
            return
        folder = Path(self.tr.fem_dir())
        folder.mkdir(parents=True, exist_ok=True)
        path = curve_figure(curve, folder / "curva_momento_giro.png", self.state.units)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curva momento-giro"))
        layout = QVBoxLayout(dialog)
        picture = QLabel()
        picture.setPixmap(QPixmap(str(path)))
        layout.addWidget(picture)
        dialog.show()
        self._curve_dialog = dialog

    def stop_tr(self) -> None:
        if getattr(self, "tr_worker", None) is not None:
            self.tr_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _tr_solve_finished(self) -> None:
        self.tr_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.tr_solve_button.setEnabled(True)
        self.tr_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.tr.fem_sides():
            self.tr_ribbon.select("Análisis")
            self.show_tr_fem(self.tr.fem_sides()[0][0])
            self.show_tr_checks()

    # ------------------------------------------------------------------ report
    def _tr_report_ready(self) -> bool:
        if not self.tr.results or self.tr.stale:
            if not self.tr.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
                                              error=self.tr.error))
                return False
        return True

    def _tr_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.tr.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _tr_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_tr_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def _tr_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models (model, mesh, stresses, strains and
        displacements) rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import tr_scene

        sides = [s for _, s in self.tr.fem_sides()]
        figures: dict = {}
        if self.tr.curve is not None:
            from openfemconex.truss_fem import curve_figure

            name = "curva_momento_giro.png"
            curve_figure(self.tr.curve, folder / name, self.state.units)
            figures["curva"] = name
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return {}
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(tr_scene.render_figures(folder, sides, errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_tr_report(self) -> Path | None:
        if not self._tr_report_ready():
            return None
        folder = self._tr_report_dir()
        picture = self._tr_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.tr.help_dir()).glob("armadura_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.tr.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=self._tr_fem_figures(folder))
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_tr_report(self) -> None:
        path = self.generate_tr_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_tr_docx(self, path: str | None = None) -> Path | None:
        if not self._tr_report_ready():
            return None
        folder = self._tr_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._tr_picture(folder)
        out = self.tr.report_docx(Path(path), folder, picture=picture,
                                  fem_figures=self._tr_fem_figures(folder))
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_tr_pdf(self, path: str | None = None) -> Path | None:
        if not self._tr_report_ready():
            return None
        folder = self._tr_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._tr_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.tr.report_html(figure_base=base, picture=picture,
                                   fem_figures=self._tr_fem_figures(folder))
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
    def _fill_tr(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.tr.index == index
        kind = trp.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, trp.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + trp.summary(conn)])
        for name, _ in GEOMETRY_PAGES:
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("tr_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("tr_loads", index))
        results = self.tr.results if current else []
        try:
            names = [DETAIL_COMBO] + [c.name for c in trp.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = [DETAIL_COMBO]
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    f" · {tr(res.governs)}") + (
                    tr(" (desactualizado)") if self.tr.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("tr_checks", index))
        item.setExpanded(current)

    def _tr_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "tr_page" else name
        if self.mode != MODE or self.tr.index != index:
            self.set_mode(MODE, index)
        if kind == "tr_page":
            self.tr_ribbon.select("Geometría")
            self.show_tr_page(name[1])
        elif kind == "tr_loads":
            self.tr_ribbon.select("Cargas")
        else:
            self.tr_ribbon.select("Verificación")
