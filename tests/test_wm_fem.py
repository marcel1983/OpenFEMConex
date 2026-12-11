# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the moment connections with CJP-welded flanges (II.B-3, WUF-W,
RBS)."""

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


def test_flange_plates_and_weak_axis_have_no_model_yet():
    for kind in ("moment_welded_flange_plate", "moment_bfp"):
        assert not F.has_fem(connection(kind)[1])
    data = wm.new_connection("MS-1", "moment_welded_flange")
    data["support"] = "web"
    data["column"] = "W14X90"
    data["flange_plates"].update(top_thickness="7/8 in", top_weld_to_column="3/8 in",
                                 bottom_thickness="1 in", bottom_weld_to_column="3/8 in")
    data["column_side"].update(continuity_plate="")
    assert not F.has_fem(epp.build(data, UNITS))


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
def test_moment_rotation_curve_is_rigid(tmp_path):
    data, mc = connection("moment_welded_flange")
    combos = epp.combinations(data, UNITS)
    curve = F.moment_rotation(mc, 30 * 12 * 25.4, combos, tmp_path, fast=True)
    assert curve.converged and len(curve.points) > 5
    assert curve.classification == "FR"
    # the panel zone adds rotation
    assert curve.alternate is not None
    assert curve.stiffness_ratio < curve.alternate.stiffness_ratio
