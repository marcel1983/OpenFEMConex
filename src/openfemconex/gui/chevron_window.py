# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the chevron braces.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the other connections: its
ribbon (the same stages), the pages of data in the Properties dock, the 3D view, the
calculation behind "Resolver", the report and its branch of the project tree. The window
keeps one :class:`ChevronEditor` in ``self.ch`` and edits it while ``self.mode`` is
``chevron``. "Resolver" runs the analytic checks of every combination and the layout.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import chevron_project as cp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.chevron_panel import pages_used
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

MODE = cp.TYPE
"""``MainWindow.mode`` while the braces of a joint are edited."""

GEOMETRY_PAGES = (("Perfiles", "column"), ("Viga como miembro", "column"),
                  ("Arriostre inferior derecho", "brace"),
                  ("Arriostre inferior izquierdo", "brace"), ("Cartela inferior", "plate"),
                  ("Arriostre superior derecho", "brace"),
                  ("Arriostre superior izquierdo", "brace"), ("Cartela superior", "plate"),
                  ("Cartela a la viga", "anchor"), ("Atiezadores", "plate"))
HELP_TOPIC = "17"


class ChevronWindow:
    """Ribbon, pages, view, calculation, report and tree of the chevron braces."""

    # ------------------------------------------------------------------ construction
    def _build_ch_ribbon(self) -> None:
        self.ch_ribbon = Ribbon()
        self.ribbons.addWidget(self.ch_ribbon)
        tab = self.ch_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.ch_units_box = QComboBox()
        self.ch_units_box.addItems(unit_presets())
        self.ch_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.ch_units_box)

        tab = self.ch_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_ch_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_ch_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.ch.combinations),
                           self.ch.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.ch.combinations),
                                  self.ch.combinations.combos.setFocus()),
            edit_combinations=lambda: self.ch.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_ch, stop=self.stop_ch, progress=self.show_progress,
            generate=self.generate_ch_report, open_report=self.open_ch_report,
            pdf=self.export_ch_pdf, docx=self.export_ch_docx,
            ficha=lambda: self.show_ch_page("Identificación"),
            settings_tip="Opciones de CalculiX; esta conexión todavía no las usa: su cálculo es "
                         "analítico",
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulos D, E y J), del "
                      "Manual (Partes 7, 9, 10 y 13) y de la Guía de Diseño 29 para todas las "
                      "combinaciones y la disposición",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.ch_ribbon, actions)
        buttons = add_analysis_tab(self.ch_ribbon, actions)
        self.ch_solve_button, self.ch_stop_button = buttons.solve, buttons.stop
        tab = self.ch_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_ch_checks)
        add_report_tab(self.ch_ribbon, actions)
        tab = self.ch_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Chevrón", icon("help"),
                     lambda: self.show_help(self._ch_topic()),
                     "Configuraciones, efecto chevrón, viga y estados límite de los "
                     "arriostres en chevrón (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.ch_ribbon.tab_changed.connect(self._ch_ribbon_tab)

    def _add_ch_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.ch.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.ch.trace)
        self.bottom.addTab(self.ch.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_ch_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.ch.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _ch_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.ch.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.ch.pages.values():
                self.properties.setCurrentWidget(self.ch.pages["Perfiles"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_ch_checks()

    def _show_ch_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.ch.index < 0:
            return
        self._view = "ch"
        self._update_status()
        try:
            conn = self.ch.connection()
        except Exception:
            return
        self.viewer.show_chevron(conn, reset=reset)

    def show_ch_checks(self) -> None:
        self.bottom.setCurrentWidget(self.ch.checks)
        self.properties.setCurrentWidget(self.ch.trace)
        if self.ch.checks.rowCount() and not self.ch.checks.selectedItems():
            self.ch.checks.selectRow(0)

    def _on_ch_results(self) -> None:
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _ch_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_ch(self) -> None:
        """Analytic checks of every combination and the layout."""
        if not self.ch.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.ch.error))
            return
        n = len([r for r in self.ch.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Arriostres en chevrón: {n} combinaciones calculadas.",
                                    n=n))
        bad = [c for c in self.ch.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición no cumple los mínimos de AISC "
                                        "360-22 (pernos o soldaduras): revise el bloque "
                                        "{block}.", block=DETAIL_COMBO))
        self.show_ch_checks()

    def stop_ch(self) -> None:
        """Nothing to stop: the analytic checks take a moment."""

    # ------------------------------------------------------------------ report
    def _ch_report_ready(self) -> bool:
        if not self.ch.results or self.ch.stale:
            if not self.ch.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
                                                             error=self.ch.error))
                return False
        return True

    def _ch_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.ch.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _ch_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_ch_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def generate_ch_report(self) -> Path | None:
        if not self._ch_report_ready():
            return None
        folder = self._ch_report_dir()
        picture = self._ch_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.ch.help_dir()).glob("ar_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.ch.report_html(figure_base="", help_figures="esquemas", picture=picture)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_ch_report(self) -> None:
        path = self.generate_ch_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_ch_docx(self, path: str | None = None) -> Path | None:
        if not self._ch_report_ready():
            return None
        folder = self._ch_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._ch_picture(folder)
        out = self.ch.report_docx(Path(path), folder, picture=picture)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_ch_pdf(self, path: str | None = None) -> Path | None:
        if not self._ch_report_ready():
            return None
        folder = self._ch_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._ch_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.ch.report_html(figure_base=base, picture=picture)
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
    def _fill_ch(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.ch.index == index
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
            child.setData(0, Qt.ItemDataRole.UserRole, ("ch_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("ch_loads", index))
        results = self.ch.results if current else []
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
                    tr(" (desactualizado)") if self.ch.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("ch_checks", index))
        item.setExpanded(current)

    def _ch_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "ch_page" else name
        if self.mode != MODE or self.ch.index != index:
            self.set_mode(MODE, index)
        if kind == "ch_page":
            self.ch_ribbon.select("Geometría")
            self.show_ch_page(name[1])
        elif kind == "ch_loads":
            self.ch_ribbon.select("Cargas")
        else:
            self.ch_ribbon.select("Verificación")
