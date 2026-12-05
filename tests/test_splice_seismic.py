# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""AISC 341-22 for the beam and column splices: capacity combinations and the
requirements that do not depend on the loads, against hand calculations with the
catalogue properties of the templates (W14X90 over W14X132, W21X62, ASTM A992)."""

import pytest
from openconex.core.loads import Method
from openconex.units import Kind, to_internal

from openfemconex import splice_project as spp
from openfemconex import splice_seismic as ss
from openfemconex.units import display_units

US = display_units("US")
KSI = 6.894757
IN = 25.4
FY, RY = 50 * KSI, 1.1  # ASTM A992, AISC 341-22 Table A3.2


def run(member, conf="bolted", **seismic):
    data = spp.new_connection("E", member, conf)
    data["seismic"] = seismic
    return data, spp.run(data, US)


def capacity(results, name):
    return next(r for r in results.combos if r.combo.name == name)


def test_no_seismic_adds_nothing():
    data, res = run("column")
    assert not res.seismic and not any(r.combo.capacity for r in res.combos)
    assert len(res.combos) == len(spp.combinations(data, US))


def test_column_capacity_combinations():
    _, res = run("column", system="SMF", story_height="14 ft", splice_height="5 ft")
    # D2.5b: 0.5 RyFy Af of the W14X90 flange (bf = 14.5 in, tf = 0.710 in) as the
    # tension of the flange, M = T d with d = 14.0 in of the upper column
    T = 0.5 * RY * FY * 14.5 * 0.710 * IN ** 2
    d25b = capacity(res, "D2.5b").combo
    assert d25b.M == pytest.approx(T * 14.0 * IN, rel=0.01)
    assert d25b.capacity and "D2.5b" in d25b.source
    flange = [c for c in capacity(res, "D2.5b").checks
              if c.id.endswith("flange_bolts") and c.applicable]
    assert flange and flange[0].demand == pytest.approx(T, rel=0.01)
    # D2.5c: Mpc/H with Zx = 157 in³ and Zy = 75.6 in³ of the W14X90 (the plates of
    # the section leave out the web fillets: a few per cent less)
    H = 14 * 12 * IN
    d25c = capacity(res, "D2.5c").combo
    assert d25c.V == pytest.approx(FY * 157 * IN ** 3 / H, rel=0.05)
    assert d25c.Vw == pytest.approx(FY * 75.6 * IN ** 3 / H, rel=0.05)
    # E3.6g: RyFy Zx of the smaller column, ΣMpc/H with Zx = 234 in³ of the W14X132
    e36g = capacity(res, "E3.6g").combo
    assert e36g.M == pytest.approx(RY * FY * 157 * IN ** 3, rel=0.05)
    assert e36g.V == pytest.approx(FY * (157 + 234) * IN ** 3 / H, rel=0.05)
    loc = {c.id: c for c in res.seismic}["splice.seismic_location"]
    assert loc.demand == pytest.approx(4 * 12 * IN) and loc.capacity == pytest.approx(60 * IN)
    assert loc.status.value == "ok"


def test_short_column_splice_at_half_height():
    _, res = run("column", system="SFRS", splice_height="3 ft", clear_height="7 ft")
    loc = {c.id: c for c in res.seismic}["splice.seismic_location"]
    assert loc.demand == pytest.approx(3.5 * 12 * IN)
    assert loc.status.value == "ng"
    names = [r.combo.name for r in res.combos if r.combo.capacity]
    assert names == ["D2.5b"]  # no storey height: no D2.5c; SFRS: no E3.6g


def test_asd_divides_by_alpha_s():
    data = spp.new_connection("E", "column")
    splice = spp.build(data, US)
    s = ss.SpliceSeismic("SFRS", RY, story_height=4000.0)
    lrfd = ss.capacity_combinations(splice, s, [spp.Combination("a", Method.LRFD)])
    asd = ss.capacity_combinations(splice, s, [spp.Combination("a", Method.ASD)])
    assert asd[0].M == pytest.approx(lrfd[0].M / 1.5)
    assert asd[1].V == pytest.approx(lrfd[1].V / 1.5)


def test_smf_groove_column_needs_cjp():
    _, res = run("column", "groove", system="SMF")
    cjp = {c.id: c for c in res.seismic}["splice.seismic_smf_cjp"]
    assert cjp.status.value == "ng" and cjp.demand > cjp.capacity
    assert not any(r.combo.name == "E3.6g" for r in res.combos)  # welded: no E3.6g


def test_pjp_in_tension_at_200_percent():
    data = spp.new_connection("E", "column", "groove")
    splice = spp.build(data, US)
    combo = spp.Combination("E1", Method.LRFD, M=to_internal(150, "kip*ft", Kind.MOMENT),
                            P=-to_internal(50, "kip", Kind.FORCE), seismic=True,
                            overstrength=True)
    results = [spp.ComboResult(combo, spp.check(splice, combo))]
    pjp = next(c for c in results[0].checks if c.id == "splice.flange_pjp")
    out = {c.id: c for c in ss.seismic_checks(splice, ss.SpliceSeismic("SFRS", RY),
                                              results)}
    check = out["splice.seismic_pjp_tension"]
    assert check.demand == pytest.approx(2 * pjp.demand)
    assert check.ratio == pytest.approx(2 * pjp.ratio)


def test_beam_in_smf():
    _, res = run("beam", system="SMF", distance="2 ft", expected=True)
    zone = {c.id: c for c in res.seismic}["splice.seismic_protected_zone"]
    assert zone.demand == pytest.approx(1.5 * 21.0 * IN, rel=0.01)  # 1.5 d, W21X62
    assert zone.status.value == "ng"
    expected = capacity(res, "RyFyZx").combo
    assert expected.M == pytest.approx(RY * FY * 144 * IN ** 3, rel=0.06)  # Zx = 144 in³


def test_report_and_notes():
    from openfemconex.report import blocks_to_html

    data, res = run("column", system="SMF", story_height="14 ft", splice_height="5 ft")
    html = blocks_to_html(spp.report_blocks(data, res, US, {}))
    assert "Diseño sísmico (AISC 341-22)" in html and "AISC 341-22" in html
    assert "Combinación de capacidad" in html and "§D2.2" in html
    assert "ubicación del empalme de columna" in html


def test_unknown_grade_needs_ry():
    data = spp.new_connection("E", "beam")
    data["beam_grade"] = "ASTM A36"
    data["seismic"] = {"system": "SMF"}
    ry = ss.expected_Ry("ASTM A36")
    if ry is None:
        with pytest.raises(ValueError):
            spp.run(data, US)
    data["seismic"]["Ry"] = 1.5
    assert spp.run(data, US).seismic
