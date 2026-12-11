# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the welded and flange-plated moment connections, without OpenGL."""

import os
import shutil

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import welded_moment as wm  # noqa: E402
from openfemconex.gui.connection_picker import ConnectionPicker, type_family  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    return w


def test_picker_offers_the_welded_types(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in wm.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert type_family(kind) == "Momento"


@pytest.mark.parametrize("kind", list(wm.KINDS))
def test_new_welded_connection_solves_analytically(window, monkeypatch, kind):
    import openfemconex.gui.end_plate_window as epw

    monkeypatch.setattr(epw.QMessageBox, "warning", lambda *a, **k: None)

    def no_ccx(*_):
        raise epw.CcxError("sin CalculiX")

    monkeypatch.setattr(epw, "find_ccx", no_ccx)  # analytic only here
    index = window.state.add_connection(kind)
    window.set_mode("moment_end_plate", index)
    conn = window.state.connections()[index]
    assert conn["name"] == "MS-1" and conn["detail"] == wm.KINDS[kind][0]
    assert window.ep.error == ""
    names = window.ep.page_names()
    assert "Placa del alma" in names and "Placa de extremo" not in names
    assert not window.ep_page_buttons["Placa del alma"].isHidden()
    assert window.ep_page_buttons["Pernos"].isHidden()
    window.solve_ep()
    assert getattr(window, "ep_worker", None) is None
    assert window.ep.results and all(r.ok for r in window.ep.results)
    assert "Cumple" in window.status_label.text()
    html = window.ep.report_html(help_figures=False, picture=False)
    assert "Placa del alma" in html


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_cjp_connection_solves_with_calculix(window, qtbot, tmp_path):
    """Resolver runs CalculiX on the ticked combination and the curve; the FEM checks
    join the analytic ones and the report has the model and the curve."""
    index = window.state.add_connection("moment_welded_flange")
    window.set_mode("moment_end_plate", index)
    window.state.path = tmp_path / "p.ocnx"
    window.state.settings.fast = True
    window.solve_ep()
    assert window.ep_worker is not None
    qtbot.waitUntil(lambda: getattr(window, "ep_worker", None) is None, timeout=1_200_000)
    sides = window.ep.fem_sides()
    assert sides and sides[0][1].results.converged
    assert any(r.id.startswith("moment.fem_")
               for res in window.ep.results for r in res.all_checks)
    assert window.ep.curve is not None and window.ep.curve.classification == "FR"
    html = window.ep.report_html(help_figures=False, picture=False)
    assert "Modelo CalculiX" in html and "Curva momento-rotación" in html


def test_welded_fields_follow_the_detail(window):
    index = window.state.add_connection("moment_welded_flange")
    window.set_mode("moment_end_plate", index)
    form = window.ep.forms["Alas y placas de ala"]
    assert not form.widgets[("flange_plates", "top_thickness")].isEnabled()
    window.ep.update(("support",), "web")
    assert form.widgets[("flange_plates", "top_thickness")].isEnabled()
    assert not form.widgets[("flange_plates", "bolt_diameter")].isEnabled()
    hole = window.ep.forms["Agujero de acceso"]
    assert not hole.widgets[("access_hole", "length")].isEnabled()
    assert form.property("help_topic") == "15"
    assert window.ep.forms["Viga"].property("help_topic") == "07"
    seismic = window.ep.forms["Diseño sísmico"]
    assert seismic.widgets[("seismic", "rbs_a")].property("help_topic") == "15"


def test_seismic_toggle_gives_the_welded_block(window):
    index = window.state.add_connection("moment_welded_flange")
    window.set_mode("moment_end_plate", index)
    form = window.ep.forms["Diseño sísmico"]
    form.toggle.setChecked(True)
    assert window.ep.data["seismic"]["connection"] == "wuf_w"
    assert form.widgets[("seismic", "connection")].isEnabled()
    window.ep.update(("seismic", "connection"), "rbs")
    assert form.widgets[("seismic", "rbs_a")].isEnabled()


def test_every_welded_field_names_a_section_of_its_topic():
    from openfemconex.gui import end_plate_panel as panel
    from openfemconex.gui.help import _files, find_section, headings

    def known(topic, lang="es"):
        return headings(next(t for n, t in _files(lang) if n.startswith(topic)))

    for page, fields in panel.PAGES.items():
        for f in fields:
            topic = "15" if f.help in panel.WM_SECTIONS else "07"
            assert f.help in known(topic), (page, f.label, f.help)
    for section in panel.WM_SECTIONS:
        assert section in known("15")
    assert len(known("15", "en")) == len(known("15"))
    assert find_section("15", "Agujero de acceso", "en")[1] == "Access hole"


def test_welded_help_figures_exist():
    import re
    from pathlib import Path

    from openfemconex.gui.help import _files

    root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
    for lang in ("es", "en"):
        text = next(t for n, t in _files(lang) if n.startswith("15"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 3
        for f in figures:
            assert (root / f).exists(), f


def test_drift_test_counts_in_the_verdict(window, monkeypatch):
    """The AISC 341 drift test joins the AISC 358 block: a failing one fails the
    connection and appears in the report."""
    import openfemconex.gui.end_plate_window as epw
    from openfemconex import end_plate_project as epp
    from openfemconex import wm_fem

    monkeypatch.setattr(epw.QMessageBox, "warning", lambda *a, **k: None)

    def no_ccx(*_):
        raise epw.CcxError("sin CalculiX")

    monkeypatch.setattr(epw, "find_ccx", no_ccx)
    index = window.state.add_connection("moment_wuf_w")
    window.set_mode("moment_end_plate", index)
    window.solve_ep()
    assert window.ep.results and all(r.ok for r in window.ep.results)
    Mp = 1.0e9
    push = wm_fem.SeismicPush([(0.0, 0.0), (0.02, 0.9 * Mp), (0.044, 0.7 * Mp)], Mp, 0.04,
                              "smf", 4000.0, True)
    window.ep.set_seismic_push(push)
    window.ep.set_seismic_push(push)  # a second solution replaces the check
    ids = [c.id for c in window.ep.seismic]
    assert ids.count(epp.SEISMIC_FEM_ID) == 1
    results = window.ep.end_plate_results()
    assert results.seismic_push is push and not results.ok
    html = window.ep.report_html(help_figures=False, picture=False)
    assert "Ensayo de deriva con CalculiX" in html
