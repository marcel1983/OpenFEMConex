# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Interface of the beam and column splices and their F1 help, without OpenGL."""

import os
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex.gui.connection_picker import ConnectionPicker  # noqa: E402
from openfemconex.gui.help import _files, headings, topics  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

EXAMPLE = Path(__file__).parents[1] / "examples" / "empalmes.ocnx"


@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    monkeypatch.setattr(w, "_solve_sp_fem", lambda: None)  # no CalculiX in these tests
    return w


def add_splice(window, kind="splice_beam"):
    index = window.state.add_connection(kind)
    window.set_mode("splice", index)
    return index


def walk(item, texts):
    texts.append(item.text(0))
    for i in range(item.childCount()):
        walk(item.child(i), texts)
    return texts


def test_picker_offers_every_splice(qtbot):
    from openfemconex.gui.state import SPLICE_KINDS

    picker = ConnectionPicker()
    qtbot.addWidget(picker)
    for kind in SPLICE_KINDS:
        assert picker.buttons[kind].isEnabled(), kind


def test_new_splices_and_shared_stages(window):
    i = add_splice(window, "splice_beam")
    j = add_splice(window, "splice_column")
    conns = window.state.connections()
    assert (conns[i]["name"], conns[i]["member"]) == ("EV-1", "beam")
    assert (conns[j]["name"], conns[j]["member"]) == ("EC-1", "column")
    assert window.ribbons.currentWidget() is window.sp_ribbon
    assert {"Cargas", "Análisis", "Reporte"} <= set(window.sp_ribbon._names)
    assert window.sp.error == ""
    calls = []
    window.solve_sp = lambda: calls.append("sp")
    window.analysis_panel.solve_requested.emit()
    assert calls == ["sp"]


def test_solve_fills_checks_tree_and_status(window):
    add_splice(window, "splice_column")
    window.solve_sp()
    assert window.sp.results and all(r.ok for r in window.sp.results)
    assert window.sp.results[0].combo.name == "Disposición de pernos"
    assert window.sp.checks.rowCount() > 20
    assert "Cumple" in window.status_label.text()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any("Empalme de columna pernado" in t for t in texts)
    assert any(t.startswith("Disposición de pernos: ratio máx.") for t in texts)


def test_editing_pages_and_toggles(window):
    add_splice(window, "splice_column")
    form = window.sp.forms["Cubreplacas de alma"]
    assert form.toggle.isEnabled() and form.toggle.isChecked()
    form.toggle.setChecked(False)
    assert window.state.connections()[0]["web"] is None
    assert window.sp.error == ""
    assert not window.sp.forms["Pernos de alma"].widgets[("web", "bolt_diameter")].isEnabled()
    form.toggle.setChecked(True)
    assert window.state.connections()[0]["web"]["rows"] == 3
    members = window.sp.forms["Miembros"]
    assert not members.widgets[("beam",)].isEnabled()
    assert members.widgets[("finished_ends",)].isEnabled()
    window.sp.update(("flange", "rows"), 2)
    assert window.state.connections()[0]["flange"]["rows"] == 2
    assert window.sp.combinations.source.hidden() == set()


def test_beam_splice_has_fixed_web_plates(window):
    add_splice(window, "splice_beam")
    assert not window.sp.forms["Cubreplacas de alma"].toggle.isEnabled()
    assert window.sp.combinations.source.hidden() == {"Vw", "Mw"}
    assert not window.sp.forms["Miembros"].widgets[("upper",)].isEnabled()


def test_bad_layout_shows_as_error(window):
    add_splice(window, "splice_beam")
    window.sp.update(("flange", "spacing"), "2 in")
    window.solve_sp()
    assert not window.sp.results[0].ok
    assert "No cumple" in window.status_label.text()
    assert "Disposición de pernos" in window.log.toPlainText()


