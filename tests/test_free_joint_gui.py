# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the free joint and its F1 help, without OpenGL."""

import copy
import os
import shutil
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QMessageBox  # noqa: E402

from openfemconex import free_joint_project as fj  # noqa: E402
from openfemconex import i18n  # noqa: E402
from openfemconex.free_joint.shapes import GRADES, own_sizes, profile_of  # noqa: E402
from openfemconex.gui.connection_picker import (  # noqa: E402
    FROM_CATALOGUE,
    ConnectionPicker,
    type_family,
)
from openfemconex.gui.free_joint_panel import (  # noqa: E402
    HELP_TOPIC,
    MEMBER_FIELDS,
    OPERATION_FIELDS,
)
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402
from openfemconex.verdict import passes  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "nudo_libre.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    index = w.state.add_connection("free_joint")
    w.set_mode(fj.TYPE, index)
    return w


def type_in(page, key, text):
    form = page.stack.currentWidget()
    form.widgets[key].setText(text)
    form.widgets[key].editingFinished.emit()


def choose_section(page, value):
    box = page.stack.currentWidget().widgets["section"]
    assert box.findText(value) >= 0
    box.textActivated.emit(value)


def test_picker_family(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    assert picker.buttons["free_joint"].isEnabled()
    assert type_family("free_joint") == "Nudo libre"


def test_a_joint_can_start_from_a_type_of_the_catalogue(qtbot, window, monkeypatch):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    picker.show_family(FROM_CATALOGUE)
    assert len(picker.sources) > 40
    assert "free:base_plate" in picker.sources and "free:free_joint" not in picker.sources
    picker.buttons["free:shear_tab"].click()
    assert picker.selected == "free:shear_tab" and picker.ok.isEnabled()
    told = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: told.append(a[2]))
    monkeypatch.setattr(ConnectionPicker, "exec",
                        lambda self: setattr(self, "selected", "free:shear_tab") or True)
    window.add_connection()
    assert [c["name"] for c in window.state.connections()] == ["NL-1", "NL-2"]
    assert window.mode == fj.TYPE and window.fl.error == "" and len(window.fl.data["members"]) == 2
    assert len(told) == 1 and "ranuras cortas" in told[0]
    window.new_project()
    (only,) = window.state.connections()
    assert only["type"] == fj.TYPE and only["name"] == "NL-1" and len(told) == 2


def test_convert_the_selected_connection(window, monkeypatch):
    told = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: told.append(a[2]))
    window.convert_connection()
    assert "ya es un nudo libre" in told.pop()
    index = window.state.add_connection("splice_beam")
    window._edit_connection(index)
    before = copy.deepcopy(window.state.connections()[index])
    window.convert_connection()
    conns = window.state.connections()
    assert conns[index] == before and conns[-1]["type"] == fj.TYPE and len(conns) == 3
    assert window.mode == fj.TYPE and window.fl.index == 2 and window.fl.error == ""
    assert [c["name"] for c in conns[-1]["cases"]] == [c["name"] for c in before["cases"]]
    window.undo()
    assert len(window.state.connections()) == 2
    told.clear()
    window.set_mode("base_plate", window.state.add_connection("base_plate"))
    window.convert_connection()
    made = window.state.connections()[-1]
    assert made["type"] == fj.TYPE and "Concrete" in [o["op"] for o in made["operations"]]
    assert "espesor del concreto" in told[0]


def test_the_first_base_plate_is_converted_with_its_library(window, monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a: None)
    window.state.open(EXAMPLE.parent / "llave_de_cortante.ocnx")
    window.set_mode("base_plate", -1)
    window.convert_connection()
    (made,) = window.state.connections()
    assert [o["op"] for o in made["operations"]][-3:] == ["Concrete", "Anchors", "Lug"]
    assert window.mode == fj.TYPE and window.fl.error == ""


def test_a_concrete_and_its_anchors(window):
    page = window.fl.operations
    page.add("Plate")
    plate = window.fl.data["operations"][page.index]["name"]
    page.add("Concrete")
    row = window.fl.data["operations"][page.index]
    assert row["plate"] == plate and row["name"] == "concreto"
    type_in(page, "fc", "4")
    type_in(page, "edge_u1", "600")
    row = window.fl.data["operations"][page.index]
    assert row["fc"] == "4 MPa" and row["edge_u1"] == "600 mm"
    page.add("Anchors")
    form = page.stack.currentWidget()
    assert window.fl.data["operations"][page.index]["concrete"] == "concreto"
    assert form.widgets["concrete"].currentData() == "concreto"
    assert form.form.isRowVisible(form.widgets["hef"])
    assert not form.form.isRowVisible(form.widgets["Fu"])
    kind = form.widgets["kind"]
    kind.activated.emit(kind.findData("stud"))
    assert form.form.isRowVisible(form.widgets["Fu"])
    assert not form.form.isRowVisible(form.widgets["grade"])
    page.add("Lug")
    assert window.fl.data["operations"][page.index]["concrete"] == "concreto"


