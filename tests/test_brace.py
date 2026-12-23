# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Braces at the column base through gusset plates (openfemconex.brace)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
from openconex.connections.bracing.brace import TAN30, _hss_shear_lag
from openconex.core.loads import LoadCombination, Method
from openconex.core.model import BoltSpec
from openconex.core.shapes import aisc_shapes

from openfemconex.brace import (
    Brace,
    BraceBolts,
    Gusset,
    brace_forces,
    check_brace,
    column_edge,
    gusset_polygon,
    interface_forces,
    section_of,
    welded_edges,
    whitmore,
)
from openfemconex.extras import load_extended
from openfemconex.report import check_title
from openfemconex.study import Study

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "placa_base_arriostres.ocnx"
COLUMN = aisc_shapes().get("W12X96").to_ishape()


def hss_brace(**kw) -> Brace:
    g = kw.pop("gusset", Gusset(thickness=19.0, length=400.0, height=350.0))
    return Brace(kw.pop("face", "+x"), kw.pop("angle", 45.0), section_of("HSS6X6X3/8", "hss"),
                 g, tip=420.0, weld_length=250.0, **kw)


def angle_brace(**kw) -> Brace:
    bolts = BraceBolts(BoltSpec(diameter=22.225), rows=4, pitch=76.2, end=38.1)
    g = Gusset(thickness=16.0, length=400.0, height=350.0, edge=40.0, side=40.0)
    return Brace(kw.pop("face", "-x"), 45.0, section_of("L4X4X1/2", "double_angle"), g,
                 tip=420.0, grade="ASTM A36", bolts=bolts, **kw)


@pytest.mark.parametrize("eb", [0.0, 40.0])
@pytest.mark.parametrize("angle", [35.0, 45.0, 60.0])
def test_uniform_force_method_is_in_equilibrium(eb, angle):
    """Interface forces add up to the brace force, and their moments about the work
    point balance with the couples left by the actual geometry (Manual Part 13)."""
    b = hss_brace(angle=angle, eb=eb)
    f = interface_forces(b, COLUMN)
    th = b.theta
    assert f.welded_column
    assert f.Hb + f.Hc == pytest.approx(math.sin(th))
    assert f.Vb + f.Vc == pytest.approx(math.cos(th))
    # ideal centroids satisfy Eq. 13-1
    assert f.alpha - f.beta * math.tan(th) == pytest.approx(eb * math.tan(th) - f.ec)
    r = math.hypot(f.alpha + f.ec, f.beta + eb)
    assert f.Vc == pytest.approx(f.beta / r)  # Eq. 13-2
    assert f.Hc == pytest.approx(f.ec / r)  # Eq. 13-3
    assert f.Vb == pytest.approx(eb / r)  # Eq. 13-4
    assert f.Hb == pytest.approx(f.alpha / r)  # Eq. 13-5
    moment = ((f.alpha_bar + f.ec) * f.Vb - eb * f.Hb) + (f.ec * f.Vc - (f.beta_bar + eb) * f.Hc)
    assert abs(moment) == pytest.approx(abs(f.Mc - f.Mb), abs=1e-9)


def test_ideal_geometry_leaves_no_couples():
    """Gusset sized so that the actual centroids are the ideal ones: no moments."""
    # ec = d/2, eb = 0, θ = 45°: α = β - ec. With the clip c, ᾱ = (c + Lp)/2 and
    # β̄ = (c + Lc)/2, so Lp = Lc - 2 ec.
    ec = COLUMN.d / 2
    lc = 700.0
    g = Gusset(thickness=19.0, length=lc - 2 * ec, height=lc, clip=20.0, side=0.0, edge=0.0)
    b = Brace("+x", 45.0, section_of("HSS4X4X1/4", "hss"), g, tip=500.0, weld_length=150.0)
    lp, lcol = welded_edges(gusset_polygon(b, ec))
    assert (lp, lcol) == pytest.approx((lc - 2 * ec, lc))
    f = interface_forces(b, COLUMN)
    assert f.Mb == pytest.approx(0.0, abs=1e-9)
    assert f.Mc == pytest.approx(0.0, abs=1e-9)
    assert f.alpha == pytest.approx(f.alpha_bar)
    assert f.beta == pytest.approx(f.beta_bar)


