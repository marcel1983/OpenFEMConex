# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the truss joints with a gusset: mesh, statics, deck, curves, report."""

import json
import math
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from openconex.connections.bracing.brace import BraceKind, Gusset, section_of
from openconex.connections.truss.gusset_joint import (
    ChordForces,
    GussetJoint,
    GussetJointForces,
    HSSChord,
    JointMember,
    check_gusset_joint,
    chord_right,
    edge_forces,
    node_moment,
)
from openconex.core.loads import Method
from openconex.core.materials import SteelGrade
from openconex.core.model import HSSShape
from openconex.units import UnitSystem

from openfemconex import ar_fem, gj_curves, gj_fem, gj_mesh
from openfemconex import gusset_joint_project as gj
from openfemconex.ar_fem import CJP
from openfemconex.hj_fem import tube_of

UNITS = UnitSystem()
EXAMPLE = Path(__file__).parents[1] / "examples" / "nudos_armadura_cartela.ocnx"
JOINTS = ("NC-1", "NC-2", "NC-3", "NC-4", "NC-5", "NC-6", "NC-7")
needs_ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
FORCES = GussetJointForces(300e3, 0.0, -250e3, ChordForces(400e3, 5e6, 20e3), load_normal=-30e3,
                           load_axial=10e3)
CUBE = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                 [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) / 8.0


def example(name):
    connections = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    return next(c for c in connections if c["name"].startswith(name))


def data(kind="plate_joint_angles", config="k", **blocks):
    out = gj.new_connection("NC-1", kind, config)
    for key, value in blocks.items():
        out[key].update(value)
    return out


def joint(*args, **blocks):
    return gj.build(data(*args, **blocks), UNITS)


def volume(m, part):
    x = m.nodes[part.cells - 1]
    return 8.0 * np.linalg.det(np.einsum("na,enb->eab", CUBE, x)).sum()


# ------------------------------------------------------------------------- mesh
@pytest.mark.parametrize("name", JOINTS)
def test_mesh(name):
    j = gj.build(example(name), UNITS)
    m = gj_mesh.build_model(j, fast=True)
    assert set(m.brace_ends) == set(m.brace_axes) == set(j.members)
    for part in m.parts:
        x = m.nodes[part.cells - 1]
        assert (np.linalg.det(np.einsum("na,enb->eab", CUBE, x)) > 0.0).all(), part.name
    for side, (ex, ez) in m.brace_axes.items():
        assert ez > 0 and math.hypot(ex, ez) == pytest.approx(1.0)
        assert ex == pytest.approx(0.0, abs=1e-9) if side == "middle" else \
            (ex > 0) == (side == "right")
    # the length of the segment is that of the parts of the chord, with its area
    chord = sum(volume(m, p) for p in m.parts if p.kind == "beam")
    lo, hi = m.beam_x
    if isinstance(j.chord, HSSChord):
        tube = tube_of(j.chord.shape)
        area = tube.t * (tube.perimeter - math.pi * tube.t)
    else:
        area = j.chord.area
    assert chord == pytest.approx(area * (hi - lo), rel=0.05)
    groups = {w.group for w in m.welds} | {b.group for b in m.bolts}
    assert {"NC-2": "chord.bolts", "NC-3": CJP, "NC-4": CJP}.get(name, "chord.weld") in groups
    assert {f"{side}.brace" for side in j.members} <= groups


def test_axis_of_the_chord_and_ends_of_the_members():
    j = gj.build(example("NC-4"), UNITS)
    m = gj_mesh.build_model(j, fast=True)
    # the weights give the motion of the axis of the chord at the node
    xyz = sum(w * m.nodes[i - 1] for i, w in m.axis)
    assert xyz == pytest.approx([0.0, 0.0, 0.0], abs=1e-6)
    assert sum(w for _, w in m.axis) == pytest.approx(1.0)
    # each member is loaded on its centroidal axis: through the point the engine takes
    for side, (x, _, z) in m.brace_points.items():
        ex, ez = m.brace_axes[side]
        # distance from the axis of the chord at the node to the line of the force
        arm = x * ez - z * ex
        one = GussetJointForces(**{side: 1.0})
        assert arm == pytest.approx(node_moment(j, one), abs=0.6), side


