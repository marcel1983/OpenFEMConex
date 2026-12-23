# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the welded HSS truss joints in T, Y, cross and gapped K."""

from __future__ import annotations

import math
import shutil

import numpy as np
import pytest

pytest.importorskip("openconex.connections.truss.hss_joint")
pytest.importorskip("gmsh")

from openconex.connections.truss.hss_joint import (  # noqa: E402
    BranchForces,
    ChordForces,
    JointForces,
    chord_side_forces,
)
from openconex.core.loads import Method  # noqa: E402
from openconex.units import UnitSystem  # noqa: E402

from openfemconex import hj_curves as hc  # noqa: E402
from openfemconex import hj_fem as hf  # noqa: E402
from openfemconex import hss_joint_project as hj  # noqa: E402
from openfemconex.hj_mesh import Leg, Tube, build_mesh  # noqa: E402
from openfemconex.model import Steel  # noqa: E402

UNITS = UnitSystem()
ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="ccx is not installed")


def joint(kind="tube_joint_ty", **changes):
    data = hj.new_connection("NA", kind)
    for path, value in changes.items():
        block, key = path.split("__") if "__" in path else ("", path)
        (data[block] if block else data)[key] = value
    return data, hj.build(data, UNITS)


def volumes(nodes, cells):
    """Volume of hexahedra or wedges, from tetrahedra about their centre; one that is turned
    inside out gives a negative part."""
    p = nodes[cells - 1]
    n = cells.shape[1] // 2
    centre = p.mean(axis=1)
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    faces += [[i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)]
    total = np.zeros(len(cells))
    for f in faces:
        for a, b in zip(f[1:-1], f[2:], strict=True):
            u, v, w = p[:, f[0]] - centre, p[:, a] - centre, p[:, b] - centre
            total += np.einsum("ij,ij->i", u, np.cross(v, w)) / 6
    return total


MESHES = {
    "T": (Tube(200, 200, 8, 16), [Leg(Tube(150, 150, 5, 10), 90, fillet=5)]),
    "Y": (Tube(200, 200, 8, 16), [Leg(Tube(120, 120, 5, 10), 45, fillet=5)]),
    "round": (Tube.round(250, 10), [Leg(Tube.round(150, 6), 60, fillet=6)]),
    "X": (Tube(200, 150, 6, 12), [Leg(Tube.round(100, 5), 60, fillet=5),
                                  Leg(Tube.round(100, 5), 60, face=-1, lean=-1, fillet=5)]),
    "K": (Tube(200, 200, 8, 16), [Leg(Tube(120, 120, 5, 10), 45, lean=-1, x=-97.0, fillet=5),
                                  Leg(Tube(120, 120, 5, 10), 45, x=97.0, fillet=5)]),
    "round K": (Tube.round(250, 10), [Leg(Tube.round(120, 6), 90, x=-85.0, fillet=6),
                                      Leg(Tube.round(120, 6), 50, x=105.0, fillet=6)]),
    "matched": (Tube(150, 150, 6, 14), [Leg(Tube(150, 150, 6, 14), 90)]),
}


@pytest.mark.parametrize("name", MESHES)
def test_mesh_fills_the_tubes(name):
    chord, legs = MESHES[name]
    m = build_mesh(chord, legs, (-400, 400), 9.0)
    parts = [m.chord, m.chord_wedges, *(b.cells.reshape(-1, 8) for b in m.branches),
             *(b.welds for b in m.branches if len(b.welds))]
    for cells in parts:
        assert (volumes(m.nodes, cells) > 0).all()

    def area(t: Tube) -> float:
        inner = Tube(t.depth - 2 * t.t, t.width - 2 * t.t, t.t, max(t.radius - t.t, 0.0))
        return (t.depth * t.width - (4 - math.pi) * t.radius ** 2
                - inner.depth * inner.width + (4 - math.pi) * inner.radius ** 2)

    solid = volumes(m.nodes, m.chord).sum() + volumes(m.nodes, m.chord_wedges).sum()
    assert solid == pytest.approx(800 * area(chord), rel=0.04)  # corners are chords of arcs
    for b, leg in zip(m.branches, legs, strict=True):
        # the branch shares its nodes with the chord and stands on its surface
        foot = m.nodes[b.outer[0] - 1]
        assert set(b.outer[0]) <= set(m.outer)
        assert foot[:, 0].max() - foot[:, 0].min() == pytest.approx(
            leg.tube.depth / math.sin(math.radians(leg.angle)), rel=0.05)
        assert leg.face * foot[:, 2].min() > 0


