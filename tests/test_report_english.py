# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Reports of the connection types in English: no Spanish text left."""

import html
import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex.i18n import set_language, tr  # noqa: E402
from openfemconex.report import clause_text, combo_text, translate_blocks  # noqa: E402

EXAMPLES = Path(__file__).parents[1] / "examples"
SPANISH = re.compile(r"\b(de|del|la|las|los|el|con|sin|por|para|que|una?|placa|pernos?|"
                     r"viga|columna|soldadura|alma|ala|cumple|rige|tabla|parte|guía)\b|ción\b|[ñ¿áéíóú]",
                     re.IGNORECASE)


def spanish_texts(page: str) -> list[str]:
    """Texts of an HTML report that look Spanish, without the identification card (the
    project data are the user's own words) and the formulas."""
    page = re.sub(r"<table class=\"ficha\">.*?</table>", " ", page, flags=re.S)
    page = re.sub(r"<(math|style|title)\b.*?</\1>", " ", page, flags=re.S)
    texts = (html.unescape(t).strip() for t in re.split(r"<[^>]+>", page))
    return sorted({t for t in texts if t and SPANISH.search(t)})


@pytest.fixture
def english():
    set_language("en")
    yield
    set_language("es")


@pytest.fixture
def window(qtbot, monkeypatch, english):
    from openfemconex.gui.main import MainWindow

    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)
    return w


def test_blocks_are_translated_only_in_english():
    blocks = [("h2", "Cargas"), ("p", "Cálculo analítico.", "note"),
              ("figs", "Esquemas", [("Configuraciones", "a.png")], False),
              ("table", ["Elemento"], [[("ok", "Cumple"), "12 mm"]], set())]
    assert translate_blocks(blocks) is blocks
    set_language("en")
    try:
        out = translate_blocks(blocks)
    finally:
        set_language("es")
    assert out[0] == ("h2", "Loads")
    assert out[1] == ("p", "Analytic design.", "note")
    assert out[2] == ("figs", "Diagrams", [("Configurations", "a.png")], False)
    assert out[3][2] == [[("ok", "OK"), "12 mm"]]


def test_end_plate_curve_labels(english):
    assert tr("Rotación θ [mrad]") == "Rotation θ [mrad]"
    assert tr("Momento M [{unit}]", unit="kip⋅ft") == "Moment M [kip⋅ft]"


@pytest.mark.parametrize("index", range(7))
def test_column_on_beam_report_in_english(window, tmp_path, monkeypatch, index):
    from openfemconex import column_on_beam_project as cp

    window.state.open(EXAMPLES / "columna_sobre_viga.ocnx")
    window.set_mode(cp.TYPE, index)
    window.state.path = tmp_path / "p.ocnx"
    monkeypatch.setattr(window, "_solve_cb_fem", lambda: None)
    window.solve_cb()
    page = window.generate_cb_report().read_text(encoding="utf-8")
    assert "Design check report" in page
    assert spanish_texts(page) == []


@pytest.mark.parametrize("index", range(8))
@pytest.mark.parametrize("comply", (True, False))
def test_beam_on_column_report_in_english(english, index, comply):
    import json

    from openconex.units import UnitSystem

    from openfemconex import bc_fem
    from openfemconex import beam_on_column_project as bp

    project = json.loads((EXAMPLES / "viga_sobre_columna.ocnx").read_text(encoding="utf-8"))
    data = project["openfemconex"]["connections"][index]
    if not comply:  # with every recommendation of the loads
        for case in data["cases"]:
            for key in ("V1", "V2", "M1", "M2"):
                if case.get(key):
                    value, unit = case[key].split(maxsplit=1)
                    case[key] = f"{20 * float(value):g} {unit}"
    results = bp.run(data, UnitSystem())
    assert results.ok == comply
    conn = bp.build(data, UnitSystem())
    model = bc_fem.build_model(conn, fast=True)
    load = 100.0 if comply else 1e4
    res = bc_fem.FemResult(comply, 1.0 if comply else 0.4, [load * 100] * 4, [load] * 4,
                           {"top": (load, load), "plate": (load, load)},
                           dict.fromkeys(("beam", "column", "plate", "stiffeners"),
                                         0.0 if comply else 0.2))
    for r in results.combos[:2]:
        r.fem = [bc_fem.FemSide("viga", r.combo.name, res, model,
                                bc_fem.fem_checks(conn, res, model, combo=r.combo.name))]
    results.curves = {
        "rotation": bc_fem.CBCurve("y", [(0.0, 0.0), (0.01, 6e7), (0.03, 1e8)],
                                   [0.0, 1e5, 2e5], 1.8e5, 3e8, 2.3e13, 380.0, comply),
        "lateral": bc_fem.LateralCurve([(0.0, 0.0), (1.0, load)], [0.0, 1.0], 0.5, 1e-6,
                                       comply)}
    page = bp.report_html(data, results, UnitSystem(), {"name": "P"}, figures="f",
                          fem_figures={"curva_rotation": "a.png", "curva_lateral": "b.png"})
    assert "Design check report" in page
    assert spanish_texts(page) == []


