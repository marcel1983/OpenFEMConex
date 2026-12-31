# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the braces at an HSS column: tube, slots, wall, welds, loads."""

import shutil
from types import SimpleNamespace

import numpy as np
import pytest
from openconex.connections.bracing.corner import BracingForces
from openconex.core.loads import Method
from openconex.units import UnitSystem

from openfemconex import ar_curves, ar_fem, ar_mesh, bracing_hss
from openfemconex import bracing_project as bp
from openfemconex.report import check_title

UNITS = UnitSystem()
KINDS = ("bracing_hss", "bracing_hss_through")
needs_ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")


def joint(kind="bracing_hss", **changes):
    data = bp.new_connection("AR-1", kind)
    for key, value in changes.items():
        data[key] = {**data[key], **value} if isinstance(value, dict) else value
    return bp.build(data, UNITS)


def volumes(nodes, cells):
    """Volume of each brick with parallel faces."""
    x = nodes[cells - 1]
    return np.einsum("ni,ni->n", np.cross(x[:, 1] - x[:, 0], x[:, 3] - x[:, 0]),
                     x[:, 4] - x[:, 0])


@pytest.mark.parametrize("both", [False, True])
@pytest.mark.parametrize("kind", KINDS)
def test_the_tube_and_its_slots(kind, both):
    conn = joint(kind, lower={"use": both})
    m = ar_mesh.build_model(conn, fast=True)
    s, cells = conn.column, m.part("column").cells
    v = volumes(m.nodes, cells)
    assert (v > 0).all()
    xyz = m.nodes[np.unique(cells) - 1]
    assert np.ptp(xyz, axis=0)[:2] == pytest.approx([s.d, s.bf])
    area = s.d * s.bf - (s.d - 2 * s.t) * (s.bf - 2 * s.t)
    slots = area * np.ptp(xyz[:, 2]) - v.sum()
    through = kind.endswith("through")
    roles = [role for role, _ in conn.sides()]
    if not through:
        assert slots == pytest.approx(0.0, abs=1.0)
    else:  # both walls, as thick as each plate; their edges are fitted to shared lines
        plate = conn.beam_column.element
        length = [w for w in m.welds if w.group == "upper.column"][0].lengths.sum()
        t = conn.upper.brace.gusset.thickness
        exact = 2 * s.t * (len(roles) * t * length + plate.thickness * plate.length)
        assert slots == pytest.approx(exact, rel=0.1)
    back = {f"{role}.column_back" for role in roles} | {"beam.link_back"}
    groups = {w.group for w in m.welds}
    assert back <= groups if through else not back & groups
    assert all(w.plastic for w in m.welds if w.group.split(".")[1].startswith(("col", "link")))
    assert set(m.wall) == {*roles, "beam"}
    for rows in m.wall.values():
        assert {sign for *_, sign in rows} == ({1.0, -1.0} if through else {1.0})
        for face, side, sign in rows:
            assert len(face) == 2 and len(side)
            assert m.nodes[face - 1, 0] == pytest.approx(sign * s.d / 2)
            assert (abs(m.nodes[side - 1, 1]) > s.bf / 2 - s.t - 0.01).all()


@pytest.mark.parametrize("kind", KINDS)
def test_thin_walls_keep_their_two_layers(kind):
    conn = joint(kind, column="HSS6X6X1/8", beam="W12X26")
    m = ar_mesh.build_model(conn, size=30.0)
    xyz = m.nodes[np.unique(m.part("column").cells) - 1]
    s = conn.column
    for k, half in ((0, s.d / 2), (1, s.bf / 2)):
        assert np.unique(xyz[:, k].round(3))[-3:] == pytest.approx(
            [half - s.t, half - s.t / 2, half], abs=0.01)


def test_a_through_gusset_is_one_part():
    """It crosses the tube with no gap, and comes out behind it for its fillets."""
    conn = joint("bracing_hss_through")
    m = ar_mesh.build_model(conn, fast=True)
    for name in ("upper.gusset", "beam.link"):
        xyz = m.nodes[np.unique(m.part(name).cells) - 1]
        assert xyz[:, 0].min() == pytest.approx(-conn.ec - bracing_hss.THROUGH_END)
        for face in (conn.ec, -conn.ec):
            assert (abs(xyz[:, 0] - face) < 1e-3).sum() > 9
    # every weld holds the two faces of the plate
    for w in m.welds:
        if w.group in ("upper.column", "upper.column_back"):
            y = m.nodes[np.array([i for i, _ in w.pairs]) - 1, 1]
            assert np.unique(y.round(3)) == pytest.approx(
                [-conn.upper.brace.gusset.thickness / 2, conn.upper.brace.gusset.thickness / 2],
                abs=0.01)


def test_ties_reproduce_a_rigid_motion():
    """A rotation of all the nodes moves both sides of every weld and bolt together."""
    m = ar_mesh.build_model(joint("bracing_hss_through"), fast=True)
    turn = np.array([[0.0, -3e-3, 2e-3], [3e-3, 0.0, -1e-3], [-2e-3, 1e-3, 0.0]])
    u = {i: turn @ x for i, x in enumerate(m.nodes, start=1)}
    for node, terms in m.equations:
        assert sum(w for _, w in terms) == pytest.approx(1.0, abs=1e-6)
        moved = sum(w * u[i] for i, w in terms)
        assert moved == pytest.approx(turn @ m.nodes[node - 1], abs=1e-4)
    assert all(abs(v) < 1e-3 * 300 for v in ar_fem.indentations(u, m).values())