def test_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE)
    conns = window.state.connections()
    assert [c["member"] for c in conns] == ["beam", "column"]
    window.set_mode("splice", 1)
    window.state.path = tmp_path / "p.ocnx"
    path = window.generate_sp_report()
    html = path.read_text(encoding="utf-8")
    assert "Reporte de verificación" in html and "esquemas/empalme_columna_fuerzas.png" in html
    assert (path.parent / "esquemas" / "empalme_columna_fuerzas.png").exists()
    assert window.export_sp_docx(str(tmp_path / "r.docx")).exists()
    pdf = window.export_sp_pdf(str(tmp_path / "r.pdf"))
    assert pdf.exists() and pdf.stat().st_size > 10000


def test_every_field_names_a_section_of_topic_10():
    from openfemconex.gui import splice_panel

    spanish = next(text for name, text in _files("es") if name.startswith("10"))
    known = headings(spanish)
    for page, fields in splice_panel.PAGES.items():
        for f in fields:
            assert f.help in known, (page, f.label, f.help)
    for section in splice_panel.SPForm.SECTIONS.values():
        assert section in known


def test_f1_on_a_splice_field(window, monkeypatch):
    add_splice(window, "splice_column")
    window.show_sp_page("Miembros")
    widget = window.sp.forms["Miembros"].widgets[("filler_developed",)]
    calls = []
    monkeypatch.setattr(window, "show_help", lambda topic=0, section="":
                        calls.append((topic, section)))
    window.show()
    widget.setFocus()
    from PySide6.QtWidgets import QApplication

    QApplication.processEvents()
    window.context_help()
    topic, section = calls[-1]
    assert topics()[topic][0] == "Empalmes de vigas y columnas" and section == "Rellenos"


def test_help_figures_exist():
    import re

    for lang in ("es", "en"):
        text = next(t for name, t in _files(lang) if name.startswith("10"))
        figures = re.findall(r"\]\((img/[^)]+)\)", text)
        assert len(figures) == 6
        root = Path(__file__).parents[1] / "src" / "openfemconex" / "help"
        for f in figures:
            assert (root / f).exists(), f


def test_welded_beam_pages(window):
    add_splice(window, "splice_beam_welded")
    data = window.state.connections()[0]
    assert (data["configuration"], data["name"]) == ("welded_plates", "EV-1")
    flange = window.sp.forms["Cubreplacas de ala"].widgets
    assert flange[("flange", "width")].isEnabled()
    assert not flange[("flange", "rows")].isEnabled()
    assert not window.sp.forms["Pernos de ala"].widgets[("flange", "bolt_diameter")].isEnabled()
    welds = window.sp.forms["Soldaduras"].widgets
    assert welds[("weld", "size")].isEnabled() and not welds[("weld", "joint")].isEnabled()
    assert window.sp.forms["Pernos de alma"].widgets[("web", "bolt_diameter")].isEnabled()
    window.solve_sp()
    assert window.sp.results and "Cumple" in window.status_label.text()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any("Empalme de viga con cubreplacas soldadas" in t for t in texts)


def test_cjp_beam_and_groove_column_pages(window):
    add_splice(window, "splice_beam_cjp")
    welds = window.sp.forms["Soldaduras"].widgets
    assert welds[("weld", "access_length")].isEnabled()
    assert not welds[("weld", "size")].isEnabled()
    assert not window.sp.forms["Cubreplacas de alma"].widgets[("web", "height")].isEnabled()
    assert not window.sp.forms["Miembros"].widgets[("gap",)].isEnabled()
    add_splice(window, "splice_column_groove")
    welds = window.sp.forms["Soldaduras"].widgets
    assert welds[("weld", "flange_throat")].isEnabled()
    window.sp.update(("weld", "joint"), "cjp")
    assert not welds[("weld", "flange_throat")].isEnabled()
    assert window.sp.combinations.source.hidden() == set()
    window.solve_sp()
    assert window.sp.results[0].combo.name != "Disposición de pernos"  # no bolts


