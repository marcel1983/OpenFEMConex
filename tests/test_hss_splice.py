# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Splice of round and rectangular HSS: project data, OpenConex engine and report."""

import copy
import json
from pathlib import Path

import pytest
from openconex.connections.splice.hss import HSSSpliceKind

from openfemconex import hss_splice_project as hp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.hss_splice_advice import installation_notes, limitations, recommendations
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
US = display_units("US")
EXAMPLE = Path(__file__).parents[1] / "examples" / "empalmes_hss.ocnx"


@pytest.mark.parametrize("kind", list(hp.KINDS))
def test_every_template_builds_runs_and_passes(kind):
    data = hp.new_connection("x", kind)
    assert data["configuration"] == hp.KINDS[kind]
    assert hp.kind_of(data) == kind
    conn = hp.build(data, SI)
    assert conn.kind is HSSSpliceKind(hp.KINDS[kind])
    res = hp.run(data, SI)
    assert res.ok, [(c.id, c.ratio) for c in res.all_checks() if c.status.value == "ng"]
    assert res.detailing and all(c.combo == DETAIL_COMBO for c in res.detailing)
    ids = {c.id for c in res.combos[0].checks}
    assert {"hss_splice.tube_a_section", "hss_splice.tube_b_section"} <= ids
    assert hp.summary(data)


