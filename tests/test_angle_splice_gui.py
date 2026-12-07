# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the bolted angle splice and its F1 help, without OpenGL."""

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import angle_splice_project as asp  # noqa: E402
from openfemconex.gui.connection_picker import ConnectionPicker, type_family  # noqa: E402
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "empalmes_angulares.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    monkeypatch.setattr(w, "_solve_ang_fem", lambda: None)  # no CalculiX in these tests
    return w


def add(window, kind=asp.KIND_2L):
    index = window.state.add_connection(kind)
    window.set_mode(asp.TYPE, index)
    return index


def walk(item, texts):
    texts.append(item.text(0))
    for i in range(item.childCount()):
        walk(item.child(i), texts)
    return texts


def test_picker_offers_both_types_in_splices(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in asp.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert type_family(kind) == "Empalmes"


def test_new_splices_and_shared_stages(window):
    i = add(window)
    j = add(window, asp.KIND_L)
    conns = window.state.connections()
    assert (conns[i]["name"], conns[j]["name"]) == ("EA-1", "EA-2")
    assert conns[j]["configuration"] == "both_legs"
    assert window.ribbons.currentWidget() is window.ang_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.ang_ribbon._names)
    assert window.ang.error == ""
    calls = []
    window.solve_ang = lambda: calls.append("ang")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["ang"]


def test_solve_fills_checks_tree_and_status(window):
    add(window)
    window.solve_ang()
    assert window.ang.results[0].combo.name == "Disposición de pernos"
    assert window.ang.checks.rowCount() > 30
    assert "Cumple" in window.status_label.text()
    assert "combinaciones calculadas" in window.log.toPlainText()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any("Empalme de angular doble pernado" in t for t in texts)
    assert any(t.startswith("LE1: ratio máx.") for t in texts)


def test_configuration_enables_its_fields(window):
    add(window)
    forms = window.ang.forms
    assert forms["Angulares"].widgets[("back_gap",)].isEnabled()
    assert not forms["Empalme"].widgets[("splice_angle",)].isEnabled()
    window.ang.update(("configuration",), "double_nested")
    assert forms["Empalme"].widgets[("splice_angle",)].isEnabled()
    assert not forms["Ala vertical"].widgets[("v", "thickness")].isEnabled()
    window.ang.update(("configuration",), "one_leg")
    assert not forms["Angulares"].widgets[("back_gap",)].isEnabled()
    assert not forms["Ala vertical"].widgets[("v", "rows")].isEnabled()
    assert forms["Ala horizontal"].widgets[("h", "rows")].isEnabled()
    window.ang.update(("h", "lines"), 1)
    assert not forms["Ala horizontal"].widgets[("h", "gage2")].isEnabled()


def test_bad_layout_and_bad_data(window):
    add(window)
    window.ang.update(("v", "spacing"), "30 mm")
    window.solve_ang()
    assert "No cumple" in window.status_label.text()
    window.ang.update(("angle_a",), "W10X49")
    assert window.ang.error
    assert "no válidos" in window.ang.status()[0]


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    assert [c["type"] for c in window.state.connections()] == [asp.TYPE] * 3
    window.set_mode(asp.TYPE, 0)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_ang_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html
    assert "esquemas/angulares_configuraciones.png" in html
    assert (path.parent / "esquemas" / "angulares_fuerzas.png").exists()
    assert window.export_ang_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_ang_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_every_field_names_a_section_of_topic_12():
    from openfemconex.gui import angle_splice_panel

    spanish = next(text for name, text in _files("es") if name.startswith("12"))
    known = headings(spanish)
    for page, fields in angle_splice_panel.PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    for section in angle_splice_panel.ASForm.SECTIONS.values():
        assert section in known
    english = next(text for name, text in _files("en") if name.startswith("12"))
    assert len(headings(english)) == len(known)
    assert find_section("12", "Pernos de cada ala", "en")[1] == "Bolts of each leg"