def test_welded_example_opens_and_reports(window, tmp_path):
    window.state.open(EXAMPLE.with_name("empalmes_soldados.ocnx"))
    window.set_mode("splice", 3)
    window.state.path = tmp_path / "p.ocnx"
    html = window.generate_sp_report().read_text(encoding="utf-8")
    assert "esquemas/empalme_soldaduras.png" in html and "Mw" in html


def test_solve_runs_calculix_on_the_ticked_combinations(window, qtbot, monkeypatch):
    """Resolver hands the ticked combinations of a bolted splice to splice_fem (here a
    stand-in) and lists the solved ones in Análisis › Resultados."""
    from openfemconex import splice_fem
    from openfemconex.gui import splice_window as spw
    from openfemconex.gui.splice_window import SpliceWindow

    add_splice(window, "splice_beam")
    m = splice_fem.build_model(window.sp.connection(), fast=True)
    calls = []

    def solver(splice, combo, out, **kwargs):
        calls.append(combo.name)
        n = len(m.bolts)
        res = splice_fem.FemResult(True, 1.0, [10e3] * n, [0.3] * n, 0.002, 0.1, 0.0, 0.0)
        return [splice_fem.FemSide("viga", combo.name, res, m,
                                   splice_fem.fem_checks(splice, res, m, combo=combo.name))]

    monkeypatch.setattr(splice_fem, "solve_combination", solver)
    monkeypatch.setattr(splice_fem, "moment_rotation", fake_curve)
    monkeypatch.setattr(spw, "find_ccx", lambda path=None: "ccx")
    monkeypatch.setattr(window, "_solve_sp_fem", lambda: SpliceWindow._solve_sp_fem(window))
    window.solve_sp()
    qtbot.waitUntil(lambda: getattr(window, "sp_worker", None) is None, timeout=300_000)
    assert calls and set(calls) <= {c.name for c in window.sp.combination_list()}
    assert window.sp_fem_box.count() == len(calls)
    assert window.sp_solve_button.isEnabled()
    ids = {c.id for r in window.sp.results for c in r.all_checks}
    assert "splice.fem_flange_bolt" in ids
    # beams always get the moment-rotation curve
    assert window.sp.curve is not None
    assert "Curva momento-giro" in window.log.toPlainText()
    html = window.sp.report_html(help_figures=False, picture=False)
    assert "Modelo CalculiX" in html and "Curva momento-giro" in html


def fake_curve(splice, out, **kwargs):
    from openfemconex import splice_fem

    points = [(0.0, 0.0), (0.001, 200e6), (0.01, 600e6), (0.03, 700e6)]
    return splice_fem.SpliceCurve(points, [0.0, 0.5, 4.0, 10.0], 800e6, 2e5 * 1e9, 1000.0,
                                  True)


def test_welded_column_solves_without_the_optional_curve(window, qtbot, monkeypatch):
    """Welded splices go to CalculiX too; a column gets the curve only when ticked."""
    from openfemconex import splice_fem
    from openfemconex.gui import splice_window as spw
    from openfemconex.gui.splice_window import SpliceWindow

    add_splice(window, "splice_column_groove")
    members = window.sp.forms["Miembros"].widgets
    assert members[("curve",)].isEnabled()
    assert not window.sp.wants_curve()
    calls, curves = [], []

    def solver(splice, combo, out, **kwargs):
        calls.append(combo.name)
        return []

    monkeypatch.setattr(splice_fem, "solve_combination", solver)
    monkeypatch.setattr(splice_fem, "moment_rotation",
                        lambda *a, **k: curves.append(1) or fake_curve(*a, **k))
    monkeypatch.setattr(spw, "find_ccx", lambda path=None: "ccx")
    monkeypatch.setattr(window, "_solve_sp_fem", lambda: SpliceWindow._solve_sp_fem(window))
    window.solve_sp()
    qtbot.waitUntil(lambda: getattr(window, "sp_worker", None) is None, timeout=300_000)
    assert calls and not curves and window.sp.curve is None
    members[("curve",)].setChecked(True)
    assert window.sp.wants_curve() and window.state.connections()[0]["curve"] is True
    window.solve_sp()
    qtbot.waitUntil(lambda: getattr(window, "sp_worker", None) is None, timeout=300_000)
    assert curves and window.sp.curve is not None