def test_a_column_that_ends_nearby_is_open(tmp_path):
    conn = joint(column_end_distance="0.6 m")
    m = ar_mesh.build_model(conn, fast=True)
    top = m.nodes[[i - 1 for i, _ in m.free_top], 2]
    assert top == pytest.approx(conn.eb + 600.0)
    assert sum(a for _, a in m.free_top) == pytest.approx(1.0)
    forces = BracingForces(upper=1e5, column_axial=2e5, column_moment=1e7)
    text = ar_fem.write_inp(tmp_path / "a.inp", m, forces, conn.ec).read_text()
    assert "NSET=COLTOP" not in text and "NSET=COLLOW" in text
    loads = ar_fem._end_stress(m, 2e5, 1e7)
    assert sum(f for *_, f in loads) == pytest.approx(-2e5)
    # the moment compresses the loaded face
    assert sum(f * m.nodes[i - 1, 0] for i, _, f in loads) == pytest.approx(-1e7)
    assert not ar_mesh.build_model(joint(column_end_distance="5 m"), fast=True).free_top


def test_plastic_distribution_of_a_fillet():
    """N/L ± 4M/L² across the weld, V/L along it, and nothing of what the two fillets of the
    plate balance between them."""
    z = np.linspace(0.0, 200.0, 21)
    lengths = np.convolve(np.r_[0.0, np.diff(z), 0.0], [0.5, 0.5], "valid")
    n = len(z)
    w = SimpleNamespace(position=z, lengths=lengths, station=np.tile(np.arange(n), 2),
                        face=np.repeat([1.0, 0.0], n), along=np.array([0.0, 0.0, 1.0]))
    fx = lengths * (300.0 + 2.0 * (z - 100.0))
    fy, fz = 500.0 * lengths, lengths * np.linspace(0.0, 400.0, n)
    F = np.vstack([np.c_[fx, fy, fz], np.c_[fx, -fy, fz]])
    M = float((fx * (z - 100.0)).sum())
    normal, shear = ar_fem._plastic_line(F, w)
    assert normal == pytest.approx(300.0 + 4 * M / 200.0**2)
    assert shear == pytest.approx(200.0)


def test_checks_have_a_title():
    conn = joint("bracing_hss_through")
    m = ar_mesh.build_model(conn, fast=True)
    res = ar_fem.ARFemResult(True, 1.0, {}, {w.group: (10.0, 10.0) for w in m.welds}, {}, {},
                             {}, {},
                             wall_indentation={"upper": -0.03 * conn.column.bf, "beam": 1.0})
    checks = {c.id: c for c in ar_fem.fem_checks(conn, res, m)}
    assert checks["bracing.upper.fem_indentation"].ratio == pytest.approx(1.0)
    assert {"bracing.upper.fem_column_back_weld", "bracing.beam_column.fem_link_back_weld",
            "bracing.beam_column.fem_indentation"} <= set(checks)
    from openfemconex.bracing_advice import hss_advice_for

    for c in checks.values():
        assert "bracing." not in check_title(c) and hss_advice_for(c.id), c.id


@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("kind", KINDS)
def test_equilibrium(kind, tmp_path):
    """ASD: the model takes 1.5 times the loads and gives the forces without that factor."""
    conn = joint(kind)
    data = bp.new_connection("AR-1", kind)
    data["combinations"] = {"methods": ["ASD"]}
    data["cases"] = [{"name": "D", "type": "D", "P1": "-150 kN", "V": "60 kN", "Nc": "300 kN",
                      "Mc": "10 kN·m"}]
    combo = next(r.combo for r in bp.run(data, UNITS).combos)
    assert combo.method is Method.ASD
    side = ar_fem.solve_combination(conn, combo, tmp_path, size=30.0)[0]
    r = side.results
    assert r.increments > 2 and r.seconds > 0
    assert r.converged and set(r.wall_indentation) == {"upper", "beam"}
    e, P = side.model.brace_axes["upper"], combo.forces().upper
    row = r.interfaces["upper"]
    assert row["Hb"] + row["Hc"] == pytest.approx(P * e[0], rel=0.03)
    assert row["Vb"] + row["Vc"] == pytest.approx(P * e[1], rel=0.03)
    assert r.interfaces["beam"]["V"] == pytest.approx(60e3 - row["Vb"], rel=0.05)
    assert r.wall_indentation["upper"] < 0  # the brace pushes the wall in
    assert all(c.ratio < 1 for c in side.checks)
    assert "1.5 veces las cargas" in bp.report_html(
        data, bp.BracingResults([bp.ComboResult(combo, [], [side])], []), UNITS, {})


@pytest.mark.ccx
@needs_ccx
def test_wall_of_a_thin_tube_against_its_mechanism(tmp_path):
    """Force of the brace when the wall has moved 3 % of its width, against that of the
    common yield line mechanism of the gusset and the plate of the beam (nominal, φ = 1)."""
    changes = {"column": "HSS8X8X1/4", "upper": {"section": "HSS4X4X1/2"},
               "upper_gusset": {"thickness": "1/2 in"},
               "cases": [{"name": "D", "type": "D", "P1": "100 kN"}],
               "combinations": {"methods": ["LRFD"]}}
    data = bp.new_connection("AR-1", "bracing_hss")
    for key, value in changes.items():
        data[key] = {**data[key], **value} if key.startswith("upper") else value
    conn = bp.build(data, UNITS)
    P = max(abs(r.combo.forces().upper) / c.ratio for r in bp.run(data, UNITS).combos
            for c in r.checks if c.id == "bracing.column_wall_group")
    curve = ar_curves.solve_curve(conn, "upper.compression", tmp_path, size=30.0)
    assert curve.limit == ar_curves.WALL_LIMIT
    assert 0.75 < curve.y_u / P < 1.1
    assert curve.x_u < 0.03 * conn.column.bf < curve.points[-1][0]