def test_side_walls_start_with_a_bow():
    m = hf.build_model(joint()[1])
    side = hf.tube_of(joint()[1].chord).side
    y = np.abs(m.nodes[m.outer - 1, 1]).max()
    assert y - joint()[1].B / 2 == pytest.approx(2 * side / 200, rel=0.05)


def test_loads_are_in_balance():
    """The loads of the model and the forces that the engine gives on the right of the chord
    add up to nothing."""
    _, j = joint()
    pair = (BranchForces(-100e3, 5e6, 3e6),)
    left = ChordForces(-200e3, 8e6, 30e3)
    forces = JointForces(pair, left, chord_side_forces(j, pair, left, opposite=20e3), 20e3)
    m = hf.build_model(j)
    num = hf.numbering(m)
    where = {num.left[0]: (m.ends[0], 0.0, 0.0)}
    where |= {r: b.centre for b, (r, _) in zip(m.branches, num.branches, strict=True)}
    total, moment = np.zeros(3), np.zeros(3)
    for node, dof, value in hf._loads(m, num, forces, 0, 1.0):
        v = np.eye(3)[dof - 1] * value
        if node in (num.left[1], *(rot for _, rot in num.branches)):
            moment += v
        else:
            total += v
            moment += np.cross(where.get(node, m.nodes[min(node, len(m.nodes)) - 1]), v)
    right = forces.right
    # the section on the right pulls with N, and carries V and M at the joint
    assert total == pytest.approx([-right.N, 0.0, right.V], abs=1.0)
    assert moment[1] == pytest.approx(right.M, abs=2e3)
    assert moment[0] == pytest.approx(3e6, abs=2e3)


ROUND_K = {"chord__section": "HSS8.625X0.322", "branch_1__section": "HSS4.500X0.237",
           "branch_1__weld": "develop"}


@pytest.mark.parametrize("changes", [
    {}, {"noding__overlap": 25.0}, {"noding__overlap": 100.0}, {"noding__overlapping": "1"},
    {"branch_2__same": False, "branch_2__section": "HSS4X4X1/4", "branch_2__angle": 60.0},
    ROUND_K, {"branch_1__section": "HSS4.500X0.237", "branch_1__weld": "develop"}])
def test_overlapping_branch_ends_on_the_other_one(changes):
    data = hj.new_connection("N", "tube_joint_k_overlap")
    for key, value in changes.items():
        block, _, name = key.partition("__")
        data[block][name] = value
    j = hj.build(data, UNITS)
    m = hf.build_model(j, fast=True)
    over, under = m.branches[j.overlapping], m.branches[1 - j.overlapping]
    for cells in (m.chord, m.chord_wedges, *(b.cells.reshape(-1, 8) for b in m.branches),
                  *(b.welds for b in m.branches if len(b.welds))):
        assert (volumes(m.nodes, cells) > 0).all()
    # its foot is tied, node by node, to points of the surfaces of the other parts
    tied = {n for n, _, _ in m.ties}
    assert len(tied) == len(m.ties)
    assert tied == set(over.outer[0]) | set(over.inner[0]) | set(over.toe)
    ground = set(m.outer) | set(under.outer.ravel()) | set(under.toe)
    for node, held, weight in m.ties:
        assert set(held) <= ground and sum(weight) == pytest.approx(1.0)
        assert min(weight) > -1e-5
        assert np.array(weight) @ m.nodes[np.array(held) - 1] == pytest.approx(
            m.nodes[node - 1], abs=1e-3)
    assert len(under.on_chord) == under.outer.shape[1]
    share = len(over.on_chord) / over.outer.shape[1]
    assert share == 0 if j.overlap > 99 else 0.2 < share < 0.8
    # the highest point of the foot, where the line of the branch meets the face of the other
    if not j.is_round and not j.branches[0].is_round:
        a, b = j.branches[j.overlapping], j.branches[1 - j.overlapping]
        rise = -j.gap * a.sin * b.sin / math.sin(a.theta + b.theta)
        assert m.nodes[over.outer[0] - 1, 2].max() - j.H / 2 == pytest.approx(rise, rel=0.03)


