# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Moment connections of W beams to HSS columns: data, checks and report."""

import copy
import json
from pathlib import Path

import pytest
from openconex.connections.moment.hss_column import (
    BeamJoint,
    HSSDetail,
    HSSMomentForces,
    check_hss_moment,
)
from openconex.core.loads import Method
from openconex.units import Kind, to_internal

from openfemconex import hss_moment_project as mh
from openfemconex.hss_moment_advice import ADVICE, advice_for
from openfemconex.report import check_title
from openfemconex.units import display_units

EXAMPLE = Path(__file__).parents[1] / "examples" / "momento_columna_hss.ocnx"
UNITS = display_units("SI")
IN = 25.4


def kip(x):
    return to_internal(x, "kip", Kind.FORCE)


def kip_ft(x):
    return to_internal(x, "kip*ft", Kind.MOMENT)


def new(kind, **changes):
    data = mh.new_connection("", kind)
    for path, value in changes.items():
        node, *rest = path.split("__")
        if rest:
            data[node][rest[0]] = value
        else:
            data[node] = value
    return data


def by_id(checks):
    return {c.id.split(".", 1)[1]: c for c in checks}


# ------------------------------------------------------------------ against Design Guide 24
def test_example_6_2_from_the_project_data():
    """The data of the dialog are those of the guide: same strengths."""
    mc = mh.build(new("moment_hss_diaphragm"), UNITS)
    assert mc.detail is HSSDetail.EXTERNAL_DIAPHRAGM and mc.joint is BeamJoint.BOLTED
    assert mc.top.width == pytest.approx(18 * IN)  # B + 2 w_s
    assert mc.top.unbraced_length == pytest.approx(4 * IN)
    r = by_id(check_hss_moment(mc, HSSMomentForces(V=0, M=kip_ft(100)), Method.LRFD))
    assert r["diaphragm_compression"].capacity == pytest.approx(kip(135), rel=0.01)
    assert r["diaphragm_rupture"].capacity == pytest.approx(kip(293), rel=0.01)
    assert r["flange_bolts"].capacity == pytest.approx(kip(179), rel=0.01)


def test_example_6_3_from_the_project_data():
    mc = mh.build(new("moment_hss_direct"), UNITS)
    assert mc.flange_weld == 0 and mc.top is None
    r = by_id(check_hss_moment(mc, HSSMomentForces(V=0, M=kip_ft(50)), Method.LRFD))
    assert r["wall_punching"].capacity == pytest.approx(kip(112), rel=0.01)
    assert r["sidewall_yielding"].capacity == pytest.approx(kip(195), rel=0.01)


def test_example_6_4_from_the_project_data():
    mc = mh.build(new("moment_hss_through"), UNITS)
    assert (mc.B, mc.H) == (pytest.approx(12 * IN), pytest.approx(20 * IN))
    assert mc.top.unbraced_length == pytest.approx(3 * IN)
    r = by_id(check_hss_moment(mc, HSSMomentForces(V=0, M=kip_ft(100)), Method.LRFD))
    assert r["flange_bolts"].capacity == pytest.approx(kip(254), rel=0.01)
    assert r["flange_plate_tension_rupture"].capacity == pytest.approx(kip(284), rel=0.012)


def test_example_6_5_from_the_project_data():
    mc = mh.build(new("moment_hss_wt"), UNITS)
    t = mc.tee
    assert (t.d, t.tf, t.k, t.k1) == tuple(pytest.approx(x * IN)
                                           for x in (8.22, 0.715, 1.12, 0.875))
    # the stem fixes the bolts: the end distance of the beam comes out of the gap
    assert mc.beam_lev == pytest.approx((8.22 - 2 - 3 - 1.25) * IN, abs=0.01)
    r = by_id(check_hss_moment(mc, HSSMomentForces(V=0, M=kip_ft(100)), Method.LRFD))
    assert r["tee_flange_bending"].capacity == pytest.approx(kip(101), rel=0.01)
    assert r["column_weld"].capacity == pytest.approx(kip(139), rel=0.01)


# ------------------------------------------------------------------ data
def test_the_example_file_complies():
    conns = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    assert {mh.detail_of(c) for c in conns} == set(mh.DETAILS)
    assert {mh.joint_of(c) for c in conns if mh.has_plates(c)} == set(mh.JOINTS)
    for c in conns:
        assert mh.run(c, UNITS).ok, c["name"]


def test_internal_diaphragm_of_the_project_data():
    mc = mh.build(new("moment_hss_internal"), UNITS)
    assert mc.detail is HSSDetail.INTERNAL_DIAPHRAGM and mc.flange_weld == 0
    assert mc.top.weld_to_column == pytest.approx(3 / 8 * IN)
    full = new("moment_hss_internal", plates__top_weld_to_column="")
    assert mh.build(full, UNITS).top.weld_to_column == 0  # complete joint penetration
    found = by_id(mh.run(full, UNITS).all_checks())
    assert "internal_yielding" in found and "internal_front_weld" not in found
    assert any("ventana" in w for w in mh.warnings(mh.build(full, UNITS), full))


