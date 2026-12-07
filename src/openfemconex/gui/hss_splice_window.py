# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the splice of round, rectangular and square HSS.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the truss support: its ribbon
(the same stages as the other connection types), the pages of data in the Properties
dock, the 3D view, the calculation behind "Resolver", the report and its branch of the
project tree. The window keeps one :class:`HSSSpliceEditor` in ``self.hss`` and edits
it while ``self.mode`` is ``hss_splice``. "Resolver" runs the analytic checks of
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

from openfemconex import hss_splice_project as hp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.connection_picker import type_icon, type_title
from openfemconex.gui.help import about, find_section
from openfemconex.gui.hss_splice_panel import pages_used
from openfemconex.gui.icons import icon
from openfemconex.gui.ribbon import Ribbon
from openfemconex.gui.stages import (
    StageActions,
    add_analysis_tab,
    add_loads_tab,
    add_report_tab,
)
from openfemconex.i18n import tr

MODE = hp.TYPE
"""``MainWindow.mode`` while an HSS splice is edited."""

GEOMETRY_PAGES = (("Tubos", "column"), ("Pernos", "anchor"), ("Bridas", "plate"),
                  ("Soldaduras", "plate"), ("Placa de tope", "plate"),
                  ("Placa pasante", "plate"))
HELP_TOPIC = "13"


class HSSSpliceWindow:
    """Ribbon, pages, view, calculation, report and tree of the HSS splices."""

    # ------------------------------------------------------------------ construction
    def _build_hss_ribbon(self) -> None:
        self.hss_ribbon = Ribbon()
        self.ribbons.addWidget(self.hss_ribbon)
        tab = self.hss_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.hss_units_box = QComboBox()
        self.hss_units_box.addItems(unit_presets())
        self.hss_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.hss_units_box)

        tab = self.hss_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_hss_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_hss_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.hss.combinations),
                           self.hss.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.hss.combinations),
                                  self.hss.combinations.combos.setFocus()),
            edit_combinations=lambda: self.hss.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_hss, stop=lambda: None, progress=self.show_progress,
            generate=self.generate_hss_report, open_report=self.open_hss_report,
            pdf=self.export_hss_pdf, docx=self.export_hss_docx,
            ficha=lambda: self.show_hss_page("Identificación"),
            settings_tip="Tamaño de malla, malla rápida, hilos de CalculiX y límite de "
                         "deformación plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulos D a K), del Manual "
                      "(Partes 7 y 9) y de la Guía de Diseño 24 para todas las combinaciones "
                      "y la disposición",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.hss_ribbon, actions)
        buttons = add_analysis_tab(self.hss_ribbon, actions)
        self.hss_solve_button, self.hss_stop_button = buttons.solve, buttons.stop
        tab = self.hss_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_hss_checks)
        add_report_tab(self.hss_ribbon, actions)
        tab = self.hss_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Empalme de HSS", icon("help"),
                     lambda: self.show_help(self._hss_topic()),
                     "Configuraciones, camino de las fuerzas y estados límite del empalme "
                     "de tubos HSS (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.hss_ribbon.tab_changed.connect(self._hss_ribbon_tab)

    def _add_hss_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.hss.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.hss.trace)
        self.bottom.addTab(self.hss.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_hss_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.hss.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _hss_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.hss.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.hss.pages.values():
                self.properties.setCurrentWidget(self.hss.pages["Tubos"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_hss_checks()

    def _show_hss_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.hss.index < 0:
            return
        self._view = "hss"
        self._update_status()
        try:
            conn = self.hss.connection()
        except Exception:
            return
        self.viewer.show_hss_splice(conn, reset=reset)

    def show_hss_checks(self) -> None:
        self.bottom.setCurrentWidget(self.hss.checks)
        self.properties.setCurrentWidget(self.hss.trace)
        if self.hss.checks.rowCount() and not self.hss.checks.selectedItems():
            self.hss.checks.selectRow(0)

    def _on_hss_results(self) -> None:
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _hss_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_hss(self) -> None:
        """Analytic checks of every combination and the bolt layout."""
        if not self.hss.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.hss.error))
            return
        n = len([r for r in self.hss.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Empalme de HSS: {n} combinaciones calculadas.",
                                    n=n))
        bad = [c for c in self.hss.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición no cumple los mínimos de AISC "
                                        "360-22 (pernos o soldaduras): revise el bloque "
                                        "{block}.", block=DETAIL_COMBO))
        self.show_hss_checks()

    # ------------------------------------------------------------------ report
    def _hss_report_ready(self) -> bool:
        if not self.hss.results or self.hss.stale:
            if not self.hss.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
                                                             error=self.hss.error))
                return False
        return True

    def _hss_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.hss.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _hss_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_hss_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def generate_hss_report(self) -> Path | None:
        if not self._hss_report_ready():
            return None
        folder = self._hss_report_dir()
        picture = self._hss_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.hss.help_dir()).glob("hss_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.hss.report_html(figure_base="", help_figures="esquemas", picture=picture)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_hss_report(self) -> None:
        path = self.generate_hss_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_hss_docx(self, path: str | None = None) -> Path | None:
        if not self._hss_report_ready():
            return None
        folder = self._hss_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._hss_picture(folder)
        out = self.hss.report_docx(Path(path), folder, picture=picture)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_hss_pdf(self, path: str | None = None) -> Path | None:
        if not self._hss_report_ready():
            return None
        folder = self._hss_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._hss_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.hss.report_html(figure_base=base, picture=picture)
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
    def _fill_hss(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.hss.index == index
        kind = hp.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, hp.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + hp.summary(conn)])
        for name in pages_used(conn):
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("hss_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("hss_loads", index))
        results = self.hss.results if current else []
        try:
            names = [DETAIL_COMBO] + [c.name for c in hp.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = [DETAIL_COMBO]
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.hss.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("hss_checks", index))
        item.setExpanded(current)

    def _hss_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "hss_page" else name
        if self.mode != MODE or self.hss.index != index:
            self.set_mode(MODE, index)
        if kind == "hss_page":
            self.hss_ribbon.select("Geometría")
            self.show_hss_page(name[1])
        elif kind == "hss_loads":
            self.hss_ribbon.select("Cargas")
        else:
            self.hss_ribbon.select("Verificación")