def test_deck_of_an_overlapped_joint(tmp_path):
    data, j = joint("tube_joint_k_overlap")
    m = hf.build_model(j, fast=True)
    combo = hj.combinations(data, UNITS)[-1]
    text = hf.write_deck(tmp_path / "a.inp", m, hf.steels(j),
                         forces=combo.forces(j, False)).read_text()
    assert text.count("*EQUATION") == 1
    lines = text.split("*EQUATION\n")[1].split("*NSET")[0].split("\n")
    assert sum("-1.0" in line for line in lines) == 3 * len(m.ties)
    assert hf.noding(m) == pytest.approx(j.eccentricity) and j.eccentricity < 0


def test_indentation_of_a_foot_on_the_other_branch():
    """The foot of the overlapping branch counts only where it is on the chord."""
    _, j = joint("tube_joint_k_overlap", noding__overlap=100.0)
    m = hf.build_model(j, fast=True)
    axis = {int(i): np.zeros(3) for i in hf._axis_nodes(m)}
    feet = {int(i): np.array([0.0, 0.0, -2.0]) for b in m.branches for i in b.outer[0]}
    motion, deepest = hf.foot_motion(m, feet, axis)
    assert motion[0] == pytest.approx((-2.0, 0.0, 0.0), abs=1e-6)
    assert deepest == pytest.approx([2.0, 0.0])


@pytest.mark.parametrize("included", [False, True])
def test_moment_of_the_eccentricity(included):
    """The axes of a K joint cross below the axis of the chord: the loads give the moment of
    the eccentricity, all of it on the right when M0 has its part and in halves otherwise."""
    data, j = joint("tube_joint_k_gap")
    assert j.eccentricity > 10
    combo = hj.combinations(data, UNITS)[-1]
    forces = combo.forces(j, included)
    m = hf.build_model(j, fast=True)
    assert hf.noding(m) == pytest.approx(j.eccentricity)
    toes = [m.nodes[b.outer[0] - 1, 0] for b in m.branches]
    assert toes[1].min() - toes[0].max() == pytest.approx(j.gap, abs=0.1)
    num = hf.numbering(m)
    where = {num.left[0]: (m.ends[0], 0.0, 0.0)}
    where |= {r: b.centre for b, (r, _) in zip(m.branches, num.branches, strict=True)}
    total, moment = np.zeros(3), 0.0
    for node, dof, value in hf._loads(m, num, forces, 0, 1.0):
        v = np.eye(3)[dof - 1] * value
        if node in where:
            total += v
            moment += np.cross(where[node], v)[1]
        else:
            moment += v[1]
    whole = j.eccentricity * (forces.right.N - forces.left.N)
    assert total == pytest.approx([-forces.right.N, 0.0, 0.0], abs=1.0)
    assert moment == pytest.approx(whole if included else whole / 2, abs=2e3)


def test_fillets_share_a_small_gap():
    _, j = joint("tube_joint_k_gap", noding__gap="0.75 in")
    m = hf.build_model(j, fast=True)
    leg = m.legs[0].fillet
    assert 2 < leg < j.branches[0].weld.effective_throat * math.sqrt(2)
    toes = [m.nodes[b.toe - 1, 0] for b in m.branches]
    assert toes[1].min() - toes[0].max() == pytest.approx(j.t / 2, abs=0.1)


