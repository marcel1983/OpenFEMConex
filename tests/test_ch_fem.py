# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the chevron braces: mesh, statics, deck, curves and report."""

import json
import math
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from openconex.connections.bracing.brace import Brace, BraceKind, Gusset, section_of
from openconex.connections.bracing.chevron import (
    ChevronForces,
    ChevronGusset,
    ChevronJoint,
    edge_forces,
)
from openconex.core.loads import Method
from openconex.core.shapes import aisc_shapes
from openconex.units import UnitSystem

from openfemconex import ar_curves, ar_fem, ch_curves, ch_fem, ch_mesh
from openfemconex import chevron_project as cp
from openfemconex.mesh import MeshError

UNITS = UnitSystem()
IN, KIP = 25.4, 4448.2216
EXAMPLE = Path(__file__).parents[1] / "examples" / "arriostres_chevron.ocnx"
needs_ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
FORCES = ChevronForces(lower_right=700e3, lower_left=-600e3, upper_right=-400e3,
                       upper_left=450e3, beam_shear=50e3)


def example(name):
    connections = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    return next(c for c in connections if c["name"] == name)


def joint(kind="chevron_inverted", **changes):
    data = cp.new_connection("CH-1", kind)
    for key, value in changes.items():
        data[key].update(value) if isinstance(value, dict) else data.update({key: value})
    return cp.build(data, UNITS)


def bolted():
    data = cp.new_connection("CH-1")
    data["lower_gusset"].update(to_beam="angles", beam_rows=10)
    return data


def stiffened(kind="chevron_x", **stiffeners):
    data = cp.new_connection("CH-1", kind)
    data["method"] = "concentrated"
    data["stiffeners"].update(use=True, **stiffeners)
    return data


@pytest.mark.parametrize("name", ["CH-1", "CH-2", "CH-3", "CH-4", "CH-5", "CH-6", "CH-7", "CH-8",
                                  "CH-9"])
def test_mesh(name):
    j = cp.build(example(name), UNITS)
    m = ch_mesh.build_model(j, fast=True)
    roles = {f"{role}.{side}" for role, _ in j.gussets() for side in ("right", "left")}
    assert set(m.brace_ends) == set(m.brace_axes) == roles
    joints = {w.group for w in m.welds} | {b.group for b in m.bolts}
    for role, g in j.gussets():
        assert (f"{role}.beam" if g.angles is None else f"{role}.beam_support") in joints
    corners = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                        [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) / 8.0
    for part in m.parts:
        x = m.nodes[part.cells - 1]
        assert (np.linalg.det(np.einsum("na,enb->eab", corners, x)) > 0.0).all(), part.name
    # the pull of a brace points away from the work point, to its side and its flange
    for who, (ex, ez) in m.brace_axes.items():
        role, side = who.split(".")
        assert (ex > 0) == (side == "right") and (ez > 0) == (role == "upper")
        assert math.hypot(ex, ez) == pytest.approx(1.0)


def test_parts_of_the_w_shape_braces():
    m = ch_mesh.build_model(cp.build(example("CH-8"), UNITS), fast=True)
    joints = {b.group for b in m.bolts}
    for side in ("right", "left"):
        kinds = {role: {p.kind for p in m.parts if p.role == f"{role}.{side}"}
                 for role in ("lower", "upper")}
        assert {"brace", "claw", "web_part"} <= kinds["lower"]
        assert "web_part" in kinds["upper"] and "claw" not in kinds["upper"]
        assert {f"lower.{side}.claw_gusset", f"lower.{side}.claw_brace",
                f"upper.{side}.part_gusset"} <= joints
    # the two sides mirror each other
    right, left = (m.brace_points[f"lower.{side}"] for side in ("right", "left"))
    assert (right[0], right[2]) == pytest.approx((-left[0], left[2]))