def test_fillets_of_the_angles_and_of_the_chord():
    j = joint(left={"weld_heel": "6 in", "weld_toe": "4 in", "weld_end": True},
              chord={"heel_length": "8 in", "recess": "1/4 in"})
    m = gj_mesh.build_model(j, fast=True)
    lines = [w for w in m.welds if w.group == "left.brace"]
    assert len(lines) == 6  # heel, toe and end of each of the two angles
    lengths = sorted(round(w.lengths.sum() / 25.4, 1) for w in lines)
    assert lengths[2:] == [4.0, 4.0, 6.0, 6.0] and lengths[1] <= 4.0
    chord = [w for w in m.welds if w.group == "chord.weld"]
    assert sorted(round(w.lengths.sum()) for w in chord) == sorted(
        round(v) for v in (203.2, 203.2, j.length, j.length))
    assert {round(p) for w in chord for p in w.position} >= {round(j.middle_edge)}


@pytest.mark.parametrize("through", [False, True])
def test_chord_of_a_tube(through):
    j = joint("plate_joint_hss", chord={"through": through})
    m = gj_mesh.build_model(j, fast=True)
    chord, half = j.chord, j.thickness / 2
    tube = next(p for p in m.parts if p.kind == "beam")
    x = m.nodes[np.unique(tube.cells) - 1]
    assert np.abs(x[:, 1]).max() == pytest.approx(chord.shape.width / 2)
    assert np.abs(x[:, 2]).max() == pytest.approx(chord.e)
    # one fillet on each side of the gusset, on one face or on both, in all of its length
    lines = [w for w in m.welds if w.group == "chord.weld"]
    assert len(lines) == (4 if through else 2)
    for w in lines:
        assert w.lengths.sum() == pytest.approx(j.length)
        at = m.nodes[[a - 1 for a, _ in w.pairs]]
        assert np.abs(at[:, 1]) == pytest.approx(half)
        assert np.abs(at[:, 2]) == pytest.approx(chord.e)
    plate = m.nodes[np.unique(m.parts[0].cells) - 1]
    assert plate[:, 2].min() == pytest.approx(chord.e - gj.inside_depth(j))
    # the rows of the face: middle of the face and of the two sides
    rows = m.nodes[m.face - 1]
    assert np.abs(rows[:, 0, 2]) == pytest.approx(chord.e)
    assert rows[:, 0, 1] == pytest.approx(0.0, abs=1e-6)
    assert rows[:, 1, 1] == pytest.approx(-rows[:, 2, 1]) and rows[:, 1:, 2] == pytest.approx(
        0.0, abs=1e-3)
    u = {int(i): (0.0, 0.0, -1.0) for i in m.face.ravel()}
    assert gj_fem.indentation(u, m) == 0.0
    assert gj_fem.indentation({**u, int(m.face[0, 0]): (0.0, 0.0, -3.0)}, m) == 2.0


def test_a_tube_that_ends_next_to_the_gusset(tmp_path):
    j = joint("plate_joint_hss", chord={"end_distance": "4 in"})
    assert j.chord.end == pytest.approx(101.6)
    f = GussetJointForces(left=300e3, right=-250e3)
    assert gj_fem.open_end(j, replace(f, chord=ChordForces(400e3, 0.0, 0.0))) == 0
    side = gj_fem.open_end(j, f)  # the chord has no forces at its left
    assert side == -1
    m = gj_mesh.build_model(j, fast=True, open_end=side)
    assert m.beam_x[0] == pytest.approx(-j.left_edge - 101.6)
    text = gj_fem.write_inp(tmp_path / "m.inp", m, j, f).read_text()
    held = gj_fem.numbering(m).right
    assert "CHORDLEFT" not in text and f"{held[0]}, 1, 3\n{held[1]}, 1, 3\n" in text