def test_f1_on_an_angle_splice_field(window, monkeypatch):
    add(window)
    window.show_ang_page("Ala vertical")
    widget = window.ang.forms["Ala vertical"].widgets[("v", "gage")]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Empalme de angulares sencillos y dobles"
    assert section == "Pernos de cada ala"


def test_help_figures_exist():
    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("12"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 2
        root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
        for f in figures:
            assert (root / f).exists(), f


def test_tree_click_opens_the_leg_page(window):
    add(window)
    window._ang_tree_clicked("ang_page", (0, "Ala horizontal"))
    assert window.properties.currentWidget() is window.ang.pages["Ala horizontal"]
    window._ang_tree_clicked("ang_loads", 0)
    assert window.central.currentWidget() is window.ang.combinations


def test_solve_runs_calculix_on_the_ticked_combinations(window, qtbot, monkeypatch):
    """Resolver hands the ticked combinations to angle_fem (here a stand-in) and lists
    the solved ones in Análisis › Resultados; the report puts the FEM first."""
    from openfemconex import angle_fem
    from openfemconex.gui import angle_splice_window as asw
    from openfemconex.gui.angle_splice_window import AngleSpliceWindow

    add(window)
    m = angle_fem.build_model(window.ang.connection(), fast=True)
    calls = []

    def solver(conn, combo, out, **kwargs):
        calls.append(combo.name)
        n = len(m.bolts)
        res = angle_fem.FemResult(True, 1.0, [33e3] * n, [1.0] * n, 2.0, 0.0, 0.0)
        return [angle_fem.FemSide("empalme", combo.name, res, m,
                                  angle_fem.fem_checks(conn, res, m, combo=combo.name))]

    monkeypatch.setattr(angle_fem, "solve_combination", solver)
    monkeypatch.setattr(asw, "find_ccx", lambda path=None: "ccx")
    monkeypatch.setattr(window, "_solve_ang_fem",
                        lambda: AngleSpliceWindow._solve_ang_fem(window))
    window.solve_ang()
    qtbot.waitUntil(lambda: getattr(window, "ang_worker", None) is None, timeout=300_000)
    assert calls == ["LE1"]
    assert window.ang_fem_box.count() == 1
    assert window.ang_solve_button.isEnabled()
    ids = {c.id for r in window.ang.results for c in r.all_checks}
    assert "angle_splice.fem_v_bolt" in ids
    html = window.ang.report_html(help_figures=False, picture=False)
    assert "Modelo CalculiX" in html


def test_curve_ticked_runs_alongside_the_combinations(window, qtbot, monkeypatch):
    """With "curve" ticked, Resolver also solves the force-elongation curve (here a
    stand-in); it goes to the editor, the report and the N-δ dialog."""
    from openfemconex import angle_fem
    from openfemconex.gui import angle_splice_window as asw
    from openfemconex.gui.angle_splice_window import AngleSpliceWindow

    add(window, asp.KIND_L)
    window.ang.data["curve"] = True
    window.ang.combinations.selected = lambda: []  # only the curve
    curve = angle_fem.AngleCurve([(0.0, 0.0), (1.0, 120e3), (6.0, 300e3)],
                                 [0.0, 1.0, 9.0], 360e3, 1.0e6, 150.0, True)
    calls = []

    def fake(conn, out, **kwargs):
        calls.append(out)
        return curve

    monkeypatch.setattr(angle_fem, "force_elongation", fake)
    monkeypatch.setattr(asw, "find_ccx", lambda path=None: "ccx")
    monkeypatch.setattr(window, "_solve_ang_fem",
                        lambda: AngleSpliceWindow._solve_ang_fem(window))
    window.solve_ang()
    qtbot.waitUntil(lambda: getattr(window, "ang_worker", None) is None, timeout=300_000)
    assert len(calls) == 1 and window.ang.curve is curve
    assert "Curva fuerza-alargamiento" in window.log.toPlainText()
    html = window.ang.report_html(help_figures=False, picture=False)
    assert angle_fem.CURVE in html and "rotura del primer perno" in html
    window.show_ang_curve()
    assert window._curve_dialog.isVisible()