def _shear_configurations():
    from openfemconex.shear_tab_project import CONFIGURATIONS, HSS_TEMPLATES

    return [*CONFIGURATIONS, *HSS_TEMPLATES]


@pytest.mark.parametrize("configuration", _shear_configurations())
def test_shear_tab_report_in_english(english, configuration):
    from openconex.units import UnitSystem

    from openfemconex import shear_tab_project as stp

    data = stp.new_connection("CS-1", configuration)
    data["rotation"].update(drift_check=True, drift="2 %")
    results = stp.run(data, UnitSystem())
    page = stp.report_html(data, results, UnitSystem(), {"name": "P"})
    assert "Design check report" in page
    assert spanish_texts(page) == []


def _splice_configurations():
    from openfemconex.splice_project import MEMBER_CONFIGURATIONS

    return [(m, c) for m, confs in MEMBER_CONFIGURATIONS.items() for c in confs]


@pytest.mark.parametrize("member, configuration", _splice_configurations())
def test_splice_report_in_english(english, member, configuration):
    from openconex.units import UnitSystem

    from openfemconex import splice_project as sp

    data = sp.new_connection("E-1", member, configuration)
    data["seismic"] = {"system": "SMF", "splice_height": "1.5 m", "clear_height": "4 m",
                       "story_height": "4.5 m", "distance": "1 m", "protected": "0.5 m"}
    results = sp.run(data, UnitSystem())
    page = sp.report_html(data, results, UnitSystem(), {"name": "P"})
    assert "Seismic design per AISC 341-22" in page
    assert spanish_texts(page) == []


def _hss_kinds():
    from openfemconex.hss_splice_project import KINDS, STIFFENED

    return [(k, m, s) for k, c in KINDS.items() for m in ("column", "beam")
            for s in (False, True) if not s or c in STIFFENED]


@pytest.mark.parametrize("kind, member, stiffeners", _hss_kinds())
def test_hss_splice_report_in_english(english, kind, member, stiffeners):
    from openconex.units import UnitSystem

    from openfemconex import hss_splice_project as hp

    data = hp.new_connection("ET-1", kind)
    data["member"] = member
    data["seismic"] = {"system": "SMF", "splice_height": "1.5 m", "clear_height": "4 m",
                       "story_height": "4.5 m"}
    if stiffeners:
        data["stiffeners"] = dict(hp.STIFFENERS, walls=True)
    results = hp.run(data, UnitSystem())
    page = hp.report_html(data, results, UnitSystem(), {"name": "P"})
    assert "Design check report" in page
    assert spanish_texts(page) == []


def _angle_configurations():
    from openfemconex.angle_splice_project import CONFIGURATIONS

    return list(CONFIGURATIONS)


@pytest.mark.parametrize("configuration", _angle_configurations())
def test_angle_splice_report_in_english(english, configuration):
    from openconex.units import UnitSystem

    from openfemconex import angle_splice_project as ap

    data = ap.new_connection("EA-1", ap.KIND_2L if configuration in ap.DOUBLE else ap.KIND_L)
    data["configuration"] = configuration
    data["bolts"]["slip_critical"] = True
    results = ap.run(data, UnitSystem())
    page = ap.report_html(data, results, UnitSystem(), {"name": "P"})
    assert "Design check report" in page
    assert spanish_texts(page) == []


