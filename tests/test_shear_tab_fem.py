# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the single-plate shear connection: bolt law, mesh, input deck,
checks from the FEM forces and one solution (AISC Design Example II.A-17A)."""

import copy
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest
from openconex.core.loads import Method
from openconex.units import UnitSystem

from openfemconex import shear_tab_fem as sf
from openfemconex import shear_tab_project as stp

US = UnitSystem()
INCH = 25.4
KIP = 4448.2216
EXAMPLE = Path(__file__).parents[1] / "examples" / "corte_simple.ocnx"


def connection(**changes):
    data = copy.deepcopy(stp.TEMPLATE)
    for key, value in changes.items():
        data[key].update(value)
    return stp.build(data, US)


def example(index):
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    return data[index]


# -- bolt law -------------------------------------------------------------------------
def test_bolt_law_of_part_7():
    r = 100e3
    law = sf.bolt_curve(r)
    forces = [f for f, _ in law]
    deltas = [d for _, d in law]
    assert forces == sorted(forces) and deltas == sorted(deltas)
    assert law[0] == (0.0, 0.0)
    # at Δ_max = 0.34 in the bolt is at its strength (1 - e^-3.4)^0.55 = 0.982
    assert law[-1][1] == pytest.approx(sf.DELTA_MAX)
    assert law[-1][0] == pytest.approx(0.982 * r, rel=1e-3)
    assert sf.bolt_force(r, 0.34 * INCH) == pytest.approx(law[-1][0])
    assert sf.bolt_force(r, 10 * INCH) == pytest.approx(law[-1][0])  # flat past Δ_max
    # the hole clearance: no force inside it, the law on the deformation past it
    gap = 2.0
    assert sf.bolt_force(r, 0.5 * gap, gap) == 0.0
    assert sf.bolt_deformation(-(gap + 3.0), gap) == pytest.approx(3.0)
    assert sf.bolt_force(r, gap + sf.DELTA_MAX, gap) == pytest.approx(law[-1][0])


def test_bolt_material_follows_the_law():
    """The cube of bolt material sheared by Δ carries the force of the law: elastic
    up to FIRST, then the plastic curve (von Mises in pure shear)."""
    r, b = 100e3, sf.BLOCK
    E, curve = sf.bolt_material(r, b)
    G = E / 2
    assert G * b == pytest.approx(sf.bolt_stiffness(r))  # F = G (Δ/b) b²
    assert curve[0][1] == 0.0
    assert [s for s, _ in curve] == sorted(s for s, _ in curve)
    assert [e for _, e in curve] == sorted(e for _, e in curve)
    for (force, delta), (sigma, eps) in zip(sf.bolt_curve(r)[1:], curve):
        tau = sigma / math.sqrt(3)
        assert tau * b * b == pytest.approx(force)
        assert (tau / G + math.sqrt(3) * eps) * b == pytest.approx(delta)


def test_design_strength_and_clearance():
    assert sf.design_strength(100.0, Method.LRFD) == pytest.approx(75.0)
    assert sf.design_strength(100.0, Method.ASD) == pytest.approx(50.0)
    # 3/4 in bolts: short slot 13/16 × 1 in in the plate, standard 13/16 in in the web
    assert sf.hole_clearance(connection()) == pytest.approx(5 / 32 * INCH)
    std = connection(bolts={"hole": "STD"})
    assert sf.hole_clearance(std) == pytest.approx(1 / 16 * INCH)


# -- mesh and deck --------------------------------------------------------------------
def test_mesh_of_the_example():
    st = connection()
    m = sf.build_model(st, fast=True)
    n = len(m.nodes)
    assert len(m.plate_holes) == len(m.web_holes) == 4
    # the edge of the hole and the steel under the head, in three layers of nodes
    assert all(len(h) >= 24 for h in m.plate_holes + m.web_holes)
    assert np.allclose(m.nodes[m.weld_nodes - 1, 0], 0.0)
    assert m.plate_length == pytest.approx(11.5 * INCH)
    # the beam to midspan (30 ft span)
    assert m.nodes[m.mid_nodes - 1, 0] == pytest.approx(15 * 12 * INCH, abs=1e-3)
    assert m.plate.max() <= n and m.beam.max() <= n
    # the plate and the beam share no node: the bolts connect them
    assert not set(m.plate.ravel()) & set(m.beam.ravel())
    # 3/4 in A325-N: shear 0.457 in² × 54 ksi = 24.4 kips; bearing on the 1/4 in plate
    # 2.4 × 0.75 × 0.25 × 65 = 29.3 kips; on the 0.38 in web 2.4 × 0.75 × 0.38 × 65
    assert m.r_ult / KIP == pytest.approx(min(0.4418 * 54, 2.4 * 0.75 * 0.25 * 65), rel=0.02)
    assert m.gap == pytest.approx(5 / 32 * INCH)


def test_mesh_with_a_cope():
    st = stp.build(example(1), US)
    m = sf.build_model(st, fast=True)
    c = st.cope
    centres = m.nodes[m.beam - 1].mean(axis=1)
    coped = (centres[:, 0] < st.setback + c.length) & (centres[:, 2] > -c.top)
    assert not coped.any()


def test_input_deck(tmp_path):
    st = connection()
    m = sf.build_model(st, fast=True)
    V = 49.6 * KIP
    path = sf.write_inp(tmp_path / "a.inp", m, sf.FemLoads("LRFD-2", V))
    text = path.read_text()
    for card in ("*SOLID SECTION, ELSET=BOLTS, MATERIAL=BOLTLAW", "*GAP, ELSET=GAPPOS",
                 "*GAP, ELSET=GAPNEG", "*NSET, NSET=BRACE",
                 "*CONTROLS, PARAMETERS=TIME INCREMENTATION", "*RIGID BODY, NSET=MID",
                 "*NODE PRINT, NSET=WELD"):
        assert card in text
    assert text.count("*RIGID BODY") == 4 + 1  # shanks; midspan
    assert text.count("*STEP") == 1
    cload = text.split("*CLOAD\n")[1].split("*")[0].strip().splitlines()
    assert sum(float(line.split(",")[2]) for line in cload) == pytest.approx(-V, rel=1e-6)
    # LRFD: the bolts reach 0.75 R_ult
    assert bolt_strength(text) == pytest.approx(0.75 * m.r_ult * 0.982, rel=1e-3)
    gap = text.split("*GAP, ELSET=GAPPOS\n")[1].splitlines()[0]
    assert float(gap.split(",")[0]) == pytest.approx(m.gap)


def bolt_strength(text):
    """Largest force of one bolt from the plastic curve of the bolt material."""
    block = text.split("*MATERIAL, NAME=BOLTLAW")[1].split("*PLASTIC\n")[1].split("*")[0]
    sigma = max(float(line.split(",")[0]) for line in block.strip().splitlines())
    return sigma / math.sqrt(3) * sf.BLOCK ** 2


def test_weld_flow_from_the_reactions():
    st = connection()
    m = sf.build_model(st)  # with the fast mesh a stretch may take four rows of nodes, not three
    ids = m.weld_nodes
    # a uniform shear of 100 N/mm along the weld
    each = 100.0 * m.plate_length / len(ids)
    rf = {int(i): (0.0, 0.0, each) for i in ids}
    fn, fv = sf._weld_flow(rf, m)
    assert fn == pytest.approx(0.0) and fv == pytest.approx(100.0, rel=0.25)


def test_checks_from_the_fem_forces():
    st = connection()
    m = sf.build_model(st, fast=True)
    res = sf.FemResult(True, 1.0, [50e3] * 4, [1.0, 2.0, 1.5, 1.0], 220e3, 0.0, 17e6, 1500.0,
                       600.0, 0.028, 0.003, 0.001)
    checks = {c.id: c for c in sf.fem_checks(st, res, m, combo="LRFD-2")}
    assert set(checks) == {"shear_tab.fem_bolt", "shear_tab.fem_weld",
                           "shear_tab.fem_plate_strain", "shear_tab.fem_beam_strain",
                           "shear_tab.fem_support_strain"}
    bolt = checks["shear_tab.fem_bolt"]
    assert bolt.demand == pytest.approx(2.0) and bolt.capacity == pytest.approx(sf.DELTA_MAX)
    assert bolt.status.value == "ok"
    assert checks["shear_tab.fem_weld"].demand > 0
    stopped = sf.FemResult(False, 0.6, [0.0] * 4, [0.0] * 4, 0, 0, 0, 0, 0, 0, 0, 0)
    ids = [c.id for c in sf.fem_checks(st, stopped, m)]
    assert "shear_tab.fem_converged" in ids


# -- solution -------------------------------------------------------------------------
@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_example(tmp_path):
    data = example(0)
    st = stp.build(data, US)
    combo = max(stp.combinations(data, US), key=lambda c: c.V)
    assert combo.V / KIP == pytest.approx(49.6, rel=1e-3)
    sides = sf.solve_combination(st, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged and r.fraction == pytest.approx(1.0)
    assert r.V == pytest.approx(combo.V, rel=1e-3)  # the reaction at the weld
    # the connection takes a small moment: the eccentricity is a few inches, between the
    # a/2 = 1.5 in of Table 10-9 and a fixed end
    e = abs(r.M) / r.V / INCH
    assert 0.5 < e < 6.0
    # the bolts share the shear and stay well below their rupture deformation
    assert max(r.bolt_deformations) < 0.5 * sf.DELTA_MAX
    assert sum(r.bolt_forces) == pytest.approx(r.V, rel=0.3)
    assert 0.015 < r.rotation < 0.04  # a simply supported beam: R L²/(12 EI) ≈ 0.02
    assert all(c.status.value == "ok" for c in sides[0].checks)
    assert sides[0].vtu.exists()


# -- moment-rotation curve ------------------------------------------------------------
def synthetic_curve(required=0.03):
    thetas = [0.0, 0.01, 0.02, 0.03, 0.04, 0.05]
    moments = [0.0, 10e6, 18e6, 22e6, 24e6, 25e6]
    return sf.ShearTabCurve(
        points=list(zip(thetas, moments)), shears=[0, 100e3, 200e3, 220e3, 220e3, 220e3],
        bolt_deformations=[0, 1.0, 3.0, 6.0, 9.0, 12.0],
        flange_closing=[0, 2.0, 4.0, 6.0, 8.0, 14.0], flange_gap=12.7, V=220e3, Vs=150e3,
        span=9144.0, EI=200e3 * 2.743e8, required=required, converged=True)


def test_curve_events_and_stiffness():
    c = synthetic_curve()
    # Δ_max = 8.636 mm between 0.03 (6.0) and 0.04 (9.0)
    assert c.theta_bolt == pytest.approx(0.03 + 0.01 * (sf.DELTA_MAX - 6) / 3)
    assert c.theta_contact == pytest.approx(0.04 + 0.01 * (12.7 - 8) / 6)
    assert c.theta_available == c.theta_bolt and c.limit == "rotura del primer perno"
    # service reaction 150 kN between 100 and 200 kN: θ_s = 0.015, M_s = 14e6
    assert c.theta_s == pytest.approx(0.015) and c.Ms == pytest.approx(14e6)
    assert c.stiffness_ratio == pytest.approx(14e6 / 0.015 * 9144 / (200e3 * 2.743e8))
    assert c.classification == "simple"
    checks = {x.id: x for x in sf.curve_checks(c)}
    assert checks["shear_tab.rotation_capacity"].status.value == "ok"
    assert checks["shear_tab.simple_stiffness"].status.value == "ok"
    short = synthetic_curve(required=0.05)
    assert sf.curve_checks(short)[0].status.value == "ng"


def test_curve_figure(tmp_path):
    path = sf.curve_figure(synthetic_curve(), tmp_path / "c.png")
    assert path.exists() and path.stat().st_size > 10000


def test_curve_deck(tmp_path):
    st = connection()
    m = sf.build_model(st, fast=True)
    text = sf.write_inp(tmp_path / "c.inp", m, sf.FemLoads(sf.CURVE, 200e3),
                        rotation=0.06).read_text()
    assert text.count("*STEP") == 1
    assert "*SOLID SECTION, ELSET=BEAMFAR, MATERIAL=BEAMELASTIC" in text
    assert "*NSET, NSET=FLANGE" in text
    assert bolt_strength(text) == pytest.approx(m.r_ult * 0.982, rel=1e-3)  # nominal
    # the load first, then the turn of the midspan with the load held
    assert f"*AMPLITUDE, NAME=TURN\n0, 0, {sf.LOADED}, 0, 1, 1" in text
    assert "*CLOAD, AMPLITUDE=LOAD" in text
    turn = text.split("*BOUNDARY, AMPLITUDE=TURN\n")[1].splitlines()[0]
    assert turn.endswith("6.000000e-02")
    assert m.flange_gap == pytest.approx(0.5 * INCH, abs=1e-3)  # the setback


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_curve_of_the_example(tmp_path):
    data = example(0)
    st = stp.build(data, US)
    combos = stp.combinations(data, US)
    required = stp.rotation_demand(st, max(c.V for c in combos)).required
    curve = sf.moment_rotation(st, combos, tmp_path, required=required, fast=True)
    assert len(curve.points) > 10
    assert curve.theta_max > required
    assert curve.classification == "simple"
    assert curve.converged
    # the bolts take up the hole clearance and bear: the bottom flange reaches the
    # support (1/2 in setback) before a bolt breaks
    assert curve.limit == "el ala inferior toca el apoyo"
    assert 0.04 < curve.theta_available < 0.07
    assert curve.theta_available >= required
    assert max(curve.bolt_deformations) < sf.DELTA_MAX
    assert curve.vtu.exists()
