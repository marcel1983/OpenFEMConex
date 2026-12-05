# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the beam and column splices.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the end plate and the
simple shear connection: its ribbon (the same stages as the other connection
types), the pages of data in the Properties dock, the 3D view, the calculation
behind "Resolver", the report and its branch of the project tree. The window keeps
one :class:`SpliceEditor` in ``self.sp`` and edits it while ``self.mode`` is
``splice``. "Resolver" runs the analytic checks of every combination and the bolt
layout; the CalculiX model of the splices comes in a later phase.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import splice_project as spp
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

MODE = spp.TYPE
"""``MainWindow.mode`` while a splice is edited."""

GEOMETRY_PAGES = (("Miembros", "column"), ("Cubreplacas de ala", "plate"),
                  ("Pernos de ala", "anchor"), ("Cubreplacas de alma", "plate"),
                  ("Pernos de alma", "anchor"))


class SpliceWindow:
    """Ribbon, pages, view, calculation, report and tree of the splices."""

    # ------------------------------------------------------------------ construction
    def _build_sp_ribbon(self) -> None:
        self.sp_ribbon = Ribbon()
        self.ribbons.addWidget(self.sp_ribbon)
        tab = self.sp_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.sp_units_box = QComboBox()
        self.sp_units_box.addItems(unit_presets())
        self.sp_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.sp_units_box)

        tab = self.sp_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_sp_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_sp_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.sp.combinations),
                           self.sp.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.sp.combinations),
                                  self.sp.combinations.combos.setFocus()),
            edit_combinations=lambda: self.sp.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_sp, stop=lambda: None, progress=self.show_progress,
            generate=self.generate_sp_report, open_report=self.open_sp_report,
            pdf=self.export_sp_pdf, docx=self.export_sp_docx,
            ficha=lambda: self.show_sp_page("Identificación"),
            settings_tip="Tamaño de malla, malla rápida, hilos de CalculiX y límite de "
                         "deformación plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 y del Manual (Partes 7, 11 "
                      "y 14) para todas las combinaciones y la disposición de pernos",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.sp_ribbon, actions)
        buttons = add_analysis_tab(self.sp_ribbon, actions)
        self.sp_solve_button, self.sp_stop_button = buttons.solve, buttons.stop
        tab = self.sp_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_sp_checks)
        add_report_tab(self.sp_ribbon, actions)
        tab = self.sp_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Empalmes", icon("help"), lambda: self.show_help(self._sp_topic()),
                     "Configuraciones, camino de las fuerzas y estados límite de los "
                     "empalmes (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.sp_ribbon.tab_changed.connect(self._sp_ribbon_tab)

    def _add_sp_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.sp.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.sp.trace)
        self.bottom.addTab(self.sp.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_sp_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.sp.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _sp_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.sp.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.sp.pages.values():
                self.properties.setCurrentWidget(self.sp.pages["Miembros"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_sp_checks()

    def _show_sp_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.sp.index < 0:
            return
        self._view = "sp"
        self._update_status()
        try:
            splice = self.sp.connection()
        except Exception:
            return
        self.viewer.show_splice(splice, reset=reset)

    def show_sp_checks(self) -> None:
        self.bottom.setCurrentWidget(self.sp.checks)
        self.properties.setCurrentWidget(self.sp.trace)
        if self.sp.checks.rowCount() and not self.sp.checks.selectedItems():
            self.sp.checks.selectRow(0)

    def _on_sp_results(self) -> None:
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _sp_topic() -> int:
        return find_section("10")[0]

    # ------------------------------------------------------------------ calculation
    def solve_sp(self) -> None:
        """Analytic checks of every combination and the bolt layout."""
        if not self.sp.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.sp.error))
            return
        n = len([r for r in self.sp.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Empalme: {n} combinaciones calculadas.", n=n))
        bad = [c for c in self.sp.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición de pernos no cumple los mínimos de "
                                        "AISC 360-22 §J3.3/§J3.4: revise el bloque {block}.",
                                        block=DETAIL_COMBO))
        self.log.appendPlainText(tr("Empalmes: verificaciones analíticas listas; el modelo "
                                    "CalculiX llega en una fase posterior."))
        self.show_sp_checks()

    # ------------------------------------------------------------------ report
    def _sp_report_ready(self) -> bool:
        if not self.sp.results or self.sp.stale:
            if not self.sp.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
                                                             error=self.sp.error))
                return False
        return True

    def _sp_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.sp.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _sp_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_sp_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def generate_sp_report(self) -> Path | None:
        if not self._sp_report_ready():
            return None
        folder = self._sp_report_dir()
        picture = self._sp_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.sp.help_dir()).glob("empalme_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.sp.report_html(figure_base="", help_figures="esquemas", picture=picture)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_sp_report(self) -> None:
        path = self.generate_sp_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_sp_docx(self, path: str | None = None) -> Path | None:
        if not self._sp_report_ready():
            return None
        folder = self._sp_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._sp_picture(folder)
        out = self.sp.report_docx(Path(path), folder, picture=picture)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_sp_pdf(self, path: str | None = None) -> Path | None:
        if not self._sp_report_ready():
            return None
        folder = self._sp_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._sp_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.sp.report_html(figure_base=base, picture=picture)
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
    def _fill_sp(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.sp.index == index
        kind = spp.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, spp.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + spp.summary(conn)])
        for name, _ in GEOMETRY_PAGES:
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("sp_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("sp_loads", index))
        results = self.sp.results if current else []
        try:
            names = [c.name for c in spp.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = []
        if "flange_bolts" in spp.uses(conn) or spp.has_web(conn):
            names.insert(0, DETAIL_COMBO)  # only splices with bolts
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.sp.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("sp_checks", index))
        item.setExpanded(current)

    def _sp_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "sp_page" else name
        if self.mode != MODE or self.sp.index != index:
            self.set_mode(MODE, index)
        if kind == "sp_page":
            self.sp_ribbon.select("Geometría")
            self.show_sp_page(name[1])
        elif kind == "sp_loads":
            self.sp_ribbon.select("Cargas")
        else:
            self.sp_ribbon.select("Verificación")
