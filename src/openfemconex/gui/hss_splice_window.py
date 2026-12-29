# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the splice of round, rectangular and square HSS.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the truss support: its ribbon
(the same stages as the other connection types), the pages of data in the Properties
dock, the 3D view, the calculation behind "Resolver", the report and its branch of the
project tree. The window keeps one :class:`HSSSpliceEditor` in ``self.hss`` and edits
it while ``self.mode`` is ``hss_splice``. "Resolver" runs the analytic checks of
every combination and the bolt layout, then CalculiX (:mod:`openfemconex.hss_fem`) for
the combinations ticked in Cargas (flanges and butt plate).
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

from openfemconex import hss_splice_project as hp
from openfemconex.checks import EDITIONS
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
from openfemconex.report import check_title
from openfemconex.runner import CcxError, find_ccx

MODE = hp.TYPE
"""``MainWindow.mode`` while an HSS splice is edited."""

GEOMETRY_PAGES = (("Tubos", "column"), ("Pernos", "anchor"), ("Bridas", "plate"),
                  ("Soldaduras", "plate"), ("Placa de tope", "plate"),
                  ("Placa pasante", "plate"), ("Cubreplacas", "plate"),
                  ("Atiezadores", "plate"),
                  ("Diseño sísmico", "check"))
HELP_TOPIC = "13"
HSS_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Modelo")
"""Results of the CalculiX model shown in the 3D view."""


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
            solve=self.solve_hss, stop=self.stop_hss, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_hss_report, open_report=self.open_hss_report,
            pdf=self.export_hss_pdf, docx=self.export_hss_docx,
            ficha=lambda: self.show_hss_page("Identificación"),
            settings_tip="Tamaño de malla, malla rápida, hilos de CalculiX y límite de "
                         "deformación plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulos D a K), del Manual "
                      "(Partes 7 y 9) y de la Guía de Diseño 24 para todas las combinaciones "
                      "y la disposición, y resuelve con CalculiX las combinaciones marcadas "
                      "en Cargas (bridas y placa de tope)",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.hss_ribbon, actions)
        buttons = add_analysis_tab(self.hss_ribbon, actions)
        self.hss_solve_button, self.hss_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.hss_fem_box = QComboBox()
        self.hss_fem_box.setMinimumWidth(170)
        self.hss_fem_box.textActivated.connect(self.show_hss_fem)
        g.add_widget("Combinación", self.hss_fem_box)
        self.hss_field_box = QComboBox()
        for name in HSS_FIELDS:
            self.hss_field_box.addItem(tr(name), name)
        self.hss_field_box.activated.connect(lambda _: self.show_hss_fem())
        g.add_widget("Resultado", self.hss_field_box)
        g.add_button("Curva M-θ", icon("view"), self.show_hss_curve,
                     "Curva momento-giro del empalme (vigas siempre; columnas si se marca "
                     "en Identificación)")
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
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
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
        current = self.hss_fem_box.currentText()
        labels = [label for label, _ in self.hss.fem_sides()]
        self.hss_fem_box.clear()
        self.hss_fem_box.addItems(labels)
        if current in labels:
            self.hss_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_hss_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.hss.fem_sides())
        label = label or self.hss_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        self.hss_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "hss_fem"
        self.viewer.show_hss_splice_results(side.vtu, str(self.hss_field_box.currentData()),
                                            label)

    @staticmethod
    def _hss_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_hss(self) -> None:
        """Analytic checks of every combination and the bolt layout, then CalculiX for
        the combinations ticked in Cargas."""
        if getattr(self, "hss_worker", None) is not None:
            return
        if not self.hss.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
                                           error=self.hss.error))
            return
        n = len([r for r in self.hss.results
                 if r.combo.name not in (DETAIL_COMBO, hp.SEISMIC_COMBO)])
        self.log.appendPlainText(tr("Empalme de HSS: {n} combinaciones calculadas.",
                                    n=n))
        bad = [c for c in self.hss.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición no cumple los mínimos de AISC "
                                        "360-22 (pernos o soldaduras): revise el bloque "
                                        "{block}.", block=DETAIL_COMBO))
        self.show_hss_checks()
        self._solve_hss_fem()

    def _solve_hss_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas (flanges and butt plate) and the
        moment-rotation curve (beams always, columns when it is ticked)."""
        from openfemconex import hss_fem
        from openfemconex.gui.hss_splice_panel import HSSFemWorker
        from openfemconex.model import MeshSettings

        if hp.kind_of(self.hss.data).removeprefix("splice_hss_") \
                not in hss_fem.FEM_CONFIGURATIONS:
            self.log.appendPlainText(tr("Esta configuración se verifica solo con el diseño "
                                        "analítico (sin modelo CalculiX)."))
            return
        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.hss.combinations.selected())
        combos = [c for c in self.hss.combination_list() if c.name in chosen and c.any_load()]
        curve = self.hss.wants_curve()
        if not combos and not curve:
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = HSSFemWorker(self.hss.connection(), combos, self.hss.fem_dir(),
                              EDITIONS["current"], curve=curve, ccx=st.ccx, fast=st.fast,
                              threads=st.threads, parallel=st.parallel, settings=mesh,
                              strain_limit=st.strain_limit)
        worker.curve_done.connect(self._hss_curve_done)
        worker.curve_failed.connect(self._hss_curve_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._hss_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._hss_solve_finished)
        self.hss_worker = worker
        self._cancelled_run = False
        self.hss_solve_button.setEnabled(False)
        self.hss_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.hss.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        if curve:
            self.log.appendPlainText(tr("Además, la curva momento-giro (un modelo más)."))
        self.solve_progress.start(len(combos) + int(curve), 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _hss_combo_done(self, name: str, sides: list) -> None:
        self.hss.attach_fem(name, sides)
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
                + tr(" en {s} s. Perno más traccionado {f}; deformación plástica de los "
                     "tubos {p} %.", s=f"{res.seconds:.0f}",
                     f=fmt(max(res.bolt_tension, default=0.0), Kind.FORCE, self.state.units),
                     p=f"{100 * res.peeq['tubes']:.2f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _hss_curve_done(self, curve) -> None:
        from openfemconex.hss_fem import CURVE

        self.hss.set_curve(curve)
        text = tr("Curva momento-giro: {n} puntos; M_u = {mu} ({limit}), M_u / M_p = {r}; "
                  "K_i = {k} / rad.", n=len(curve.points) - 1,
                  mu=fmt(curve.M_u, Kind.MOMENT, self.state.units), limit=tr(curve.limit),
                  r=f"{curve.M_u / curve.Mp:.2f}" if curve.Mp > 0 else "—",
                  k=fmt(curve.K_i, Kind.MOMENT, self.state.units))
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, CURVE)

    def _hss_curve_failed(self, msg: str) -> None:
        from openfemconex.hss_fem import CURVE

        text = tr("Curva momento-giro: no se pudo resolver: {error}", error=msg)
        self._log_failure(text)
        self.solve_progress.combo_finished(text, CURVE)

    def show_hss_curve(self) -> None:
        """The moment-rotation curve in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

        from openfemconex.hss_fem import curve_figure

        curve = self.hss.curve
        if curve is None:
            QMessageBox.information(self, tr("Curva momento-giro"), tr(
                "La curva se calcula con CalculiX al resolver: las vigas siempre la tienen; "
                "en una columna, márquela en Identificación."))
            return
        folder = Path(self.hss.fem_dir())
        folder.mkdir(parents=True, exist_ok=True)
        path = curve_figure(curve, folder / "curva_momento_giro.png", self.state.units)
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curva momento-giro"))
        layout = QVBoxLayout(dialog)
        picture = QLabel()
        picture.setPixmap(QPixmap(str(path)))
        layout.addWidget(picture)
        dialog.show()
        self._curve_dialog = dialog

    def stop_hss(self) -> None:
        if getattr(self, "hss_worker", None) is not None:
            self.hss_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _hss_solve_finished(self) -> None:
        self.hss_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.hss_solve_button.setEnabled(True)
        self.hss_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.hss.fem_sides():
            self.hss_ribbon.select("Análisis")
            self.show_hss_fem(self.hss.fem_sides()[0][0])
            self.show_hss_checks()

    # ------------------------------------------------------------------ report
    def _hss_report_ready(self) -> bool:
        if not self.hss.results or self.hss.stale:
            if not self.hss.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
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

    def _hss_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import hss_scene

        figures: dict = {}
        if self.hss.curve is not None:
            from openfemconex.hss_fem import curve_figure

            name = "curva_momento_giro.png"
            curve_figure(self.hss.curve, folder / name, self.state.units)
            figures["curva"] = name
        sides = [s for _, s in self.hss.fem_sides()]
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return figures
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(hss_scene.render_figures(folder, sides, errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_hss_report(self) -> Path | None:
        if not self._hss_report_ready():
            return None
        folder = self._hss_report_dir()
        picture = self._hss_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.hss.help_dir()).glob("hss_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.hss.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                    fem_figures=self._hss_fem_figures(folder))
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
        out = self.hss.report_docx(Path(path), folder, picture=picture,
                                   fem_figures=self._hss_fem_figures(folder))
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
        html = self.hss.report_html(figure_base=base, picture=picture,
                                    fem_figures=self._hss_fem_figures(folder))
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
            names = [DETAIL_COMBO] + [c.name for c in
                                      hp.all_combinations(conn, self.state.units)]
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
