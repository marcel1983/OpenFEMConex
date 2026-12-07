# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""AISC 341-22 for the HSS column splices."""

import pytest

from openfemconex import hss_seismic as hs
from openfemconex import hss_splice_project as hp
from openfemconex.units import display_units

SI = display_units("SI_kN_m")


def seismic(kind: str, system: str = "SFRS", **extra) -> dict:
    data = hp.new_connection("x", f"splice_hss_{kind}")
    data["seismic"] = {"system": system, "Ry": 0, "story_height": "3.5 m", **extra}
    return data


def test_ry_of_a500_and_the_shear_combination():
    data = seismic("flange_four_sides")
    conn = hp.build(data, SI)
    s = hp.seismic_data(data, conn, SI)
    assert s.Ry == pytest.approx(1.3)  # A500 Gr. C, Table A3.2
    caps = [c for c in hp.all_combinations(data, SI) if c.capacity]
    assert [c.name for c in caps] == ["D2.5c"]
    Mpc = min(r[1] for r in hs.plastic_moments(conn))
    assert caps[0].values["Vz"] == pytest.approx(Mpc / 3500.0)


def test_beam_has_no_seismic_design():
    data = seismic("flange_two_sides")
    data["member"] = "beam"
    assert hp.seismic_data(data, hp.build(data, SI), SI) is None
    assert hp.run(data, SI).seismic == []


def test_location_is_checked():
    data = seismic("flange_four_sides", splice_height="1.0 m", clear_height="3 m")
    res = hp.run(data, SI)
    loc = {c.id: c for c in res.seismic}["hss_splice.seismic_location"]
    assert loc.status.value == "ng" and loc.demand == pytest.approx(1219.2)
    assert not res.ok
    data["seismic"]["clear_height"] = "2 m"  # under 8 ft: half of it
    loc = {c.id: c for c in hp.run(data, SI).seismic}["hss_splice.seismic_location"]
    assert loc.demand == pytest.approx(1000.0) and loc.status.value == "ok"


def test_smf_needs_cjp_for_welded_and_expected_strength_for_bolted():
    groove = {c.id: c for c in hp.run(seismic("groove", "SMF"), SI).seismic}
    assert groove["hss_splice.seismic_smf_cjp"].status.value == "ok"
    butt = {c.id: c for c in hp.run(seismic("butt_plate", "SMF"), SI).seismic}
    assert butt["hss_splice.seismic_smf_cjp"].status.value == "ng"
    data = seismic("flange_four_sides", "SMF")
    caps = {c.name: c for c in hp.all_combinations(data, SI) if c.capacity}
    conn = hp.build(data, SI)
    small = min(r[1] for r in hs.plastic_moments(conn))
    assert caps["E3.6g"].values["My"] == pytest.approx(1.3 * small)


def test_report_has_the_seismic_block():
    data = seismic("groove", "SMF", splice_height="1.5 m")
    html = hp.report_html(data, hp.run(data, SI), SI, {"name": "P"})
    assert "Diseño sísmico (AISC 341-22)" in html
    assert "AISC 341: ubicación del empalme de columna" in html
    assert "D2.5c" in html


def test_welded_splice_takes_half_the_expected_wall_strength():
    """§D2.5b(b)(2) with each wall of the tube as a flange: N = 0.5 RyFy A of the
    smaller tube (no seismic combinations in the project: net tension not known)."""
    data = seismic("butt_plate")
    conn = hp.build(data, SI)
    caps = {c.name: c for c in hp.all_combinations(data, SI) if c.capacity}
    small = min((conn.tube_a, conn.tube_b), key=lambda t: t.area)
    assert caps["D2.5b"].values["N"] == pytest.approx(0.5 * 1.3 * small.material.Fy
                                                      * small.area)
    assert "D2.5b" not in {c.name for c in hp.all_combinations(
        seismic("flange_four_sides"), SI) if c.capacity}


def test_cjp_splice_may_be_closer_down_to_the_depth():
    data = seismic("groove", splice_height="0.5 m")
    loc = {c.id: c for c in hp.run(data, SI).seismic}["hss_splice.seismic_location"]
    assert loc.demand == pytest.approx(8 * 25.4)  # HSS8X8: its depth, not 4 ft
    assert loc.status.value == "ok"


def test_smf_pjp_with_thicker_wall_and_bolted_shear_on_clear_height():
    data = seismic("groove", "SMF")
    data["tube_b"] = "HSS8X8X5/8"
    data["groove"] = {"weld": "pjp", "throat": "7/16 in", "transition": True}
    checks = {c.id: c for c in hp.run(data, SI).seismic}
    smf = checks["hss_splice.seismic_smf_cjp"]
    assert "E3.6g.2" in smf.clause and smf.status.value == "ok"  # 7/16 ≥ 0.85 × 0.465 in
    bolted = seismic("flange_four_sides", "SMF", clear_height="3 m")
    conn = hp.build(bolted, SI)
    e3 = {c.name: c for c in hp.all_combinations(bolted, SI)}["E3.6g"]
    total = sum(r[1] for r in hs.plastic_moments(conn))
    assert e3.values["Vz"] == pytest.approx(total / 3000.0)
