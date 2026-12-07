# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the HSS splice and its F1 help, without OpenGL."""

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import hss_splice_project as hp  # noqa: E402
from openfemconex.gui.connection_picker import ConnectionPicker, type_family  # noqa: E402
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "empalmes_hss.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    monkeypatch.setattr(w, "_solve_hss_fem", lambda: None)  # no CalculiX in these tests
    return w


def add(window, kind="splice_hss_flange_four_sides"):
    index = window.state.add_connection(kind)
    window.set_mode(hp.TYPE, index)
    return index


def walk(item, texts):
    texts.append(item.text(0))
    for i in range(item.childCount()):
        walk(item.child(i), texts)
    return texts


def test_picker_offers_the_seven_types_in_splices(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in hp.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert type_family(kind) == "Empalmes"


def test_new_splices_and_shared_stages(window):
    i = add(window)
    j = add(window, "splice_hss_round_flange")
    conns = window.state.connections()
    assert (conns[i]["name"], conns[j]["name"]) == ("ET-1", "ET-2")
    assert conns[j]["configuration"] == "round_flange"
    assert window.ribbons.currentWidget() is window.hss_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.hss_ribbon._names)
    assert window.hss.error == ""
    calls = []
    window.solve_hss = lambda: calls.append("hss")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["hss"]


def test_solve_fills_checks_tree_and_status(window):
    add(window)
    window.solve_hss()
    assert window.hss.results[0].combo.name == "Disposición de pernos"
    assert window.hss.checks.rowCount() > 20
    assert "Cumple" in window.status_label.text()
    assert "combinaciones calculadas" in window.log.toPlainText()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any("Empalme de HSS rectangular con bridas en cuatro lados" in t for t in texts)
    assert any(re.match(r"\S+: ratio máx\.", t) for t in texts)


def test_configuration_enables_its_fields(window):
    add(window)
    forms = window.hss.forms
    assert forms["Bridas"].widgets[("flange", "rows_z")].isEnabled()
    assert not forms["Bridas"].widgets[("flange", "count")].isEnabled()
    assert not forms["Placa pasante"].widgets[("through", "width")].isEnabled()
    window.hss.update(("configuration",), "flange_two_sides")
    assert forms["Bridas"].widgets[("flange", "sides")].isEnabled()
    assert not forms["Bridas"].widgets[("flange", "rows_z")].isEnabled()
    window.hss.update(("configuration",), "through_plate")
    assert forms["Placa pasante"].widgets[("through", "width")].isEnabled()
    assert not forms["Pernos"].widgets[("bolts", "bolt_diameter")].isEnabled()
    assert not forms["Soldaduras"].widgets[("weld", "size_a")].isEnabled()
    window.hss.update(("configuration",), "groove")
    assert not forms["Soldaduras"].widgets[("groove", "throat")].isEnabled()
    window.hss.update(("groove", "weld"), "pjp")
    assert forms["Soldaduras"].widgets[("groove", "throat")].isEnabled()


def test_bad_layout_and_bad_data(window):
    add(window)
    window.hss.update(("flange", "pitch_y"), "1 in")
    window.solve_hss()
    assert "No cumple" in window.status_label.text()
    window.hss.update(("tube_a",), "W10X49")
    assert window.hss.error
    assert "no válidos" in window.hss.status()[0]


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    assert [c["type"] for c in window.state.connections()] == [hp.TYPE] * 7
    window.set_mode(hp.TYPE, 0)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_hss_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html
    assert "esquemas/hss_configuraciones.png" in html
    assert (path.parent / "esquemas" / "hss_fuerzas.png").exists()
    assert window.export_hss_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_hss_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_every_field_names_a_section_of_topic_13():
    from openfemconex.gui import hss_splice_panel

    spanish = next(text for name, text in _files("es") if name.startswith("13"))
    known = headings(spanish)
    for page, fields in hss_splice_panel.PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    for section in hss_splice_panel.HSForm.SECTIONS.values():
        assert section in known
    english = next(text for name, text in _files("en") if name.startswith("13"))
    assert len(headings(english)) == len(known)
    assert find_section("13", "Placa pasante", "en")[1] == "Through plate"