def test_gusset_on_the_plate_only_takes_the_whole_force_with_its_moment():
    """Special Case 3 with ec: Hb = Hr, Vb = Vr, Mb = Vr(ec + ᾱ) - Hr eb."""
    g = Gusset(thickness=16.0, length=300.0, height=300.0, to_column=False, gap=10.0)
    b = hss_brace(face="-y", gusset=g, eb=25.0)
    f = interface_forces(b, COLUMN)
    th = b.theta
    assert not f.welded_column
    assert f.ec == pytest.approx(COLUMN.tw / 2 + 10.0)
    assert (f.Hb, f.Vb, f.Hc, f.Vc) == pytest.approx((math.sin(th), math.cos(th), 0, 0))
    assert abs(f.Mb) == pytest.approx(abs((f.ec + f.alpha_bar) * math.cos(th)
                                          - 25.0 * math.sin(th)))


def test_column_edge_by_face():
    g = Gusset(thickness=16.0, length=300.0, height=300.0)
    assert column_edge(COLUMN, "+x", g) == (COLUMN.d / 2, 0.0, True)
    ec, face, welded = column_edge(COLUMN, "+y", g)
    assert not welded and ec == pytest.approx(COLUMN.tw / 2)
    assert face == pytest.approx(COLUMN.bf / 2 - COLUMN.tw / 2)


def test_whitmore_width_spreads_30_degrees():
    b = hss_brace()
    ec = COLUMN.d / 2
    lw, inside, _, lavg = whitmore(b, ec)
    assert lw == pytest.approx(b.section.height + 2 * b.weld_length * TAN30)
    assert 0 < inside <= lw
    assert lavg > 0


def test_shear_lag_of_slotted_rectangular_hss():
    """Table D3.1 Case 5, rectangular HSS: x̄ = b - (2b² + tH - 2t²)/(2H + 4b - 4t)."""
    b = hss_brace()
    sec = b.section
    H, half, t = sec.height, sec.width / 2, sec.t
    xbar = half - (2 * half**2 + t * H - 2 * t * t) / (2 * H + 4 * half - 4 * t)
    U, x = _hss_shear_lag(b, 19.0)
    assert x == pytest.approx(xbar)
    assert U == pytest.approx(1 - xbar / b.weld_length)


def test_shear_lag_of_slotted_round_hss():
    g = Gusset(thickness=16.0, length=400.0, height=350.0)
    b = Brace("+x", 45.0, section_of("HSS8.625X0.322", "hss"), g, tip=420.0, weld_length=250.0,
              slot_gap=0.0)
    R = (b.section.height - b.section.t) / 2
    th = math.pi / 2 - 8.0 / R
    xbar = R * math.sin(th) / th - 8.0
    U, x = _hss_shear_lag(b, 16.0)
    assert x == pytest.approx(xbar)
    assert U == pytest.approx((1 + (xbar / 250.0) ** 3.2) ** -10)


def test_brace_forces_at_the_base():
    """A brace in tension on +x pulls the base up and towards +x: P < 0, V2 > 0 and the
    moment of the shear about the plate-concrete interface."""
    b = hss_brace(angle=45.0)
    f = brace_forces(b, 100e3, plate_thickness=40.0)
    h = 100e3 / math.sqrt(2)
    assert (f.P, f.V2, f.V3) == pytest.approx((-h, h, 0.0))
    assert f.M3 == pytest.approx(40.0 * h)
    f = brace_forces(hss_brace(face="-y"), -100e3, plate_thickness=40.0)
    assert (f.P, f.V2, f.V3) == pytest.approx((h, 0.0, h))
    assert f.M2 == pytest.approx(-40.0 * h)


