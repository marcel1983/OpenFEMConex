# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Several base plates in one project."""

import copy
import json
import os
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QMessageBox  # noqa: E402

from openfemconex import base_plates, templates  # noqa: E402
from openfemconex.extras import KEY, load_extended  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402
from openfemconex.gui.state import ProjectState  # noqa: E402

EXAMPLES = Path(__file__).parents[1] / "examples"
FILES = sorted(p.name for p in EXAMPLES.glob("*.ocnx")
               if "base_plate" in json.loads(p.read_text(encoding="utf-8")))


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: QMessageBox.StandardButton.Yes)
    return w


def model(st) -> str:
    return repr(replace(st.model, title=""))


def result(name="LRFD-1"):
    return SimpleNamespace(combo=SimpleNamespace(name=name))


@pytest.mark.parametrize("file", FILES)
def test_a_copy_is_the_same_model_and_the_file_does_not_change(qtbot, tmp_path, file):
    st = ProjectState()
    st.open(EXAMPLES / file)
    raw = json.loads((EXAMPLES / file).read_text(encoding="utf-8"))
    assert st.data == raw
    first, combos = model(st), st.study().combinations()
    index = st.duplicate_connection(-1)
    st.select_base(index)
    assert st.valid, st.error
    assert model(st) == first and st.study().combinations() == combos
    # the first one stays as OpenConex reads it
    assert {k: v for k, v in st.data.items() if k != KEY} == \
        {k: v for k, v in raw.items() if k != KEY}
    path = st.save(tmp_path / "dos.ocnx")
    other = ProjectState()
    other.open(path)
    assert other.active == -1 and model(other) == first
    project, extras = load_extended(path, st.base_name(index))
    assert extras.connection == st.base_name(index)
    assert project.base_plate == load_extended(path)[0].base_plate


def test_each_one_has_its_own_data(qtbot):
    st = ProjectState()
    first = copy.deepcopy(st.data)
    index = st.add_connection("base_plate")
    assert index == 0 and st.base_name(0) == "PB-2" and st.active == -1
    st.select_base(0)
    st.set("base_plate", "tp", "60 mm")
    st.set_ext("pedestal", {"bars": 8, "bar_diameter": "19 mm"})
    st.set_ext("anchors", None)
    st.set_methods(["ASD"])
    st.set_cases([{"name": "D", "type": "D", "P": "10 kN"}])
    st.set("openfemconex", "connection", "Eje A")
    st.set_column("W14X90")
    assert {k: v for k, v in st.data.items() if k != KEY} == first
    assert set(st.data[KEY]) == {"connections"}
    entry = st.connections()[0]
    assert entry["name"] == "Eje A" and entry["base_plate"]["tp"] == "60 mm"
    assert set(entry["additions"]) == {"pedestal"}
    st.set_ext("pedestal", None)
    assert "additions" not in st.connections()[0]
    st.select_base(-1)
    assert st.get("base_plate", "tp") == "50 mm" and st.ext("pedestal") is None
    while st.can_undo:
        st.undo()
    assert st.data == first and st.active == -1


def test_library_changes_reach_every_base_plate(qtbot):
    st = ProjectState()
    st.set_library([{"name": "Acero A", "Fy": "250 MPa", "Fu": "400 MPa"}], {}, [], {})
    st.set("base_plate", "plate_grade", "Acero A")
    st.duplicate_connection(-1)
    assert "Acero A" in st.used_grades()
    st.set_library([{"name": "Acero B", "Fy": "250 MPa", "Fu": "400 MPa"}], {}, [],
                   {"Acero A": "Acero B"})
    for index in st.base_indexes():
        assert base_plates.holder(st.data, index)["base_plate"]["plate_grade"] == "Acero B"
        st.select_base(index)
        assert st.valid, st.error


def test_template_keeps_the_materials_of_the_project_and_says_so(qtbot):
    def project(fy, law=None):
        st = ProjectState()
        st.set_library([{"name": "Propio", "Fy": fy, "Fu": "400 MPa"}], {}, [], {})
        st.set("base_plate", "plate_grade", "Propio")
        return st

    st, other = project("250 MPa"), project("300 MPa")
    st.add_template(templates.from_project(other.data, -1, "T"))
    assert st.conflicts == ["Propio"] and st.data["materials"][0]["Fy"] == "250 MPa"
    plain = ProjectState()
    plain.add_template(templates.from_project(other.data, -1, "T"))
    assert plain.conflicts == [] and plain.data["materials"][0]["Fy"] == "300 MPa"
    # a law on a built-in steel in use would change the base plates already there
    law = {"ASTM A36": {"law": "x"}}
    assert base_plates.merge_library(plain.data, {
        "base_plate": {"plate_grade": "ASTM A36"}, KEY: {"materials": law}}) == ["ASTM A36"]
    assert "materials" not in plain.data.get(KEY, {})


