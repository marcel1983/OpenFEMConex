# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the welded moment connections: CJP flanges (II.B-3, WUF-W, RBS) and
flange plates (II.B-2, BFP)."""

import math
import shutil

import numpy as np
import pytest
from openconex.units import UnitSystem

from openfemconex import end_plate_project as epp
from openfemconex import welded_moment as wm
from openfemconex import wm_fem as F

UNITS = UnitSystem()
CCX = pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")


def connection(kind: str):
    data = wm.new_connection("MS-1", kind)
    return data, epp.build(data, UNITS)


@pytest.mark.parametrize("kind", ["moment_welded_flange", "moment_wuf_w", "moment_rbs"])
def test_cjp_templates_mesh(kind):
    _, mc = connection(kind)
    assert F.has_fem(mc)
    m = F.build_model(mc, fast=True)
    c = m.nodes
    # the CJP welds: the flange ends are nodes of the column face
    col_nodes = set(np.unique(m.column).tolist())
    end = np.unique(m.beam)[np.abs(c[np.unique(m.beam) - 1, 0]) < 1e-6]
    flange = end[np.abs(c[end - 1, 2]) > mc.beam.d / 2 - mc.beam.tf - 1e-6]
    assert len(flange) and set(flange.tolist()) <= col_nodes
    assert len(m.weld) and len(m.beam_end)
    if kind == "moment_wuf_w":
        assert not m.bolts  # the plate is welded to the web
        web = end[np.abs(c[end - 1, 2]) < mc.beam.d / 2 - mc.beam.tf - 1e-6]
        assert len(web) and set(web.tolist()) <= col_nodes
    else:
        assert len(m.bolts) == mc.web.rows
        assert all(len(b.plate) and len(b.web) for b in m.bolts)
    if kind == "moment_rbs":
        # the reduced section: fewer flange cells across the centre of the cut
        a, b, cut = F._rbs(mc)
        centres = c[m.beam - 1].mean(axis=1)
        top = np.abs(centres[:, 2]) > mc.beam.d / 2 - mc.beam.tf

        def width(x0):
            return np.ptp(centres[top & (np.abs(centres[:, 0] - x0) < m.size), 1])

        assert width(a + b / 2) < width(a / 2) - cut


def weak_axis():
    data = wm.new_connection("MS-1", "moment_welded_flange")
    data["support"] = "web"
    data["column"] = "W14X90"
    data["flange_plates"].update(top_thickness="7/8 in", top_weld_to_column="3/8 in",
                                 bottom_thickness="1 in", bottom_weld_to_column="3/8 in")
    data["column_side"].update(continuity_plate="")
    return data, epp.build(data, UNITS)


def test_weak_axis_mesh():
    """CJP flanges to connection plates between the column flanges (DG13 App. D)."""
    _, mc = weak_axis()
    assert F.has_fem(mc)
    m = F.build_model(mc, fast=True)
    c = m.nodes
    clear = mc.column.d - 2 * mc.column.tf
    # the plates are welded to the inner faces of the column flanges, up to the tips
    for pairs in m.fp_column_weld:
        assert pairs
        pc = c[[a - 1 for a, _ in pairs]]
        assert np.allclose(np.abs(pc[:, 1]), clear / 2)
        assert pc[:, 0].max() == pytest.approx((mc.column.bf - mc.column.tw) / 2)
    # the beam flanges share the nodes of the plate ends (CJP)
    beam = np.unique(m.beam)
    x0 = c[beam - 1, 0].min()
    assert x0 == pytest.approx((mc.column.bf - mc.column.tw) / 2 + mc.plate_extension)
    end = beam[np.abs(c[beam - 1, 0] - x0) < 1e-6]
    assert set(end.tolist()) <= set(np.unique(m.flange_plates).tolist())
    assert len(m.bolts) == mc.web.rows and all(b.web.size for b in m.bolts)


def weak_plates(kind):
    data = wm.new_connection("MS-1", kind)
    data.update(support="web", column="W14X90", seismic=None)
    if kind == "moment_bfp":  # the template has CJP welds, only for the column flange
        data["flange_plates"]["top_weld_to_column"] = "1/2 in"
    return data, epp.build(data, UNITS)


@pytest.mark.parametrize("kind", ["moment_welded_flange_plate", "moment_bfp"])
def test_weak_axis_flange_plates_mesh(kind):
    """Flange plates to the column web: on the outer faces of the beam flanges, welded to
    the column flanges up to their tips, tied to the beam by fillets or bolts."""
    _, mc = weak_plates(kind)
    assert F.has_fem(mc)
    m = F.build_model(mc, fast=True)
    c = m.nodes
    clear = mc.column.d - 2 * mc.column.tf
    tip = (mc.column.bf - mc.column.tw) / 2
    for pairs in m.fp_column_weld:
        pc = c[[a - 1 for a, _ in pairs]]
        assert len(pairs) and np.allclose(np.abs(pc[:, 1]), clear / 2)
        assert pc[:, 0].max() == pytest.approx(tip)
    zp = c[np.unique(m.flange_plates) - 1, 2]
    assert zp.max() == pytest.approx(mc.beam.d / 2 + mc.top.thickness)
    assert c[np.unique(m.beam) - 1, 0].min() == pytest.approx(F.setback(mc))
    if kind == "moment_bfp":
        assert len(m.flange_bolts) == 4 * mc.rows and all(b.web.size for b in m.flange_bolts)
    else:
        assert all(len(g) for g in m.fp_beam_weld)


def test_drift_check():
    """0.80 M_p at the required drift, interpolated on the push; the drift itself when
    the model does not get there."""
    push = F.SeismicPush([(0.0, 0.0), (0.02, 1.05), (0.05, 0.9)], Mp=1.0, drift=0.04,
                         system="smf", lever=3000.0, converged=True)
    c = push.check()
    assert c.id == "moment.fem_seismic_drift"
    assert push.moment_at(0.04) == pytest.approx(0.95)
    assert c.ratio == pytest.approx(0.8 / 0.95)
    short = F.SeismicPush([(0.0, 0.0), (0.03, 1.0)], 1.0, 0.04, "smf", 3000.0, False)
    assert short.check().ratio == pytest.approx(0.04 / 0.03)
    assert short.check().status.value == "ng"


@pytest.mark.parametrize("kind", ["moment_welded_flange_plate", "moment_bfp"])
def test_flange_plate_templates_mesh(kind):
    _, mc = connection(kind)
    assert F.has_fem(mc)
    m = F.build_model(mc, fast=True)
    c = m.nodes
    # the beam is set back from the face: none of its nodes on the column face
    assert c[np.unique(m.beam) - 1, 0].min() >= F.setback(mc) - 1e-6
    assert len(m.flange_plates) and len(m.fp_column_weld) == 2
    shared = set(np.unique(m.flange_plates)) & set(np.unique(m.column))
    if kind == "moment_bfp":  # CJP: the ends of both plates are nodes of the column face
        assert not any(m.fp_column_weld)
        ends = c[np.array(sorted(shared)) - 1]
        assert np.allclose(ends[:, 0], 0.0)
        for sign, p in ((1, mc.top), (-1, mc.bottom or mc.top)):
            z = sign * ends[sign * ends[:, 2] > 0][:, 2]
            y = ends[sign * ends[:, 2] > 0][:, 1]
            assert (z.min(), z.max()) == pytest.approx((mc.beam.d / 2,
                                                        mc.beam.d / 2 + p.thickness))
            assert (y.min(), y.max()) == pytest.approx((-p.width / 2, p.width / 2))
    else:
        assert all(len(g) for g in m.fp_column_weld) and not shared
    # the plates sit on the outer faces of the flanges
    zp = c[np.unique(m.flange_plates) - 1, 2]
    assert zp.max() == pytest.approx(mc.beam.d / 2 + mc.top.thickness)
    assert zp.min() == pytest.approx(-mc.beam.d / 2 - (mc.bottom or mc.top).thickness)
    if kind == "moment_bfp":
        assert len(m.flange_bolts) == 2 * 2 * mc.rows and not m.fp_beam_weld
        assert all(len(b.plate) and len(b.web) for b in m.flange_bolts)
    else:
        assert not m.flange_bolts and all(len(g) for g in m.fp_beam_weld)


def test_continuity_and_doubler_plates_are_meshed():
    _, mc = connection("moment_welded_flange")
    m = F.build_model(mc, fast=True)
    assert len(m.continuity) and not len(m.doubler)
    _, mc = connection("moment_wuf_w")
    if mc.doubler_plate > 0:
        assert len(F.build_model(mc, fast=True).doubler)


def test_end_loads_give_the_face_forces():
    _, mc = connection("moment_welded_flange")
    m = F.build_model(mc, fast=True)
    loads = F.FemLoads("U", V=100e3, M=300e6, P=50e3)
    f = F.end_loads(m, loads)
    # moment at the face = end moment + V·L (the downward end load hogs the face)
    assert f[("rot", 2)] + 100e3 * m.length == pytest.approx(300e6)
    assert f[("ref", 3)] == -100e3 and f[("ref", 1)] == -50e3


def test_rbs_cut_is_a_circular_arc():
    assert F.rbs_cut(0.0, 100, 400, 50) == 0.0
    assert F.rbs_cut(300.0, 100, 400, 50) == pytest.approx(50)
    assert 0 < F.rbs_cut(150.0, 100, 400, 50) < 50


@pytest.mark.ccx
@CCX
def test_ii_b_3_template_solves(tmp_path):
    data, mc = connection("moment_welded_flange")
    combo = epp.combinations(data, UNITS)[0]
    sides = F.solve_combination(mc, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged
    assert len(r.bolt_shear) == mc.web.rows and max(r.bolt_shear) > 0
    ids = {c.id for c in sides[0].checks}
    assert {"moment.fem_web_bolt", "moment.fem_web_plate_weld", "moment.fem_beam_strain",
            "end_plate.fem_flange_strain", "end_plate.fem_continuity_strain"} <= ids
    assert all(c.status.value == "ok" for c in sides[0].checks)
    assert sides[0].vtu.exists()


@pytest.mark.ccx
@CCX
def test_ii_b_2_template_solves(tmp_path):
    """Welded flange plates: the FEM weld forces are those of the hand calculation of
    II.B-2 (flange force M/(d + t_p) over each weld group)."""
    data, mc = connection("moment_welded_flange_plate")
    combo = max(epp.combinations(data, UNITS), key=lambda c: abs(c.M))
    sides = F.solve_combination(mc, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged
    top = mc.top
    Pf = combo.M / (mc.beam.d + top.thickness)
    normal, shear = r.fp_column_weld[0]
    assert normal == pytest.approx(Pf / top.width, rel=0.1)
    along = 2 * top.weld_length + (top.width if top.transverse_weld else 0.0)
    assert math.hypot(*r.fp_beam_weld[0]) == pytest.approx(Pf / along, rel=0.1)
    ids = {c.id for c in sides[0].checks}
    assert {"moment.fem_flange_plate_column_weld", "moment.fem_flange_plate_beam_weld",
            "moment.fem_flange_plate_strain"} <= ids
    assert all(c.status.value == "ok" for c in sides[0].checks)


@pytest.mark.ccx
@CCX
def test_bfp_template_solves(tmp_path):
    data, mc = connection("moment_bfp")
    combo = max(epp.combinations(data, UNITS), key=lambda c: abs(c.M))
    sides = F.solve_combination(mc, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged and len(r.flange_bolt_shear) == 4 * mc.rows
    # the bolts of one plate carry its flange force
    Pf = combo.M / (mc.beam.d + mc.top.thickness)
    assert sum(r.flange_bolt_shear[:2 * mc.rows]) == pytest.approx(Pf, rel=0.15)
    ids = {c.id for c in sides[0].checks}
    assert "moment.fem_flange_bolt" in ids
    assert "moment.fem_flange_plate_column_weld" not in ids  # CJP: the plate itself
    assert all(c.status.value == "ok" for c in sides[0].checks)


@pytest.mark.ccx
@CCX
def test_weak_axis_solves(tmp_path):
    data, mc = weak_axis()
    combo = epp.combinations(data, UNITS)[0]
    sides = F.solve_combination(mc, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged and len(r.fp_column_weld) == 2
    # the plate welds take the flange force in shear along the column flanges
    normal, shear = r.fp_column_weld[0]
    assert shear > 2 * abs(normal)
    assert "moment.fem_flange_plate_column_weld" in {c.id for c in sides[0].checks}


@pytest.mark.ccx
@CCX
def test_weak_axis_bfp_solves(tmp_path):
    data, mc = weak_plates("moment_bfp")
    combo = max(epp.combinations(data, UNITS), key=lambda c: abs(c.M))
    sides = F.solve_combination(mc, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged and len(r.flange_bolt_shear) == 4 * mc.rows
    Pf = combo.M / (mc.beam.d + mc.top.thickness)
    assert sum(r.flange_bolt_shear[:2 * mc.rows]) == pytest.approx(Pf, rel=0.15)
    assert all(c.status.value == "ok" for c in sides[0].checks)


@pytest.mark.ccx
@CCX
def test_wuf_w_drift_test(tmp_path):
    """AISC 341 §E3.6b: WUF-W keeps more than 0.80 M_p at 0.04 rad (coarse mesh)."""
    data, mc = connection("moment_wuf_w")
    push = F.seismic_push(mc, 7900.0, tmp_path, fast=True, settings=Coarse())
    assert push.drift == 0.04 and push.drift_max >= 0.04
    assert push.M_max > push.Mp
    assert push.check().status.value == "ok"


class Coarse:
    size_fine = 30.0
    fast = True


@pytest.mark.ccx
@CCX
def test_moment_rotation_curve_is_rigid(tmp_path):
    data, mc = connection("moment_welded_flange")
    combos = epp.combinations(data, UNITS)
    curve = F.moment_rotation(mc, 30 * 12 * 25.4, combos, tmp_path, fast=True)
    assert curve.converged and len(curve.points) > 5
    assert curve.classification == "FR"
    # the panel zone adds rotation
    assert curve.alternate is not None
    assert curve.stiffness_ratio < curve.alternate.stiffness_ratio