def test_compression_adds_buckling_and_column_crippling():
    b = hss_brace()
    ids = {r.id for r in check_brace(b, -500e3, COLUMN)}
    assert "brace.+x.whitmore_buckling" in ids
    assert "brace.+x.column_web_crippling" in ids
    ids = {r.id for r in check_brace(b, 500e3, COLUMN)}
    assert "brace.+x.whitmore_buckling" not in ids
    assert {"brace.+x.whitmore_yield", "brace.+x.member_rupture", "brace.+x.weld_plate",
            "brace.+x.weld_column", "brace.+x.gusset_block_shear"} <= ids


def test_bolted_angles_checks():
    b = angle_brace()
    res = {r.id: r for r in check_brace(b, 400e3, COLUMN)}
    assert "brace.-x.bolts_gusset" in res and "brace.-x.angle_block_shear" in res
    # four bolts per line: U = 0.80 from Case 8 governs over 1 - x̄/l
    rupture = res["brace.-x.member_rupture"]
    U = next(s.value for s in rupture.steps if s.symbol == "U")
    assert U == pytest.approx(max(0.8, 1 - b.section.xbar / (3 * 76.2)))
    # bolt group: double shear of A325-N 7/8 in governs on the gusset interior bolts
    assert res["brace.-x.bolts_gusset"].capacity > 0


def test_unequal_leg_angle_uses_the_properties_of_its_long_leg():
    """L6X4X1/2 bolted through its 6 in leg: x is measured from the back of that leg
    (0.981 in in the Manual, not 1.98 in), so 1 - x/l is larger than with y."""
    s = section_of("L6X4X1/2", "angle")
    assert s.leg == pytest.approx(6.0 * 25.4)
    assert s.xbar == pytest.approx(0.981 * 25.4, rel=0.01)
    assert s.i_long < s.i_short


def test_block_shear_of_angles_counts_both_bolt_lines():
    """Two gage lines, by hand: the tension plane goes from the first line to the toe."""
    bolts = BraceBolts(BoltSpec(diameter=19.05), rows=3, lines=2, pitch=75.0, gage=60.0,
                       gage_heel=50.0, end=40.0)
    brace = Brace("+x", 45.0, section_of("L6X4X1/2", "angle"),
                  Gusset(thickness=12.7, length=400.0, height=350.0), tip=420.0, bolts=bolts,
                  grade="ASTM A572 Gr. 50")
    checks = {c.id: c for c in check_brace(brace, 100e3, COLUMN)}
    t, d_h, Fy, Fu = 12.7, 22.225, 345.0, 450.0
    shear = min(0.6 * Fu * (190 - 2.5 * d_h), 0.6 * Fy * 190) * t
    tension = Fu * (6 * 25.4 - 50 - 1.5 * d_h) * t
    assert checks["brace.+x.angle_block_shear"].capacity == pytest.approx(
        0.75 * (shear + tension), rel=0.01)


def test_brace_reaching_the_plate_is_flagged():
    b = hss_brace(angle=20.0)
    b = Brace(b.face, 20.0, b.section, b.gusset, tip=150.0, weld_length=250.0)
    res = {r.id: r for r in check_brace(b, 100e3, COLUMN)}
    assert res["brace.+x.clearance"].status.value == "ng"


def test_example_project_adds_the_braces_to_the_base():
    project, extras = load_extended(EXAMPLE)
    assert [b.face for b in extras.braces] == ["+x", "-x"]
    study = Study(project, extras=extras)
    combos = dict((c.name, (c, ld)) for c, ld in study.combinations())
    combo, loads = combos["LRFD-1"]
    # both braces push towards +x (one pulls, the other pushes): 0.707 (400 + 300) + dead
    assert loads.Vx == pytest.approx(math.sqrt(0.5) * (400e3 + 300e3), rel=1e-6)
    checks = study.brace_checks(combo)
    assert {r.id.split(".")[1] for r in checks} == {"+x", "-x"}
    assert all(r.status.value != "ng" for r in checks)
    title = check_title(next(r for r in checks if r.id == "brace.+x.whitmore_yield"))
    assert title.startswith("Arriostre +x")


