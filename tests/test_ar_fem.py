# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the braces at a beam-column joint: mesh, ties, loads, curves."""

import json
import math
import shutil
from dataclasses import replace

import numpy as np
import pytest
from openconex.connections.bracing.brace import whitmore
from openconex.connections.bracing.corner import BracingForces, joint_forces, placed_brace
from openconex.core.loads import Method
from openconex.units import UnitSystem

from openfemconex import ar_curves, ar_fem, ar_mesh
from openfemconex import bracing_project as bp

UNITS = UnitSystem()
ANGLES = {"kind": "double_angle", "section": "L5X5X1/2", "lines": 1}
needs_ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")


def joint(kind="bracing_plates", brace=None, gusset=None, both=False):
    data = bp.new_connection("AR-1", kind)
    data["upper"].update(brace or {})
    data["upper_gusset"].update(gusset or {})
    data["lower"]["use"] = both
    return bp.build(data, UNITS)


def volumes(nodes, cells):
    """Jacobian at the centre of each hexahedron times 8."""
    x = nodes[cells - 1]
    s = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                  [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) / 8.0
    return 8.0 * np.linalg.det(np.einsum("na,enb->eab", s, x))


def test_which_joints_have_a_model():
    assert ar_mesh.has_fem(joint("bracing_plates"))
    assert ar_mesh.has_fem(joint("bracing_angles"))
    for kind in ("bracing_welded", "bracing_web"):
        conn = joint(kind)
        assert not ar_mesh.has_fem(conn)
        with pytest.raises(ValueError):
            ar_mesh.build_model(conn, fast=True)


@pytest.mark.parametrize("kind, brace", [
    ("bracing_plates", None), ("bracing_angles", ANGLES),
    ("bracing_plates", {"section": "HSS5.500X0.375"}),
    ("bracing_angles", {**ANGLES, "kind": "angle"})])
def test_mesh_volumes_match_the_parts(kind, brace):
    conn = joint(kind, brace)
    m = ar_mesh.build_model(conn, fast=True)
    for part in m.parts:
        assert (volumes(m.nodes, part.cells) > 0).all(), part.name
    # the brace: gross area over its length, less the slot of a tube
    for role, side in conn.sides():
        parts = [p for p in m.parts if p.kind == "brace" and p.role == role]
        cells = np.vstack([p.cells for p in parts])
        ax, az = m.brace_axes[role]
        x = m.nodes[np.unique(cells) - 1]
        along = x[:, 0] * ax + x[:, 2] * az
        solid = side.brace.section.area * np.ptp(along)
        assert 0.85 * solid < volumes(m.nodes, cells).sum() < 1.05 * solid


@pytest.mark.parametrize("kind", ["bracing_plates", "bracing_angles"])
def test_ties_follow_a_linear_field(kind):
    """The auxiliary nodes of bolts, welds and contacts move with the parts: the weights of
    each one reproduce its own position."""
    m = ar_mesh.build_model(joint(kind, both=True), fast=True)
    for node, terms in m.equations:
        w = np.array([a for _, a in terms])
        x = m.nodes[[i - 1 for i, _ in terms]]
        assert w.sum() == pytest.approx(1.0, abs=1e-6)
        # out of plane the nodes carry the bow of the gusset
        assert np.abs(w @ x - m.nodes[node - 1])[[0, 2]].max() < 0.05


def test_bolts_and_welds_of_the_model():
    conn = joint("bracing_angles", ANGLES)
    m = ar_mesh.build_model(conn, fast=True)
    groups = {b.group for b in m.bolts}
    assert groups == {"upper.brace", "upper.link", "upper.support", "beam.link", "beam.support"}
    # double angles: every bolt of the brace has two shear planes
    numbers = [b.number for b in m.bolts if b.group == "upper.brace"]
    assert len(numbers) == 2 * len(set(numbers))
    # fillets of the gusset to the beam: length without the corner clip
    weld = next(w for w in m.welds if w.group == "upper.beam")
    gusset = conn.upper.brace.gusset
    assert weld.lengths.sum() == pytest.approx(gusset.length - gusset.clip, rel=0.02)


def test_initial_bow():
    conn = joint(gusset={"thickness": "3/8 in"})
    b, ec = placed_brace(conn, "upper")
    bow = ar_mesh.imperfection(conn, "upper")
    assert abs(bow) == pytest.approx(max(whitmore(b, ec)[3] / 200, 2.0))
    m = ar_mesh.build_model(conn, fast=True)
    assert abs(m.bow["upper"]) == pytest.approx(abs(bow))
    tube = next(p for p in m.parts if p.kind == "brace")
    y = m.nodes[np.unique(tube.cells) - 1, 1]
    assert abs((y.max() + y.min()) / 2) == pytest.approx(abs(bow), rel=0.05)


def test_deck(tmp_path):
    conn = joint()
    m = ar_mesh.build_model(conn, fast=True)
    path = ar_fem.write_inp(tmp_path / "m.inp", m, BracingForces(upper=100e3), conn.ec)
    text = path.read_text()
    for word in ("NLGEOM", "*EQUATION", "GAPUNI", "SPRING2", "TYPE=C3D8I", "*PLASTIC"):
        assert word in text, word


