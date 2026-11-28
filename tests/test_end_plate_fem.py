# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the moment end plate: mapping, mesh, input deck and one solution."""

import copy
import dataclasses
import math
import shutil

import pytest
from openconex.units import UnitSystem

from openfemconex import end_plate_fem as epf
from openfemconex import end_plate_project as epp
from openfemconex.inp import anchor_stiffness, rod_force, write_inp
from openfemconex.mesh import build_mesh
from openfemconex.model import Loads, MeshSettings

US = UnitSystem()


def connection(**end_plate):
    data = copy.deepcopy(epp.TEMPLATE)
    data["end_plate"].update(end_plate)
    return epp.build(data, US)


def test_model_of_the_4e_example():
    mc = connection()
    m = epf.fem_model(mc)
    m.validate()
    ep, beam, col = mc.end_plate, mc.beam, mc.column
    assert m.tp == ep.thickness and m.B == ep.width
    assert len(m.anchors) == 8  # two rows outside and two inside, two bolts each
    assert m.concrete.H == col.tf and m.concrete.B == col.bf
    assert m.flange is not None and m.flange.tw == col.tw and m.flange.d == col.d
    assert m.concrete.N >= m.N + 2 * col.d - 1e-6  # a column depth beyond the plate
    # continuity plates at both beam flanges, as wide as the flange outstand
    assert sorted(round(x) for x, _, _ in m.flange.stiffeners) == [
        round(-(beam.d - beam.tf) / 2), round((beam.d - beam.tf) / 2)]
    assert all(w == pytest.approx((col.bf - col.tw) / 2) for _, _, w in m.flange.stiffeners)
    assert m.flange.doubler is None
    assert m.flange.pretension == 0.0  # snug tight for the checks
    assert epf.fem_model(mc, pretension=True).flange.pretension == pytest.approx(
        102 * 4448.2216, rel=1e-3)  # Table J3.1, 1 1/4 in A490: 102 kips
    assert m.column_steel.Fy > 5 * 345  # the beam stub stays elastic
    assert m.anchor.welded_washers  # the bolts take the shear in bearing


def test_doubler_plate():
    data = copy.deepcopy(epp.TEMPLATE)
    data["column_side"]["doubler_plate"] = "1/2 in"
    mc = epp.build(data, US)
    m = epf.fem_model(mc)
    td, x0, x1 = m.flange.doubler
    assert td == pytest.approx(12.7)
    # between the continuity plates
    xs = sorted(x for x, _, _ in m.flange.stiffeners)
    assert (x0, x1) == pytest.approx(tuple(xs))
    mesh = build_mesh(m, MeshSettings(fast=True))
    assert len(mesh.column_regions["doubler"]) > 0


def test_unsymmetric_and_stiffened_layouts():
    flush = epf.fem_model(connection(layout="flush_2", pext="0 in"))
    flush.validate()
    assert len(flush.anchors) == 4
    es = epf.fem_model(connection(layout="extended_4_stiffened", stiffener_thickness="1/2 in"))
    es.validate()
    assert len(es.stiffeners) == 2
    s = es.stiffeners[0]
    assert s.height == pytest.approx(s.length / math.tan(math.radians(30)))


def test_mesh_and_deck(tmp_path):
    mc = connection()
    m = epf.fem_model(mc, pretension=True)
    mesh = build_mesh(m, MeshSettings(fast=True))
    assert len(mesh.flange_held_nodes) > 0
    assert len(mesh.far_washer_nodes) == len(m.anchors)
    # the column is held at its ends, and has a web, a far flange and the plates
    xyz = mesh.nodes[mesh.flange_held_nodes - 1]
    assert abs(abs(xyz[:, 0]) - m.concrete.N / 2).max() < 1e-6
    assert set(mesh.column_regions) == {"flange", "web", "continuity"}
    col = mesh.nodes[mesh.parts["CONCRETE"] - 1]
    assert col[..., 2].min() == pytest.approx(-m.flange.d)
    path = tmp_path / "ep.inp"
    write_inp(path, m, mesh, epf.fem_loads("U", 100e3, 300e6))
    text = path.read_text()
    assert "FLANGEHELD, 1, 3" in text and "CONCBOT, 1, 3" not in text
    ks = anchor_stiffness(m)
    assert ks.length == pytest.approx(m.tp + m.concrete.H)
    # the pretension: a pair of forces in a first step, then the tension-only spring
    T0 = m.flange.pretension
    assert text.count("*STEP") == 2
    assert rod_force(m, ks, 0.0) == pytest.approx(T0)
    assert rod_force(m, ks, -0.1) == pytest.approx(T0, rel=0.01)
    assert rod_force(m, ks, 0.1) == pytest.approx(T0 + 0.1 * ks.axial)


