# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the shear end plate (shear_face_fem)."""

import math
import shutil

import numpy as np
import pytest
from openconex.units import UnitSystem

from openfemconex import shear_face_fem as ff
from openfemconex import shear_tab_fem as sf
from openfemconex import shear_tab_project as stp
from openfemconex import verdict
from openfemconex.results import read_dat

US = UnitSystem()
INCH = 25.4
KIP = 4448.2216


def end_plate():
    data = stp.new_connection(configuration="end_plate")
    return data, stp.build(data, US)


def double_angle():
    data = stp.new_connection(configuration="double_angle")
    return data, stp.build(data, US)


def test_end_plate_and_double_angle_have_a_calculix_model():
    assert "end_plate" not in stp.NO_FEM and "double_angle" not in stp.NO_FEM


def test_mesh_of_the_end_plate():
    _, st = end_plate()
    m = sf.build_model(st, fast=True)
    assert isinstance(m, ff.FaceModel)
    tp = st.plate.thickness
    # the face of the plate on the support, its tributary areas add up to the plate
    assert np.allclose(m.nodes[m.face_nodes - 1, 0], 0.0)
    assert m.face_areas.sum() == pytest.approx(st.width * st.plate.length, rel=1e-6)
    # six bolts (two lines of three), each a 3 × 3 patch through the three node layers
    assert len(m.bolt_yz) == 6 and all(len(h) == 27 for h in m.plate_holes)
    assert sorted({round(y / INCH, 3) for y, _ in m.bolt_yz}) == [-2.75, 2.75]
    # the web is welded to the plate: the beam shares the nodes of the plate face
    shared = set(m.plate.ravel()) & set(m.beam.ravel())
    assert shared
    c = m.nodes[np.array(sorted(shared)) - 1]
    assert np.allclose(c[:, 0], tp) and np.all(np.abs(c[:, 1]) <= st.beam.tw / 2 + 1e-3)
    # the cells use only the mesh nodes; the grounds and bolts come after them
    assert max(m.plate.max(), m.beam.max(), m.support.max()) <= m.mesh_nodes
    # one rotation node per bolt for its patch of the support, after the bolts
    assert len(m.nodes) == m.mesh_nodes + len(m.face_nodes) + ff.BOLT_NODES * 6 + 6
    # bolt strength: shear 0.442 in² × 54 ksi; bearing on the 1/4 in plate (65 ksi)
    # 2.4 × 0.75 × 0.25 × 65 = 29.3 kips; on the girder web 0.40 in
    assert m.r_ult / KIP == pytest.approx(0.4418 * 54, rel=0.02)
    assert m.flange_gap == pytest.approx(tp, abs=1e-3)


def test_end_plate_deck(tmp_path):
    _, st = end_plate()
    m = sf.build_model(st, fast=True)
    V = 60 * KIP
    text = sf.write_inp(tmp_path / "a.inp", m, sf.FemLoads("LRFD-2", V)).read_text()
    assert "*GAP, ELSET=CONTACT1" in text and "*SPRING, ELSET=TENSION" in text
    # hole, cube and support patch of each bolt; midspan
    assert text.count("*RIGID BODY") == 3 * 6 + 1
    assert "*SOLID SECTION, ELSET=SUPPORT, MATERIAL=SUPPORTSTEEL" in text
    assert "CUBEROT, 1, 3" not in text  # the cubes turn with the support
    assert text.count("*STEP") == 1
    # the beam stays elastic past the plate, also in a combination
    assert "*SOLID SECTION, ELSET=BEAMFAR, MATERIAL=BEAMELASTIC" in text
    cload = text.split("*CLOAD\n")[1].split("*")[0].strip().splitlines()
    assert sum(float(line.split(",")[2]) for line in cload) == pytest.approx(-V, rel=1e-6)
    gap = text.split("*GAP, ELSET=CONTACT1\n")[1].splitlines()[0].split(",")
    assert float(gap[1]) == -1  # closes when the plate moves towards the support
    assert float(gap[6]) == pytest.approx(float(gap[5]) * ff.SMOOTH)
    tension = text.split("*SPRING, ELSET=TENSION\n1, 1\n")[1].splitlines()[0]
    assert float(tension) == pytest.approx(m.tension_stiffness)


def moment_error(m, path, r) -> float:
    """Moment at the support face against that of the equilibrium of the beam (its load and
    the reaction at midspan), over V times the thickness of the plate."""
    text = path.read_text()
    load = text.split("*CLOAD\n")[1].split("*")[0].strip().splitlines()
    about_y = sum(-m.nodes[int(n) - 1, 0] * float(f) for n, dof, f in
                  (line.split(",") for line in load) if int(dof) == 3)
    (reaction,) = read_dat(path.with_suffix(".dat"))["forces/MIDROT"].values()
    return (r.M - about_y - reaction[1]) / (r.V * m.thickness)


