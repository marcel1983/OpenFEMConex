# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the truss support on an HSS column.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the splices: its ribbon (the
same stages as the other connection types), the pages of data in the Properties dock,
the 3D view, the calculation behind "Resolver", the report and its branch of the
project tree. The window keeps one :class:`TrussEditor` in ``self.tr`` and edits it
while ``self.mode`` is ``truss_support``. "Resolver" runs the analytic checks of every
combination and the bolt layout; the CalculiX model of this type comes in a later
phase.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import truss_project as trp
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

MODE = trp.TYPE
"""``MainWindow.mode`` while a truss support is edited."""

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
            solve=self.solve_tr, stop=lambda: None, progress=self.show_progress,
            generate=self.generate_tr_report, open_report=self.open_tr_report,
            pdf=self.export_tr_pdf, docx=self.export_tr_docx,
            ficha=lambda: self.show_tr_page("Identificación"),
            settings_tip="Opciones de análisis (las mismas de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulos J y K) y del "
                      "Manual (Partes 7, 9 y 13) para todas las combinaciones y la "
                      "disposición de pernos",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.tr_ribbon, actions)
        buttons = add_analysis_tab(self.tr_ribbon, actions)
        self.tr_solve_button, self.tr_stop_button = buttons.solve, buttons.stop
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
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _tr_topic() -> int:
        return find_section("11")[0]

    # ------------------------------------------------------------------ calculation
    def solve_tr(self) -> None:
        """Analytic checks of every combination and the bolt layout."""
        if not self.tr.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.tr.error))
            return
        n = len([r for r in self.tr.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Apoyo de armadura: {n} combinaciones calculadas.", n=n))
        bad = [c for c in self.tr.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición de pernos no cumple los mínimos de "
                                        "AISC 360-22 §J3.3/§J3.4: revise el bloque {block}.",
                                        block=DETAIL_COMBO))
        self.log.appendPlainText(tr("Apoyo de armadura: verificaciones analíticas listas; su "
                                    "modelo CalculiX llega en una fase posterior."))
        self.show_tr_checks()

    # ------------------------------------------------------------------ report
    def _tr_report_ready(self) -> bool:
        if not self.tr.results or self.tr.stale:
            if not self.tr.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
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

    def generate_tr_report(self) -> Path | None:
        if not self._tr_report_ready():
            return None
        folder = self._tr_report_dir()
        picture = self._tr_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.tr.help_dir()).glob("armadura_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.tr.report_html(figure_base="", help_figures="esquemas", picture=picture)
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
        out = self.tr.report_docx(Path(path), folder, picture=picture)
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
        html = self.tr.report_html(figure_base=base, picture=picture)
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
