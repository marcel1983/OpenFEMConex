# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the braces at a beam-column joint: mesh, ties, loads, curves."""

import json
import math
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from openconex.connections.bracing.brace import whitmore
from openconex.connections.bracing.corner import BracingForces, joint_forces, placed_brace
from openconex.core.loads import Method
from openconex.units import UnitSystem

from openfemconex import ar_curves, ar_fem, ar_mesh
from openfemconex import bracing_project as bp
from openfemconex.holes import hole_diameter

UNITS = UnitSystem()
ANGLES = {"kind": "double_angle", "section": "L5X5X1/2", "lines": 1}
LAP = {"kind": "hss_bolted", "rows": 3, "lines": 2, "gage": "3 in", "lap_thickness": "1 1/4 in"}
"""Tube bolted with a plate in its slot; it needs a gusset of about the same thickness."""
THICK = {"thickness": "1 in"}
FLANGE = {"to_beam": "angles", "length": "25 in"}
"""Gusset bolted to the beam flange with double angles."""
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


CONFIGS = {  # kind, changes of the data, groups of welds and of bolts besides the brace
    "welded gusset, CJP beam": ("bracing_welded", {}, {"upper.column", "beam.cjp", "beam.link"}),
    "welded gusset, shear beam": ("bracing_welded", {"beam_joint": "plate"},
                                  {"upper.column", "beam.link"}),
    "gusset to the beam only": ("bracing_welded", {"to_column": False},
                                {"beam.cjp", "beam.link"}),
    "web, angles": ("bracing_web", {}, set()),
    "web, plates": ("bracing_web", {"configuration": "plates", "beam_joint": "plate"},
                    {"upper.link", "beam.link"}),
    "web, CJP beam": ("bracing_web", {"beam_joint": "cjp"},
                      {"beam.cjp", "beam.link", "beam.plate"}),
    "web, all welded": ("bracing_web", {"beam_joint": "cjp", "configuration": "welded"},
                        {"upper.column", "beam.cjp", "beam.link", "beam.plate"}),
}


def configured(name):
    kind, changes, _ = CONFIGS[name]
    data = bp.new_connection("AR-1", kind)
    data["lower"]["use"] = False
    changes = dict(changes)
    data["upper_gusset"]["to_column"] = changes.pop("to_column", True)
    data.update(changes)
    return data


@pytest.mark.parametrize("name", CONFIGS)
def test_every_configuration_has_a_model(name):
    conn = bp.build(configured(name), UNITS)
    m = ar_mesh.build_model(conn, fast=True)
    for part in m.parts:
        assert (volumes(m.nodes, part.cells) > 0).all(), part.name
    assert {w.group for w in m.welds} == CONFIGS[name][2] | {"upper.beam", "upper.brace"}
    if conn.on_web:  # the column with its web normal to the beam
        x = m.nodes[np.unique(m.part("column").cells) - 1]
        assert np.ptp(x[:, 1]) == pytest.approx(conn.column.d)
        assert np.ptp(x[:, 0]) == pytest.approx(conn.column.bf)


@pytest.mark.parametrize("brace, gusset", [(None, FLANGE), (LAP, THICK),
                                           (LAP, {**FLANGE, **THICK}), (ANGLES, FLANGE),
                                           ({**LAP, "section": "HSS5.500X0.375"}, THICK)])
def test_bolted_options_have_a_model(brace, gusset):
    conn = joint("bracing_plates", brace, gusset, both=True)
    m = ar_mesh.build_model(conn, fast=True)
    for part in m.parts:
        assert (volumes(m.nodes, part.cells) > 0).all(), part.name
    welds, bolts = {w.group for w in m.welds}, {b.group for b in m.bolts}
    names = {p.name for p in m.parts}
    angles = gusset.get("to_beam") == "angles"
    assert ("upper.beam" in welds) != angles
    assert ({"upper.beam_link", "upper.beam_support"} <= bolts) == angles
    assert ({"upper.beam_link1", "upper.beam_link2"} <= names) == angles
    assert ("upper.lap" in names) == (brace is not None and brace["kind"] == "hss_bolted")
    if angles:  # clear of the flange, two bolts of the flange for each one of the gusset
        g = m.nodes[np.unique(m.part("upper.gusset").cells) - 1]
        assert g[:, 2].min() == pytest.approx(conn.beam.d / 2 + 12.7, abs=0.1)
        count = [len({b.number for b in m.bolts if b.group == f"upper.beam_{k}"})
                 for k in ("link", "support")]
        assert count == [4, 8]


