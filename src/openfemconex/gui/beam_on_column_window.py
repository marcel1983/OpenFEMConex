# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the beam continuous over a column.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the column on a beam: its ribbon
(the same stages as the other connection types), the pages of data in the Properties dock,
the 3D view, the calculation behind "Resolver", the report and its branch of the project
tree. The window keeps one :class:`BeamOnColumnEditor` in ``self.bc`` and edits it while
``self.mode`` is ``beam_on_column``. "Resolver" runs the analytic checks of every
combination and the layout; there is no CalculiX model of this connection yet.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import beam_on_column_project as bp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.beam_on_column_panel import pages_used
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
"""``MainWindow.mode`` while a beam on a column is edited."""

GEOMETRY_PAGES = (("Perfiles", "column"), ("Sujeción lateral", "column"),
                  ("Placa y pernos", "anchor"), ("Soldadura", "plate"),
                  ("Atiezadores", "plate"))
HELP_TOPIC = "21"


class BeamOnColumnWindow:
    """Ribbon, pages, view, calculation, report and tree of the beams on columns."""

    # ------------------------------------------------------------------ construction
    def _build_bc_ribbon(self) -> None:
        self.bc_ribbon = Ribbon()
        self.ribbons.addWidget(self.bc_ribbon)
        tab = self.bc_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.bc_units_box = QComboBox()
        self.bc_units_box.addItems(unit_presets())
        self.bc_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.bc_units_box)

        tab = self.bc_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_bc_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_bc_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.bc.combinations),
                           self.bc.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.bc.combinations),
                                  self.bc.combinations.combos.setFocus()),
            edit_combinations=lambda: self.bc.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_bc, stop=self.stop_bc, progress=self.show_progress,
            generate=self.generate_bc_report, open_report=self.open_bc_report,
            pdf=self.export_bc_pdf, docx=self.export_bc_docx,
            ficha=lambda: self.show_bc_page("Identificación"),
            settings_tip="Tamaño de malla, hilos de CalculiX y límite de deformación "
                         "plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulo J y Apéndice 6), "
                      "del Manual (Partes 7 a 9) y de las Guías de Diseño 13 y 24 para "
                      "todas las combinaciones y la disposición",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.bc_ribbon, actions)
        buttons = add_analysis_tab(self.bc_ribbon, actions)
        self.bc_solve_button, self.bc_stop_button = buttons.solve, buttons.stop
        tab = self.bc_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_bc_checks)
        add_report_tab(self.bc_ribbon, actions)
        tab = self.bc_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Viga sobre columna", icon("help"),
                     lambda: self.show_help(self._bc_topic()),
                     "Configuraciones, sujeción lateral, camino de las fuerzas y estados "
                     "límite de la viga continua sobre una columna (F1 en un campo abre su "
                     "sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.bc_ribbon.tab_changed.connect(self._bc_ribbon_tab)

    def _add_bc_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.bc.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.bc.trace)
        self.bottom.addTab(self.bc.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_bc_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.bc.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _bc_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.bc.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.bc.pages.values():
                self.properties.setCurrentWidget(self.bc.pages["Perfiles"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_bc_checks()

    def _show_bc_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.bc.index < 0:
            return
        self._view = "bc"
        self._update_status()
        try:
            conn = self.bc.connection()
        except Exception:
            return
        self.viewer.show_beam_on_column(conn, reset=reset)

    def show_bc_checks(self) -> None:
        self.bottom.setCurrentWidget(self.bc.checks)
        self.properties.setCurrentWidget(self.bc.trace)
        if self.bc.checks.rowCount() and not self.bc.checks.selectedItems():
            self.bc.checks.selectRow(0)

    def _on_bc_results(self) -> None:
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _bc_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_bc(self) -> None:
        """Analytic checks of every combination and the layout."""
        if not self.bc.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.bc.error))
            return
        n = len([r for r in self.bc.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Viga sobre columna: {n} combinaciones calculadas.",
                                    n=n))
        bad = [c for c in self.bc.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición no cumple los mínimos de AISC "
                                        "360-22 (pernos o soldaduras): revise el bloque "
                                        "{block}.", block=DETAIL_COMBO))
        self.show_bc_checks()

    def stop_bc(self) -> None:
        """Nothing to stop: the analytic checks end at once."""

    # ------------------------------------------------------------------ report
    def _bc_report_ready(self) -> bool:
        if not self.bc.results or self.bc.stale:
            if not self.bc.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
                                                             error=self.bc.error))
                return False
        return True

    def _bc_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.bc.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _bc_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_bc_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def generate_bc_report(self) -> Path | None:
        if not self._bc_report_ready():
            return None
        folder = self._bc_report_dir()
        picture = self._bc_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.bc.help_dir()).glob("vc_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.bc.report_html(figure_base="", help_figures="esquemas", picture=picture)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_bc_report(self) -> None:
        path = self.generate_bc_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_bc_docx(self, path: str | None = None) -> Path | None:
        if not self._bc_report_ready():
            return None
        folder = self._bc_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._bc_picture(folder)
        out = self.bc.report_docx(Path(path), folder, picture=picture)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_bc_pdf(self, path: str | None = None) -> Path | None:
        if not self._bc_report_ready():
            return None
        folder = self._bc_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._bc_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.bc.report_html(figure_base=base, picture=picture)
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
    def _fill_bc(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.bc.index == index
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
            child.setData(0, Qt.ItemDataRole.UserRole, ("bc_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("bc_loads", index))
        results = self.bc.results if current else []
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
                    tr(" (desactualizado)") if self.bc.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("bc_checks", index))
        item.setExpanded(current)

    def _bc_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "bc_page" else name
        if self.mode != MODE or self.bc.index != index:
            self.set_mode(MODE, index)
        if kind == "bc_page":
            self.bc_ribbon.select("Geometría")
            self.show_bc_page(name[1])
        elif kind == "bc_loads":
            self.bc_ribbon.select("Cargas")
        else:
            self.bc_ribbon.select("Verificación")
