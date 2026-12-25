# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the embedded plate in concrete and its F1 help, without OpenGL."""

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex import embedded_plate_fem as ef  # noqa: E402
from openfemconex import embedded_plate_project as ep  # noqa: E402
from openfemconex import shear_tab_fem as sf  # noqa: E402
from openfemconex.gui import embedded_plate_window as pew  # noqa: E402
from openfemconex.gui.connection_picker import (  # noqa: E402
    ConnectionPicker,
    families,
    type_family,
)
from openfemconex.gui.embedded_plate_panel import PAGES, PEForm, enabled  # noqa: E402
from openfemconex.gui.help import _files, find_section, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "placa_embebida.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    # CalculiX is tested on its own (test_fem_run_through_the_worker uses a fake solver)
    monkeypatch.setattr(w, "_solve_pe_fem", lambda: None)
    return w


def add(window, kind="embedded_wall"):
    index = window.state.add_connection(kind)
    window.set_mode(ep.TYPE, index)
    return index


def test_picker_family(qtbot):
    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in ep.KINDS:
        assert picker.buttons[kind].isEnabled()
        assert type_family(kind) == "Placa embebida en concreto"
    names = [name for name, _ in families()]
    assert len(names) == len(set(names))


def test_new_connections_and_shared_stages(window):
    i, j = add(window), add(window, "embedded_column")
    conns = window.state.connections()
    assert (conns[i]["name"], conns[j]["name"]) == ("PE-1", "PE-2")
    assert conns[j]["member"]["kind"] == "column"
    assert window.ribbons.currentWidget() is window.pe_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.pe_ribbon._names)
    assert window.pe.error == ""
    calls = []
    window.solve_pe = lambda: calls.append("pe")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["pe"]


@pytest.mark.parametrize("kind", ep.KINDS)
def test_solve_fills_checks_tree_and_status(window, kind):
    add(window, kind)
    window.solve_pe()
    assert window.pe.results[0].combo.name == "Disposición de pernos"
    assert window.pe.checks.rowCount() > 40
    text = window.status_label.text()
    assert text.startswith("Cumple") and "Disposición" not in text
    assert "combinaciones calculadas" in window.log.toPlainText()
    item = window.tree.topLevelItem(0)
    texts, stack = [], [item]
    while stack:
        node = stack.pop()
        texts.append(node.text(0))
        stack += [node.child(k) for k in range(node.childCount())]
    assert any(re.match(r"\S+: ratio máx\.", t) for t in texts)


def test_fields_follow_the_configuration(window):
    add(window)
    on = enabled(window.pe.data)
    assert not on[("member", "width")] and on[("member", "left")]
    assert not on[("plate", "lines")] and not on[("bars", "diameter")]
    window.pe.update(("configuration",), "extended")
    window.pe.update(("bars", "use"), True)
    window.pe.update(("hairpins", "use"), True)
    on = enabled(window.pe.data)
    assert on[("plate", "lines")] and on[("bars", "diameter")] and on[("hairpins", "diameter")]
    assert not on[("tension_bars", "diameter")]
    add(window, "embedded_column")
    on = enabled(window.pe.data)
    assert on[("member", "width")] and not on[("member", "left")]


def test_seismic_page(window):
    add(window)
    assert not enabled(window.pe.data)[("seismic", "option")]
    window.pe.data.pop("seismic")  # a project saved before the page existed
    window.pe.update(("seismic", "use"), True)
    on = enabled(window.pe.data)
    assert on[("seismic", "option")]
    assert not on[("seismic", "Ry")] and not on[("seismic", "Vmax")]
    assert "sismo" in window.pe.status()[0]  # it still needs a case of type E
    window.pe.update(("seismic", "option"), "yield")
    assert enabled(window.pe.data)[("seismic", "Ry")]
    window.pe.data["cases"].append({"name": "E", "type": "E", "V": "2 kip", "P": "4 kip"})
    window.pe.data["combinations"]["SDS"] = 1.0
    window.solve_pe()
    names = [r.combo.name for r in window.pe.results]
    assert any(n.endswith("fluencia") for n in names)
    window.show_pe_page("Sismo")
    assert window.properties.currentWidget() is window.pe.pages["Sismo"]


def test_bad_layout_and_bad_data(window):
    add(window)
    window.pe.update(("studs", "pitch"), "2 in")
    window.solve_pe()
    assert "No cumple" in window.status_label.text()
    window.pe.update(("studs", "length"), "20 in")
    assert "no válidos" in window.pe.status()[0]


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    conns = window.state.connections()
    assert {c["type"] for c in conns} == {ep.TYPE}
    window.set_mode(ep.TYPE, 0)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_pe_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html and "esquemas/pe_traccion.png" in html
    assert (path.parent / "esquemas" / "pe_traccion.png").exists()
    assert window.export_pe_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_pe_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