def test_plate_of_the_bolted_tube():
    """The plate bears on one face of the gusset, with the tube centred on it."""
    conn = joint(brace=LAP, gusset=THICK)
    m = ar_mesh.build_model(conn, fast=True)
    lap, half = conn.upper.brace.lap, conn.upper.brace.gusset.thickness / 2
    cells = m.part("upper.lap").cells
    b = conn.upper.brace
    long = b.section_end + b.weld_length - b.tip
    g = b.bolt_group
    holes = g.rows * g.lines * math.pi / 4 * hole_diameter(g.bolt.diameter)**2
    assert volumes(m.nodes, cells).sum() == pytest.approx(
        (lap.width * long - holes) * lap.thickness, rel=0.01)
    # the bow, on the unfavourable side, adds to the eccentricity
    assert m.bow["upper"] < 0
    tube = np.unique(m.part("upper.brace").cells)
    y = m.nodes[tube - 1, 1]
    assert (y.max() + y.min()) / 2 == pytest.approx(
        -half - lap.thickness / 2 + m.bow["upper"], abs=0.5)


def test_backed_web_and_rotation_of_the_column():
    data = configured("web, angles")
    assert not len(ar_mesh.build_model(bp.build(data, UNITS), fast=True).web_fixed)
    data["web_backed"] = True
    conn = bp.build(data, UNITS)
    m = ar_mesh.build_model(conn, fast=True)
    fixed = m.nodes[m.web_fixed - 1]
    assert len(fixed) and np.allclose(fixed[:, 0], 0.0)
    # the rotation of the column leaves out the bending of its web
    flange = conn.column.d / 2 - conn.column.tf - 1e-3
    for ids in m.column_line:
        assert (abs(m.nodes[ids - 1, 1]) > flange).all()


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


@pytest.mark.parametrize("brace", [
    {"section": "HSS5X5X3/8", "plate_width": "3 in"},
    {"section": "HSS5.500X0.375", "plate_width": "1.5 in"},
    {**ANGLES, "plate_width": "3 in"},
    {**ANGLES, "kind": "angle", "plate_width": "3 in"}])
def test_reinforcing_plates_are_part_of_the_brace(brace):
    plate = {"plate_thickness": "3/8 in", "plate_before": "5 in", "plate_beyond": "6 in",
             "plate_weld": "1/4 in"}
    conn = joint("bracing_angles", {**brace, **plate})
    m = ar_mesh.build_model(conn, fast=True)
    parts = [p for p in m.parts if p.name.endswith(".plates")]
    r = conn.upper.brace.plates
    n = 1 if brace.get("kind") == "angle" else 2
    overrun = 0.0 if brace.get("kind") else conn.upper.brace.gusset.edge
    total = 0.0
    for p in parts:
        v = volumes(m.nodes, p.cells)
        assert (v > 0).all()
        total += v.sum()
        others = np.unique(np.concatenate([q.cells.ravel() for q in m.parts
                                           if q.kind == "brace" and q is not p]))
        assert np.isin(p.cells, others).any()  # it moves with the brace
    assert total == pytest.approx(n * r.thickness * r.width * (r.before + overrun + r.beyond),
                                  rel=0.02)


def test_expected_strength_is_only_that_of_the_brace():
    conn = joint()
    m = ar_mesh.build_model(conn, fast=True)
    e = ar_mesh.build_model(ar_fem.expected_joint(conn), fast=True)
    steel = {p.name: p.steel for p in e.parts}
    for p in m.parts:
        k = 1.3 if p.kind == "brace" else 1.0  # A500 Gr. C: R_y = 1.3, R_t = 1.2
        assert steel[p.name].Fy == pytest.approx(k * p.steel.Fy), p.name
        assert steel[p.name].Fu == pytest.approx((1.2 if k > 1 else 1.0) * p.steel.Fu)
    beam = ar_mesh.build_model(ar_fem.expected_beam(conn), fast=True)
    steel = {p.name: p.steel.Fy for p in beam.parts}
    for p in m.parts:  # A992: R_y = 1.1
        assert steel[p.name] == pytest.approx((1.1 if p.name == "beam" else 1.0) * p.steel.Fy)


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


def test_curve_of_a_rigid_joint():
    """Several points without rotation: the end and its moment come from their order."""
    points = [(0.0, 0.0), (0.0, 200.0), (0.0, 400.0), (0.002, 500.0), (0.01, 550.0)]
    curve = ar_curves.ARCurve("moment", points, [0.0] * 5, [0, .5, 1.5, 2, 2], 560.0, True)
    assert (curve.x_u, curve.y_u) == pytest.approx((0.0, 300.0))
    assert curve.K_i == math.inf
    assert curve.limit == "primer filete en su resistencia nominal"


