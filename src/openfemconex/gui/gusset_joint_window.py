# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the truss joints with a gusset.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the other connections: its
ribbon (the same stages), the pages of data in the Properties dock, the 3D view, the
calculation behind "Resolver", the report and its branch of the project tree. The window
keeps one :class:`GussetJointEditor` in ``self.gj`` and edits it while ``self.mode`` is
``gusset_joint``. "Resolver" runs the analytic checks of every combination and of the layout.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import gusset_joint_project as gj
from openfemconex.gui.connection_picker import type_icon, type_title
from openfemconex.gui.gusset_joint_panel import pages_used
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
from openfemconex.verdict import passes

MODE = gj.TYPE
"""``MainWindow.mode`` while a truss joint with a gusset is edited."""

GEOMETRY_PAGES = (("Nudo y cordón", "column"), ("Cartela al cordón", "weld"),
                  ("Diagonal izquierda", "brace"), ("Montante", "brace"),
                  ("Diagonal derecha", "brace"), ("Cartela", "plate"))
HELP_TOPIC = "20"


class GussetJointWindow:
    """Ribbon, pages, view, calculation, report and tree of the truss joints with a gusset."""

    # ------------------------------------------------------------------ construction
    def _build_gj_ribbon(self) -> None:
        self.gj_ribbon = Ribbon()
        self.ribbons.addWidget(self.gj_ribbon)
        tab = self.gj_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.gj_units_box = QComboBox()
        self.gj_units_box.addItems(unit_presets())
        self.gj_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.gj_units_box)

        tab = self.gj_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_gj_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_gj_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.gj.combinations),
                           self.gj.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.gj.combinations),
                                  self.gj.combinations.combos.setFocus()),
            edit_combinations=lambda: self.gj.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_gj, stop=self.stop_gj, progress=self.show_progress,
            generate=self.generate_gj_report, open_report=self.open_gj_report,
            pdf=self.export_gj_pdf, docx=self.export_gj_docx,
            ficha=lambda: self.show_gj_page("Identificación"),
            solve_tip="Calcula las verificaciones de AISC 360-22, del Manual y de las Guías de "
                      "Diseño 24 y 29 para todas las combinaciones, y la disposición de pernos, "
                      "soldaduras y barras",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.gj_ribbon, actions)
        buttons = add_analysis_tab(self.gj_ribbon, actions)
        self.gj_solve_button, self.gj_stop_button = buttons.solve, buttons.stop
        tab = self.gj_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_gj_checks)
        add_report_tab(self.gj_ribbon, actions)
        tab = self.gj_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Nudos con cartela", icon("help"),
                     lambda: self.show_help(self._gj_topic()),
                     "Configuraciones, tamaño de la cartela, camino de la fuerza y estados "
                     "límite de los nudos con cartela (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.gj_ribbon.tab_changed.connect(self._gj_ribbon_tab)

    def _add_gj_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.gj.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.gj.trace)
        self.bottom.addTab(self.gj.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_gj_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.gj.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _gj_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.gj.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.gj.pages.values():
                self.properties.setCurrentWidget(self.gj.pages["Nudo y cordón"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_gj_checks()

    def _show_gj_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.gj.index < 0:
            return
        self._view = "gj"
        self._update_status()
        try:
            conn = self.gj.connection()
        except Exception:
            return
        self.viewer.show_gusset_joint(conn, reset=reset)

    def show_gj_checks(self) -> None:
        self.bottom.setCurrentWidget(self.gj.checks)
        self.properties.setCurrentWidget(self.gj.trace)
        if self.gj.checks.rowCount() and not self.gj.checks.selectedItems():
            self.gj.checks.selectRow(0)

    def _on_gj_results(self) -> None:
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _gj_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_gj(self) -> None:
        """Analytic checks of every combination and of the layout."""
        if not self.gj.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.gj.error))
            return
        results = self.gj.joint_results()
        self.log.appendPlainText(tr("Nudo con cartela: {n} combinaciones calculadas.",
                                    n=len(results.combos)))
        for text in gj.warnings(self.gj.connection(), self.gj.data):
            self.log.appendPlainText(text)
        if not passes(results.detailing):
            self.log.appendPlainText(tr("Hay errores en la disposición: separaciones, bordes, "
                                        "filetes o barras que chocan. El nudo no cumple."))
        self.show_gj_checks()

    def stop_gj(self) -> None:
        """Nothing to stop: the calculation is analytic."""

    # ------------------------------------------------------------------ report
    def _gj_report_ready(self) -> bool:
        if not self.gj.results or self.gj.stale:
            if not self.gj.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
                                                             error=self.gj.error))
                return False
        return True

    def _gj_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.gj.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _gj_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_gj_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def generate_gj_report(self) -> Path | None:
        if not self._gj_report_ready():
            return None
        folder = self._gj_report_dir()
        picture = self._gj_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.gj.help_dir()).glob("gj_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.gj.report_html(figure_base="", help_figures="esquemas", picture=picture)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_gj_report(self) -> None:
        path = self.generate_gj_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_gj_docx(self, path: str | None = None) -> Path | None:
        if not self._gj_report_ready():
            return None
        folder = self._gj_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._gj_picture(folder)
        out = self.gj.report_docx(Path(path), folder, picture=picture)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_gj_pdf(self, path: str | None = None) -> Path | None:
        if not self._gj_report_ready():
            return None
        folder = self._gj_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._gj_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.gj.report_html(figure_base=base, picture=picture)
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
    def _fill_gj(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.gj.index == index
        kind = gj.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, gj.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + gj.summary(conn)])
        for name in pages_used(conn):
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("gj_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("gj_loads", index))
        results = self.gj.results if current else []
        try:
            names = [c.name for c in gj.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = []
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.gj.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("gj_checks", index))
        item.setExpanded(current)

    def _gj_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "gj_page" else name
        if self.mode != MODE or self.gj.index != index:
            self.set_mode(MODE, index)
        if kind == "gj_page":
            self.gj_ribbon.select("Geometría")
            self.show_gj_page(name[1])
        elif kind == "gj_loads":
            self.gj_ribbon.select("Cargas")
        else:
            self.gj_ribbon.select("Verificación")
