# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part of the beam continuous over a column.

A mixin of :class:`openfemconex.gui.main.MainWindow`, like the column on a beam: its ribbon
(the same stages as the other connection types), the pages of data in the Properties dock,
the 3D view, the calculation behind "Resolver", the report and its branch of the project
tree. The window keeps one :class:`BeamOnColumnEditor` in ``self.bc`` and edits it while
``self.mode`` is ``beam_on_column``. "Resolver" runs the analytic checks of every
combination and the layout, then CalculiX (:mod:`openfemconex.bc_fem`) for the combinations
ticked in Cargas and, when asked for, the two curves.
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

from openfemconex import beam_on_column_project as bp
from openfemconex.checks import EDITIONS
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
from openfemconex.report import check_title
from openfemconex.runner import CcxError, find_ccx

MODE = bp.TYPE
"""``MainWindow.mode`` while a beam on a column is edited."""

GEOMETRY_PAGES = (("Perfiles", "column"), ("Altura de la viga", "column"),
                  ("Sujeción lateral", "column"), ("Placa y pernos", "anchor"),
                  ("Soldadura", "plate"), ("Atiezadores", "plate"))
HELP_TOPIC = "21"
BC_FIELDS = ("von Mises", "Deformación plástica", "Desplazamiento", "Modelo")
"""Results of the CalculiX model shown in the 3D view."""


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
            solve_all=self.show_batch,
            generate=self.generate_bc_report, open_report=self.open_bc_report,
            pdf=self.export_bc_pdf, docx=self.export_bc_docx,
            ficha=lambda: self.show_bc_page("Identificación"),
            settings_tip="Tamaño de malla, hilos de CalculiX y límite de deformación "
                         "plástica (los mismos de las otras conexiones)",
            solve_tip="Calcula las verificaciones de AISC 360-22 (Capítulo J y Apéndice 6), "
                      "del Manual (Partes 7 a 9) y de las Guías de Diseño 13 y 24 para "
                      "todas las combinaciones y la disposición, y resuelve con CalculiX las "
                      "combinaciones marcadas en Cargas (y las curvas si se piden)",
            ficha_tip="Nombre de la conexión; el proyecto, cliente e ingeniero son los del "
                      "proyecto")
        add_loads_tab(self.bc_ribbon, actions)
        buttons = add_analysis_tab(self.bc_ribbon, actions)
        self.bc_solve_button, self.bc_stop_button = buttons.solve, buttons.stop
        g = buttons.results
        self.bc_fem_box = QComboBox()
        self.bc_fem_box.setMinimumWidth(170)
        self.bc_fem_box.textActivated.connect(self.show_bc_fem)
        g.add_widget("Combinación", self.bc_fem_box)
        self.bc_field_box = QComboBox()
        for name in BC_FIELDS:
            self.bc_field_box.addItem(tr(name), name)
        self.bc_field_box.activated.connect(lambda _: self.show_bc_fem())
        g.add_widget("Resultado", self.bc_field_box)
        g.add_button("Curvas", icon("view"), self.show_bc_curve,
                     "Curvas momento-giro y fuerza-desplazamiento lateral del apoyo (si se "
                     "marcan en Identificación)")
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
        g.add_button("Buscar actualizaciones", icon("update"), self.check_updates)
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
        current = self.bc_fem_box.currentText()
        labels = [label for label, _ in self.bc.fem_sides()]
        self.bc_fem_box.clear()
        self.bc_fem_box.addItems(labels)
        if current in labels:
            self.bc_fem_box.setCurrentText(current)
        self._update_status()
        self._fill_tree()

    def show_bc_fem(self, label: str | None = None) -> None:
        """Results of the CalculiX model of one combination in the 3D view."""
        sides = dict(self.bc.fem_sides())
        label = label or self.bc_fem_box.currentText()
        side = sides.get(label)
        if side is None or side.vtu is None or not side.vtu.exists():
            return
        self.bc_fem_box.setCurrentText(label)
        self.central.setCurrentWidget(self.viewer)
        self._view = "bc_fem"
        self.viewer.show_beam_on_column_results(side.vtu, str(self.bc_field_box.currentData()),
                                                label)

    @staticmethod
    def _bc_topic() -> int:
        return find_section(HELP_TOPIC)[0]

    # ------------------------------------------------------------------ calculation
    def solve_bc(self) -> None:
        """Analytic checks of every combination and the layout, then CalculiX for the
        combinations ticked in Cargas and the curves."""
        if getattr(self, "bc_worker", None) is not None:
            return
        if not self.bc.calculate():
            self._warn(tr("Resolver"), tr("No se pudo calcular: {error}",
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
        self._solve_bc_fem()

    def _solve_bc_fem(self) -> None:
        """CalculiX for the combinations ticked in Cargas and the curves asked for
        in Identificación."""
        from openfemconex.gui.beam_on_column_panel import BCFemWorker
        from openfemconex.model import MeshSettings

        try:
            find_ccx(self.state.settings.ccx)
        except CcxError as exc:
            self._warn("CalculiX", tr(
                "Verificaciones analíticas listas; el modelo CalculiX no se resolvió: "
                "{error}", error=exc))
            return
        chosen = set(self.bc.combinations.selected())
        combos = [c for c in self.bc.combination_list() if c.name in chosen and c.any_load()]
        curves = self.bc.curve_runs()
        if not combos and not curves:
            return
        st = self.state.settings
        mesh = MeshSettings(size_fine=st.size, plate_layers=st.layers, fast=st.fast)
        worker = BCFemWorker(self.bc.connection(), combos, self.bc.fem_dir(),
                             EDITIONS["current"], curves=curves, ccx=st.ccx, fast=st.fast,
                             threads=st.threads, parallel=st.parallel, settings=mesh,
                             strain_limit=st.strain_limit)
        worker.curve_done.connect(self._bc_curve_done)
        worker.curve_failed.connect(self._bc_curve_failed)
        worker.stage.connect(self._tb_stage)
        worker.started_combo.connect(self._tb_combo_started)
        worker.combo_done.connect(self._bc_combo_done)
        worker.combo_failed.connect(self._tb_combo_failed)
        worker.cancelled.connect(self._cancelled)
        worker.finished.connect(self._bc_solve_finished)
        self.bc_worker = worker
        self._cancelled_run = False
        self.bc_solve_button.setEnabled(False)
        self.bc_stop_button.setEnabled(True)
        self._sync_panel()
        self.bottom.setCurrentWidget(self.log)
        self.log.appendPlainText(tr("{n} combinaciones con CalculiX ({mesh}, {t} hilos). "
                                    "Salida: {out}", n=len(combos), t=worker.plan.threads,
                                    out=self.bc.fem_dir(),
                                    mesh=tr("malla rápida") if st.fast else tr("malla normal")))
        if curves:
            self.log.appendPlainText(tr("Además, {n} curvas (un modelo más por curva).",
                                        n=len(curves)))
        self.solve_progress.start(len(combos) + len(curves), 0, 0, worker.plan.threads,
                                  runs=worker.plan.runs)
        self.progress.setValue(0)
        self.progress.show()
        self._progress_timer.start()
        worker.start()

    def _bc_combo_done(self, name: str, sides: list) -> None:
        self.bc.attach_fem(name, sides)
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
                + tr(" en {s} s. Perno más traccionado {f}; deformación plástica de la "
                     "viga {p} %.", s=f"{res.seconds:.0f}",
                     f=fmt(max(res.bolt_tension, default=0.0), Kind.FORCE, self.state.units),
                     p=f"{100 * res.peeq.get('beam', 0.0):.2f}")
                + (tr(" Gobierna {check}: {ratio}.", check=check_title(worst),
                      ratio=f"{worst.ratio:.2f}") if worst else ""))
        self.log.appendPlainText(summary)
        self.solve_progress.combo_finished(summary, name)

    def _bc_curve_done(self, key: str, curve) -> None:
        import math

        from openfemconex.bc_fem import CURVE, LATERAL_CURVE

        self.bc.add_curve(key, curve)
        units = self.state.units
        if key == "lateral":
            text = tr("Curva fuerza-desplazamiento lateral: {n} puntos; rigidez de la junta "
                      "{k}, con la columna {total}.", n=len(curve.points) - 1,
                      k=fmt(curve.K_joint, Kind.FORCE_PER_LENGTH, units),
                      total=fmt(curve.K_total, Kind.FORCE_PER_LENGTH, units))
        else:
            k = (fmt(curve.K_i, Kind.MOMENT, units) + " / rad" if math.isfinite(curve.K_i)
                 else tr("rígida (giro de la junta despreciable)"))
            text = tr("Curva momento-giro {axis}: {n} puntos; M_u = {mu} ({limit}), M_u / M_p "
                      "= {r}; K_i = {k}.", axis=curve.axis, n=len(curve.points) - 1,
                      mu=fmt(curve.M_u, Kind.MOMENT, units), limit=tr(curve.limit),
                      r=f"{curve.M_u / curve.Mp:.2f}" if curve.Mp > 0 else "—", k=k)
        self.log.appendPlainText(text)
        self.solve_progress.combo_finished(
            text, LATERAL_CURVE if key == "lateral" else f"{CURVE} y")

    def _bc_curve_failed(self, key: str, msg: str) -> None:
        from openfemconex.bc_fem import CURVE, LATERAL_CURVE

        lateral = key == "lateral"
        text = tr("{name}: no se pudo resolver: {error}",
                  name=tr(LATERAL_CURVE if lateral else CURVE), error=msg)
        self._log_failure(text)
        self.solve_progress.combo_finished(text, LATERAL_CURVE if lateral else f"{CURVE} y")

    def _bc_curve_figures(self, folder: Path) -> dict[str, str]:
        """PNG of each solved curve, drawn into ``folder``: ``curva_<key>`` -> file name."""
        from openfemconex.bc_fem import lateral_figure
        from openfemconex.cb_fem import curve_figure

        folder.mkdir(parents=True, exist_ok=True)
        out = {}
        for key, curve in self.bc.curves.items():
            name = f"curva_{key}.png"
            draw = lateral_figure if key == "lateral" else curve_figure
            draw(curve, folder / name, self.state.units)
            out[f"curva_{key}"] = name
        return out

    def show_bc_curve(self) -> None:
        """The curves in a window."""
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout

        if not self.bc.curves:
            QMessageBox.information(self, tr("Curvas"), tr(
                "Las curvas se calculan con CalculiX al resolver, si se marcan en "
                "Identificación."))
            return
        folder = Path(self.bc.fem_dir())
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Curvas"))
        layout = QVBoxLayout(dialog)
        for name in self._bc_curve_figures(folder).values():
            picture = QLabel()
            picture.setPixmap(QPixmap(str(folder / name)))
            layout.addWidget(picture)
        dialog.show()
        self._curve_dialog = dialog

    def stop_bc(self) -> None:
        if getattr(self, "bc_worker", None) is not None:
            self.bc_worker.cancel.set()
            self.log.appendPlainText(tr("Deteniendo CalculiX…"))

    def _bc_solve_finished(self) -> None:
        self.bc_worker = None
        self.solve_progress.finished(self._cancelled_run)
        self._progress_timer.stop()
        self.bc_solve_button.setEnabled(True)
        self.bc_stop_button.setEnabled(False)
        self._sync_panel()
        self.progress.hide()
        self._update_status()
        if self.bc.fem_sides():
            self.bc_ribbon.select("Análisis")
            self.show_bc_fem(self.bc.fem_sides()[0][0])
            self.show_bc_checks()

    # ------------------------------------------------------------------ report
    def _bc_report_ready(self) -> bool:
        if not self.bc.results or self.bc.stale:
            if not self.bc.calculate():
                self._warn(tr("Reporte"), tr("No se pudo calcular: {error}",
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

    def _bc_fem_figures(self, folder: Path) -> dict:
        """Figures of the CalculiX models and curves rendered into ``folder``."""
        from PySide6.QtWidgets import QApplication

        from openfemconex import bc_scene

        figures: dict = dict(self._bc_curve_figures(folder)) if self.bc.curves else {}
        sides = [s for _, s in self.bc.fem_sides()]
        if not sides:
            return figures
        if self.viewer.plotter is None:
            self.log.appendPlainText(tr("Reporte sin gráficos: el visor 3D (OpenGL) no está "
                                        "disponible."))
            return figures
        self.status_label.setText(tr("Generando los gráficos del reporte…"))
        QApplication.processEvents()
        errors: list[str] = []
        figures.update(bc_scene.render_figures(folder, sides, errors=errors))
        for error in errors:
            self.log.appendPlainText(tr("No se pudieron generar los gráficos del reporte: "
                                        "{error}", error=error))
        return figures

    def generate_bc_report(self) -> Path | None:
        if not self._bc_report_ready():
            return None
        folder = self._bc_report_dir()
        picture = self._bc_picture(folder)
        help_dir = folder / "esquemas"
        help_dir.mkdir(exist_ok=True)
        for png in Path(self.bc.help_dir()).glob("vc_*.png"):
            shutil.copy2(png, help_dir / png.name)
        html = self.bc.report_html(figure_base="", help_figures="esquemas", picture=picture,
                                   fem_figures=self._bc_fem_figures(folder))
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
        out = self.bc.report_docx(Path(path), folder, picture=picture,
                                  fem_figures=self._bc_fem_figures(folder))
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
        html = self.bc.report_html(figure_base=base, picture=picture,
                                   fem_figures=self._bc_fem_figures(folder))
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
