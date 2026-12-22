# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the braces at a beam-column joint.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the other connections: its
ribbon (the same stages), the pages of data in the Properties dock, the 3D view, the
calculation behind "Resolver", the report and its branch of the project tree. The window
keeps one :class:`BracingEditor` in ``self.ar`` and edits it while ``self.mode`` is
``bracing``. "Resolver" runs the analytic checks of every combination and the layout.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import bracing_project as bp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.bracing_panel import pages_used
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

MODE = bp.TYPE
"""``MainWindow.mode`` while the braces of a joint are edited."""

GEOMETRY_PAGES = (("Perfiles", "column"), ("Arriostre superior", "column"),
                  ("Cartela superior", "plate"), ("Arriostre inferior", "column"),
                  ("Cartela inferior", "plate"), ("Cartela a la columna", "anchor"),
                  ("Viga a la columna", "anchor"))
HELP_TOPIC = "16"


class BracingWindow:
    """Ribbon, pages, view, calculation, report and tree of the braces at beam-column joints."""

    # ------------------------------------------------------------------ construction
    def _build_ar_ribbon(self) -> None:
        self.ar_ribbon = Ribbon()
        self.ribbons.addWidget(self.ar_ribbon)
        tab = self.ar_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.ar_units_box = QComboBox()
        self.ar_units_box.addItems(unit_presets())
        self.ar_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.ar_units_box)

        tab = self.ar_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_ar_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_ar_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.ar.combinations),
                           self.ar.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.ar.combinations),
                                  self.ar.combinations.combos.setFocus()),
            edit_combinations=lambda: self.ar.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_ar, stop=self.stop_ar, progress=self.show_progress,
            generate=self.generate_ar_report, open_report=self.open_ar_report,
            pdf=self.export_ar_pdf, docx=self.export_ar_docx,
            ficha=lambda: self.show_ar_page("Identificación"),
            settings_tip="Opciones de CalculiX; esta conexión todavía no las usa: su cálculo es "
                         "analítico",
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulos D, E y J), del "
                      "Manual (Partes 7, 9, 10 y 13) y de la Guía de Diseño 29 para todas las "
                      "combinaciones y la disposición",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.ar_ribbon, actions)
        buttons = add_analysis_tab(self.ar_ribbon, actions)
        self.ar_solve_button, self.ar_stop_button = buttons.solve, buttons.stop
        tab = self.ar_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_ar_checks)
        add_report_tab(self.ar_ribbon, actions)
        tab = self.ar_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Arriostres", icon("help"),
                     lambda: self.show_help(self._ar_topic()),
                     "Configuraciones, reparto de fuerzas y estados límite de los arriostres "
                     "en la unión viga-columna (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.ar_ribbon.tab_changed.connect(self._ar_ribbon_tab)

    def _add_ar_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.ar.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.ar.trace)
        self.bottom.addTab(self.ar.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_ar_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.ar.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _ar_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.ar.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.ar.pages.values():
                self.properties.setCurrentWidget(self.ar.pages["Perfiles"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_ar_checks()

    def _show_ar_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.ar.index < 0:
            return
        self._view = "ar"
        self._update_status()
        try:
            conn = self.ar.connection()
        except Exception:
            return
        self.viewer.show_bracing(conn, reset=reset)

    def show_ar_checks(self) -> None:
        self.bottom.setCurrentWidget(self.ar.checks)
        self.properties.setCurrentWidget(self.ar.trace)
        if self.ar.checks.rowCount() and not self.ar.checks.selectedItems():
            self.ar.checks.selectRow(0)

    def _on_ar_results(self) -> None:
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _ar_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_ar(self) -> None:
        """Analytic checks of every combination and the layout."""
        if not self.ar.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.ar.error))
            return
        n = len([r for r in self.ar.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Arriostres: {n} combinaciones calculadas.",
                                    n=n))
        bad = [c for c in self.ar.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición no cumple los mínimos de AISC "
                                        "360-22 (pernos o soldaduras): revise el bloque "
                                        "{block}.", block=DETAIL_COMBO))
        self.show_ar_checks()

    def stop_ar(self) -> None:
        """Nothing to stop: the analytic checks take a moment."""

    # ------------------------------------------------------------------ report
    def _ar_report_ready(self) -> bool:
        if not self.ar.results or self.ar.stale:
            if not self.ar.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
                                                             error=self.ar.error))
                return False
        return True

    def _ar_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.ar.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _ar_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_ar_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def generate_ar_report(self) -> Path | None:
        if not self._ar_report_ready():
            return None
        folder = self._ar_report_dir()
        picture = self._ar_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.ar.help_dir()).glob("ar_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.ar.report_html(figure_base="", help_figures="esquemas", picture=picture)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_ar_report(self) -> None:
        path = self.generate_ar_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_ar_docx(self, path: str | None = None) -> Path | None:
        if not self._ar_report_ready():
            return None
        folder = self._ar_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._ar_picture(folder)
        out = self.ar.report_docx(Path(path), folder, picture=picture)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_ar_pdf(self, path: str | None = None) -> Path | None:
        if not self._ar_report_ready():
            return None
        folder = self._ar_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._ar_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.ar.report_html(figure_base=base, picture=picture)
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
    def _fill_ar(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.ar.index == index
        kind = bp.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, bp.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + bp.summary(conn)])
        for name in pages_used(conn):
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("ar_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("ar_loads", index))
        results = self.ar.results if current else []
        try:
            names = [DETAIL_COMBO] + [c.name for c in bp.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = [DETAIL_COMBO]
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.ar.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("ar_checks", index))
        item.setExpanded(current)

    def _ar_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "ar_page" else name
        if self.mode != MODE or self.ar.index != index:
            self.set_mode(MODE, index)
        if kind == "ar_page":
            self.ar_ribbon.select("Geometría")
            self.show_ar_page(name[1])
        elif kind == "ar_loads":
            self.ar_ribbon.select("Cargas")
        else:
            self.ar_ribbon.select("Verificación")