@pytest.mark.parametrize("index", range(2))
@pytest.mark.parametrize("grout", (False, True))
def test_through_bolt_report_in_english(english, index, grout):
    import json

    from openconex.units import UnitSystem

    from openfemconex import through_bolt_project as tp

    project = json.loads((EXAMPLES / "pernos_pasantes.ocnx").read_text(encoding="utf-8"))
    data = project["openfemconex"]["connections"][index]
    data.setdefault("shear", {})["type"] = "grout" if grout else "friction"
    data["name"] = "PP"  # the user's own words stay as written
    for i, combo in enumerate(data["combinations"].get("custom", [])):
        combo["name"] = f"C{i}"
    results = tp.run(data, UnitSystem())
    page = tp.report_html(data, results, UnitSystem(), {"name": "P"})
    assert "Design check report" in page
    assert spanish_texts(page) == []


@pytest.mark.parametrize("kind", ("truss_support_hss", "truss_support_w"))
def test_truss_report_in_english(english, kind):
    from openconex.units import UnitSystem

    from openfemconex import truss_project as tp

    data = tp.new_connection("AA-1", kind)
    data["bolts"]["slip_critical"] = True
    results = tp.run(data, UnitSystem())
    page = tp.report_html(data, results, UnitSystem(), {"name": "P"})
    assert "Design check report" in page
    assert spanish_texts(page) == []


def test_references_and_combination_labels(english):
    """References built with values and the labels of the checks without a combination."""
    assert clause_text("AISC 360-22 J3.7, J3.10; AISC Manual Parte 7; FEM") == \
        "AISC 360-22 J3.7, J3.10; AISC Manual Part 7; FEM"
    assert clause_text("Tabla J3.4") == "Table J3.4"
    assert combo_text("LRFD-1 · viga") == "LRFD-1 · beam"
    assert combo_text("Disposición de pernos") != "Disposición de pernos"
    set_language("es")
    assert clause_text("AISC Manual Parte 7") == "AISC Manual Parte 7"


@pytest.mark.parametrize("kind", ["moment_welded_flange", "moment_wuf_w", "moment_rbs",
                                  "moment_welded_flange_plate", "moment_bfp"])
def test_welded_moment_report_in_english(english, kind):
    from openconex.units import UnitSystem

    from openfemconex import end_plate_project as epp
    from openfemconex import welded_moment as wm

    data = wm.new_connection("MS-1", kind)
    results = epp.run(data, UnitSystem())
    page = epp.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img")
    assert "Design check report" in page
    assert spanish_texts(page) == []


@pytest.mark.parametrize("kind", ["bracing_plates", "bracing_angles", "bracing_welded",
                                  "bracing_web", "bracing_hss", "bracing_hss_through"])
def test_bracing_report_in_english(english, kind):
    from openconex.units import UnitSystem

    from openfemconex import bracing_project as bp

    data = bp.new_connection("AR-1", kind)
    for case in data["cases"]:  # overloaded: the report also gives its recommendations
        case["P1"] = f"{8 * float(case['P1'].split()[0])} kN"
    data["upper_gusset"]["work_x"] = data["upper_gusset"]["work_y"] = "1 in"
    results = bp.run(data, UnitSystem())
    page = bp.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img")
    assert "Design check report" in page and "Recommendations" in page
    assert spanish_texts(page) == []


