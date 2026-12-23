# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the truss joints with a gusset and their F1 help, without OpenGL."""

import os
import re
import shutil
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import gusset_joint_project as gj  # noqa: E402
from openfemconex.gui.connection_picker import ConnectionPicker, type_family  # noqa: E402
from openfemconex.gui.gusset_joint_panel import (  # noqa: E402
    PAGES,
    GJForm,
    enabled,
    pages_used,
)
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "nudos_armadura_cartela.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    w.fem_solves = []
    monkeypatch.setattr(w, "_solve_gj_fem", lambda: w.fem_solves.append(1))
    return w


def add(window, kind="plate_joint_angles"):
    index = window.state.add_connection(kind)
    window.set_mode(gj.TYPE, index)
    return index


def test_picker_family(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in gj.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert type_family(kind) == "Nudos de armadura"


def test_new_connections_and_shared_stages(window):
    i, j = add(window), add(window, "plate_joint_hss")
    conns = window.state.connections()
    assert (conns[i]["name"], conns[j]["name"]) == ("NC-1", "NC-2")
    assert window.ribbons.currentWidget() is window.gj_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.gj_ribbon._names)
    assert window.gj.error == ""
    calls = []
    window.solve_gj = lambda: calls.append("gj")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["gj"]


@pytest.mark.parametrize("kind", gj.KINDS)
def test_solve_fills_checks_tree_and_status(window, kind):
    add(window, kind)
    window.solve_gj()
    assert window.gj.checks.rowCount() > 30
    assert window.status_label.text().startswith("Cumple")
    assert "2 combinaciones calculadas" in window.log.toPlainText()
    texts, stack = [], [window.tree.topLevelItem(0)]
    while stack:
        node = stack.pop()
        texts.append(node.text(0))
        stack += [node.child(k) for k in range(node.childCount())]
    assert any(re.match(r"\S+: ratio máx\.", t) for t in texts)


def test_tight_bolts_are_an_error(window):
    add(window)
    window.gj.set_member_kind("left", "double_angle")
    window.gj.update(("left", "pitch"), "1 1/2 in")
    window.solve_gj()
    assert window.status_label.text().startswith("No cumple")
    assert "Hay errores en la disposición" in window.log.toPlainText()
    assert "separación mínima de los pernos" in window.status_label.text()


def test_fields_follow_the_kinds(window):
    add(window)
    on = enabled(window.gj.data)
    assert on[("chord", "weld")] and on[("chord", "heel_length")] and not on[("chord", "rows")]
    assert not on[("chord", "throat")] and not on[("chord", "through")] and not on[("lean",)]
    assert on[("left", "weld_heel")] and not on[("left", "rows")]
    assert on[("right", "angle")] and not on[("right", "section")]
    assert not on[("middle", "section")]
    window.gj.update(("chord", "joint"), "bolts")
    on = enabled(window.gj.data)
    assert on[("chord", "rows")] and not on[("chord", "weld")] and not on[("chord", "gage")]
    form = window.gj.forms["Nudo y cordón"]
    box = form.widgets[("chord", "kind")]
    box.setCurrentIndex(box.findData("hss"))
    box.activated.emit(box.currentIndex())
    assert window.gj.data["chord"]["section"].startswith("HSS")
    assert window.gj.error == ""
    assert form.widgets[("chord", "section")].findText("HSS6X6X1/4") >= 0
    assert enabled(window.gj.data)[("chord", "through")]


def test_member_kind_changes_its_section(window):
    add(window)
    window.gj.set_member_kind("left", "hss")
    assert window.gj.data["left"]["section"] == gj.MEMBER_SECTIONS["hss"]
    assert enabled(window.gj.data)[("left", "slot_gap")]
    window.gj.set_member_kind("left", "hss_bolted")
    assert enabled(window.gj.data)[("left", "lap_width")] and window.gj.error == ""


def test_n_joint_frees_the_right_member(window):
    add(window)
    window.gj.update(("left", "section"), "L3X3X1/4")
    window.gj.set_configuration("configuration", "n")
    block = window.gj.data["right"]
    assert block["section"] == "L3X3X1/4" and not block["same"]
    assert enabled(window.gj.data)[("lean",)]
    assert pages_used(window.gj.data) == ["Nudo y cordón", "Cartela al cordón", "Montante",
                                          "Diagonal derecha", "Cartela"]
    assert window.gj.combinations.source.hidden() == {"PL"}
    window.gj.set_configuration("lean", "left")
    assert window.gj.combinations.source.hidden() == {"PR"}
    assert window.gj.combinations.combos.isColumnHidden(3 + gj.CASE_KEYS.index("PR"))


