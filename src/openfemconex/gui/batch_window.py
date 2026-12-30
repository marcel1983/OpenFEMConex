# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The main-window part that solves every connection of the project, one after another.

A mixin of :class:`openfemconex.gui.main.MainWindow`. Each connection is shown and solved
with the command of its own type ("Resolver"), so the results are those of solving it by
hand; only the combinations that go to CalculiX change: the ones that govern in the analytic
checks (:func:`openfemconex.batch.governing_combinations`). The results stay in the editor of
the type or in the state (base plates), and the table reads them from there.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from openfemconex import (
    angle_splice_project,
    base_plates,
    batch,
    beam_on_column_project,
    bracing_project,
    chevron_project,
    column_on_beam_project,
    embedded_plate_project,
    end_plate_project,
    free_joint_project,
    gusset_joint_project,
    hss_joint_project,
    hss_moment_project,
    hss_splice_project,
    shear_tab_project,
    splice_project,
    truss_project,
    verdict,
    welded_moment,
)
from openfemconex.gui.connection_picker import type_title
from openfemconex.gui.icons import icon
from openfemconex.gui.stages import make_green
from openfemconex.i18n import tr
from openfemconex.report import check_title, combo_text
from openfemconex.runner import CcxError, find_ccx

PREFIX = {
    "through_bolt": "tb", end_plate_project.TYPE: "ep", shear_tab_project.TYPE: "st",
    splice_project.TYPE: "sp", truss_project.TYPE: "tr", angle_splice_project.TYPE: "ang",
    hss_splice_project.TYPE: "hss", column_on_beam_project.TYPE: "cb",
    bracing_project.TYPE: "ar", chevron_project.TYPE: "ch", embedded_plate_project.TYPE: "pe",
    hss_joint_project.TYPE: "hj", gusset_joint_project.TYPE: "gj",
    beam_on_column_project.TYPE: "bc", free_joint_project.TYPE: "fl",
    hss_moment_project.TYPE: "mh"}
"""Prefix of the commands of each type: ``solve_ep``, ``ep_worker``, ``generate_ep_report``."""

ANALYTIC_ONLY = {hss_moment_project.TYPE}
"""Types without a CalculiX model yet: nothing is missing when they have only analytic checks."""

MODEL_ONLY = {free_joint_project.TYPE}
"""Types whose checks all take their forces from the CalculiX model: a combination that is not
solved is not checked, and there is nothing to choose the governing ones with."""

KIND_OF: dict[str, Callable[[dict], str]] = {
    m.TYPE: m.kind_of for m in (
        splice_project, truss_project, angle_splice_project, hss_splice_project,
        column_on_beam_project, bracing_project, chevron_project, embedded_plate_project,
        hss_joint_project, gusset_joint_project, beam_on_column_project, hss_moment_project)}
KIND_OF[end_plate_project.TYPE] = welded_moment.kind

COLORS = {batch.OK: "#2e9e4f", batch.NG: "#d03040", batch.ERROR: "#d03040",
          batch.INCOMPLETE: "#d08020", batch.STALE: "#d08020", batch.RUNNING: "#1f6fb5"}


@dataclass
class Outcome:
    """What happened when a connection was solved with the others."""

    key: Any
    """Its data then: the outcome is of no use when they change."""
    error: str = ""
    """It could not be calculated."""
    failed: list[str] = field(default_factory=list)
    """Combinations whose CalculiX model could not be solved."""
    notes: list[str] = field(default_factory=list)
    stopped: bool = False
    no_ccx: bool = False
    analytic: bool = False
    """Its type or configuration has no CalculiX model, or no load needs one."""

    @property
    def complete(self) -> bool:
        return not (self.error or self.failed or self.stopped or self.no_ccx)


