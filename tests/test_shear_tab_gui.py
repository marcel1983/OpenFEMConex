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
    # CalculiX is tested on its own (test_fem_run_through_the_worker uses a fake solver)
    monkeypatch.setattr(w, "_solve_st_fem", lambda: None)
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


def test_double_angle_from_the_dialog_to_the_report(window, tmp_path):
    """The double angle of the Agregar conexión dialog is a shear connection with the
    angles page on and the plate page off; Resolver gives the checks of OpenConex and
    the report describes the angles (Design Example II.A-1A)."""
    index = window.state.add_connection("shear_double_angle")
    data = window.state.connections()[index]
    assert data["type"] == "shear_tab" and data["configuration"] == "double_angle"
    window.set_mode("shear_tab", index)
    window.state.path = tmp_path / "p.ocnx"
    assert window.st.forms["Ángulos"].widgets[("angles", "size")].isEnabled()
    assert not window.st.forms["Placa"].widgets[("plate", "thickness")].isEnabled()
    window.solve_st()
    assert all(r.ok for r in window.st.results)
    ids = {c.id for r in window.st.results for c in r.checks}
    assert {"double_angle.bolts_beam", "double_angle.bolts_support",
            "shear_tab.angle_length_min", "detail.bolt_spacing_support"} <= ids
    lrfd = next(r for r in window.st.results if r.combo.name == "LRFD-2")
    bolts = next(c for c in lrfd.checks if c.id == "double_angle.bolts_beam")
    assert bolts.capacity / 4448.2216 == pytest.approx(282, rel=0.01)  # II.A-1A
    html = window.generate_st_report().read_text(encoding="utf-8")
    assert "2L5X3-1/2X5/16" in html


def test_end_plate_from_the_dialog_to_the_report(window, tmp_path):
    """The shear end plate of the Agregar conexión dialog: width and gage on, a and leh
    off; Resolver gives the checks of OpenConex (Design Example II.A-11A) and the
    report describes the plate."""
    index = window.state.add_connection("shear_end_plate")
    data = window.state.connections()[index]
    assert data["type"] == "shear_tab" and data["configuration"] == "end_plate"
    window.set_mode("shear_tab", index)
    window.state.path = tmp_path / "p.ocnx"
    placa = window.st.forms["Placa"].widgets
    assert placa[("plate", "width")].isEnabled() and placa[("plate", "gage")].isEnabled()
    assert not placa[("plate", "a")].isEnabled()
    assert not window.st.forms["Extremo de la viga"].widgets[
        ("beam_end", "setback")].isEnabled()
    window.solve_st()
    assert all(r.ok for r in window.st.results)
    ids = {c.id for r in window.st.results for c in r.checks}
    assert {"end_plate.bolts", "end_plate.weld", "coped_beam.flexure",
            "shear_tab.gage_max", "detail.bolt_edge_plate_end"} <= ids
    lrfd = next(r for r in window.st.results if r.combo.name == "LRFD-2")
    kips = {c.id: c.capacity / 4448.2216 for c in lrfd.checks}
    for key, value in (("end_plate.bolts", 96.4), ("end_plate.shear_yielding", 128),
                       ("end_plate.shear_rupture", 86.3), ("end_plate.block_shear", 93.8),
                       ("end_plate.weld", 67.9)):  # II.A-11A
        assert kips[key] == pytest.approx(value, rel=0.006)
    html = window.generate_st_report().read_text(encoding="utf-8")
    assert "Placa de extremo a corte" in html and "gramil 5 1/2 in" in html