def test_right_member_starts_from_the_left(window):
    add(window)
    form = window.gj.forms["Diagonal derecha"]
    window.gj.update(("left", "section"), "L5X3X3/8")
    window.gj.update(("right", "angle"), 60.0)
    assert form.widgets[("right", "section")].currentText() == "L5X3X3/8"
    form.widgets[("right", "same")].setChecked(False)
    block = window.gj.data["right"]
    assert (block["section"], block["angle"], block["same"]) == ("L5X3X3/8", 60.0, False)


def test_pages_show_the_geometry_and_the_errors(window):
    add(window)
    info = window.gj.forms["Cartela"].info
    assert "Punta de la barra" in info.text() and "Altura de la cartela" in info.text()
    window.gj.update(("left", "angle"), 25.0)
    assert "25°" in info.text()
    window.gj.update(("chord", "section"), "W12X50")
    assert "perfil no válido para el cordón" in info.text()
    assert "no válidos" in window.gj.status()[0]


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    assert {c["type"] for c in window.state.connections()} == {gj.TYPE}
    window.set_mode(gj.TYPE, 0)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_gj_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html and "esquemas/gj_geometria.png" in html
    assert (path.parent / "esquemas" / "gj_geometria.png").exists()
    assert window.export_gj_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_gj_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_every_field_names_a_section_of_topic_20():
    known = headings(next(text for name, text in _files("es") if name.startswith("20")))
    for page, fields in PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    assert set(GJForm.SECTIONS.values()) <= set(known)
    english = next(text for name, text in _files("en") if name.startswith("20"))
    assert len(headings(english)) == len(known)
    assert find_section("20", "Barras", "en")[1] == "Members"


def test_f1_on_the_joint_to_the_chord(window, monkeypatch):
    from PySide6.QtWidgets import QApplication

    add(window)
    window.show_gj_page("Cartela al cordón")
    widget = window.gj.forms["Cartela al cordón"].widgets[("chord", "weld")]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Nudos de armadura con cartela"
    assert section == "Unión de la cartela al cordón"


def test_help_figures_exist():
    root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("20"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 6
        assert all((root / f).exists() for f in figures)


def test_tree_clicks(window):
    add(window)
    window._gj_tree_clicked("gj_page", (0, "Cartela"))
    assert window.properties.currentWidget() is window.gj.pages["Cartela"]
    window._gj_tree_clicked("gj_loads", 0)
    assert window.central.currentWidget() is window.gj.combinations


def test_solve_runs_calculix_and_the_curves(window):
    add(window)
    assert window.gj.curve_runs() == ["left.tension"]
    window.solve_gj()
    assert window.fem_solves == [1]
    window.gj.data["curves"] = False
    assert window.gj.curve_runs() == []


def test_a_chord_of_a_tube_says_that_it_has_no_model(window):
    add(window, "plate_joint_hss")
    MainWindow._solve_gj_fem(window)
    assert "todavía no tiene modelo CalculiX" in window.log.toPlainText()
    assert getattr(window, "gj_worker", None) is None


def test_results_of_the_curves_reach_the_window(window, tmp_path, monkeypatch):
    from openfemconex.ar_curves import ARCurve

    add(window)
    monkeypatch.setattr(window.gj, "fem_dir", lambda: tmp_path)
    window.solve_gj()
    points = [(0.0, 0.0), (0.5, 700e3), (1.0, 1200e3), (1.5, 1400e3)]
    window._gj_curves_done("left.tension", [
        ARCurve(key, points, [0.0] * 4, [0, .5, .9, 1.1], 1400e3, True, sideways=[0.1])
        for key in ("right.compression", "left.tension")])
    assert [c.key for c in window.gj.curves] == ["left.tension", "right.compression"]
    assert "puntos; máximo" in window.log.toPlainText()
    window.show_gj_curves()
    assert (tmp_path / "curva_left.png").exists()
    page = window.gj.report_html(fem_figures=window._gj_fem_figures(tmp_path))
    assert "curva_right.png" in page
    window.solve_gj()
    assert window.gj.curves == []


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_one_combination(qtbot, monkeypatch, tmp_path):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    add(w, "plate_joint_tee")
    w.gj.data["curves"] = False
    w.state.settings.fast = True
    monkeypatch.setattr(w.gj, "fem_dir", lambda: tmp_path)
    first = w.gj.combinations.selected()[0]
    monkeypatch.setattr(w.gj.combinations, "selected", lambda: [first])
    w.solve_gj()
    qtbot.waitUntil(lambda: w.gj_worker is None or w.gj_worker.isFinished(), timeout=600_000)
    qtbot.waitUntil(lambda: any(c.fem for c in w.gj.results), timeout=10_000)
    path = w.generate_gj_report()
    assert "Verificaciones con demandas del FEM" in Path(path).read_text(encoding="utf-8")