def test_beam_has_no_curve_option(window):
    add_splice(window, "splice_beam")
    assert not window.sp.forms["Miembros"].widgets[("curve",)].isEnabled()
    assert window.sp.wants_curve()


def test_seismic_page_and_capacity_combinations(window):
    add_splice(window, "splice_column")
    form = window.sp.forms["Diseño sísmico"]
    widgets = form.widgets
    assert not widgets[("seismic", "story_height")].isEnabled()
    box = widgets[("seismic", "system")]
    box.setCurrentIndex(box.findData("SMF"))
    box.activated.emit(box.currentIndex())
    assert window.state.connections()[0]["seismic"]["system"] == "SMF"
    assert widgets[("seismic", "story_height")].isEnabled()
    assert not widgets[("seismic", "protected")].isEnabled()  # beams only
    widgets[("seismic", "splice_height")].setText("3 ft")
    widgets[("seismic", "splice_height")].editingFinished.emit()
    window.solve_sp()
    names = [r.combo.name for r in window.sp.results]
    assert "D2.5b" in names and "AISC 341-22" in names
    assert window.sp.splice_results().seismic
    texts = walk(window.tree.topLevelItem(0), [])
    assert any(t.startswith("AISC 341-22:") for t in texts)


def test_end_plate_beam_splice_pages(window):
    add_splice(window, "splice_beam_end_plate")
    data = window.state.connections()[0]
    assert (data["configuration"], data["name"]) == ("end_plate", "EV-1")
    plates = window.sp.forms["Placas de extremo"].widgets
    assert plates[("end_plate", "thickness")].isEnabled()
    assert plates[("end_plate", "pext")].isEnabled()  # 4E: extended
    assert not plates[("end_plate", "pb")].isEnabled()
    assert not window.sp.forms["Pernos de ala"].widgets[("flange", "bolt_diameter")].isEnabled()
    window.solve_sp()
    assert window.sp.results and "Cumple" in window.status_label.text()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any("placas de extremo" in t.lower() for t in texts)


def test_column_butt_plate_pages_and_stiffeners_toggle(window):
    add_splice(window, "splice_column_butt")
    data = window.state.connections()[0]
    assert (data["configuration"], data["name"]) == ("butt_plate", "EC-1")
    plate = window.sp.forms["Placa de tope"].widgets
    assert plate[("butt", "thickness")].isEnabled()
    assert window.sp.forms["Soldaduras"].widgets[("weld", "electrode")].isEnabled()
    assert not window.sp.forms["Miembros"].widgets[("gap",)].isEnabled()
    ribs = window.sp.forms["Atiezadores"]
    assert ribs.toggle.isEnabled() and not ribs.toggle.isChecked()
    assert not ribs.widgets[("stiffeners", "thickness")].isEnabled()
    ribs.toggle.setChecked(True)
    data = window.state.connections()[0]
    assert data["stiffeners"]["count"] == 2 and window.sp.error == ""
    assert ribs.widgets[("stiffeners", "count")].isEnabled()
    window.sp.update(("stiffeners", "count"), 3)
    window.solve_sp()
    assert window.sp.results and "Cumple" in window.status_label.text()
    texts = walk(window.tree.topLevelItem(0), [])
    assert any("placa de tope" in t.lower() for t in texts)
    assert any(t.startswith("Disposición") or "disposición" in t.lower() for t in texts)


def test_stiffeners_toggle_is_off_outside_the_butt_plate(window):
    add_splice(window, "splice_column")
    assert not window.sp.forms["Atiezadores"].toggle.isEnabled()
    assert not window.sp.forms["Placa de tope"].widgets[("butt", "thickness")].isEnabled()