def result(conn, **changes):
    """A result with one ratio on every check, without solving."""
    res = ar_fem.ARFemResult(
        converged=True, fraction=1.0,
        bolts={g: [(50e3, 2.0, 40e3)] for g in ("upper.link", "upper.support", "beam.link",
                                                "beam.support", "upper.brace")},
        welds={"upper.beam": (300.0, 400.0)}, interfaces={},
        peeq={"upper.gusset": 0.01, "upper.brace": 0.0, "beam": 0.0, "column": 0.0},
        sideways={"upper": 1.0}, axial={"upper": 1.0})
    return replace(res, **changes)


def test_checks_and_verdict():
    conn = joint("bracing_angles", ANGLES)
    m = ar_mesh.build_model(conn, fast=True)
    checks = {c.id: c for c in ar_fem.fem_checks(conn, result(conn), m)}
    bolt = checks["bracing.upper.fem_link_bolt"]
    assert bolt.ratio == pytest.approx(2.0 / (0.34 * 25.4), rel=1e-3)
    strain = next(c for k, c in checks.items() if k.endswith("fem_gusset_strain"))
    assert strain.ratio == pytest.approx(0.01 / 0.05)
    assert all(c.ratio <= 1.0 for c in checks.values() if c.applicable)
    # a model that stops before the whole load fails
    bad = ar_fem.fem_checks(conn, result(conn, converged=False, fraction=0.8), m)
    stop = next(c for c in bad if c.id == "bracing.fem_converged")
    assert stop.ratio > 1.0


def test_curve_keys_and_limits():
    conn = joint(both=True)
    assert ar_curves.curve_keys(conn) == ["upper.tension", "upper.compression", "lower.tension",
                                          "lower.compression", "moment"]
    points = [(0.0, 0.0), (1.0, 300.0), (2.0, 500.0), (3.0, 550.0), (4.0, 400.0)]
    curve = ar_curves.ARCurve("upper.compression", points, [0, .1, .2, .3, .4], [0, .2, .4, .5, .5],
                              1000.0, True)
    assert curve.y_u == pytest.approx(550.0)
    assert curve.limit == "pandeo de la cartela"
    assert curve.K_i == pytest.approx(300.0, rel=0.05)
    first = replace(curve, weld=[0, .5, 1.5, 2, 2])
    assert first.limit == "primer filete en su resistencia nominal"
    assert first.x_u == pytest.approx(1.5)


# ------------------------------------------------------------------------- with CalculiX
@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("kind, brace", [("bracing_plates", None), ("bracing_angles", ANGLES)])
def test_edges_balance_the_brace(tmp_path, kind, brace):
    conn = joint(kind, brace)
    combo = bp.Combination("U", Method.LRFD, P1=300e3, P2=0.0, V=120e3, N=-50e3, M=0.0, Vc=0.0,
                           Nc=0.0)
    side = ar_fem.solve_combination(conn, combo, tmp_path, fast=True)[0]
    res = side.results
    assert res.converged
    edges, beam = res.interfaces["upper"], res.interfaces["beam"]
    c, s = math.cos(math.radians(conn.upper.brace.angle)), math.sin(
        math.radians(conn.upper.brace.angle))
    assert edges["Hb"] + edges["Hc"] == pytest.approx(300e3 * c, rel=0.02)
    assert edges["Vb"] + edges["Vc"] == pytest.approx(300e3 * s, rel=0.02)
    assert beam["V"] == pytest.approx(120e3 - edges["Vb"], rel=0.03)
    assert beam["T"] == pytest.approx(-50e3 + edges["Hb"], rel=0.03)
    # the uniform force method balances the same force
    ufm = joint_forces(conn, combo.forces()).interfaces["upper"]
    assert ufm["Hb"] + ufm["Hc"] == pytest.approx(edges["Hb"] + edges["Hc"], rel=0.02)
    assert side.vtu.exists()
    json.loads((side.vtu.with_suffix(".json")).read_text())


@pytest.mark.ccx
@needs_ccx
def test_slender_gusset_buckles(tmp_path):
    """The maximum of the compression curve of a thin and long gusset is of the order of the
    strength of its Thornton strip (nominal), and far below the tension strength."""
    from openconex.connections.bracing.corner import check_bracing

    conn = joint(gusset={"thickness": "1/4 in", "length": "24 in", "height": "22 in", "rows": 6},
                 brace={"tip": "32 in"})
    curve = ar_curves.solve_curve(conn, "upper.compression", tmp_path, fast=True)
    strip = next(r for r in check_bracing(conn, BracingForces(upper=-1e5))
                 if r.id.endswith("whitmore_buckling"))
    nominal = strip.capacity / 0.9
    assert curve.limit == "pandeo de la cartela"
    assert 1.0 < curve.y_u / nominal < 1.6
    assert max(map(abs, curve.sideways)) > 10.0