def test_curve_of_a_k_joint(tmp_path):
    """The first branch moves, the end of the other one is held and the chord takes no shear."""
    _, j = joint("tube_joint_k_gap", branch_2__same=False, branch_2__angle=60.0,
                 branch_2__section="HSS5X5X1/4")
    forces = hc._forces(j, hc.COMPRESSION, 100e3)
    assert forces.branches[1].N == pytest.approx(100e3 * math.sin(math.radians(45))
                                                 / math.sin(math.radians(60)))
    assert forces.right.V == pytest.approx(0.0, abs=1e-6)
    m = hf.build_model(j, fast=True)
    push = hc._push(j, m, hc.COMPRESSION)
    assert push.axial[0] < -2 * hc.REACH * j.B and push.axial[1] == 0.0
    text = hf.write_deck(tmp_path / "k.inp", m, hf.steels(j), push=push).read_text()
    num = hf.numbering(m)
    held = text.split("*STEP")[0].split("*BOUNDARY")[1].split()
    assert "".join(held) == f"{num.right[0]},1,2{num.right[1]},1,3"
    # the rest of the branch: 3 EI / (20 x 5 in), with I of the box without corners
    box = (127 ** 4 - (127 - 2 * m.legs[0].tube.t) ** 4) / 12
    assert hf.rest_stiffness(m.legs[0].tube) == pytest.approx(3 * 200e3 * box / 2540, rel=0.01)
    assert text.count("TYPE=SPRING1") == 2 and text.count("*TRANSFORM") == 2


def test_deck_with_an_open_end(tmp_path):
    _, j = joint(chord__end_distance="3 in")
    pair = (BranchForces(-100e3),)
    left = ChordForces(0.0, 0.0, 0.0)
    right = chord_side_forces(j, pair, left)
    assert hf.open_side(j, JointForces(pair, left, right)) == -1
    left = ChordForces(-right.N, 0.0, -right.V)
    forces = JointForces(pair, left, chord_side_forces(j, pair, left))
    assert hf.open_side(j, forces) == 1
    m = hf.build_model(j, end=1)
    toe = m.nodes[m.branches[0].toe - 1, 0].max()
    assert m.ends[1] - toe == pytest.approx(76.2, abs=1.5)
    text = hf.write_deck(tmp_path / "a.inp", m, hf.steels(j), forces=forces, end=1).read_text()
    assert "*RIGID BODY, NSET=LEFT" in text and "NSET=RIGHT" not in text


def test_branch_as_wide_as_the_chord_has_no_fillet():
    _, wide = joint(branch_1__section="HSS8X8X1/4")
    _, narrow = joint()
    assert hf.legs_of(wide)[0].fillet == 0.0
    assert hf.legs_of(narrow)[0].fillet == pytest.approx(7.94, abs=0.02)


def test_indentation_does_not_count_the_motion_of_the_chord():
    """A joint that moves and turns as a whole does not sink; its foot may."""
    m = hf.build_model(joint("tube_joint_x")[1])

    def moved(ids, extra=0.0):
        return {int(i): np.array([0.0, 0.0, 3.0 + 0.01 * m.nodes[i - 1, 0]
                                  - 0.02 * m.nodes[i - 1, 1] + extra]) for i in ids}

    axis = moved(hf._axis_nodes(m))
    feet = moved(m.branches[0].outer[0], -2.0) | moved(m.branches[1].outer[0], 1.5)
    rows, deepest = hf.foot_motion(m, feet, axis)
    assert rows[0] == pytest.approx((-2.0, 0.0, 0.0), abs=1e-9)
    assert rows[1] == pytest.approx((-1.5, 0.0, 0.0), abs=1e-9)  # into the lower face
    assert deepest == pytest.approx([2.0, 1.5])


