# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the single-plate shear connection and the F1 context help, without
OpenGL."""

import json
import os
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex.gui.connection_picker import ConnectionPicker  # noqa: E402
from openfemconex.gui.help import find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "corte_simple.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    return w


def add_shear_tab(window):
    index = window.state.add_connection("shear_tab")
    window.set_mode("shear_tab", index)
    return index


def walk(item, texts):
    texts.append(item.text(0))
    for i in range(item.childCount()):
        walk(item.child(i), texts)
    return texts


def test_picker_offers_the_shear_tab(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    assert picker.buttons["shear_tab"].isEnabled()


def test_new_connection_and_shared_stages(window):
    index = add_shear_tab(window)
    conn = window.state.connections()[index]
    assert conn["type"] == "shear_tab" and conn["name"] == "CS-1"
    assert window.ribbons.currentWidget() is window.st_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.st_ribbon._names)
    assert window.st.error == ""
    calls = []
    window.solve_st = lambda: calls.append("st")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["st"]


def test_solve_fills_checks_tree_and_rotation(window):
    add_shear_tab(window)
    window.solve_st()
    names = [r.combo.name for r in window.st.results]
    assert names[:2] == ["Geometría", "Disposición de pernos"]
    assert all(r.ok for r in window.st.results)
    assert window.st.checks.rowCount() > 15
    assert "Cumple" in window.status_label.text()
    assert window.st.rotation.required == pytest.approx(0.03)
    assert "Giro requerido" in window.log.toPlainText()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any(t.startswith("LRFD-2: ") and "ratio" in t for t in texts)
    assert any(t.startswith("Geometría: ") and "ratio" in t for t in texts)


def test_hole_type_and_bolts_from_the_forms(window):
    index = add_shear_tab(window)
    window.solve_st()
    form = window.st.forms["Pernos"]
    hole = form.widgets[("bolts", "hole")]
    assert [hole.itemData(i) for i in range(hole.count())] == ["STD", "SSL"]
    hole.setCurrentIndex(hole.findData("STD"))
    hole.activated.emit(hole.currentIndex())
    assert window.state.connections()[index]["bolts"]["hole"] == "STD"
    assert window.st.stale
    rows = form.widgets[("bolts", "rows")]
    rows.setValue(6)
    assert window.st.data["bolts"]["rows"] == 6
    window.st.update(("plate", "length"), "17 1/2 in")
    window.st.update(("beam",), "W24X68")
    window.solve_st()
    bolts = next(c for r in window.st.results for c in r.checks
                 if c.id == "single_plate.bolts")
    assert any(s.symbol == "e" and s.expression == "a" for s in bolts.steps)  # Table 10-9


def test_cope_toggle_and_enabled_fields(window):
    add_shear_tab(window)
    cope = window.st.forms["Destaje"]
    assert not cope.toggle.isChecked()
    assert not cope.widgets[("beam_end", "cope", "top")].isEnabled()
    cope.toggle.setChecked(True)
    assert window.st.data["beam_end"]["cope"]["top"] == "2 in"
    assert cope.widgets[("beam_end", "cope", "top")].isEnabled()
    cope.toggle.setChecked(False)
    assert window.st.data["beam_end"]["cope"] is None
    plate = window.st.forms["Placa"]
    assert not plate.widgets[("plate", "lines")].isEnabled()
    window.st.update(("configuration",), "extended")
    assert plate.widgets[("plate", "lines")].isEnabled()
    end = window.st.forms["Extremo de la viga"]
    assert not end.widgets[("beam_end", "top_offset")].isEnabled()
    window.st.update(("support_kind",), "girder")
    assert end.widgets[("beam_end", "top_offset")].isEnabled()
    assert window.st.error == ""  # the girder without a cope is a geometry check


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    conns = window.state.connections()
    assert [c["type"] for c in conns] == ["shear_tab"] * 3
    window._select_first()
    assert window.mode == "shear_tab"
    window.state.path = tmp_path / "p.ocnx"
    for index in range(3):
        window.set_mode("shear_tab", index)
        window.solve_st()
        assert all(r.ok for r in window.st.results), conns[index]["name"]
    path = window.generate_st_report()
    html = path.read_text(encoding="utf-8")
    assert "Giro requerido" in html and "esquemas/corte_simple_fuerzas.png" in html
    assert (path.parent / "esquemas" / "corte_simple_fuerzas.png").exists()
    assert window.export_st_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_st_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_example_file_is_valid():
    from openconex.units import UnitSystem

    from openfemconex import shear_tab_project as stp

    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    for c in data["openfemconex"]["connections"]:
        assert stp.run(c, UnitSystem()).ok


# -- F1 ------------------------------------------------------------------------------------
def test_help_topics_keep_the_same_sections_in_both_languages():
    for (_, es), (_, en) in zip(topics("es"), topics("en"), strict=True):
        assert len(headings(es)) == len(headings(en)), es.splitlines()[0]


def test_find_section():
    assert find_section("08", "Regla de la tabla 10-9", "es")[1] == "Regla de la tabla 10-9"
    index, heading = find_section("08", "Regla de la tabla 10-9", "en")
    assert heading == "Rule of Table 10-9"
    assert topics("en")[index][0] == "Single-plate shear connection"
    assert find_section("99") == (0, "")


def f1_on(window, widget, monkeypatch):
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    return calls[-1]


def test_f1_opens_the_section_of_the_field(window, monkeypatch):
    add_shear_tab(window)
    window.show_st_page("Pernos")
    hole = window.st.forms["Pernos"].widgets[("bolts", "hole")]
    topic, section = f1_on(window, hole, monkeypatch)
    assert topics()[topic][0] == "Corte simple con placa"
    assert section == "Regla de la tabla 10-9"
    window.show_st_page("Giro")
    span = window.st.forms["Giro"].widgets[("rotation", "span")]
    assert f1_on(window, span, monkeypatch)[1] == "Giro requerido"


def test_f1_in_the_other_connections(window, monkeypatch):
    index = window.state.add_connection("moment_end_plate")
    window.set_mode("moment_end_plate", index)
    window.show_ep_page("Columna")
    widget = window.ep.forms["Columna"].widgets[("column",)]
    topic, section = f1_on(window, widget, monkeypatch)
    assert topics()[topic][0] == "Momento con placa de extremo"
    assert section == "Columna en el extremo"
    # outside any field: the topic of the connection type
    window.tree.setFocus()
    topic, section = f1_on(window, window.tree, monkeypatch)
    assert topics()[topic][0] == "Momento con placa de extremo" and section == ""


def test_help_dialog_scrolls_to_the_section(qtbot):
    from openfemconex.gui.help import HelpDialog

    index, heading = find_section("08", "Giro requerido")
    dialog = HelpDialog(None, index, heading)
    qtbot.addWidget(dialog)
    dialog.resize(800, 400)
    dialog.show()
    qtbot.waitUntil(lambda: dialog.page.verticalScrollBar().value() > 0)
    assert dialog.page.textCursor().block().text() == heading
    assert dialog.go_to(heading)
    assert not dialog.go_to("No existe")
