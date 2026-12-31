# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Bolt holes of the models of the catalogue."""

import io
import math

import numpy as np
import pytest

from openfemconex import ar_mesh, holes
from openfemconex.model import Steel
from openfemconex.shear_tab_fem import _Grid

D = 19.05
"""Bolt of 3/4 in."""


def plate(turn=0.0):
    """Plate of 80 × 80 × 12 mm with grid lines at the edges and the middle of a hole at its
    centre, turned in its plane."""
    r = holes.hole_diameter(D) / 2
    lines = [-40.0, -25.0, -r, 0.0, r, 25.0, 40.0]
    nodes = []
    grid = _Grid(nodes, 0)
    grid.fill(lines, [0.0, 6.0, 12.0], lines, lambda *_: True)
    c, s = math.cos(turn), math.sin(turn)
    return [(c * x - s * z, y, s * x + c * z) for x, y, z in nodes], np.asarray(grid.cells)


def volume(nodes, cells):
    x = np.asarray(nodes)[cells - 1]
    s = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                  [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) / 8.0
    return 8.0 * np.linalg.det(np.einsum("na,enb->eab", s, x)).sum()


def test_standard_holes():
    # AISC 360-22 Table J3.3: 3/4 in → 13/16; 1 in → 1 1/8
    assert holes.hole_diameter(19.05) == pytest.approx(13 / 16 * 25.4, abs=0.01)
    assert holes.hole_diameter(25.4) == pytest.approx(9 / 8 * 25.4, abs=0.01)


def test_the_hole_is_an_octagon_with_the_real_net_width():
    listed, cells = plate()
    nodes, r = np.array(listed), holes.hole_diameter(D) / 2
    ids = np.nonzero(np.abs(nodes[:, [0, 2]]).max(axis=1) < r + holes.EDGE)[0] + 1
    keep, heads = holes.open_holes(nodes, {"plate": cells}, [
        holes.Hole("plate", ids, (0.0, 0.0, 0.0), 1, D, 2 * r)])
    left = cells[keep["plate"]]
    assert len(cells) - len(left) == 2 * 2 * 2
    octagon = 2 * math.sqrt(2) * r**2
    assert volume(nodes, left) == pytest.approx((80.0**2 - octagon) * 12.0)
    at = nodes[np.unique(left) - 1]
    assert np.hypot(at[:, 0], at[:, 2]).min() == pytest.approx(r)
    assert set(heads[0]) <= set(np.unique(left))  # the bolt holds only what is left


def test_the_bolt_follows_any_linear_motion_of_the_steel():
    listed, _ = plate()
    nodes = np.array(listed)
    ply = np.nonzero(np.hypot(nodes[:, 0], nodes[:, 2]) < 25.0)[0] + 1
    f = io.StringIO()
    n = len(nodes)
    holes.follow(f, nodes, [ply], [(n + 1, (0.0, 12.0, 0.0))], rotation=n + 2)
    turn, move = np.array([1e-3, -2e-3, 3e-3]), np.array([0.1, 0.2, -0.3])
    u = move + np.cross(turn, nodes)
    rows = f.getvalue().split("*EQUATION\n")[1].splitlines()
    found = {}
    while rows:
        count = int(rows.pop(0))
        values = []
        while len(values) < 3 * count:
            values += [float(v) for v in rows.pop(0).split(",") if v.strip()]
        first, *terms = np.reshape(values, (-1, 3))
        assert first[2] == -1.0
        found[int(first[0]), int(first[1])] = sum(
            w * u[int(i) - 1, int(k) - 1] for i, k, w in terms)
    follower = move + np.cross(turn, [0.0, 12.0, 0.0])
    assert [found[n + 1, k] for k in (1, 2, 3)] == pytest.approx(follower)
    assert [found[n + 2, k] for k in (1, 2, 3)] == pytest.approx(turn)


@pytest.mark.parametrize("turn", [0.0, 0.6])
def test_the_builder_opens_the_holes_of_bolts_found_later(turn):
    """The part is meshed first and its bolt comes after, also in a grid at an angle and in
    double shear."""
    listed, cells = plate(turn)

    class Spec:
        diameter, grade, Fnv = D, "ASTM F3125 Gr. A325", 372.0

    def model(b):
        b.nodes = list(listed)
        b.add("plate", cells.copy(), Steel(345.0, 450.0), "link")
        for y in (0.0, 12.0):
            b.bolt("group", 0, 1, (0.0, y, 0.0), Spec, "plate", "plate", 1.0, 1.0)
        return b

    b = ar_mesh.holed(10.0, model)
    r = holes.hole_diameter(D) / 2
    left = b.part("plate").cells
    assert volume(b.nodes, left) == pytest.approx((80.0**2 - 2 * math.sqrt(2) * r**2) * 12.0,
                                                  rel=1e-6)
    assert b.openings("plate", lambda x, z: (x, z)) == [(0.0, 0.0, pytest.approx(2 * r))]


def test_the_gusset_is_meshed_around_its_holes():
    outline = [(0.0, 0.0), (200.0, 0.0), (200.0, 150.0), (0.0, 150.0)]
    uw, quads = ar_mesh.pierced(outline, 12.0, [(60.0, 75.0, 20.6), (130.0, 75.0, 20.6)])
    x, y = uw[quads][:, :, 0], uw[quads][:, :, 1]
    area = 0.5 * np.abs(((x * np.roll(y, -1, axis=1)) - np.roll(x, -1, axis=1) * y).sum(axis=1))
    assert area.sum() == pytest.approx(200 * 150 - 2 * math.pi / 4 * 20.6**2, rel=0.005)
    for u in (60.0, 130.0):
        r = np.hypot(uw[:, 0] - u, uw[:, 1] - 75.0)
        assert r.min() == pytest.approx(10.3) and np.isclose(r, 10.3).sum() >= 8
