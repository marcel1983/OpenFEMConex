# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the spliced chord and of the supports of a truss, without OpenGL."""

import os

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import gusset_joint_project as gj  # noqa: E402
from openfemconex import truss_end_project as te  # noqa: E402
from openfemconex.gui.connection_picker import ConnectionPicker, type_family  # noqa: E402
from openfemconex.gui.gusset_joint_panel import enabled, pages_used  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    return w


def add(window, kind):
    index = window.state.add_connection(kind)
    window.set_mode(gj.TYPE, index)
    assert window.gj.error == ""


def shown(window):
    return [n for n, b in window.gj_page_buttons.items() if not b.isHidden()]


def heads(window):
    table = window.gj.combinations.cases
    return [table.horizontalHeaderItem(c).text() for c in range(table.columnCount())
            if not table.isColumnHidden(c)]


def test_picker(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in te.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert not picker.buttons[kind].icon().isNull()
        assert type_family(kind) == "Nudos de armadura"


def test_splice_is_an_option_and_so_is_its_plate(window, monkeypatch):
    solved = []
    monkeypatch.setattr(window, "_solve_gj_fem", lambda: solved.append(1))
    add(window, "plate_joint_angles")
    form = window.gj.forms["Empalme del cordón"]
    assert not enabled(window.gj.data)[("splice", "plate")]
    form.widgets[("splice", "on")].setChecked(True)
    assert te.spliced(window.gj.data) and window.gj.error == ""
    assert window.gj.connection().plate is not None  # on by default
    assert enabled(window.gj.data)[("splice", "rows")]
    assert enabled(window.gj.data)[("curves",)]
    window.solve_gj()
    assert window.status_label.text().startswith("Cumple")
    assert solved and window.gj.curve_runs() == ["chord.tension", "chord.compression"]
    window.gj.update(("cases",), [{**c, "N0": "170 kN"} for c in window.gj.data["cases"]])
    form.widgets[("splice", "plate")].setChecked(False)
    assert window.gj.connection().plate is None and window.gj.error == ""
    assert not enabled(window.gj.data)[("splice", "plate_thickness")]
    window.solve_gj()
    assert window.status_label.text().startswith("No cumple")
    window.gj.set_chord_kind("hss")  # a tube is not spliced at the node
    assert not te.spliced(window.gj.data) and window.gj.error == ""
    assert "Empalme del cordón" not in pages_used(window.gj.data)
    assert "Empalme del cordón" not in shown(window)


@pytest.mark.parametrize("kind", te.KINDS)
def test_supports_solve_with_their_own_pages(window, kind, monkeypatch):
    solved, seat = [], kind == "plate_joint_seat"
    if seat:
        monkeypatch.setattr(window, "_solve_gj_fem", lambda: solved.append(1))
    add(window, kind)
    assert enabled(window.gj.data)[("curves",)] == seat
    assert window.gj.curve_runs() == (["right.tension", "right.compression"] if seat else [])
    assert shown(window) and set(shown(window)) == set(pages_used(window.gj.data))
    window.solve_gj()
    assert ("solo tiene verificaciones analíticas" in window.log.toPlainText()) == (not seat)
    assert bool(solved) == seat
    assert window.gj.checks.rowCount() > 20
    assert window.status_label.text().startswith("Cumple")
    assert gj.kind_of(window.gj.data) == kind


def test_support_changes_its_data(window):
    add(window, "plate_joint_seat")
    assert heads(window) == ["Caso", "Tipo", "P derecha", "N0 cordón", "V0 cordón"]
    form = window.gj.forms["Estructura de apoyo"]
    box = form.widgets[("seat", "support")]
    for kind, bolt in (("concrete", "F1554"), ("beam", "F3125"), ("column", "F3125")):
        box.setCurrentIndex(box.findData(kind))
        box.activated.emit(box.currentIndex())
        assert window.gj.error == "" and bolt in window.gj.data["seat"]["bolt_grade"]
        grades = window.gj.forms["Asiento"].widgets[("seat", "bolt_grade")]
        assert bolt in grades.currentText()
        on = enabled(window.gj.data)
        assert on[("seat", "fc")] == (kind == "concrete")
        assert on[("seat", "parallel")] == (kind == "beam")
        assert on[("seat", "cap_width")] == (kind == "column")
        window.gj.calculate()
        assert window.gj.status()[0].startswith("Cumple"), window.gj.status()
    window.gj.set_chord_kind("hss")
    assert window.gj.error == "" and window.gj.data["seat"]["plate"]


def test_members_have_other_names_against_a_column(window):
    add(window, "plate_joint_column")
    assert pages_used(window.gj.data) == [
        "Columna", "Unión a la columna", "Diagonal inferior", "Cordón",
        "Cartela contra la columna"]
    assert heads(window) == ["Caso", "Tipo", "P diagonal inferior", "P cordón"]
    window.gj.set_configuration("configuration", "both")
    assert heads(window)[-1] == "P diagonal superior"
    form = window.gj.forms["Unión a la columna"]
    box = form.widgets[("column", "connection")]
    for kind in te.CONNECTIONS:
        box.setCurrentIndex(box.findData(kind))
        box.activated.emit(box.currentIndex())
        assert window.gj.error == ""
        assert enabled(window.gj.data)[("column", "rows")] == (kind != "weld")
        assert enabled(window.gj.data)[("column", "angle_leg")] == (kind == "angles")
