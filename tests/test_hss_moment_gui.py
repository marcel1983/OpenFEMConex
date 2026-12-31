# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the moment connections to HSS columns and their F1 help, without OpenGL."""

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import hss_moment_project as mh  # noqa: E402
from openfemconex.gui import hss_moment_window  # noqa: E402
from openfemconex.gui.connection_picker import ConnectionPicker, type_family  # noqa: E402
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.hss_moment_panel import PAGES, MHForm, enabled, pages_used  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402
from openfemconex.runner import CcxError, find_ccx  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "momento_columna_hss.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    """The window without CalculiX: ``solve_mh`` stops after the analytic checks."""
    def missing(*_):
        raise CcxError("sin CalculiX")

    monkeypatch.setattr(hss_moment_window, "find_ccx", missing)
    w = MainWindow()
    monkeypatch.setattr(w, "_warn", lambda *_: None)
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    return w


def add(window, kind="moment_hss_diaphragm"):
    index = window.state.add_connection(kind)
    window.set_mode(mh.TYPE, index)
    return index


def test_picker_family(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in mh.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert type_family(kind) == "Momento"


def test_new_connections_and_shared_stages(window):
    i, j = add(window), add(window, "moment_hss_wt")
    conns = window.state.connections()
    assert (conns[i]["name"], conns[j]["name"]) == ("MT-1", "MT-2")
    assert window.ribbons.currentWidget() is window.mh_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.mh_ribbon._names)
    assert window.mh.error == ""
    calls = []
    window.solve_mh = lambda: calls.append("mh")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["mh"]


@pytest.mark.parametrize("kind", mh.KINDS)
def test_solve_fills_checks_tree_and_status(window, kind):
    add(window, kind)
    window.solve_mh()
    assert window.mh.checks.rowCount() > 30
    assert window.status_label.text().startswith("Cumple")
    assert "2 combinaciones calculadas" in window.log.toPlainText()
    texts, stack = [], [window.tree.topLevelItem(0)]
    while stack:
        node = stack.pop()
        texts.append(node.text(0))
        stack += [node.child(k) for k in range(node.childCount())]
    assert any(re.match(r"\S+: ratio máx\.", t) for t in texts)


def test_pages_and_fields_follow_the_detail(window):
    add(window)
    data = window.mh.data
    assert pages_used(data) == ["Viga", "Columna HSS", "Placa del alma",
                                "Diafragmas o placas pasantes", "Pernos del ala",
                                "Diseño sísmico"]
    on = enabled(data)
    assert on[("plates", "strip")] and not on[("plates", "top_weld_to_beam")]
    window.mh.update(("plates", "joint"), "fillet")
    assert "Pernos del ala" not in pages_used(window.mh.data)
    assert enabled(window.mh.data)[("plates", "top_weld_to_beam")]
    window.mh.update(("detail",), "wt")
    assert "WT" in pages_used(window.mh.data)
    assert not enabled(window.mh.data)[("bolts", "beam_lev")]
    window.mh.update(("detail",), "welded_directly")
    assert "Soldadura de las alas" in pages_used(window.mh.data)
    assert not enabled(window.mh.data)[("gap",)]


def test_seismic_page(window):
    add(window, "moment_hss_internal")
    assert "Diseño sísmico" in pages_used(window.mh.data)
    assert not enabled(window.mh.data)[("seismic", "restraint")]
    window.mh.update(("seismic", "system"), "omf")
    assert enabled(window.mh.data)[("seismic", "restraint")]
    window.solve_mh()
    assert window.status_label.text().startswith("No cumple")
    texts, stack = [], [window.tree.topLevelItem(0)]
    while stack:
        node = stack.pop()
        texts.append(node.text(0))
        stack += [node.child(k) for k in range(node.childCount())]
    assert any("AISC 341" in t for t in texts), texts
    window.mh.update(("seismic", "system"), "smf")
    assert "AISC 358-22 no precalifica" in window.mh.error


def test_load_columns_follow_the_opposite_beam(window):
    add(window)
    hidden = window.mh.combinations.source.hidden
    assert hidden() == set()
    window.mh.update(("two_sided",), False)
    assert hidden() == {"V2", "M2"}
    assert window.mh.combinations.combos.isColumnHidden(3 + mh.CASE_KEYS.index("V2"))


def test_pages_show_the_geometry_and_the_errors(window):
    add(window)
    info = window.mh.forms["Columna HSS"].info
    assert "Ancho total del diafragma" in info.text()
    window.mh.update(("column",), "HSS10.000X0.500")
    assert "cuadrado o rectangular" in info.text()


def test_only_rectangular_tubes_and_tees_are_offered(window):
    add(window)
    box = window.mh.forms["Columna HSS"].widgets[("column",)]
    labels = [box.itemText(i) for i in range(box.count())]
    assert "HSS10X10X1/2" in labels and "HSS10.000X0.500" not in labels
    box = window.mh.forms["WT"].widgets[("tee", "shape")]
    assert box.findText("WT8X28.5") >= 0


def test_report_files(window, tmp_path):
    window.state.open(EXAMPLE)
    window.state.path = tmp_path / "p.ocnx"
    window.set_mode(mh.TYPE, 0)
    window.solve_mh()
    path = window.generate_mh_report()
    page = path.read_text(encoding="utf-8")
    assert "momento de viga a columna HSS" in page
    for name in re.findall(r'src="(esquemas/[^"]+)"', page):
        assert (path.parent / name).exists(), name
    assert "esquemas/mh_external_diaphragm.png" in page
    assert window.export_mh_docx(str(tmp_path / "r.docx")).exists()
    assert window.export_mh_pdf(str(tmp_path / "r.pdf")).exists()


# ------------------------------------------------------------------ F1 help
def test_every_field_opens_an_existing_section():
    topic, _ = find_section("23")
    assert topics()[topic][0] == "Vigas a columna HSS"
    found = headings(topics()[topic][1])
    for title, fields in PAGES.items():
        assert MHForm.SECTIONS[title] in found, title
        for f in fields:
            assert f.help in found, f.label


@pytest.mark.parametrize("lang", ("es", "en"))
def test_figures_of_the_help_exist(lang):
    root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
    text = next(t for name, t in _files(lang) if name.startswith("23"))
    figures = re.findall(r"\]\((img/[^)]+)\)", text)
    assert len(figures) == 8
    assert all((root / f).exists() for f in figures)


# ------------------------------------------------------------------ CalculiX
def test_details_without_a_model_say_so(window):
    add(window, "moment_hss_wt")
    window.mh.update(("tee", "length"), "7 in")  # it does not reach both corners of the tube
    window.solve_mh()
    assert getattr(window, "mh_worker", None) is None \
        and "no hay modelo CalculiX" in window.log.toPlainText()


@pytest.mark.ccx
def test_solve_with_calculix(qtbot, monkeypatch, tmp_path):
    try:
        find_ccx()
    except CcxError:
        pytest.skip("CalculiX no está instalado")
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    add(w, "moment_hss_direct")
    w.state.save(tmp_path / "p.ocnx")
    w.state.settings.size = 25.0
    w.mh.combinations.only = {"LRFD-2"}
    w.solve_mh()
    assert w.mh_worker is not None
    qtbot.waitUntil(lambda: w.mh_worker is None, timeout=600_000)
    log = w.log.toPlainText()
    (label, side), = w.mh.fem_sides()
    assert label.startswith("LRFD-2") and side.results.converged, log
    assert w.mh_fem_box.currentText() == label
    assert w.mh.curve is not None and "K_s·L/EI" in log
    page = w.generate_mh_report().read_text(encoding="utf-8")
    assert "Verificaciones con demandas del FEM" in page
    assert "curva_momento_rotacion.png" in page
    assert w.export_mh_docx(str(tmp_path / "r.docx")).exists()