def test_unknown_face_is_rejected():
    from openconex.io.project import Project

    from openfemconex.extras import parse_braces

    project = Project.model_validate({**_example_base()})
    with pytest.raises(ValueError, match="cara"):
        parse_braces(project, [{"face": "z", "section": "HSS6X6X3/8", "tip": "400 mm"}])


def _example_base() -> dict:
    import json

    from openfemconex.extras import split_data

    return split_data(json.loads(EXAMPLE.read_text(encoding="utf-8")))[0]


def test_wrong_section_is_reported_in_spanish():
    from openfemconex.extras import parse_braces

    with pytest.raises(ValueError, match="perfil no válido para el arriostre"):
        parse_braces(None, [{"face": "+x", "kind": "hss", "section": "L4X4X1/2"}])


def test_combination_factor_on_brace_force():
    project, extras = load_extended(EXAMPLE)
    combo = LoadCombination(name="X", method=Method.LRFD, factors={"E": 2.0})
    from openfemconex.brace import brace_axial

    assert brace_axial(extras.braces[0], combo) == pytest.approx(800e3)


def test_gusset_beyond_the_plate_edge_is_flagged():
    from openfemconex.brace import plate_edges

    b = hss_brace()
    ec = COLUMN.d / 2
    edges = plate_edges(600.0, 560.0)
    res = {r.id: r for r in check_brace(b, 100e3, COLUMN, plate_edge=edges["+x"])}
    on = res["brace.+x.on_plate"]
    assert on.demand == pytest.approx(ec + welded_edges(gusset_polygon(b, ec))[0])
    assert on.capacity == pytest.approx(300.0 - b.gusset.weld_plate)
    assert on.status.value == "ng"
    assert plate_edges(600.0, 560.0, ex=50.0)["-x"] == pytest.approx(350.0)


def test_anchor_under_the_gusset_is_flagged():
    from openfemconex.brace import anchor_clearance

    b = hss_brace()
    ec = COLUMN.d / 2
    # one rod on the gusset plane, another clear of its length
    r = anchor_clearance(b, ec, [(ec + 100.0, 0.0), (-400.0, 0.0)], 80.0)
    assert r.capacity == pytest.approx(0.0) and r.status.value == "ng"
    r = anchor_clearance(b, ec, [(ec + 100.0, 150.0)], 80.0)
    assert r.demand == pytest.approx(40.0 + 19.0 / 2 + b.gusset.weld_plate)
    assert r.status.value == "ok"
    assert anchor_clearance(b, ec, [(-400.0, 0.0)], 80.0) is None


def test_gusset_geometry_for_the_3d_view():
    from openfemconex.brace import gusset_plate

    b = hss_brace(face="-x")
    g = gusset_plate(b, COLUMN)
    assert g.ec == pytest.approx(COLUMN.d / 2)
    assert g.outline == tuple(gusset_polygon(b, g.ec))
    # u runs away from the column: towards -x on face -x, from the plate top
    x, y, z = g.to_global(10.0, 20.0, tp=50.0)
    assert (x, y, z) == pytest.approx((-(g.ec + 10.0), 0.0, 70.0))
    assert g.to_global(0.0, 0.0, 50.0, across=5.0)[1] == pytest.approx(5.0)
    assert g.direction == pytest.approx((math.sin(b.theta), math.cos(b.theta)))
    project, extras = load_extended(EXAMPLE)
    model = Study(project, extras=extras).model()
    assert [g.face for g in model.gussets] == ["+x", "-x"]



def test_reinforcing_plates_in_the_3d_view():
    from openfemconex.brace import Reinforcement, gusset_plate
    from openfemconex.scenes import _reinforcement_profile

    assert gusset_plate(hss_brace(), COLUMN).reinforcement is None
    b = hss_brace(reinforcement=Reinforcement(16.0, 100.0, 150.0, 250.0))
    g = gusset_plate(b, COLUMN)
    s_red = b.tip + b.weld_length
    # past the welds, the slot runs to the edge of the gusset
    end = s_red + b.gusset.edge + 250.0
    assert g.reinforcement == pytest.approx((s_red - 150.0, end, 100.0, 16.0))
    parts = _reinforcement_profile(g)
    assert len(parts) == 2  # one plate on each wall parallel to the gusset
    # outside the walls, across the gusset plane
    assert min(abs(bb) for a, bb in parts[0]) == pytest.approx(b.section.width / 2)


