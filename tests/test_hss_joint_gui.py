# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the HSS truss joints and their F1 help, without OpenGL."""

import os
import re
import shutil
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import hss_joint_project as hj  # noqa: E402
from openfemconex.gui.connection_picker import ConnectionPicker, type_family  # noqa: E402
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.hss_joint_panel import PAGES, HJForm, enabled, pages_used  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "nudos_armadura_hss.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    w.fem_solves = []
    monkeypatch.setattr(w, "_solve_hj_fem", lambda: w.fem_solves.append(1))
    return w


def add(window, kind="tube_joint_k_gap"):
    index = window.state.add_connection(kind)
    window.set_mode(hj.TYPE, index)
    return index


def test_picker_family(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in hj.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert type_family(kind) == "Nudos de armadura"


def test_new_connections_and_shared_stages(window):
    i, j = add(window), add(window, "tube_joint_ty")
    conns = window.state.connections()
    assert (conns[i]["name"], conns[j]["name"]) == ("NA-1", "NA-2")
    assert window.ribbons.currentWidget() is window.hj_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.hj_ribbon._names)
    assert window.hj.error == ""
    calls = []
    window.solve_hj = lambda: calls.append("hj")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["hj"]


@pytest.mark.parametrize("kind", hj.KINDS)
def test_solve_fills_checks_tree_and_status(window, kind):
    add(window, kind)
    window.solve_hj()
    assert window.hj.checks.rowCount() > 20
    text = window.status_label.text()
    assert text.startswith("Cumple") and "Límite" not in text
    assert "2 combinaciones calculadas" in window.log.toPlainText()
    texts, stack = [], [window.tree.topLevelItem(0)]
    while stack:
        node = stack.pop()
        texts.append(node.text(0))
        stack += [node.child(k) for k in range(node.childCount())]
    assert any(re.match(r"\S+: ratio máx\.", t) for t in texts)


def test_out_of_limits_is_an_error(window):
    add(window, "tube_joint_ty")
    window.hj.update(("branch_1", "section"), "HSS2X2X1/4")  # β = 0.2/0.25
    window.hj.update(("chord", "section"), "HSS12X12X1/2")
    window.hj.update(("cases",), [{"name": "D", "type": "D", "N1": "1 kN"}])
    window.solve_hj()
    assert window.status_label.text().startswith("No cumple")
    assert "Límite de aplicación" in window.status_label.text()
    assert "fuera de los límites" in window.log.toPlainText()


def test_fields_follow_the_configuration(window):
    add(window)
    on = enabled(window.hj.data)
    assert on[("noding", "gap")] and not on[("noding", "overlap")] and not on[("lean",)]
    assert on[("branch_2", "angle")] and not on[("branch_2", "section")]
    window.hj.update(("noding", "by"), "eccentricity")
    on = enabled(window.hj.data)
    assert on[("noding", "eccentricity")] and not on[("noding", "gap")]
    window.hj.update(("configuration",), "ty")
    on = enabled(window.hj.data)
    assert on[("lean",)] and not on[("branch_2", "angle")] and not on[("noding", "by")]
    assert pages_used(window.hj.data) == ["Nudo y cordón", "Diagonal 1"]


def test_load_columns_follow_the_joint(window):
    add(window)
    hidden = window.hj.combinations.source.hidden
    assert hidden() == {"Mi1", "Mo1", "Mi2", "Mo2"}
    window.hj.update(("configuration",), "x")
    assert hidden() == {"F0"}
    window.hj.update(("configuration",), "ty")
    assert hidden() == {"N2", "Mi2", "Mo2"}
    assert window.hj.combinations.combos.isColumnHidden(3 + hj.CASE_KEYS.index("N2"))


def test_second_branch_starts_from_the_first(window):
    add(window)
    form = window.hj.forms["Diagonal 2"]
    window.hj.update(("branch_1", "section"), "HSS4X4X1/4")
    window.hj.update(("branch_2", "angle"), 90.0)
    assert form.widgets[("branch_2", "section")].currentText() == "HSS4X4X1/4"
    form.widgets[("branch_2", "same")].setChecked(False)
    block = window.hj.data["branch_2"]
    assert (block["section"], block["angle"], block["same"]) == ("HSS4X4X1/4", 90.0, False)