# -- CalculiX ------------------------------------------------------------------------
def fake_side(st, name="LRFD-2"):
    m = sf.build_model(st, fast=True)
    res = sf.FemResult(True, 1.0, [30e3] * len(m.bolt_xz), [1.0] * len(m.bolt_xz), 90e3, 0.0,
                       7e6, 900.0, 500.0, 0.012, 0.003, 0.001, 78.0, 12)
    n = len(m.anchorage.stud_yz)
    res.anchorage = ef.AnchorResult([10e3] * n, [(0.0, -90e3 / n)] * n, 10e3 * n, 15e3,
                                    (0.0, -90.0))
    return sf.FemSide("viga", name, res, m, sf.fem_checks(st, res, m, combo=name))


def synthetic_curve():
    return sf.ShearTabCurve(
        points=[(0.0, 0.0), (0.01, 5e6), (0.02, 7e6), (0.04, 8e6), (0.06, 12e6)],
        shears=[0, 60e3, 90e3, 96e3, 96e3], bolt_deformations=[0, 0.2, 0.4, 0.5, 0.8],
        flange_closing=[0, 2, 4, 8, 12.0], flange_gap=12.7, V=96e3, Vs=60e3,
        span=9144.0, EI=200e3 * 2.743e8, required=0.03, converged=True,
        anchor_ratios=[0, 0.3, 0.6, 0.9, 1.1])


def test_fem_run_through_the_worker(window, tmp_path, monkeypatch, qtbot):
    add(window)
    window.state.path = tmp_path / "p.ocnx"
    calls = []

    def solver(st, combo, out, **kwargs):
        calls.append(combo.name)
        return [fake_side(st, combo.name)]

    monkeypatch.setattr(sf, "solve_combination", solver)
    monkeypatch.setattr(sf, "moment_rotation", lambda *a, **k: synthetic_curve())
    monkeypatch.setattr(pew, "find_ccx", lambda path=None: "ccx")
    monkeypatch.setattr(window, "_solve_pe_fem",
                        lambda: pew.EmbeddedPlateWindow._solve_pe_fem(window))
    window.solve_pe()
    qtbot.waitUntil(lambda: getattr(window, "pe_worker", None) is None, timeout=300_000)
    assert calls and set(calls) <= {c.name for c in window.pe.combination_list()}
    assert window.pe_fem_box.count() == len(calls)
    assert window.pe_solve_button.isEnabled()
    curve = window.pe.curve
    assert curve is not None
    # between 0.9 at 0.04 rad and 1.1 at 0.06 rad: it ends the curve before the flange
    assert curve.theta_anchor == pytest.approx(0.05)
    assert curve.theta_available == pytest.approx(0.05)
    html = window.generate_pe_report().read_text(encoding="utf-8")
    combo = html.split(f"Combinación {calls[0]}")[1]
    assert combo.index("Modelo CalculiX") < combo.index("Verificaciones analíticas")
    assert "Pernos de cabeza en el modelo CalculiX" in combo
    assert "FEM: aplastamiento del concreto bajo la placa embebida" in combo
    assert "rotura de los pernos de cabeza o del concreto" in html
    window.pe.calculate()  # new analytic results drop the curve
    assert window.pe.curve is None


def test_every_field_names_a_section_of_topic_18():
    spanish = next(text for name, text in _files("es") if name.startswith("18"))
    known = headings(spanish)
    for page, fields in PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    assert set(PEForm.SECTIONS.values()) <= set(known)
    english = next(text for name, text in _files("en") if name.startswith("18"))
    assert len(headings(english)) == len(known)
    assert find_section("18", "Pernos de cabeza", "en")[1] == "Headed studs"


def test_f1_on_a_stud_field(window, monkeypatch):
    add(window)
    window.show_pe_page("Pernos de cabeza")
    widget = window.pe.forms["Pernos de cabeza"].widgets[("studs", "length")]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Placa embebida en concreto"
    assert section == "Pernos de cabeza"


def test_help_figures_exist():
    root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("18"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 5
        assert all((root / f).exists() for f in figures)


def test_tree_clicks(window):
    add(window)
    window._pe_tree_clicked("pe_page", (0, "Pernos de cabeza"))
    assert window.properties.currentWidget() is window.pe.pages["Pernos de cabeza"]
    window._pe_tree_clicked("pe_loads", 0)
    assert window.central.currentWidget() is window.pe.combinations


def test_clicking_the_parts_in_the_tree_stays_in_the_connection(window):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTreeWidgetItem

    add(window)
    for data in (("pe_page", (0, "Pernos de cabeza")), ("pe_loads", 0), ("pe_checks", 0)):
        item = QTreeWidgetItem(["parte"])
        item.setData(0, Qt.ItemDataRole.UserRole, data)
        window._tree_clicked(item)
        assert window.mode == "embedded_plate" and window.pe.index == 0, data
