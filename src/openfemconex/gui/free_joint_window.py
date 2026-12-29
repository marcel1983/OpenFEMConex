# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the free joint.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the other connections. The window
keeps one :class:`FreeJointEditor` in ``self.fl`` and edits it while ``self.mode`` is
``free_joint``. "Resolver" checks the layout of bolts and welds and runs CalculiX for the
combinations ticked in Cargas, whose checks take their forces from the model, and for the curves
of the members (:mod:`openfemconex.free_joint_curves`).
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from openconex.report.builder import fmt
from openconex.units import Kind
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QPageLayout,
    QPageSize,
    QPixmap,
    QTextDocument,
)
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QLabel,
    QTabWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from openfemconex import free_joint_project as fj
from openfemconex import free_joint_scene
from openfemconex.free_joint_curves import curve_figures, curve_title
from openfemconex.gui.connection_picker import type_icon, type_title
from openfemconex.gui.free_joint_panel import BARS, HELP_TOPIC, OPERATIONS, FLFemWorker
from openfemconex.gui.help import about, find_section
from openfemconex.gui.icons import icon
from openfemconex.gui.ribbon import Ribbon
from openfemconex.gui.shear_tab_window import ST_FIELDS
from openfemconex.gui.stages import (
    StageActions,
    add_analysis_tab,
    add_loads_tab,
    add_report_tab,
)
from openfemconex.i18n import tr
from openfemconex.report import check_title
from openfemconex.runner import CcxError, find_ccx
from openfemconex.verdict import passes, worst

MODE = fj.TYPE
"""``MainWindow.mode`` while a free joint is edited."""


