# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the chevron braces.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the other connections: its
ribbon (the same stages), the pages of data in the Properties dock, the 3D view, the
calculation behind "Resolver", the report and its branch of the project tree. The window
keeps one :class:`ChevronEditor` in ``self.ch`` and edits it while ``self.mode`` is
``chevron``. "Resolver" runs the analytic checks of every combination and the layout, then
CalculiX (:mod:`openfemconex.ch_fem`) for the combinations ticked in Cargas and the curves
of the braces (:mod:`openfemconex.ch_curves`).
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

from openfemconex import chevron_project as cp
from openfemconex import chevron_seismic as cs
from openfemconex.checks import EDITIONS
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.chevron_panel import pages_used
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

MODE = cp.TYPE
"""``MainWindow.mode`` while the braces of a joint are edited."""

GEOMETRY_PAGES = (("Perfiles", "column"), ("Viga como miembro", "column"),
                  ("Arriostre inferior derecho", "brace"),
                  ("Piezas del W inferior derecho", "plate"),
                  ("Arriostre inferior izquierdo", "brace"),
                  ("Piezas del W inferior izquierdo", "plate"), ("Cartela inferior", "plate"),
                  ("Arriostre superior derecho", "brace"),
                  ("Piezas del W superior derecho", "plate"),
                  ("Arriostre superior izquierdo", "brace"),
                  ("Piezas del W superior izquierdo", "plate"), ("Cartela superior", "plate"),
                  ("Cartela a la viga", "anchor"), ("Atiezadores", "plate"),
                  ("Sismo", "brace"))
HELP_TOPIC = "17"
CH_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Presión de contacto",
             "Modelo")