def test_weld_force_from_a_uniform_stress():
    m = hf.build_model(joint(branch_1__angle=90.0)[1])
    b = m.branches[0]
    stress = np.zeros((len(b.outer[0]), 6))
    stress[:, 2] = 100.0
    normal, shear = hf.weld_forces(m, 0, stress)
    # per length of the outside of the wall, which is longer than its middle at the corners
    assert normal == pytest.approx(100 * m.legs[0].tube.t, rel=0.05)
    assert normal < 100 * m.legs[0].tube.t
    assert shear == pytest.approx(0.0, abs=1.0)


def test_asd_weld_forces_and_checks():
    _, j = joint()
    res = hf.HJFemResult(True, 1.0, [(-4.0, 0.0, 0.0)], [4.0],
                         {"chord": 0.02, "branch_1": 0.01}, [(900.0, 100.0)])
    lrfd = {c.id: c for c in hf.fem_checks(j, res, combo="A")}
    asd = {c.id: c for c in hf.fem_checks(j, res, combo="A", method=Method.ASD)}
    assert lrfd["hss_joint.fem_indentation.1"].ratio == pytest.approx(4.0 / (0.03 * 203.2))
    assert lrfd["hss_joint.fem_strain_chord"].ratio == pytest.approx(0.4)
    # 1.5 less force against Omega = 2.0 instead of phi = 0.75: the same ratio
    assert asd["hss_joint.fem_weld.1"].ratio == pytest.approx(
        lrfd["hss_joint.fem_weld.1"].ratio, rel=1e-3)
    stopped = hf.HJFemResult(False, 0.6, [(-9.0, 0.0, 0.0)], [9.0], res.peeq, res.welds)
    bad = [c.id for c in hf.fem_checks(j, stopped) if c.status.value == "ng"]
    assert bad == ["hss_joint.fem_convergence", "hss_joint.fem_indentation.1"]


def fake_side(j, combo, method=Method.LRFD, vtu=None):
    """A combination that did not carry its load, without CalculiX."""
    n = len(j.branches)
    peeq = {"chord": 0.07, **{f"branch_{i + 1}": 0.01 for i in range(n)}}
    res = hf.HJFemResult(False, 0.8, [(-9.0, 0.002, 0.001)] * n, [9.5] * n, peeq,
                         [(2500.0, 100.0)] * n, 12.0, 20)
    return hf.HJFemSide("unión", combo, res, hf.build_model(j, fast=True),
                        hf.fem_checks(j, res, combo=combo, method=method), vtu)


@pytest.mark.parametrize("kind", ["tube_joint_ty", "tube_joint_x"])
def test_report_with_results(tmp_path, kind):
    data, j = joint(kind, combinations={"methods": ["ASD"]})
    results = hj.run(data, UNITS)
    last = results.combos[-1]
    last.fem = [fake_side(j, last.combo.name, Method.ASD, tmp_path / "x.vtu")]
    assert not results.ok and last.governs == "FEM"
    page = hj.report_html(data, results, UNITS, {}, fem_figures={
        "": [("Modelo", "fem_modelo.png")], "x.vtu": [("Esfuerzo", "a.png")]})
    for text in ("Modelo CalculiX", "llegó al 80 % de la carga", "cargas por 1.5", "a.png",
                 "Verificaciones con demandas del FEM", "no se resolvió con CalculiX",
                 "Aumente el espesor del cordón", "9.5 mm (4.68 % B)"):
        assert text in page, text
    assert "Perfiles que cumplen" not in page  # the analytic checks pass as they are