class FreeJointWindow:
    """Ribbon, pages, view, calculation and tree of the free joint."""

    # ------------------------------------------------------------------ construction
    def _build_fl_ribbon(self) -> None:
        self.fl_ribbon = Ribbon()
        self.ribbons.addWidget(self.fl_ribbon)
        tab = self.fl_ribbon.add_tab("Proyecto")
        g = tab("Archivo")
        g.add_button("Nuevo", icon("new"), self.new_project)
        g.add_button("Abrir", icon("open"), self.open_project)
        g.add_button("Guardar", icon("save"), self.save_project)
        g.add_button("Guardar como", icon("save"), self.save_project_as)
        self._connections_group(tab)
        g = tab("Unidades y normas")
        from openfemconex.gui.panels import unit_presets

        self.fl_units_box = QComboBox()
        self.fl_units_box.addItems(unit_presets())
        self.fl_units_box.textActivated.connect(self.state.set_units)
        g.add_widget("Unidades de presentación", self.fl_units_box)

        tab = self.fl_ribbon.add_tab("Geometría")
        g = tab("Nudo")
        g.add_button(BARS, icon("column"), lambda: self.show_fl_page(BARS),
                     "Perfil, dirección, giro y excentricidad de cada barra")
        g.add_button(OPERATIONS, icon("plate"), lambda: self.show_fl_page(OPERATIONS),
                     "Cortes, placas, pernos y soldaduras, en orden")
        g.add_button("Identificación", icon("info"),
                     lambda: self.show_fl_page("Identificación"))
        g = tab("Vista")
        g.add_button("Modelo", icon("view"), lambda: self._show_fl_view(reset=True))

        actions = StageActions(
            cases=lambda: (self.central.setCurrentWidget(self.fl.combinations),
                           self.fl.combinations.cases.setFocus()),
            combinations=lambda: (self.central.setCurrentWidget(self.fl.combinations),
                                  self.fl.combinations.combos.setFocus()),
            edit_combinations=lambda: self.fl.combinations.open_editor(),
            settings=self.show_analysis_settings,
            solve=self.solve_fl, stop=self.stop_fl, progress=self.show_progress,
            solve_all=self.show_batch,
            generate=self.generate_fl_report, open_report=self.open_fl_report,
            pdf=self.export_fl_pdf, docx=self.export_fl_docx,
            ficha=lambda: self.show_fl_page("Identificación"),
            settings_tip="Malla, hilos y solver de CalculiX, y corridas en paralelo",
            solve_tip="Verifica la disposición de pernos y soldaduras y resuelve con CalculiX las "
                      "combinaciones marcadas en Cargas y las curvas: las verificaciones de "
                      "AISC 360-22 usan las fuerzas del modelo",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.fl_ribbon, actions)
        buttons = add_analysis_tab(self.fl_ribbon, actions)
        self.fl_solve_button, self.fl_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.fl_fem_box = QComboBox()
        self.fl_fem_box.setMinimumWidth(170)
        self.fl_fem_box.textActivated.connect(self.show_fl_fem)
        g.add_widget("Combinación", self.fl_fem_box)
        self.fl_field_box = QComboBox()
        for name in ST_FIELDS:
            self.fl_field_box.addItem(tr(name), name)
        self.fl_field_box.activated.connect(lambda _: self.show_fl_fem())
        g.add_widget("Resultado", self.fl_field_box)
        g.add_button("Tabla", icon("table"), self.show_fl_results,
                     "Fuerza en cada perno y soldadura, y deformación plástica de cada pieza")
        g.add_button("Curvas", icon("view"), self.show_fl_curves,
                     "Curva momento-giro o fuerza-desplazamiento de cada barra")
        tab = self.fl_ribbon.add_tab("Verificación")
        g = tab("Verificaciones")
        g.add_button("Resumen", icon("check"), self.show_fl_checks)
        add_report_tab(self.fl_ribbon, actions)
        tab = self.fl_ribbon.add_tab("Ayuda")
        g = tab("Ayuda")
        g.add_button("Nudo libre", icon("help"), lambda: self.show_help(self._fl_topic()),
                     "Cómo se describe un nudo con barras y operaciones (F1 en un campo abre "
                     "su sección)")
        g.add_button("Manual", icon("help"), self.show_help)
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
        g.add_button("Acerca de", icon("info"), lambda: about(self))
        self.fl_ribbon.tab_changed.connect(self._fl_ribbon_tab)

    def _add_fl_widgets(self) -> None:
        """The pages and the trace in the Properties dock, the checks and the results in the
        bottom one."""
        for page in self.fl.pages.values():
            self.properties.addWidget(page)
        self.properties.addWidget(self.fl.trace)
        self.bottom.addTab(self.fl.checks, tr("Verificaciones"))
        self.bottom.addTab(self.fl.values, tr("Resultados"))

    # ------------------------------------------------------------------ pages and view
    def show_fl_page(self, name: str) -> None:
        self.properties.setCurrentWidget(self.fl.pages[name])
        if self.central.currentWidget() is not self.viewer:
            self.central.setCurrentWidget(self.viewer)
        page = {BARS: self.fl.bars, OPERATIONS: self.fl.operations}.get(name)
        if page is not None:
            self.fl.select(page.key, page.index)

    def _fl_ribbon_tab(self, name: str) -> None:
        if self.mode != MODE:
            return
        self.central.setCurrentWidget(self.fl.combinations if name == "Cargas"
                                      else self.viewer)
        if name in ("Geometría", "Proyecto"):
            if self.properties.currentWidget() not in self.fl.pages.values():
                self.properties.setCurrentWidget(self.fl.pages[BARS])
        elif name == "Análisis":
            self.properties.setCurrentWidget(self.analysis_panel)
            self.bottom.setCurrentWidget(self.log)
        elif name in ("Verificación", "Reporte"):
            self.show_fl_checks()

    def show_fl_checks(self) -> None:
        self.bottom.setCurrentWidget(self.fl.checks)
        self.properties.setCurrentWidget(self.fl.trace)
        if self.fl.checks.rowCount() and not self.fl.checks.selectedItems():
            self.fl.checks.selectRow(0)

    def _show_fl_view(self, reset: bool = False) -> None:
        if self.mode != MODE or self.fl.index < 0:
            return
        self._view = "fl"
        self._update_status()
        joint, found = self.fl.draft()
        if joint is None:  # a bar without valid data: the last picture stays
            return
        names = free_joint_scene.selected_names(self.fl.data, *self.fl.selection)
        self.viewer.show_free_joint(joint, found, names, reset=reset)

    def _on_fl_results(self) -> None:
        current = self.fl_fem_box.currentText()
        labels = [label for label, _ in self.fl.fem_sides()]
        self.fl_fem_box.clear()
        self.fl_fem_box.addItems(labels)
        if current in labels:
            self.fl_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_fl_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        label = label or self.fl_fem_box.currentText()
        side = dict(self.fl.fem_sides()).get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        self.fl_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "fl_fem"
        self.viewer.show_free_joint_results(side.vtu, str(self.fl_field_box.currentData()), label)

    def show_fl_results(self) -> None:
        self.bottom.setCurrentWidget(self.fl.values)

    def show_fl_curves(self) -> None:
        """The curves of the members in a window."""
        if not self.fl.curves:
            self._inform(tr("Curvas"), tr(
                "Las curvas se calculan con CalculiX al resolver, si se marcan en "
                "Identificación."))
            return
        folder = Path(self.fl.fem_dir())
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curvas"))
        layout = QVBoxLayout(dialog)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        for key, name in curve_figures(self.fl.curves, folder, self.state.units).items():
            picture = QLabel()
            picture.setPixmap(QPixmap(str(folder / name)))
            tabs.addTab(picture, curve_title(key))
        dialog.show()
        self._curve_dialog = dialog

    @staticmethod
    def _fl_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_fl(self) -> None:
        """The layout, then CalculiX for the combinations ticked in Cargas and the curves."""
        if getattr(self, "fl_worker", None) is not None:
            return
        if not self.fl.calculate(keep_fem=False):
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}", error=self.fl.error))
            return
        chosen = set(self.fl.combinations.selected())
        combos = [c for c in self.fl.combination_list() if c.name in chosen and c.any_load()]
        if not combos:
            self._inform(tr("Resolver"), tr("Ninguna combinación marcada tiene cargas."))
            return
        bad = [n for n in self.fl.unbalanced() if n in chosen]
        if bad:
            self.log.appendPlainText(tr(
                "Aviso: las cargas dadas para la barra que sostiene el nudo no cierran el "
                "equilibrio en {names}. El modelo usa las de las demás barras.",
                names=", ".join(bad)))
        if not passes(self.fl.detailing):
            self.log.appendPlainText(tr("Hay errores en la disposición: separaciones, bordes o "
                                        "filetes. El nudo no cumple."))
        self.show_fl_checks()
        self._solve_fl_fem(combos)

    def _solve_fl_fem(self, combos: list) -> None:
        from openfemconex.model import MeshSettings

        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "El modelo CalculiX no se resolvió: {error}", error=exc))
            return
        st = self.state.settings
        curves = self.fl.curve_keys()
        worker = FLFemWorker(self.fl.connection(), combos, self.fl.fem_dir(), curves=curves,
                             roles=self.fl.roles(),
                             ccx=st.ccx, fast=st.fast, threads=st.threads, parallel=st.parallel,
                             settings=MeshSettings(size_fine=st.size, plate_layers=st.layers,
                                                   fast=st.fast),
                             strain_limit=st.strain_limit)
        worker.curve_done.connect(self._fl_curve_done)
        worker.curve_failed.connect(self._fl_curve_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._fl_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._fl_solve_finished)
        self.fl_worker = worker
        self._cancelled_run = False
        self.fl_solve_button.setEnabled(False)
        self.fl_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.fl.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        if curves:
            self.log.appendPlainText(tr("Además, {n} curvas de la unión (un modelo cada una).",
                                        n=len(curves)))
        self.solve_progress.start(len(combos) + len(curves), 0, 0, worker.plan.threads, steps=1,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _fl_combo_done(self, name: str, sides: list) -> None:
        self.fl.attach_fem(name, sides)
        if not sides:
            text = f"{name}: " + tr("sin carga")
        else:
            res = sides[0].results
            state = tr("convergió") if res.converged else tr(
                "NO convergió ({pct} % de la carga)", pct=f"{100 * res.fraction:.0f}")
            text = f"{name}: {state}" + tr(
                " en {s} s. Deformación plástica máxima {e} %.", s=f"{res.seconds:.0f}",
                e=f"{100 * max(res.strain.values(), default=0.0):.2f}")
            if res.buckling is not None and res.buckling.factor:
                text += tr(" Carga crítica elástica de pandeo: {a} veces la carga.",
                           a=f"{res.buckling.factor:.1f}")
            if (top := worst(sides[0].checks)) is not None:
                text += tr(" Gobierna {check}: {ratio}.", check=check_title(top),
                           ratio=f"{top.ratio:.2f}")
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, name)

    def _fl_curve_done(self, key: str, curve) -> None:
        self.fl.add_curve(curve)
        text = tr("{title}: {n} puntos; máximo {v} ({limit}).", title=curve_title(key),
                  n=len(curve.points) - 1, limit=tr(curve.limit),
                  v=fmt(curve.y_u, Kind.MOMENT if curve.turns else Kind.FORCE, self.state.units))
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(text, curve_title(key))

    def _fl_curve_failed(self, key: str, msg: str) -> None:
        text = tr("{title}: no se pudo resolver: {error}", title=curve_title(key), error=msg)
        self._log_failure(text)
        self.solve_progress.combo_finished(text, curve_title(key))

    def stop_fl(self) -> None:
        if getattr(self, "fl_worker", None) is not None:
            self.fl_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _fl_solve_finished(self) -> None:
        self.fl_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.fl_solve_button.setEnabled(True)
        self.fl_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.mode == MODE and self.fl.fem_sides():
            self.fl_ribbon.select("Análisis")
            self.show_fl_fem(self.fl.fem_sides()[0][0])
            self.show_fl_checks()

    # ------------------------------------------------------------------ report
    def _fl_report_ready(self) -> bool:
        if not self.fl.results or self.fl.stale:
            if not self.fl.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
                                              error=self.fl.error))
                return False
        return True

    def _fl_report_dir(self) -> Path:
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.fl.data.get("name", "conexion")))
        folder = self.state.output_dir() / name
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _fl_picture(self, folder: Path) -> bool:
        if self.viewer.plotter is None:
            return False
        self._show_fl_view(reset=True)
        try:
            self.viewer.screenshot(folder / "conexion.png")
        except Exception:  # no OpenGL context: the report goes without the picture
            return False
        return True

    def _fl_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models and curves rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import free_joint_scene

        figures: dict = {}
        if self.fl.curves:
            from openfemconex.free_joint_curves import curve_figures

            figures["curves"] = curve_figures(self.fl.curves, folder, self.state.units)
        sides = [s for _, s in self.fl.fem_sides()]
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return figures
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(free_joint_scene.render_figures(folder, sides, errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_fl_report(self) -> Path | None:
        if not self._fl_report_ready():
            return None
        folder = self._fl_report_dir()
        picture = self._fl_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.fl.help_dir()).glob("fl_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.fl.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=self._fl_fem_figures(folder))
        path = folder / "reporte.html"
        path.write_text(html, encoding="utf-8")
        self.status_label.setText(tr("Reporte escrito en {path}", path=path))
        return path

    def open_fl_report(self) -> None:
        path = self.generate_fl_report()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))

    def export_fl_docx(self, path: str | None = None) -> Path | None:
        if not self._fl_report_ready():
            return None
        folder = self._fl_report_dir()
        if not path:
            default = str(folder / "reporte.docx")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar Word"), default,
                                                  "Word (*.docx)")
        if not path:
            return None
        picture = self._fl_picture(folder)
        out = self.fl.report_docx(Path(path), folder, picture=picture,
                                  fem_figures=self._fl_fem_figures(folder))
        self.log.appendPlainText(tr("Word escrito en {path}", path=out))
        self.status_label.setText(tr("Word escrito en {path}", path=out))
        return out

    def export_fl_pdf(self, path: str | None = None) -> Path | None:
        if not self._fl_report_ready():
            return None
        folder = self._fl_report_dir()
        if not path:
            default = str(folder / "reporte.pdf")
            path, _ = QFileDialog.getSaveFileName(self, tr("Exportar PDF"), default, "PDF (*.pdf)")
        if not path:
            return None
        picture = self._fl_picture(folder)
        base = QUrl.fromLocalFile(str(folder.resolve())).toString() + "/"
        html = self.fl.report_html(figure_base=base, picture=picture,
                                   fem_figures=self._fl_fem_figures(folder))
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
    def _fill_fl(self, top: QTreeWidgetItem, index: int, conn: dict) -> None:
        current = self.mode == MODE and self.fl.index == index
        item = QTreeWidgetItem(top, [f"{conn.get('name', '?')} · {type_title(MODE)}"])
        item.setIcon(0, type_icon(MODE))
        item.setToolTip(0, fj.summary(conn))
        item.setData(0, Qt.ItemDataRole.UserRole, ("connection", index))
        if current:
            self._bold(item)
        for title, key, page in ((BARS, "members", BARS), (OPERATIONS, "operations", OPERATIONS)):
            branch = QTreeWidgetItem(item, [tr(title)])
            branch.setData(0, Qt.ItemDataRole.UserRole, ("fl_page", (index, page, -1)))
            for k, row in enumerate(conn.get(key) or ()):
                text = (f"{row.get('name')} · {row.get('section')}" if key == "members"
                        else f"{k + 1}. {self._fl_operation(row)}")
                child = QTreeWidgetItem(branch, [text])
                child.setData(0, Qt.ItemDataRole.UserRole, ("fl_page", (index, page, k)))
        loads = QTreeWidgetItem(item, [tr("Combinaciones")])
        loads.setData(0, Qt.ItemDataRole.UserRole, ("fl_loads", index))
        try:
            names = [c.name for c in fj.combinations(conn, self.state.units)]
        except Exception:  # the cases are being edited
            names = []
        solved = {r.combo.name: r for r in self.fl.results if r.fem} if current else {}
        for name in names:
            text, color = tr("sin calcular"), "#888888"
            res = solved.get(name)
            if res is not None and res.worst is not None:
                text = tr("ratio máx. {ratio}", ratio=f"{res.worst.ratio:.2f}") + (
                    tr(" (desactualizado)") if self.fl.stale else "")
                color = "#2e9e4f" if res.ok else "#d03040"
            child = QTreeWidgetItem(loads, [f"{name}: {text}"])
            child.setForeground(0, QColor(color))
            child.setData(0, Qt.ItemDataRole.UserRole, ("fl_checks", index))
        item.setExpanded(current)

    @staticmethod
    def _fl_operation(row: dict) -> str:
        kind = tr(fj.OPERATION_NAMES.get(str(row.get("op")), str(row.get("op"))))
        name = row.get("name") or (row.get("member") if row.get("op") in fj.NAMELESS else "")
        return f"{kind}: {name}" if name else kind

    def _fl_tree_clicked(self, kind: str, name) -> None:
        index = name[0] if kind == "fl_page" else name
        if self.mode != MODE or self.fl.index != index:
            self.set_mode(MODE, index)
        if kind == "fl_page":
            self.fl_ribbon.select("Geometría")
            self.show_fl_page(name[1])
            if name[2] >= 0:
                (self.fl.bars if name[1] == BARS else self.fl.operations).select_row(name[2])
        elif kind == "fl_loads":
            self.fl_ribbon.select("Cargas")
        else:
            self.fl_ribbon.select("Verificación")