def test_the_pair_of_forces_across_the_gusset_does_not_load_its_fillets():
    m = gj_mesh.build_model(joint("plate_joint_hss"), fast=True)
    a, b = (w for w in m.welds if w.group == "chord.weld")
    u = {i: (0.0, 1e-3, 0.0) for i, _ in a.pairs} | {i: (0.0, -1e-3, 0.0) for i, _ in b.pairs}
    assert gj_fem.chord_weld_line(u, m, a) == pytest.approx((0.0, 0.0), abs=1e-6)
    u |= {i: (0.0, 1e-3, 0.0) for i, _ in b.pairs}
    assert gj_fem.chord_weld_line(u, m, a)[0] > 0.0


def test_a_single_angle_bows_to_its_side():
    j = gj.build(example("NC-4"), UNITS)
    assert gj_mesh.imperfection(j) == -2.0
    assert gj_mesh.imperfection(gj.build(example("NC-3"), UNITS)) == 2.0


# ------------------------------------------------------------------------- statics and deck
def test_forces_at_the_cuts():
    """The free body of the segment is in equilibrium with the shear of the data at its left."""
    j = joint(gusset={"work_point": "1 in"})
    cuts = (-700.0, 900.0)
    left, right, axial = gj_fem.cut_forces(j, FORCES, cuts)
    e, after = edge_forces(j, FORCES), chord_right(j, FORCES)
    assert axial == pytest.approx(FORCES.chord.N - e.V - FORCES.load_axial)
    # moments about the node, counter-clockwise: members, shears and moments of the cuts
    M = node_moment(j, FORCES) + cuts[0] * FORCES.chord.V - cuts[1] * after.V - left + right
    assert abs(node_moment(j, FORCES)) > 1e5
    assert M == pytest.approx(0.0, abs=1.0)


def test_deck(tmp_path):
    j = joint()
    m = gj_mesh.build_model(j, fast=True)
    text = gj_fem.write_inp(tmp_path / "m.inp", m, j, FORCES).read_text()
    for word in ("NLGEOM", "*EQUATION", "SPRING2", "TYPE=C3D8I", "*PLASTIC", "NSET=CHORDAXIS"):
        assert word in text, word
    num = gj_fem.numbering(m)
    rows = [line.split(",") for line in text.split("*CLOAD\n")[1].split("*")[0].splitlines()]
    loads = {(int(i), int(d)): float(v) for i, d, v in rows}
    assert loads[num.braces["left"][2], 1] == pytest.approx(300e3)
    assert loads[num.braces["right"][2], 1] == pytest.approx(-250e3)
    nodes = [i for i, _ in m.axis]
    assert sum(loads[i, 3] for i in nodes) == pytest.approx(-30e3, rel=1e-4)
    assert sum(loads[i, 1] for i in nodes) == pytest.approx(10e3, rel=1e-4)
    push = gj_fem.Push({"left": 8.0, "right": -8.0})
    text = gj_fem.write_inp(tmp_path / "p.inp", m, j, GussetJointForces(), push=push).read_text()
    assert "*CLOAD" not in text and f"{num.braces['right'][2]}, 1, 1, -8.0" in text


def test_a_post_does_not_give_an_equation_with_a_zero_first_term(tmp_path):
    j = joint("plate_joint_tee", "t")
    m = gj_mesh.build_model(j, fast=True)
    text = gj_fem.write_inp(tmp_path / "m.inp", m, j, GussetJointForces(middle=1e3)).read_text()
    ref, _, control = gj_fem.numbering(m).braces["middle"]
    assert f"{ref}, 3, 1.0000000000, {control}, 1, -1.0000000000" in text


def test_weld_of_the_chord_takes_its_shear_as_a_mean():
    """The elastic peak of a long fillet next to its loaded end is redistributed."""
    m = gj_mesh.build_model(joint(), fast=True)
    w = next(w for w in m.welds if w.group == "chord.weld")
    k, n = ar_fem.tie_stiffness(m), len(w.pairs)
    grow = 2 * np.arange(n) / (n - 1)  # all of the force towards one end, of mean 1
    u = {a: (1e-4 * grow[w.station[i]], 0.0, 0.0) for i, (a, _) in enumerate(w.pairs)}
    normal, shear = gj_fem.chord_weld_line(u, m, w)
    assert normal == pytest.approx(0.0, abs=1e-6)
    assert shear == pytest.approx(k * 1e-4 * n / w.lengths.sum(), rel=1e-6)
    assert ar_fem.weld_line(u, m, w)[1] > 1.5 * shear


