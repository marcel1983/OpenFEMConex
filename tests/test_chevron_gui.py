# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the chevron braces and its F1 help, without OpenGL."""

import os
import re
import shutil
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import chevron_project as cp  # noqa: E402
from openfemconex.gui.chevron_panel import PAGES, CHForm, enabled, pages_used  # noqa: E402
from openfemconex.gui.connection_picker import (  # noqa: E402
    ConnectionPicker,
    families,
    type_family,
)
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "arriostres_chevron.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    w.fem_solves = []
    monkeypatch.setattr(w, "_solve_ch_fem", lambda: w.fem_solves.append(1))
    return w


def add(window, kind="chevron_inverted"):
    index = window.state.add_connection(kind)
    window.set_mode(cp.TYPE, index)
    return index


def test_picker_family(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in cp.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert type_family(kind) == "Arriostres"
    names = [name for name, _ in families()]
    assert len(names) == len(set(names))


def test_new_connections_and_shared_stages(window):
    i, j = add(window), add(window, "chevron_x")
    conns = window.state.connections()
    assert (conns[i]["name"], conns[j]["name"]) == ("CH-1", "CH-2")
    assert conns[j]["configuration"] == "x"
    assert window.ribbons.currentWidget() is window.ch_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.ch_ribbon._names)
    assert window.ch.error == ""
    calls = []
    window.solve_ch = lambda: calls.append("ch")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["ch"]


@pytest.mark.parametrize("kind", cp.KINDS)
def test_solve_fills_checks_tree_and_status(window, kind):
    add(window, kind)
    window.solve_ch()
    assert window.ch.results[0].combo.name == "Disposición de pernos"
    assert window.ch.checks.rowCount() > 100
    assert "Cumple" in window.status_label.text()
    assert "6 combinaciones calculadas" in window.log.toPlainText()
    item = window.tree.topLevelItem(0)
    texts, stack = [], [item]
    while stack:
        node = stack.pop()
        texts.append(node.text(0))
        stack += [node.child(k) for k in range(node.childCount())]
    assert any(re.match(r"\S+: ratio máx\.", t) for t in texts)


def test_fields_pages_and_loads_follow_the_configuration(window):
    add(window)
    data = window.ch.data
    assert "Cartela inferior" in pages_used(data) and "Cartela superior" not in pages_used(data)
    assert window.ch.combinations.source.hidden() == {"Pur", "Pul"}
    on = enabled(data)
    assert on[("lower_right", "weld")] and not on[("lower_left", "weld")]
    assert on[("lower_left", "same")] and not on[("stiffeners", "use")]
    assert not on[("bolts", "spacing")] and not on[("lower_gusset", "zone")]
    window.ch.update(("configuration",), "x")
    assert window.ch.combinations.source.hidden() == set()
    window.ch.update(("method",), "concentrated")
    on = enabled(window.ch.data)
    assert on[("upper_gusset", "zone")] and on[("stiffeners", "use")]
    assert not on[("stiffeners", "width")] and "Atiezadores" in pages_used(window.ch.data)
    window.ch.update(("stiffeners", "use"), True)
    on = enabled(window.ch.data)
    assert on[("stiffeners", "width")] and not on[("upper_gusset", "zone")]
    window.ch.update(("method",), "uniform")
    assert window.ch.error == ""
    window.ch.update(("lower_gusset", "to_beam"), "angles")
    on = enabled(window.ch.data)
    assert on[("bolts", "spacing")] and not on[("lower_gusset", "beam_weld")]
    window.ch.update(("member", "span"), "")
    assert window.ch.combinations.source.hidden() == {"M", "N"}
    assert not enabled(window.ch.data)[("member", "Lb")]
    assert window.ch.error == ""


def test_w_brace_pages(window):
    add(window)
    page, left = "Piezas del W inferior derecho", "Piezas del W inferior izquierdo"
    assert page not in pages_used(window.ch.data)
    window.ch.update(("lower_gusset", "right_edge"), "26 in")
    window.ch.update(("lower_right", "tip"), "30 in")
    window.ch.set_brace_kind("lower_right", "w_flanges")
    assert window.ch.error == ""
    data = window.ch.data
    assert data["lower_right"]["section"] == "W10X33"
    assert page in pages_used(data) and left not in pages_used(data)
    on = enabled(data)
    assert on[("lower_right", "w_section")] and not on[("lower_right", "w_part")]
    assert not on[("lower_left", "w_section")] and not on[("lower_right", "weld")]
    window.show_ch_page(page)
    assert window.ch.forms[page].widgets[("lower_right", "w_section")].currentText() == "L4X4X1/2"
    # a brace that repeats the other one shows its parts, and copies them when released
    form = window.ch.forms[left]
    assert form.widgets[("lower_left", "w_section")].currentText() == "L4X4X1/2"
    window.ch.forms["Arriostre inferior izquierdo"].widgets[("lower_left", "same")] \
        .setChecked(False)
    assert left in pages_used(window.ch.data)
    window.ch.set_brace_kind("lower_left", "w_web")
    window.ch.set_w_part("lower_left", "angles")
    assert window.ch.data["lower_left"]["w_section"].startswith("L3X3")
    assert window.ch.data["lower_right"]["w_section"] == "L4X4X1/2"
    assert window.ch.error == ""


