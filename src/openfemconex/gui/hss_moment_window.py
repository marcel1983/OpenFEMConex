# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the moment connections to HSS columns.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the other connections: its
ribbon (the same stages), the pages of data in the Properties dock, the 3D view, the
calculation behind "Resolver", the report and its branch of the project tree. The window
keeps one :class:`HSSMomentEditor` in ``self.mh`` and edits it while ``self.mode`` is
``hss_moment``. "Resolver" runs the analytic checks of every combination, then CalculiX
(:mod:`openfemconex.hc_fem`) for the combinations ticked in Cargas and the moment-rotation
curve. An ordinary moment frame (AISC 341-22) adds its own block of checks.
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

from openfemconex import end_plate_fem
from openfemconex import hss_moment_project as mh
from openfemconex.checks import EDITIONS
from openfemconex.gui.connection_picker import type_icon, type_title
from openfemconex.gui.help import about, find_section
from openfemconex.gui.hss_moment_panel import (
    BEAM,
    BOLTS,
    COLUMN,
    FLANGES,
    PLATES,
    SEISMIC,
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
from openfemconex.report import check_title
from openfemconex.runner import CcxError, find_ccx

MODE = mh.TYPE
"""``MainWindow.mode`` while one of these connections is edited."""

GEOMETRY_PAGES = ((BEAM, "column"), (COLUMN, "column"), (WEB, "plate"), (FLANGES, "weld"),
                  (PLATES, "plate"), (TEE, "plate"), (BOLTS, "anchor"), (SEISMIC, "check"))
HELP_TOPIC = "23"
MH_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Modelo")
"""Results of the CalculiX model shown in the 3D view."""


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
            solve=self.solve_mh, stop=self.stop_mh, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_mh_report, open_report=self.open_mh_report,
            pdf=self.export_mh_pdf, docx=self.export_mh_docx,
            ficha=lambda: self.show_mh_page("Identificación"),
            settings_tip="Tamaño de malla, hilos de CalculiX y límite de deformación "
                         "plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22, del Manual y de la Guía de "
                      "Diseño 24, y los límites de aplicación, para todas las combinaciones. "
                      "Resuelve además con CalculiX las combinaciones marcadas en Cargas y la "
                      "curva momento-giro",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.mh_ribbon, actions)
        buttons = add_analysis_tab(self.mh_ribbon, actions)
        self.mh_solve_button, self.mh_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.mh_fem_box = QComboBox()
        self.mh_fem_box.setMinimumWidth(170)
        self.mh_fem_box.textActivated.connect(self.show_mh_fem)
        g.add_widget("Combinación", self.mh_fem_box)
        self.mh_field_box = QComboBox()
        for name in MH_FIELDS:
            self.mh_field_box.addItem(tr(name), name)
        self.mh_field_box.activated.connect(lambda _: self.show_mh_fem())
        g.add_widget("Resultado", self.mh_field_box)
        g.add_button("Curva M-θ", icon("view"), self.show_mh_curve,
                     "Curva momento-rotación de la conexión y su clasificación (FR, PR o simple)")
        tab = self.mh_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_mh_checks)
        add_report_tab(self.mh_ribbon, actions)
        tab = self.mh_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Columna HSS", icon("help"),
                     lambda: self.show_help(self._mh_topic()),
                     "Los cinco detalles, camino de las fuerzas, verificaciones y límites "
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
        current = self.mh_fem_box.currentText()
        labels = [label for label, _ in self.mh.fem_sides()]
        self.mh_fem_box.clear()
        self.mh_fem_box.addItems(labels)
        if current in labels:
            self.mh_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_mh_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        label = label or self.mh_fem_box.currentText()
        side = dict(self.mh.fem_sides()).get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        self.mh_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "mh_fem"
        self.viewer.show_hss_moment_results(side.vtu, str(self.mh_field_box.currentData()), label)

    @staticmethod
    def _mh_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_mh(self) -> None:
        """Analytic checks of every combination, then CalculiX for the combinations ticked in
        Cargas and the curve."""
        if getattr(self, "mh_worker", None) is not None:
            return
        if not self.mh.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
                                           error=self.mh.error))
            return
        self.log.appendPlainText(tr("Momento a columna HSS: {n} combinaciones calculadas.",
                                    n=len(self.mh.moment_results().combos)))
        for text in mh.warnings(self.mh.connection(), self.mh.data):
            self.log.appendPlainText(tr(text))
        if any(c.status.value == "ng" for c in self.mh.moment_results().limits):
            self.log.appendPlainText(tr("La conexión está fuera de los límites de aplicación "
                                        "o de las medidas mínimas: no cumple."))
        self.show_mh_checks()
        self._solve_mh_fem()

    def _solve_mh_fem(self) -> None:
        from openfemconex.gui.hss_moment_panel import HCFemWorker
        from openfemconex.hc_mesh import has_fem
        from openfemconex.model import MeshSettings

        conn = self.mh.connection()
        if not has_fem(conn):
            self.log.appendPlainText(tr("Con estas medidas las piezas no llegan a unirse y no hay "
                                        "modelo CalculiX: el veredicto es solo analítico."))
            return
        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.mh.combinations.selected())
        every = self.mh.combination_list()
        combos = [c for c in every if c.name in chosen and c.any_load()]
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = HCFemWorker(conn, combos, self.mh.fem_dir(), EDITIONS["current"],
                             layout=self.mh.layout(),
                             span=mh.span_of(self.mh.data, self.state.units), all_combos=every,
                             ccx=st.ccx, fast=st.fast, threads=st.threads, parallel=st.parallel,
                             settings=mesh, strain_limit=st.strain_limit)
        worker.curve_done.connect(self._mh_curve_done)
        worker.curve_failed.connect(self._mh_curve_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._mh_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._mh_solve_finished)
        self.mh_worker = worker
        self._cancelled_run = False
        self.mh_solve_button.setEnabled(False)
        self.mh_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.mh.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        self.log.appendPlainText(tr("Además, la curva momento-rotación (un modelo más)."))
        self.solve_progress.start(len(combos) + 1, 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _mh_combo_done(self, name: str, sides: list) -> None:
        self.mh.attach_fem(name, sides)
        checks = [c for s in sides for c in s.checks if c.applicable]
        worst = max(checks, key=lambda r: r.ratio, default=None)
        if not sides:
            summary = f"{name}: " + tr("sin carga")
        else:
            res = sides[0].results
            summary = (
                f"{name}: " + (tr("convergió") if res.converged else
                               tr("NO convergió ({pct} % de la carga)",
                                  pct=f"{100 * res.fraction:.0f}"))
                + tr(" en {s} s. Desplazamiento de la cara {f}; deformación plástica de la "
                     "columna {p} %.", s=f"{res.seconds:.0f}",
                     f=fmt(max(abs(v) for v in res.indentation), Kind.LENGTH, self.state.units),
                     p=f"{100 * res.peeq.get('column', 0.0):.2f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _mh_curve_done(self, curve) -> None:
        self.mh.set_curve(curve)
        name = {"FR": tr("totalmente restringida (FR)"),
                "PR": tr("parcialmente restringida (PR)"),
                "simple": tr("simple")}[curve.classification]
        text = tr("Curva momento-rotación: {n} puntos hasta {m}; K_s·L/EI = {r}: {name}.",
                  n=len(curve.points) - 1, m=fmt(curve.M_max, Kind.MOMENT, self.state.units),
                  r=f"{curve.stiffness_ratio:.1f}", name=name)
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, end_plate_fem.CURVE)

    def _mh_curve_failed(self, msg: str) -> None:
        text = tr("Curva momento-rotación: no se pudo resolver: {error}", error=msg)
        self._log_failure(text)
        self.solve_progress.combo_finished(text, end_plate_fem.CURVE)

    def _mh_curve_figure(self, folder: Path) -> str:
        """PNG of the curve in ``folder``; empty without a curve."""
        if self.mh.curve is None:
            return ""
        folder.mkdir(parents=True, exist_ok=True)
        name = "curva_momento_rotacion.png"
        end_plate_fem.curve_figure(self.mh.curve, folder / name, self.state.units)
        return name

    def show_mh_curve(self) -> None:
        """The moment-rotation curve in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

        folder = Path(self.mh.fem_dir())
        name = self._mh_curve_figure(folder)
        if not name:
            QMessageBox.information(self, tr("Curva momento-rotación"), tr(
                "La curva se calcula con CalculiX: use Análisis › Resolver."))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curva momento-rotación"))
        layout = QVBoxLayout(dialog)
        picture = QLabel()
        picture.setPixmap(QPixmap(str(folder / name)))
        layout.addWidget(picture)
        dialog.show()
        self._curve_dialog = dialog

    def stop_mh(self) -> None:
        if getattr(self, "mh_worker", None) is not None:
            self.mh_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _mh_solve_finished(self) -> None:
        self.mh_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.mh_solve_button.setEnabled(True)
        self.mh_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.mh.fem_sides():
            self.mh_ribbon.select("Análisis")
            self.show_mh_fem(self.mh.fem_sides()[0][0])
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

    def _mh_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models and of the curve rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import hss_moment_scene

        figures: dict = {}
        if name := self._mh_curve_figure(folder):
            figures["curva"] = name
        sides = [s for _, s in self.mh.fem_sides()]
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return figures
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(hss_moment_scene.render_figures(folder, sides, errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_mh_report(self) -> Path | None:
        if not self._mh_report_ready():
            return None
        folder = self._mh_report_dir()
        picture = self._mh_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.mh.help_dir()).glob("mh_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.mh.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=self._mh_fem_figures(folder))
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
        out = self.mh.report_docx(Path(path), folder, picture=picture,
                                  fem_figures=self._mh_fem_figures(folder))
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
        html = self.mh.report_html(figure_base=base, picture=picture,
                                   fem_figures=self._mh_fem_figures(folder))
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
        if (conn.get("seismic") or {}).get("system") == "omf":
            names += [r.combo.name for r in results if mh.is_seismic(r.combo.name)]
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
