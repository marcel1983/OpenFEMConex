# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the single-plate shear connection.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the end plate: its ribbon
(the same stages as the other connection types), the pages of data in the
Properties dock, the 3D view, the calculation behind "Resolver", the report and its
branch of the project tree. The window keeps one :class:`ShearTabEditor` in
``self.st`` and edits it while ``self.mode`` is ``shear_tab``. The CalculiX model
and the moment-rotation curve come in a later phase: "Resolver" runs the analytic
checks and gives the required rotation.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import shear_tab_project as stp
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

MODE = stp.TYPE
"""``MainWindow.mode`` while a shear connection is edited."""

GEOMETRY_PAGES = (("Configuración y perfiles", "column"), ("Placa", "plate"),
                  ("Pernos", "anchor"), ("Extremo de la viga", "column"),
                  ("Destaje", "plate"), ("Giro", "view"))


class ShearTabWindow:
    """Ribbon, pages, view, calculation, report and tree of the shear connection."""

    # ------------------------------------------------------------------ construction
    def _build_st_ribbon(self) -> None:
        self.st_ribbon = Ribbon()
        self.ribbons.addWidget(self.st_ribbon)
        tab = self.st_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.st_units_box = QComboBox()
        self.st_units_box.addItems(unit_presets())
        self.st_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.st_units_box)

        tab = self.st_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_st_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_st_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.st.combinations),
                           self.st.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.st.combinations),
                                  self.st.combinations.combos.setFocus()),
            edit_combinations=lambda: self.st.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_st, stop=lambda: None, progress=self.show_progress,
            generate=self.generate_st_report, open_report=self.open_st_report,
            pdf=self.export_st_pdf, docx=self.export_st_docx,
            ficha=lambda: self.show_st_page("Identificación"),
            settings_tip="Tamaño de malla, hilos de CalculiX y límite de deformación "
                         "plástica (el modelo CalculiX del corte simple llega en una fase "
                         "posterior)",
            solve_tip="Calcula las verificaciones de AISC 360-22 y del Manual (Partes 7, 9, "
                      "10 y 12) para todas las combinaciones, la geometría, la disposición "
                      "de pernos y el giro requerido",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.st_ribbon, actions)
        buttons = add_analysis_tab(self.st_ribbon, actions)
        self.st_solve_button, self.st_stop_button = buttons.solve, buttons.stop
        buttons.results.add_button("Giro requerido", icon("view"), self.show_st_rotation,
                                   "Giro que la conexión debe permitir: objetivo, giro de la "
                                   "viga y deriva")
        tab = self.st_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_st_checks)
        add_report_tab(self.st_ribbon, actions)
        tab = self.st_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Corte simple", icon("help"), lambda: self.show_help(self._st_topic()),
                     "Configuraciones, apoyos, camino de las fuerzas, estados límite y giro "
                     "de esta conexión (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.st_ribbon.tab_changed.connect(self._st_ribbon_tab)

    def _add_st_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.st.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.st.trace)
        self.bottom.addTab(self.st.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_st_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.st.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _st_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.st.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.st.pages.values():
                self.properties.setCurrentWidget(self.st.pages["Placa"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_st_checks()

    def _show_st_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.st.index < 0:
            return
        self._view = "st"
        self._update_status()
        try:
            st = self.st.connection()
        except Exception:
            return
        self.viewer.show_shear_tab(st, reset=reset)

    def show_st_checks(self) -> None:
        self.bottom.setCurrentWidget(self.st.checks)
        self.properties.setCurrentWidget(self.st.trace)
        if self.st.checks.rowCount() and not self.st.checks.selectedItems():
            self.st.checks.selectRow(0)

    def _on_st_results(self) -> None:
        self._update_status()
        self._fill_tree()

    @staticmethod
    def _st_topic() -> int:
        return find_section("08")[0]

    # ------------------------------------------------------------------ calculation
    def _rotation_text(self) -> str:
        rot = self.st.rotation
        if rot is None:
            return ""
        parts = [tr("objetivo {t} rad", t=f"{rot.target:.4f}"),
                 tr("viga {b} rad", b=f"{rot.beam:.4f}")]
        if rot.drift is not None:
            parts.append(tr("deriva {d} rad", d=f"{rot.drift:.4f}"))
        return tr("Giro requerido {r} rad ({parts}).", r=f"{rot.required:.4f}",
                  parts=", ".join(parts))

    def solve_st(self) -> None:
        """Analytic checks of every combination, the geometry, the bolt layout and the
        required rotation (the CalculiX model comes in a later phase)."""
        if not self.st.calculate():
            QMessageBox.warning(self, tr("Resolver"), tr("No se pudo calcular: {error}",
                                                          error=self.st.error))
            return
        n = len([r for r in self.st.results
                 if r.combo.name not in (stp.GEOMETRY_COMBO, DETAIL_COMBO)])
        self.log.appendPlainText(tr("Corte simple: {n} combinaciones calculadas.", n=n))
        if self.st.blocked:
            self.log.appendPlainText(tr("La disposición de pernos no es construible: "
                                        "{error}", error=self.st.blocked))
        text = self._rotation_text()
        if text:
            self.log.appendPlainText(text)
        self.show_st_checks()

    def show_st_rotation(self) -> None:
        if self.st.rotation is None or self.st.stale:
            if not self.st.calculate():
                QMessageBox.warning(self, tr("Giro requerido"), tr(
                    "No se pudo calcular: {error}", error=self.st.error))
                return
        QMessageBox.information(self, tr("Giro requerido"), self._rotation_text() + "\n\n" + tr(
            "La curva momento-giro, que dice qué giro alcanza la conexión, se agrega con el "
            "modelo CalculiX."))

    # ------------------------------------------------------------------ report
    def _st_report_ready(self) -> bool:
        if not self.st.results or self.st.stale:
            if not self.st.calculate():
                QMessageBox.warning(self, tr("Reporte"), tr("No se pudo calcular: {error}",
                                                             error=self.st.error))
                return False
        return True

    def _st_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.st.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _st_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_st_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def generate_st_report(self) -> Path | None:
        if not self._st_report_ready():
            return None
        folder = self._st_report_dir()
        picture = self._st_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.st.help_dir()).glob("corte_simple_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.st.report_html(figure_base="", help_figures="esquemas", picture=picture)
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_st_report(self) -> None:
        path = self.generate_st_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_st_docx(self, path: str | None = None) -> Path | None:
        if not self._st_report_ready():
            return None
        folder = self._st_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._st_picture(folder)
        out = self.st.report_docx(Path(path), folder, picture=picture)
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_st_pdf(self, path: str | None = None) -> Path | None:
        if not self._st_report_ready():
            return None
        folder = self._st_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._st_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.st.report_html(figure_base=base, picture=picture)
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
    def _fill_st(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.st.index == index
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(conn['type'])}"])
        item.setIcon(0, type_icon(conn["type"]))
        item.setToolTip(0, stp.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + stp.summary(conn)])
        for name, _ in GEOMETRY_PAGES:
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("st_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("st_loads", index))
        results = self.st.results if current else []
        try:
            names = [c.name for c in stp.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = []
        names[:0] = [stp.GEOMETRY_COMBO, DETAIL_COMBO]
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.st.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("st_checks", index))
        item.setExpanded(current)

    def _st_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "st_page" else name
        if self.mode != MODE or self.st.index != index:
            self.set_mode(MODE, index)
        if kind == "st_page":
            self.st_ribbon.select("Geometría")
            self.show_st_page(name[1])
        elif kind == "st_loads":
            self.st_ribbon.select("Cargas")
        else:
            self.st_ribbon.select("Verificación")

