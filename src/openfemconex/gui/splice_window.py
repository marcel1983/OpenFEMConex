# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the beam and column splices.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the end plate and the
simple shear connection: its ribbon (the same stages as the other connection
types), the pages of data in the Properties dock, the 3D view, the calculation
behind "Resolver", the report and its branch of the project tree. The window keeps
one :class:`SpliceEditor` in ``self.sp`` and edits it while ``self.mode`` is
``splice``. "Resolver" runs the analytic checks of every combination and the bolt
layout, then CalculiX (:mod:`openfemconex.splice_fem`) for the combinations ticked in
Cargas of the bolted splices; the welded ones get their model in a later phase.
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
from openfemconex.checks import EDITIONS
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
from openfemconex.report import check_title
from openfemconex.runner import CcxError, find_ccx

MODE = spp.TYPE
"""``MainWindow.mode`` while a splice is edited."""

SP_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Modelo")
"""Results of the CalculiX model shown in the 3D view."""
FEM_CONFIGURATIONS = ("bolted",)
"""Configurations with a CalculiX model (the welded ones come in a later phase)."""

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
            solve=self.solve_sp, stop=self.stop_sp, progress=self.show_progress,
            generate=self.generate_sp_report, open_report=self.open_sp_report,
            pdf=self.export_sp_pdf, docx=self.export_sp_docx,
            ficha=lambda: self.show_sp_page("Identificación"),
            settings_tip="Tamaño de malla, malla rápida, hilos de CalculiX y límite de "
                         "deformación plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 y del Manual (Partes 7, 11 "
                      "y 14) para todas las combinaciones y la disposición de pernos, y "
                      "resuelve con CalculiX las combinaciones marcadas en Cargas "
                      "(empalmes pernados): miembros, cubreplacas y pernos",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.sp_ribbon, actions)
        buttons = add_analysis_tab(self.sp_ribbon, actions)
        self.sp_solve_button, self.sp_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.sp_fem_box = QComboBox()
        self.sp_fem_box.setMinimumWidth(170)
        self.sp_fem_box.textActivated.connect(self.show_sp_fem)
        g.add_widget("Combinación", self.sp_fem_box)
        self.sp_field_box = QComboBox()
        for name in SP_FIELDS:
            self.sp_field_box.addItem(tr(name), name)
        self.sp_field_box.activated.connect(lambda _: self.show_sp_fem())
        g.add_widget("Resultado", self.sp_field_box)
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
        current = self.sp_fem_box.currentText()
        labels = [label for label, _ in self.sp.fem_sides()]
        self.sp_fem_box.clear()
        self.sp_fem_box.addItems(labels)
        if current in labels:
            self.sp_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_sp_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.sp.fem_sides())
        label = label or self.sp_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        try:
            splice = self.sp.connection()
        except Exception:
            return
        self.sp_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "sp_fem"
        self.viewer.show_splice_results(side.vtu, splice, str(self.sp_field_box.currentData()),
                                        label)

    @staticmethod
    def _sp_topic() -> int:
        return find_section("10")[0]

    # ------------------------------------------------------------------ calculation
    def solve_sp(self) -> None:
        """Analytic checks of every combination and the bolt layout, then CalculiX for
        the combinations ticked in Cargas."""
        if getattr(self, "sp_worker", None) is not None:
            return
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
        self.show_sp_checks()
        self._solve_sp_fem()

    def _solve_sp_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas (bolted splices)."""
        from openfemconex import splice_fem
        from openfemconex.gui.through_bolt_panel import FemWorker
        from openfemconex.model import MeshSettings

        conf = self.sp.data.get("configuration") or "bolted"
        if conf not in FEM_CONFIGURATIONS:
            self.log.appendPlainText(tr(
                "{c}: verificaciones analíticas listas; su modelo CalculiX llega en una fase "
                "posterior.", c=tr(spp.CONFIGURATIONS[conf])))
            return
        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            QMessageBox.warning(self, "CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.sp.combinations.selected())
        combos = [c for c in self.sp.combination_list() if c.name in chosen
                  and any((c.V, c.M, c.P, c.Vw, c.Mw))]
        if not combos:
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = FemWorker(self.sp.connection(), combos, self.sp.fem_dir(),
                           EDITIONS["current"], ccx=st.ccx, fast=st.fast, threads=st.threads,
                           parallel=st.parallel, settings=mesh,
                           strain_limit=st.strain_limit,
                           solver=splice_fem.solve_combination)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._sp_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._sp_solve_finished)
        self.sp_worker = worker
        self._cancelled_run = False
        self.sp_solve_button.setEnabled(False)
        self.sp_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.sp.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        self.solve_progress.start(len(combos), 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _sp_combo_done(self, name: str, sides: list) -> None:
        self.sp.attach_fem(name, sides)
        res = sides[0].results if sides else None
        checks = [c for s in sides for c in s.checks if c.applicable]
        worst = max(checks, key=lambda r: r.ratio, default=None)
        if res is None:
            summary = f"{name}: " + tr("sin carga")
        else:
            summary = (
                f"{name}: " + (tr("convergió") if res.converged else
                               tr("NO convergió ({pct} % de la carga)",
                                  pct=f"{100 * res.fraction:.0f}"))
                + tr(" en {s} s. Perno más deformado {d} mm, giro {r} rad.",
                     s=f"{res.seconds:.0f}",
                     d=f"{max(res.bolt_deformations, default=0.0):.3f}",
                     r=f"{res.rotation:.5f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def stop_sp(self) -> None:
        if getattr(self, "sp_worker", None) is not None:
            self.sp_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _sp_solve_finished(self) -> None:
        self.sp_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.sp_solve_button.setEnabled(True)
        self.sp_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.sp.fem_sides():
            self.sp_ribbon.select("Análisis")
            self.show_sp_fem(self.sp.fem_sides()[0][0])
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

    def _sp_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models (model, mesh, stresses, strains and
        displacements) rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import sp_scene

        sides = [s for _, s in self.sp.fem_sides()]
        if not sides:
            return {}
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return {}
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures = sp_scene.render_figures(folder, sides, self.sp.connection(), errors=errors)
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_sp_report(self) -> Path | None:
        if not self._sp_report_ready():
            return None
        folder = self._sp_report_dir()
        picture = self._sp_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.sp.help_dir()).glob("empalme_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.sp.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=self._sp_fem_figures(folder))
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
        out = self.sp.report_docx(Path(path), folder, picture=picture,
                                  fem_figures=self._sp_fem_figures(folder))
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
        html = self.sp.report_html(figure_base=base, picture=picture,
                                   fem_figures=self._sp_fem_figures(folder))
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
