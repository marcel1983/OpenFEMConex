# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the braces at a beam-column joint and its F1 help, without OpenGL."""

import os
import re
import shutil
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import bracing_project as bp  # noqa: E402
from openfemconex.gui.bracing_panel import PAGES, ARForm, enabled, pages_used  # noqa: E402
from openfemconex.gui.connection_picker import ConnectionPicker, type_family  # noqa: E402
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "arriostres_viga_columna.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    # the CalculiX runs have their own tests
    w.fem_solves = []
    monkeypatch.setattr(w, "_solve_ar_fem", lambda: w.fem_solves.append(1))
    return w


def add(window, kind="bracing_plates"):
    index = window.state.add_connection(kind)
    window.set_mode(bp.TYPE, index)
    return index


def walk(item, texts):
    texts.append(item.text(0))
    for i in range(item.childCount()):
        walk(item.child(i), texts)
    return texts


def test_picker_family(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in bp.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert type_family(kind) == "Arriostres"


def test_new_connections_and_shared_stages(window):
    i = add(window)
    j = add(window, "bracing_welded")
    conns = window.state.connections()
    assert (conns[i]["name"], conns[j]["name"]) == ("AR-1", "AR-2")
    assert conns[j]["configuration"] == "welded"
    assert window.ribbons.currentWidget() is window.ar_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.ar_ribbon._names)
    assert window.ar.error == ""
    calls = []
    window.solve_ar = lambda: calls.append("ar")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["ar"]


@pytest.mark.parametrize("kind", bp.KINDS)
def test_solve_fills_checks_tree_and_status(window, kind):
    add(window, kind)
    window.solve_ar()
    assert window.ar.results[0].combo.name == "Disposición de pernos"
    assert window.ar.checks.rowCount() > 100
    assert "Cumple" in window.status_label.text()
    assert "6 combinaciones calculadas" in window.log.toPlainText()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any(re.match(r"\S+: ratio máx\.", t) for t in texts)


def test_fields_follow_the_configuration(window):
    add(window)
    data = window.ar.data
    on = enabled(data)
    assert on[("gusset_link", "weld")] and not on[("gusset_link", "gage")]
    assert not on[("lower", "section")] and not on[("upper_gusset", "column_weld")]
    window.ar.update(("configuration",), "angles")
    on = enabled(window.ar.data)
    assert on[("gusset_link", "gage")] and not on[("gusset_link", "weld")]
    window.ar.update(("configuration",), "welded")
    on = enabled(window.ar.data)
    assert on[("upper_gusset", "column_weld")] and not on[("upper_gusset", "rows")]
    assert not on[("gusset_link", "thickness")]
    form = window.ar.forms["Cartela superior"]
    assert form.widgets[("upper_gusset", "column_weld")].isEnabled()
    window.ar.update(("beam_joint",), "cjp")
    assert not enabled(window.ar.data)[("beam_link", "plate_thickness")]
    window.ar.update(("support",), "web")
    on = enabled(window.ar.data)
    assert on[("beam_link", "plate_thickness")] and on[("web_backed",)]


def test_lower_brace_shows_its_pages_and_loads(window):
    add(window)
    loads = window.ar.combinations.source
    assert loads.hidden() == {"P2", "M", "Mc"}
    assert window.ar.combinations.combos.isColumnHidden(3 + bp.CASE_KEYS.index("P2"))
    assert not window.ar.combinations.combos.isColumnHidden(3 + bp.CASE_KEYS.index("N"))
    assert "Cartela inferior" not in pages_used(window.ar.data)
    window.ar.update(("lower", "use"), True)
    window.ar.update(("beam_joint",), "cjp")
    assert loads.hidden() == {"Mc"}
    assert "Cartela inferior" in pages_used(window.ar.data)
    assert not window.ar.combinations.combos.isColumnHidden(3 + bp.CASE_KEYS.index("P2"))


def test_changing_the_kind_of_brace_keeps_valid_data(window):
    add(window)
    window.ar.set_brace_kind("upper", "double_angle")
    assert window.ar.data["upper"]["section"].startswith("L")
    assert window.ar.error == ""
    on = enabled(window.ar.data)
    assert on[("upper", "rows")] and not on[("upper", "weld")]
    assert not on[("upper", "gage")]
    window.ar.set_brace_kind("upper", "angle")
    assert window.ar.data["upper"]["section"] == "L6X4X1/2"
    window.ar.set_brace_kind("upper", "hss")
    assert window.ar.data["upper"]["section"].startswith("HSS")
    assert window.ar.error == ""