def test_angles_on_the_flange():
    data = bolted()
    j = cp.build(data, UNITS)
    m = ch_mesh.build_model(j, fast=True)
    flange = [b for b in m.bolts if b.group == "lower.beam_support"]
    gusset = [b for b in m.bolts if b.group == "lower.beam_link"]
    assert len(flange) == len(gusset) == 20 and {b.axis for b in flange} == {2}
    # centred on the work point, on the bottom flange, and in tension when the angle goes down
    assert sum(b.point[0] for b in flange) == pytest.approx(0.0, abs=1e-6)
    assert {round(b.point[2], 6) for b in flange} == {round(-j.beam.d / 2, 6)}
    assert {b.sense for b in flange} == {-1.0}
    assert any(axis == 2 for _, _, axis, *_ in m.contacts)
    assert "lower.beam" not in {w.group for w in m.welds}


def test_stiffeners():
    j = cp.build(stiffened(), UNITS)
    pairs = ch_mesh.stiffener_pairs(j)
    # full depth: the same pair takes the ends of the upper and the lower gusset
    assert [p.roles for p in pairs] == [("upper", "lower")] * 2 or \
        [p.roles for p in pairs] == [("lower", "upper")] * 2
    m = ch_mesh.build_model(j, fast=True)
    plates = [p for p in m.parts if p.kind == "stiffener"]
    assert len(plates) == 4
    assert {"upper.stiffener_flange", "lower.stiffener_flange"} <= {w.group for w in m.welds}
    s, st = j.beam, j.lower.stiffeners
    x = m.nodes[plates[0].cells - 1]
    corners = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                        [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) / 8.0
    volume = 8.0 * np.linalg.det(np.einsum("na,enb->eab", corners, x)).sum()
    clear = s.d - 2 * s.tf
    assert volume == pytest.approx((st.width * clear - 2 * st.clip**2) * st.thickness, rel=1e-6)
    # half depth: each gusset has its own
    half = cp.build(stiffened(full_depth=False), UNITS)
    assert [len(p.roles) for p in ch_mesh.stiffener_pairs(half)] == [1] * 4
    assert len([p for p in ch_mesh.build_model(half, fast=True).parts
                if p.kind == "stiffener"]) == 8


def test_crossed_stiffeners_are_an_error():
    data = stiffened()
    data["upper_gusset"]["right_edge"] = "20.3 in"
    data["lower_gusset"]["right_edge"] = "20 in"
    with pytest.raises(MeshError, match="atiezadores"):
        ch_mesh.build_model(cp.build(data, UNITS), fast=True)


def test_moments_at_the_cuts():
    j = joint("chevron_x")
    x, tiny = 900.0, 1e-6
    # without the span the cuts only take the loads of the beam: here its shear
    alone = replace(j, span=None)
    left, right, axial = ch_fem.end_moments(alone, FORCES, x)
    assert left == pytest.approx(-right)
    assert abs(right) == pytest.approx(FORCES.beam_shear * x)
    # each side takes half of the horizontal force of the braces
    c = math.cos(math.radians(45.0))
    across = (700e3 + 600e3 - 400e3 - 450e3) * c
    assert axial == pytest.approx(-across / 2)
    # simple span: the moments of the braces grow in a straight line from the supports and,
    # with the work points on the axis of the beam, are those of the unbalanced force
    up = (-700e3 + 600e3 - 400e3 + 450e3) * c
    a, b = j.at, j.span - j.at
    at = ch_fem.end_moments(j, FORCES, tiny)
    assert at[0] == pytest.approx(at[1], rel=1e-5)
    assert at[0] == pytest.approx(-up * a * b / j.span, rel=1e-5)
    cut = ch_fem.end_moments(j, FORCES, x)
    assert cut[0] - left == pytest.approx(at[0] * (a - x) / a, rel=1e-5)
    assert cut[1] - right == pytest.approx(at[1] * (b - x) / b, rel=1e-5)


def test_deck(tmp_path):
    j = joint()
    m = ch_mesh.build_model(j, fast=True)
    text = ch_fem.write_inp(tmp_path / "m.inp", m, j, FORCES).read_text()
    for word in ("NLGEOM", "*EQUATION", "SPRING2", "TYPE=C3D8I", "*PLASTIC", "NSET=LATERAL",
                 "NSET=BEAMAXIS", "*CLOAD"):
        assert word in text, word
    num = ch_fem.numbering(m)
    loads = text.split("*CLOAD\n")[1].split("*")[0]
    assert f"{num.braces['lower.right'][2]}, 1, 7.000000e+05" in loads
    assert f"{num.braces['lower.left'][2]}, 1, -6.000000e+05" in loads
    push = ch_fem.Push({"lower.right": 8.0, "lower.left": -8.0})
    text = ch_fem.write_inp(tmp_path / "p.inp", m, j, ChevronForces(), push=push).read_text()
    assert "*CLOAD" not in text and f"{num.braces['lower.left'][2]}, 1, 1, -8.0" in text


