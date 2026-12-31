# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The real support of the shear connections in their CalculiX models."""

import shutil

import numpy as np
import pytest
from openconex.units import UnitSystem

from openfemconex import shear_face_fem as ff
from openfemconex import shear_support_fem as ss
from openfemconex import shear_tab_fem as sf
from openfemconex import shear_tab_project as stp
from test_shear_face_fem import moment_error

US = UnitSystem()
KIP = 4448.2216


def build(configuration: str = "conventional", **changes):
    data = stp.new_connection(configuration=configuration)
    data.update(changes)
    return data, stp.build(data, US)


def test_grid_lines_keep_the_lines_of_the_connection():
    required = [0.0, 5.0, 10.0, 15.0, 20.0]
    lines = ss._axis(required, [-50.0, 11.0, 30.0], -200.0, 200.0, 5.0, (0.0, 20.0), 25.0)
    assert set(required) <= set(lines)
    assert 11.0 not in lines  # an edge closer than 0.3 h to a connection line snaps to it
    assert lines[0] == -200.0 and lines[-1] == 200.0 and -50.0 in lines
    steps = np.diff(lines)
    assert steps.min() > 0 and steps.max() <= 1.3 * 25.0
    # the cells grow away from the connection
    assert steps[0] > steps[lines.index(0.0) - 1]


@pytest.mark.parametrize("configuration", ["conventional", "end_plate", "double_angle"])
@pytest.mark.parametrize("kind", ["column_flange", "column_web", "girder"])
def test_every_node_of_the_connection_faces_the_support(configuration, kind):
    support = {"column_flange": "W14X90", "column_web": "W14X90", "girder": "W24X76"}[kind]
    if configuration == "double_angle" and kind == "girder":
        support = "W36X150"  # deep enough for the 23 1/2 in. angles
    _, st = build(configuration, support_kind=kind, support=support)
    m = sf.build_model(st, fast=True)
    assert m.real_support and m.support.max() <= m.mesh_nodes
    assert np.all(m.partners > 0)
    faces = m.weld_nodes if configuration == "conventional" else m.face_nodes
    assert np.allclose(m.nodes[faces - 1, 1:], m.nodes[m.partners - 1, 1:], atol=2e-3)
    assert np.allclose(m.nodes[m.partners - 1, 0], 0.0)
    # the ends of the segment are fixed, along the member
    axis = 1 if kind == "girder" else 2
    c = m.nodes[m.support_ends - 1, axis]
    assert len(np.unique(np.round(c, 3))) == 2
    if configuration != "conventional":
        assert all(len(h) >= 9 for h in m.support_holes)


def test_rigid_support_keeps_the_former_model(tmp_path):
    _, st = build("end_plate", rigid_support=True)
    assert st.rigid_support
    m = sf.build_model(st, fast=True)
    assert not m.real_support and m.partners is None
    assert len(m.nodes) == m.mesh_nodes + len(m.face_nodes) + ff.BOLT_NODES * len(m.bolt_yz)
    text = sf.write_inp(tmp_path / "a.inp", m, sf.FemLoads("LRFD", 60 * KIP)).read_text()
    assert "SUPPORT" not in text and "CUBEROT, 1, 3" in text
    _, st = build("conventional", rigid_support=True)
    m = sf.build_model(st, fast=True)
    assert not m.real_support and np.array_equal(sf.fixed_nodes(m), m.weld_nodes)


def test_single_plate_deck_with_the_real_support(tmp_path):
    _, st = build()
    m = sf.build_model(st, fast=True)
    text = sf.write_inp(tmp_path / "a.inp", m, sf.FemLoads("LRFD", 50 * KIP)).read_text()
    for card in ("*ELEMENT, TYPE=SPRING2, ELSET=WELDX", "*SPRING, ELSET=WELDZ\n3, 3",
                 "*SOLID SECTION, ELSET=SUPPORT, MATERIAL=SUPPORTSTEEL",
                 "*NODE PRINT, NSET=WLINE", "*NODE PRINT, NSET=FLANGESUP"):
        assert card in text
    # the weld forces: k times the slip of the support node against the plate node
    a, b = int(m.weld_nodes[0]), int(m.partners[0])
    rf = sf.weld_reactions(m, {}, {a: (0.0, 0.0, 0.0), b: (1e-4, 0.0, -2e-4)})
    assert rf[a] == pytest.approx((m.weld_k * 1e-4, 0.0, -m.weld_k * 2e-4))
    assert set(np.asarray(sf.fixed_nodes(m))) == set(m.support_ends.tolist())
    # the support in front of the end of the bottom flange, for the contact event
    front = m.nodes[m.flange_support - 1]
    assert len(front) and np.allclose(front[:, 0], 0.0)
    assert np.abs(front[:, 2] + st.beam.d).max() < 2 * st.plate.bolt.diameter


def test_forces_from_the_ends_of_the_support():
    _, st = build("end_plate")
    m = sf.build_model(st, fast=True)
    end = int(m.support_ends[0])
    x, _, z = m.nodes[end - 1]
    V, N, M = ff.connection_forces({end: (10.0, 0.0, 100.0)}, m)
    assert (V, N) == (100.0, -10.0)
    assert M == pytest.approx(-10.0 * (z - m.plate_center_z) + 100.0 * x)


def test_support_strain_check():
    _, st = build("end_plate")
    m = sf.build_model(st, fast=True)
    n = len(m.bolt_yz)
    res = ff.FaceResult(True, 1.0, [60e3] * n, [1.0] * n, 266e3, 0.0, 4e6, 0.0, 0.0,
                        0.02, 0.01, 0.0, support_peeq=0.08, bolt_tensions=[0.0] * n)
    checks = {c.id: c for c in sf.fem_checks(st, res, m, combo="LRFD")}
    assert checks["shear_tab.fem_support_strain"].status.value == "ng"


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_real_girder_web_lowers_prying_and_moment(tmp_path):
    data, st = build("end_plate")  # W18X50 to a W21X62 girder web (0.40 in.)
    combo = max(stp.combinations(data, US), key=lambda c: c.V)
    real = sf.solve_combination(st, combo, tmp_path / "real", fast=True)[0].results
    _, rigid_st = build("end_plate", rigid_support=True)
    rigid = sf.solve_combination(rigid_st, combo, tmp_path / "rigid", fast=True)[0].results
    assert real.converged and real.V == pytest.approx(combo.V, rel=1e-3)
    assert real.M < 0.8 * rigid.M  # both in equilibrium with the beam
    model = sf.build_model(rigid_st, fast=True)
    assert abs(moment_error(model, tmp_path / "rigid" / f"{combo.name}.inp", rigid)) < 0.15
    assert max(real.bolt_tensions) < max(rigid.bolt_tensions)
    assert 0 < real.support_peeq < sf.STRAIN_LIMIT


def test_support_cells_have_volume():
    for kind in ("column_flange", "column_web", "girder"):
        _, st = build("end_plate", support_kind=kind, support="W24X76")
        m = sf.build_model(st, fast=True)
        c = m.nodes[m.support - 1]
        size = c.max(axis=1) - c.min(axis=1)
        assert size.min() > 1.0, kind
