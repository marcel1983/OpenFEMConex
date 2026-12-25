# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Floating window that follows the CalculiX analysis, with a cancel button."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from openfemconex import runner
from openfemconex.i18n import tr

AXIAL_SHARE = 0.1
"""Share of the progress bar given to step 1 (axial load alone)."""


@dataclass(frozen=True)
class Increment:
    step: int
    number: int
    attempt: str
    iterations: int
    step_time: float
    increment: float

    @property
    def cutback(self) -> bool:
        """An attempt that did not converge and is repeated with a smaller increment."""
        return self.attempt.endswith("U")


def read_increments(sta: Path) -> list[Increment]:
    """Increments listed in the CalculiX status file (.sta)."""
    out = []
    try:
        text = sta.read_text(errors="replace")
    except OSError:
        return out
    for line in text.splitlines():
        p = line.split()
        if len(p) == 7 and p[0].isdigit():
            try:
                out.append(Increment(int(p[0]), int(p[1]), p[2], int(p[3]), float(p[5]),
                                     float(p[6])))
            except ValueError:
                continue
    return out


def last_iteration(cvg: Path) -> tuple[int, float] | None:
    """(iteration, largest residual force) of the last line of the .cvg file."""
    try:
        lines = cvg.read_text(errors="replace").splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        p = line.split()
        if len(p) >= 6 and p[0].isdigit():
            try:
                return int(p[3]), float(p[5])
            except ValueError:
                return None
    return None


def fraction(increments: list[Increment], steps: int = 2) -> float:
    """Fraction of the combination reached by the converged increments."""
    done = [i for i in increments if not i.cutback]
    if not done:
        return 0.0
    last = done[-1]
    if steps == 1:
        return last.step_time
    if last.step == 1:
        return AXIAL_SHARE * last.step_time
    return AXIAL_SHARE + (1 - AXIAL_SHARE) * last.step_time


def describe(inc: Increment, steps: int = 2) -> str:
    load = (tr("todas las cargas") if steps == 1 else
            tr("carga axial") if inc.step == 1 else tr("momentos y cortantes"))
    if inc.cutback:
        return tr("Paso {step} ({load}), incremento {n}: no convergió en {it} iteraciones; se "
                  "reintenta con un incremento menor", step=inc.step, load=load, n=inc.number,
                  it=inc.iterations)
    return tr("Paso {step} ({load}), incremento {n}: {pct} % aplicado, {it} iteraciones",
              step=inc.step, load=load, n=inc.number, pct=f"{100 * inc.step_time:.1f}",
              it=inc.iterations)


@dataclass
class _Run:
    sta: Path
    t0: float
    seen: int = 0
    fraction: float = 0.0


