# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Stiffeners (ribs) of the HSS splices and of the W end-plate splice: project data,
OpenConex checks, report and advice."""

import pytest

from openfemconex import end_plate_project as epp
from openfemconex import hss_splice_project as hp
from openfemconex import splice_project as sp
from openfemconex.hss_splice_advice import installation_notes, limitations, recommendations
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
US = display_units("US")


def _ribbed(kind: str, **stiffeners) -> dict:
    data = hp.new_connection("x", f"splice_hss_{kind}")
    data["stiffeners"] = {**hp.STIFFENERS, **stiffeners}
    return data


def test_no_stiffeners_by_default():
    for kind in hp.KINDS:
        data = hp.new_connection("x", kind)
        assert not hp.stiffened(data)
        conn = hp.build(data, SI)
        joint = conn.flange or conn.butt
        assert joint is None or joint.stiffeners is None


@pytest.mark.parametrize("kind", ["round_flange", "flange_four_sides", "butt_plate"])
def test_templates_with_stiffeners_pass(kind):
    data = _ribbed(kind)
    assert hp.stiffened(data)
    res = hp.run(data, SI)
    assert res.ok, [(c.id, c.ratio) for c in res.all_checks() if c.status.value == "ng"]
    ids = {c.id for c in res.all_checks()}
    side = "b" if kind == "butt_plate" else "a"
    assert {f"hss_splice.stiffener_thickness_{side}",
            f"hss_splice.stiffener_slenderness_{side}",
            f"hss_splice.stiffener_weld_plate_{side}"} <= ids
    if kind != "butt_plate":
        # the stiffened panel replaces the checks of Design Guide 24 for the flange
        assert "hss_splice.stiffened_panel_a" in ids
        assert not ids & {"hss_splice.prying_a", "hss_splice.round_plate_a"}


def test_mapping_to_the_engine():
    data = _ribbed("flange_four_sides", thickness="3/8 in", grade="ASTM A36", height="2 in",
                   length="", plate_weld="", member_weld="1/4 in", walls=True, every=2)
    st = hp.build(data, US).flange.stiffeners
    assert st.thickness == pytest.approx(9.525)
    assert st.Fy == pytest.approx(248.2, abs=0.1)
    assert st.height == pytest.approx(50.8)
    assert st.length == 0.0 and st.plate_weld == 0.0
    assert st.member_weld == pytest.approx(6.35)
    assert st.walls and st.between and st.every == 2 and st.count == 0
    # round tubes have no walls; the butt plate takes the count
    assert not hp.build(_ribbed("round_flange", walls=True), SI).flange.stiffeners.walls
    assert hp.build(_ribbed("butt_plate", count=3), SI).butt.stiffeners.count == 3
    # configurations without stiffeners ignore the block
    data = hp.new_connection("x", "splice_hss_groove")
    data["stiffeners"] = dict(hp.STIFFENERS)
    assert not hp.stiffened(data)


def test_a_flange_needs_somewhere_to_put_them():
    data = _ribbed("flange_four_sides", between=False, walls=False)
    with pytest.raises(ValueError, match="atiezadores"):
        hp.build(data, SI)


def test_stiffeners_allow_a_thinner_round_flange():
    """DG24 Ex. 7.3 needs t_p ≥ 0.610 in without stiffeners; with one rib between each
    pair of bolts a much thinner plate carries the same tension."""
    def worst(data):
        res = hp.run(data, US)
        return max(c.ratio for c in res.combos[0].checks
                   if c.id.startswith(("hss_splice.round_plate", "hss_splice.stiffened_panel",
                                       "hss_splice.prying", "hss_splice.bolts_tension")))

    base = hp.new_connection("x", "splice_hss_round_flange")
    base["cases"] = [{"name": "P", "type": "D", "N": "150 kip"}]
    base["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "P", "method": "LRFD", "factors": {"P": 1.0}}]}
    base["flange"]["thickness_a"] = "1/2 in"
    plain = worst(base)
    ribbed = worst({**base, "stiffeners": dict(hp.STIFFENERS)})
    assert plain > 1.0
    assert ribbed < 1.0


def test_report_advice_and_notes():
    data = _ribbed("flange_four_sides", thickness="1/4 in")
    conn = hp.build(data, SI)
    res = hp.run(data, SI)
    html = hp.report_html(data, res, SI, {"name": "P"})
    assert "Atiezadores" in html and "cartelas de 1/4 in" in html
    assert any("Atiezadores" in n for n in installation_notes(data, conn))
    assert any("interpretación del programa" in t for t in limitations(data, conn))
    advice = dict(recommendations(res.all_checks()))
    assert any("atiezadores más gruesos" in a for (a,) in advice.values())


# -- W end-plate splice ----------------------------------------------------------------
def _end_plate_splice(**end_plate) -> dict:
    data = sp.new_connection("x", "beam", "end_plate")
    data["end_plate"].update({"layout": "extended_4_stiffened", **end_plate})
    return data


def test_end_plate_splice_checks_the_extension_stiffener_always_with_slenderness():
    res = sp.run(_end_plate_splice(), SI)
    ratios = {c.id: c.ratio for c in res.all_checks()}
    for name in ("thickness", "length", "slenderness"):
        assert f"moment.end_plate_stiffener_{name}" in ratios
    # empty fillets are CJP: no fillet check
    assert "moment.end_plate_stiffener_weld_plate" not in ratios


def test_end_plate_stiffener_data():
    data = _end_plate_splice(stiffener_thickness="3/8 in", stiffener_grade="ASTM A36",
                             stiffener_length="5 in", stiffener_plate_weld="1/4 in",
                             stiffener_flange_weld="1/4 in")
    ep = sp.build(data, US).end_plate
    assert ep.stiffener_thickness == pytest.approx(9.525)
    assert ep.stiffener_Fy == pytest.approx(248.2, abs=0.1)
    assert ep.stiffener_length == pytest.approx(127)
    assert ep.stiffener_plate_weld == pytest.approx(6.35)
    assert ep.stiffener_slenderness
    ids = {c.id for c in sp.run(data, US).all_checks()}
    assert {"moment.end_plate_stiffener_weld_plate",
            "moment.end_plate_stiffener_weld_flange"} <= ids
    rows = epp.stiffener_row(data["end_plate"])
    assert rows and "filete de 1/4 in" in rows[0][1]
    assert not epp.stiffener_row({"layout": "extended_4"})


def test_beam_to_column_end_plate_reads_the_stiffener_without_forcing_slenderness():
    data = epp.new_connection("x")
    data["end_plate"]["layout"] = "extended_4_stiffened"
    data["end_plate"]["stiffener_length"] = "8 in"
    mc = epp.build(data, US)
    assert mc.end_plate.stiffener_length == pytest.approx(203.2)
    assert not mc.end_plate.stiffener_slenderness


def test_example_with_stiffeners_passes():
    import json
    from pathlib import Path

    path = Path(__file__).parents[1] / "examples" / "empalmes_atiezadores.ocnx"
    conns = json.loads(path.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    kinds = set()
    for c in conns:
        module = hp if c["type"] == hp.TYPE else sp
        assert module.run(c, SI).ok, c["name"]
        if c["type"] == hp.TYPE:
            assert hp.stiffened(c)
            kinds.add(c["configuration"])
        elif c["configuration"] == "end_plate":
            assert c["end_plate"]["layout"] == "extended_4_stiffened"
        else:
            assert c["configuration"] == "butt_plate"  # W columns, with and without ribs
    assert kinds == {"round_flange", "flange_four_sides", "butt_plate"}


def test_scene_draws_the_ribs():
    pytest.importorskip("pyvista")
    from openfemconex import hss_scene

    plain = hss_scene.parts(hp.build(hp.new_connection("x", "splice_hss_round_flange"), SI))
    assert not [p for p in plain if p.name == "atiezadores"]
    conn = hp.build(_ribbed("round_flange"), SI)
    ribs = [p for p in hss_scene.parts(conn) if p.name == "atiezadores"]
    assert len(ribs) == 12
    x0, x1 = ribs[0].mesh.bounds[:2]
    assert x1 == pytest.approx(-conn.flange.plate_a.thickness, abs=0.01)
    assert x1 - x0 == pytest.approx(stiffener_length(conn), rel=0.01)


def stiffener_length(conn):
    from openconex.connections.splice.hss import stiffener_layout

    return stiffener_layout(conn)[0].length


def test_fem_model_uses_the_extension_stiffener_data():
    from openfemconex import end_plate_fem as epf

    data = _end_plate_splice(stiffener_thickness="1/2 in", stiffener_grade="ASTM A36",
                             stiffener_length="7 in", stiffener_flange_weld="3/8 in")
    splice = sp.build(data, US)
    model = epf.fem_model(splice.mc, symmetric=True)
    assert model.stiffeners
    assert all(st.thickness == pytest.approx(12.7) for st in model.stiffeners)
    assert all(st.height == pytest.approx(177.8) for st in model.stiffeners)
    assert model.stiffener_steel.Fy == pytest.approx(248.2, abs=0.1)
    assert model.stiffener_steel.Fu == pytest.approx(400, abs=1)
    assert model.stiffener_weld == pytest.approx(9.525)