@pytest.mark.parametrize("rigid", [False, True])
@pytest.mark.parametrize("configuration", ["end_plate", "double_angle", "seated",
                                           "bolted_stiffened_seat"])
def test_bolts_pass_their_shear_at_the_faying_surface(tmp_path, configuration, rigid):
    """An *EQUATION or a spring between nodes at different x passes the shear without its
    couple: every node that joins a hole, its cube and the support is at x = 0."""
    data = stp.new_connection(configuration=configuration)
    data["rigid_support"] = rigid
    m = sf.build_model(stp.build(data, US), fast=True)
    assert m.real_support is not rigid
    text = sf.write_inp(tmp_path / "a.inp", m, sf.FemLoads("a", 100e3)).read_text()
    for k in range(len(m.bolt_yz)):
        ids = m.bolt_ids(k)
        y, z = m.bolt_yz[k]
        assert np.allclose(m.nodes[np.array(ids[:5]) - 1], (0.0, y, -z))
        assert f"2\n{ids[3]}, 2, 1.0, {ids[0]}, 2, -1.0\n" in text


def test_moment_at_a_rigid_face_leaves_out_the_cubes():
    data, _ = end_plate()
    data["rigid_support"] = True
    m = sf.build_model(stp.build(data, US), fast=True)
    # the shear of a bolt and the couple that holds its cube from turning
    low, *_, high = sorted(m.bolt_ids(0)[5:9], key=lambda i: m.nodes[i - 1, 2])
    rf = {low: (50.0, 0.0, 30.0), high: (-50.0, 0.0, 70.0)}
    assert ff.connection_forces(rf, m) == pytest.approx((100.0, 0.0, 0.0))


def test_bolt_results_from_the_ground_reactions():
    _, st = end_plate()
    m = sf.build_model(st, fast=True)
    ids = [m.bolt_ids(k) for k in range(6)]
    # the cube slides against the patch of the support, which moves too
    u = {i[3]: (0.0, 3.0, 4.0) for i in ids} | {i[2]: (0.0, 1.0, 1.0) for i in ids}
    assert ff.bolt_shears(u, m) == pytest.approx([math.hypot(2.0, 3.0)] * 6)
    # tension from the stretch of the bolt between the plate and the support
    k = m.tension_stiffness
    u = {i[0]: (0.1 * n, 0.0, 0.0) for n, i in enumerate(ids)} | {
        i[2]: (0.02, 0.0, 0.0) for i in ids}
    u[ids[0][0]] = (-0.05, 0.0, 0.0)  # compression: no tension
    assert ff.bolt_tensions(u, m) == pytest.approx(
        [0.0] + [k * (0.1 * n - 0.02) for n in range(1, 6)])


