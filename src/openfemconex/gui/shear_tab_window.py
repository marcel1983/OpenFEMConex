# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the single-plate shear connection.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the end plate: its ribbon
(the same stages as the other connection types), the pages of data in the
Properties dock, the 3D view, the calculation behind "Resolver", the report and its
branch of the project tree. The window keeps one :class:`ShearTabEditor` in
``self.st`` and edits it while ``self.mode`` is ``shear_tab``. "Resolver" runs the
analytic checks, gives the required rotation and solves with CalculiX the
combinations ticked in Cargas (:mod:`openfemconex.shear_tab_fem`).
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from openconex.report.builder import fmt
from openconex.units import Kind
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPageLayout, QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QTreeWidgetItem

from openfemconex import shear_tab_fem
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
from openfemconex.report import check_title
from openfemconex.runner import CcxError, find_ccx

MODE = stp.TYPE
"""``MainWindow.mode`` while a shear connection is edited."""

ST_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Modelo")
"""Results of the CalculiX model shown in the 3D view."""

GEOMETRY_PAGES = (("Configuración y perfiles", "column"), ("Placa", "plate"),
                  ("Ángulos", "plate"), ("Placas dobladas", "plate"), ("Asiento", "plate"),
                  ("Asiento rigidizado", "plate"), ("Asiento rigidizado apernado", "plate"),
                  ("Ángulo superior", "plate"), ("Pernos", "anchor"),
                  ("Extremo de la viga", "column"), ("Destaje", "plate"), ("Giro", "view"))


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
            solve=self.solve_st, stop=self.stop_st, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_st_report, open_report=self.open_st_report,
            pdf=self.export_st_pdf, docx=self.export_st_docx,
            ficha=lambda: self.show_st_page("Identificación"),
            settings_tip="Tamaño de malla, malla rápida, hilos de CalculiX y límite de "
                         "deformación plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 y del Manual (Partes 7, 9, "
                      "10 y 12) para todas las combinaciones, la geometría, la disposición "
                      "de pernos y el giro requerido, y resuelve con CalculiX las "
                      "combinaciones marcadas en Cargas: placa, alma de la viga y pernos",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.st_ribbon, actions)
        buttons = add_analysis_tab(self.st_ribbon, actions)
        self.st_solve_button, self.st_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.st_fem_box = QComboBox()
        self.st_fem_box.setMinimumWidth(170)
        self.st_fem_box.textActivated.connect(self.show_st_fem)
        g.add_widget("Combinación", self.st_fem_box)
        self.st_field_box = QComboBox()
        for name in ST_FIELDS:
            self.st_field_box.addItem(tr(name), name)
        self.st_field_box.activated.connect(lambda _: self.show_st_fem())
        g.add_widget("Resultado", self.st_field_box)
        g.add_button("Curva M-θ", icon("view"), self.show_st_curve,
                     "Curva momento-giro de la conexión: giro disponible contra el requerido "
                     "y rigidez (simple, PR o FR)")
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
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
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
                first = {"double_angle": "Ángulos", "single_angle": "Ángulos", "seated": "Asiento",
                         "stiffened_seat": "Asiento rigidizado",
                         "bolted_stiffened_seat": "Asiento rigidizado apernado",
                         "bent_plate": "Placas dobladas"}
                page = first.get(self.st.data.get("configuration") or "", "Placa")
                self.properties.setCurrentWidget(self.st.pages[page])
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
        current = self.st_fem_box.currentText()
        labels = [label for label, _ in self.st.fem_sides()]
        self.st_fem_box.clear()
        self.st_fem_box.addItems(labels)
        if current in labels:
            self.st_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_st_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.st.fem_sides())
        label = label or self.st_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        try:
            st = self.st.connection()
        except Exception:
            return
        self.st_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "st_fem"
        self.viewer.show_shear_tab_results(side.vtu, st, str(self.st_field_box.currentData()),
                                           label)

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
        required rotation, then CalculiX for the combinations checked in Cargas."""
        if getattr(self, "st_worker", None) is not None:
            return
        if not self.st.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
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
        if self.st.blocked:
            return
        self._solve_st_fem()

    def _solve_st_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas and, always, the
        moment-rotation curve."""
        from openfemconex.checks import EDITIONS
        from openfemconex.gui.shear_tab_panel import ShearTabFemWorker
        from openfemconex.model import MeshSettings

        conf = self.st.data.get("configuration")
        if not stp.fem_available(conf, self.st.data.get("support_kind")):
            what = tr(stp.CONFIGURATIONS.get(conf or "conventional", ""))
            if self.st.data.get("support_kind") in stp.NO_FEM_SUPPORTS:
                what += " " + tr("en columna HSS")
            self.log.appendPlainText(tr(
                "{c}: verificaciones analíticas listas; su modelo CalculiX llega en una fase "
                "posterior.", c=what))
            return
        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.st.combinations.selected())
        every = self.st.combination_list()
        combos = [c for c in every if c.name in chosen and (c.V or c.P)]
        if not any(c.V for c in every) or self.st.rotation is None:
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = ShearTabFemWorker(self.st.connection(), combos, self.st.fem_dir(),
                                   EDITIONS["current"], all_combos=every,
                                   required=self.st.rotation.required, ccx=st.ccx,
                                   fast=st.fast, threads=st.threads, parallel=st.parallel,
                                   settings=mesh, strain_limit=st.strain_limit)
        worker.curve_done.connect(self._st_curve_done)
        worker.curve_failed.connect(self._st_curve_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._st_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._st_solve_finished)
        self.st_worker = worker
        self._cancelled_run = False
        self.st_solve_button.setEnabled(False)
        self.st_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.st.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        self.log.appendPlainText(tr("Además, la curva momento-giro (un modelo más)."))
        self.solve_progress.start(len(combos) + 1, 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _st_combo_done(self, name: str, sides: list) -> None:
        self.st.attach_fem(name, sides)
        units = self.state.units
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
                + tr(" en {s} s. Momento en la soldadura {m}, giro {r} rad.",
                     s=f"{res.seconds:.0f}", m=fmt(res.M, Kind.MOMENT, units),
                     r=f"{res.rotation:.4f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _st_curve_done(self, curve) -> None:
        self.st.set_curve(curve)
        name = {"FR": tr("totalmente restringida (FR)"),
                "PR": tr("parcialmente restringida (PR)"),
                "simple": tr("simple")}[curve.classification]
        text = tr("Curva momento-giro: giro disponible {t} rad ({limit}), requerido {r} rad; "
                  "K_s·L/EI = {k}: {name}.", t=f"{curve.theta_available:.4f}",
                  limit=tr(curve.limit), r=f"{curve.required:.4f}",
                  k=f"{curve.stiffness_ratio:.2f}", name=name)
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, shear_tab_fem.CURVE)

    def _st_curve_failed(self, msg: str) -> None:
        text = tr("Curva momento-giro: no se pudo resolver: {error}", error=msg)
        self._log_failure(text)
        self.solve_progress.combo_finished(text, shear_tab_fem.CURVE)

    def show_st_curve(self) -> None:
        """The moment-rotation curve in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

        from openfemconex.shear_tab_fem import curve_figure

        curve = self.st.curve
        if curve is None:
            QMessageBox.information(self, tr("Curva momento-giro"), tr(
                "La curva se calcula con CalculiX: use Análisis › Resolver."))
            return
        path = curve_figure(curve, self.st.fem_dir() / "curva_momento_giro.png",
                            self.state.units)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curva momento-giro"))
        layout = QVBoxLayout(dialog)
        picture = QLabel()
        picture.setPixmap(QPixmap(str(path)))
        layout.addWidget(picture)
        dialog.show()
        self._curve_dialog = dialog

    def stop_st(self) -> None:
        if getattr(self, "st_worker", None) is not None:
            self.st_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _st_solve_finished(self) -> None:
        self.st_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.st_solve_button.setEnabled(True)
        self.st_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.st.fem_sides():
            self.st_ribbon.select("Análisis")
            self.show_st_fem(self.st.fem_sides()[0][0])
            self.show_st_checks()

    def show_st_rotation(self) -> None:
        if self.st.rotation is None or self.st.stale:
            if not self.st.calculate():
                QMessageBox.warning(self, tr("Giro requerido"), tr(
                    "No se pudo calcular: {error}", error=self.st.error))
                return
        text = self._rotation_text()
        curve = self.st.curve
        if curve is not None:
            text += "\n\n" + tr("Giro disponible {t} rad ({limit}).",
                                 t=f"{curve.theta_available:.4f}", limit=tr(curve.limit))
        else:
            text += "\n\n" + tr("El giro disponible sale de la curva momento-giro, que se "
                                 "calcula con CalculiX: use Análisis › Resolver.")
        QMessageBox.information(self, tr("Giro requerido"), text)

    # ------------------------------------------------------------------ report
    def _st_report_ready(self) -> bool:
        if not self.st.results or self.st.stale:
            if not self.st.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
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

    def _st_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models (model, mesh, stresses, strains and
        displacements) rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import st_scene

        figures: dict = {}
        if self.st.curve is not None:  # a matplotlib picture: no OpenGL needed
            from openfemconex.shear_tab_fem import curve_figure

            curve_figure(self.st.curve, folder / "curva_momento_giro.png", self.state.units)
            figures["curva"] = "curva_momento_giro.png"
        sides = [s for _, s in self.st.fem_sides()]
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return figures
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(st_scene.render_figures(folder, sides, self.st.connection(),
                                               errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_st_report(self) -> Path | None:
        if not self._st_report_ready():
            return None
        folder = self._st_report_dir()
        picture = self._st_picture(folder)
        figures = self._st_fem_figures(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.st.help_dir()).glob("corte_simple_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.st.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=figures)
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
        out = self.st.report_docx(Path(path), folder, picture=picture,
                                  fem_figures=self._st_fem_figures(folder))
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
        html = self.st.report_html(figure_base=base, picture=picture,
                                   fem_figures=self._st_fem_figures(folder))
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
                    f" · {tr(res.governs)}") + (
                    tr(" (desactualizado)") if self.st.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("st_checks", index))
        if current and self.st.fem_sides():
            fem = QTreeWidgetItem(item, [tr("Modelo CalculiX")])
            for label, side in self.st.fem_sides():
                r = side.results
                child = QTreeWidgetItem(fem, [tr("{combo}: giro {r} rad", combo=side.combo,
                                                 r=f"{r.rotation:.4f}")])
                child.setData(0, Qt.ItemDataRole.UserRole, ("st_fem", (index, label)))
        item.setExpanded(current)

    def _st_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind in ("st_page", "st_fem") else name
        if self.mode != MODE or self.st.index != index:
            self.set_mode(MODE, index)
        if kind == "st_page":
            self.st_ribbon.select("Geometría")
            self.show_st_page(name[1])
        elif kind == "st_fem":
            self.st_ribbon.select("Análisis")
            self.show_st_fem(name[1])
        elif kind == "st_loads":
            self.st_ribbon.select("Cargas")
        else:
            self.st_ribbon.select("Verificación")