class ChevronWindow:
    """Ribbon, pages, view, calculation, report and tree of the chevron braces."""

    # ------------------------------------------------------------------ construction
    def _build_ch_ribbon(self) -> None:
        self.ch_ribbon = Ribbon()
        self.ribbons.addWidget(self.ch_ribbon)
        tab = self.ch_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.ch_units_box = QComboBox()
        self.ch_units_box.addItems(unit_presets())
        self.ch_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.ch_units_box)

        tab = self.ch_ribbon.add_tab("Geometría")
        g = tab("Componentes")
        for name, pic in GEOMETRY_PAGES:
            g.add_button(name, icon(pic), lambda n=name: self.show_ch_page(n))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_ch_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.ch.combinations),
                           self.ch.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.ch.combinations),
                                  self.ch.combinations.combos.setFocus()),
            edit_combinations=lambda: self.ch.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_ch, stop=self.stop_ch, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_ch_report, open_report=self.open_ch_report,
            pdf=self.export_ch_pdf, docx=self.export_ch_docx,
            ficha=lambda: self.show_ch_page("Identificación"),
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulos D, E y J), del "
                      "Manual (Partes 7, 9, 10 y 13) y de la Guía de Diseño 29 para todas las "
                      "combinaciones y la disposición, y resuelve con CalculiX las "
                      "combinaciones marcadas en Cargas y las curvas",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.ch_ribbon, actions)
        buttons = add_analysis_tab(self.ch_ribbon, actions)
        self.ch_solve_button, self.ch_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.ch_fem_box = QComboBox()
        self.ch_fem_box.setMinimumWidth(170)
        self.ch_fem_box.textActivated.connect(self.show_ch_fem)
        g.add_widget("Combinación", self.ch_fem_box)
        self.ch_field_box = QComboBox()
        for name in CH_FIELDS:
            self.ch_field_box.addItem(tr(name), name)
        self.ch_field_box.activated.connect(lambda _: self.show_ch_fem())
        g.add_widget("Resultado", self.ch_field_box)
        g.add_button("Curvas", icon("view"), self.show_ch_curves,
                     "Curvas fuerza-desplazamiento de los arriostres de cada cartela")
        tab = self.ch_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_ch_checks)
        add_report_tab(self.ch_ribbon, actions)
        tab = self.ch_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Chevrón", icon("help"),
                     lambda: self.show_help(self._ch_topic()),
                     "Configuraciones, efecto chevrón, viga y estados límite de los "
                     "arriostres en chevrón (F1 en un campo abre su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.ch_ribbon.tab_changed.connect(self._ch_ribbon_tab)

    def _add_ch_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks in the bottom one."""
        for page in self.ch.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.ch.trace)
        self.bottom.addTab(self.ch.checks, tr("Verificaciones"))

    # ------------------------------------------------------------------ pages and view
    def show_ch_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.ch.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)

    def _ch_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.ch.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.ch.pages.values():
                self.properties.setCurrentWidget(self.ch.pages["Perfiles"])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_ch_checks()

    def _show_ch_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.ch.index < 0:
            return
        self._view = "ch"
        self._update_status()
        try:
            conn = self.ch.connection()
        except Exception:
            return
        self.viewer.show_chevron(conn, reset=reset)

    def show_ch_checks(self) -> None:
        self.bottom.setCurrentWidget(self.ch.checks)
        self.properties.setCurrentWidget(self.ch.trace)
        if self.ch.checks.rowCount() and not self.ch.checks.selectedItems():
            self.ch.checks.selectRow(0)

    def _on_ch_results(self) -> None:
        current = self.ch_fem_box.currentText()
        labels = [label for label, _ in self.ch.fem_sides()]
        self.ch_fem_box.clear()
        self.ch_fem_box.addItems(labels)
        if current in labels:
            self.ch_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_ch_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.ch.fem_sides())
        label = label or self.ch_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        self.ch_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "ch_fem"
        self.viewer.show_chevron_results(side.vtu, str(self.ch_field_box.currentData()), label)

    @staticmethod
    def _ch_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_ch(self) -> None:
        """Analytic checks of every combination and the layout, then CalculiX for the
        combinations ticked in Cargas and the curves."""
        if getattr(self, "ch_worker", None) is not None:
            return
        if not self.ch.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
                                           error=self.ch.error))
            return
        n = len([r for r in self.ch.results
                 if r.combo.name not in (DETAIL_COMBO, cs.SEISMIC_COMBO)])
        self.log.appendPlainText(tr("Arriostres en chevrón: {n} combinaciones calculadas.",
                                    n=n))
        bad = [c for c in self.ch.detailing if c.status.value == "ng"]
        if bad:
            self.log.appendPlainText(tr("La disposición no cumple los mínimos de AISC "
                                        "360-22 (pernos o soldaduras): revise el bloque "
                                        "{block}.", block=DETAIL_COMBO))
        self.show_ch_checks()
        self._solve_ch_fem()

    def _solve_ch_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas and the curves."""
        from openfemconex.gui.chevron_panel import CHFemWorker
        from openfemconex.model import MeshSettings

        conn = self.ch.connection()
        chosen = set(self.ch.combinations.selected())
        combos = [c for c in self.ch.combination_list() if c.name in chosen and c.any_load()]
        curves = self.ch.curve_runs()
        if not combos and not curves:
            return
        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = CHFemWorker(conn, combos, self.ch.fem_dir(), EDITIONS["current"],
                             curves=curves, ccx=st.ccx,
                             fast=st.fast, threads=st.threads, parallel=st.parallel,
                             settings=mesh, strain_limit=st.strain_limit)
        worker.curves_done.connect(self._ch_curves_done)
        worker.curves_failed.connect(self._ch_curves_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._ch_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._ch_solve_finished)
        self.ch_worker = worker
        self._cancelled_run = False
        self.ch_solve_button.setEnabled(False)
        self.ch_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.ch.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        if curves:
            self.log.appendPlainText(tr("Además, {n} curvas de la unión (un modelo cada una).",
                                        n=len(curves)))
        self.solve_progress.start(len(combos) + len(curves), 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _ch_combo_done(self, name: str, sides: list) -> None:
        self.ch.attach_fem(name, sides)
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
                + tr(" en {s} s. Deformación plástica máxima {p} %.", s=f"{res.seconds:.0f}",
                     p=f"{100 * max(res.peeq.values(), default=0.0):.2f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _ch_curves_done(self, key: str, curves: list) -> None:
        from openfemconex.ch_curves import curve_title, run_title

        self.ch.add_curves(curves)
        text = " ".join(tr("{title}: {n} puntos; máximo {v} ({limit}).",
                           title=tr(curve_title(c.key)), n=len(c.points) - 1,
                           v=fmt(c.y_u, Kind.FORCE, self.state.units), limit=tr(c.limit))
                        for c in curves)
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, tr(run_title(key)))

    def _ch_curves_failed(self, key: str, msg: str) -> None:
        from openfemconex.ch_curves import run_title

        title = tr(run_title(key))
        text = tr("{title}: no se pudo resolver: {error}", title=title, error=msg)
        self._log_failure(text)
        self.solve_progress.combo_finished(text, title)

    def show_ch_curves(self) -> None:
        """The curves of the joint in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QTabWidget, QVBoxLayout

        from openfemconex.ar_curves import curve_figures

        if not self.ch.curves:
            QMessageBox.information(self, tr("Curvas"), tr(
                "Las curvas se calculan con CalculiX al resolver, si se marcan en "
                "Identificación."))
            return
        folder = Path(self.ch.fem_dir())
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curvas"))
        layout = QVBoxLayout(dialog)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        names = {"upper": "Cartela superior", "lower": "Cartela inferior"}
        for key, name in curve_figures(self.ch.curves, folder, self.state.units).items():
            picture = QLabel()
            picture.setPixmap(QPixmap(str(folder / name)))
            tabs.addTab(picture, tr(names[key]))
        dialog.show()
        self._curve_dialog = dialog

    def stop_ch(self) -> None:
        if getattr(self, "ch_worker", None) is not None:
            self.ch_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _ch_solve_finished(self) -> None:
        self.ch_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.ch_solve_button.setEnabled(True)
        self.ch_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.ch.fem_sides():
            self.ch_ribbon.select("Análisis")
            self.show_ch_fem(self.ch.fem_sides()[0][0])
            self.show_ch_checks()

    # ------------------------------------------------------------------ report
    def _ch_report_ready(self) -> bool:
        if not self.ch.results or self.ch.stale:
            if not self.ch.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
                                              error=self.ch.error))
                return False
        return True

    def _ch_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.ch.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _ch_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_ch_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def _ch_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models and curves rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import chevron_scene

        figures: dict = {}
        if self.ch.curves:
            from openfemconex.ar_curves import curve_figures

            figures["curves"] = curve_figures(self.ch.curves, folder, self.state.units)
        sides = [s for _, s in self.ch.fem_sides()]
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return figures
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(chevron_scene.render_figures(folder, sides, errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_ch_report(self) -> Path | None:
        if not self._ch_report_ready():
            return None
        folder = self._ch_report_dir()
        picture = self._ch_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.ch.help_dir()).glob("ch_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.ch.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=self._ch_fem_figures(folder))
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_ch_report(self) -> None:
        path = self.generate_ch_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_ch_docx(self, path: str | None = None) -> Path | None:
        if not self._ch_report_ready():
            return None
        folder = self._ch_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._ch_picture(folder)
        out = self.ch.report_docx(Path(path), folder, picture=picture,
                                  fem_figures=self._ch_fem_figures(folder))
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_ch_pdf(self, path: str | None = None) -> Path | None:
        if not self._ch_report_ready():
            return None
        folder = self._ch_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._ch_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.ch.report_html(figure_base=base, picture=picture,
                                   fem_figures=self._ch_fem_figures(folder))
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
    def _fill_ch(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.ch.index == index
        kind = cp.kind_of(conn)
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(kind)}"])
        item.setIcon(0, type_icon(kind))
        item.setToolTip(0, cp.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        geometry = QTreeWidgetItem(item, [tr("Geometría") + ": " + cp.summary(conn)])
        for name in pages_used(conn):
            child = QTreeWidgetItem(geometry, [tr(name)])
            child.setData(0, Qt.ItemDataRole.UserRole, ("ch_page", (index, name)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("ch_loads", index))
        results = self.ch.results if current else []
        try:
            names = [DETAIL_COMBO, *([cs.SEISMIC_COMBO] if cs.system(conn) else []),
                     *(c.name for c in cp.combinations(conn, self.state.units))]
        except Exception:  # the cases are being edited
            names = [DETAIL_COMBO]
        for name in names:
            res = next((r for r in results if r.combo.name == name), None)
            if res is None or res.worst is None:
                text, color = tr("sin calcular"), "#888888"
            else:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.ch.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("ch_checks", index))
        item.setExpanded(current)

    def _ch_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "ch_page" else name
        if self.mode != MODE or self.ch.index != index:
            self.set_mode(MODE, index)
        if kind == "ch_page":
            self.ch_ribbon.select("Geometría")
            self.show_ch_page(name[1])
        elif kind == "ch_loads":
            self.ch_ribbon.select("Cargas")
        else:
            self.ch_ribbon.select("Verificación")
