# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Welded and flange-plated moment connections: project data, OpenConex checks, report.

The templates come from AISC Design Examples II.B-1 to II.B-3 and the OpenConex
examples (WUF-W, RBS, BFP); the flange forces are checked by hand.
"""

import pytest
from openconex.units import Kind, UnitSystem, from_internal

from openfemconex import end_plate_project as epp
from openfemconex import welded_moment as wm
from openfemconex import welded_moment_advice

UNITS = UnitSystem()


def by_id(res, combo="U"):
    return {c.id: c for r in res.combos if r.combo.name == combo for c in r.checks}


def kip(v):
    return from_internal(v, Kind.FORCE, "kip")


@pytest.mark.parametrize("kind", list(wm.KINDS))
def test_every_kind_builds_runs_and_passes(kind):
    data = wm.new_connection("MS-1", kind)
    assert data["type"] == epp.TYPE and not epp.is_end_plate(data)
    assert wm.kind(data) == kind
    res = epp.run(data, UNITS)
    assert res.ok, [(c.id, round(c.ratio, 2)) for c in res.all_checks()
                    if c.applicable and c.status.value == "ng"]
    assert res.detailing
    html = epp.report_html(data, res, UNITS, {"name": "P"})
    assert wm.DETAILS[data["detail"]].lower() in html
    if data["seismic"]:
        assert res.seismic


def test_cjp_flange_force_ii_b_3():
    """II.B-3: P_f = M/(d - t_f) = 252·12/(18.0 - 0.570) = 173.5 kip on the column."""
    data = wm.new_connection("MS-1", "moment_welded_flange")
    data["column_side"]["continuity_plate"] = ""
    r = by_id(epp.run(data, UNITS))
    assert kip(r["moment.column_flange_local_bending"].demand) == pytest.approx(
        252 * 12 / (18.0 - 0.57), rel=2e-3)
    # the published column flange strength (171 kip, II.B-1) does not reach it
    assert r["moment.column_flange_local_bending"].status.value == "ng"
    data["cases"][0]["P"] = "40 kip"
    r = by_id(epp.run(data, UNITS))
    assert kip(r["moment.column_flange_local_bending"].demand) == pytest.approx(
        252 * 12 / (18.0 - 0.57) + 20, rel=2e-3)


def test_welded_flange_plate_matches_ii_b_2():
    """II.B-2 top plate tensile yielding: P_f = M/(d + (t_top + t_bot)/2) = 161 kip vs
    φR_n = 270 kip (6 x 1 in. plate, F_y = 50 ksi)."""
    res = epp.run(wm.new_connection("MS-1", "moment_welded_flange_plate"), UNITS)
    r = by_id(res)
    y = r["moment.flange_plate_tension_yielding"]
    assert kip(y.demand) == pytest.approx(252 * 12 / (18.0 + 0.875), rel=2e-3)
    assert kip(y.capacity) == pytest.approx(270, rel=2e-3)
    ids = {c.id for c in res.detailing}
    assert {"moment.top_plate_weld_to_beam_min_size", "detail.bolt_spacing"} <= ids


def test_access_hole_and_bolt_layout_errors():
    data = wm.new_connection("MS-1", "moment_welded_flange")
    data["access_hole"] = {"length": "1 in", "height": "1/2 in", "radius": "1/4 in"}
    data["web_plate"]["lev"] = "3/4 in"
    res = epp.run(data, UNITS)
    bad = {c.id for c in res.detailing if c.status.value == "ng"}
    assert {"moment.access_hole_length", "moment.access_hole_height",
            "moment.access_hole_radius", "detail.bolt_edge_web_plate"} <= bad
    assert not res.ok


def test_bfp_flange_bolts_layout():
    data = wm.new_connection("MS-1", "moment_bfp")
    res = epp.run(data, UNITS)
    ids = {c.id for c in res.detailing}
    assert {"detail.bolt_spacing_flange", "detail.bolt_edge_flange_plate",
            "detail.bolt_edge_beam_flange"} <= ids
    assert any(c.id.startswith("seismic.bfp") for c in res.seismic)


def test_seismic_bfp_needs_cjp_flange_plate_welds():
    """AISC 358-22 §7.4.2: the template has CJP welds; a fillet of any size fails, also in
    projects saved with one, and the report says what to do."""
    data = wm.new_connection("MS-1", "moment_bfp")
    mc = epp.build(data, UNITS)
    assert mc.top.weld_to_column == 0
    res = epp.run(data, UNITS)
    weld = next(c for c in res.seismic if c.id == "seismic.bfp_flange_plate_weld")
    assert weld.status.value == "ok" and res.ok
    assert "moment.flange_plate_weld" not in {c.id for r in res.combos for c in r.checks}
    assert "(CJP)" in dict(wm.data_rows(data, mc))["Placas de ala"]
    data["flange_plates"]["top_weld_to_column"] = "1 1/2 in"
    res = epp.run(data, UNITS)
    bad = [c for c in res.seismic if c.status.value == "ng"]
    assert [c.id for c in bad] == ["seismic.bfp_flange_plate_weld"] and not res.ok
    advice = " ".join(t for _, tips in welded_moment_advice.recommendations(bad) for t in tips)
    assert "penetración completa" in advice
    # without seismic design a fillet is a valid weld, checked for its strength
    data["seismic"] = None
    res = epp.run(data, UNITS)
    assert "moment.flange_plate_weld" in {c.id for r in res.combos for c in r.checks}


def test_flange_plate_fillet_is_needed_off_the_column_flange():
    data = wm.new_connection("MS-1", "moment_bfp")
    data.update(support="web", column="W14X90", seismic=None)
    with pytest.raises(ValueError, match="soldadura a la columna"):
        epp.build(data, UNITS)
    data = wm.new_connection("MS-1", "moment_welded_flange_plate")
    data["flange_plates"]["bottom_weld_to_column"] = ""
    with pytest.raises(ValueError, match="soldadura a la columna"):
        epp.build(data, UNITS)


def test_weak_axis_and_seismic_rules():
    data = wm.new_connection("MS-1", "moment_welded_flange")
    data["support"] = "web"
    data["column"] = "W14X90"
    data["flange_plates"].update(top_thickness="7/8 in", top_weld_to_column="3/8 in",
                                 bottom_thickness="1 in", bottom_weld_to_column="3/8 in")
    data["column_side"].update(continuity_plate="", panel_zone=True)
    mc = epp.build(data, UNITS)
    assert mc.support.value == "web" and not mc.panel_zone
    ids = {c.id for r in epp.run(data, UNITS).combos for c in r.checks}
    assert "moment.web_connection_weld_top" in ids
    assert "moment.column_panel_zone" not in ids
    data["seismic"] = dict(wm.SEISMIC, connection="wuf_w")
    with pytest.raises(ValueError):
        epp.build(data, UNITS)
    rbs = wm.new_connection("MS-2", "moment_rbs")
    rbs["seismic"]["rbs_c"] = ""
    with pytest.raises(ValueError, match="RBS"):
        epp.build(rbs, UNITS)


def test_end_plate_unchanged():
    data = epp.new_connection("PE-1")
    assert epp.is_end_plate(data) and wm.kind(data) == "moment_end_plate"
    assert epp.run(data, UNITS).ok


def test_example_project_passes():
    import json
    from pathlib import Path

    path = Path(__file__).parents[1] / "examples" / "momento_soldado.ocnx"
    conns = json.loads(path.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    assert [wm.kind(c) for c in conns] == [*wm.KINDS, "moment_welded_flange"]
    assert conns[-1]["support"] == "web"
    for c in conns:
        res = epp.run(c, UNITS)
        checks = [x for r in res.combos for x in r.checks] + res.seismic + res.detailing
        assert not [x.id for x in checks if x.applicable and x.status.value == "ng"], c["name"]