@pytest.mark.parametrize(("kind", "changes"), [
    ("w_web", {}), ("w_web", {"w_joint": "weld", "w_part": "angles", "w_section": "L3X3X1/2"}),
    ("w_flanges", {"w_plates": True}), ("w_flanges", {"w_joint": "weld", "w_plates": True}),
])
def test_w_brace_report_in_english(english, kind, changes):
    from openconex.units import UnitSystem

    from openfemconex import bracing_project as bp
    from openfemconex import bracing_w as bw

    data = bp.new_connection("AR-1")
    data["upper"].update(bw.DEFAULTS[kind], kind=kind, **changes)
    for case in data["cases"]:
        case["P1"] = f"{8 * float(case['P1'].split()[0])} kN"
    results = bp.run(data, UnitSystem())
    assert not results.ok
    page = bp.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img")
    assert "Recommendations" in page
    assert spanish_texts(page) == []


@pytest.mark.parametrize("changes", [{"plate_thickness": "1/2 in"}, {"w_joint": "weld"}])
def test_seismic_w_brace_report_in_english(english, changes):
    from openconex.units import UnitSystem

    from openfemconex import bracing_project as bp
    from openfemconex import bracing_w as bw

    data = bp.new_connection("AR-1")
    data["upper"].update(bw.DEFAULTS["w_flanges"], kind="w_flanges", w_plates=True, **changes)
    data["seismic"] = {"system": "SCBF", "clearance": "linear", "clear_length": ""}
    data["cases"].append({"name": "E", "type": "E", "P1": "300 kN"})
    data["combinations"] = {"methods": ["LRFD"], "omega0": 2.0, "SDS": 1.0, "rho": 1.0}
    results = bp.run(data, UnitSystem())
    page = bp.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img")
    assert "Recommendations" in page and "moment-rotation curves" in page
    assert spanish_texts(page) == []



def test_bracing_advice_and_fields_in_english(english):
    from openfemconex import bracing_advice as ba
    from openfemconex import bracing_hss as bh
    from openfemconex.gui.bracing_panel import NOTES, PAGES

    texts = [t for _, t in ba.ADVICE + ba.ANGLE_ADVICE + bh.ADVICE] + [*NOTES.values(), *PAGES]
    for fields in PAGES.values():
        texts += [t for f in fields for t in (f.label, f.tip) if t]
    assert [t for t in texts if tr(t) == t and SPANISH.search(t)] == []


def chevron(option):
    from openfemconex import chevron_project as cp

    data = cp.new_connection("CH-1", option if option in cp.KINDS else "chevron_inverted")
    if option == "angles":
        data["lower_gusset"]["to_beam"] = "angles"
        data["lower_right"].update(kind="hss_bolted", rows=3, lines=2, gage="3 in", tip="26 in",
                                   lap_thickness="1 in")
    if option == "stiffeners":
        data["method"] = "concentrated"
        data["stiffeners"]["use"] = True
        data["member"]["span"] = ""
        data["lower_right"].update(kind="angle", section="L4X4X1/2")
    if option == "zones":
        data["method"] = "concentrated"
        data["lower_gusset"]["work_point"] = "1 in"
    if option in ("OCBF", "SCBF"):
        data["seismic"].update(system=option, limited_beam=True, brace_strength="1 kN",
                               brace_stiffness="1 kN/mm")
        data["lower_right"]["length"] = "3.6 m"
        data["combinations"].update(SDS=1.0, omega0=2.0)
        data["cases"][-1].update(name="E", type="E")
    for case in data["cases"]:  # overloaded: the report also gives its recommendations
        for key in ("Plr", "Pll", "Pur", "Pul"):
            if key in case:
                case[key] = f"{8 * float(case[key].split()[0])} kN"
    return data


@pytest.mark.parametrize("option", ["chevron_inverted", "chevron_v", "chevron_x", "angles",
                                    "stiffeners", "zones", "OCBF", "SCBF"])
def test_chevron_report_in_english(english, option):
    from openconex.units import UnitSystem

    from openfemconex import chevron_project as cp

    data = chevron(option)
    results = cp.run(data, UnitSystem())
    page = cp.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img")
    assert "Design check report" in page and "Recommendations" in page
    assert spanish_texts(page) == []