def test_pages_show_the_geometry_and_the_errors(window):
    add(window)
    info = window.hj.forms["Separación o traslape"].info
    assert "Excentricidad e" in info.text() and "e/H = 0.07" in info.text()
    window.hj.update(("branch_1", "angle"), 25.0)
    assert "25°" in info.text()
    window.hj.update(("chord", "section"), "HSS4X4X1/4")
    assert "más ancha que el cordón" in info.text()
    assert "no válidos" in window.hj.status()[0]


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    assert {c["type"] for c in window.state.connections()} == {hj.TYPE}
    window.set_mode(hj.TYPE, 0)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_hj_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html and "esquemas/hj_geometria.png" in html
    assert (path.parent / "esquemas" / "hj_geometria.png").exists()
    assert window.export_hj_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_hj_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_every_field_names_a_section_of_topic_19():
    known = headings(next(text for name, text in _files("es") if name.startswith("19")))
    for page, fields in PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    assert set(HJForm.SECTIONS.values()) <= set(known)
    english = next(text for name, text in _files("en") if name.startswith("19"))
    assert len(headings(english)) == len(known)
    assert find_section("19", "Soldadura", "en")[1] == "Weld"


def test_f1_on_the_gap(window, monkeypatch):
    add(window)
    window.show_hj_page("Separación o traslape")
    widget = window.hj.forms["Separación o traslape"].widgets[("noding", "gap")]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Nudos de armadura HSS"
    assert section == "Separación, traslape y excentricidad"


def test_help_figures_exist():
    root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("19"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 6
        assert all((root / f).exists() for f in figures)


def test_tree_clicks(window):
    add(window)
    window._hj_tree_clicked("hj_page", (0, "Diagonal 1"))
    assert window.properties.currentWidget() is window.hj.pages["Diagonal 1"]
    window._hj_tree_clicked("hj_loads", 0)
    assert window.central.currentWidget() is window.hj.combinations


def test_solve_runs_calculix_only_where_it_has_a_model(window):
    add(window, "tube_joint_x")
    assert window.hj.curve_runs() == ["axial.compression", "moment.ip", "moment.op"]
    window.solve_hj()
    assert window.fem_solves == [1]
    add(window, "tube_joint_k_gap")
    assert window.hj.curve_runs() == ["axial.compression"]
    add(window, "tube_joint_k_overlap")
    assert window.hj.curve_runs() == []
    assert not window.hj.forms["Identificación"].widgets[("curves",)].isEnabled()
    window.solve_hj()
    assert window.fem_solves == [1]
    text = window.log.toPlainText()
    assert "Los nudos K y N con traslape todavía no tienen modelo CalculiX" in text


def test_results_of_the_model_reach_the_window(window, tmp_path, monkeypatch):
    from openfemconex.hj_curves import HJCurve
    from test_hss_joint_fem import fake_side

    add(window, "tube_joint_ty")
    monkeypatch.setattr(window.hj, "fem_dir", lambda: tmp_path)
    window.solve_hj()
    side = fake_side(window.hj.connection(), "LRFD-2")
    window._hj_combo_done("LRFD-2", [side])
    assert "FEM: indentación" in window.log.toPlainText()
    assert window.status_label.text().startswith("No cumple")
    assert window.hj_fem_box.count() == 1
    points = [(0.0, 0.0), (0.002, 10e6), (0.02, 20e6), (0.05, 25e6)]
    window._hj_curves_done("moment.ip", [HJCurve(
        "moment.ip", points, [0.0, 0.004, 0.02, 0.05], [0.0, 0.0, 0.01, 0.03], 18e6, 1e12, True)])
    assert "Curva momento-giro en el plano: 3 puntos" in window.log.toPlainText()
    window.show_hj_curves()
    assert (tmp_path / "curva_plano.png").exists()
    page = window.hj.report_html(fem_figures=window._hj_fem_figures(tmp_path))
    assert "curva_plano.png" in page and "Modelo CalculiX" in page
    window.solve_hj()
    assert window.hj.curves == []


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_one_combination(qtbot, monkeypatch, tmp_path):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    add(w, "tube_joint_ty")
    w.hj.data["curves"] = False
    w.state.settings.fast = True
    monkeypatch.setattr(w.hj, "fem_dir", lambda: tmp_path)
    first = w.hj.combinations.selected()[0]
    monkeypatch.setattr(w.hj.combinations, "selected", lambda: [first])
    w.solve_hj()
    qtbot.waitUntil(lambda: w.hj_worker is None, timeout=600_000)
    assert len(w.hj.fem_sides()) == 1
    assert "convergió" in w.log.toPlainText()