# ------------------------------------------------------------------------- curves
def test_runs_of_the_curves():
    keys = {n: gj_curves.runs(gj.build(example(n), UNITS)) for n in JOINTS}
    assert keys["NC-1"] == {"left.tension": {"left": 1.0, "right": -1.0}}
    assert set(keys["NC-3"]) == {"middle.tension", "right.tension"}
    assert keys["NC-4"]["right.tension"] == {"right": 1.0, "left": -1.0}  # the post is free
    assert gj_curves.runs(joint("plate_joint_tee", "t")) == {
        "middle.tension": {"middle": 1.0}, "middle.compression": {"middle": -1.0}}
    assert len(gj_curves.runs(joint(right={"angle": 60.0}))) == 2
    d = example("NC-1")
    assert gj.curve_runs(d, gj.build(d, UNITS)) == ["left.tension"]
    assert gj.curve_runs({**d, "curves": False}, gj.build(d, UNITS)) == []


def curves():
    points = [(0.0, 0.0), (0.5, 700e3), (1.0, 1200e3), (1.5, 1400e3)]
    base = gj_curves.GJCurve("left.tension", points, [0.0] * 4, [0, .5, .9, 1.1], 1400e3, True,
                             sideways=[0.0, 0.1, 0.2, 0.3])
    return [base, replace(base, key="right.compression", converged=False)]


def test_a_curve_ends_where_the_face_of_the_tube_has_moved_too_much():
    c = replace(curves()[0], face=[0.0, 0.4, 0.8, 1.2])
    assert c.y_u == pytest.approx(1300e3)  # the fillet comes before
    c = replace(c, face=[0.0, 0.9, 1.1, 1.5])
    assert c.limit == "indentación de 3 % del ancho del cordón"
    assert c.y_u == pytest.approx(950e3) and c.x_u == pytest.approx(0.75)


def test_curve_figures(tmp_path):
    files = gj_curves.curve_figures(curves(), tmp_path, UNITS)
    assert files == {"left": "curva_left.png", "right": "curva_right.png"}
    assert all((tmp_path / f).stat().st_size > 5000 for f in files.values())


# ------------------------------------------------------------------------- report
def fake_side(j, combo, tmp_path):
    """A combination that did not carry its load, without CalculiX."""
    m = gj_mesh.build_model(j, fast=True)
    e = edge_forces(j, FORCES)
    res = gj_fem.GJFemResult(
        indentation=10.0,
        converged=False, fraction=0.8,
        bolts={b.group: [(1e4, 9.0, 0.0)] for b in m.bolts},
        interfaces={"chord": {"N": e.N, "V": e.V, "M": e.M}},
        welds={w.group: (300.0, 1400.0) for w in m.welds if w.group != CJP},
        peeq={"beam": 0.06, "joint.gusset": 0.07, **{f"{s}.brace": 0.08 for s in j.members}},
        sideways=dict.fromkeys(j.members, 0.1), axial=dict.fromkeys(j.members, 1.0))
    checks = gj_fem.fem_checks(j, res, m, combo=combo, method=Method.LRFD)
    return ar_fem.ARFemSide("", combo, res, m, checks, vtu=tmp_path / "x.vtu")


def test_checks_have_a_title_and_an_advice(tmp_path):
    from openfemconex.gusset_joint_advice import advice_for
    from openfemconex.report import check_title

    seen = {}
    for j in (gj.build(example("NC-2"), UNITS), joint(),
              joint("plate_joint_tee", chord={"throat": "1/4 in"}), joint("plate_joint_hss")):
        seen |= {c.id: c for c in fake_side(j, "LRFD-2", tmp_path).checks}
    assert {"gusset_joint.fem_chord_weld", "gusset_joint.fem_chord_bolt",
            "gusset_joint.left.fem_brace_weld", "gusset_joint.right.fem_brace_bolt",
            "gusset_joint.fem_gusset_strain", "gusset_joint.fem_chord_strain",
            "gusset_joint.fem_chord_indentation",
            "gusset_joint.left.fem_brace_strain", "gusset_joint.fem_converged"} == {
                i for i in seen if ".right." not in i or "bolt" in i} - {
                    "gusset_joint.left.fem_brace_bolt"}
    for check in seen.values():
        assert check.status.value == "ng", check.id
        assert "FEM" in check_title(check), check.id
        assert "Revise los datos" not in advice_for(check.id), check.id


