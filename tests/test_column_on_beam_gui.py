# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the column supported on a beam and its F1 help, without OpenGL."""

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import column_on_beam_project as cp  # noqa: E402
from openfemconex.gui.connection_picker import ConnectionPicker, type_family  # noqa: E402
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "columna_sobre_viga.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    monkeypatch.setattr(w, "_solve_cb_fem", lambda: None)  # no CalculiX in these tests
    return w


def add(window, kind="column_on_beam_bolted"):
    index = window.state.add_connection(kind)
    window.set_mode(cp.TYPE, index)
    return index


def walk(item, texts):
    texts.append(item.text(0))
    for i in range(item.childCount()):
        walk(item.child(i), texts)
    return texts


def test_picker_offers_the_four_types_in_their_family(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in cp.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert type_family(kind) == "Columna sobre viga"


def test_new_connections_and_shared_stages(window):
    i = add(window)
    j = add(window, "column_on_beam_through")
    conns = window.state.connections()
    assert (conns[i]["name"], conns[j]["name"]) == ("CV-1", "CV-2")
    assert conns[j]["configuration"] == "through"
    assert window.ribbons.currentWidget() is window.cb_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.cb_ribbon._names)
    assert window.cb.error == ""
    calls = []
    window.solve_cb = lambda: calls.append("cb")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["cb"]


def test_solve_fills_checks_tree_and_status(window):
    add(window)
    window.solve_cb()
    assert window.cb.results[0].combo.name == "Disposición de pernos"
    assert window.cb.checks.rowCount() > 20
    assert "Cumple" in window.status_label.text()
    assert "combinaciones calculadas" in window.log.toPlainText()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any("Columna sobre viga con placa apernada" in t for t in texts)
    assert any(re.match(r"\S+: ratio máx\.", t) for t in texts)


def test_configuration_enables_its_fields(window):
    add(window)
    forms = window.cb.forms
    assert forms["Placa y pernos"].widgets[("bolts", "gage")].isEnabled()
    assert not forms["Atiezadores"].widgets[("stiffeners", "width")].isEnabled()
    assert not forms["Perfiles"].widgets[("lower_column",)].isEnabled()
    window.cb.update(("configuration",), "stiffened")
    assert forms["Atiezadores"].widgets[("stiffeners", "width")].isEnabled()
    assert not forms["Atiezadores"].widgets[("stiffeners", "use")].isEnabled()
    window.cb.update(("configuration",), "welded")
    assert not forms["Placa y pernos"].widgets[("bolts", "gage")].isEnabled()
    assert forms["Atiezadores"].widgets[("stiffeners", "use")].isEnabled()
    window.cb.update(("configuration",), "through")
    assert forms["Perfiles"].widgets[("lower_column",)].isEnabled()
    window.cb.update(("beam_side", "flanges_braced"), True)
    assert not forms["Viga"].widgets[("beam_side", "unbraced_length")].isEnabled()
    window.cb.update(("weld", "kind"), "cjp")
    assert not forms["Soldadura"].widgets[("weld", "size")].isEnabled()


def test_lower_forces_show_their_load_columns(window):
    add(window, "column_on_beam_through")
    loads = window.cb.combinations.source
    assert set(cp.LOWER_KEYS) <= loads.hidden()
    window.cb.update(("lower_forces",), True)
    assert loads.hidden() == {"Nb"}


def test_bad_layout_and_bad_data(window):
    add(window)
    window.cb.update(("bolts", "gage"), "1 3/4 in")
    window.solve_cb()
    assert "No cumple" in window.status_label.text()
    window.cb.update(("beam",), "HSS8X8X1/2")
    assert window.cb.error
    assert "no válidos" in window.cb.status()[0]


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    assert [c["type"] for c in window.state.connections()] == [cp.TYPE] * 7
    window.set_mode(cp.TYPE, 3)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_cb_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html
    assert "esquemas/cv_configuraciones.png" in html
    assert (path.parent / "esquemas" / "cv_fuerzas.png").exists()
    assert window.export_cb_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_cb_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_every_field_names_a_section_of_topic_14():
    from openfemconex.gui import column_on_beam_panel

    spanish = next(text for name, text in _files("es") if name.startswith("14"))
    known = headings(spanish)
    for page, fields in column_on_beam_panel.PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    for section in column_on_beam_panel.CBForm.SECTIONS.values():
        assert section in known
    english = next(text for name, text in _files("en") if name.startswith("14"))
    assert len(headings(english)) == len(known)
    assert find_section("14", "Atiezadores", "en")[1] == "Stiffeners"


def test_f1_on_a_column_on_beam_field(window, monkeypatch):
    add(window)
    window.show_cb_page("Viga")
    widget = window.cb.forms["Viga"].widgets[("beam_side", "torsion_span")]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Columna apoyada sobre una viga"
    assert section == "Viga"