@pytest.mark.parametrize(("kind", "page", "expected"), [
    ("shear_seat", "Asiento", {"seated.shear_yielding": 108, "seated.flexural_yielding": 95.5,
                               "seated.bolts": 90.1}),  # II.A-12A
    ("shear_stiffened_seat", "Asiento rigidizado",
     {"stiffened_seat.weld": 139, "stiffened_seat.seat_plate_bearing": 295}),  # II.A-14/15
    # Table 10-7: two rows of three 3/4 in. Group 120-N bolts (107 kip), and the outstanding
    # legs of two L4X3-1/2X3/8 bearing on W - 3/4 in. (165 kip)
    ("shear_stiffened_seat_bolted", "Asiento rigidizado apernado",
     {"stiffened_seat.bolts": 107, "stiffened_seat.angle_bearing": 165}),
])
def test_seats_from_the_dialog_to_the_report(window, tmp_path, kind, page, expected):
    """The seats of the Agregar conexión dialog: their page on and the plate off;
    Resolver gives the checks of OpenConex and the report describes the seat."""
    index = window.state.add_connection(kind)
    data = window.state.connections()[index]
    assert data["type"] == "shear_tab"
    window.set_mode("shear_tab", index)
    window.state.path = tmp_path / "p.ocnx"
    assert window.st.forms[page].widgets[next(iter(window.st.forms[page].widgets))].isEnabled()
    assert not window.st.forms["Placa"].widgets[("plate", "thickness")].isEnabled()
    window.solve_st()
    assert all(r.ok for r in window.st.results)
    lrfd = next(r for r in window.st.results if r.combo.name == "LRFD-2")
    kips = {c.id: c.capacity / 4448.2216 for c in lrfd.checks}
    for key, value in expected.items():
        assert kips[key] == pytest.approx(value, rel=0.01)
    html = window.generate_st_report().read_text(encoding="utf-8")
    assert "Ángulo superior" in html


@pytest.mark.parametrize(("kind", "page", "wall"), [
    ("shear_seat_hss", "Asiento", "seated.hss_wall_rupture"),
    ("shear_stiffened_seat_hss", "Asiento rigidizado", "stiffened_seat.hss_wall"),
])
def test_hss_seats_from_the_dialog_to_the_report(window, tmp_path, kind, page, wall):
    """The seats on an HSS column: the face and the column loads are shown, Resolver
    gives the wall checks (CalculiX is tested in test_shear_seat_fem) and the report has
    them."""
    index = window.state.add_connection(kind)
    data = window.state.connections()[index]
    assert data["support_kind"] == "hss_column"
    window.set_mode("shear_tab", index)
    window.state.path = tmp_path / "p.ocnx"
    assert window.st.forms[page].widgets[next(iter(window.st.forms[page].widgets))].isEnabled()
    window.solve_st()
    assert all(r.ok for r in window.st.results)
    ids = {c.id for r in window.st.results for c in r.checks}
    assert wall in ids and not any(".fem_" in i for i in ids)
    html = window.generate_st_report().read_text(encoding="utf-8")
    assert "HSS10X10X1/2" in html


def test_skewed_bent_plate_from_the_dialog_to_the_report(window, tmp_path):
    """The skewed bent plates of the Agregar conexión dialog: their page on; Resolver
    splits the reaction 37.5/62.5 % between the plates (e_B/g) and gives the checks of
    OpenConex (Design Example II.A-10 with the 3/8 in. plates)."""
    index = window.state.add_connection("shear_bent_plate")
    data = window.state.connections()[index]
    assert data["configuration"] == "bent_plate"
    window.set_mode("shear_tab", index)
    window.state.path = tmp_path / "p.ocnx"
    assert window.st.forms["Placas dobladas"].widgets[("bent_plate", "skew")].isEnabled()
    assert not window.st.forms["Placa"].widgets[("plate", "thickness")].isEnabled()
    window.solve_st()
    assert all(r.ok for r in window.st.results)
    lrfd = next(r for r in window.st.results if r.combo.name == "LRFD-2")
    checks = {c.id: c for c in lrfd.checks}
    kips = {k: c.capacity / 4448.2216 for k, c in checks.items()}
    assert checks["skewed_bent_plate.plate_b.bolts"].demand / 4448.2216 == pytest.approx(
        0.625 * 80, rel=0.01)
    for key, value in (("plate_b.shear_rupture", 53.9), ("plate_b.block_shear", 56.1),
                       ("plate_b.weld", 64.2)):
        assert kips[f"skewed_bent_plate.{key}"] == pytest.approx(value, rel=0.01)
    ids = {c.id for r in window.st.results for c in r.checks}
    assert "detail.bolt_spacing" in ids
    html = window.generate_st_report().read_text(encoding="utf-8")
    assert "Reparto de la reacción" in html and "37.5 %" in html