# ------------------------------------------------------------------ AISC 341-22 §E1.6
@pytest.mark.parametrize("method, alpha", ((Method.LRFD, 1.0), (Method.ASD, 1.5)))
def test_omf_required_strengths(method, alpha):
    data = new("moment_hss_internal", combinations={"methods": [method.value]},
               seismic={"system": "omf", "restraint": "fr", "V_gravity": "15 kip"})
    block, = mh.run(data, UNITS).seismic
    full = 1.1 * 1.1 * 50 * 64.0 / 12  # 1.1 Ry Fy Zx of a W16X36 [kip-ft]
    assert block.combo.values["M"] == pytest.approx(kip_ft(full / alpha), rel=0.005)
    assert block.combo.values["V"] == pytest.approx(kip(15 + 2 * full / 30 / alpha), rel=0.005)
    # with beams on both faces the earthquake bends them in opposite directions
    data.update(two_sided=True)
    both, = mh.run(data, UNITS).seismic
    assert both.combo.values["M2"] == pytest.approx(-both.combo.values["M"])


def test_omf_counts_in_the_verdict_and_in_the_report():
    data = new("moment_hss_internal")
    assert mh.run(data, UNITS).ok and not mh.run(data, UNITS).seismic
    data["seismic"].update(system="omf", restraint="fr")
    results = mh.run(data, UNITS)
    assert not results.ok and all(c.ok for c in results.combos)
    page = mh.report_html(data, results, UNITS, {})
    assert "Marco ordinario a momento (OMF)" in page and "E1-1" in page
    data["seismic"]["restraint"] = "pr"
    results = mh.run(data, UNITS)
    assert results.ok and "hss_moment.omf_pr_strength" in {
        c.id for c in results.seismic[0].checks}


@pytest.mark.parametrize("system", ("imf", "smf"))
def test_other_moment_frames_are_refused(system):
    data = new("moment_hss_internal")
    data["seismic"]["system"] = system
    with pytest.raises(ValueError, match="AISC 358-22 no precalifica"):
        mh.run(data, UNITS)


def test_the_smaller_side_faces_the_beam_unless_turned():
    data = new("moment_hss_wt")
    assert mh.build(data, UNITS).B == pytest.approx(8 * IN)
    data.update(column_turned=True)
    data["tee"]["length"] = "12 in"
    assert mh.build(data, UNITS).B == pytest.approx(12 * IN)


def test_bottom_plate_repeats_the_top_one():
    data = new("moment_hss_diaphragm", plates__bottom_thickness="1 in")
    top, bottom = mh.build(data, UNITS).plates
    assert bottom.thickness == pytest.approx(IN) and top.thickness == pytest.approx(0.75 * IN)
    assert (bottom.width, bottom.weld_to_column) == (top.width, top.weld_to_column)


def test_loads_of_the_opposite_beam():
    data = new("moment_hss_diaphragm")
    combo = next(c for c in mh.combinations(data, UNITS) if c.factors.get("L") == 1.6)
    f = combo.forces()
    assert f.M == pytest.approx(kip_ft(1.2 * 60 + 1.6 * 70))
    assert f.M_opposite == pytest.approx(kip_ft(1.2 * 60 + 1.6 * 45))
    assert f.column.P == pytest.approx(kip(1.2 * 80 + 1.6 * 60))
    data["two_sided"] = False
    assert "V2" not in mh.used_keys(data)
    assert all(c.forces().M_opposite == 0 for c in mh.combinations(data, UNITS))
    assert "V2, M2" in mh.warnings(mh.build(data, UNITS), data)[0]


@pytest.mark.parametrize("change, text", [
    ({"column": "HSS10.000X0.500"}, "cuadrado o rectangular"),
    ({"plates__strip": ""}, "franjas"),
    ({"plates__top_weld_to_column": ""}, "soldadura a la columna"),
    ({"bolts__rows": 0}, "pernos de ala"),
    ({"gap": "-1 in"}, "holgura"),
    ({"web_plate__rows": 0}, "al menos una fila"),
])
def test_wrong_data_say_what_is_missing(change, text):
    with pytest.raises(ValueError, match=text):
        mh.build(new("moment_hss_diaphragm", **change), UNITS)


@pytest.mark.parametrize("change, text", [
    ({"tee__shape": "W8X31"}, "WT"), ({"gap": "1/2 in"}, "choca"),
    ({"bolts__rows": 4}, "no caben"),
])
def test_wrong_tees(change, text):
    with pytest.raises(ValueError, match=text):
        mh.build(new("moment_hss_wt", **change), UNITS)


