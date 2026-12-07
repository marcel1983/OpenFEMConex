# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the truss support on an HSS column and its F1 help, without OpenGL."""

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import truss_project as trp  # noqa: E402
from openfemconex.gui.connection_picker import ConnectionPicker  # noqa: E402
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "apoyo_armadura.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    monkeypatch.setattr(w, "_solve_tr_fem", lambda: None)  # no CalculiX in these tests
    return w


def add_truss(window):
    index = window.state.add_connection(trp.KIND)
    window.set_mode(trp.TYPE, index)
    return index


def walk(item, texts):
    texts.append(item.text(0))
    for i in range(item.childCount()):
        walk(item.child(i), texts)
    return texts


def test_picker_offers_the_truss_support(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    assert picker.buttons[trp.KIND].isEnabled()


def test_new_truss_support_and_shared_stages(window):
    i = add_truss(window)
    conn = window.state.connections()[i]
    assert (conn["name"], conn["type"]) == ("AA-1", trp.TYPE)
    assert window.ribbons.currentWidget() is window.tr_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.tr_ribbon._names)
    assert window.tr.error == ""
    calls = []
    window.solve_tr = lambda: calls.append("tr")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["tr"]


def test_solve_fills_checks_tree_and_status(window):
    add_truss(window)
    window.solve_tr()
    assert window.tr.results[0].combo.name == "Disposición de pernos"
    assert window.tr.checks.rowCount() > 30
    assert "Cumple" in window.status_label.text()
    assert "combinaciones calculadas" in window.log.toPlainText()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any("Apoyo de armadura en columna HSS" in t for t in texts)
    assert any(t.startswith("Disposición de pernos: ratio máx.") for t in texts)


def test_member_pages_switch_members_and_load_columns(window):
    add_truss(window)
    source = window.tr.combinations.source
    assert "MO_N" in source.hidden() and "CS_N" not in source.hidden()
    form = window.tr.forms["Montante"]
    assert not form.toggle.isChecked()
    form.toggle.setChecked(True)
    assert window.state.connections()[0]["members"]["vertical"]["section"] == "2L6X6X3/8"
    assert "MO_N" not in source.hidden() and window.tr.error == ""
    diag = window.tr.forms["Diagonal"]
    diag.toggle.setChecked(False)
    assert window.state.connections()[0]["members"]["diagonal"] is None
    assert "D_N" in source.hidden()
    window.tr.update(("members", "top_chord", "section"), "2L8X8X1/2")
    assert window.tr.connection().member("top_chord").area > 9000


def test_stiffener_toggle_and_bad_layout(window):
    add_truss(window)
    form = window.tr.forms["Atiezadores"]
    assert form.toggle.isChecked()
    form.toggle.setChecked(False)
    assert window.state.connections()[0]["stiffener"] is None
    assert window.tr.connection().column.stiffener is None
    window.tr.update(("bolts", "pitch"), "60 mm")
    window.solve_tr()
    assert not window.tr.results[0].ok
    assert "No cumple" in window.status_label.text()


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    assert [c["type"] for c in window.state.connections()] == [trp.TYPE] * 3
    window.set_mode(trp.TYPE, 1)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_tr_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html and "esquemas/armadura_fuerzas.png" in html
    assert (path.parent / "esquemas" / "armadura_fuerzas.png").exists()
    assert window.export_tr_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_tr_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_every_field_names_a_section_of_topic_11():
    from openfemconex.gui import truss_panel

    spanish = next(text for name, text in _files("es") if name.startswith("11"))
    known = headings(spanish)
    for page, fields in truss_panel.PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    for section in truss_panel.TRForm.SECTIONS.values():
        assert section in known
    english = next(text for name, text in _files("en") if name.startswith("11"))
    assert len(headings(english)) == len(known)
    assert find_section("11", "Atiezadores", "en")[1] == "Stiffeners"


def test_f1_on_a_truss_field(window, monkeypatch):
    add_truss(window)
    window.show_tr_page("Atiezadores")
    widget = window.tr.forms["Atiezadores"].widgets[("stiffener", "wall_leg")]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Apoyo de armadura en columna HSS o W"
    assert section == "Atiezadores"