def test_loads_axes():
    loads = epf.fem_loads("U", V=10.0, M=20.0, P=5.0)
    assert loads == Loads(P=5.0, Vx=-10.0, My=-20.0, name="U")


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_4e_service_moment(tmp_path):
    """A moment well below the strength: the plate stays elastic and the bolt forces
    are those of the flange couple, with some prying, on the tension side."""
    mc = connection()
    combo = epp.Combination("S", V=60e3, M=250e6)
    sides = epf.solve_combination(mc, combo, tmp_path, fast=True, reuse=False)
    assert len(sides) == 1
    res = sides[0].results
    assert res.converged
    beam = mc.beam
    couple = combo.M / (beam.d - beam.tf)
    top = sum(a.tension for a in res.anchors if a.x > 0)
    assert 0.8 * couple < top < 1.6 * couple
    assert res.plate_peeq_element < 1e-3
    ids = {c.id for c in sides[0].checks}
    assert {"end_plate.fem_bolt_tension", "end_plate.fem_plate_strain",
            "end_plate.fem_flange_strain", "end_plate.fem_weld_web"} <= ids
    assert all(c.status.value != "ng" for c in sides[0].checks)
    done = dataclasses.replace(combo, V=0.0, M=0.0)
    assert epf.solve_combination(mc, done, tmp_path) == []


def test_curve_stiffness_and_classification():
    from openconex.core.loads import Method

    EI, L = 2e14, 9000.0
    # bilinear: 1e11 N·mm/rad up to 500 kN·m, then softer
    pts = [(0.0, 0.0), (0.002, 2e8), (0.005, 5e8), (0.015, 6e8), (0.03, 6.5e8)]
    mr = epf.MomentRotation(points=pts, target=7e8, converged=False, span=L, EI=EI,
                            Ms=3e8, pretension=0.0)
    assert mr.rotation_at(3e8) == pytest.approx(0.003)
    assert mr.Ks == pytest.approx(1e11)
    assert mr.stiffness_ratio == pytest.approx(1e11 * L / EI)  # 4.5
    assert mr.classification == "PR"
    assert mr.moment_at(0.02) == pytest.approx(6e8 + 0.5e8 / 3)
    assert mr.M_ref == mr.moment_at(0.02)
    assert mr.M_max == 6.5e8 and mr.theta_max == 0.03
    assert mr.alternate is None and mr.panel_zone
    soft = [(2 * t, m) for t, m in pts]
    mr2 = dataclasses.replace(mr, other=soft)
    assert mr2.alternate.Ks == pytest.approx(0.5e11) and not mr2.alternate.panel_zone
    assert epf.MomentRotation(pts, 7e8, True, 2e5, EI, 3e8, 0.0).classification == "FR"
    assert epf.MomentRotation(pts, 7e8, True, 1000.0, EI, 3e8, 0.0).classification == "simple"
    combos = [epp.Combination("a", Method.LRFD, M=300e6), epp.Combination("b", Method.LRFD,
                                                                          M=-450e6)]
    assert epf.service_moment(combos) == pytest.approx(300e6)
    combos.append(epp.Combination("c", Method.ASD, M=280e6))
    assert epf.service_moment(combos) == pytest.approx(280e6)