def test_the_conversion_starts_from_the_connection_as_it_was_edited(window, monkeypatch):
    told = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: told.append(a[2]))
    index = window.state.add_connection("shear_tab")
    window._edit_connection(index)
    window.st.update(("plate", "thickness"), "19 mm")
    window.st.update(("bolts", "rows"), 5)
    window.st.update(("plate", "length"), "14.5 in")
    data = copy.deepcopy(window.state.connections()[index])
    data["cases"][0]["V"] = "77 kN"
    window.state.set_connection(index, data)
    window.convert_connection()
    made = window.state.connections()[-1]
    assert made["type"] == fj.TYPE, told
    rows = {o.get("name"): o for o in made["operations"]}
    assert rows["placa"]["thickness"] == "19 mm" and rows["pernos"]["rows"] == 5
    assert made["cases"][0]["loads"]["viga"]["Vz"] == "-77 kN"
    # the free joint is a copy: what is changed in it stays out of the original
    changed = copy.deepcopy(window.fl.data)
    next(o for o in changed["operations"] if o.get("name") == "placa")["thickness"] = "25 mm"
    window.fl.replace(changed)
    assert window.state.connections()[-1] == changed
    assert window.state.connections()[index] == data


def test_the_axial_force_of_a_bar_that_goes_on_is_told_apart(window):
    loads = window.fl.data["members"][0]
    assert loads["supported"]
    assert fj.goes_on({**loads, "continuous": True, "ends": "pinned"})
    assert not fj.goes_on({**loads, "continuous": True, "ends": "fixed"})
    assert not fj.goes_on({**loads, "supported": False})


def test_new_connection_and_shared_stages(window):
    second = window.state.add_connection("free_joint")
    assert [c["name"] for c in window.state.connections()] == ["NL-1", "NL-2"]
    assert second == 1 and window.ribbons.currentWidget() is window.fl_ribbon
    assert {"Cargas", "Análisis"} <= set(window.fl_ribbon._names)
    assert window.fl.error == ""
    calls = []
    window.solve_fl = lambda: calls.append("fl")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["fl"]


def test_edit_a_bar_and_undo(window):
    bars = window.fl.bars
    window.show_fl_page("Barras")
    bars.select_row(1)
    type_in(bars, "azimuth", "15,5")
    type_in(bars, "offset_y", "20")
    row = window.fl.data["members"][1]
    assert row["azimuth"] == 15.5 and row["offset_y"] == "20 mm"
    type_in(bars, "name", "V-1")
    assert window.fl.data["operations"][2]["pieces"] == ["placa", "V-1.web"]
    assert window.fl.combinations.source.bar == "V-1"
    window.undo()
    assert window.fl.data["members"][1]["name"] == "viga"
    assert window.fl.data["operations"][2]["pieces"] == ["placa", "viga.web"]


def test_a_repeated_name_is_refused(window):
    bars = window.fl.bars
    bars.select_row(1)
    for name in ("columna", "", "a.b"):
        type_in(bars, "name", name)
        assert window.fl.data["members"][1]["name"] == "viga"
        assert "nombre" in bars.error.text()


def test_operations_list(window):
    ops = window.fl.operations
    ops.select_row(3)
    ops.add("Plate")
    assert [o["op"] for o in window.fl.data["operations"]][-2:] == ["Weld", "Plate"]
    assert ops.index == 4 and window.fl.data["operations"][4]["name"] == "placa 2"
    assert "placa 2" in window.fl.error  # loose
    ops.duplicate()
    assert window.fl.data["operations"][5]["name"] == "placa 2 2"
    ops.remove()
    ops.remove()
    assert window.fl.error == "" and len(window.fl.data["operations"]) == 4
    ops.select_row(1)
    ops.move_row(-1)  # the plate before the cut: nothing changes
    assert window.fl.error == "" and window.fl.data["operations"][0]["op"] == "Plate"
    ops.move_row(1)
    ops.move_row(1)  # after its bolts
    assert window.fl.failed == 1 and "operación 2" in ops.error.text()
    assert window.status_label.text().startswith("Datos no válidos")