# ------------------------------------------------------------------------- with CalculiX
@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("kind, brace", [("bracing_plates", None), ("bracing_angles", ANGLES)])
def test_edges_balance_the_brace(tmp_path, kind, brace):
    conn = joint(kind, brace)
    combo = bp.Combination("U", Method.LRFD, {"P1": 300e3, "V": 120e3, "N": -50e3})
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
@pytest.mark.parametrize("P", [300e3, -300e3])
def test_balance_of_the_bolted_options(tmp_path, P):
    conn = joint(brace=LAP, gusset={**FLANGE, **THICK})
    combo = bp.Combination("U", Method.LRFD, {"P1": P, "V": 120e3})
    side = ar_fem.solve_combination(conn, combo, tmp_path, fast=True)[0]
    assert side.results.converged
    e, beam = side.results.interfaces["upper"], side.results.interfaces["beam"]
    angle = math.radians(conn.upper.brace.angle)
    assert e["Hb"] + e["Hc"] == pytest.approx(P * math.cos(angle), rel=0.02)
    assert e["Vb"] + e["Vc"] == pytest.approx(P * math.sin(angle), rel=0.02)
    assert beam["V"] == pytest.approx(120e3 - e["Vb"], abs=0.01 * abs(P))
    ids = {c.id for c in side.checks}
    assert {"bracing.upper.fem_beam_link_bolt", "bracing.upper.fem_beam_support_bolt",
            "bracing.upper.fem_lap_strain", "bracing.upper.fem_brace_bolt",
            "bracing.upper.fem_brace_weld"} <= ids
    assert "bracing.upper.fem_beam_weld" not in ids


@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("name", ["welded gusset, CJP beam", "web, CJP beam", "web, angles"])
def test_balance_of_the_other_configurations(tmp_path, name):
    conn = bp.build(configured(name), UNITS)
    rigid = "beam.cjp" in CONFIGS[name][2]
    P, R, N, M = 300e3, 120e3, -50e3, 60e6 if rigid else 0.0
    combo = bp.Combination("U", Method.LRFD, {"P1": P, "V": R, "N": N, "M": M})
    side = ar_fem.solve_combination(conn, combo, tmp_path, fast=True)[0]
    assert side.results.converged
    e, beam = side.results.interfaces["upper"], side.results.interfaces["beam"]
    angle = math.radians(conn.upper.brace.angle)
    assert e["Hb"] + e["Hc"] == pytest.approx(P * math.cos(angle), rel=0.02)
    assert e["Vb"] + e["Vc"] == pytest.approx(P * math.sin(angle), rel=0.02)
    assert beam["V"] == pytest.approx(R - e["Vb"], abs=0.01 * P)
    assert beam["T"] == pytest.approx(N + e["Hb"], abs=0.01 * P)
    if conn.upper.column is not None and name.startswith("welded"):
        # moments about the point of the column face on the beam axis
        g = conn.upper.brace.gusset
        z = conn.eb + (g.clip + g.height) / 2
        total = beam["M"] + e["Hc"] * z + e["Mc"]
        assert total == pytest.approx(M + conn.ec * P * math.sin(angle), rel=0.03)
    ids = {c.id for c in side.checks}
    assert ("bracing.beam_column.fem_plate_weld" in ids) == (name == "web, CJP beam")
    assert ("bracing.upper.fem_column_weld" in ids) == (name == "welded gusset, CJP beam")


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


@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("name", ["AR-7", "AR-10", "AR-13"])
def test_yielding_brace_with_plates_takes_its_capacity(tmp_path, name):
    """SCBF: the expected yield force of the brace goes through the joint."""
    example = Path(__file__).parents[1] / "examples" / "arriostres_viga_columna.ocnx"
    conns = json.loads(example.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    data = next(c for c in conns if c["name"] == name)
    data["lower"]["use"] = False
    conn = bp.build(data, UNITS)
    combo = next(c for c in bp.combinations(data, UNITS, conn)
                 if c.capacity and c.values["P1"] > 0)
    side = ar_fem.solve_combination(conn, combo, tmp_path, threads=1, fast=True)[0]
    res = side.results
    assert res.converged and res.fraction == pytest.approx(1.0)
    assert 1e-4 < res.peeq["upper.brace"] < 0.05
    # AR-13: a few elements at the edge of the last hole of each row of the claw angles
    assert res.peeq["upper.gusset"] < (6e-3 if name == "AR-13" else 1e-3)
    assert all(c.ratio < 1.0 for c in side.checks)