def test_groove_weld_takes_the_strength_of_its_throat(tmp_path):
    j = joint("plate_joint_tee", chord={"throat": "1/4 in"})
    check = next(c for c in fake_side(j, "LRFD-2", tmp_path).checks
                 if c.id == "gusset_joint.fem_chord_weld")
    assert check.demand == pytest.approx(math.hypot(300, 1400))
    assert check.capacity == pytest.approx(0.75 * 0.6 * 70 * 6.894757 * 6.35, rel=1e-3)


def test_report_with_results_and_curves(tmp_path):
    d = data()
    results = gj.run(d, UNITS)
    assert results.ok and "Cálculo analítico." in gj.report_html(d, results, UNITS, {})
    combo = results.combos[-1]
    combo.fem = [fake_side(gj.build(d, UNITS), combo.combo.name, tmp_path)]
    results.curves = curves()
    assert not results.ok  # one of the two methods is enough to fail
    page = gj.report_html(d, results, UNITS, {}, fem_figures={
        "": [("Modelo", "fem_modelo.png")], "x.vtu": [("Esfuerzo", "a.png")],
        "curves": {"left": "curva_left.png"}})
    for text in ("Modelo CalculiX", "llegó al 80 % de la carga", "V, a lo largo del cordón",
                 "Verificaciones con demandas del FEM", "no se resolvió con CalculiX",
                 "Curvas fuerza-desplazamiento de las barras", "curva_left.png", "a.png",
                 "fem_modelo.png", "Aumente el espesor de la cartela o agrándela"):
        assert text in page, text
    assert page.index("Modelo CalculiX") < page.index("Verificaciones con demandas del FEM")


# ------------------------------------------------------------------------- with CalculiX
@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("name", JOINTS)
def test_the_chord_takes_what_statics_gives(tmp_path, name):
    d = example(name)
    j = gj.build(d, UNITS)
    combo = max(gj.combinations(d, UNITS), key=lambda c: max(map(abs, c.values.values())))
    side = gj_fem.solve_combination(j, combo, tmp_path, fast=True)[0]
    res = side.results
    assert res.converged
    size = max(abs(v) for v in combo.values.values())
    for key, statics, fem in gj_fem.interface_comparison(j, combo.forces(j), res):
        assert fem == pytest.approx(statics, abs=0.01 * size * (j.length if key == "M" else 1.0))
    assert all(c.ratio <= 1.0 for c in side.checks if c.applicable)
    assert side.vtu.exists()
    assert (res.indentation > 0.0) == isinstance(j.chord, HSSChord)


@pytest.mark.ccx
@needs_ccx
def test_a_thin_gusset_buckles_near_the_whitmore_strength(tmp_path):
    """Compression member on a 1/4 in gusset of A36: Whitmore section with Thornton's length
    and K = 0.65, with no safety factor."""
    member = {"section": "L5X3X1/2", "weld": "5/16 in", "weld_heel": "9 in", "weld_toe": "7 in"}
    j = joint("plate_joint_tee", chord={"section": "WT9X48.5"}, left=member,
              gusset={"thickness": "1/4 in", "grade": "ASTM A36"})
    curve = gj_curves.solve_run(j, "left.tension", tmp_path, size=30.0)[1]
    assert curve.key == "right.compression" and curve.limit == "pandeo de la cartela"
    check = next(c for c in check_gusset_joint(j, GussetJointForces(1e3, 0.0, -1e3))
                 if c.id == "gusset_joint.right.whitmore_buckling")
    nominal = check.capacity / 0.9
    assert 0.8 * nominal < curve.y_u < 1.25 * nominal
    assert abs(curve.sideways[-1]) > 10.0