def test_runs_of_the_curves():
    data, _ = joint()
    assert hj.curve_runs(data, UNITS) == [hc.COMPRESSION, hc.IN_PLANE, hc.OUT_OF_PLANE]
    data["cases"].append({"name": "W", "type": "W", "N1": "300 kN"})
    assert hj.curve_runs(data, UNITS)[:2] == [hc.COMPRESSION, hc.TENSION]
    data["branch_1"].update(section="HSS4.000X0.250", weld="develop")
    assert hj.curve_runs(data, UNITS) == [hc.COMPRESSION, hc.TENSION]  # no moments in K4
    data["curves"] = False
    assert hj.curve_runs(data, UNITS) == []
    assert hj.curve_runs(hj.new_connection("K", "tube_joint_k_gap"), UNITS) == [hc.COMPRESSION]
    assert hj.curve_runs(hj.new_connection("K", "tube_joint_k_overlap"), UNITS) == \
        [hc.COMPRESSION]


def test_marks_of_a_curve(tmp_path):
    points = [(0.0, 0.0), (1.0, 100e3), (4.0, 200e3), (8.0, 240e3), (12.0, 250e3)]
    c = hc.HJCurve(hc.COMPRESSION, points, [x / 200 for x, _ in points],
                   [0.0, 0.0, 0.01, 0.03, 0.04], 180e3, 1e12, True)
    assert c.at(c.service_mark) == pytest.approx((2.0, 133.3e3), rel=1e-3)
    assert (c.x_u, c.y_u) == pytest.approx((6.0, 220e3))
    assert c.limit == "indentación de 3 % del ancho del cordón"
    c.strain = [0.0, 0.0, 0.05, 0.07, 0.08]
    assert c.y_u == pytest.approx(200e3)
    assert c.limit == "deformación plástica límite"
    figures = hc.curve_figures([c], tmp_path)
    assert (tmp_path / figures[hc.COMPRESSION]).exists()
    blocks = hc.curve_blocks([c], UNITS, figures)
    assert blocks[0][0] == "h2" and any(b[0] == "figs" for b in blocks)


def test_code_strength_of_one_force():
    """The force that takes the walls of the joint to their design strength."""
    _, j = joint(branch_1__angle=90.0)
    value = hc.code_strength(j, hc.COMPRESSION)
    # yield line of the face: Design Guide 24, Table 9-2, without stress in the chord
    beta, t, Fy = j.beta(0), j.t, j.Fy
    line = Fy * t ** 2 * (2 * beta / (1 - beta) + 4 / math.sqrt(1 - beta))
    assert value == pytest.approx(line, rel=0.01)
    assert hc.code_strength(j, hc.IN_PLANE) > 0


# ---------------------------------------------------------------------------- CalculiX
@ccx
@pytest.mark.ccx
def test_template_carries_its_loads(tmp_path):
    data, j = joint()
    combo = hj.combinations(data, UNITS)[1]
    side = hf.solve_combination(j, combo, tmp_path, fast=True, included=False)[0]
    r = side.results
    assert r.converged and side.vtu is not None and side.vtu.exists()
    assert all(c.status.value == "ok" for c in side.checks)
    assert -1.0 < r.indentation[0][0] < -0.1
    # the wall above the weld carries the force of the branch
    stress = hf.read_foot_stress(tmp_path / "LRFD-2.dat", "FOOT1")[-1]
    b = side.model.branches[0]
    force = hf.ring_forces(side.model, 0, stress).sum(axis=0)
    N1 = combo.values["N1"]
    assert force == pytest.approx([N1 * b.axis[0], 0.0, N1 * b.axis[1]], rel=0.06, abs=100.0)


@ccx
@pytest.mark.ccx
def test_gapped_k_joint_carries_its_loads(tmp_path):
    """One branch pushes and the other pulls: the face sinks under the first one and rises
    under the other by about the same."""
    data, j = joint("tube_joint_k_gap")
    combo = hj.combinations(data, UNITS)[-1]
    side = hf.solve_combination(j, combo, tmp_path, fast=True, included=False)[0]
    r = side.results
    assert r.converged and all(c.status.value == "ok" for c in side.checks)
    down, up = r.indentation[0][0], r.indentation[1][0]
    assert -1.0 < down < -0.1 and up == pytest.approx(-down, rel=0.2)
    for i, name in enumerate(("N1", "N2")):
        stress = hf.read_foot_stress(tmp_path / f"{combo.name}.dat", f"FOOT{i + 1}")[-1]
        force = hf.ring_forces(side.model, i, stress).sum(axis=0)
        d, N = side.model.branches[i].axis, combo.values[name]
        assert force == pytest.approx([N * d[0], 0.0, N * d[1]], rel=0.08, abs=1e3)