def test_tension_event_of_the_curve():
    curve = sf.ShearTabCurve(
        points=[(0.0, 0.0), (0.01, 5e6), (0.02, 8e6), (0.03, 10e6)],
        shears=[0, 200e3, 200e3, 200e3], bolt_deformations=[0, 1, 2, 3],
        flange_closing=[0, 1, 2, 3], flange_gap=6.35, V=200e3, Vs=150e3, span=9144.0,
        EI=200e3 * 3.33e8, required=0.03, converged=True, bolt_tensions=[0, 50e3, 150e3,
                                                                          250e3],
        tension_limit=200e3)
    assert curve.theta_tension == pytest.approx(0.025)
    assert curve.theta_available == pytest.approx(0.025)
    assert curve.limit == "rotura por tracción del primer perno"
    checks = {c.id: c for c in sf.curve_checks(curve)}
    assert checks["shear_tab.rotation_capacity"].status.value == "ng"


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_end_plate(tmp_path):
    data, st = end_plate()
    combo = max(stp.combinations(data, US), key=lambda c: c.V)
    sides = sf.solve_combination(st, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged and r.fraction == pytest.approx(1.0)
    assert r.V == pytest.approx(combo.V, rel=1e-3)  # the reaction at the support
    assert abs(moment_error(sides[0].model, sides[0].vtu.with_suffix(".inp"), r)) < 0.15
    assert max(r.bolt_deformations) < 0.5 * sf.DELTA_MAX
    # the top bolts take the prying of the plate, the bottom ones press
    assert r.bolt_tensions[0] > r.bolt_tensions[2]
    ids = {c.id for c in sides[0].checks}
    assert {"shear_tab.fem_bolt", "shear_tab.fem_bolt_tension"} <= ids
    assert sides[0].vtu.exists()


# -- double angle ---------------------------------------------------------------------
def test_mesh_of_the_double_angle():
    _, st = double_angle()  # II.A-1A: 2L5x3-1/2x5/16, short leg on the support, 8 rows
    m = sf.build_model(st, fast=True)
    assert isinstance(m, ff.FaceModel)
    t = st.plate.thickness
    # both support legs rest on the support face
    assert np.allclose(m.nodes[m.face_nodes - 1, 0], 0.0)
    assert m.face_areas.sum() == pytest.approx(2 * st.legs[1] * st.plate.length, rel=1e-6)
    assert set(np.sign(m.nodes[m.face_nodes - 1, 1])) == {-1.0, 1.0}
    # 16 bolts to the support, 8 through the web: their holes in both angles
    assert len(m.bolt_yz) == 16 and len(m.bolt_xz) == 8
    assert all(len(h) == 27 for h in m.plate_holes + m.web_holes)
    assert all(len(h) == 54 for h in m.leg_holes)
    for holes in m.leg_holes:
        y = m.nodes[holes - 1, 1]
        assert (y > 0).any() and (y < 0).any()
        assert np.all(np.abs(y) - st.beam.tw / 2 <= t + 1e-3)
    # angles and beam are bolted, not welded
    assert not set(m.plate.ravel()) & set(m.beam.ravel())
    assert len(m.nodes) == (m.mesh_nodes + len(m.face_nodes) + ff.BOLT_NODES * 16
                            + ff.WEB_NODES * 8 + 16)
    # 3/4 in A325-N: single shear 23.9 kips to the support, double shear 47.7 kips in
    # the web (bearing on two 5/16 in angles 2 × 2.4 × 0.75 × 0.3125 × 65 = 73 kips)
    assert m.r_ult / KIP == pytest.approx(0.4418 * 54, rel=0.02)
    assert m.web_r_ult / KIP == pytest.approx(2 * 0.4418 * 54, rel=0.02)
    assert m.gap == pytest.approx(1 / 16 * INCH)  # standard holes: 1/32 in each
    assert m.flange_gap == pytest.approx(st.setback, abs=1e-3)


def test_double_angle_deck(tmp_path):
    _, st = double_angle()
    m = sf.build_model(st, fast=True)
    text = sf.write_inp(tmp_path / "a.inp", m, sf.FemLoads("LRFD", 226 * KIP)).read_text()
    for card in ("*SOLID SECTION, ELSET=WEBBOLTS, MATERIAL=WEBLAW", "*GAP, ELSET=GAPPOS",
                 "*SPRING, ELSET=CLAMP", "*SPRING, ELSET=TENSION", "*GAP, ELSET=CONTACT1"):
        assert card in text
    # support bolts: hole and cube; web bolts: angles, web and the cube past the gap
    assert text.count("*RIGID BODY") == 3 * 16 + 3 * 8 + 1
    ids = m.web_bolt_ids(0)
    assert f"*RIGID BODY, NSET=WA1, REF NODE={ids[0]}, ROT NODE={ids[1]}" in text


def test_tension_decides_for_the_double_angle():
    _, st = double_angle()
    m = sf.build_model(st, fast=True)
    n = len(m.bolt_yz) + len(m.bolt_xz)
    res = ff.FaceResult(True, 1.0, [60e3] * n, [3.0] * n, 1000e3, 0.0, 90e6, 0.0, 0.0,
                        0.005, 0.01, 0.0, bolt_tensions=[200e3] + [0.0] * 15)
    checks = {c.id: c for c in sf.fem_checks(st, res, m, combo="LRFD")}
    assert {"shear_tab.fem_bolt", "shear_tab.fem_bolt_support"} <= set(checks)
    # FEM and analytic decide together: the tension of the support bolts is no longer
    # informative (openfemconex.verdict)
    tension = checks["shear_tab.fem_bolt_tension"]
    assert tension.applicable and tension.status.value == "ng"
    assert not verdict.passes(checks.values())


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_double_angle(tmp_path):
    data, st = double_angle()
    combo = max(stp.combinations(data, US), key=lambda c: c.V)
    sides = sf.solve_combination(st, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged and r.V == pytest.approx(combo.V, rel=1e-3)
    assert abs(moment_error(sides[0].model, sides[0].vtu.with_suffix(".inp"), r)) < 0.15
    ns = len(st.support_bolt_points())
    # the support bolts share the reaction (single shear), the web bolts too (double)
    assert sum(r.bolt_forces[:ns]) == pytest.approx(r.V, rel=0.15)
    assert sum(r.bolt_forces[ns:]) == pytest.approx(r.V, rel=0.15)
    assert max(r.bolt_deformations) < 0.5 * sf.DELTA_MAX
    # the support bolts in tension decide too (openfemconex.verdict): the prying of the legs
    # puts the top bolt (≈ 17 kips with its shear) past J3.7, ≈ 1.25; everything else passes
    checks = {c.id: c for c in sides[0].checks}
    assert checks.pop("shear_tab.fem_bolt_tension").ratio == pytest.approx(1.25, abs=0.08)
    assert all(c.status.value != "ng" for c in checks.values())
