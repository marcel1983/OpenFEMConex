# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the embedded plate.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the other connections: its
ribbon (the same stages), the pages of data in the Properties dock, the 3D view, the
calculation behind "Resolver", the report and its branch of the project tree. The window
keeps one :class:`EmbeddedPlateEditor` in ``self.pe`` and edits it while ``self.mode`` is
``embedded_plate``. "Resolver" runs the analytic checks of every combination and the layout.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import embedded_plate_project as epp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.connection_picker import type_icon, type_title
from openfemconex.gui.embedded_plate_panel import pages_used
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

MODE = epp.TYPE
"""``MainWindow.mode`` while an embedded plate is edited."""

GEOMETRY_PAGES = (("Viga y configuración", "column"), ("Placa simple", "plate"),
                  ("Pernos de la viga", "anchor"), ("Placa embebida", "plate"),
                  ("Pernos de cabeza", "anchor"), ("Concreto", "column"),
                  ("Barras del muro o columna", "anchor"), ("Refuerzo de anclaje", "anchor"))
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
            generate=self.generate_pe_report, open_report=self.open_pe_report,
            pdf=self.export_pe_pdf, docx=self.export_pe_docx,
            ficha=lambda: self.show_pe_page("Identificación"),
            settings_tip="Opciones de CalculiX; esta conexión todavía no las usa: su cálculo es "
                         "analítico",
            solve_tip="Calcula las verificaciones de ACI 318-19 (Capítulo 17) y de AISC 360-22 "
                      "para todas las combinaciones, y la disposición de los pernos",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.pe_ribbon, actions)
        buttons = add_analysis_tab(self.pe_ribbon, actions)
        self.pe_solve_button, self.pe_stop_button = buttons.solve, buttons.stop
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
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _pe_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_pe(self) -> None:
        """Analytic checks of every combination and the layout."""
        if not self.pe.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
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

    def stop_pe(self) -> None:
        """Nothing to stop: the analytic checks take a moment."""

    # ------------------------------------------------------------------ report
    def _pe_report_ready(self) -> bool:
        if not self.pe.results or self.pe.stale:
            if not self.pe.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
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

    def generate_pe_report(self) -> Path | None:
        if not self._pe_report_ready():
            return None
        folder = self._pe_report_dir()
        picture = self._pe_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.pe.help_dir()).glob("pe_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.pe.report_html(figure_base="", help_figures="esquemas", picture=picture)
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
        out = self.pe.report_docx(Path(path), folder, picture=picture)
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
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.pe.report_html(figure_base=base, picture=picture)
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
