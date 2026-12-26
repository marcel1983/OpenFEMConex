# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Button «Medidas propias» of the section fields of every connection, without OpenGL."""

import os

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openconex.core.own_shapes import own_label  # noqa: E402
from PySide6.QtWidgets import QComboBox, QDialogButtonBox, QWidget  # noqa: E402

from openfemconex import own_sections as own  # noqa: E402
from openfemconex.gui import own_section  # noqa: E402
from openfemconex.gui.connection_picker import TYPES  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402
from openfemconex.gui.own_section import OwnSectionDialog  # noqa: E402
from openfemconex.gui.through_bolt_panel import ThroughBoltEditor  # noqa: E402
from openfemconex.units import display_units  # noqa: E402

SI, US = display_units("SI_kN_m"), display_units("US")
OK = QDialogButtonBox.StandardButton.Ok


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    return w


def add(window, kind):
    """The editor of a new connection."""
    index = window.state.add_connection(kind)
    name, mode = (window.state.connections()[index][k] for k in ("name", "type"))
    window.set_mode(mode, index)
    editors = [e for e in vars(window).values() if isinstance(e, ThroughBoltEditor)
               and e.data and (e.data.get("name"), e.data.get("type")) == (name, mode)]
    assert len(editors) == 1
    return editors[0]


def boxes(window, editor):
    """Fields of the connection that take a section."""
    return [box for form in window.findChildren(QWidget)
            if getattr(form, "editor", None) is editor and hasattr(form, "widgets")
            for box in form.widgets.values()
            if isinstance(box, QComboBox) and box.isEditable() and box.isEnabled()]


def test_every_section_of_every_connection_takes_its_own_sizes(window, monkeypatch):
    given = []

    class Dialog(OwnSectionDialog):
        def exec(self):
            given.append(self.label)
            return True

    monkeypatch.setattr(own_section, "OwnSectionDialog", Dialog)
    for t in TYPES:  # one window for all: a window takes longer than a connection
        if not t.available or t.key in ("base_plate", "free_joint"):
            continue
        given.clear()
        editor = add(window, t.key)
        found = [b for b in boxes(window, editor) if own.kind_of(b.currentText())]
        assert found and editor.error == "", t.key
        for box in found:
            family = own.kind_of(box.currentText())
            (action,) = box.lineEdit().actions()
            action.trigger()
            assert box.currentText() == given[-1] and own.kind_of(given[-1]) == family, t.key
            assert editor.error == "", (t.key, given[-1])
        assert set(own.used(editor.data)) == set(given), t.key


def test_a_typed_label_goes_to_the_data(window):
    editor = add(window, "shear_tab")
    box = next(b for b in boxes(window, editor) if b.currentText() == editor.data["beam"])
    box.setEditText("PL450X200X16X10")
    box.lineEdit().editingFinished.emit()
    assert editor.data["beam"] == "PL450X200X16X10" and editor.error == ""
    assert editor.data["beam_grade"] == "ASTM A572 Gr. 50"  # A992 is for rolled shapes


def test_sections_of_the_free_joint_only(window):
    editor = add(window, "shear_tab")
    editor.update(("beam",), "PI450X200X16X250X20X10")
    assert "nudo libre" in editor.error
    editor.update(("beam",), "PL450X200X300X10")
    assert "no forman una sección" in editor.error


def test_the_column_and_the_braces_of_a_base_plate(window):
    state = window.state
    for label in ("RHS250X250X10", "CHS273X10", "PL300X300X20X12"):
        state.set_column(label)
        assert state.model is not None, state.error
        assert state.model.section.d == pytest.approx(own.own_sizes(label)[1][0])


def test_dialog(qtbot):
    d = OwnSectionDialog(["I", "RHS", "SHS", "CHS"], "W18X50", SI)
    qtbot.addWidget(d)
    assert d.kind.currentData() == "I" and d.label == "PL457.2X190.5X14.48X9.02"
    d.edits["tf"].setText("20")
    d.edits["tf"].textEdited.emit("20")
    assert d.label == "PL457.2X190.5X20X9.02" and "A = " in d.props.text()
    for wrong in ("300", "x", ""):
        d.edits["tf"].setText(wrong)
        d.edits["tf"].textEdited.emit(wrong)
        assert d.label == "" and d.error.text() and not d.buttons.button(OK).isEnabled()
    d.kind.setCurrentIndex(d.kind.findData("CHS"))
    d.kind.activated.emit(d.kind.currentIndex())
    assert d.label == own_label("CHS", (168.3, 8)) and d.buttons.button(OK).isEnabled()
    d.sketch.grab()


def test_dialog_in_inches_and_with_its_own_label(qtbot):
    d = OwnSectionDialog(["L"], "L100X75X8mm", US)
    qtbot.addWidget(d)
    assert d.label == own_label("L", (100, 75, 8), inches=True)
    d = OwnSectionDialog(["I", "T", "U", "L", "2L"], "", SI)
    qtbot.addWidget(d)
    for i in range(d.kind.count()):
        d.kind.setCurrentIndex(i)
        d.kind.activated.emit(i)
        assert d.label and own.used({"s": d.label}) == {d.label: d.kind.currentData()}
        assert not d.sketch.outline().isEmpty()