@pytest.mark.parametrize("option", ["chevron_x", "angles", "stiffeners", "SCBF"])
def test_chevron_report_with_calculix_in_english(english, tmp_path, option):
    from openconex.units import UnitSystem

    from openfemconex import ch_curves
    from openfemconex import chevron_project as cp
    from test_ch_fem import curves, fake_side

    data = chevron(option)
    results = cp.run(data, UnitSystem())
    results.combos[-1].fem = [fake_side(cp.build(data, UnitSystem()), tmp_path)]
    results.curves = curves()
    page = cp.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img",
                          fem_figures={"curves": {"lower": "c.png"}})
    assert "CalculiX model" in page and spanish_texts(page) == []
    for side in ("right", "left"):
        for role in ("lower", "upper"):
            title = ch_curves.run_title(f"{role}.{side}")
            assert tr(title) != title


def test_chevron_advice_and_fields_in_english(english):
    from openfemconex import chevron_advice as ca
    from openfemconex import chevron_project as cp
    from openfemconex.gui.chevron_panel import NOTES, PAGES

    texts = [t for _, t in ca.ADVICE] + [*NOTES.values(), *PAGES, *(t for _, t in cp._SPANISH)]
    for fields in PAGES.values():
        texts += [t for f in fields for t in (f.label, f.tip) if t]
    assert [t for t in texts if tr(t) == t and SPANISH.search(t)] == []


def embedded_plate(option):
    from openfemconex import embedded_plate_project as ep

    data = ep.new_connection("PE-1", option if option in ep.KINDS else "embedded_wall")
    if option == "extended":
        data["configuration"] = "extended"
        data["plate"].update(a="9 in", lines=2, gage="3 in", length="12 in")
        data["embedded"].update(height="20 in", width="14 in")
    if option == "reinforced":
        data["member"].update(bottom="14 in", right="10 in", edge_reinforcement="stirrups",
                              supplementary=True)
        for block in ("bars", "tension_bars", "hairpins"):
            data[block]["use"] = True
    if option in ("overstrength", "ductile", "yield", "maximum"):
        data["seismic"].update(use=True, option=option, Vmax="60 kip", Pmax="30 kip")
        data["cases"].append({"name": "E", "type": "E", "V": "2 kip", "P": "4 kip"})
        data["combinations"].update(SDS=1.0, rho=1.0, omega0=2.5)
    for case in data["cases"]:  # overloaded: the report also gives its recommendations
        case["V"] = f"{8 * float(case['V'].split()[0])} kip"
    return data


@pytest.mark.parametrize("option", ["embedded_wall", "embedded_column", "extended",
                                    "reinforced", "overstrength", "ductile", "yield",
                                    "maximum"])
def test_embedded_plate_report_in_english(english, option):
    from openconex.units import UnitSystem

    from openfemconex import embedded_plate_project as ep

    data = embedded_plate(option)
    results = ep.run(data, UnitSystem())
    page = ep.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img")
    assert "Design check report" in page and "Recommendations" in page
    assert spanish_texts(page) == []


def test_embedded_plate_advice_and_fields_in_english(english):
    from openfemconex import embedded_plate_advice as ea
    from openfemconex import embedded_plate_project as ep
    from openfemconex.gui.embedded_plate_panel import NOTES, PAGES

    texts = [t for _, t in ea.ADVICE] + [*NOTES.values(), *PAGES, *(t for _, t in ep._SPANISH)]
    for fields in PAGES.values():
        texts += [t for f in fields for t in (f.label, f.tip) if t]
    assert [t for t in texts if tr(t) == t and SPANISH.search(t)] == []


@pytest.mark.parametrize("index", range(6))
@pytest.mark.parametrize("overloaded", [False, True])
def test_hss_joint_report_in_english(english, index, overloaded):
    import json

    from openconex.units import UnitSystem

    from openfemconex import hss_joint_project as hj

    path = Path(__file__).parents[1] / "examples" / "nudos_armadura_hss.ocnx"
    data = json.loads(path.read_text(encoding="utf-8"))["openfemconex"]["connections"][index]
    data["name"] = "NA-1"  # the user's own words
    if overloaded:  # the report also gives its recommendations and the sections that pass
        for case in data["cases"]:
            for key in ("N1", "N2"):
                if case.get(key):
                    case[key] = f"{3 * float(case[key].split()[0])} kN"
    results = hj.run(data, UnitSystem())
    page = hj.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img")
    assert "Design check report" in page
    assert bool(re.search(r"<h\d[^>]*>Recommendations", page)) == overloaded
    assert spanish_texts(page) == []