def test_bolted_tube_and_angles_on_the_beam(window):
    add(window)
    del window.ar.data["beam_angles"]  # a project of an earlier version
    for key in ("lap_thickness", "lap_width", "lap_free"):
        del window.ar.data["upper"][key]
    assert "Cartela a la viga" not in pages_used(window.ar.data)
    window.ar.set_brace_kind("upper", "hss_bolted")
    assert window.ar.error == ""
    assert window.ar.data["upper"]["section"].startswith("HSS")
    on = enabled(window.ar.data)
    for key in ("weld", "lap_thickness", "rows", "bolt_diameter"):
        assert on[("upper", key)], key
    assert not on[("upper", "gage_heel")] and not on[("lower", "lap_width")]
    assert not on[("beam_angles", "gage")]
    form = window.ar.forms["Cartela superior"]
    field = next(f for f in form.fields if f.key == "to_beam")
    form._commit(field, "angles")
    assert window.ar.error == ""
    on = enabled(window.ar.data)
    assert on[("beam_angles", "gage")] and on[("upper_gusset", "beam_start")]
    assert not on[("upper_gusset", "beam_weld")]
    assert "Cartela a la viga" in pages_used(window.ar.data)
    window.show_ar_page("Cartela a la viga")


def test_angle_and_counts_are_numbers(window):
    add(window)
    window.ar.forms["Arriostre superior"].widgets[("upper", "angle")].setValue(50.0)
    window.ar.forms["Cartela superior"].widgets[("upper_gusset", "rows")].setValue(4)
    assert window.ar.data["upper"]["angle"] == 50.0
    assert window.ar.data["upper_gusset"]["rows"] == 4


def test_bad_layout_and_bad_data(window):
    add(window)
    window.ar.update(("upper_gusset", "beam_weld"), "1/8 in")
    window.solve_ar()
    assert "No cumple" in window.status_label.text()
    window.ar.update(("beam",), "HSS8X8X1/2")
    assert window.ar.error
    assert "no válidos" in window.ar.status()[0]


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    assert [c["type"] for c in window.state.connections()] == [bp.TYPE] * 13
    window.set_mode(bp.TYPE, 1)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_ar_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html
    assert "esquemas/ar_configuraciones.png" in html
    assert (path.parent / "esquemas" / "ar_fuerzas.png").exists()
    assert window.export_ar_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_ar_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_seismic_page_and_results(window):
    window.state.open(EXAMPLE)
    window.set_mode(bp.TYPE, 6)
    assert "Sismo" in pages_used(window.ar.data)
    on = enabled(window.ar.data)
    assert on[("seismic", "clearance")] and on[("upper", "length")]
    window.solve_ar()
    names = [r.combo.name for r in window.ar.results]
    assert names[:2] == ["Disposición de pernos", bp.SEISMIC_COMBO]
    assert sum("SCBF-" in n for n in names) == 8
    assert "14 combinaciones calculadas" in window.log.toPlainText()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any(t.startswith("AISC 341-22: ratio") for t in texts)
    window.ar.update(("seismic", "system"), "OCBF")
    assert not enabled(window.ar.data)[("seismic", "clearance")]
    window.ar.update(("seismic", "system"), "")
    assert not enabled(window.ar.data)[("upper", "length")]
    window.solve_ar()
    assert bp.SEISMIC_COMBO not in [r.combo.name for r in window.ar.results]


def test_every_field_names_a_section_of_topic_16():
    spanish = next(text for name, text in _files("es") if name.startswith("16"))
    known = headings(spanish)
    for page, fields in PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    assert set(ARForm.SECTIONS.values()) <= set(known)
    english = next(text for name, text in _files("en") if name.startswith("16"))
    assert len(headings(english)) == len(known)
    assert find_section("16", "Cartela", "en")[1] == "Gusset"


def test_f1_on_a_gusset_field(window, monkeypatch):
    add(window)
    window.show_ar_page("Cartela superior")
    widget = window.ar.forms["Cartela superior"].widgets[("upper_gusset", "transfer")]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Arriostres en la unión viga-columna"
    assert section == "Reparto de fuerzas en la cartela"