def test_help_figures_exist():
    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("14"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 3
        root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
        for f in figures:
            assert (root / f).exists(), f


def test_tree_shows_only_the_pages_of_the_configuration(window):
    add(window, "column_on_beam_welded")
    texts = walk(window.tree.topLevelItem(0), [])
    assert "Atiezadores" in texts and "Placa y pernos" not in texts
    window._cb_tree_clicked("cb_page", (0, "Viga"))
    assert window.properties.currentWidget() is window.cb.pages["Viga"]
    window._cb_tree_clicked("cb_loads", 0)
    assert window.central.currentWidget() is window.cb.combinations


def _fem_stand_in(monkeypatch, window):
    """cb_fem.solve_combination replaced by a quick stand-in result on the real mesh."""
    from openfemconex import cb_fem
    from openfemconex.gui import column_on_beam_window as cbw
    from openfemconex.gui.column_on_beam_window import ColumnOnBeamWindow

    m = cb_fem.build_model(window.cb.connection(), fast=True)
    calls = []

    def solver(conn, combo, out, **kwargs):
        calls.append(combo.name)
        n = len(m.bolts)
        res = cb_fem.FemResult(True, 1.0, [60e3] * n, [5e3] * n, {"top": (300.0, 50.0)},
                               {"beam": 0.0, "column": 0.0, "plate": 0.0})
        return [cb_fem.FemSide("columna", combo.name, res, m,
                               cb_fem.fem_checks(conn, res, m, combo=combo.name))]

    monkeypatch.setattr(cb_fem, "solve_combination", solver)
    monkeypatch.setattr(cbw, "find_ccx", lambda path=None: "ccx")
    monkeypatch.setattr(window, "_solve_cb_fem",
                        lambda: ColumnOnBeamWindow._solve_cb_fem(window))
    return calls


def test_solve_runs_calculix_on_the_ticked_combinations(window, qtbot, monkeypatch):
    """Resolver hands the ticked combinations to cb_fem (here a stand-in) and lists the
    solved ones in Análisis › Resultados; the report puts the FEM first."""
    add(window)
    calls = _fem_stand_in(monkeypatch, window)
    window.solve_cb()
    qtbot.waitUntil(lambda: getattr(window, "cb_worker", None) is None, timeout=300_000)
    assert calls
    assert window.cb_fem_box.count() == len(calls)
    assert window.cb_solve_button.isEnabled()
    ids = {c.id for r in window.cb.results for c in r.all_checks}
    assert {"column_on_beam.fem_bolt_tension", "column_on_beam.fem_column_weld"} <= ids
    html = window.cb.report_html(help_figures=False, picture=False)
    assert html.index("Modelo CalculiX") < html.index("Verificaciones analíticas")
    assert "FEM: tracción del perno más exigido" in html


def test_round_columns_skip_calculix(window, monkeypatch):
    from openfemconex.gui.column_on_beam_window import ColumnOnBeamWindow

    add(window)
    window.cb.data["column"] = "HSS8.625X0.375"
    monkeypatch.setattr(window, "_solve_cb_fem",
                        lambda: ColumnOnBeamWindow._solve_cb_fem(window))
    window.solve_cb()
    assert getattr(window, "cb_worker", None) is None
    assert "solo con el diseño analítico" in window.log.toPlainText()


def test_solve_runs_the_curves(window, qtbot, monkeypatch):
    """With the curve ticked for both axes, two moment-rotation runs (stand-ins)."""
    from openfemconex import cb_fem

    add(window)
    window.cb.data.update(curve=True, curve_axes="xy")
    _fem_stand_in(monkeypatch, window)
    axes = []

    def curve(conn, out, axis="y", **kwargs):
        axes.append(axis)
        return cb_fem.CBCurve(axis, [(0.0, 0.0), (0.01, 60e6), (0.03, 100e6)],
                              [0.0, 1e5, 2e5], 1.8e5, 336e6, 2.3e13, 380.0, True)

    monkeypatch.setattr(cb_fem, "moment_rotation", curve)
    window.solve_cb()
    qtbot.waitUntil(lambda: getattr(window, "cb_worker", None) is None, timeout=300_000)
    assert sorted(axes) == ["x", "y"]
    assert [c.axis for c in window.cb.curves] == ["y", "x"]
    assert "Curva momento-giro y" in window.log.toPlainText()
    html = window.cb.report_html(help_figures=False, picture=False)
    assert "Curva momento-giro (M_y)" in html and "Curva momento-giro (M_x)" in html


def test_inclined_column_fields(window):
    add(window)
    form = window.cb.forms["Perfiles"]
    spin = form.widgets[("tilt_x",)]
    assert spin.isEnabled() and spin.maximum() == 30.0
    spin.setValue(15.0)
    assert window.cb.data["tilt_x"] == 15.0
    window.cb.data["plate"]["length"] = "18 in"
    window.solve_cb()
    assert "inclinada 15° / 0°" in window.cb.summary()
    assert any(c.id == "column_on_beam.column_weld" and c.steps[0].symbol == r"\psi"
               for r in window.cb.results for c in r.checks)
    window.cb.update(("configuration",), "through")
    assert not form.widgets[("tilt_x",)].isEnabled()


def test_hss_beam_pages(window):
    from openfemconex.gui.column_on_beam_panel import pages_used

    i = add(window, "column_on_beam_hss")
    data = window.state.connections()[i]
    assert pages_used(data) == ["Perfiles", "Viga", "Placa de apoyo", "Soldadura"]
    assert "Placa de apoyo" in walk(window.tree.topLevelItem(0), [])
    assert "Nb" not in window.cb.combinations.source.hidden()
    form = window.cb.forms["Placa de apoyo"]
    assert form.widgets[("hss_plate",)].isEnabled()
    assert not form.widgets[("plate", "thickness")].isEnabled()
    window.solve_cb()
    assert "Cumple" in window.status_label.text()
    assert window.cb.checks.rowCount() > 10
    window.cb.update(("hss_plate",), True)
    assert form.widgets[("plate", "thickness")].isEnabled()
