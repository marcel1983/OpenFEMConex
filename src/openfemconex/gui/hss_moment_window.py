# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the moment connections to HSS columns.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the other connections: its
ribbon (the same stages), the pages of data in the Properties dock, the 3D view, the
calculation behind "Resolver", the report and its branch of the project tree. The window
keeps one :class:`HSSMomentEditor` in ``self.mh`` and edits it while ``self.mode`` is
``hss_moment``. "Resolver" runs the analytic checks of every combination; this type has no
CalculiX model yet.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QTreeWidgetItem

from openfemconex import hss_moment_project as mh
from openfemconex.gui.connection_picker import type_icon, type_title
from openfemconex.gui.help import about, find_section
from openfemconex.gui.hss_moment_panel import (
    BEAM,
    BOLTS,
    COLUMN,
    FLANGES,
    PLATES,
    TEE,
    WEB,
    pages_used,
)
from openfemconex.gui.icons import icon
from openfemconex.gui.ribbon import Ribbon
from openfemconex.gui.stages import (
    StageActions,
    add_analysis_tab,
    add_loads_tab,
    add_report_tab,
)
from openfemconex.i18n import tr

MODE = mh.TYPE
"""``MainWindow.mode`` while one of these connections is edited."""

GEOMETRY_PAGES = ((BEAM, "column"), (COLUMN, "column"), (WEB, "plate"), (FLANGES, "weld"),
                  (PLATES, "plate"), (TEE, "plate"), (BOLTS, "anchor"))
HELP_TOPIC = "23"


class HSSMomentWindow:
    """Ribbon, pages, view, calculation, report and tree of these connections."""

    # ------------------------------------------------------------------ construction
    def _build_mh_ribbon(self) -> None:
        self.mh_ribbon = Ribbon()
        self.ribbons.addWidget(self.mh_ribbon)
        tab = self.mh_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.mh_units_box = QComboBox()
        self.mh_units_box.addItems(unit_presets())
        self.mh_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.mh_units_box)

        tab = self.mh_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_mh_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_mh_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.mh.combinations),
                           self.mh.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.mh.combinations),
                                  self.mh.combinations.combos.setFocus()),
            edit_combinations=lambda: self.mh.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_mh, stop=lambda: None, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_mh_report, open_report=self.open_mh_report,
            pdf=self.export_mh_pdf, docx=self.export_mh_docx,
            ficha=lambda: self.show_mh_page("Identificación"),
            solve_tip="Calcula las verificaciones de AISC 360-22, del Manual y de la Guía de "
                      "Diseño 24, y los límites de aplicación, para todas las combinaciones",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.mh_ribbon, actions)
        buttons = add_analysis_tab(self.mh_ribbon, actions)
        self.mh_solve_button, self.mh_stop_button = buttons.solve, buttons.stop
        tab = self.mh_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_mh_checks)
        add_report_tab(self.mh_ribbon, actions)
        tab = self.mh_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Columna HSS", icon("help"),
                     lambda: self.show_help(self._mh_topic()),
                     "Los cuatro detalles, camino de las fuerzas, verificaciones y límites "
                     "de las vigas a columna HSS (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.mh_ribbon.tab_changed.connect(self._mh_ribbon_tab)

    def _add_mh_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.mh.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.mh.trace)
        self.bottom.addTab(self.mh.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_mh_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.mh.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _mh_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.mh.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.mh.pages.values():
                self.properties.setCurrentWidget(self.mh.pages["Viga"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_mh_checks()

    def _show_mh_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.mh.index < 0:
            return
        self._view = "mh"
        self._update_status()
        try:
            conn = self.mh.connection()
        except Exception:
            return
        self.viewer.show_hss_moment(conn, self.mh.layout(), reset=reset)

    def show_mh_checks(self) -> None:
        self.bottom.setCurrentWidget(self.mh.checks)
        self.properties.setCurrentWidget(self.mh.trace)
        if self.mh.checks.rowCount() and not self.mh.checks.selectedItems():
            self.mh.checks.selectRow(0)

    def _on_mh_results(self) -> None:
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _mh_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_mh(self) -> None:
        """Analytic checks of every combination."""
        if not self.mh.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
                                           error=self.mh.error))
            return
        self.log.appendPlainText(tr("Momento a columna HSS: {n} combinaciones calculadas.",
                                    n=len(self.mh.results)))
        for text in mh.warnings(self.mh.connection(), self.mh.data):
            self.log.appendPlainText(tr(text))
        if any(c.status.value == "ng" for c in self.mh.moment_results().limits):
            self.log.appendPlainText(tr("La conexión está fuera de los límites de aplicación "
                                        "o de las medidas mínimas: no cumple."))
        self.show_mh_checks()

    # ------------------------------------------------------------------ report
    def _mh_report_ready(self) -> bool:
        if not self.mh.results or self.mh.stale:
            if not self.mh.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
                                              error=self.mh.error))
                return False
        return True

    def _mh_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.mh.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _mh_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_mh_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def generate_mh_report(self) -> Path | None:
        if not self._mh_report_ready():
            return None
        folder = self._mh_report_dir()
        picture = self._mh_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.mh.help_dir()).glob("mh_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.mh.report_html(figure_base="", help_figures="esquemas", picture=picture)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_mh_report(self) -> None:
        path = self.generate_mh_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_mh_docx(self, path: str | None = None) -> Path | None:
        if not self._mh_report_ready():
            return None
        folder = self._mh_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._mh_picture(folder)
        out = self.mh.report_docx(Path(path), folder, picture=picture)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_mh_pdf(self, path: str | None = None) -> Path | None:
        if not self._mh_report_ready():
            return None
        folder = self._mh_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._mh_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.mh.report_html(figure_base=base, picture=picture)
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
    def _fill_mh(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.mh.index == index
        kind = mh.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, mh.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + mh.summary(conn)])
        for name in pages_used(conn):
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("mh_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("mh_loads", index))
        results = self.mh.results if current else []
        try:
            names = [c.name for c in mh.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = []
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.mh.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("mh_checks", index))
        item.setExpanded(current)

    def _mh_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "mh_page" else name
        if self.mode != MODE or self.mh.index != index:
            self.set_mode(MODE, index)
        if kind == "mh_page":
            self.mh_ribbon.select("Geometría")
            self.show_mh_page(name[1])
        elif kind == "mh_loads":
            self.mh_ribbon.select("Cargas")
        else:
            self.mh_ribbon.select("Verificación")
