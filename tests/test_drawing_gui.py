# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The window that writes the drawings."""

from pathlib import Path

import pytest

pytest.importorskip("pytestqt")

from openfemconex.drawing.describe import DESCRIBERS
from openfemconex.gui.drawing_dialog import DrawingDialog, DrawingWindow, StepDialog  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402
from openfemconex.gui.state import ProjectState  # noqa: E402

EXAMPLES = Path(__file__).parents[1] / "examples"


def test_dialog_marks_the_current_one(qtbot):
    state = ProjectState()
    state.open(EXAMPLES / "empalmes.ocnx")
    dialog = DrawingDialog(state, [(0, "A"), (1, "B")], 1)
    qtbot.addWidget(dialog)
    assert dialog.chosen() == [1]
    assert dialog.format.currentData() is True  # a project in inches
    assert dialog.folder.text().endswith("empalmes_planos")
    dialog.mark(dialog.list.item(1).checkState().Unchecked)
    assert not dialog.ok.isEnabled()
    dialog.mark(dialog.list.item(1).checkState().Checked)
    assert dialog.chosen() == [0, 1]


def test_types_without_a_drawing_cannot_be_chosen(qtbot, monkeypatch):
    monkeypatch.delitem(DESCRIBERS, "embedded_plate")
    state = ProjectState()
    state.open(EXAMPLES / "placa_embebida.ocnx")
    dialog = DrawingDialog(state, [(0, "PE-1")], 0)
    qtbot.addWidget(dialog)
    dialog.mark(dialog.list.item(0).checkState().Checked)
    assert dialog.chosen() == []
    assert not dialog.ok.isEnabled()


def test_the_window_writes_the_files(qtbot, tmp_path, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    window.state.open(EXAMPLES / "llave_de_cortante.ocnx")
    told = []
    monkeypatch.setattr(DrawingWindow, "_tell_drawings",
                        lambda self, out, folder: told.append(out))
    out = window.write_drawings([-1], tmp_path)
    assert told == [out]
    assert not out.failed
    assert [p.suffix for p in out.files] == [".dxf"]
    assert (tmp_path / "planos.pdf").exists()
    assert out.pending[-1]


def test_the_window_writes_step_files(qtbot, tmp_path, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    window.state.open(EXAMPLES / "llave_de_cortante.ocnx")
    dialog = StepDialog(window.state, [(-1, "PB")], -1)
    qtbot.addWidget(dialog)
    assert dialog.chosen() == [-1]
    assert dialog.folder.text().endswith("llave_de_cortante_step")
    told = []
    monkeypatch.setattr(DrawingWindow, "_tell_export",
                        lambda self, title, text, lines, failed, folder: told.append(text))
    out = window.write_step([-1], tmp_path)
    assert not out.failed
    assert [p.suffix for p in tmp_path.iterdir()] == [".step"]
    assert told == [f"Archivos STEP escritos: 1, con {out.pieces[-1]} piezas."]
