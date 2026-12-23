# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Background thread that solves the selected combinations with CalculiX, several at
a time (see openfemconex.parallel)."""

from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from openfemconex.diagnostics import diagnose
from openfemconex.i18n import tr
from openfemconex.mesh import Mesh
from openfemconex.model import BasePlateModel
from openfemconex.parallel import plan, run_all
from openfemconex.runner import CcxCancelled
from openfemconex.solve import ColumnOverloaded
from openfemconex.study import Study


class SolveWorker(QThread):
    started_combo = Signal(str)
    combo_done = Signal(str, object)
    """Combination name and its ComboReport."""
    combo_failed = Signal(str, str)
    combo_warning = Signal(str, str)
    """Combination name and a note of the pre-analysis diagnostics."""
    curve_done = Signal(str, object)
    """Title and force-displacement curve (``ar_curves.ARCurve``) of a W-shape brace."""
    cancelled = Signal()
    stage = Signal(str, str)
    """Combination name and the stage of its analysis."""

    def __init__(self, study: Study, combos: list, out: Path, model: BasePlateModel,
                 mesh: Mesh, reuse: bool = True) -> None:
        super().__init__()
        self.study, self.combos, self.out = study, combos, out
        self.model, self.mesh, self.reuse = model, mesh, reuse
        self.cancel = threading.Event()
        st = study.settings
        self.curves = study.curve_tasks(out)
        self.plan = plan(len(combos) + len(self.curves), st.threads, st.parallel)
        """ccx runs at the same time and threads of each."""

    def run(self) -> None:
        stopped = threading.Event()

        def one(combo, loads) -> None:
            if self.cancel.is_set():
                return
            self.started_combo.emit(combo.name)
            for note in diagnose(self.model, loads):
                self.combo_warning.emit(combo.name, note)
            try:
                report = self.study.run(combo, loads, self.out, mesh=self.mesh,
                                        model=self.model, reuse=self.reuse, cancel=self.cancel,
                                        threads=self.plan.threads,
                                        progress=lambda text, n=combo.name: self.stage.emit(
                                            n, text))
            except ColumnOverloaded:
                self.combo_failed.emit(combo.name, tr(
                    "no se resolvió porque la columna no resiste las cargas."))
                return
            except CcxCancelled:
                stopped.set()
                return
            except Exception as exc:
                self.combo_failed.emit(combo.name, f"{type(exc).__name__}: {exc}")
                return
            self.combo_done.emit(combo.name, report)

        def curve(title, solve_it) -> None:
            if self.cancel.is_set():
                return
            title = tr(title)
            self.started_combo.emit(title)
            try:
                done = solve_it(reuse=self.reuse, cancel=self.cancel, threads=self.plan.threads,
                                progress=lambda text: self.stage.emit(title, text))
            except CcxCancelled:
                stopped.set()
                return
            except Exception as exc:
                self.combo_failed.emit(title, f"{type(exc).__name__}: {exc}")
                return
            self.curve_done.emit(title, done)

        run_all([lambda c=c, ld=ld: one(c, ld) for c, ld in self.combos]
                + [lambda t=t, f=f: curve(t, f) for t, f in self.curves], self.plan.runs,
                self.cancel)
        if stopped.is_set() or self.cancel.is_set():
            self.cancelled.emit()