class BatchDialog(QDialog):
    """Table with every connection and the commands on all of them."""

    def __init__(self, window: BatchWindow) -> None:
        super().__init__(window)
        self.window_ = window
        self.setWindowTitle(tr("Todas las conexiones"))
        self.setModal(False)
        self.resize(1120, 460)
        self.limit = QSpinBox()
        self.limit.setRange(1, 50)
        self.limit.setValue(batch.DEFAULT_LIMIT)
        self.limit.setToolTip(tr(
            "Las verificaciones analíticas se calculan en todas las combinaciones. A CalculiX "
            "van las que dan la mayor razón de alguna verificación, hasta este número"))
        self.again = QCheckBox(tr("Volver a resolver las que ya tienen resultados"))
        self.table = QTableWidget(0, len(batch.HEADS))
        self.table.setHorizontalHeaderLabels([tr(h, "column") for h in batch.HEADS])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)
        self.table.cellDoubleClicked.connect(self._open)
        self.table.setToolTip(tr("Doble clic: abre la conexión"))
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.progress = QProgressBar()
        self.progress.hide()
        self.solve_button = make_green(QPushButton(icon("play"), tr("Resolver todas")))
        self.stop_button = QPushButton(icon("stop"), tr("Detener"))
        self.excel_button = QPushButton(icon("table"), tr("Exportar a Excel"))
        self.report_button = QPushButton(icon("report"), tr("Generar reportes"))
        self.solve_button.clicked.connect(lambda: window.solve_all())
        self.stop_button.clicked.connect(lambda: window.stop_batch())
        self.excel_button.clicked.connect(lambda: window.export_batch_xlsx())
        self.report_button.clicked.connect(lambda: window.open_batch_reports())
        options = QHBoxLayout()
        options.addWidget(QLabel(tr("Combinaciones con CalculiX por conexión, hasta")))
        options.addWidget(self.limit)
        options.addSpacing(16)
        options.addWidget(self.again)
        options.addStretch(1)
        buttons = QHBoxLayout()
        for button in (self.solve_button, self.stop_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        for button in (self.excel_button, self.report_button):
            buttons.addWidget(button)
        layout = QVBoxLayout(self)
        layout.addLayout(options)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.message)
        layout.addWidget(self.progress)
        layout.addLayout(buttons)
        self._rows: list[batch.Row] = []

    def _open(self, row: int, _column: int) -> None:
        if not self.window_.batch_running and row < len(self._rows):
            index = self._rows[row].index
            self.window_.set_mode(self.window_._mode_of(index), index)

    def fill(self, rows: list[batch.Row]) -> None:
        before, self._rows = self._rows, rows
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            if before[r:r + 1] == [row]:  # filling a cell measures the whole column
                continue
            cells = [row.name, row.kind, tr(row.state),
                     "" if row.ratio is None else f"{row.ratio:.2f}", row.check, row.combo,
                     row.method, row.fem, row.note]
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                if c in (3, 7):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight
                                          | Qt.AlignmentFlag.AlignVCenter)
                if c == 2 and row.state in COLORS:
                    item.setForeground(QColor(COLORS[row.state]))
                self.table.setItem(r, c, item)
        self.sync()

    def sync(self) -> None:
        """Buttons that make sense now."""
        running = self.window_.batch_running
        solved = any(r.ratio is not None for r in self._rows)
        self.solve_button.setEnabled(bool(self._rows) and not self.window_._solving())
        self.stop_button.setEnabled(running and not self.window_._batch_stop)
        for widget in (self.limit, self.again):
            widget.setEnabled(not running)
        self.excel_button.setEnabled(not running and bool(self._rows))
        self.report_button.setEnabled(not self.window_._solving() and solved)


