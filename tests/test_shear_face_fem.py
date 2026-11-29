# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the shear end plate (shear_face_fem)."""

import shutil

import numpy as np
import pytest
from openconex.units import UnitSystem

from openfemconex import shear_face_fem as ff
from openfemconex import shear_tab_fem as sf
from openfemconex import shear_tab_project as stp

US = UnitSystem()
INCH = 25.4
KIP = 4448.2216


def end_plate():
    data = stp.new_connection(configuration="end_plate")
    return data, stp.build(data, US)


def test_end_plate_has_a_calculix_model():
    assert "end_plate" not in stp.NO_FEM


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
    assert max(m.plate.max(), m.beam.max()) <= m.mesh_nodes
    assert len(m.nodes) == m.mesh_nodes + len(m.face_nodes) + ff.BOLT_NODES * 6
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
    assert text.count("*RIGID BODY") == 2 * 6 + 1  # hole and cube of each bolt; midspan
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


def test_bolt_results_from_the_ground_reactions():
    _, st = end_plate()
    m = sf.build_model(st, fast=True)
    ids = [m.bolt_ids(k) for k in range(6)]
    u = {i[3]: (0.0, 3.0, 4.0) for i in ids}
    assert ff.bolt_shears(u, m) == pytest.approx([5.0] * 6)
    rf = {i[2]: (-10e3 * k, 0.0, 0.0) for k, i in enumerate(ids)}
    rf[ids[0][2]] = (5e3, 0.0, 0.0)  # compression: no tension
    assert ff.bolt_tensions(rf, m) == pytest.approx([0.0] + [10e3 * k for k in range(1, 6)])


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
    assert max(r.bolt_deformations) < 0.5 * sf.DELTA_MAX
    # the top bolts take the prying of the plate, the bottom ones press
    assert r.bolt_tensions[0] > r.bolt_tensions[2]
    ids = {c.id for c in sides[0].checks}
    assert {"shear_tab.fem_bolt", "shear_tab.fem_bolt_tension"} <= ids
    assert sides[0].vtu.exists()