def test_stiffeners_button(window):
    window.fl.operations.select_row(3)
    window.fl.operations.add("stiffeners")
    assert len(window.fl.data["operations"]) == 12 and window.fl.error == ""


def test_a_tube_and_its_operations(window):
    bars = window.fl.bars
    bars.select_row(1)
    form = bars.stack.currentWidget()
    assert not form.form.isRowVisible(form.widgets["reference"])
    choose_section(bars, "2L4X4X1/2X3/8")
    form = bars.stack.currentWidget()
    assert window.fl.data["members"][1]["grade"] == "ASTM A36"
    assert form.form.isRowVisible(form.widgets["gap"])
    assert form.form.isRowVisible(form.widgets["reference"])
    choose_section(bars, "HSS6X6X1/4")
    assert window.fl.data["members"][1]["grade"].startswith("ASTM A500")
    ops = window.fl.operations
    ops.select_row(3)
    ops.add("Slot")
    assert window.fl.data["operations"][-1]["member"] == "viga"
    ops.remove()
    ops.add("Shape")
    form = ops.stack.currentWidget()
    assert window.fl.data["operations"][-1]["name"] == "ángulo"
    assert not form.form.isRowVisible(form.widgets["u"])
    ops.add("Weld")
    pieces = ops.stack.currentWidget().widgets["piece"]
    assert pieces.findData("ángulo") >= 0 and pieces.findData("viga.face_yn") >= 0


def test_a_plate_around_a_tube_and_a_flare_weld(window):
    window.fl.bars.select_row(0)
    choose_section(window.fl.bars, "HSS8X8X1/2")
    ops = window.fl.operations
    ops.select_row(3)
    ops.add("Plate")
    plate = window.fl.data["operations"][-1]["name"]
    ops.add("Cross")
    row = window.fl.data["operations"][-1]
    assert (row["member"], row["to"], row["whole"]) == ("columna", plate, "member")
    ops.add("Weld")
    form = ops.stack.currentWidget()
    kind = form.widgets["kind"]
    kind.activated.emit(kind.findData("flare"))
    assert form.form.isRowVisible(form.widgets["process"])
    assert not form.form.isRowVisible(form.widgets["size"])


def test_a_section_by_its_own_sizes(window):
    page, row = window.fl.bars, lambda: window.fl.data["members"][0]
    page.select_row(0)
    start = row()["section"]
    form = page.stack.currentWidget()

    def shown():
        return {k for k in form.widgets if k.startswith(("own_", "section"))
                and form.form.isRowVisible(form.widgets[k])}

    def choose(kind):
        box = form.widgets["own"]
        box.activated.emit(box.findData(kind))

    assert shown() == {"section"}
    choose("I2")  # it starts from the shape that was there
    before = own_sizes(row()["section"])
    assert before[0] == "I2" and before[1][1] == before[1][3] == pytest.approx(
        profile_of(start).width, abs=0.01)
    assert shown() == {"own_d", "own_bt", "own_tt", "own_bb", "own_tb", "own_tw"}
    type_in(page, "own_bb", "350")
    assert own_sizes(row()["section"])[1][3] == 350
    assert form.widgets["own_bb"].text() == "350 mm"
    type_in(page, "own_bb", "10 in")
    assert own_sizes(row()["section"])[1][3] == 254
    type_in(page, "own_tw", "grueso")
    assert "no es una medida" in page.error.text()
    choose("CHS")
    assert row()["section"] == "CHS168.3X8" and row()["grade"] == GRADES["O"]
    type_in(page, "own_t", "100")  # refused by the joint, and the fields stay to correct it
    assert "no forman una sección" in page.error.text() and shown() == {"own_D", "own_t"}
    choose("")
    assert row()["section"] == "HSS6.625X0.280" and shown() == {"section"}


def test_fields_follow_the_choices(window):
    ops = window.fl.operations
    ops.select_row(1)
    form = ops.stack.currentWidget()
    assert form.form.isRowVisible(form.widgets["width"])
    assert not form.form.isRowVisible(form.widgets["points"])
    box = form.widgets["shape"]
    box.setCurrentIndex(box.findData("outline"))
    box.activated.emit(box.currentIndex())
    assert form.form.isRowVisible(form.widgets["points"])
    form.widgets["points"].table.setCurrentCell(0, 0)
    form.widgets["points"]._add()
    assert len(window.fl.data["operations"][1]["points"]) == 4
    ops.select_row(2)
    pieces = ops.stack.currentWidget().widgets["pieces"]
    assert pieces.ticked() == ["viga.web", "placa"]
    assert [pieces.item(i).text() for i in (0, 4)] == ["columna: ala +z", "viga: alma"]
    pieces.item(4).setCheckState(Qt.CheckState.Unchecked)
    assert window.fl.data["operations"][2]["pieces"] == ["placa"]
    assert "dos piezas o más" in window.fl.error