def test_fem_model_applies_brace_forces_on_the_gussets(tmp_path):
    """The gussets are meshed and tied to the plate and the column; the brace forces
    act on them and the column top takes the rest, so that the totals at the base are
    those of the combination."""
    from dataclasses import replace

    from openfemconex.inp import column_loads, write_inp

    project, extras = load_extended(EXAMPLE)
    study = Study(project, extras=extras)
    study.settings = replace(study.settings, fast=True)
    model = study.model()
    mesh = study.mesh(model)
    assert "GUSSET" in mesh.parts and len(mesh.gussets) == 2
    for gi in mesh.gussets:
        assert len(gi["plate_nodes"]) and gi["plate_faces"]
        assert len(gi["column_nodes"]) and gi["column_faces"]
        assert gi["load_weights"].sum() == pytest.approx(1.0)
    _, loads = study.combinations()[0]
    assert loads.gusset_forces == pytest.approx((376e3, -324e3))
    col = column_loads(model, loads, mesh)
    total = [col.P, col.Vx, col.Vy, col.Mx, col.My]
    for g, F in zip(model.gussets, loads.gusset_forces):
        total = [a + b for a, b in zip(total, g.interface(F, model.tp))]
    assert total == pytest.approx([loads.P, loads.Vx, loads.Vy, loads.Mx, loads.My])
    write_inp(tmp_path / "m.inp", model, mesh, loads)
    text = (tmp_path / "m.inp").read_text()
    assert text.count("*TIE") == 4 and "GUSSETSTEEL2" in text


def test_nut_under_a_w_shape_brace_needs_room():
    from openfemconex.brace import brace_anchor_clearance

    _, extras = load_extended(EXAMPLE.with_name("placa_base_arriostres_w.ocnx"))
    b = extras.braces[0]
    assert b.w_end is not None and b.face == "+x"
    x0 = b.tip * math.sin(b.theta) + b.section.height / 2 * math.cos(b.theta)
    z0 = b.tip * math.cos(b.theta) - b.section.height / 2 * math.sin(b.theta) - b.eb
    # straight below the lower corner: 45 degrees, half a washer more of height past it
    r = brace_anchor_clearance(b, [(x0 + 100.0, 0.0)], 80.0, 40.0)
    assert r.id == "brace.+x.brace_anchor_clearance"
    assert r.demand == pytest.approx(3 * 40.0 + 10.0)
    assert r.capacity == pytest.approx(z0 + 60.0)
    # farther from the column there is more room; a rod off the side of the brace has it all
    far = brace_anchor_clearance(b, [(x0 + 200.0, 0.0)], 80.0, 40.0)
    assert far.capacity == pytest.approx(z0 + 160.0)
    assert brace_anchor_clearance(b, [(x0, 400.0)], 80.0, 40.0) is None
    assert brace_anchor_clearance(b, [(-x0, 0.0)], 80.0, 40.0) is None
    tall = brace_anchor_clearance(b, [(x0 + 100.0, 0.0)], 80.0, z0)
    assert tall.status.value == "ng"
    assert brace_anchor_clearance(hss_brace(), [(x0, 0.0)], 80.0, 40.0) is None


def test_w_shape_brace_data_and_texts():
    project, extras = load_extended(EXAMPLE.with_name("placa_base_arriostre_w_scbf.ocnx"))
    (b,) = extras.braces
    assert b.section.kind.value == "w" and b.grade == "ASTM A992"
    assert b.w_end.flanges is not None and b.w_end.web is not None
    assert b.reinforcement is None  # welded parts leave no holes in the flanges
    study = Study(project, extras=extras)
    model = study.model()
    assert model.gussets[0].brace is b  # drawn with its parts
    text = next(v for _, v in study.inputs(model) if "W6X25" in v)
    assert "4 ángulos L3X2X1/2" in text and "304.8 mm" in text