@pytest.mark.ccx
@needs_ccx
def test_the_face_of_a_tube_follows_its_yield_lines(tmp_path):
    """Gusset pulled away from the face of a thin HSS: the load at 3 % of its width against the
    plastification of Design Guide 24, with no safety factor."""
    j = joint("plate_joint_hss", "t", chord={"section": "HSS8X8X1/4", "weld": "5/16 in"},
              middle={"kind": "double_angle_welded", "section": "L4X3X3/8", "weld": "5/16 in",
                      "weld_heel": "8 in", "weld_toe": "6 in"})
    curve = gj_curves.solve_run(j, "middle.tension", tmp_path, size=20.0)[0]
    assert curve.limit == "indentación de 3 % del ancho del cordón"
    check = next(c for c in check_gusset_joint(j, GussetJointForces(middle=1e3))
                 if c.id == "gusset_joint.chord_plastification")
    assert curve.y_u == pytest.approx(check.capacity, rel=0.15)


# Compression tests of bridge gussets of Oregon State University (OTREC-RR-12-03, Table 5):
# thickness, Fy and Fu of the coupons [in, ksi], initial bow [in] and load at failure of the
# diagonal between two gussets [kips].
OTREC = {1: (0.250, 47.02, 72.74, 0.12, 291.0), 3: (0.375, 45.93, 67.76, 0.38, 545.0)}


def otrec_joint(number):
    """One of the two gussets of a test. The members were tubes between the gussets, bolted
    through their walls; here they are slotted and welded, with the width and the length of the
    bolted zone, and the box chord is a tube that the gusset passes through."""
    inch, ksi = 25.4, 6.894757
    t, Fy, Fu, _, _ = OTREC[number]
    plate = Gusset(t * inch, 0.0, 0.0, grade="tested", edge=1.5 * inch, side=0.5 * inch)

    def member(face, label, angle, tip, length):
        return JointMember(face, angle, section_of(label, BraceKind.HSS), plate, tip * inch,
                           weld=12.0, weld_length=length * inch)

    chord = HSSShape(name="chord", d=16 * inch, width=16 * inch, t=0.581 * inch)
    outline = ((40.0, 0.0), (40.0, 32.065), (27.251, 41.5), (-37.932, 41.5), (-46.5, 33.328),
               (-46.5, 0.0))
    return GussetJoint(
        HSSChord(chord, 8.0, through=True), right_edge=40 * inch, left_edge=46.5 * inch,
        left=member("left", "HSS14X14X5/8", 46.36, 27.0, 33.0),
        middle=member("middle", "HSS8X8X1/2", 90.0, 15.0, 32.0),
        right=member("right", "HSS14X14X5/8", 53.50, 36.5, 18.0),
        outline=tuple((u * inch, w * inch) for u, w in outline),
        library={"tested": SteelGrade(name="tested", Fy=Fy * ksi, Fu=Fu * ksi)})


@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("number", OTREC)
def test_tested_gussets_buckle_at_their_load(tmp_path, monkeypatch, number):
    monkeypatch.setattr(gj_mesh, "imperfection", lambda joint: OTREC[number][3] * 25.4)
    monkeypatch.setattr(gj_curves, "WELDED", 4.0)  # [mm]; they buckle at about 2 mm
    monkeypatch.setattr(gj_curves, "runs",
                        lambda joint: {"right.compression": {"right": -1.0, "left": 0.75}})
    curves = gj_curves.solve_run(otrec_joint(number), "right.compression", tmp_path, size=60.0)
    curve = next(c for c in curves if c.key == "right.compression")
    assert curve.limit == "pandeo de la cartela"
    assert 2 * curve.y_u / 4448.22 == pytest.approx(OTREC[number][4], rel=0.15)


def test_result_extends_the_one_of_the_braces():
    """The result of a gusseted joint is built from that of the brace joints: a field of one
    with the name of a field of the other stopped every solution."""
    base = ar_fem.ARFemResult(True, 1.0, {}, {}, {}, {}, {}, {})
    res = gj_fem.GJFemResult(**base.to_dict(), indentation=2.0)
    assert res.indentation == 2.0 and res.wall_indentation == {}