class BatchWindow:
    """Commands on every connection of the project."""

    batch_running = False

    def _init_batch(self) -> None:
        self.batch_dialog: BatchDialog | None = None
        self._batch_stop = False
        self._batch_queue: list[int] = []
        self._batch_now: Outcome | None = None
        """The connection being solved."""
        self._batch_index = -1
        self._batch_total = 0
        self._batch_back: tuple[str, int] | None = None
        self._outcomes: list[Outcome] = []
        self._batch_timer = QTimer(self)
        """Waits for the CalculiX run of the current connection."""
        self._batch_timer.setInterval(200)
        self._batch_timer.timeout.connect(self._batch_poll)
        self._batch_refresh = QTimer(self)
        self._batch_refresh.setSingleShot(True)
        self._batch_refresh.setInterval(150)
        self._batch_refresh.timeout.connect(self._fill_batch)
        for signal in (self.state.changed, self.state.connections_changed,
                       self.state.results_changed,
                       *(e.results_changed for e in self.editors().values())):
            signal.connect(self._refresh_batch)

    # ------------------------------------------------------------------ table
    def show_batch(self) -> None:
        if self.batch_dialog is None:
            self.batch_dialog = BatchDialog(self)
        self._fill_batch()
        self.batch_dialog.show()
        self.batch_dialog.raise_()

    def _refresh_batch(self, *_args) -> None:
        if self.batch_dialog is not None and self.batch_dialog.isVisible():
            self._batch_refresh.start()

    def _fill_batch(self) -> None:
        if self.batch_dialog is not None:
            self.batch_dialog.fill(self.batch_rows())

    def _batch_indexes(self) -> list[int]:
        first = [-1] if -1 in self.state.base_indexes() else []
        return first + list(range(len(self.state.connections())))

    def _batch_key(self, index: int) -> Any:
        """What the results of a connection depend on."""
        mode = self._mode_of(index)
        settings = copy.copy(self.state.settings)
        if mode == "base_plate":
            return base_plates.tree(self.state.data, index), settings
        return self.editors()[mode].key_of(index), settings.edition

    def _outcome(self, index: int) -> Outcome | None:
        if not self._outcomes:
            return None
        key = self._batch_key(index)
        return next((o for o in self._outcomes if o.key == key), None)

    def batch_rows(self) -> list[batch.Row]:
        """State of every connection of the project, in the order of the tree."""
        rows, shared = [], self._shared_folders()
        for i in self._batch_indexes():
            if i in shared:
                rows.append(batch.Row(i, self._name_of(i), "", batch.ERROR,
                                      note=self._shared_text(shared[i])))
                continue
            try:
                rows.append(self._batch_row(i))
            except Exception as exc:  # data that cannot even be read: the others still show
                rows.append(batch.Row(i, self._name_of(i), "", batch.ERROR,
                                      note=str(exc) or type(exc).__name__))
        return rows

    def _name_of(self, index: int) -> str:
        if self._mode_of(index) == "base_plate":
            return self.state.base_name(index) or tr("Placa base")
        return str(self.state.connections()[index].get("name") or "?")

    def _batch_row(self, index: int) -> batch.Row:
        mode = self._mode_of(index)
        if mode == "base_plate":
            row = batch.Row(index, self._name_of(index), type_title(mode))
            ok = self._base_row(row)
        else:
            conn = self.state.connections()[index]
            kind = KIND_OF.get(mode, lambda c: str(c.get("type", "")))(conn)
            row = batch.Row(index, self._name_of(index), type_title(kind))
            ok = self._editor_row(row, mode)
        notes = []
        outcome = self._outcome(index)
        if mode in MODEL_ONLY and ok is None and row.ratio is not None:
            notes.append(tr("Faltan combinaciones por resolver con CalculiX: sin su modelo no "
                            "están verificadas."))
            if row.state != batch.STALE:
                row.state = batch.INCOMPLETE
        if ok is not None and row.state != batch.STALE:
            bad = next((c for c in row.combos if not c.ok), None)
            row.state = batch.OK if ok else batch.NG
            if not ok and bad is not None and row.ratio is not None and row.ratio <= 1.0:
                notes.append(tr("No cumple: {check} ({combo})", check=bad.check, combo=bad.name))
            if outcome is None and not row.solved:
                notes.append(tr("Solo verificaciones analíticas."))
            if ok and ((outcome is not None and not outcome.complete)
                       or (outcome is None and not row.solved)):
                row.state = batch.INCOMPLETE  # what is missing could change the verdict
        if outcome is not None and row.state != batch.STALE:
            if outcome.error:
                row.state = batch.ERROR
                notes.append(outcome.error)
            if outcome.stopped:
                notes.append(tr("Cálculo detenido."))
            if outcome.analytic:
                notes.append(tr("Sin modelo CalculiX para este caso: el resultado es analítico."))
            notes += outcome.notes
        if self.batch_running and index == self._batch_index:
            row.state = batch.RUNNING
        row.note = " ".join(dict.fromkeys(notes))
        return row

    def _govern(self, row: batch.Row, top, fem: list) -> None:
        if top is not None:
            row.ratio, row.check = top.ratio, check_title(top)
            row.combo, row.method = combo_text(top.combo), tr(verdict.source(top, fem))

    def _editor_row(self, row: batch.Row, mode: str) -> bool | None:
        """Fill ``row`` with the results of its editor; whether it passes, or None."""
        solved = self.editors()[mode].results_of(row.index)
        if solved is None:
            return None
        row.total = len(solved.names)
        row.solved = sum(bool(r.fem) for r in solved.results if r.combo.name in solved.names)
        if not solved.fresh:
            row.state = batch.STALE
        self._govern(row, solved.worst, [c for r in solved.results for c in r.fem_checks])
        row.combos = [batch.combo_row(r.combo.name, r.fem_checks, r.checks, bool(r.fem))
                      for r in solved.results]
        if mode in MODEL_ONLY and not solved.ok and all(r.ok for r in solved.results):
            return None  # what is solved passes, and something is left
        return solved.ok

    def _base_row(self, row: batch.Row) -> bool | None:
        reports, fresh = self.state.results_of(row.index)
        outcome = self._outcome(row.index)
        if not reports and (outcome is None or outcome.error):
            return None
        try:
            rest = self.state.study_of(row.index).unsolved(reports) if fresh or not reports \
                else []
        except Exception:  # the data are not valid any more: the results are not of them
            rest = []
        fem = [c for r in reports.values() for c in r.fem_checks]
        every = [c for r in reports.values() for c in r.decisive] + [c for _n, own in rest
                                                                     for c in own]
        self._govern(row, verdict.worst(every), fem)
        row.combos = [batch.combo_row(n, r.fem_checks, r.analytic, True)
                      for n, r in reports.items()]
        row.combos += [batch.combo_row(n, [], own, False) for n, own in rest]
        row.solved, row.total = len(reports), len(reports) + len(rest)
        if reports and not fresh:
            row.state = batch.STALE
        return verdict.passes(every) if every else None

    # ------------------------------------------------------------------ solving
    def solve_all(self) -> None:
        """Solve the connections without results, or all of them again."""
        if self._solving():
            self.statusBar().showMessage(tr("Espere a que termine el cálculo o deténgalo"), 6000)
            return
        self.show_batch()
        self._commit_field()
        dialog = self.batch_dialog
        again = dialog.again.isChecked()
        self._batch_back = (self.mode, self._current_index())
        self._batch_stop = False
        shared = self._shared_folders()  # the table says why these ones are not solved
        self._batch_queue = [i for i in self._batch_indexes() if i not in shared]
        self._batch_again, self._batch_limit = again, dialog.limit.value()
        self._batch_total = len(self._batch_queue)
        self._set_batch_running(True)
        self.log.appendPlainText(tr("Se resuelven todas las conexiones: {n}.",
                                    n=self._batch_total))
        QTimer.singleShot(0, self._batch_next)

    def _set_batch_running(self, on: bool) -> None:
        self.batch_running = on
        self.solve_progress.quiet = on
        # the connections go one after another through the window: nothing is edited meanwhile
        for widget in (self.ribbons, self.tree, self.properties, self.central):
            widget.setEnabled(not on)
        dialog = self.batch_dialog
        dialog.progress.setVisible(on)
        dialog.progress.setRange(0, max(self._batch_total, 1))
        dialog.progress.setValue(0)
        dialog.sync()

    def stop_batch(self) -> None:
        """Stop after cancelling the connection being solved; "Resolver todas" goes on
        later with the ones left."""
        if self.batch_running and not self._batch_stop:
            self._batch_stop = True
            self.stop()
            self.batch_dialog.message.setText(tr("Deteniendo…"))
            self.batch_dialog.sync()

    def _batch_note(self, text: str, combo: str = "") -> None:
        if self._batch_now is not None:
            self._batch_now.notes.append(text)
            if combo:
                self._batch_now.failed.append(combo)

    def _shared_folders(self) -> dict[int, str]:
        """Connections whose files would go to the folder of another one, with its name."""
        seen: dict[str, str] = {}
        out = {}
        for i in self._batch_indexes():
            if i < 0:
                continue
            name = str(self.state.connections()[i].get("name") or "")
            folder = re.sub(r"[^A-Za-z0-9_-]+", "_", name).lower()
            if folder in seen:
                out[i] = seen[folder]
            else:
                seen[folder] = name
        return out

    @staticmethod
    def _shared_text(name: str) -> str:
        return tr("la conexión {name} usa la misma carpeta de resultados: cambie el nombre de "
                  "una de las dos", name=name)

    def _batch_next(self) -> None:
        if not self.batch_running:
            return
        if self._batch_stop or not self._batch_queue:
            self._batch_end()
            return
        index = self._batch_index = self._batch_queue.pop(0)
        dialog = self.batch_dialog
        done = self._batch_total - len(self._batch_queue)
        dialog.progress.setValue(done - 1)
        mode = self._mode_of(index)
        self.set_mode(mode, index)
        name = self._connection_name(index)
        dialog.message.setText(tr("Conexión {n} de {total}: {name}", n=done,
                                  total=self._batch_total, name=name))
        before = self._outcome(index)
        now = self._batch_now = Outcome(self._batch_key(index))
        self._fill_batch()
        worker = ""
        try:
            started = (self._batch_base(before) if mode == "base_plate"
                       else self._batch_editor(mode, before))
            if started is None:  # already solved with these data
                self._batch_now = None
            elif started:
                worker = "worker" if mode == "base_plate" else f"{PREFIX[mode]}_worker"
        except Exception as exc:  # one connection does not stop the others
            now.error = str(exc) or type(exc).__name__
            self.log.appendPlainText(f"{name}: {now.error}")
        self._batch_worker = worker
        self._batch_timer.start(200 if worker else 0)

    def _pending(self, governing: list[str], solved: set[str],
                 before: Outcome | None) -> list[str] | None:
        """Combinations left for CalculiX; None when the connection is already solved."""
        left = [n for n in governing if n not in solved]
        if before is not None and before.analytic and before.complete:
            left = []
        if before is not None and not before.complete:
            return left or governing[:1]  # a stopped or failed curve is tried again too
        return left or None

    def _batch_editor(self, mode: str, before: Outcome | None) -> bool | None:
        """Start the calculation of a connection of the list."""
        editor = self.editors()[mode]
        own = None if self._batch_again else editor.results_of(editor.index)
        kept = {r.combo.name: r.fem for r in own.results if r.fem} if own and own.fresh else {}
        if not (own and own.fresh) and not editor.calculate():
            raise ValueError(tr("no se pudo calcular: {error}", error=editor.error))
        names = {c.name for c in editor.combination_list()}
        if mode in MODEL_ONLY:  # those ticked in Cargas
            governing = editor.combinations.selected()
        else:
            governing = batch.governing_combinations(
                [(r.combo.name, r.checks) for r in editor.results if r.combo.name in names],
                self._batch_limit)
        left = self._pending(governing, set(kept), before)
        if own and own.fresh and left is None:
            return None
        editor.combinations.only = set(left or governing)
        try:
            getattr(self, f"solve_{PREFIX[mode]}")()
        finally:
            editor.combinations.only = None
        for name, sides in kept.items():  # the combinations solved before stay
            if name not in (left or governing):
                editor.attach_fem(name, sides)
        started = getattr(self, f"{PREFIX[mode]}_worker", None) is not None
        self._no_model(started)
        return started

    def _batch_base(self, before: Outcome | None) -> bool | None:
        """Start the calculation of the base plate being edited."""
        st = self.state
        if not st.valid:
            raise ValueError(st.error)
        reports, fresh = st.results_of(st.active)
        kept = dict(reports) if fresh and not self._batch_again else {}
        study = st.study()
        combos = study.combinations()
        checks = [(c.name, study.preliminary_checks(c, ld, st.model)) for c, ld in combos]
        if any(own is None for _n, own in checks):
            governing = self.loads.selected() or [n for n, _own in checks]
            note = tr("Sin camino analítico para comparar las combinaciones: se resuelven las "
                      "marcadas en Cargas.")
        else:
            governing, note = batch.governing_combinations(checks, self._batch_limit), ""
        left = self._pending(governing, set(kept), before)
        if kept and left is None:
            return None
        if note:
            self._batch_now.notes.append(note)
        self.loads.only = set(left or governing)
        try:
            self.solve()
        finally:
            self.loads.only = None
        started = self.worker is not None
        for name, report in kept.items():
            if name not in (left or governing):
                st.set_report(name, report)
        if not started and not self._batch_now.notes:
            raise ValueError(self.status_label.text())
        self._no_model(started)
        return started

    def _no_model(self, started: bool) -> None:
        """Why a connection has only analytic checks."""
        if started:
            return
        if self._mode_of(self._batch_index) in ANALYTIC_ONLY:
            self._batch_now.analytic = True
            return
        try:
            find_ccx(self.state.settings.ccx)
            self._batch_now.analytic = True
        except CcxError:
            self._batch_now.no_ccx = True

    def _batch_poll(self) -> None:
        if self._batch_worker and getattr(self, self._batch_worker, None) is not None:
            return
        self._batch_timer.stop()
        now, self._batch_now = self._batch_now, None
        if now is not None:
            if self._batch_worker and self._cancelled_run:
                now.stopped = self._batch_stop = True
            self._outcomes = [o for o in self._outcomes if o.key != now.key] + [now]
        QTimer.singleShot(0, self._batch_next)

    def _batch_end(self) -> None:
        stopped = self._batch_stop
        self._batch_queue = []
        self.solve_progress.hide()
        self._set_batch_running(False)
        self._go_back()
        self._fill_batch()
        rows = self.batch_rows()
        count = {s: sum(r.state == s for r in rows) for s in (
            batch.OK, batch.NG, batch.INCOMPLETE, batch.ERROR, batch.PENDING)}
        text = "; ".join(f"{tr(s)}: {n}" for s, n in count.items() if n)
        if stopped:
            text = tr("Detenido. Con Resolver todas continúa donde quedó.") + " " + text
        self.batch_dialog.message.setText(text)
        self.log.appendPlainText(tr("Todas las conexiones") + ". " + text)

    def _go_back(self) -> None:
        """Show again the connection that was being edited."""
        if self._batch_back is not None:
            self.set_mode(*self._batch_back)
        self._sync_panel()

    # ------------------------------------------------------------------ summary and reports
    def _project_name(self) -> str:
        return str(self.state.get("info", "name", "") or "")

    def export_batch_xlsx(self, path: str | None = None) -> Path | None:
        if not path:
            default = str(self.state.output_dir().parent / tr("resumen_conexiones.xlsx")) \
                if self.state.path is not None else tr("resumen_conexiones.xlsx")
            path, _ = QFileDialog.getSaveFileName(self.batch_dialog, tr("Exportar a Excel"),
                                                  default, "Excel (*.xlsx)")
        if not path:
            return None
        try:
            out = batch.write_xlsx(path, self.batch_rows(), self._project_name())
        except OSError as exc:  # open in Excel, for instance
            self._warn(tr("Exportar a Excel"), tr("No se pudo escribir {path}: {error}",
                                                  path=path, error=exc))
            return None
        self._batch_message(tr("Excel escrito en {path}", path=out))
        return out

    def _batch_message(self, text: str) -> None:
        self.log.appendPlainText(text)
        if self.batch_dialog is not None:
            self.batch_dialog.message.setText(text)

    def generate_batch_reports(self) -> Path | None:
        """The report of every solved connection and the page that gathers them."""
        if self._solving():
            return None
        self.show_batch()
        rows = self.batch_rows()
        todo = [r for r in rows if r.state in (batch.OK, batch.NG, batch.INCOMPLETE)
                and (r.solved or self._mode_of(r.index) != "base_plate")]
        self._batch_back = (self.mode, self._current_index())
        self._batch_total, self._batch_stop = len(todo), False
        self._set_batch_running(True)
        links: dict[int, Path] = {}
        problems = []
        try:
            for n, row in enumerate(todo, 1):
                if self._batch_stop:
                    break
                self.batch_dialog.progress.setValue(n - 1)
                self.batch_dialog.message.setText(tr("Reporte {n} de {total}: {name}", n=n,
                                                     total=len(todo), name=row.name))
                QApplication.processEvents()
                self._batch_now = Outcome(None)
                try:
                    mode = self._mode_of(row.index)
                    self.set_mode(mode, row.index)
                    name = PREFIX.get(mode)
                    path = getattr(self, f"generate_{name}_report" if name
                                   else "generate_report")()
                    if path is None:
                        raise ValueError(" ".join(self._batch_now.notes))
                    links[row.index] = Path(path).resolve()
                except Exception as exc:  # one report does not stop the others
                    problems.append(f"{row.name}: {exc or type(exc).__name__}")
        finally:
            self._batch_now = None
            self._set_batch_running(False)
            self._go_back()
        root = self.state.output_dir().resolve()
        root.mkdir(parents=True, exist_ok=True)
        index = root / "reportes.html"
        index.write_text(batch.render_index(rows, links, root, self._project_name()),
                         encoding="utf-8")
        text = tr("{n} reportes, reunidos en {path}", n=len(links), path=index)
        if problems:
            text += ". " + tr("Sin reporte: {names}", names="; ".join(problems))
        self._batch_message(text)
        self.batch_dialog.sync()
        return index

    def open_batch_reports(self) -> None:
        path = self.generate_batch_reports()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


__all__ = ["BatchDialog", "BatchWindow", "Outcome"]