def test_switching_the_configuration_fills_its_data(window):
    """A conventional plate switched to a double angle or a seat gets the blocks of that
    configuration from its template and still solves."""
    index = add_shear_tab(window)
    for conf in ("double_angle", "end_plate", "seated", "stiffened_seat",
                 "bolted_stiffened_seat", "bent_plate"):
        window.st.update(("configuration",), conf)
        data = window.state.connections()[index]
        assert data["configuration"] == conf
        window.st.connection()  # builds without missing data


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


# -- CalculiX ------------------------------------------------------------------------
def fake_side(window, name="LRFD-2"):
    from openfemconex import shear_tab_fem as sf

    st = window.st.connection()
    m = sf.build_model(st, fast=True)
    res = sf.FemResult(True, 1.0, [50e3] * 4, [1.0, 2.0, 1.5, 1.0], 220e3, 0.0, 17e6, 1500.0,
                       600.0, 0.028, 0.003, 0.001, 120.0, 12)
    return sf.FemSide("viga", name, res, m, sf.fem_checks(st, res, m, combo=name))


def test_fem_results_in_the_tree_and_the_report(window, tmp_path):
    add_shear_tab(window)
    window.state.path = tmp_path / "p.ocnx"
    window.solve_st()
    window._st_combo_done("LRFD-2", [fake_side(window)])
    assert [label for label, _ in window.st.fem_sides()] == ["LRFD-2 · viga"]
    texts = walk(window.tree.topLevelItem(0), [])
    assert "Modelo CalculiX" in texts
    assert any(t.startswith("LRFD-2: giro 0.0280") for t in texts)
    assert "fem_bolt" not in window.status_label.text()
    html = window.generate_st_report().read_text(encoding="utf-8")
    combo = html.split("Combinación LRFD-2")[1]
    assert combo.index("Modelo CalculiX") < combo.index("Verificaciones analíticas")
    assert "FEM: deformación del perno más exigido" in combo
    assert "Excentricidad e = M/V" in combo


def synthetic_curve():
    from openfemconex import shear_tab_fem as sf

    return sf.ShearTabCurve(
        points=[(0.0, 0.0), (0.01, 10e6), (0.02, 18e6), (0.04, 22e6), (0.06, 23e6)],
        shears=[0, 100e3, 200e3, 220e3, 220e3], bolt_deformations=[0, 1, 3, 6, 10.0],
        flange_closing=[0, 2, 4, 8, 12.0], flange_gap=12.7, V=220e3, Vs=150e3,
        span=9144.0, EI=200e3 * 2.743e8, required=0.03, converged=True)


def test_curve_in_the_table_and_the_report(window, tmp_path):
    add_shear_tab(window)
    window.state.path = tmp_path / "p.ocnx"
    window.solve_st()
    window._st_curve_done(synthetic_curve())
    rows = [window.st.checks.item(r, 0).text() for r in range(window.st.checks.rowCount())]
    assert rows.count("Curva momento-giro") == 2
    html = window.generate_st_report().read_text(encoding="utf-8")
    assert "<h2>Curva momento-giro</h2>" in html.replace("h2 ", "h2")
    assert "curva_momento_giro.png" in html
    assert "Giro al romper el primer perno" in html
    window.st.calculate()  # new analytic results drop the curve
    assert window.st.curve is None


def test_fem_run_through_the_worker(window, monkeypatch, qtbot):
    from openfemconex import shear_tab_fem as sf
    from openfemconex.gui import shear_tab_window as stw
    from openfemconex.gui.shear_tab_window import ShearTabWindow

    add_shear_tab(window)
    calls = []

    def solver(st, combo, out, **kwargs):
        calls.append(combo.name)
        return [fake_side(window, combo.name)]

    monkeypatch.setattr(sf, "solve_combination", solver)
    monkeypatch.setattr(sf, "moment_rotation", lambda *a, **k: synthetic_curve())
    monkeypatch.setattr(stw, "find_ccx", lambda path=None: "ccx")
    monkeypatch.setattr(window, "_solve_st_fem",
                        lambda: ShearTabWindow._solve_st_fem(window))
    window.solve_st()
    qtbot.waitUntil(lambda: getattr(window, "st_worker", None) is None, timeout=300_000)
    assert calls and set(calls) <= {c.name for c in window.st.combination_list()}
    assert window.st_fem_box.count() == len(calls)
    assert window.st_solve_button.isEnabled()
    assert window.st.curve is not None  # always, after the combinations
    assert "Curva momento-giro" in window.log.toPlainText()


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


