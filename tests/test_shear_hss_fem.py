# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the plates and angles welded to an HSS column."""

import math
import shutil

import numpy as np
import pytest
from openconex.core.loads import Method
from openconex.units import UnitSystem

from openfemconex import shear_face_fem as ff
from openfemconex import shear_tab_fem as sf
from openfemconex import shear_tab_project as stp

US = UnitSystem()
INCH = 25.4
WELDED = ("tab_hss", "through_plate", "double_angle_hss", "single_angle")


def built(configuration):
    data = stp.new_connection(configuration=configuration)
    st = stp.build(data, US)
    return data, st, sf.build_model(st, fast=True)


@pytest.mark.parametrize("configuration", WELDED)
def test_every_weld_node_has_its_node_on_the_tube(configuration):
    _, st, m = built(configuration)
    if isinstance(m, ff.WeldedModel):
        pairs = [(line.nodes, line.partners) for line in m.weld_lines]
        assert not m.bolt_yz and ff.tension_rupture(m) == 0.0
    else:
        pairs = [(m.weld_nodes, m.partners)]
    on_tube = set(np.unique(m.support).tolist())
    for nodes, partners in pairs:
        assert len(nodes) and (partners > 0).all() and set(partners.tolist()) <= on_tube
        assert np.allclose(m.nodes[nodes - 1], m.nodes[partners - 1], atol=1e-3)


def test_the_through_plate_crosses_the_slotted_tube():
    _, st, m = built("through_plate")
    depth = st.tube[1]
    assert depth == pytest.approx(4 * INCH, rel=0.01)  # HSS10X4 by its 10 in. face
    plate = m.nodes[np.unique(m.plate) - 1]
    assert plate[:, 0].min() == pytest.approx(-depth - sf.through_overhang(st), abs=1e-3)
    x = m.nodes[m.weld_nodes - 1, 0]
    assert set(np.round(np.unique(x), 2)) == {0.0, round(-depth, 2)}
    # no steel of the tube inside the plate
    c = m.nodes[m.support - 1].mean(axis=1)
    y0 = st.beam.tw / 2
    inside = ((c[:, 1] > y0) & (c[:, 1] < y0 + st.plate.thickness)
              & (c[:, 2] < -st.plate_top) & (c[:, 2] > -st.plate_bottom))
    assert not inside.any()


def test_weld_lines_of_the_angles():
    _, st, m = built("double_angle_hss")  # at the corners of the tube
    ys = sorted(float(m.nodes[line.nodes[0] - 1, 1]) for line in m.weld_lines)
    assert ys == pytest.approx([-3 * INCH, 3 * INCH], abs=1e-3)
    assert abs(m.nodes[m.face_nodes - 1, 1]).max() < 3 * INCH  # nothing bears past them
    _, st, m = built("single_angle")  # toe and bottom edge, on one side of the web
    toe, bottom = m.weld_lines
    assert (toe.along, bottom.along) == (2, 1)
    assert np.allclose(m.nodes[toe.nodes - 1, 1], st.beam.tw / 2 + 3 * INCH, atol=1e-3)
    assert np.allclose(m.nodes[bottom.nodes - 1, 2], -st.plate_bottom, atol=1e-3)
    assert m.nodes[np.unique(m.plate) - 1, 1].min() > 0


def test_line_flow_balances_the_force_and_the_couple():
    s = np.linspace(0.0, 200.0, 41)
    forces = np.column_stack([(s - 100.0) * 3.0, np.zeros(41), np.full(41, 50.0)])
    top, bottom = sf.line_flow(s, forces)[::-1]
    M = float(((s - 100.0) * forces[:, 0]).sum())
    assert top[2] == bottom[2] == pytest.approx(41 * 50 / 200)
    # one block on each half: the couple is f (L/2)²
    assert abs(top[0]) * 100.0**2 == pytest.approx(M)
    assert top[0] == pytest.approx(-bottom[0])


def solve(configuration, tmp_path):
    data, st, _ = built(configuration)
    combo = max((c for c in stp.combinations(data, US) if c.method is Method.LRFD),
                key=lambda c: c.V)
    side, = sf.solve_combination(st, combo, tmp_path, fast=True)
    return st, combo, side


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
@pytest.mark.parametrize("configuration", WELDED)
def test_solve(configuration, tmp_path):
    st, combo, side = solve(configuration, tmp_path)
    r, checks = side.results, {c.id: c for c in side.checks}
    assert r.converged and r.V == pytest.approx(combo.V, rel=1e-3)
    assert all(c.status.value == "ok" for c in side.checks), {
        k: round(c.ratio, 2) for k, c in checks.items()}
    assert "shear_tab.fem_weld" in checks and "shear_tab.fem_support_strain" in checks
    assert "shear_tab.fem_bolt_tension" not in checks
    if configuration == "through_plate":
        # the front fillets take V (H + e)/H, as in the example of the guide (Fig. 10-49)
        H = st.tube[1]
        front = combo.V * (1 + st.a / H) / st.plate.length
        assert math.hypot(r.weld_normal, r.weld_shear) == pytest.approx(front, rel=0.03)