@ccx
@pytest.mark.ccx
def test_overlapped_k_joint_carries_its_loads(tmp_path):
    """The overlapping branch passes its whole force; the foot of the other one only takes to
    the chord what the first did not leave in it."""
    data, j = joint("tube_joint_k_overlap")
    combo = hj.combinations(data, UNITS)[-1]
    side = hf.solve_combination(j, combo, tmp_path, fast=True, included=False)[0]
    assert side.results.converged and all(c.status.value == "ok" for c in side.checks)
    i, m = j.overlapping, side.model
    total = []
    for k in range(2):
        stress = hf.read_foot_stress(tmp_path / f"{combo.name}.dat", f"FOOT{k + 1}")[-1]
        total.append(hf.ring_forces(m, k, stress).sum(axis=0))
    d, N = m.branches[i].axis, combo.values[f"N{i + 1}"]
    assert total[i] == pytest.approx([N * d[0], 0.0, N * d[1]], rel=0.08, abs=1e3)
    assert np.linalg.norm(total[1 - i]) < 1.2 * abs(combo.values[f"N{2 - i}"])


@ccx
@pytest.mark.ccx
def test_thick_t_joint_of_a_published_test(tmp_path):
    """TC.2.A of Jehlicka and Wald (2023): 100x100x8 chord on a bed, 60x60x6 branch welded
    without fillet; 278.8 kN at an indentation of 3 %, and 298.9 kN in their model."""
    m = build_mesh(Tube(100, 100, 8, 20), [Leg(Tube(60, 60, 6, 12), 90, length=150)],
                   (-250, 250), 8.0, bow=hf.BOW)
    m.near, m.near_wedges = np.ones(len(m.chord), bool), np.ones(len(m.chord_wedges), bool)

    def steel(Fy, Fu, E, curve):
        return Steel(Fy, Fu, E=E, curve=curve)

    chord = steel(372, 516, 192e3, ((372, 0), (392.5, 0.004), (430, 0.01), (465.7, 0.02),
                                    (498.5, 0.035), (521.2, 0.05), (569.2, 0.1), (656, 0.3)))
    branch = steel(434, 489, 208e3, ((434, 0), (450, 0.01), (480, 0.03), (505, 0.06),
                                     (525, 0.1), (560, 0.3)))
    inp = hf.write_deck(tmp_path / "t.inp", m, [chord, branch],
                        push=hf.Push(axial=(-5.0,)), initial=0.05, max_increment=0.1)
    # the chord lies on a rigid bed
    bed = np.setdiff1d(m.outer[m.nodes[m.outer - 1, 2] < -50 + 1e-3],
                       np.concatenate([m.left, m.right]))
    text = inp.read_text()
    inp.write_text(text.replace("*STEP,", "*BOUNDARY\n" + "".join(f"{n}, 3, 3\n" for n in bed)
                                + "*STEP,", 1))
    from openfemconex.results import read_dat_history
    from openfemconex.runner import run_ccx

    assert run_ccx(inp).converged
    dat = inp.with_suffix(".dat")
    ref = hf.numbering(m).branches[0][0]
    x, y = [0.0], [0.0]
    for (_, f), (_, a), (_, r) in zip(*(read_dat_history(dat, k) for k in (
            "displacements/FEET", "displacements/AXIS", "forces/ENDS")), strict=True):
        x.append(hf.foot_motion(m, f, a)[1][0])
        y.append(abs(r[ref][2]) / 1e3)
    assert float(np.interp(3.0, x, y)) == pytest.approx(298.9, rel=0.10)