def test_help_figures_exist():
    root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("16"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 7
        assert all((root / f).exists() for f in figures)


def test_tree_clicks(window):
    add(window)
    window._ar_tree_clicked("ar_page", (0, "Cartela superior"))
    assert window.properties.currentWidget() is window.ar.pages["Cartela superior"]
    window._ar_tree_clicked("ar_loads", 0)
    assert window.central.currentWidget() is window.ar.combinations


def test_curves_of_every_joint(window):
    add(window)
    assert window.ar.curve_keys() == ["upper.tension", "upper.compression", "moment"]
    window.solve_ar()
    assert window.fem_solves == [1]
    window.ar.data["curves"] = False
    assert window.ar.curve_keys() == []
    add(window, "bracing_welded")
    assert "moment" in window.ar.curve_keys()


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_one_combination(qtbot, monkeypatch, tmp_path):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    add(w)
    w.ar.data["curves"] = False
    w.state.settings.fast = True
    monkeypatch.setattr(w.ar, "fem_dir", lambda: tmp_path)
    first = w.ar.combinations.selected()[0]
    monkeypatch.setattr(w.ar.combinations, "selected", lambda: [first])
    w.solve_ar()
    qtbot.waitUntil(lambda: w.ar_worker is None or w.ar_worker.isFinished(), timeout=600_000)
    qtbot.waitUntil(lambda: any(c.fem for c in w.ar.results), timeout=10_000)
    path = w.generate_ar_report()
    assert "Verificaciones con demandas del FEM" in Path(path).read_text(encoding="utf-8")


@pytest.mark.parametrize("kind", ["w_web", "w_flanges"])
def test_w_brace_has_its_page_and_only_the_analytic_design(window, kind):
    add(window)
    del window.fem_solves[:]
    page = "Piezas del W superior"
    assert page not in pages_used(window.ar.data)
    window.ar.set_brace_kind("upper", kind)
    assert window.ar.error == ""
    assert window.ar.data["upper"]["section"].startswith("W")
    used = pages_used(window.ar.data)
    assert page in used and "Piezas del W inferior" not in used
    window.show_ar_page(page)
    on = enabled(window.ar.data)
    assert on[("upper", "bolt_diameter")] and not on[("upper", "weld")]
    assert on[("upper", "w_part")] is (kind == "w_web")
    assert on[("upper", "w_brace_rows")] and not on[("upper", "w_weld")]
    window.ar.update(("upper", "w_joint"), "weld")
    on = enabled(window.ar.data)
    assert not on[("upper", "w_brace_rows")] and on[("upper", "w_weld")]
    if kind == "w_flanges":
        assert not on[("upper", "w_plate_thickness")]
        window.ar.update(("upper", "w_plates"), True)
        assert enabled(window.ar.data)[("upper", "w_plate_thickness")]
    window.ar.set_brace_kind("upper", "hss")
    assert window.ar.error == "" and page not in pages_used(window.ar.data)
    assert window.ar.data["upper"]["section"].startswith("HSS")


def test_w_brace_reinforcement_and_seismic_fields(window):
    add(window)
    window.ar.set_brace_kind("upper", "w_flanges")
    window.ar.update(("seismic", "system"), "SCBF")
    on = enabled(window.ar.data)
    assert on[("upper", "length")] and not on[("upper", "plate_thickness")]
    window.ar.update(("upper", "w_plates"), True)
    window.ar.update(("upper", "plate_thickness"), "1/2 in")
    on = enabled(window.ar.data)
    assert on[("upper", "plate_beyond")] and not on[("upper", "plate_before")]
    assert not on[("upper", "w_weld_end")]
    window.ar.update(("upper", "w_joint"), "weld")
    on = enabled(window.ar.data)
    assert on[("upper", "w_weld_end")] and not on[("upper", "plate_thickness")]


def test_hss_column_in_the_window(window):
    add(window, "bracing_hss_through")
    assert window.ar.calculate(), window.ar.error
    on = enabled(window.ar.data)
    assert on[("upper_gusset", "through")] and on[("beam_link", "through")]
    assert on[("column_end_distance",)] and not on[("configuration",)]
    assert not on[("beam_joint",)] and not on[("column_near_end",)]
    assert "Mc" not in window.ar.combinations.source.hidden()
    assert window.ar.curve_keys() == ["upper.tension", "upper.compression", "moment"]


def test_changing_the_column_keeps_a_valid_joint(window):
    add(window, "bracing_angles")
    form = window.ar.pages["Perfiles"].widget()
    field = next(f for f in PAGES["Perfiles"] if f.path == ("support",))
    form._commit(field, "hss")
    data = window.ar.data
    assert bp.kind_of(data) == "bracing_hss" and data["column"].startswith("HSS")
    assert bp.build(data, window.state.units).on_hss
    form._commit(field, "web")
    assert window.ar.data["column"].startswith("W")
    assert bp.build(window.ar.data, window.state.units).on_web