def test_round_flange_template_is_dg24_example_73():
    """HSS6.625×0.375, 6 bolts of 7/8 in on b = 1.5 in, 3/4 in plate: the number of bolts
    needed is n = 5.58 at P_u = 150 kips (DG24 Ex. 7.3), so the ratio scales with P_u."""
    data = hp.new_connection("x", "splice_hss_round_flange")
    data["cases"] = [{"name": "P", "type": "D", "N": "150 kip"}]
    data["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "P", "method": "LRFD", "factors": {"P": 1.0}}]}
    res = hp.run(data, US)
    checks = {c.id: c for c in res.combos[0].checks}
    assert checks["hss_splice.bolts_tension"].ratio == pytest.approx(5.58 / 6, rel=0.01)
    assert hp.bolt_count(hp.build(data, US)) == 6


def test_every_configuration_takes_all_six_forces():
    """Tension and compression, both shears, torsion and both moments."""
    for kind in hp.KINDS:
        data = hp.new_connection("x", kind)
        for sign in (1, -1):
            data["cases"] = [{"name": "A", "type": "D", "N": f"{sign * 50} kN",
                              "Vy": "5 kN", "Vz": "5 kN", "T": "1 kN·m", "My": "2 kN·m",
                              "Mz": "2 kN·m"}]
            res = hp.run(data, SI)
            live = [c for c in res.combos[0].checks if c.applicable and c.ratio > 0]
            assert live, (kind, sign)


def test_wrong_shape_for_the_configuration_and_bad_data():
    data = hp.new_connection("x", "splice_hss_round_flange")
    data["tube_a"] = "HSS6X6X3/8"
    with pytest.raises(ValueError, match="redondos"):
        hp.build(data, SI)
    data = hp.new_connection("x", "splice_hss_flange_four_sides")
    data["tube_a"] = "HSS6.625X0.375"
    with pytest.raises(ValueError, match="rectangulares"):
        hp.build(data, SI)
    bad = copy.deepcopy(data)
    bad["tube_a"] = "W10X49"
    with pytest.raises(ValueError, match="tubo"):
        hp.build(bad, SI)
    bad = hp.new_connection("x")
    bad["configuration"] = "sleeve"
    with pytest.raises(ValueError, match="configuración"):
        hp.build(bad, SI)
    bad = hp.new_connection("x")
    bad["tube_b"] = "HSS6.625X0.375"
    with pytest.raises(ValueError):
        hp.build(bad, SI)


def test_two_sided_flange_uses_the_chosen_faces():
    data = hp.new_connection("x", "splice_hss_flange_two_sides")
    conn = hp.build(data, SI)
    assert conn.flange.rows_y == 2 and conn.flange.rows_z == 0
    data["flange"]["sides"] = "z"
    data["flange"]["rows_z"] = 3
    conn = hp.build(data, SI)
    assert conn.flange.rows_y == 0 and conn.flange.rows_z == 3
    assert hp.bolt_count(conn) == 6


def test_butt_plate_with_a_change_of_section_and_pjp():
    data = hp.new_connection("x", "splice_hss_butt_plate")
    conn = hp.build(data, SI)
    assert conn.tube_a.name != conn.tube_b.name
    data = hp.new_connection("x", "splice_hss_groove")
    data["groove"] = {"weld": "pjp", "throat": "1/4 in", "transition": True}
    res = hp.run(data, SI)
    assert "hss_splice.pjp_weld" in {c.id for c in res.combos[0].checks}
    data["groove"]["throat"] = ""
    with pytest.raises(ValueError, match="garganta"):
        hp.build(data, SI)


def test_bad_layout_is_an_error_with_advice():
    data = hp.new_connection("x", "splice_hss_flange_four_sides")
    data["flange"]["pitch_y"] = "1 in"
    res = hp.run(data, SI)
    bad = [c for c in res.detailing if c.status.value == "ng"]
    assert any(c.id == "hss_splice.bolts_min_spacing" for c in bad)
    assert not res.ok
    advice = dict(recommendations(res.all_checks()))
    assert any("Separe los pernos" in a for (a,) in advice.values())


def test_advice_notes_and_limitations():
    for kind in hp.KINDS:
        data = hp.new_connection("x", kind)
        conn = hp.build(data, SI)
        assert installation_notes(data, conn)
        assert limitations(data, conn)
    data = hp.new_connection("x", "splice_hss_round_flange")
    assert any("Guía de Diseño 24" in t for t in limitations(data, hp.build(data, SI)))


def test_report_html_and_docx(tmp_path):
    data = hp.new_connection("ET-9", "splice_hss_round_flange")
    res = hp.run(data, SI)
    html = hp.report_html(data, res, SI, {"name": "P"}, figures="esquemas")
    assert "Reporte de verificación · ET-9" in html
    assert "Disposición de pernos" in html
    assert "esquemas/hss_configuraciones.png" in html
    assert "Guía de Diseño 24" in html
    path = hp.report_docx(tmp_path / "r.docx", tmp_path, data, res, SI, {"name": "P"})
    assert Path(path).exists()


def test_example_has_the_seven_configurations():
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    conns = data["openfemconex"]["connections"]
    assert sorted(c["configuration"] for c in conns) == sorted(hp.CONFIGURATIONS)
    for c in conns:
        assert hp.run(c, SI).ok, c["name"]


def test_side_plates_s1():
    """S-1: through bolts by default, blind bolts with the manufacturer's data, one pair
    of faces (shear path), bolt count, report rows and the seismic rule (§D2.2)."""
    data = hp.new_connection("ET-7", "splice_hss_side_plates")
    conn = hp.build(data, SI)
    assert conn.side is not None and conn.side.blind is None
    assert hp.bolt_count(conn) == 24  # 2 pairs x 2 tubes x 6 through bolts
    res = hp.run(data, SI)
    ids = {c.id for c in res.combos[0].checks}
    assert {"hss_splice.side_bolts_z_a", "hss_splice.side_plate_y_compression",
            "hss_splice.side_tube_b_net_rupture"} <= ids
    assert any(c.id == "hss_splice.side_bolts_crossing" for c in res.detailing)
    html = hp.report_html(data, res, SI, {"name": "P"})
    assert "pernos pasantes" in html and "Cubreplacas" in html
    # blind bolts
    data["side"].update(bolt_type="blind", blind_name="HB20", blind_shear="120 kN",
                        blind_hole="33 mm", blind_min_spacing="70 mm", blind_min_edge="35 mm")
    conn = hp.build(data, SI)
    assert conn.side.blind is not None and conn.side.blind.name == "HB20"
    assert hp.bolt_count(conn) == 48
    res = hp.run(data, SI)
    assert not any(c.id == "hss_splice.side_bolts_crossing" for c in res.detailing)
    assert "pernos ciegos HB20" in hp.report_html(data, res, SI, {"name": "P"})
    data["side"]["blind_shear"] = ""
    with pytest.raises(ValueError, match="perno ciego"):
        hp.build(data, SI)
    # only the faces of width B: V_z has no load path
    data = hp.new_connection("ET-7", "splice_hss_side_plates")
    data["side"]["faces"] = "z"
    data["cases"] = [{"name": "D", "type": "D", "N": "50 kN", "Vz": "5 kN"}]
    res = hp.run(data, SI)
    bad = {c.id for c in res.all_checks() if c.status.value == "ng"}
    assert "hss_splice.side_shear_path" in bad
    advice = dict(recommendations(res.all_checks()))
    assert any("otro par de caras" in a for (a,) in advice.values())
    # round tubes are not allowed
    data = hp.new_connection("ET-7", "splice_hss_side_plates")
    data["tube_a"] = "HSS6.625X0.375"
    with pytest.raises(ValueError):
        hp.build(data, SI)
    # seismic column: §D2.2 pretensioned bolts are not possible
    data = hp.new_connection("ET-7", "splice_hss_side_plates")
    data["seismic"] = {"system": "SFRS"}
    res = hp.run(data, SI)
    assert any(c.id == "hss_splice.seismic_side_bolts" and c.status.value == "ng"
               for c in res.seismic)
