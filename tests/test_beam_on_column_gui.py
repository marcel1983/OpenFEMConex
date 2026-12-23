# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the beam continuous over a column and its F1 help, without OpenGL."""

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import beam_on_column_project as bp  # noqa: E402
from openfemconex.gui.beam_on_column_panel import (  # noqa: E402
    PAGES,
    BCForm,
    enabled,
    pages_used,
)
from openfemconex.gui.connection_picker import ConnectionPicker, type_family  # noqa: E402
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "viga_sobre_columna.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    return w


def add(window, kind="beam_on_column_bolted"):
    index = window.state.add_connection(kind)
    window.set_mode(bp.TYPE, index)
    return index


def test_picker_family(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in bp.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert not picker.buttons[kind].icon().isNull()
        assert type_family(kind) == "Viga sobre columna"


def test_new_connections_and_shared_stages(window):
    i, j = add(window), add(window, "beam_on_column_end")
    conns = window.state.connections()
    assert (conns[i]["name"], conns[j]["name"]) == ("VSC-1", "VSC-2")
    assert conns[j]["configuration"] == "end"
    assert window.ribbons.currentWidget() is window.bc_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.bc_ribbon._names)
    assert window.bc.error == ""
    calls = []
    window.solve_bc = lambda: calls.append("bc")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["bc"]
    window.analysis_panel.stop_requested.emit()  # nothing to stop


@pytest.mark.parametrize("kind", bp.KINDS)
def test_solve_fills_checks_tree_and_status(window, kind):
    add(window, kind)
    window.solve_bc()
    assert window.bc.results[0].combo.name == "Disposición de pernos"
    assert window.bc.checks.rowCount() > 20
    assert window.status_label.text().startswith("Cumple")
    assert "Disposición" not in window.status_label.text()  # a strength governs
    assert "combinaciones calculadas" in window.log.toPlainText()
    texts, stack = [], [window.tree.topLevelItem(0)]
    while stack:
        node = stack.pop()
        texts.append(node.text(0))
        stack += [node.child(k) for k in range(node.childCount())]
    assert any(re.match(r"\S+: ratio máx\.", t) for t in texts)


def test_fields_follow_the_configuration(window):
    add(window)
    data = window.bc.data
    on = enabled(data)
    assert on[("bolts", "gage")] and not on[("cap_plate",)] and not on[("stiffeners", "use")]
    assert not on[("stiffeners", "width")] and "Atiezadores" not in pages_used(data)
    assert on[("brace", "strength")]
    window.bc.update(("brace", "use"), False)
    assert not enabled(window.bc.data)[("brace", "strength")]
    assert "No cumple" not in window.status_label.text()  # not solved yet
    window.bc.update(("configuration",), "welded")
    on = enabled(window.bc.data)
    assert on[("cap_plate",)] and on[("plate", "weld_size")] and not on[("bolts", "gage")]
    window.bc.update(("cap_plate",), False)
    assert not enabled(window.bc.data)[("plate", "length")]
    window.bc.update(("stiffeners", "use"), True)
    assert enabled(window.bc.data)[("stiffeners", "flange_weld")]


def test_numbers_get_their_unit(window):
    add(window)
    form = window.bc.forms["Sujeción lateral"]
    for path, typed, stored in ((("brace", "strength"), "18", "18 kN"),
                                (("brace", "stiffness"), "6 kN/mm", "6 kN/mm"),
                                (("beam_side", "Cd"), "2", "2")):
        edit = form.widgets[path]
        edit.setText(typed)
        edit.editingFinished.emit()
        block, key = path
        assert window.bc.data[block][key] == stored
    assert window.bc.error == ""
    assert window.bc.connection().brace.stiffness == pytest.approx(6000.0)


def test_unrestrained_support_and_bad_data(window):
    add(window)
    window.bc.update(("brace", "use"), False)
    window.solve_bc()
    assert "No cumple" in window.status_label.text()
    window.bc.update(("bolts", "spacing"), "5 in")
    assert "no válidos" in window.bc.status()[0]


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    assert {c["type"] for c in window.state.connections()} == {bp.TYPE}
    window.set_mode(bp.TYPE, 0)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_bc_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html and "esquemas/vc_sujecion.png" in html
    assert (path.parent / "esquemas" / "vc_sujecion.png").exists()
    assert window.export_bc_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_bc_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_every_field_names_a_section_of_topic_21():
    spanish = next(text for name, text in _files("es") if name.startswith("21"))
    known = headings(spanish)
    for page, fields in PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    assert set(BCForm.SECTIONS.values()) <= set(known)
    english = next(text for name, text in _files("en") if name.startswith("21"))
    assert len(headings(english)) == len(known)
    assert find_section("21", "Sujeción lateral", "en")[1] == "Lateral restraint"


def test_f1_on_a_brace_field(window, monkeypatch):
    add(window)
    window.show_bc_page("Sujeción lateral")
    widget = window.bc.forms["Sujeción lateral"].widgets[("brace", "strength")]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Viga continua sobre columna"
    assert section == "Sujeción lateral"


def test_help_figures_exist():
    root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("21"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 3
        assert all((root / f).exists() for f in figures)


def test_tree_clicks(window):
    add(window)
    window._bc_tree_clicked("bc_page", (0, "Sujeción lateral"))
    assert window.properties.currentWidget() is window.bc.pages["Sujeción lateral"]
    window._bc_tree_clicked("bc_loads", 0)
    assert window.central.currentWidget() is window.bc.combinations
