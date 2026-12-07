# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the bolted splice of single and double angles.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the truss support: its ribbon
(the same stages as the other connection types), the pages of data in the Properties
dock, the 3D view, the calculation behind "Resolver", the report and its branch of the
project tree. The window keeps one :class:`AngleSpliceEditor` in ``self.ang`` and edits
it while ``self.mode`` is ``angle_splice``. "Resolver" runs the analytic checks of
every combination and the bolt layout.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import angle_splice_project as asp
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

MODE = asp.TYPE
"""``MainWindow.mode`` while an angle splice is edited."""

GEOMETRY_PAGES = (("Angulares", "column"), ("Pernos", "anchor"), ("Ala vertical", "plate"),
                  ("Ala horizontal", "plate"), ("Empalme", "plate"))
HELP_TOPIC = "12"


class AngleSpliceWindow:
    """Ribbon, pages, view, calculation, report and tree of the angle splices."""

    # ------------------------------------------------------------------ construction
    def _build_ang_ribbon(self) -> None:
        self.ang_ribbon = Ribbon()
        self.ribbons.addWidget(self.ang_ribbon)
        tab = self.ang_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.ang_units_box = QComboBox()
        self.ang_units_box.addItems(unit_presets())
        self.ang_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.ang_units_box)

        tab = self.ang_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_ang_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_ang_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.ang.combinations),
                           self.ang.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.ang.combinations),
                                  self.ang.combinations.combos.setFocus()),
            edit_combinations=lambda: self.ang.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_ang, stop=lambda: None, progress=self.show_progress,
            generate=self.generate_ang_report, open_report=self.open_ang_report,
            pdf=self.export_ang_pdf, docx=self.export_ang_docx,
            ficha=lambda: self.show_ang_page("Identificación"),
            settings_tip="Tamaño de malla, malla rápida, hilos de CalculiX y límite de "
                         "deformación plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulos D, H y J) y del "
                      "Manual (Partes 7 y 9) para todas las combinaciones y la disposición "
                      "de pernos",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.ang_ribbon, actions)
        buttons = add_analysis_tab(self.ang_ribbon, actions)
        self.ang_solve_button, self.ang_stop_button = buttons.solve, buttons.stop
        tab = self.ang_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_ang_checks)
        add_report_tab(self.ang_ribbon, actions)
        tab = self.ang_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Empalme de angulares", icon("help"),
                     lambda: self.show_help(self._ang_topic()),
                     "Configuraciones, camino de las fuerzas y estados límite del empalme "
                     "de angulares (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.ang_ribbon.tab_changed.connect(self._ang_ribbon_tab)

    def _add_ang_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.ang.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.ang.trace)
        self.bottom.addTab(self.ang.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_ang_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.ang.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _ang_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.ang.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.ang.pages.values():
                self.properties.setCurrentWidget(self.ang.pages["Angulares"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_ang_checks()

    def _show_ang_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.ang.index < 0:
            return
        self._view = "ang"
        self._update_status()
        try:
            conn = self.ang.connection()
        except Exception:
            return
        self.viewer.show_angle_splice(conn, reset=reset)

    def show_ang_checks(self) -> None:
        self.bottom.setCurrentWidget(self.ang.checks)
        self.properties.setCurrentWidget(self.ang.trace)
        if self.ang.checks.rowCount() and not self.ang.checks.selectedItems():
            self.ang.checks.selectRow(0)

    def _on_ang_results(self) -> None:
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _ang_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_ang(self) -> None:
        """Analytic checks of every combination and the bolt layout."""
        if not self.ang.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.ang.error))
            return
        n = len([r for r in self.ang.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Empalme de angulares: {n} combinaciones calculadas.",
                                    n=n))
        bad = [c for c in self.ang.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición de pernos no cumple los mínimos de "
                                        "AISC 360-22 §J3.3/§J3.4: revise el bloque {block}.",
                                        block=DETAIL_COMBO))
        self.show_ang_checks()

    # ------------------------------------------------------------------ report
    def _ang_report_ready(self) -> bool:
        if not self.ang.results or self.ang.stale:
            if not self.ang.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
                                                             error=self.ang.error))
                return False
        return True

    def _ang_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.ang.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _ang_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_ang_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def generate_ang_report(self) -> Path | None:
        if not self._ang_report_ready():
            return None
        folder = self._ang_report_dir()
        picture = self._ang_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.ang.help_dir()).glob("angulares_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.ang.report_html(figure_base="", help_figures="esquemas", picture=picture)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_ang_report(self) -> None:
        path = self.generate_ang_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_ang_docx(self, path: str | None = None) -> Path | None:
        if not self._ang_report_ready():
            return None
        folder = self._ang_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._ang_picture(folder)
        out = self.ang.report_docx(Path(path), folder, picture=picture)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_ang_pdf(self, path: str | None = None) -> Path | None:
        if not self._ang_report_ready():
            return None
        folder = self._ang_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._ang_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.ang.report_html(figure_base=base, picture=picture)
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
    def _fill_ang(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.ang.index == index
        kind = asp.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, asp.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + asp.summary(conn)])
        for name, _ in GEOMETRY_PAGES:
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("ang_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("ang_loads", index))
        results = self.ang.results if current else []
        try:
            names = [DETAIL_COMBO] + [c.name for c in asp.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = [DETAIL_COMBO]
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.ang.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("ang_checks", index))
        item.setExpanded(current)

    def _ang_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "ang_page" else name
        if self.mode != MODE or self.ang.index != index:
            self.set_mode(MODE, index)
        if kind == "ang_page":
            self.ang_ribbon.select("Geometría")
            self.show_ang_page(name[1])
        elif kind == "ang_loads":
            self.ang_ribbon.select("Cargas")
        else:
            self.ang_ribbon.select("Verificación")
