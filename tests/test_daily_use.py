# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Undo and redo, copies of a connection and templates of the user."""

import copy
import json
import os
from dataclasses import replace
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox  # noqa: E402

from openfemconex import templates  # noqa: E402
from openfemconex.extras import KEY  # noqa: E402
from openfemconex.gui import connection_picker, main  # noqa: E402
from openfemconex.gui.connection_picker import MY_TEMPLATES, TYPES, ConnectionPicker  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402
from openfemconex.gui.state import ProjectState  # noqa: E402

EXAMPLES = Path(__file__).parents[1] / "examples"
KINDS = [t.key for t in TYPES if t.key != "base_plate"]


@pytest.fixture
def folder(monkeypatch, tmp_path):
    path = tmp_path / "plantillas"
    for module in (main, connection_picker):
        monkeypatch.setattr(module, "templates_dir", lambda: path)
    return path


@pytest.fixture
def window(qtbot, monkeypatch, folder):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    return w


def ratios(results) -> list:
    return [(r.combo.name, [(c.clause, c.ratio) for c in r.all_checks]) for r in results]


# ------------------------------------------------------------------ undo and redo
def test_undo_and_redo_give_back_the_same_project(qtbot):
    st = ProjectState()
    start = copy.deepcopy(st.data)
    st.set("base_plate", "tp", "60 mm")
    st.add_connection("shear_tab")
    st.set_units("US")
    end = copy.deepcopy(st.data)
    assert st.dirty and st.can_undo and not st.can_redo
    while st.can_undo:
        st.undo()
    assert st.data == start and not st.dirty and st.valid
    while st.can_redo:
        st.redo()
    assert st.data == end and st.dirty


def test_a_new_change_forgets_the_undone_ones(qtbot):
    st = ProjectState()
    st.set("base_plate", "tp", "60 mm")
    st.undo()
    st.set("base_plate", "tp", "65 mm")
    assert not st.can_redo
    st.undo()
    assert st.get("base_plate", "tp") == "50 mm"


def test_opening_a_project_starts_the_history_again(qtbot, tmp_path):
    st = ProjectState()
    st.set("base_plate", "tp", "60 mm")
    st.save(tmp_path / "a.ocnx")
    st.undo()
    assert st.dirty  # the file has 60 mm
    st.redo()
    assert not st.dirty
    st.open(tmp_path / "a.ocnx")
    assert not st.can_undo and not st.can_redo


@pytest.mark.parametrize("kind", KINDS)
def test_every_type_is_the_same_after_undo(qtbot, kind):
    st = ProjectState()
    st.new(kind)
    start = copy.deepcopy(st.data)
    conn = copy.deepcopy(st.connections()[0])
    conn["name"] = "otra"
    st.set_connection(0, conn)
    assert st.undo().index == 0
    assert st.data == start and not st.dirty


def test_window_undo_goes_to_the_connection_that_changed(window):
    st = window.state
    i = st.add_connection("shear_tab")
    window.set_mode(window._mode_of(i), i)
    before = window.st.data["name"]
    window.st.update(("name",), "CV-9")
    j = st.add_connection("splice_beam")
    window.set_mode(window._mode_of(j), j)
    window.undo()  # the splice goes away and another connection is shown
    assert len(st.connections()) == 1 and window.sp.index == -1 and window.mode != "splice"
    window.set_mode("base_plate")
    window.undo()
    assert window.mode == "shear_tab" and window.st.data["name"] == before
    window.redo()
    assert window.st.data["name"] == "CV-9"
    assert window.redo_buttons[0].isEnabled() and window.undo_buttons[-1].isEnabled()


def test_undo_keeps_the_results_that_still_apply(window):
    st = window.state
    st.new("through_bolt")
    window._select_first()
    assert window.tb.calculate()
    window.tb.update(("name",), "X")
    assert window.tb.stale
    window.undo()
    assert window.tb.results and not window.tb.stale
    window.redo()
    assert window.tb.stale