def _clock(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class SolveProgress(QDialog):
    """Combination, stage, CalculiX increments and elapsed time; Cancel stops ccx."""

    cancel_requested = Signal()
    _note = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Resolviendo con CalculiX"))
        self.setModal(False)
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self.resize(700, 460)
        self.combo_label = QLabel()
        bold = self.combo_label.font()
        bold.setBold(True)
        self.combo_label.setFont(bold)
        self.stage_label = QLabel()
        self.stage_label.setWordWrap(True)
        self.detail_label = QLabel()
        self.detail_label.setWordWrap(True)
        self.combo_bar = QProgressBar()
        self.combo_bar.setRange(0, 1000)
        self.combo_bar.setFormat("%p %")
        self.total_bar = QProgressBar()
        self.total_bar.setRange(0, 1000)
        self.total_bar.setFormat("%p %")
        self.time_label = QLabel()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)
        self.log.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.cancel_button = QPushButton(tr("Cancelar"))
        self.cancel_button.clicked.connect(self._cancel)
        self.hide_button = QPushButton(tr("Ocultar"))
        self.hide_button.setToolTip(tr("El análisis sigue; el avance queda en la barra de estado"))
        self.hide_button.clicked.connect(self.hide)
        layout = QVBoxLayout(self)
        layout.addWidget(self.combo_label)
        layout.addWidget(self.stage_label)
        layout.addWidget(self.combo_bar)
        layout.addWidget(self.detail_label)
        layout.addWidget(QLabel(tr("Total")))
        layout.addWidget(self.total_bar)
        layout.addWidget(self.time_label)
        layout.addWidget(self.log, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.hide_button)
        row.addWidget(self.cancel_button)
        layout.addLayout(row)
        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self.poll)
        self._runs: dict[str, _Run] = {}
        """CalculiX runs going on, by name (several when they run at the same time)."""
        self._done = self._total = 0
        self._t0 = self._tc = 0.0
        self._finished = False
        self.quiet = False
        """Do not open the window by itself (another one follows the calculation)."""
        self._steps = 2
        self._note.connect(self.add)
        self._listener = lambda inp, note: self._note.emit(f"{Path(inp).stem}: {tr(note)}")

    # -- driven by the main window
    def start(self, total: int, elements: int, nodes: int, threads: int,
              steps: int = 2, runs: int = 1) -> None:
        """``steps``: load steps of each run (1 when everything is applied at once);
        ``runs``: CalculiX runs at the same time."""
        self._done, self._total, self._finished = 0, total, False
        self._runs = {}
        self._steps = steps
        self._t0 = time.monotonic()
        self.log.clear()
        self.cancel_button.setText(tr("Cancelar"))
        self.cancel_button.setEnabled(True)
        self.hide_button.show()
        self.combo_bar.setValue(0)
        self.total_bar.setValue(0)
        if elements:
            self.add(tr("Malla de {elements} hexaedros y {nodes} nodos; {n} combinaciones; "
                        "CalculiX con {t} hilos.", elements=elements, nodes=nodes, n=total,
                        t=threads))
        else:  # each run meshes its own model
            self.add(tr("{n} combinaciones; CalculiX con {t} hilos.", n=total, t=threads))
        if runs > 1:
            self.add(tr("{r} análisis de CalculiX a la vez.", r=runs))
        if runner.solver() == "pastix":
            self.add(tr("Solver de ecuaciones: PaStiX (multihilo).")
                     if runner.find_ccx_pastix() else
                     tr("PaStiX no está instalado: se usa SPOOLES."))
        runner.add_note_listener(self._listener)
        self._timer.start()
        if not self.quiet:
            self.show()
            self.raise_()

    def combo_started(self, name: str, sta: Path) -> None:
        self._runs[name] = _Run(Path(sta), time.monotonic())
        self._tc = min(r.t0 for r in self._runs.values())
        self._label()
        self.stage_label.setText("")
        self.detail_label.setText("")
        if len(self._runs) == 1:
            self.combo_bar.setValue(0)
        self.add("")
        self.add(tr("— {name} —", name=name))

    def _label(self) -> None:
        names = list(self._runs)
        if len(names) > 1:
            self.combo_label.setText(tr("{k} análisis en curso ({done} de {n} terminados): "
                                        "{names}", k=len(names), done=self._done,
                                        n=self._total, names=", ".join(names)))
        elif names:
            self.combo_label.setText(tr("Combinación {i} de {n}: {name}", i=self._done + 1,
                                        n=self._total, name=names[0]))

    def stage(self, text: str) -> None:
        self.stage_label.setText(text)
        self.add(text)

    def combo_finished(self, summary: str, name: str | None = None) -> None:
        """A combination (or the curve) ended; ``name`` ends its runs (a combination may
        have run as several models: "LRFD-1", "LRFD-1 viga 2"), else the oldest one."""
        self.poll()
        self._done += 1
        if name is None:
            ended = list(self._runs)[:1]
        else:
            ended = [k for k in self._runs if k == name or k.startswith(name + " ")]
        for k in ended:
            del self._runs[k]
        if self._runs:
            self._tc = min(r.t0 for r in self._runs.values())
            self._label()
        else:
            self.combo_bar.setValue(1000)
        self.add(summary)
        self._update_total(self._current())

    def finished(self, cancelled: bool = False) -> None:
        self._timer.stop()
        self._finished = True
        runner.remove_note_listener(self._listener)
        self.poll()
        text = tr("Análisis detenido.") if cancelled else tr("Análisis terminado.")
        self.stage_label.setText(text)
        self.add(text + " " + tr("Tiempo total {t}.", t=_clock(time.monotonic() - self._t0)))
        self.cancel_button.setText(tr("Cerrar"))
        self.cancel_button.setEnabled(True)
        self.hide_button.hide()

    def add(self, text: str) -> None:
        self.log.appendPlainText(text)

    # -- CalculiX files
    def poll(self) -> None:
        now = time.monotonic()
        self.time_label.setText(tr("Tiempo: {t} en esta combinación, {all} en total",
                                   t=_clock(now - self._tc) if self._tc else "0:00",
                                   all=_clock(now - self._t0)))
        if not self._runs or self._finished:
            return
        several = len(self._runs) > 1
        details = []
        for name, run in self._runs.items():
            incs = read_increments(run.sta)
            if len(incs) < run.seen:  # a new run of the same model (a retry)
                run.seen = 0
            for inc in incs[run.seen:]:
                self.add(("  " + f"{name}: " if several else "  ") + describe(inc, self._steps))
            run.seen = len(incs)
            run.fraction = fraction(incs, self._steps)
            if incs:
                detail = describe(incs[-1], self._steps)
                it = last_iteration(run.sta.with_suffix(".cvg"))
                if it is not None:
                    detail += "\n" + tr("Iteración {i} del incremento siguiente; residuo de "
                                        "fuerza máximo {r} N", i=it[0], r=f"{it[1]:.3g}")
                details.append(f"{name}: {detail}" if several else detail)
        current = self._current()
        self.combo_bar.setValue(int(1000 * current / max(len(self._runs), 1)))
        if details:
            self.detail_label.setText("\n".join(details))
        self._update_total(current)

    def _current(self) -> float:
        """Sum of the fractions reached by the runs going on."""
        return sum(r.fraction for r in self._runs.values())

    def _update_total(self, current: float) -> None:
        total = min(self._done + (0.0 if self._done >= self._total else current),
                    self._total) / max(self._total, 1)
        self.total_bar.setValue(int(1000 * total))

    def overall(self) -> float:
        return self.total_bar.value() / 1000

    def _cancel(self) -> None:
        if self._finished:
            self.close()
            return
        self.cancel_button.setEnabled(False)
        self.cancel_button.setText(tr("Cancelando…"))
        self.stage_label.setText(tr("Deteniendo CalculiX…"))
        self.cancel_requested.emit()