@pytest.mark.parametrize("kind", ["tube_joint_ty", "tube_joint_x", "tube_joint_k_gap",
                                  "tube_joint_k_overlap"])
def test_hss_joint_report_with_calculix_in_english(english, kind):
    from openconex.core.loads import Method
    from openconex.units import UnitSystem

    from openfemconex import hj_curves as hc
    from openfemconex import hss_joint_project as hj
    from test_hss_joint_fem import fake_side

    data = hj.new_connection("NA-1", kind)
    data["combinations"] = {"methods": ["ASD"]}
    results = hj.run(data, UnitSystem())
    combo = results.combos[-1]
    combo.fem = [fake_side(hj.build(data, UnitSystem()), combo.combo.name, Method.ASD)]
    points = [(0.0, 0.0), (0.01, 10e6), (0.02, 20e6), (0.05, 25e6)]
    results.curves = [hc.HJCurve(key, points, [0.0, 0.01, 0.02, 0.05], strain, 18e6, 1e12, False)
                      for key, strain in zip(hc.TITLES, ([0.0] * 4, [0.0, 0.0, 0.06, 0.1]) * 2,
                                             strict=True)]
    page = hj.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img",
                          fem_figures={"curves": {key: "c.png" for key in hc.TITLES}})
    assert "CalculiX model" in page and spanish_texts(page) == []


def test_hss_joint_advice_and_fields_in_english(english):
    from openfemconex import hss_joint_advice as ha
    from openfemconex import hss_joint_project as hj
    from openfemconex.gui.hss_joint_panel import NOTES, PAGES

    texts = [t for _, t in ha.ADVICE] + [*NOTES.values(), *PAGES, *(t for _, t in hj._SPANISH)]
    texts += [*hj.CONFIGURATIONS.values(), *hj.WELDS.values(), *hj.CASE_LABELS.values()]
    for fields in PAGES.values():
        texts += [t for f in fields for t in (f.label, f.tip) if t]
    assert [t for t in texts if tr(t) == t and SPANISH.search(t)] == []


@pytest.mark.parametrize("name", ["placa_base_arriostres_scbf", "placa_base_arriostres_w",
                                  "placa_base_arriostre_w_scbf"])
def test_base_plate_braces_in_english(english, name):
    """Titles, traces, input table and fields of the braces at the base plate."""
    from openfemconex.extras import load_extended
    from openfemconex.gui.brace_panel import BRACE_FIELDS
    from openfemconex.report import _checks_block, _traces_block, blocks_to_html
    from openfemconex.study import Study

    project, extras = load_extended(EXAMPLES / f"{name}.ocnx")
    study = Study(project, extras=extras)
    texts = [v for _, v in study.inputs(study.model())]
    checks = [r for c, _ in study.combinations() for r in study.brace_checks(c)]
    units = project.info.unit_system()
    page = blocks_to_html(translate_blocks([_checks_block(checks, units),
                                            _traces_block(checks, units)]))
    assert spanish_texts(page) == []
    assert [t for t in texts if SPANISH.search(t)] == []
    texts = [t for group, fields in BRACE_FIELDS.items() for f in fields
             for t in (group, f.label, f.tip) if t]
    assert [t for t in texts if tr(t) == t and SPANISH.search(t)] == []


def gusset_joints() -> list[dict]:
    import json

    path = EXAMPLES / "nudos_armadura_cartela.ocnx"
    return json.loads(path.read_text(encoding="utf-8"))["openfemconex"]["connections"]