def test_loads_by_bar_and_balance(window):
    panel = window.fl.combinations
    assert panel.source.bar == "viga"
    assert panel.source.hidden() == {"Vy", "Mx", "My", "Mz"}
    panel.cases.item(0, 4).setText("-30")
    assert window.fl.data["cases"][0]["loads"] == {"viga": {"Vz": "-30 kN"}}
    assert panel.balance.item(0, 3).text() == "-42 kN" and panel.balance.item(0, 7).text() == "—"
    panel.set_bar("columna")
    assert panel.source.hidden() == set() and panel.cases.item(0, 2).text() == ""
    assert "N es la fuerza que sigue" in panel.bar_box.currentText()
    panel.cases.item(0, 2).setText("-500")  # it goes past the node
    assert panel.balance.item(0, 7).text() == "—"
    panel.cases.item(0, 2).setText("")
    panel.cases.item(0, 4).setText("10")
    loads = window.fl.data["cases"][0]["loads"]
    assert loads["viga"] == {"Vz": "-30 kN"} and loads["columna"]["Vz"] == "10 kN"
    assert panel.balance.item(0, 7).text() == "No cierra"
    assert window.status_label.text().startswith("Las cargas no están en equilibrio")
    panel._add_case()
    assert window.fl.data["cases"][2]["loads"] == {"columna": {"N": "0 kN", "Vy": "0 kN"}}
    panel.cases.setCurrentCell(0, 0)
    panel._remove_case()
    assert window.fl.data["cases"][0]["loads"] == {"viga": {"Vz": "-40 kN"}}


def test_tree_opens_the_row(window):
    top = window.tree.topLevelItem(0)
    joint = next(top.child(i) for i in range(top.childCount()) if "NL-1" in top.child(i).text(0))
    operations = joint.child(1)
    assert operations.child(2).text(0) == "3. Pernos: pernos"
    window._tree_clicked(operations.child(2))
    assert window.properties.currentWidget() is window.fl.pages["Operaciones"]
    assert window.fl.operations.index == 2 and window.fl.selection == ("operations", 2)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
def test_solve_from_the_window(window, qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(window.state, "output_dir", lambda: tmp_path)
    window.state.settings.fast = True
    combos = window.fl.combinations.combos
    combos.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    window.fl.update(("curves",), False)
    window.solve_fl()
    qtbot.waitUntil(lambda: window.fl_worker is None, timeout=300_000)
    assert "LRFD-2: convergió" in window.log.toPlainText()
    assert window.fl_fem_box.count() == 1 and window.fl.checks.rowCount() > 10
    # the other combination is still to be solved: nothing says that the joint is adequate
    assert "falta resolver con CalculiX LRFD-1" in window.status_label.text()
    assert passes(window.fl.joint_results().all_checks())
    page = window.generate_fl_report().read_text(encoding="utf-8")
    assert "Bloque de cortante" in page and "Sin verificar" in page
    window.fl.bars.select_row(1)
    type_in(window.fl.bars, "load_at", "200")
    assert "desactualizados" in window.status_label.text()


def test_help_sections_of_every_field():
    index, _ = find_section(HELP_TOPIC)
    assert topics("es")[index][0] == "Nudo libre"
    spanish = headings(topics("es")[index][1])
    english = headings(topics("en")[index][1])
    assert len(spanish) == len(english)
    assert len(_files("es")) == len(_files("en"))
    for fields in (MEMBER_FIELDS, *OPERATION_FIELDS.values()):
        assert {f.help for f in fields} <= set(spanish)


def test_every_text_of_the_fields_is_in_english():
    texts = {t for fields in (MEMBER_FIELDS, *OPERATION_FIELDS.values()) for f in fields
             for t in (f.label, f.tip, *(label for _, label in f.options)) if t}
    texts |= {*fj.OPERATION_NAMES.values(), *fj.PLANES.values(), *fj.PARTS.values()}
    same = {"E70XX", "E80XX", "φ", "A2/A1", "C_pr", "u", "v", "F_y", "F_u", "f'c",
            "Ω = 1.5/φ", *fj.PROCESSES, *(k.replace("-", "−") for k in fj.WAYS)}
    assert {t for t in texts - same if t not in i18n.EN} == set()


def test_example_opens(window):
    window.state.open(EXAMPLE)
    window.set_mode(fj.TYPE, 0)
    assert window.fl.error == "" and window.fl.bars.rows.count() == 4