def test_results_stay_with_their_base_plate(qtbot):
    st = ProjectState()
    st.set_report("a", result())
    second = st.duplicate_connection(-1)
    assert st.reports and not st.stale  # adding another one does not touch them
    st.select_base(second)
    assert not st.reports
    st.set_report("b", result())
    st.select_base(-1)
    assert list(st.reports) == ["a"] and not st.stale
    st.set("base_plate", "tp", "60 mm")
    assert st.stale
    st.undo()
    assert not st.stale and list(st.reports) == ["a"]
    st.remove_connection(-1)
    assert st.active == second and list(st.reports) == ["b"]
    st.undo()
    assert st.active == second and list(st.reports) == ["b"]
    st.select_base(-1)
    assert list(st.reports) == ["a"]


def test_removing_the_first_leaves_nothing_of_it(qtbot, tmp_path):
    st = ProjectState()
    st.set_ext("pedestal", {"bars": 8})
    st.add_connection("shear_tab")
    st.add_connection("base_plate")
    st.remove_connection(-1)
    assert "base_plate" not in st.data and set(st.data[KEY]) == {"connections"}
    assert st.active == 1 and st.valid
    st.remove_connection(0)
    assert st.active == 0 and st.valid
    path = st.save(tmp_path / "a.ocnx")
    other = ProjectState()
    other.open(path)
    assert other.active == 0 and other.valid and load_extended(path)[1].connection == "PB-2"
    with pytest.raises(ValueError):
        st.remove_connection(0)


def test_other_files_are_told_apart(qtbot, tmp_path):
    st = ProjectState()
    st.path = tmp_path / "p.ocnx"
    second = st.duplicate_connection(-1)
    first = st.base_dir()
    st.select_base(second)
    assert st.base_dir() == first / "PB-2"


def test_window_goes_from_one_to_another(window):
    st = window.state
    window.duplicate_connection()
    assert window.mode == "base_plate" and st.active == 0
    form = window.forms["Placa"].widgets["tp"]
    form.setText("60 mm")
    form.editingFinished.emit()
    top = window.tree.topLevelItem(0)
    window._fill_tree()
    top = window.tree.topLevelItem(0)
    assert [top.child(i).text(0) for i in range(2)] == ["Placa base", "PB-2 · Placa base"]
    geometry = top.child(0).child(0)
    window._tree_clicked(geometry.child(1))  # the plate of the first one
    assert st.active == -1 and form.text() == "50 mm"
    window._tree_clicked(window.tree.topLevelItem(0).child(1))
    assert st.active == 0 and form.text() == "60 mm"
    window.set_mode("base_plate", -1)
    window.undo()  # it was made in the second one
    assert st.active == 0 and form.text() == "50 mm"
    window.undo()
    assert st.active == -1 and st.connections() == []
    window.redo()
    window.set_mode("base_plate", 0)
    window.remove_connection()
    assert st.connections() == [] and window.mode == "base_plate"


def test_window_stays_while_calculix_runs(window):
    window.state.duplicate_connection(-1)
    window.worker = SimpleNamespace()
    window.set_mode("base_plate", 0)
    assert window.state.active == -1
    window.worker = None
    window.set_mode("base_plate", 0)
    assert window.state.active == 0


def test_command_line_picks_one_by_name(qtbot, tmp_path, capsys):
    from openfemconex.cli import main

    st = ProjectState()
    st.duplicate_connection(-1)
    st.select_base(0)
    st.set_cases([{"name": "D", "type": "D", "P": "1000 kN"}])
    path = str(st.save(tmp_path / "a.ocnx"))
    assert main(["run", path, "--list"]) == 0
    first = capsys.readouterr().out
    assert main(["run", path, "--list", "--connection", "PB-2"]) == 0
    assert capsys.readouterr().out != first
    with pytest.raises(SystemExit):
        main(["run", path, "--list", "--connection", "PB-9"])
    assert "PB-2" in capsys.readouterr().err


@pytest.mark.ccx
def test_two_base_plates_are_solved_and_reported(window, qtbot, tmp_path):
    st = window.state
    st.settings.fast = True
    st.save(tmp_path / "dos.ocnx")
    second = st.duplicate_connection(-1)
    ratios = {}
    for index in (-1, second):
        window.set_mode("base_plate", index)
        if index == second:
            st.set("base_plate", "tp", "38 mm")
        for row in range(window.loads.combos.rowCount()):
            window.loads.combos.item(row, 0).setCheckState(
                Qt.CheckState.Checked if row == 0 else Qt.CheckState.Unchecked)
        window.solve()
        assert window.worker is not None
        qtbot.waitUntil(lambda: window.worker is None, timeout=600_000)
        ratios[index] = [c.ratio for r in st.reports.values() for c in r.decisive]
        assert ratios[index] and window.generate_report().parent == st.base_dir()
    assert ratios[-1] != ratios[second]
    window.set_mode("base_plate", -1)
    assert [c.ratio for r in st.reports.values() for c in r.decisive] == ratios[-1]
    assert not st.stale and window.checks.rowCount() == len(ratios[-1])
    assert (tmp_path / "dos_fem" / "PB-2" / "reporte.html").exists()