def test_help_figures_exist():
    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("11"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert figures
        root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
        for f in figures:
            assert (root / f).exists(), f


def test_solve_runs_calculix_on_the_ticked_combinations(window, qtbot, monkeypatch):
    """Resolver hands the ticked combinations to truss_fem (here a stand-in) and lists the
    solved ones in Análisis › Resultados; the report puts the FEM first."""
    from openfemconex import truss_fem
    from openfemconex.gui import truss_window as trw
    from openfemconex.gui.truss_window import TrussWindow

    add_truss(window)
    conn, geometry = trp.fem_connection(window.tr.data, window.state.units)
    m = truss_fem.build_model(conn, geometry, size=80.0)
    calls = []

    def solver(pair, combo, out, **kwargs):
        calls.append(combo.name)
        n = len(m.bolts)
        res = truss_fem.FemResult(True, 1.0, [50e3] * n, [5e3] * n,
                                  {"column": 0.001, "column_plate": 0.0, "truss_plate": 0.0,
                                   "stiffeners": 0.0}, [(0.0, 0.0, 0.0)] * len(m.welds))
        return [truss_fem.FemSide("apoyo", combo.name, res, m,
                                  truss_fem.fem_checks(pair[0], res, m, combo=combo.name))]

    monkeypatch.setattr(truss_fem, "solve_combination", solver)
    monkeypatch.setattr(trw, "find_ccx", lambda path=None: "ccx")
    monkeypatch.setattr(window, "_solve_tr_fem", lambda: TrussWindow._solve_tr_fem(window))
    window.solve_tr()
    qtbot.waitUntil(lambda: getattr(window, "tr_worker", None) is None, timeout=300_000)
    assert calls and set(calls) <= {c.name for c in window.tr.combination_list()}
    assert window.tr_fem_box.count() == len(calls)
    assert window.tr_solve_button.isEnabled()
    ids = {c.id for r in window.tr.results for c in r.all_checks}
    assert "truss.fem_bolt_tension" in ids
    html = window.tr.report_html(help_figures=False, picture=False)
    assert "Modelo CalculiX" in html


def test_w_column_type(window, qtbot):
    """The W column type from the picker: its own template, the column plate and the
    stiffeners off, the end-of-column option on, and it solves."""
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    assert picker.buttons[trp.KIND_W].isEnabled()
    index = window.state.add_connection(trp.KIND_W)
    window.set_mode(trp.TYPE, index)
    conn = window.state.connections()[index]
    assert conn["column"] == "W14X132" and conn["type"] == trp.TYPE
    assert window.tr.connection().is_w
    plate = window.tr.forms["Placa de columna"]
    assert not any(w.isEnabled() for w in plate.widgets.values())
    stiff = window.tr.forms["Atiezadores"]
    assert not stiff.toggle.isEnabled()
    column = window.tr.forms["Columna"]
    assert column.widgets[("column_near_end",)].isEnabled()
    assert not column.widgets[("process",)].isEnabled()
    window.solve_tr()
    assert window.tr.results[0].combo.name == "Disposición de pernos"
    assert "Cumple" in window.status_label.text()


def test_curve_field_and_report(window, tmp_path):
    """The curve is ticked in Identificación; a solved curve goes to the report and to
    its window."""
    from openfemconex import truss_fem

    add_truss(window)
    form = window.tr.forms["Identificación"]
    assert not form.widgets[("curve_combination",)].isEnabled()
    window.tr.update(("curve",), True)
    form.refresh(window.tr.data)
    assert form.widgets[("curve_combination",)].isEnabled()
    window.solve_tr()
    curve = truss_fem.TrussCurve("LRFD-2", 100e6, [(0.0, 0.0), (0.001, 100e6), (0.003, 200e6)],
                                 [0.0, 1e3, 2e3], 400e3, True, 2.0)
    window.tr.set_curve(curve)
    window.show_tr_curve()
    assert window._curve_dialog.isVisible()
    window.state.path = tmp_path / "p.ocnx"
    html = window.generate_tr_report().read_text(encoding="utf-8")
    assert "Curva momento-giro" in html and "curva_momento_giro.png" in html