def test_capacity_combinations_use_the_expected_steel(monkeypatch):
    data = example("CH-7")
    j, seen = cp.build(data, UNITS), {}
    combo = next(c for c in cp.combinations(data, UNITS) if c.capacity)

    def solve(build, c, workdir, write, *args, **options):
        write("x.inp", None)
        return []

    monkeypatch.setattr(ch_fem, "solve_model", solve)
    monkeypatch.setattr(ch_fem, "write_inp",
                        lambda path, m, joint, f, **k: seen.update(joint=joint, forces=f))
    ch_fem.solve_combination(j, combo, "x")
    brace, plain = seen["joint"].lower.right, j.lower.right
    assert seen["forces"] == combo.fem_forces()
    # A500 Gr. C: R_y 1.3 and R_t 1.2 of Table A3.2
    steel = seen["joint"].library[brace.grade]
    assert steel.Fy == pytest.approx(1.3 * 50 * 6.894757, rel=1e-3)
    assert steel.Fu == pytest.approx(1.2 * 62 * 6.894757, rel=5e-3)
    assert seen["joint"].lower.right.gusset == plain.gusset and plain.grade != brace.grade


def test_runs_of_the_curves():
    keys = {n: ch_curves.run_keys(cp.build(example(n), UNITS)) for n in ("CH-1", "CH-3", "CH-6")}
    assert keys == {"CH-1": ["lower.right"], "CH-3": ["upper.right", "lower.right"],
                    "CH-6": ["lower.right", "lower.left"]}
    data = example("CH-1")
    assert cp.curve_runs(data, cp.build(data, UNITS)) == ["lower.right"]
    assert cp.curve_runs({**data, "curves": False}, cp.build(data, UNITS)) == []


def curves():
    points = [(0.0, 0.0), (0.5, 700e3), (1.0, 1200e3), (1.5, 1400e3)]
    base = ar_curves.ARCurve("lower.right.tension", points, [0.0] * 4, [0, .5, .9, 1.1], 1400e3,
                             True, sideways=[0.0, 0.1, 0.2, 0.3])
    return [base, replace(base, key="lower.left.compression")]


def fake_side(j, tmp_path):
    """A solved combination with the forces of statics, without CalculiX."""
    m = ch_mesh.build_model(j, fast=True)
    edges = {role: {"N": e.N, "V": e.V, "M": e.M, "left": 0.0, "right": e.N}
             for role, e in edge_forces(j, FORCES).items()}
    res = ar_fem.ARFemResult(
        converged=False, fraction=0.8, bolts={}, interfaces=edges,
        welds={w.group: (300.0, 400.0) for w in m.welds}, peeq={"beam": 0.06, "lower.gusset": 0.01},
        sideways={who: 0.1 for who in m.brace_ends}, axial={who: 1.0 for who in m.brace_ends})
    checks = ar_fem.fem_checks(j, res, m, combo="LRFD-3 +W", method=Method.LRFD)
    return ar_fem.ARFemSide("", "LRFD-3 +W", res, m, checks, vtu=tmp_path / "x.vtu")


def test_report_with_results_and_curves(tmp_path):
    data = cp.new_connection("CH-1")
    results = cp.run(data, UNITS)
    combo = results.combos[2]
    side = fake_side(cp.build(data, UNITS), tmp_path)
    combo.fem = [side]
    results.curves = curves()
    assert not results.ok
    figures = {"": [("Modelo", "fem_modelo.png")], "x.vtu": [("Esfuerzo", "a.png")],
               "curves": {"lower": "curva_lower.png"}}
    page = cp.report_html(data, results, UNITS, {}, fem_figures=figures)
    for text in ("Modelo CalculiX", "llegó al 80 % de la carga", "Cartela inferior: V",
                 "Verificaciones con demandas del FEM", "no se resolvió con CalculiX",
                 "Curvas fuerza-desplazamiento de los arriostres", "curva_lower.png", "a.png",
                 "Alargue la cartela sobre la viga"):
        assert text in page, text
    # FEM first, then the analytic forces of the same combination
    assert page.index("Modelo CalculiX") < page.index("Verificaciones con demandas del FEM")