def test_results_follow_their_connection_when_another_is_removed(window, monkeypatch):
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: QMessageBox.StandardButton.Yes)
    st = window.state
    st.new("through_bolt")
    st.add_connection("shear_tab")
    st.add_connection("through_bolt")
    window.set_mode("shear_tab", 1)
    assert window.st.calculate()
    window.set_mode("through_bolt", 0)
    assert window.tb.calculate()
    window.remove_connection()
    # the results of the removed one are not shown as those of the one that is left
    assert window.st.index == 0 and window.st.results and not window.st.stale
    window.set_mode("through_bolt", 1)
    assert not window.tb.results
    window.undo()
    assert window.st.index == 1 and window.st.results
    assert window.tb.data["name"] == st.connections()[0]["name"]


def test_no_undo_while_calculix_runs(window):
    window.state.set("base_plate", "tp", "60 mm")
    window.tb_worker = object()
    window.undo()
    assert window.state.get("base_plate", "tp") == "60 mm"
    window.tb_worker = None
    window.undo()
    assert window.state.get("base_plate", "tp") == "50 mm"


def test_ctrl_z_in_a_field_undoes_the_typing_first(window, qtbot):
    window.show()
    qtbot.waitExposed(window)
    window.activateWindow()
    window._ribbon_tab("Geometría")
    form = window.forms["Placa"]
    window.properties.setCurrentWidget(window.pages["Placa"])
    edit = form.widgets["tp"]
    edit.setFocus()
    qtbot.waitUntil(lambda: QApplication.focusWidget() is edit)
    edit.selectAll()
    qtbot.keyClicks(edit, "60 mm")
    qtbot.keyClick(edit, Qt.Key.Key_Return)
    assert window.state.get("base_plate", "tp") == "60 mm"
    qtbot.waitUntil(lambda: not edit.isUndoAvailable())
    qtbot.keyClicks(edit, "9")
    qtbot.keyClick(edit, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert edit.text() == "60 mm" and window.state.get("base_plate", "tp") == "60 mm"
    qtbot.keyClick(edit, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert edit.text() == "50 mm" and window.state.get("base_plate", "tp") == "50 mm"
    qtbot.keyClick(edit, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert edit.text() == "60 mm"


# ------------------------------------------------------------------ copies
def test_free_name():
    assert templates.free_name("AR-1", {"AR-1", "AR-2 norte"}) == "AR-3"
    assert templates.free_name("AR-1 norte", {"AR-1 norte"}) == "AR-2 norte"
    assert templates.free_name("Eje B", {"Eje B", "Eje B (2)"}) == "Eje B (3)"
    assert templates.free_name("AR-1", set()) == "AR-1"
    assert templates.free_name("AR-01", {"AR-01"}) == "AR-02"


def test_duplicate_copies_data_and_loads(window):
    st = window.state
    st.new("shear_tab")
    window._select_first()
    window.st.update(("beam",), "W18X50")
    window.duplicate_connection()
    one, two = st.connections()
    assert window.st.index == 1 and two["name"] != one["name"]
    assert {k: v for k, v in one.items() if k != "name"} == \
        {k: v for k, v in two.items() if k != "name"}
    window.st.update(("beam",), "W21X62")
    assert st.connections()[0]["beam"] == "W18X50"


# ------------------------------------------------------------------ templates
@pytest.mark.parametrize("kind", KINDS)
def test_template_of_every_type(qtbot, folder, kind):
    st = ProjectState()
    st.new(kind)
    path = templates.save(templates.from_project(st.data, 0, "Mi / plantilla"), folder)
    template = templates.load(path)
    assert template.name == "Mi / plantilla" and template.kind == kind
    other = ProjectState()
    other.new_from_template(template)
    assert other.connections() == st.connections() and not other.dirty
    other.add_template(template)
    names = [c["name"] for c in other.connections()]
    assert len(set(names)) == 2


@pytest.mark.parametrize("file", ["pernos_pasantes", "corte_simple", "momento_soldado",
                                  "empalmes_hss", "nudos_armadura_hss"])
def test_template_calculates_the_same(window, folder, file):
    window.open_project(str(EXAMPLES / f"{file}.ocnx"))
    index = 0
    editor = window.editors()[window._mode_of(index)]
    window.set_mode(window._mode_of(index), index)
    assert editor.calculate()
    expected = ratios(editor.results)
    template = templates.load(templates.save(
        templates.from_project(window.state.data, index, "T"), folder))
    window.state.new_from_template(template)
    window._sync_editors(True)
    window._select_first()
    assert editor.calculate() and ratios(editor.results) == expected


@pytest.mark.parametrize("file", ["rigidizadores_w", "placa_base_arriostres_w", "perfil_armado"])
def test_base_plate_template_is_the_same_model(qtbot, folder, file):
    st = ProjectState()
    st.open(EXAMPLES / f"{file}.ocnx")
    template = templates.load(templates.save(templates.from_project(st.data, -1, "T"), folder))
    assert template.kind == "base_plate"
    other = ProjectState()
    other.new("through_bolt")
    # what a removed base plate left does not get into the template
    other.data[KEY]["pedestal"] = {"bars": 4}
    other.add_template(template)
    assert other.valid and len(other.connections()) == 1
    ours = {k: v for k, v in other.data.items() if k not in ("info", KEY)}
    assert ours.keys() == {k for k in st.data if k not in ("info", KEY)}
    own = {k: v for k, v in other.data[KEY].items() if k != "connections"}
    assert own.keys() == {k for k in st.data.get(KEY, {}) if k != "connections"}
    assert other.study().combinations() == st.study().combinations()
    assert repr(replace(other.model, title="")) == repr(replace(st.model, title=""))
    assert other.add_template(template) == 1  # one more, in the list
    assert not other.conflicts
    other.select_base(1)
    assert repr(replace(other.model, title="")) == repr(replace(st.model, title=""))


def test_template_takes_the_units_of_the_project(window, folder):
    st = window.state
    st.new("shear_tab")
    template = templates.from_project(st.data, 0, "T")
    st.new("through_bolt")
    st.set_units("US")
    index = st.add_template(template)
    assert "mm" not in json.dumps(st.connections()[index])
    window.set_mode("shear_tab", index)
    assert window.st.calculate()
    worst = max(r.ratio for x in window.st.results for r in x.all_checks)
    st.new_from_template(template)
    window._sync_editors(True)
    window._select_first()
    assert window.st.calculate()
    assert worst == pytest.approx(max(r.ratio for x in window.st.results
                                      for r in x.all_checks), rel=1e-3)


def test_unreadable_templates_are_left_out(folder):
    folder.mkdir()
    (folder / "rota.ocnt").write_text("{", encoding="utf-8")
    (folder / "nueva.ocnt").write_text(json.dumps(
        {"openfemconex_template": 99, "data": {"type": "splice"}}), encoding="utf-8")
    assert templates.load_all(folder) == []
    with pytest.raises(templates.TemplateError, match="más nueva"):
        templates.load(folder / "nueva.ocnt")


def test_save_use_and_delete_a_template_from_the_window(window, folder, monkeypatch, qtbot):
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Viga tipo", True))
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: QMessageBox.StandardButton.Yes)
    window.state.new("shear_tab")
    window._select_first()
    window.save_template()
    window.save_template()  # replaces it
    assert [p.name for p in folder.iterdir()] == ["Viga tipo.ocnt"]

    def pick(self):
        self.show_family(MY_TEMPLATES)
        self.buttons["template:Viga tipo.ocnt"].click()
        return True

    monkeypatch.setattr(ConnectionPicker, "exec", pick)
    window.add_connection()
    assert len(window.state.connections()) == 2 and window.st.index == 1
    window.new_project()
    assert len(window.state.connections()) == 1 and not window.state.has_base_plate

    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    pick(picker)
    picker._delete_template()
    assert not list(folder.iterdir()) and not picker.ok.isEnabled()