@pytest.mark.parametrize("index", range(7))
@pytest.mark.parametrize("overloaded", [False, True])
def test_gusset_joint_report_in_english(english, index, overloaded):
    from openconex.units import UnitSystem

    from openfemconex import gusset_joint_project as gj

    data = gusset_joints()[index]
    data["name"] = "NC-1"  # the user's own words
    if overloaded:  # the report also gives its recommendations and the changes that pass
        for case in data["cases"]:
            for key in ("PL", "PM", "PR"):
                if case.get(key):
                    case[key] = f"{3 * float(case[key].split()[0])} kN"
        data["gusset"]["left_edge"] = data["gusset"]["right_edge"] = "4 in"
    results = gj.run(data, UnitSystem())
    page = gj.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img")
    assert "Design check report" in page
    assert bool(re.search(r"<h\d[^>]*>Recommendations", page)) == overloaded
    assert spanish_texts(page) == []


@pytest.mark.parametrize("index", range(4))
def test_gusset_joint_report_with_calculix_in_english(english, tmp_path, index):
    from openconex.units import UnitSystem

    from openfemconex import gj_curves
    from openfemconex import gusset_joint_project as gj
    from test_gj_fem import curves, fake_side

    data = gusset_joints()[index]
    data["name"] = "NC-1"
    results = gj.run(data, UnitSystem())
    combo = results.combos[-1]
    combo.fem = [fake_side(gj.build(data, UnitSystem()), combo.combo.name, tmp_path)]
    results.curves = curves()
    page = gj.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img",
                          fem_figures={"curves": {"left": "c.png"}})
    assert "CalculiX model" in page and spanish_texts(page) == []
    for side in gj.SIDES:
        for way in ("tension", "compression"):
            for title in (gj_curves.run_title, gj_curves.curve_title):
                assert tr(title(f"{side}.{way}")) != title(f"{side}.{way}")


def test_gusset_joint_advice_and_fields_in_english(english):
    from openfemconex import gusset_joint_advice as ga
    from openfemconex import gusset_joint_project as gj
    from openfemconex.gui.gusset_joint_panel import NOTES, PAGES

    texts = [t for _, t in ga.ADVICE] + [*NOTES.values(), *PAGES, *(t for _, t in gj._SPANISH)]
    texts += [*gj.CONFIGURATIONS.values(), *gj.CHORDS.values(), *gj.MEMBERS.values(),
              *gj.CASE_LABELS.values(), *gj.NAMES.values(), *gj.MEMBER_TITLES.values()]
    for data in gusset_joints():
        joint = gj.build(data, gj.UnitSystem())
        texts += ga.installation_notes(data, joint) + ga.limitations(joint)
    for fields in PAGES.values():
        texts += [t for f in fields for t in (f.label, f.tip) if t]
        texts += [t for f in fields for _, t in f.options]
    assert [t for t in texts if tr(t) == t and SPANISH.search(t)] == []


@pytest.mark.parametrize("index", range(8))
@pytest.mark.parametrize("overloaded", [False, True])
def test_truss_end_report_in_english(english, index, overloaded):
    import json

    from openconex.units import UnitSystem

    from openfemconex import gusset_joint_project as gj
    from openfemconex import truss_end_project as te

    path = EXAMPLES / "apoyo_empalme_armadura.ocnx"
    data = json.loads(path.read_text(encoding="utf-8"))["openfemconex"]["connections"][index]
    data["name"] = "NC-1"  # the user's own words
    if overloaded:
        for case in data["cases"]:
            for key in ("PL", "PM", "PR", "N0"):
                if case.get(key):
                    case[key] = f"{5 * float(case[key].split()[0])} kN"
        if te.spliced(data):
            data["splice"]["plate"] = False
    results = gj.run(data, UnitSystem())
    page = gj.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img")
    assert "Design check report" in page
    assert bool(re.search(r"<h\d[^>]*>Recommendations", page)) == overloaded
    assert spanish_texts(page) == []


