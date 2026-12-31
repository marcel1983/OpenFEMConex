# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Single-plate shear connection: project data to the OpenConex engine.

Published capacities (AISC Design Examples v16.1, which OpenConex reproduces):

* II.A-17A, conventional plate, W16X50 to a W14X90 column flange, PL 1/4 × 11 1/2,
  four 3/4 in. Group 120-N bolts, R_u = 49.6 kips: bolts 58.5, shear yielding 86.4,
  shear rupture 58.5, block shear 65.3 kips (LRFD).
* II.A-19A, extended plate, W16X36 to a W14X90 column web, PL 1/2 × 12, 2 × 4 bolts,
  a = 9 in.: bolts 41.7, shear yielding 180, shear rupture 125, block shear 145 kips,
  flexural yielding 810 kip-in.
* II.A-19B, extended plate with V = 75 kips and 60 kips of tension: shear yielding
  339, tension yielding 509 kips, flexural yielding 1,900 kip-in.
* II.A-18, conventional plate to a W21X62 girder web with the W18X35 beam coped
  4 in. × 2 in. at the top.

Only numerical data of the examples are used.
"""

import copy
import json
from pathlib import Path

import pytest
from openconex.units import Kind, UnitSystem, from_internal

from openfemconex import shear_tab_project as stp
from openfemconex.report import check_title
from openfemconex.shear_tab_advice import recommendations

UNITS = UnitSystem()
KIP = 4448.2216


def kip(v):
    return from_internal(v, Kind.FORCE, "kip")


def inch(v):
    return from_internal(v, Kind.LENGTH, "in")


def by_id(checks):
    return {c.id: c for c in checks}


def lrfd(results, name="LRFD-2"):
    return next(r for r in results.combos if r.combo.name == name)


def test_template_is_ii_a_17a():
    res = stp.run(stp.new_connection(), UNITS)
    assert res.ok
    combo = lrfd(res)
    assert kip(combo.combo.V) == pytest.approx(49.6, rel=1e-3)
    r = by_id(combo.checks)
    for key, value in (("single_plate.bolts", 58.5), ("single_plate.shear_yielding", 86.4),
                       ("single_plate.shear_rupture", 58.5),
                       ("single_plate.block_shear", 65.3)):
        assert kip(r[key].capacity) == pytest.approx(value, rel=0.01), key
    # load-independent blocks
    g = by_id(res.geometry)
    assert {"shear_tab.rows_max", "shear_tab.a_max", "shear_tab.beam_leh",
            "shear_tab.plate_fit_top", "shear_tab.plate_fit_bottom"} <= set(g)
    d = by_id(res.detailing)
    assert {"detail.bolt_spacing", "detail.bolt_edge_plate_end",
            "detail.bolt_edge_beam_web"} <= set(d)


def ii_a_19a():
    data = stp.new_connection("II.A-19A")
    data.update(configuration="extended", beam="W16X36", support="W14X90",
                support_kind="column_web")
    data["plate"].update(thickness="1/2 in", length="12 in", a="9 in", lev="1 1/2 in",
                         leh="1 1/4 in", weld="5/16 in", lines=2, gage="3 in")
    data["bolts"].update(hole="STD", rows=4, top="3 1/2 in")
    data["beam_end"]["setback"] = "7 1/2 in"
    data["cases"] = [{"name": "U", "type": "D", "V": "36 kip"}]
    data["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "U", "method": "LRFD", "factors": {"U": 1.0}}]}
    return data


def test_ii_a_19a_extended_to_column_web():
    res = stp.run(ii_a_19a(), UNITS)
    r = by_id(res.combos[0].checks)
    for key, value in (("extended_plate.bolts", 41.7), ("extended_plate.shear_yielding", 180),
                       ("extended_plate.shear_rupture", 125),
                       ("extended_plate.block_shear", 145)):
        assert kip(r[key].capacity) == pytest.approx(value, rel=0.01), key
    M = from_internal(r["extended_plate.flexural_yielding"].capacity, Kind.MOMENT, "kip*in")
    assert M == pytest.approx(810, rel=0.01)
    # welded to the column web (t_w = 0.440 in.); the beam fits between the flanges
    assert inch(r["extended_plate.support_thickness"].capacity) == pytest.approx(0.440,
                                                                                 abs=1e-3)
    g = by_id(res.geometry)
    assert g["shear_tab.fit_between_flanges"].status.value == "ok"
    assert "shear_tab.a_max" not in g  # no conventional limits on the extended plate
    assert res.ok


def test_ii_a_19b_axial_tension():
    data = stp.new_connection("II.A-19B")
    data.update(configuration="extended", beam="W18X60", support="W14X90",
                support_kind="column_web", deformation_considered=False)
    data["plate"].update(thickness="3/4 in", length="15 in", a="9 3/4 in", lev="1 1/2 in",
                         leh="2 in", weld="1/2 in", lines=2, gage="3 in")
    data["bolts"].update(diameter="1 in", hole="STD", rows=5, top="3 in")
    data["beam_end"]["setback"] = "7 3/4 in"  # beam web edge distance 2 in
    data["cases"] = [{"name": "U", "type": "D", "V": "75 kip", "P": "-60 kip"}]
    data["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "U", "method": "LRFD", "factors": {"U": 1.0}}]}
    res = stp.run(data, UNITS)
    r = by_id(res.combos[0].checks)
    assert kip(r["extended_plate.shear_yielding"].capacity) == pytest.approx(339, rel=0.01)
    assert kip(r["extended_plate.tension_yielding"].capacity) == pytest.approx(509, rel=0.01)
    M = from_internal(r["extended_plate.flexural_yielding"].capacity, Kind.MOMENT, "kip*in")
    assert M == pytest.approx(1900, rel=0.01)
    assert "shear_connection.axial_unsupported" not in r
    # the same plate in compression: buckling of the plate as a cantilever
    data["cases"][0]["P"] = "60 kip"
    r = by_id(stp.run(data, UNITS).combos[0].checks)
    assert "extended_plate.compression" in r


def ii_a_18():
    data = stp.new_connection("II.A-18")
    data.update(beam="W18X35", support="W21X62", support_kind="girder")
    data["bolts"]["top"] = "3 1/2 in"
    data["beam_end"]["cope"] = {"length": "4 in", "top": "2 in", "bottom": ""}
    data["cases"] = [{"name": "D", "type": "D", "V": "6.5 kip"},
                     {"name": "L", "type": "L", "V": "20 kip"}]
    return data


def test_ii_a_18_girder_with_cope():
    res = stp.run(ii_a_18(), UNITS)
    combo = lrfd(res)
    assert kip(combo.combo.V) == pytest.approx(39.8, rel=1e-3)
    r = by_id(combo.checks)
    assert kip(r["single_plate.bolts"].capacity) == pytest.approx(58.5, rel=0.01)
    # the support is the girder web
    t = r["single_plate.support_thickness"]
    assert inch(t.capacity) == pytest.approx(0.400, abs=1e-3)
    assert {"coped_beam.flexure", "coped_beam.shear_yielding", "coped_beam.block_shear"} \
        <= set(r)
    g = by_id(res.geometry)
    assert g["shear_tab.cope_depth"].status.value == "ok"
    assert g["shear_tab.cope_length"].status.value == "ok"
    assert "detail.bolt_edge_cope" in by_id(res.detailing)
    assert res.ok


def test_girder_without_cope_fails_and_says_why():
    data = ii_a_18()
    data["beam_end"]["cope"] = None
    res = stp.run(data, UNITS)
    g = by_id(res.geometry)
    assert g["shear_tab.cope_depth"].status.value == "ng"
    assert not res.ok
    advice = recommendations(res.all_checks())
    assert any("destaje" in text for _, texts in advice for text in texts)
    # with the beam lowered below the girder fillet no cope is needed
    data["beam_end"]["top_offset"] = "2 in"
    assert "shear_tab.cope_depth" not in by_id(stp.run(data, UNITS).geometry)


def test_conventional_limits():
    data = stp.new_connection()
    data["plate"]["a"] = "4 in"
    g = by_id(stp.run(data, UNITS).geometry)
    assert g["shear_tab.a_max"].status.value == "ng"
    data = stp.new_connection()
    data["bolts"].update(rows=13)
    data["plate"]["length"] = "41 1/2 in"
    data.update(beam="W44X335")
    g = by_id(stp.run(data, UNITS).geometry)
    assert g["shear_tab.rows_max"].status.value == "ng"
    # the bolt line too close to the beam end: 2d in the beam web
    data = stp.new_connection()
    data["beam_end"]["setback"] = "1 1/2 in"
    g = by_id(stp.run(data, UNITS).geometry)
    assert g["shear_tab.beam_leh"].status.value == "ng"


def test_beam_too_wide_for_the_column_web():
    data = stp.new_connection()
    data.update(beam="W16X100", support="W8X31", support_kind="column_web")
    res = stp.run(data, UNITS)
    assert by_id(res.geometry)["shear_tab.fit_between_flanges"].status.value == "ng"


def test_plate_outside_the_beam_web():
    data = stp.new_connection()
    data["bolts"]["top"] = "1 1/2 in"  # plate top edge 1/4 in from the top of the beam
    g = by_id(stp.run(data, UNITS).geometry)
    assert g["shear_tab.plate_fit_top"].status.value == "ng"


def test_short_slots_add_c2_to_the_edge_distance():
    data = stp.new_connection()
    data["plate"]["leh"] = "1 1/8 in"  # Table J3.4 asks 1 in. for 3/4 in. bolts
    std = copy.deepcopy(data)
    std["bolts"]["hole"] = "STD"
    ok = by_id(stp.run(std, UNITS).detailing)["detail.bolt_edge_plate_end"]
    slot = by_id(stp.run(data, UNITS).detailing)["detail.bolt_edge_plate_end"]
    assert ok.status.value == "ok"
    assert inch(slot.capacity) == pytest.approx(1.0, abs=1e-3)  # 1 1/8 - C2 = 1/8


def test_bolt_spacing_below_minimum_is_an_error():
    data = stp.new_connection()
    data["bolts"]["spacing"] = "1 3/4 in"
    res = stp.run(data, UNITS)
    assert by_id(res.detailing)["detail.bolt_spacing"].status.value == "ng"
    assert not res.ok
    # OpenConex refuses the layout: the report says so instead of failing
    assert "separación mínima" in res.blocked
    html = stp.report_html(data, res, UNITS, {"name": "Prueba"})
    assert "no es construible" in html
    advice = recommendations(res.all_checks())
    assert any("2⅔ d" in text for _, texts in advice for text in texts)


def test_rotation_demand():
    data = stp.new_connection()
    rot = stp.run(data, UNITS).rotation
    # R = 49.6 kips, L = 30 ft, W16X50 (I = 659 in.4): θ = R L² / (12 E I)
    expected = 49.6 * 360 ** 2 / (12 * 29000 * 659)
    assert rot.beam == pytest.approx(expected, rel=2e-3)
    assert rot.required == pytest.approx(max(0.03, expected))
    data["rotation"].update(drift_check=True, drift="2 %")
    rot = stp.run(data, UNITS).rotation
    assert rot.required == pytest.approx(max(0.03, expected) + 0.02)
    data["rotation"]["drift"] = ""
    with pytest.raises(ValueError, match="deriva"):
        stp.run(data, UNITS)


def test_bad_data_messages():
    data = stp.new_connection()
    data["bolts"]["hole"] = "OVS"
    with pytest.raises(ValueError, match="STD"):
        stp.build(data, UNITS)
    data = stp.new_connection()
    data["plate"]["a"] = "1/4 in"
    with pytest.raises(ValueError, match="fuera de la viga"):
        stp.build(data, UNITS)


def test_report_html():
    data = ii_a_18()
    res = stp.run(data, UNITS)
    html = stp.report_html(data, res, UNITS, {"name": "Prueba"})
    for text in ("Giro requerido", stp.GEOMETRY_COMBO, "Disposición de pernos",
                 "Requisitos de instalación", "destaje", "AISC 360-22"):
        assert text in html, text


# Manual Table 10-10b, eccentricity reduction factor C/n with the eccentricity of
# Table 10-9 (e = a/2 = 1 1/2 in., or e = a = 3 in. for 6 to 12 bolts in STD holes)
@pytest.mark.parametrize("hole, rows, c_n", [
    ("STD", 4, 0.885), ("STD", 5, 0.916), ("STD", 6, 0.830), ("STD", 9, 0.908),
    ("STD", 12, 0.942), ("SSL", 6, 0.935), ("SSL", 9, 0.960), ("SSL", 12, 0.967)])
def test_table_10_9_eccentricity(hole, rows, c_n):
    data = stp.new_connection()
    data.update(beam="W44X335")
    data["bolts"].update(hole=hole, rows=rows)
    data["plate"]["length"] = f"{3 * (rows - 1) + 2.5} in"
    bolts = by_id(stp.run(data, UNITS).combos[0].checks)["single_plate.bolts"]
    steps = {s.symbol: s for s in bolts.steps}
    assert steps["e"].expression == ("a" if hole == "STD" and rows >= 6 else "a/2")
    assert steps["C"].value / rows == pytest.approx(c_n, rel=0.015)


def test_table_10_9_thickness():
    data = stp.new_connection()  # 4 bolts in short slots: no thickness limit
    data["plate"]["thickness"] = "1/2 in"
    data["plate"]["weld"] = "5/16 in"
    res = stp.run(data, UNITS)
    t = by_id(res.geometry)["shear_tab.max_thickness"]
    assert not t.applicable and t.status.value != "ng"  # "no rige"
    assert "single_plate.max_thickness" not in by_id(res.combos[0].checks)
    data["bolts"]["hole"] = "STD"  # d/2 + 1/16 = 7/16 in., W16X50 t_w = 0.380 in.
    t = by_id(stp.run(data, UNITS).geometry)["shear_tab.max_thickness"]
    assert inch(t.capacity) == pytest.approx(7 / 16)
    assert t.status.value == "ok"  # the beam web meets it
    data.update(beam="W24X68")  # t_w = 0.415 in.
    data["bolts"]["rows"] = 6
    data["plate"]["length"] = "17 1/2 in"
    t = by_id(stp.run(data, UNITS).geometry)["shear_tab.max_thickness"]
    assert inch(t.capacity) == pytest.approx(5 / 16)  # d/2 - 1/16
    assert t.status.value == "ng"


def test_bolt_spacing_of_the_table():
    data = stp.new_connection()
    data["bolts"]["spacing"] = "3 1/2 in"
    data["plate"]["length"] = "13 in"
    g = by_id(stp.run(data, UNITS).geometry)
    assert g["shear_tab.spacing"].status.value == "ng"


def test_extended_plate_exception_to_t_max():
    data = ii_a_19a()
    rule = by_id(stp.run(data, UNITS).combos[0].checks)["extended_plate.max_thickness"]
    assert "excepción" not in rule.clause  # two lines and t_p = 1/2 in. > 7/16 in.
    data["plate"].update(lines=1, leh="1 1/2 in")
    data["beam_end"]["setback"] = "7 in"  # beam web l_eh = 2 in. - 1/4 in. ≥ 2d
    rule = by_id(stp.run(data, UNITS).combos[0].checks)["extended_plate.max_thickness"]
    assert "excepción" in rule.clause  # one line: the beam web meets Table 10-9
    assert rule.status.value == "ok"


# --- seats on an HSS column (Manual 16th, p. 10-97, Tables 10-6, 10-8 and 10-15) ---


@pytest.mark.parametrize(("configuration", "ids"), [
    ("seated_hss", ("seated.hss_flat_width", "seated.hss_wall_rupture")),
    ("stiffened_seat_hss", ("stiffened_seat.hss_flat_width", "stiffened_seat.hss_wall")),
])
def test_hss_seat_templates(configuration, ids):
    """The two HSS seat templates solve with the checks of the HSS wall and have their
    CalculiX model (the tube as a real support)."""
    data = stp.new_connection(configuration=configuration)
    assert data["support_kind"] == "hss_column"
    st = stp.build(data, UNITS)
    assert st.hss is not None and st.fem_available
    results = stp.run(data, UNITS)
    assert all(r.ok for r in results.combos)
    checks = by_id(lrfd(results).checks)
    for key in ids:
        assert key in checks
    assert "seated.bolts" not in checks  # welded to the tube


def test_hss_column_load_reduces_the_wall():
    """A large compression of the column lowers the wall strength (Q_f, Eq. K1-4 is
    below 1 only when U > 0.75 beta); the template load leaves Q_f = 1."""
    free = stp.new_connection(configuration="stiffened_seat_hss")
    data = copy.deepcopy(free)
    for case in data["cases"]:
        case["Nc"] = "250 kip"
    loaded = by_id(lrfd(stp.run(data, UNITS)).checks)["stiffened_seat.hss_wall"]
    unloaded = by_id(lrfd(stp.run(free, UNITS)).checks)["stiffened_seat.hss_wall"]
    assert loaded.capacity < unloaded.capacity


def test_hss_column_only_for_welded_connections():
    data = stp.new_connection(configuration="stiffened_seat_hss")
    for configuration in ("extended", "end_plate", "bolted_stiffened_seat", "bent_plate"):
        data["configuration"] = configuration
        stp.fill_configuration(data, configuration)
        with pytest.raises(ValueError):
            stp.build(data, UNITS)


# --- plates and angles welded to an HSS column (Design Guide 24, 2nd ed., Section 5) ---

HSS_WELDED = {
    "tab_hss": ("single_plate.hss_wall_slenderness", "single_plate.hss_wall_punching",
                "single_plate.hss_flat_width"),
    "through_plate": ("single_plate.through_weld", "single_plate.hss_wall_shear_yielding",
                      "single_plate.hss_wall_shear_rupture"),
    "double_angle_hss": ("double_angle.hss_corner_reach", "double_angle.weld_support"),
    "single_angle": ("double_angle.hss_flat_width", "double_angle.weld_support"),
}


@pytest.mark.parametrize(("configuration", "ids"), HSS_WELDED.items())
def test_hss_welded_templates(configuration, ids):
    data = stp.new_connection(configuration=configuration)
    st = stp.build(data, UNITS)
    results = stp.run(data, UNITS)
    assert st.hss and st.fem_available and results.ok
    checks = by_id(lrfd(results).checks)
    assert set(ids) <= set(checks)
    assert not st.support_bolt_points()  # welded to the tube
    assert "double_angle.bolts_support" not in checks
    assert not any("support" in c.id for c in results.detailing)


def guide(configuration, **changes):
    """The template with the values of the example of the guide."""
    data = stp.new_connection(configuration=configuration)
    for block, values in changes.items():
        data[block].update(values)
    return by_id(lrfd(stp.run(data, UNITS)).checks)


def test_design_guide_24_section_5():
    """Examples 5.1, 5.2 and 5.3 through the data of the program: LRFD strengths [kip]."""
    plate = guide("tab_hss", plate={"a": "2 in"})
    assert plate["single_plate.bolts"].capacity / KIP == pytest.approx(85.4, rel=0.01)
    assert plate["single_plate.shear_rupture"].capacity / KIP == pytest.approx(111, rel=0.01)
    angles = guide("double_angle_hss", angles={"length": "11 1/2 in", "corner": "SMAW"},
                   bolts={"rows": 4})
    assert angles["double_angle.weld_support"].capacity / KIP == pytest.approx(150, rel=0.01)
    through = guide("through_plate", plate={"a": "2 in", "weld": "3/16 in"})
    # per inch and fillet: 1.392 D = 4.18 kip/in against 75 (1 + 2/4) / (2 x 14.5)
    assert through["single_plate.through_weld"].ratio == pytest.approx(
        75 * 1.5 / 29 / (1.392 * 3), rel=0.01)


def test_slender_hss_wall_needs_the_through_plate():
    data = stp.new_connection(configuration="through_plate")
    data["configuration"] = "conventional"
    face = by_id(lrfd(stp.run(data, UNITS)).checks)
    assert face["single_plate.hss_wall_slenderness"].status.value == "ng"
    advice = dict(recommendations(list(face.values())))
    assert any("placa pasante" in text for texts in advice.values() for text in texts)


def test_axial_force_on_the_hss_wall():
    for configuration in ("tab_hss", "through_plate"):
        data = stp.new_connection(configuration=configuration)
        for case in data["cases"]:
            case.update(P="-5 kip", Nc="100 kip")
        assert "single_plate.hss_wall_plastification" in by_id(
            lrfd(stp.run(data, UNITS)).checks)
    data = stp.new_connection(configuration="single_angle")
    data["cases"][0]["P"] = "-5 kip"
    assert not stp.run(data, UNITS).ok  # no published procedure


def test_switching_to_an_hss_column_fills_the_weld():
    data = stp.new_connection(configuration="double_angle")
    stp.fill_support(data, "hss_column")
    data["support_kind"] = "hss_column"
    assert stp.build(data, UNITS).welded_angles
    data = stp.new_connection()
    stp.fill_configuration(data, "through_plate")
    data["configuration"] = "through_plate"
    assert stp.build(data, UNITS).through
    data["support_kind"], data["support"] = "column_flange", "W14X90"
    data["support_grade"] = "ASTM A992"
    with pytest.raises(ValueError):  # only on a tube
        stp.build(data, UNITS)


@pytest.mark.parametrize("configuration", HSS_WELDED)
def test_hss_welded_report(configuration):
    data = stp.new_connection(configuration=configuration)
    html = stp.report_html(data, stp.run(data, UNITS), UNITS, {})
    assert "columna HSS" in html and "Ec. " not in html


def test_fill_support_switches_the_shape():
    data = stp.new_connection(configuration="seated")
    stp.fill_support(data, "hss_column")
    assert data["support"].startswith("HSS")
    stp.fill_support(data, "column_flange")
    assert data["support"].startswith("W")


def test_hss_example_passes():
    path = Path(__file__).parents[1] / "examples" / "corte_columna_hss.ocnx"
    connections = json.loads(path.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    assert [c["configuration"] for c in connections] == [
        "conventional", "through_plate", "double_angle", "single_angle"]
    for data in connections:
        results = stp.run(data, UNITS)
        assert results.ok, data["name"]
        for c in results.all_checks():  # every check has a title
            assert not check_title(c).startswith("shear_tab."), c.id