def test_curve_figure_and_report(tmp_path):
    pts = [(0.0, 0.0), (0.002, 2e8), (0.005, 5e8), (0.015, 6e8)]
    mr = epf.MomentRotation(pts, 7e8, True, 9000.0, 2e14, 3e8, 4e5)
    png = epf.curve_figure(mr, tmp_path / "c.png")
    assert png.stat().st_size > 10_000
    data = copy.deepcopy(epp.TEMPLATE)
    results = epp.run(data, US)
    html = epp.report_html(data, results, US, {})
    assert "Curva momento-rotación" in html and "use Análisis › Resolver" in html
    results.curve = dataclasses.replace(mr, other=[(2 * t, m) for t, m in pts])
    html = epp.report_html(data, results, US, {}, fem_figures={"curva": "c.png"})
    assert "c.png" in html and "parcialmente restringida (PR)" in html
    assert "solo la conexión (comparación)" in html


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_moment_rotation_4e(tmp_path):
    """The 4E example: a rising curve with pretensioned bolts, stiff at service."""
    mc = connection()
    combos = [epp.Combination("S", M=300e6)]
    mr = epf.moment_rotation(mc, 9144.0, combos, tmp_path, fast=True, reuse=False)
    assert len(mr.points) >= 5
    moments = [m for _, m in mr.points]
    assert moments == sorted(moments)
    assert all(t >= -1e-6 for t, _ in mr.points)
    assert mr.pretension > 0 and mr.Ks > 0
    assert mr.classification in ("FR", "PR")
    # without the panel zone the connection is stiffer
    alt = mr.alternate
    assert alt is not None and not alt.panel_zone
    assert alt.Ks >= mr.Ks


def test_column_that_ends_at_the_joint():
    """A column that ends at the joint: §J10 reductions by distance, the flange with
    the free edge, and the FEM column cut at its top and held only at the bottom."""
    def run(distance, plates="5/8 in"):
        data = copy.deepcopy(epp.TEMPLATE)
        data["column_side"].update(column_end="top", column_end_distance=distance,
                                   continuity_plate=plates)
        mc = epp.build(data, US)
        checks = {r.id: r for r in epp.run(data, US).combos[0].checks}
        return mc, checks

    continuous = copy.deepcopy(epp.TEMPLATE)
    continuous["column_side"]["continuity_plate"] = ""
    base = {r.id: r for r in epp.run(continuous, US).combos[0].checks}
    mc, flush = run("0 in", plates="")
    assert mc.column_near_end and epp.column_top(mc) == 0.0
    assert "end_plate.column_flange_end" in flush
    a, e = epp.end_distances(mc)
    assert 0 < e < a < mc.column.d / 2
    # between d/2 and d only web local yielding is reduced
    mid, mid_checks = run("6 in", plates="")
    a, _ = epp.end_distances(mid)
    assert mid.column_near_end and mid.column.d / 2 <= a <= mid.column.d
    assert (mid_checks["moment.column_web_crippling"].capacity
            > flush["moment.column_web_crippling"].capacity)
    far, far_checks = run("20 in", plates="")
    assert not far.column_near_end and "end_plate.column_flange_end" not in far_checks
    assert (far_checks["moment.column_web_local_yielding"].capacity
            > mid_checks["moment.column_web_local_yielding"].capacity)
    assert base["moment.column_flange_bending"].demand == pytest.approx(
        far_checks["moment.column_flange_bending"].demand)
    # the FEM column: cut 2 in above the plate, held at the bottom only
    m = epf.fem_model(run("2 in")[0])
    m.validate()
    assert m.flange.top == pytest.approx(m.N / 2 + 50.8)
    mesh = build_mesh(m, MeshSettings(fast=True))
    held = mesh.nodes[mesh.flange_held_nodes - 1, 0]
    assert held.max() == pytest.approx(-m.concrete.N / 2)
    assert mesh.nodes[mesh.parts["CONCRETE"] - 1, ..., 0].max() == pytest.approx(m.flange.top)
