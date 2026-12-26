# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the bolted splice of single and double angles.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the truss support: its ribbon
(the same stages as the other connection types), the pages of data in the Properties
dock, the 3D view, the calculation behind "Resolver", the report and its branch of the
project tree. The window keeps one :class:`AngleSpliceEditor` in ``self.ang`` and edits
it while ``self.mode`` is ``angle_splice``. "Resolver" runs the analytic checks of
every combination and the bolt layout, then CalculiX (:mod:`openfemconex.angle_fem`) for
the combinations ticked in Cargas.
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

from openfemconex import angle_splice_project as asp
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

MODE = asp.TYPE
"""``MainWindow.mode`` while an angle splice is edited."""

GEOMETRY_PAGES = (("Angulares", "column"), ("Pernos", "anchor"), ("Ala vertical", "plate"),
                  ("Ala horizontal", "plate"), ("Empalme", "plate"))
HELP_TOPIC = "12"
ANG_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Modelo")
"""Results of the CalculiX model shown in the 3D view."""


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
            solve=self.solve_ang, stop=self.stop_ang, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_ang_report, open_report=self.open_ang_report,
            pdf=self.export_ang_pdf, docx=self.export_ang_docx,
            ficha=lambda: self.show_ang_page("Identificación"),
            settings_tip="Tamaño de malla, malla rápida, hilos de CalculiX y límite de "
                         "deformación plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulos D, H y J) y del "
                      "Manual (Partes 7 y 9) para todas las combinaciones y la disposición "
                      "de pernos, y resuelve con CalculiX las combinaciones marcadas en "
                      "Cargas (ángulos, placas o ángulos de empalme y pernos)",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.ang_ribbon, actions)
        buttons = add_analysis_tab(self.ang_ribbon, actions)
        self.ang_solve_button, self.ang_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.ang_fem_box = QComboBox()
        self.ang_fem_box.setMinimumWidth(170)
        self.ang_fem_box.textActivated.connect(self.show_ang_fem)
        g.add_widget("Combinación", self.ang_fem_box)
        self.ang_field_box = QComboBox()
        for name in ANG_FIELDS:
            self.ang_field_box.addItem(tr(name), name)
        self.ang_field_box.activated.connect(lambda _: self.show_ang_fem())
        g.add_widget("Resultado", self.ang_field_box)
        g.add_button("Curva N-δ", icon("view"), self.show_ang_curve,
                     "Curva fuerza-alargamiento del empalme (márquela en Identificación)")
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
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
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
        current = self.ang_fem_box.currentText()
        labels = [label for label, _ in self.ang.fem_sides()]
        self.ang_fem_box.clear()
        self.ang_fem_box.addItems(labels)
        if current in labels:
            self.ang_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_ang_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.ang.fem_sides())
        label = label or self.ang_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        self.ang_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "ang_fem"
        self.viewer.show_angle_splice_results(side.vtu, str(self.ang_field_box.currentData()),
                                              label)

    @staticmethod
    def _ang_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_ang(self) -> None:
        """Analytic checks of every combination and the bolt layout, then CalculiX for
        the combinations ticked in Cargas."""
        if getattr(self, "ang_worker", None) is not None:
            return
        if not self.ang.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
                                           error=self.ang.error))
            return
        n = len([r for r in self.ang.results if r.combo.name != DETAIL_COMBO])
        self.log.appendPlainText(tr("Empalme de angulares: {n} combinaciones calculadas.",
                                    n=n))
        bad = [c for c in self.ang.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición de pernos no cumple los mínimos de "
                                        "AISC 360-22 §J3.4/§J3.5: revise el bloque {block}.",
                                        block=DETAIL_COMBO))
        self.show_ang_checks()
        self._solve_ang_fem()

    def _solve_ang_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas and, when it is ticked, the
        force-elongation curve."""
        from openfemconex.gui.angle_splice_panel import AngleFemWorker
        from openfemconex.model import MeshSettings

        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.ang.combinations.selected())
        combos = [c for c in self.ang.combination_list() if c.name in chosen and c.any_load()]
        curve = self.ang.wants_curve()
        if not combos and not curve:
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = AngleFemWorker(self.ang.connection(), combos, self.ang.fem_dir(),
                                EDITIONS["current"], curve=curve, ccx=st.ccx, fast=st.fast,
                                threads=st.threads, parallel=st.parallel, settings=mesh,
                                strain_limit=st.strain_limit)
        worker.curve_done.connect(self._ang_curve_done)
        worker.curve_failed.connect(self._ang_curve_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._ang_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._ang_solve_finished)
        self.ang_worker = worker
        self._cancelled_run = False
        self.ang_solve_button.setEnabled(False)
        self.ang_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.ang.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        if curve:
            self.log.appendPlainText(tr("Además, la curva fuerza-alargamiento (un modelo "
                                        "más)."))
        self.solve_progress.start(len(combos) + int(curve), 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _ang_combo_done(self, name: str, sides: list) -> None:
        self.ang.attach_fem(name, sides)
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
                + tr(" en {s} s. Perno más cargado {f}; deformación plástica de los "
                     "ángulos {p} %.", s=f"{res.seconds:.0f}",
                     f=fmt(max(res.bolt_forces, default=0.0), Kind.FORCE, self.state.units),
                     p=f"{100 * res.member_peeq:.2f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _ang_curve_done(self, curve) -> None:
        from openfemconex.angle_fem import CURVE

        self.ang.set_curve(curve)
        text = tr("Curva fuerza-alargamiento: {n} puntos; N_u = {nu} ({limit}), "
                  "N_u / P_y = {r}; K_i = {k} / mm.", n=len(curve.points) - 1,
                  nu=fmt(curve.N_u, Kind.FORCE, self.state.units), limit=tr(curve.limit),
                  r=f"{curve.N_u / curve.Py:.2f}" if curve.Py > 0 else "—",
                  k=fmt(curve.K_i, Kind.FORCE, self.state.units))
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, CURVE)

    def _ang_curve_failed(self, msg: str) -> None:
        from openfemconex.angle_fem import CURVE

        text = tr("Curva fuerza-alargamiento: no se pudo resolver: {error}", error=msg)
        self._log_failure(text)
        self.solve_progress.combo_finished(text, CURVE)

    def show_ang_curve(self) -> None:
        """The force-elongation curve in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

        from openfemconex.angle_fem import curve_figure

        curve = self.ang.curve
        if curve is None:
            QMessageBox.information(self, tr("Curva fuerza-alargamiento"), tr(
                "La curva se calcula con CalculiX: márquela en Identificación y use "
                "Análisis › Resolver."))
            return
        folder = Path(self.ang.fem_dir())
        folder.mkdir(parents=True, exist_ok=True)
        path = curve_figure(curve, folder / "curva_fuerza_alargamiento.png", self.state.units)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curva fuerza-alargamiento"))
        layout = QVBoxLayout(dialog)
        picture = QLabel()
        picture.setPixmap(QPixmap(str(path)))
        layout.addWidget(picture)
        dialog.show()
        self._curve_dialog = dialog

    def stop_ang(self) -> None:
        if getattr(self, "ang_worker", None) is not None:
            self.ang_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _ang_solve_finished(self) -> None:
        self.ang_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.ang_solve_button.setEnabled(True)
        self.ang_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.ang.fem_sides():
            self.ang_ribbon.select("Análisis")
            self.show_ang_fem(self.ang.fem_sides()[0][0])
            self.show_ang_checks()

    # ------------------------------------------------------------------ report
    def _ang_report_ready(self) -> bool:
        if not self.ang.results or self.ang.stale:
            if not self.ang.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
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

    def _ang_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import angle_scene

        sides = [s for _, s in self.ang.fem_sides()]
        figures: dict = {}
        if self.ang.curve is not None:
            from openfemconex.angle_fem import curve_figure

            name = "curva_fuerza_alargamiento.png"
            curve_figure(self.ang.curve, folder / name, self.state.units)
            figures["curva"] = name
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return figures
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(angle_scene.render_figures(folder, sides, errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_ang_report(self) -> Path | None:
        if not self._ang_report_ready():
            return None
        folder = self._ang_report_dir()
        picture = self._ang_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.ang.help_dir()).glob("angulares_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.ang.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                    fem_figures=self._ang_fem_figures(folder))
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
        out = self.ang.report_docx(Path(path), folder, picture=picture,
                                   fem_figures=self._ang_fem_figures(folder))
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
        html = self.ang.report_html(figure_base=base, picture=picture,
                                    fem_figures=self._ang_fem_figures(folder))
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
                    f" · {tr(res.governs)}") + (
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