def test_f1_on_an_hss_splice_field(window, monkeypatch):
    add(window)
    window.show_hss_page("Bridas")
    widget = window.hss.forms["Bridas"].widgets[("flange", "b")]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Empalme de tubos HSS redondos y rectangulares"
    assert section == "Bridas"


def test_help_figures_exist():
    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("13"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 4
        root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
        for f in figures:
            assert (root / f).exists(), f


def test_tree_shows_only_the_pages_of_the_configuration(window):
    add(window, "splice_hss_through_plate")
    texts = walk(window.tree.topLevelItem(0), [])
    assert "Placa pasante" in texts and "Bridas" not in texts
    window._hss_tree_clicked("hss_page", (0, "Placa pasante"))
    assert window.properties.currentWidget() is window.hss.pages["Placa pasante"]
    window._hss_tree_clicked("hss_loads", 0)
    assert window.central.currentWidget() is window.hss.combinations


def test_solve_runs_calculix_on_the_ticked_combinations(window, qtbot, monkeypatch):
    """Resolver hands the ticked combinations to hss_fem (here a stand-in) and lists
    the solved ones in Análisis › Resultados; the report puts the FEM first."""
    from openfemconex import hss_fem
    from openfemconex.gui import hss_splice_window as hsw
    from openfemconex.gui.hss_splice_window import HSSSpliceWindow

    add(window)
    m = hss_fem.build_model(window.hss.connection(), fast=True)
    calls = []

    def solver(conn, combo, out, **kwargs):
        calls.append(combo.name)
        n = len(m.bolts)
        res = hss_fem.FemResult(True, 1.0, [100e3] * n, [5e3] * n,
                                {"a": (900.0, 100.0), "b": (900.0, 100.0)},
                                {"tubes": 0.0, "plates": 0.0})
        return [hss_fem.FemSide("empalme", combo.name, res, m,
                                hss_fem.fem_checks(conn, res, m, combo=combo.name))]

    monkeypatch.setattr(hss_fem, "solve_combination", solver)
    monkeypatch.setattr(hsw, "find_ccx", lambda path=None: "ccx")
    monkeypatch.setattr(window, "_solve_hss_fem",
                        lambda: HSSSpliceWindow._solve_hss_fem(window))
    window.solve_hss()
    qtbot.waitUntil(lambda: getattr(window, "hss_worker", None) is None, timeout=300_000)
    assert calls
    assert window.hss_fem_box.count() == len(calls)
    assert window.hss_solve_button.isEnabled()
    ids = {c.id for r in window.hss.results for c in r.all_checks}
    assert {"hss_splice.fem_bolt_tension", "hss_splice.fem_weld_a"} <= ids
    html = window.hss.report_html(help_figures=False, picture=False)
    assert html.index("Modelo CalculiX") < html.index("Verificaciones analíticas")


def test_analytic_only_configurations_skip_calculix(window, monkeypatch):
    from openfemconex.gui.hss_splice_window import HSSSpliceWindow

    add(window, "splice_hss_groove")
    monkeypatch.setattr(window, "_solve_hss_fem",
                        lambda: HSSSpliceWindow._solve_hss_fem(window))
    window.solve_hss()
    assert getattr(window, "hss_worker", None) is None
    assert "solo con el diseño analítico" in window.log.toPlainText()


def test_beam_solve_runs_the_curve(window, qtbot, monkeypatch):
    """A beam splice adds the moment-rotation curve to the CalculiX runs (stand-ins)."""
    from openfemconex import hss_fem
    from openfemconex.gui.hss_splice_window import HSSSpliceWindow

    add(window, "splice_hss_flange_two_sides")
    curves = []

    def curve(conn, out, **kwargs):
        c = hss_fem.HSSCurve([(0.0, 0.0), (0.01, 60e6), (0.03, 100e6)], [0.0, 1e5, 2e5],
                             1.8e5, 106e6, 1e13, 800.0, True)
        curves.append(c)
        return c

    monkeypatch.setattr(hss_fem, "solve_combination", lambda *a, **k: [])
    monkeypatch.setattr(hss_fem, "moment_rotation", curve)
    monkeypatch.setattr("openfemconex.gui.hss_splice_window.find_ccx",
                        lambda path=None: "ccx")
    monkeypatch.setattr(window, "_solve_hss_fem",
                        lambda: HSSSpliceWindow._solve_hss_fem(window))
    window.solve_hss()
    qtbot.waitUntil(lambda: getattr(window, "hss_worker", None) is None, timeout=300_000)
    assert curves and window.hss.curve is curves[0]
    assert "Curva momento-giro" in window.log.toPlainText()
    html = window.hss.report_html(help_figures=False, picture=False)
    assert "M_u / M_p" in html


def test_seismic_page_only_for_columns(window):
    from openfemconex.gui.hss_splice_panel import enabled, pages_used

    i = add(window)
    data = window.state.connections()[i]
    assert "Diseño sísmico" in pages_used(data)
    assert not enabled(data)[("seismic", "Ry")]
    data["seismic"] = {"system": "SMF"}
    assert enabled(data)[("seismic", "Ry")]
    data["member"] = "beam"
    assert "Diseño sísmico" not in pages_used(data)
    assert not enabled(data)[("curve",)]
    assert find_section("13", "Diseño sísmico")[1] == "Diseño sísmico"


def test_stiffener_page_switches_the_block(window):
    from openfemconex.gui.hss_splice_panel import enabled, pages_used

    i = add(window)
    form = window.hss.forms["Atiezadores"]
    data = window.state.connections()[i]
    assert "Atiezadores" in pages_used(data)
    assert not form.toggle.isChecked()
    assert not form.widgets[("stiffeners", "thickness")].isEnabled()
    form.toggle.setChecked(True)
    data = window.state.connections()[i]
    assert data["stiffeners"] == hp.STIFFENERS
    assert form.widgets[("stiffeners", "thickness")].isEnabled()
    assert form.widgets[("stiffeners", "walls")].isEnabled()
    assert not form.widgets[("stiffeners", "count")].isEnabled()
    window.hss.update(("configuration",), "butt_plate")
    assert form.widgets[("stiffeners", "count")].isEnabled()
    assert not form.widgets[("stiffeners", "between")].isEnabled()
    window.hss.update(("configuration",), "groove")
    assert "Atiezadores" not in pages_used(window.state.connections()[i])
    assert not any(on for path, on in enabled(window.state.connections()[i]).items()
                   if path[0] == "stiffeners")
    assert find_section("13", "Atiezadores")[1] == "Atiezadores"


def test_side_plates_page(window):
    """S-1: the Cubreplacas page, its pair and blind-bolt fields and the tree."""
    add(window, "splice_hss_side_plates")
    texts = walk(window.tree.topLevelItem(0), [])
    assert "Cubreplacas" in texts and "Pernos" in texts
    assert "Bridas" not in texts and "Soldaduras" not in texts
    w = window.hss.forms["Cubreplacas"].widgets
    assert w[("side", "width_y")].isEnabled() and w[("side", "gage_z")].isEnabled()
    assert not w[("side", "blind_shear")].isEnabled()
    window.hss.update(("side", "faces"), "z")
    assert not w[("side", "width_y")].isEnabled()
    window.hss.update(("side", "bolt_type"), "blind")
    assert w[("side", "blind_shear")].isEnabled()
    assert not window.hss.forms["Pernos"].widgets[("bolts", "hole")].isEnabled()
    window.hss.update(("side", "blind_shear"), "120 kN")
    window.hss.update(("side", "blind_hole"), "33 mm")
    assert not window.hss.error, window.hss.error
    window.solve_hss()
    assert window.hss.results