def test_rigid_support_box_and_its_help(window, monkeypatch):
    add_shear_tab(window)
    window.show_st_page("Configuración y perfiles")
    box = window.st.forms["Configuración y perfiles"].widgets[("rigid_support",)]
    assert box.isEnabled() and not box.isChecked()  # the real support by default
    assert not window.st.connection().rigid_support
    box.setChecked(True)
    assert window.st.data["rigid_support"] is True and window.st.connection().rigid_support
    assert f1_on(window, box, monkeypatch)[1] == "Apoyo real en el modelo"
    window.st.update(("configuration",), "seated")  # the seat has its CalculiX model
    assert box.isEnabled()
    window.st.update(("configuration",), "bent_plate")  # not yet
    assert not box.isEnabled()
    window.st.update(("configuration",), "stiffened_seat")
    window.st.update(("support_kind",), "hss_column")  # the tube is always modelled
    assert not box.isEnabled()


def test_f1_in_the_other_connections(window, monkeypatch):
    index = window.state.add_connection("moment_end_plate")
    window.set_mode("moment_end_plate", index)
    window.show_ep_page("Columna")
    widget = window.ep.forms["Columna"].widgets[("column",)]
    topic, section = f1_on(window, widget, monkeypatch)
    assert topics()[topic][0] == "Momento con placa de extremo"
    assert section == "Lado de la columna"
    window.show_ep_page("Pernos")
    widget = window.ep.forms["Pernos"].widgets[("end_plate", "snug_tight")]
    assert f1_on(window, widget, monkeypatch)[1] == "Pernos"
    # outside any field: the topic of the connection type
    window.tree.setFocus()
    topic, section = f1_on(window, window.tree, monkeypatch)
    assert topics()[topic][0] == "Momento con placa de extremo" and section == ""


def test_f1_on_the_fields_of_the_base_plate_and_the_through_bolts(window, monkeypatch):
    window.set_mode("base_plate")
    window.show_section("Anclajes")
    hef = window.forms["Anclajes"].widgets["hef"]
    topic, section = f1_on(window, hef, monkeypatch)
    assert topics()[topic][0] == "Verificaciones" and section == "Anclajes"
    washer = window.forms["Anclajes"].widgets["washer_thickness"]
    topic, section = f1_on(window, washer, monkeypatch)
    assert topics()[topic][0] == "Solución con CalculiX" and section == "Anclajes"
    window.show_section("Llave de cortante")
    width = window.lug_form.widgets["width"]
    assert f1_on(window, width, monkeypatch)[1] == "Llave de cortante"
    index = window.state.add_connection("through_bolt")
    window.set_mode("through_bolt", index)
    window.show_tb_page("Cortante")
    mu = window.tb.forms["Cortante"].widgets[("shear", "mu")]
    topic, section = f1_on(window, mu, monkeypatch)
    assert topics()[topic][0] == "Pernos pasantes en concreto"
    assert section == "1. Cortante: por fricción o con grout"


def test_every_field_names_a_section_of_its_topic():
    """The help of each field is a heading of its topic (Spanish), and the topic has
    the same headings in English, so F1 opens the right place in both languages."""
    from openfemconex.gui import end_plate_panel, shear_tab_panel, through_bolt_panel
    from openfemconex.gui.panels import FIELD_HELP

    def section_of(topic):
        return headings(next(text for name, text in topics_by_file("es")
                             if name.startswith(topic)))

    for module, topic in ((through_bolt_panel, "06"), (end_plate_panel, "07"),
                          (shear_tab_panel, "08")):
        known = section_of(topic)
        welded = section_of("15")
        for page, fields in module.PAGES.items():
            for f in fields:
                if f.help in getattr(module, "WM_SECTIONS", ()):
                    assert f.help in welded, ("15", page, f.label, f.help)
                    continue
                assert f.help in known, (topic, page, f.label, f.help)
    for key, (topic, section) in FIELD_HELP.items():
        assert section in section_of(topic), (key, topic, section)


def topics_by_file(lang):
    from openfemconex.gui.help import _files

    return _files(lang)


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
