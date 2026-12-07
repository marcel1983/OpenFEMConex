# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the column supported on a beam.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the HSS splice: its ribbon
(the same stages as the other connection types), the pages of data in the Properties
dock, the 3D view, the calculation behind "Resolver", the report and its branch of the
project tree. The window keeps one :class:`ColumnOnBeamEditor` in ``self.cb`` and edits
it while ``self.mode`` is ``column_on_beam``. "Resolver" runs the analytic checks of
every combination and the layout, then CalculiX (:mod:`openfemconex.cb_fem`) for the
combinations ticked in Cargas and, when asked for, the moment-rotation curves.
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

from openfemconex import column_on_beam_project as cp
from openfemconex.checks import EDITIONS
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.column_on_beam_panel import pages_used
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

MODE = cp.TYPE
"""``MainWindow.mode`` while a column on a beam is edited."""

GEOMETRY_PAGES = (("Perfiles", "column"), ("Viga", "column"), ("Placa y pernos", "anchor"),
                  ("Placa de apoyo", "plate"), ("Soldadura", "plate"),
                  ("Atiezadores", "plate"))
HELP_TOPIC = "14"
CB_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Modelo")
"""Results of the CalculiX model shown in the 3D view."""


class ColumnOnBeamWindow:
    """Ribbon, pages, view, calculation, report and tree of the columns on beams."""

    # ------------------------------------------------------------------ construction
    def _build_cb_ribbon(self) -> None:
        self.cb_ribbon = Ribbon()
        self.ribbons.addWidget(self.cb_ribbon)
        tab = self.cb_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.cb_units_box = QComboBox()
        self.cb_units_box.addItems(unit_presets())
        self.cb_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.cb_units_box)

        tab = self.cb_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_cb_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_cb_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.cb.combinations),
                           self.cb.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.cb.combinations),
                                  self.cb.combinations.combos.setFocus()),
            edit_combinations=lambda: self.cb.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_cb, stop=self.stop_cb, progress=self.show_progress,
            generate=self.generate_cb_report, open_report=self.open_cb_report,
            pdf=self.export_cb_pdf, docx=self.export_cb_docx,
            ficha=lambda: self.show_cb_page("Identificación"),
            settings_tip="Tamaño de malla, hilos de CalculiX y límite de deformación "
                         "plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 (§J10 y Capítulo J), del "
                      "Manual (Partes 7 y 9) y de las Guías de Diseño 9 y 13 para todas las "
                      "combinaciones y la disposición, y resuelve con CalculiX las "
                      "combinaciones marcadas en Cargas (y las curvas momento-giro si se "
                      "piden)",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.cb_ribbon, actions)
        buttons = add_analysis_tab(self.cb_ribbon, actions)
        self.cb_solve_button, self.cb_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.cb_fem_box = QComboBox()
        self.cb_fem_box.setMinimumWidth(170)
        self.cb_fem_box.textActivated.connect(self.show_cb_fem)
        g.add_widget("Combinación", self.cb_fem_box)
        self.cb_field_box = QComboBox()
        for name in CB_FIELDS:
            self.cb_field_box.addItem(tr(name), name)
        self.cb_field_box.activated.connect(lambda _: self.show_cb_fem())
        g.add_widget("Resultado", self.cb_field_box)
        g.add_button("Curva M-θ", icon("view"), self.show_cb_curve,
                     "Curvas momento-giro del apoyo (si se marcan en Identificación)")
        tab = self.cb_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_cb_checks)
        add_report_tab(self.cb_ribbon, actions)
        tab = self.cb_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Columna sobre viga", icon("help"),
                     lambda: self.show_help(self._cb_topic()),
                     "Configuraciones, camino de las fuerzas y estados límite de la columna "
                     "apoyada sobre una viga (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.cb_ribbon.tab_changed.connect(self._cb_ribbon_tab)

    def _add_cb_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.cb.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.cb.trace)
        self.bottom.addTab(self.cb.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_cb_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.cb.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _cb_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.cb.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.cb.pages.values():
                self.properties.setCurrentWidget(self.cb.pages["Perfiles"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_cb_checks()

    def _show_cb_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.cb.index < 0:
            return
        self._view = "cb"
        self._update_status()
        try:
            conn = self.cb.connection()
        except Exception:
            return
        self.viewer.show_column_on_beam(conn, reset=reset)

    def show_cb_checks(self) -> None:
        self.bottom.setCurrentWidget(self.cb.checks)
        self.properties.setCurrentWidget(self.cb.trace)
        if self.cb.checks.rowCount() and not self.cb.checks.selectedItems():
            self.cb.checks.selectRow(0)

    def _on_cb_results(self) -> None:
        current = self.cb_fem_box.currentText()
        labels = [label for label, _ in self.cb.fem_sides()]
        self.cb_fem_box.clear()
        self.cb_fem_box.addItems(labels)
        if current in labels:
            self.cb_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_cb_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.cb.fem_sides())
        label = label or self.cb_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        self.cb_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "cb_fem"
        self.viewer.show_column_on_beam_results(side.vtu, str(self.cb_field_box.currentData()),
                                                label)

    @staticmethod
    def _cb_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_cb(self) -> None:
        """Analytic checks of every combination and the layout, then CalculiX for the
        combinations ticked in Cargas and the curves."""
        if getattr(self, "cb_worker", None) is not None:
            return
        if not self.cb.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.cb.error))
            return
        n = len([r for r in self.cb.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Columna sobre viga: {n} combinaciones calculadas.",
                                    n=n))
        bad = [c for c in self.cb.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición no cumple los mínimos de AISC "
                                        "360-22 (pernos o soldaduras): revise el bloque "
                                        "{block}.", block=DETAIL_COMBO))
        self.show_cb_checks()
        self._solve_cb_fem()

    def _solve_cb_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas and the moment-rotation curves
        asked for in Identificación."""
        from openfemconex.gui.column_on_beam_panel import CBFemWorker
        from openfemconex.model import MeshSettings

        if not cp.has_fem(self.cb.data):
            self.log.appendPlainText(tr("Columna HSS redonda: se verifica solo con el "
                                        "diseño analítico (sin modelo CalculiX)."))
            return
        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            QMessageBox.warning(self, "CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.cb.combinations.selected())
        combos = [c for c in self.cb.combination_list() if c.name in chosen and c.any_load()]
        axes = self.cb.curve_axes()
        if not combos and not axes:
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = CBFemWorker(self.cb.connection(), combos, self.cb.fem_dir(),
                             EDITIONS["current"], axes=axes, ccx=st.ccx, fast=st.fast,
                             threads=st.threads, parallel=st.parallel, settings=mesh,
                             strain_limit=st.strain_limit)
        worker.curve_done.connect(self._cb_curve_done)
        worker.curve_failed.connect(self._cb_curve_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._cb_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._cb_solve_finished)
        self.cb_worker = worker
        self._cancelled_run = False
        self.cb_solve_button.setEnabled(False)
        self.cb_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.cb.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        if axes:
            self.log.appendPlainText(tr("Además, la curva momento-giro (un modelo más)."))
        self.solve_progress.start(len(combos) + len(axes), 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _cb_combo_done(self, name: str, sides: list) -> None:
        self.cb.attach_fem(name, sides)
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
                + tr(" en {s} s. Perno más traccionado {f}; deformación plástica de la "
                     "viga {p} %.", s=f"{res.seconds:.0f}",
                     f=fmt(max(res.bolt_tension, default=0.0), Kind.FORCE, self.state.units),
                     p=f"{100 * res.peeq.get('beam', 0.0):.2f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _cb_curve_done(self, curve) -> None:
        import math

        from openfemconex.cb_fem import CURVE

        self.cb.add_curve(curve)
        k = (fmt(curve.K_i, Kind.MOMENT, self.state.units) + " / rad"
             if math.isfinite(curve.K_i) else tr("rígida (giro de la junta despreciable)"))
        text = tr("Curva momento-giro {axis}: {n} puntos; M_u = {mu} ({limit}), M_u / M_p = "
                  "{r}; K_i = {k}.", axis=curve.axis, n=len(curve.points) - 1,
                  mu=fmt(curve.M_u, Kind.MOMENT, self.state.units), limit=tr(curve.limit),
                  r=f"{curve.M_u / curve.Mp:.2f}" if curve.Mp > 0 else "—", k=k)
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, f"{CURVE} {curve.axis}")

    def _cb_curve_failed(self, axis: str, msg: str) -> None:
        from openfemconex.cb_fem import CURVE

        text = tr("Curva momento-giro {axis}: no se pudo resolver: {error}", axis=axis,
                  error=msg)
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, f"{CURVE} {axis}")

    def show_cb_curve(self) -> None:
        """The moment-rotation curves in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

        from openfemconex.cb_fem import curve_figure

        if not self.cb.curves:
            QMessageBox.information(self, tr("Curva momento-giro"), tr(
                "La curva se calcula con CalculiX al resolver, si se marca en "
                "Identificación."))
            return
        folder = Path(self.cb.fem_dir())
        folder.mkdir(parents=True, exist_ok=True)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curva momento-giro"))
        layout = QVBoxLayout(dialog)
        for curve in self.cb.curves:
            path = curve_figure(curve, folder / f"curva_momento_giro_{curve.axis}.png",
                                self.state.units)
            picture = QLabel()
            picture.setPixmap(QPixmap(str(path)))
            layout.addWidget(picture)
        dialog.show()
        self._curve_dialog = dialog

    def stop_cb(self) -> None:
        if getattr(self, "cb_worker", None) is not None:
            self.cb_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _cb_solve_finished(self) -> None:
        self.cb_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.cb_solve_button.setEnabled(True)
        self.cb_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.cb.fem_sides():
            self.cb_ribbon.select("Análisis")
            self.show_cb_fem(self.cb.fem_sides()[0][0])
            self.show_cb_checks()

    # ------------------------------------------------------------------ report
    def _cb_report_ready(self) -> bool:
        if not self.cb.results or self.cb.stale:
            if not self.cb.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
                                                             error=self.cb.error))
                return False
        return True

    def _cb_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.cb.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _cb_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_cb_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def _cb_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models and curves rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import cb_scene

        figures: dict = {}
        if self.cb.curves:
            from openfemconex.cb_fem import curve_figure

            for curve in self.cb.curves:
                name = f"curva_momento_giro_{curve.axis}.png"
                curve_figure(curve, folder / name, self.state.units)
                figures[f"curva_{curve.axis}"] = name
        sides = [s for _, s in self.cb.fem_sides()]
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return figures
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(cb_scene.render_figures(folder, sides, errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_cb_report(self) -> Path | None:
        if not self._cb_report_ready():
            return None
        folder = self._cb_report_dir()
        picture = self._cb_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.cb.help_dir()).glob("cv_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.cb.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=self._cb_fem_figures(folder))
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_cb_report(self) -> None:
        path = self.generate_cb_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_cb_docx(self, path: str | None = None) -> Path | None:
        if not self._cb_report_ready():
            return None
        folder = self._cb_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._cb_picture(folder)
        out = self.cb.report_docx(Path(path), folder, picture=picture,
                                  fem_figures=self._cb_fem_figures(folder))
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_cb_pdf(self, path: str | None = None) -> Path | None:
        if not self._cb_report_ready():
            return None
        folder = self._cb_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._cb_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.cb.report_html(figure_base=base, picture=picture,
                                   fem_figures=self._cb_fem_figures(folder))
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
    def _fill_cb(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.cb.index == index
        kind = cp.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, cp.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + cp.summary(conn)])
        for name in pages_used(conn):
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("cb_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("cb_loads", index))
        results = self.cb.results if current else []
        try:
            names = [DETAIL_COMBO] + [c.name for c in cp.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = [DETAIL_COMBO]
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.cb.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("cb_checks", index))
        item.setExpanded(current)

    def _cb_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "cb_page" else name
        if self.mode != MODE or self.cb.index != index:
            self.set_mode(MODE, index)
        if kind == "cb_page":
            self.cb_ribbon.select("Geometría")
            self.show_cb_page(name[1])
        elif kind == "cb_loads":
            self.cb_ribbon.select("Cargas")
        else:
            self.cb_ribbon.select("Verificación")