@pytest.mark.parametrize("case", ["placa de extremo", "placa simple", "soldada"])
def test_truss_against_a_column_with_calculix_in_english(english, case):
    from openconex.units import UnitSystem

    from openfemconex import ar_fem, gj_column_fem, gj_curves
    from openfemconex import gusset_joint_project as gj
    from openfemconex import truss_end_project as te
    from openfemconex.gusset_joint_scene import _plastic
    from openfemconex.truss_end_advice import ADVICE
    from test_gj_column_fem import CASES, model, result

    data = {**CASES[case], "name": "NC-1"}
    j, m = model(case)
    results = gj.run(data, UnitSystem())
    combo, res = results.combos[-1], result(m, converged=False, fraction=0.8)
    checks = te._named(j, gj_column_fem.fem_checks(j, res, m, combo=combo.combo.name))
    combo.fem = [ar_fem.ARFemSide("unión", combo.combo.name, res, m, checks, None)]
    results.curves = [gj_curves.GJCurve(
        f"{side}.{way}", points=[(0.0, 0.0), (1.0, 1e5), (2.0, 1.2e5)], bolt=[0.0] * 3,
        weld=[0.0] * 3, sideways=[0.0] * 3, reference=1e6, converged=True, vtu=None)
        for side in ("lower", "tie", "upper") for way in ("tension", "compression")]
    page = gj.report_html(data, results, UnitSystem(), {"name": "P"}, figures="img",
                          fem_figures={"curves": {"tie": "c.png"}})
    assert "CalculiX model" in page and spanish_texts(page) == []
    assert "in the column" in _plastic(res) and not SPANISH.search(_plastic(res))
    for curve in results.curves:
        for title in (gj_curves.run_title, gj_curves.curve_title):
            assert tr(title(curve.key)) != title(curve.key)
    assert [t for _, t in ADVICE["truss_column"] if tr(t) == t] == []


def test_parts_of_a_truss_joint_in_english(english):
    from openfemconex.report import _GUSSET_JOINT_PARTS

    assert [t for t in _GUSSET_JOINT_PARTS.values() if tr(t) == t] == []


def test_truss_end_fields_and_advice_in_english(english):
    from openfemconex import truss_end_advice as ta
    from openfemconex import truss_end_project as te
    from openfemconex.gui.gusset_joint_panel import INTRO_END, INTROS, NOTES, PAGES

    texts = [t for rows in ta.ADVICE.values() for _, t in rows]
    texts += [*NOTES.values(), *PAGES, *(t for _, t in te._SPANISH), *INTROS.values(), INTRO_END,
              *te.SUPPORTS.values(), *te.CONNECTIONS.values(), *te.MEMBER_TITLES.values(),
              *te.NORMS.values()]
    texts += [t for c in te.CONFIGURATIONS.values() for t in c.values()]
    texts += [t for rows in te.FIGURES.values() for t, _ in rows]
    for fields in PAGES.values():
        texts += [t for f in fields for t in (f.label, f.tip, *(o for _, o in f.options)) if t]
    assert [t for t in texts if tr(t) == t and SPANISH.search(t)] == []


@pytest.mark.parametrize("index", range(6))
@pytest.mark.parametrize("comply", (True, False))
def test_hss_moment_report_in_english(english, index, comply):
    import json

    from openconex.units import UnitSystem

    from openfemconex import hss_moment_project as mh

    project = json.loads((EXAMPLES / "momento_columna_hss.ocnx").read_text(encoding="utf-8"))
    data = project["openfemconex"]["connections"][index]
    if not comply:  # with every recommendation of the loads
        for case in data["cases"]:
            for key in ("V", "M", "V2", "M2", "Pc"):
                if case.get(key):
                    value, unit = case[key].split(maxsplit=1)
                    case[key] = f"{20 * float(value):g} {unit}"
        data["column_end_distance"] = "4 in"
        data["bolts"]["spacing"] = "1 in"
        data["web_plate"].update(weld="1/16 in", length="14 in", wall_moment=True)
        data["two_sided"] = False
        if mh.has_plates(data):
            data["plates"]["top_weld_to_column"] = "1/16 in"
        if mh.detail_of(data) == "welded_directly":
            data.update(flange_weld="fillet", flange_weld_size="1/16 in", beam="W16X100")
    results = mh.run(data, UnitSystem())
    assert results.ok == comply
    page = mh.report_html(data, results, UnitSystem(), {}, figures="esquemas", picture=True)
    assert spanish_texts(page) == []