def test_a_butt_through_plate_is_refused():
    with pytest.raises(ValueError, match="pernos o con filetes"):
        mh.build(new("moment_hss_through", plates__joint="butt"), UNITS)


# ------------------------------------------------------------------ verdict
def test_short_distances_are_errors():
    data = new("moment_hss_diaphragm", bolts__spacing="1 1/2 in", web_plate__bolt_distance="1 in")
    results = mh.run(data, UNITS)
    bad = {c.id for c in results.limits if c.status.value == "ng"}
    assert {"hss_moment.bolt_min_spacing", "detail.bolt_edge_beam_web"} <= bad
    assert not results.ok


def test_limits_govern_only_when_they_fail():
    results = mh.run(new("moment_hss_direct"), UNITS)
    assert not mh.is_limit(mh.governing(results.all_checks()))
    results = mh.run(new("moment_hss_direct", beam="W16X100", column="HSS8X8X1/2"), UNITS)
    assert mh.governing(results.all_checks()).id == "hss_moment.flange_width"


def test_cidect_is_a_choice_and_says_so():
    data = new("moment_hss_diaphragm", plates__method="cidect")
    ids = {c.id for c in mh.run(data, UNITS).all_checks()}
    assert "hss_moment.diaphragm_cidect" in ids and "hss_moment.diaphragm_yielding" not in ids
    assert "no es AISC" in mh.warnings(mh.build(data, UNITS), data)[-1]
    page = mh.report_html(data, mh.run(data, UNITS), UNITS, {})
    assert "CIDECT" in page and "no es AISC" in page


def test_web_plate_between_the_tees():
    data = new("moment_hss_wt")
    assert not mh.warnings(mh.build(data, UNITS), data)
    data["web_plate"]["length"] = "10 in"
    assert "no cabe" in mh.warnings(mh.build(data, UNITS), data)[0]


# ------------------------------------------------------------------ report
@pytest.fixture(scope="module")
def every_check():
    conns = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    fillet = copy.deepcopy(conns[1])
    fillet.update(flange_weld="fillet", flange_weld_size="5/16 in")
    fillet["web_plate"]["wall_moment"] = True
    partial = new("moment_hss_direct")
    partial["seismic"].update(system="omf", restraint="pr")
    return {c.id: c for data in [*conns, fillet, partial]
            for c in mh.run(data, UNITS).all_checks()}


def test_every_check_has_a_title_and_advice(every_check):
    fallback = advice_for("nothing")
    for cid, c in every_check.items():
        assert check_title(c) != cid, cid
        assert advice_for(cid) != fallback, cid
    assert len({key for key, _ in ADVICE}) == len(ADVICE)


@pytest.mark.parametrize("kind", mh.KINDS)
def test_report(kind, tmp_path):
    data = new(kind)
    results = mh.run(data, UNITS)
    page = mh.report_html(data, results, UNITS, {"name": "Obra"})
    for text in ("Reporte de verificación", "Límites de aplicación y detalle", "Cargas",
                 "Resumen de resultados", "Requisitos de instalación", "Alcance y limitaciones",
                 "resuelva con CalculiX"):
        assert text in page, text
    out = mh.report_docx(tmp_path / "r.docx", tmp_path, data, results, UNITS, {})
    assert Path(out).stat().st_size > 10_000


def test_failing_connection_has_recommendations():
    data = new("moment_hss_direct")
    for case in data["cases"]:
        case["M"] = "90 kip*ft"
    results = mh.run(data, UNITS)
    page = mh.report_html(data, results, UNITS, {})
    assert not results.ok and "Recomendaciones" in page and "diafragma externo" in page


# ------------------------------------------------------------------ picture
def test_picture_follows_the_data():
    pytest.importorskip("pyvista")
    from openfemconex.hss_moment_scene import parts

    for c in json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]:
        mc, at = mh.build(c, UNITS), mh.layout(c, UNITS)
        found = parts(mc, at)
        beams = [p for p in found if p.name == "viga"]
        assert len(beams) == (6 if mc.two_sided else 3)
        assert min(p.mesh.bounds[0] for p in beams[:3]) == pytest.approx(at.gap)
        if mc.detail is HSSDetail.EXTERNAL_DIAPHRAGM:
            ring = next(p.mesh for p in found if p.name == "diafragmas").triangulate()
            assert ring.is_manifold
            assert ring.bounds[3] == pytest.approx(mc.B / 2 + mc.strip)


def test_tee_of_two_plates():
    """A WT by its own sizes has no rolled fillet: k is its flange and k1 half its stem."""
    data = mh.new_connection("MT-1", "moment_hss_wt")
    data["tee"].update(shape="T209X181X18X11", grade="ASTM A572 Gr. 50")
    tee = mh.build(data, UNITS).tee
    assert (tee.d, tee.bf, tee.k, tee.k1) == (209, 181, 18, 5.5)
    assert mh.run(data, UNITS).all_checks()