# ------------------------------------------------------------------------- with CalculiX
@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("name, k", [("CH-1", 2), ("CH-3", 2), ("CH-5", 2), ("CH-8", 2)])
def test_edges_follow_statics(tmp_path, name, k):
    data = example(name)
    j = cp.build(data, UNITS)
    combo = cp.combinations(data, UNITS)[k]
    side = ch_fem.solve_combination(j, combo, tmp_path, fast=True)[0]
    res = side.results
    assert res.converged
    depth = j.beam.d
    for role, e in edge_forces(j, combo.forces()).items():
        got = res.interfaces[role]
        assert got["V"] == pytest.approx(e.V, rel=0.01)
        assert got["N"] == pytest.approx(e.N, abs=0.01 * abs(e.V))
        assert got["M"] == pytest.approx(e.M, rel=0.02, abs=0.01 * abs(e.V) * depth)
        assert got["left"] * got["right"] < 0.0  # the couple of the chevron effect
    assert all(c.ratio <= 1.0 for c in side.checks if c.applicable)
    assert side.vtu.exists()


@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("option", ["angles", "stiffeners"])
def test_edges_follow_statics_with_angles_and_stiffeners(tmp_path, option):
    data = bolted() if option == "angles" else example("CH-4")
    j = cp.build(data, UNITS)
    combo = cp.combinations(data, UNITS)[2]
    side = ch_fem.solve_combination(j, combo, tmp_path, fast=True)[0]
    assert side.results.converged
    e, got = edge_forces(j, combo.forces())["lower"], side.results.interfaces["lower"]
    assert got["V"] == pytest.approx(e.V, rel=0.015)
    assert got["N"] == pytest.approx(e.N, abs=0.01 * abs(e.V))
    assert got["M"] == pytest.approx(e.M, rel=0.02)
    ids = {c.id for c in side.checks}
    expected = ({"bracing.lower.fem_beam_support_bolt_tension", "bracing.lower.fem_beam_link_bolt"}
                if option == "angles" else
                {"bracing.lower.fem_stiffener_weld", "bracing.lower.fem_stiffener_flange_weld",
                 "bracing.lower.fem_stiffener_strain"})
    assert expected <= ids
    assert all(c.ratio <= 1.0 for c in side.checks if c.applicable)


@pytest.mark.ccx
@needs_ccx
def test_published_example_1_of_mcmanus_and_puckett(tmp_path):
    """W18X40, HSS8X8 at 45 degrees, 283 kips and a gusset 1/2 x 50 in: V 400 kips and M
    3580 kip-in on the edge, and the beam web does not yield (Engineering Journal, 4Q 2025)."""
    tube = section_of("HSS8X8X1/2", BraceKind.HSS)
    brace = Brace("", 45.0, tube, Gusset(0.5 * IN, 0, 0, edge=IN, side=IN), 22 * IN,
                  weld=0.3125 * IN, weld_length=12 * IN)
    j = ChevronJoint(aisc_shapes().get("W18X40").to_ishape(),
                     lower=ChevronGusset(brace, brace, 25 * IN, 25 * IN, weld=0.5 * IN),
                     span=360 * IN)
    combo = cp.Combination("U", Method.LRFD, {})
    combo.forces = lambda: ChevronForces(lower_right=283 * KIP, lower_left=-283 * KIP)
    combo.any_load = lambda: True
    side = ch_fem.solve_combination(j, combo, tmp_path, fast=True)[0]
    assert side.results.converged
    edge = side.results.interfaces["lower"]
    assert abs(edge["V"]) == pytest.approx(400 * KIP, rel=0.01)
    assert abs(edge["M"]) == pytest.approx(3580 * KIP * IN, rel=0.01)
    assert side.results.peeq["beam"] < 1e-3
