# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the single-plate shear connection: bolt law, mesh, input deck,
checks from the FEM forces and one solution (AISC Design Example II.A-17A)."""

import copy
import json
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
    assert law[len(law) // 2] == (0.0, 0.0)
    assert [(-f, -d) for f, d in law] == law[::-1]  # symmetric
    # at Δ_max = 0.34 in the bolt is at its strength (1 - e^-3.4)^0.55 = 0.982
    at_max = next(f for f, d in law if d == pytest.approx(sf.DELTA_MAX))
    assert at_max == pytest.approx(0.982 * r, rel=1e-3)
    assert sf.bolt_force(r, 0.34 * INCH) == pytest.approx(at_max)
    assert sf.bolt_force(r, 10 * INCH) == pytest.approx(at_max)  # flat past Δ_max


def test_bolt_law_with_the_hole_clearance():
    r, gap = 100e3, 2.0
    law = sf.bolt_curve(r, gap)
    positive = [(f, d) for f, d in law if d > 0]
    f0, d0 = positive[0]
    assert d0 == pytest.approx(gap) and f0 < 0.05 * r  # almost free inside the hole
    at_max = next(f for f, d in positive if d == pytest.approx(gap + sf.DELTA_MAX))
    assert at_max == pytest.approx(0.982 * r, rel=2e-3)
    assert sf.bolt_force(r, gap / 2, gap) == 0.0
    assert sf.bolt_force(r, -(gap + sf.DELTA_MAX), gap) == pytest.approx(0.982 * r, rel=1e-3)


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
    assert all(len(h) == 27 for h in m.plate_holes + m.web_holes)  # 3 × 3 × 3 nodes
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
    for card in ("*SPRING, ELSET=BOLTX, NONLINEAR", "*SPRING, ELSET=BOLTZ, NONLINEAR",
                 "*NSET, NSET=BRACE", "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
                 "*RIGID BODY, NSET=MID", "*NODE PRINT, NSET=WELD"):
        assert card in text
    assert text.count("*RIGID BODY") == 2 * 4 + 1
    cload = text.split("*CLOAD\n")[1].split("*")[0].strip().splitlines()
    assert sum(float(line.split(",")[2]) for line in cload) == pytest.approx(-V, rel=1e-6)
    # LRFD: the springs reach 0.75 R_ult
    law = text.split("*SPRING, ELSET=BOLTZ, NONLINEAR\n3, 3\n")[1].split("*")[0]
    top = max(float(line.split(",")[0]) for line in law.strip().splitlines())
    assert top == pytest.approx(0.75 * m.r_ult * 1.001, rel=1e-4)


def test_weld_flow_from_the_reactions():
    st = connection()
    m = sf.build_model(st, fast=True)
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
                           "shear_tab.fem_plate_strain", "shear_tab.fem_beam_strain"}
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
