# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Page Geometría › Arriostres (gui.brace_panel) without OpenGL."""

import os
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex.gui.help import find_section  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "placa_base_arriostres.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    return w


def test_example_braces_are_shown_by_face(window):
    window.state.open(EXAMPLE)
    assert window.state.valid, window.state.error
    ed = window.brace_editor
    assert ed.face == "+x" and ed.enabled.isChecked()
    assert ed.widgets["section"].currentText() == "HSS6X6X3/8"
    assert not ed.groups["Pernos del arriostre"].isVisibleTo(ed)
    ed.select("-x")
    assert ed.widgets["kind"].currentData() == "double_angle"
    assert ed.groups["Pernos del arriostre"].isVisibleTo(ed)
    assert ed.widgets["bolts/rows"].value() == 4
    forces = {ed.forces.item(r, 0).text(): ed.forces.item(r, 1).text()
              for r in range(ed.forces.rowCount())}
    assert forces["E"] == "-300 kN"
    ed.select("+y")
    assert not ed.enabled.isChecked()
    assert all(w.isEnabled() is False for w in (ed.widgets["angle"], ed.forces))


def test_adding_and_removing_a_brace_edits_the_project(window):
    window.state.open(EXAMPLE)
    ed = window.brace_editor
    ed.select("+y")
    ed.enabled.setChecked(True)
    faces = [b["face"] for b in window.state.ext("braces")]
    assert faces == ["+x", "-x", "+y"]
    added = window.state.ext("braces")[2]
    assert added["gusset"]["to_column"] is False  # beside the web: to the plate only
    ed.widgets["gusset/thickness"].setText("22")
    ed.widgets["gusset/thickness"].editingFinished.emit()
    assert window.state.ext("braces")[2]["gusset"]["thickness"] == "22 mm"
    assert window.state.valid, window.state.error
    ed.enabled.setChecked(False)
    assert [b["face"] for b in window.state.ext("braces")] == ["+x", "-x"]
    # its data is kept while the project is open
    ed.enabled.setChecked(True)
    assert window.state.ext("braces")[2]["gusset"]["thickness"] == "22 mm"


def test_kind_change_picks_a_fitting_section(window):
    window.state.open(EXAMPLE)
    ed = window.brace_editor
    box = ed.widgets["kind"]
    box.setCurrentIndex(box.findData("angle"))
    box.activated.emit(box.currentIndex())
    brace = window.state.ext("braces")[0]
    assert brace["kind"] == "angle" and brace["section"].startswith("L")
    assert "bolts" in brace and "weld_length" not in brace
    assert window.state.valid, window.state.error


def test_brace_fields_open_their_help_section(window):
    ed = window.brace_editor
    w = ed.widgets["gusset/clip"]
    assert w.property("help_topic") == "09"
    index, heading = find_section("09", str(w.property("help_section")), "en")
    assert heading == "Gusset"
    assert find_section("09", str(ed.forces.property("help_section")), "en")[1] == "Brace loads"


def test_seismic_system_and_brace_length(window):
    window.state.open(EXAMPLE)
    ed = window.brace_editor
    box = ed.system
    box.setCurrentIndex(box.findData("SCBF"))
    box.activated.emit(box.currentIndex())
    assert window.state.ext("brace_system") == "SCBF"
    ed.widgets["length"].setText("5000")
    ed.widgets["length"].editingFinished.emit()
    assert window.state.ext("braces")[0]["length"] == "5000 mm"
    assert window.state.valid, window.state.error
    names = [c.name for c, _ in window.state.study().combinations()]
    assert names  # the example has no seismic combinations flagged: nothing replaced
    assert find_section("09", str(box.property("help_section")), "en")[1] == "Seismic design"
    box.setCurrentIndex(box.findData(""))
    box.activated.emit(box.currentIndex())
    assert window.state.ext("brace_system") is None


def test_net_section_reinforcement_fields(window):
    window.state.open(EXAMPLE)
    ed = window.brace_editor
    assert "reinforcement" not in window.state.ext("braces")[0]
    for key, text in (("reinforcement/thickness", "12"), ("reinforcement/width", "75"),
                      ("reinforcement/before", "200"), ("reinforcement/beyond", "200"),
                      ("reinforcement/weld", "8")):
        ed.widgets[key].setText(text)
        ed.widgets[key].editingFinished.emit()
    block = window.state.ext("braces")[0]["reinforcement"]
    assert block == {"thickness": "12 mm", "width": "75 mm", "before": "200 mm",
                     "beyond": "200 mm", "weld": "8 mm"}
    assert window.state.valid, window.state.error
    w = ed.widgets["reinforcement/width"]
    assert find_section("09", str(w.property("help_section")), "en")[1] == \
        "Net section reinforcement"
    # no thickness: no reinforcement at all
    ed.widgets["reinforcement/thickness"].setText("")
    ed.widgets["reinforcement/thickness"].editingFinished.emit()
    assert "reinforcement" not in window.state.ext("braces")[0]
    assert window.state.valid, window.state.error
