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


def test_w_shape_brace_shows_the_fields_of_its_parts(window):
    window.state.open(EXAMPLE)
    ed = window.brace_editor

    def pick(key, value):
        box = ed.widgets[key]
        box.setCurrentIndex(box.findData(value))
        box.activated.emit(box.currentIndex())
        return window.state.ext("braces")[0]

    brace = pick("kind", "w_web")
    assert brace["section"].startswith("W") and brace["w_section"].startswith("WT")
    assert "weld_length" not in brace and "w_plates" not in brace
    assert set(brace["bolts"]) == {"diameter", "grade", "threads"}
    assert window.state.valid, window.state.error
    parts = ed.groups["Arriostre de perfil W"]
    assert parts.isVisibleTo(ed) and not ed.groups["Refuerzo de la sección neta"].isVisibleTo(ed)
    assert not ed.widgets["bolts/rows"].isVisibleTo(ed)
    assert not ed.widgets["w_plate_width"].isVisibleTo(ed)

    brace = pick("kind", "w_flanges")
    assert brace["w_section"].startswith("L") and "w_part" not in brace
    ed.widgets["w_plates"].setChecked(True)
    assert ed.widgets["w_plate_width"].isVisibleTo(ed)
    # bolted angles leave holes in the flanges: they may be reinforced
    assert ed.groups["Refuerzo de la sección neta"].isVisibleTo(ed)
    assert pick("w_joint", "weld")["w_weld_length"]
    assert not ed.groups["Refuerzo de la sección neta"].isVisibleTo(ed)
    assert window.state.valid, window.state.error
    for lang, title in (("es", "Arriostre de perfil W"), ("en", "W-shape brace")):
        section = str(ed.widgets["w_joint"].property("help_section"))
        assert find_section("09", section, lang)[1] == title

    brace = pick("kind", "hss")
    assert brace["section"].startswith("HSS") and "bolts" not in brace
    assert not [k for k in brace if k.startswith("w_")]
    assert window.state.valid, window.state.error


def test_models_of_the_w_shape_braces_in_the_results(window, monkeypatch, tmp_path):
    from types import SimpleNamespace

    from openfemconex.ar_curves import ARCurve

    window.state.open(EXAMPLE.with_name("placa_base_arriostre_w_scbf.ocnx"))
    st, ed = window.state, window.brace_editor
    assert ed.curves.isChecked() and ed.curves.isVisibleTo(ed)
    assert [t for t, _ in st.study().curve_tasks(tmp_path)] == [
        "Curva del arriostre +x en tracción", "Curva del arriostre +x en compresión"]
    ed.curves.setChecked(False)
    assert st.ext("brace_curves") is False and st.study().curve_tasks(tmp_path) == []
    ed.curves.setChecked(True)
    assert st.ext("brace_curves") is None

    vtu = tmp_path / "w.vtu"
    vtu.write_text("")
    (tmp_path / "LRFD-1.vtu").write_text("")
    monkeypatch.setattr(st, "output_dir", lambda: tmp_path)
    report = SimpleNamespace(brace_runs=[SimpleNamespace(face="+x", vtu=vtu)], decisive=[],
                             fem_checks=[], analytic=[])
    st.reports["LRFD-1"] = report
    window._fill_parts()
    assert [window.part_box.itemData(i) for i in range(window.part_box.count())] == ["", "+x"]
    window.combo_box.addItem("LRFD-1")
    window.part_box.setCurrentIndex(1)
    shown = []
    monkeypatch.setattr(window.viewer, "show_brace_results", lambda *a: shown.append(a[0]))
    window.show_results("LRFD-1")
    assert shown == [vtu]
    st.reports.clear()

    st.set_brace_curve(ARCurve("+x.tension", [(0, 0), (1, 1)], [0, 0], [0, 0], 1.0, True))
    assert len(st.curve_list()) == 1
    st.clear_results()
    assert st.curve_list() == [] and window.part_box.count() == 1