def test_left_brace_repeats_the_right_one_until_released(window):
    add(window)
    window.ch.update(("lower_right", "tip"), "22 in")
    left = window.ch.forms["Arriostre inferior izquierdo"]
    assert left.widgets[("lower_left", "tip")].text() == "22 in"
    left.widgets[("lower_left", "same")].setChecked(False)
    assert window.ch.data["lower_left"]["tip"] == "22 in"
    assert not window.ch.data["lower_left"]["same"]
    window.ch.set_brace_kind("lower_left", "double_angle")
    assert window.ch.error == ""
    assert window.ch.data["lower_right"]["kind"] == "hss"
    left.widgets[("lower_left", "same")].setChecked(True)
    assert window.ch.data["lower_left"]["same"] is True
    joint = window.ch.connection()
    assert joint.lower.left.section == joint.lower.right.section


def test_bad_layout_and_bad_data(window):
    add(window)
    window.ch.update(("lower_gusset", "beam_weld"), "1/8 in")
    window.solve_ch()
    assert "No cumple" in window.status_label.text()
    window.ch.update(("beam",), "HSS8X8X1/2")
    assert "no válidos" in window.ch.status()[0]


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    conns = window.state.connections()
    assert {c["type"] for c in conns} == {cp.TYPE}
    window.set_mode(cp.TYPE, 0)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_ch_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html and "esquemas/ch_efecto.png" in html
    assert (path.parent / "esquemas" / "ch_efecto.png").exists()
    assert window.export_ch_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_ch_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_every_field_names_a_section_of_topic_17():
    spanish = next(text for name, text in _files("es") if name.startswith("17"))
    known = headings(spanish)
    for page, fields in PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    assert set(CHForm.SECTIONS.values()) <= set(known)
    english = next(text for name, text in _files("en") if name.startswith("17"))
    assert len(headings(english)) == len(known)
    assert find_section("17", "Cartela", "en")[1] == "Gusset"


def test_f1_on_a_gusset_field(window, monkeypatch):
    add(window)
    window.show_ch_page("Cartela inferior")
    widget = window.ch.forms["Cartela inferior"].widgets[("lower_gusset", "work_point")]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Arriostres en chevrón"
    assert section == "Cómo viaja la fuerza"


def test_help_figures_exist():
    root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("17"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 5
        assert all((root / f).exists() for f in figures)


def test_tree_clicks(window):
    add(window)
    window._ch_tree_clicked("ch_page", (0, "Cartela inferior"))
    assert window.properties.currentWidget() is window.ch.pages["Cartela inferior"]
    window._ch_tree_clicked("ch_loads", 0)
    assert window.central.currentWidget() is window.ch.combinations


def test_solve_runs_calculix_and_the_curves(window):
    add(window)
    assert window.ch.curve_runs() == ["lower.right"]
    window.solve_ch()
    assert window.fem_solves == [1]
    window.ch.data["curves"] = False
    assert window.ch.curve_runs() == []


def test_results_of_the_curves_reach_the_window(window, tmp_path, monkeypatch):
    from openfemconex.ar_curves import ARCurve

    add(window)
    monkeypatch.setattr(window.ch, "fem_dir", lambda: tmp_path)
    window.solve_ch()
    points = [(0.0, 0.0), (0.5, 700e3), (1.0, 1200e3), (1.5, 1400e3)]
    window._ch_curves_done("lower.right", [
        ARCurve(key, points, [0.0] * 4, [0, .5, .9, 1.1], 1400e3, True, sideways=[0.1])
        for key in ("lower.left.compression", "lower.right.tension")])
    assert sorted(c.key for c in window.ch.curves) == ["lower.left.compression",
                                                       "lower.right.tension"]
    assert "puntos; máximo" in window.log.toPlainText()
    window.show_ch_curves()
    assert (tmp_path / "curva_lower.png").exists()
    page = window.ch.report_html(fem_figures=window._ch_fem_figures(tmp_path))
    assert "curva_lower.png" in page
    window.solve_ch()
    assert window.ch.curves == []


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_one_combination(qtbot, monkeypatch, tmp_path):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    add(w)
    w.ch.data["curves"] = False
    w.state.settings.fast = True
    monkeypatch.setattr(w.ch, "fem_dir", lambda: tmp_path)
    first = w.ch.combinations.selected()[0]
    monkeypatch.setattr(w.ch.combinations, "selected", lambda: [first])
    w.solve_ch()
    qtbot.waitUntil(lambda: w.ch_worker is None or w.ch_worker.isFinished(), timeout=600_000)
    qtbot.waitUntil(lambda: any(c.fem for c in w.ch.results), timeout=10_000)
    path = w.generate_ch_report()
    assert "Verificaciones con demandas del FEM" in Path(path).read_text(encoding="utf-8")


def test_seismic_page_and_results(window):
    index = add(window)
    data = window.state.connections()[index]
    on = enabled(data)
    assert not on["seismic", "clearance"] and not on["seismic", "limited_beam"]
    data["cases"][-1].update(name="E", type="E")
    data["combinations"].update(SDS=1.0, omega0=2.0)
    data["lower_right"]["length"] = "3.6 m"
    data["seismic"]["system"] = "SCBF"
    on = enabled(data)
    assert on["seismic", "clearance"] and on["seismic", "limited_beam"]
    assert pages_used(data)[-1] == "Sismo"
    window.set_mode(cp.TYPE, index)
    window.solve_ch()
    names = [r.combo.name for r in window.ch.results]
    assert names[:2] == ["Disposición de pernos", "AISC 341-22"]
    assert any(n.endswith("SCBF-b") for n in names)
