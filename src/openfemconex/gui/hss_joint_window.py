# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the HSS truss joints.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the other connections: its
ribbon (the same stages), the pages of data in the Properties dock, the 3D view, the
calculation behind "Resolver", the report and its branch of the project tree. The window
keeps one :class:`HSSJointEditor` in ``self.hj`` and edits it while ``self.mode`` is
``hss_joint``. "Resolver" runs the analytic checks of every combination, then CalculiX for the
ones ticked in Cargas and the curves (the K joints with overlap are only analytic).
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

from openfemconex import hss_joint_project as hj
from openfemconex.checks import EDITIONS
from openfemconex.gui.connection_picker import type_icon, type_title
from openfemconex.gui.help import about, find_section
from openfemconex.gui.hss_joint_panel import pages_used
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

MODE = hj.TYPE
"""``MainWindow.mode`` while an HSS truss joint is edited."""

GEOMETRY_PAGES = (("Nudo y cordón", "column"), ("Diagonal 1", "brace"), ("Diagonal 2", "brace"),
                  ("Separación o traslape", "plate"))
HELP_TOPIC = "19"
HJ_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Modelo")


class HSSJointWindow:
    """Ribbon, pages, view, calculation, report and tree of the HSS truss joints."""

    # ------------------------------------------------------------------ construction
    def _build_hj_ribbon(self) -> None:
        self.hj_ribbon = Ribbon()
        self.ribbons.addWidget(self.hj_ribbon)
        tab = self.hj_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.hj_units_box = QComboBox()
        self.hj_units_box.addItems(unit_presets())
        self.hj_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.hj_units_box)

        tab = self.hj_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_hj_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_hj_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.hj.combinations),
                           self.hj.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.hj.combinations),
                                  self.hj.combinations.combos.setFocus()),
            edit_combinations=lambda: self.hj.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_hj, stop=self.stop_hj, progress=self.show_progress,
            generate=self.generate_hj_report, open_report=self.open_hj_report,
            pdf=self.export_hj_pdf, docx=self.export_hj_docx,
            ficha=lambda: self.show_hj_page("Identificación"),
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulo K) y de la Guía de "
                      "Diseño 24, y los límites de aplicación, para todas las combinaciones, y "
                      "resuelve con CalculiX las combinaciones marcadas en Cargas y las curvas "
                      "(todos los nudos menos los traslapados)",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.hj_ribbon, actions)
        buttons = add_analysis_tab(self.hj_ribbon, actions)
        self.hj_solve_button, self.hj_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.hj_fem_box = QComboBox()
        self.hj_fem_box.setMinimumWidth(170)
        self.hj_fem_box.textActivated.connect(self.show_hj_fem)
        g.add_widget("Combinación", self.hj_fem_box)
        self.hj_field_box = QComboBox()
        for name in HJ_FIELDS:
            self.hj_field_box.addItem(tr(name), name)
        self.hj_field_box.activated.connect(lambda _: self.show_hj_fem())
        g.add_widget("Resultado", self.hj_field_box)
        g.add_button("Curvas", icon("view"), self.show_hj_curves,
                     "Curvas fuerza-indentación y momento-giro del nudo")
        tab = self.hj_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_hj_checks)
        add_report_tab(self.hj_ribbon, actions)
        tab = self.hj_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Nudos HSS", icon("help"),
                     lambda: self.show_help(self._hj_topic()),
                     "Configuraciones, geometría, reparto K, Y y X, estados límite y "
                     "soldadura de los nudos HSS (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.hj_ribbon.tab_changed.connect(self._hj_ribbon_tab)

    def _add_hj_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.hj.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.hj.trace)
        self.bottom.addTab(self.hj.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_hj_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.hj.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _hj_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.hj.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.hj.pages.values():
                self.properties.setCurrentWidget(self.hj.pages["Nudo y cordón"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_hj_checks()

    def _show_hj_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.hj.index < 0:
            return
        self._view = "hj"
        self._update_status()
        try:
            conn = self.hj.connection()
        except Exception:
            return
        self.viewer.show_hss_joint(conn, reset=reset)

    def show_hj_checks(self) -> None:
        self.bottom.setCurrentWidget(self.hj.checks)
        self.properties.setCurrentWidget(self.hj.trace)
        if self.hj.checks.rowCount() and not self.hj.checks.selectedItems():
            self.hj.checks.selectRow(0)

    def _on_hj_results(self) -> None:
        current = self.hj_fem_box.currentText()
        labels = [label for label, _ in self.hj.fem_sides()]
        self.hj_fem_box.clear()
        self.hj_fem_box.addItems(labels)
        if current in labels:
            self.hj_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_hj_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.hj.fem_sides())
        label = label or self.hj_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        self.hj_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "hj_fem"
        self.viewer.show_hss_joint_results(side.vtu, str(self.hj_field_box.currentData()), label)

    @staticmethod
    def _hj_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_hj(self) -> None:
        """Analytic checks of every combination, then CalculiX for the ones ticked in Cargas
        and the curves."""
        if getattr(self, "hj_worker", None) is not None:
            return
        if not self.hj.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.hj.error))
            return
        self.log.appendPlainText(tr("Nudo de armadura HSS: {n} combinaciones calculadas.",
                                    n=len(self.hj.results)))
        for text in hj.warnings(self.hj.connection(), self.hj.data):
            self.log.appendPlainText(text)
        if any(c.status.value == "ng" for c in self.hj.joint_results().limits):
            self.log.appendPlainText(tr("El nudo está fuera de los límites de aplicación del "
                                        "Capítulo K: sus resistencias no valen y no cumple."))
        self.show_hj_checks()
        if hj.has_fem(self.hj.data):
            self._solve_hj_fem()
        else:
            self.log.appendPlainText(tr("Los nudos K y N con traslape todavía no tienen modelo "
                                        "CalculiX: el cálculo es analítico."))

    def _solve_hj_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas and the curves."""
        from openfemconex.gui.hss_joint_panel import HJFemWorker
        from openfemconex.model import MeshSettings

        conn = self.hj.connection()
        chosen = set(self.hj.combinations.selected())
        combos = [c for c in self.hj.combination_list() if c.name in chosen and c.any_load()]
        curves = self.hj.curve_runs()
        if not combos and not curves:
            return
        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            QMessageBox.warning(self, "CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = HJFemWorker(conn, combos, self.hj.fem_dir(), EDITIONS["current"],
                             curves=curves, ccx=st.ccx,
                             fast=st.fast, threads=st.threads, parallel=st.parallel,
                             settings=mesh, strain_limit=st.strain_limit)
        worker.curves_done.connect(self._hj_curves_done)
        worker.curves_failed.connect(self._hj_curves_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._hj_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._hj_solve_finished)
        self.hj_worker = worker
        self._cancelled_run = False
        self.hj_solve_button.setEnabled(False)
        self.hj_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.hj.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        if curves:
            self.log.appendPlainText(tr("Además, {n} curvas de la unión (un modelo cada una).",
                                        n=len(curves)))
        self.solve_progress.start(len(combos) + len(curves), 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _hj_combo_done(self, name: str, sides: list) -> None:
        self.hj.attach_fem(name, sides)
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
                + tr(" en {s} s. Deformación plástica máxima {p} %.", s=f"{res.seconds:.0f}",
                     p=f"{100 * max(res.peeq.values(), default=0.0):.2f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _hj_curves_done(self, key: str, curves: list) -> None:
        from openfemconex.hj_curves import curve_title, is_moment

        self.hj.add_curves(curves)
        text = " ".join(tr("{title}: {n} puntos; máximo {v} ({limit}).",
                           title=tr(curve_title(c.key)), n=len(c.points) - 1,
                           v=fmt(c.y_u, Kind.MOMENT if is_moment(c.key) else Kind.FORCE,
                                 self.state.units), limit=tr(c.limit))
                        for c in curves)
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, tr(curve_title(key)))

    def _hj_curves_failed(self, key: str, msg: str) -> None:
        from openfemconex.hj_curves import curve_title

        title = tr(curve_title(key))
        text = tr("{title}: no se pudo resolver: {error}", title=title, error=msg)
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, title)

    def show_hj_curves(self) -> None:
        """The curves of the joint in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QTabWidget, QVBoxLayout

        from openfemconex.hj_curves import curve_figures, curve_title

        if not self.hj.curves:
            QMessageBox.information(self, tr("Curvas"), tr(
                "Las curvas se calculan con CalculiX al resolver, si se marcan en "
                "Identificación."))
            return
        folder = Path(self.hj.fem_dir())
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curvas"))
        layout = QVBoxLayout(dialog)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        for key, name in curve_figures(self.hj.curves, folder, self.state.units).items():
            picture = QLabel()
            picture.setPixmap(QPixmap(str(folder / name)))
            tabs.addTab(picture, tr(curve_title(key)))
        dialog.show()
        self._curve_dialog = dialog

    def stop_hj(self) -> None:
        if getattr(self, "hj_worker", None) is not None:
            self.hj_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _hj_solve_finished(self) -> None:
        self.hj_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.hj_solve_button.setEnabled(True)
        self.hj_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.hj.fem_sides():
            self.hj_ribbon.select("Análisis")
            self.show_hj_fem(self.hj.fem_sides()[0][0])
            self.show_hj_checks()

    # ------------------------------------------------------------------ report
    def _hj_report_ready(self) -> bool:
        if not self.hj.results or self.hj.stale:
            if not self.hj.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
                                                             error=self.hj.error))
                return False
        return True

    def _hj_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.hj.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _hj_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_hj_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def _hj_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models and curves rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import hss_joint_scene

        figures: dict = {}
        if self.hj.curves:
            from openfemconex.hj_curves import curve_figures

            figures["curves"] = curve_figures(self.hj.curves, folder, self.state.units)
        sides = [s for _, s in self.hj.fem_sides()]
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return figures
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(hss_joint_scene.render_figures(folder, sides, errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_hj_report(self) -> Path | None:
        if not self._hj_report_ready():
            return None
        folder = self._hj_report_dir()
        picture = self._hj_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.hj.help_dir()).glob("hj_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.hj.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=self._hj_fem_figures(folder))
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_hj_report(self) -> None:
        path = self.generate_hj_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_hj_docx(self, path: str | None = None) -> Path | None:
        if not self._hj_report_ready():
            return None
        folder = self._hj_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._hj_picture(folder)
        out = self.hj.report_docx(Path(path), folder, picture=picture,
                                  fem_figures=self._hj_fem_figures(folder))
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_hj_pdf(self, path: str | None = None) -> Path | None:
        if not self._hj_report_ready():
            return None
        folder = self._hj_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._hj_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.hj.report_html(figure_base=base, picture=picture,
                                   fem_figures=self._hj_fem_figures(folder))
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
    def _fill_hj(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.hj.index == index
        kind = hj.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, hj.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + hj.summary(conn)])
        for name in pages_used(conn):
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("hj_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("hj_loads", index))
        results = self.hj.results if current else []
        try:
            names = [c.name for c in hj.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = []
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.hj.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("hj_checks", index))
        item.setExpanded(current)

    def _hj_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "hj_page" else name
        if self.mode != MODE or self.hj.index != index:
            self.set_mode(MODE, index)
        if kind == "hj_page":
            self.hj_ribbon.select("Geometría")
            self.show_hj_page(name[1])
        elif kind == "hj_loads":
            self.hj_ribbon.select("Cargas")
        else:
            self.hj_ribbon.select("Verificación")
