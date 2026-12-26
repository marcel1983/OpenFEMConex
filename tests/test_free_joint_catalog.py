# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Connections of the catalogue converted to free joints: geometry, forces and formulas of the walls
and angles, without CalculiX."""

import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from openconex.core.loads import Method
from openconex.core.materials import STEELS
from openconex.units import Kind, parse

from openfemconex import base_plates, beam_on_column_project, splice_project
from openfemconex import free_joint_catalog as catalogue
from openfemconex import free_joint_project as fj
from openfemconex import free_joint_walls as walls
from openfemconex.free_joint import (
    Bolts,
    Cut,
    Forces,
    FreeJoint,
    Member,
    Plate,
    Shape,
    Weld,
    resolve,
)
from openfemconex.free_joint.fem import FreeResult, WeldLine
from openfemconex.free_joint.mesh import build
from openfemconex.free_joint.shapes import profile_of
from openfemconex.i18n import set_language
from openfemconex.units import display_units

SI, US = display_units("SI_kN_m"), display_units("US")
EXAMPLES = Path(__file__).parents[1] / "examples"
INCH = 25.4
GRADE = "ASTM A500 Gr. C (rectangular)"


def examples(kind):
    """The connections of a type in the examples."""
    out = []
    for path in sorted(EXAMPLES.glob("*.ocnx")):
        project = json.loads(path.read_text(encoding="utf-8")).get("openfemconex") or {}
        for c in project.get("connections") or ():
            if c["type"] == kind:
                out.append(c)
    return out


def example(kind, name):
    return next(c for c in examples(kind) if c["name"].startswith(name))


def tried():
    from openfemconex.gui.connection_picker import TYPES
    from openfemconex.gui.state import ProjectState

    for t in TYPES:
        if t.available and t.key != "free_joint":
            yield pytest.param(ProjectState.new_connection(t.key), id=t.key)
    for kind in catalogue.FAMILIES:
        for c in examples(kind):
            yield pytest.param(c, id=c["name"].replace(" ", "_"))


@pytest.mark.parametrize("data", list(tried()))
def test_a_connection_and_its_rows_are_the_same_joint(data):
    """What the user gets to edit gives back every piece, bolt and weld of the conversion."""
    try:
        source = resolve(catalogue.rebuild(data, SI).joint)
    except catalogue.NotYet as error:
        assert str(error) and "Traceback" not in str(error)
        return
    entry, _ = catalogue.convert(data, SI, "NL-7")
    assert entry["name"] == "NL-7" and json.loads(json.dumps(entry)) == entry
    again = resolve(fj.build(entry, SI))
    assert list(again.pieces) == list(source.pieces)
    for name, p in source.pieces.items():
        q = again.pieces[name]
        a, b = (np.array([x.world(c) for c in x.outline]) for x in (p, q))
        assert a == pytest.approx(b, abs=0.01) and p.thickness == pytest.approx(q.thickness,
                                                                                abs=1e-3)
    a, b = (sorted(tuple(np.round(x.point, 1) + 0.0) for x in s.bolts) for s in (again, source))
    assert len(a) == len(b) and np.array(a) == pytest.approx(np.array(b), abs=0.2)
    assert [(e.piece, e.to) for e in again.edges] == [(e.piece, e.to) for e in source.edges]
    assert fj.combinations(entry, SI)
    # an edge that the conversion asks to weld and touches nothing would be lost without a word
    for w in source.joint.operations:
        if isinstance(w, Weld):
            assert set(w.edges) <= {e.index for e in source.edges if e.group == w.name}, w.name


def test_what_cannot_be_converted_says_why():
    tube = json.loads((EXAMPLES / "rigidizadores_tubo.ocnx").read_text())
    tube = {**base_plates.tree(tube, -1), "type": "base_plate"}
    for data, why in ((tube, "tubo rectangular"), ({"type": "otra"}, "convertir")):
        with pytest.raises(catalogue.NotYet, match=why):
            catalogue.convert(data, SI)
    set_language("en")
    try:
        with pytest.raises(catalogue.NotYet, match="rectangular tube"):
            catalogue.convert(tube, SI)
    finally:
        set_language("es")


def test_forces_go_to_the_axes_of_each_member():
    data = example("splice", "EV-1")
    entry, _ = catalogue.convert(data, SI)
    own = splice_project.case_values(data, SI)
    for case in entry["cases"]:
        (loads,) = case["loads"].values()
        V, M = (own[case["name"]][k] for k in "VM")
        assert abs(parse(loads["Vz"], Kind.FORCE)) == pytest.approx(abs(V), rel=1e-5)
        assert abs(parse(loads["My"], Kind.MOMENT)) == pytest.approx(abs(M), rel=1e-5)


def test_a_project_in_inches_gets_inches():
    entry, _ = catalogue.convert(example("splice", "EV-1"), US)
    plates = [o for o in entry["operations"] if o["op"] == "Plate"]
    assert plates and all(o["thickness"].endswith(" in") for o in plates)
    forces = [v for c in entry["cases"] for m in c["loads"].values() for v in m.values()]
    assert forces and all("kip" in v for v in forces)


def test_a_plane_without_load_is_held_as_the_rest_of_the_building_does():
    """A column that only brings N, Vz and My to the joint must not sway in the other plane."""
    entry, _ = catalogue.convert(example("beam_on_column", "VSC-1"), SI)
    (column,) = [m for m in entry["members"] if not m["supported"]]
    assert column["carries"] == ["N", "Vz", "My"]


def test_a_horizontal_force_over_a_column_brings_its_moment():
    """Hx goes through the axis of the beam and Hy through its top flange, above the column."""
    data = example("beam_on_column", "VSC-1")
    c = beam_on_column_project.build(data, SI)
    loads = catalogue.rebuild(data, SI).loads
    x, y = ({q: abs(v) for _, q, v in loads[k]} for k in ("Hx", "Hy"))
    depth = c.beam.shape.d
    assert sorted(x.values()) == pytest.approx([1.0, depth / 2 + c.tp])
    assert sorted(y.values()) == pytest.approx([1.0, depth + c.tp])
    assert {q[0] for q in x} == {q[0] for q in y} == {"V", "M"}


def test_a_milled_column_bears_besides_its_weld():
    data = example("beam_on_column", "VSC-1")
    for milled in (True, False):
        joint = resolve(catalogue.rebuild({**data, "milled": milled}, SI).joint)
        welded = {(e.piece, e.to, e.index) for e in joint.edges if e.piece.startswith("columna.")
                  and e.size}
        assert len(welded) == 4
        assert welded <= set(joint.bearing()) if milled else not welded & set(joint.bearing())


# ------------------------------------------------------------------------- wall of a tube
def tee(size=6.0, branch="HSS4X4X1/4", continuous=True):
    """A branch upwards on a tube."""
    return FreeJoint("T", [
        Member("cordón", "HSS8X8X1/4", grade=GRADE, supported=True,
               continuous=continuous, length=500.0, back_length=500.0),
        Member("rama", branch, slope=90.0, grade=GRADE, length=400.0)],
        [Cut("rama", to="cordón.face_zp"),
         Weld("filetes", "rama", "cordón.face_zp", size)])


def pulled(mesh, q):
    """A result whose welds pull with ``q(x)`` per length [N/mm] from the wall."""
    lines = []
    for e in mesh.source.edges:
        if e.group.endswith(".rolled"):
            continue
        start, end = np.asarray(e.start), np.asarray(e.end)
        long = float(np.linalg.norm(end - start))
        s = (np.arange(10) + 0.5) * long / 10
        at = start + s[:, None] * (end - start) / long
        up = np.array([q(p) for p in at]) * long / 10
        zero = np.zeros(10)
        lines.append(WeldLine(e.group, e.piece, e.to, s, np.full(10, long / 10),
                              np.column_stack([zero, zero, -up]), zero, zero, zero,
                              (end - start) / long, e.size, 482.633, start=start))
    return FreeResult(True, 1.0, {}, [], lines, {}, {})


@pytest.fixture(scope="module")
def tube():
    return build(resolve(tee()), 40.0)


def test_plastification_of_a_wall_by_hand(tube):
    b, B = 4 * INCH, 8 * INCH
    t = profile_of("HSS8X8X1/4").wall("face_zp").thickness
    around = 4 * b
    res = pulled(tube, lambda p: 80e3 / around)
    (c,) = walls.wall_checks(tube, res, [Forces("rama", N=80e3)], Method.LRFD, "U")
    beta = b / B
    Fy = STEELS[GRADE].Fy
    Rn = Fy * t ** 2 * (2 * beta / (1 - beta) + 4 / np.sqrt(1 - beta))  # tension: Q_f ≤ 1
    assert c.id == "free_joint.wall_yield.cordón.face_zp|rama"
    Qf = next(s.value for s in c.steps if s.symbol == "Q_f")
    assert 0.6 < Qf <= 1.0
    # the footprint goes to the middle of the walls of the branch
    assert c.ratio == pytest.approx(80e3 / (Rn * Qf), rel=0.06)


def test_a_moment_of_the_branch_adds_to_its_force(tube):
    res = pulled(tube, lambda p: 100.0 + 1.5 * p[0])
    (c,) = walls.wall_checks(tube, res, [], Method.LRFD, "U")
    names = [s.symbol for s in c.steps]
    assert "P/P_c" in names and "M_{ip}/M_c" in names and "M_{op}/M_c" not in names
    parts = [s.value for s in c.steps if s.symbol in ("P/P_c", "M_{ip}/M_c")]
    assert c.ratio == pytest.approx(sum(parts))
    (asd,) = walls.wall_checks(tube, res, [], Method.ASD, "U")
    assert asd.ratio > c.ratio


def test_walls_without_formula_are_named():
    wide = resolve(tee(branch="HSS7X7X1/4"))
    assert any("0.85" in n for n in walls.notes(wide))
    (patch,) = walls.patches(wide)
    assert not patch.yields and patch.branch
    groove = resolve(tee(size=0.0))
    assert any("penetración completa" in n for n in walls.notes(groove))
    assert walls.notes(resolve(tee())) == []


def test_two_branches_of_a_k_balance_each_other():
    from openfemconex import hss_joint_project as hj

    source = resolve(catalogue.rebuild(hj.new_connection("x", "tube_joint_k_gap"), SI).joint)
    a, b = walls.patches(source)
    pair, beff = walls._k_pair(source, a, [b])
    assert pair is b and 0.35 <= beff < 1
    pull = walls.Pull(P=50e3)
    fy = STEELS[a.wall.grade].Fy
    alone, shared = (walls._plastification(a, pull, fy, 0.0, False, part, beff, Method.LRFD, "U")
                     for part in (0.0, 1.0))
    assert "P_K/P_c" in [s.symbol for s in shared.steps] and shared.ratio != alone.ratio


# ------------------------------------------------------------------------- pairs of angles
def test_a_pair_of_angles_is_found_and_its_bolts_pry():
    from openfemconex.gui.state import ProjectState

    source = resolve(catalogue.rebuild(ProjectState.new_connection("shear_double_angle"), SI).joint)
    (pair,) = walls.pairs(source)
    assert len(pair.legs) == 2 and pair.support == "columna.top"
    (web, back, own) = pair.legs[0]
    few = walls._prying((web, back, own), 10e3, Method.LRFD, "U")
    many = walls._prying((web, back, own), 20e3, Method.LRFD, "U")
    assert 0 < few.ratio < many.ratio
    # never over the bolt alone
    free = walls.kernel_bolts.bolt_tension(
        walls.BoltSpec(diameter=own[0].diameter, grade=own[0].grade,
                       threads=walls.Threads(own[0].threads)), 10e3, Method.LRFD, "U")
    assert few.ratio >= free.ratio - 1e-9


def hung(angles=2):
    """A plate that pulls from a column flange through one or two angles."""
    face, half = profile_of("W12X50").depth / 2, 6.0
    rows = (-38.0, 38.0)
    joint = FreeJoint("tirante", [
        Member("columna", "W12X50", slope=90.0, supported=True, continuous=True, length=350.0,
               back_length=350.0, ends="fixed"),
        Member("viga", "W12X50", length=face + 600.0, carries=("N",))],
        [Plate("placa", 2 * half, ((face + 12, -75), (face + 250, -75), (face + 250, 75),
                                   (face + 12, 75)), u=(1, 0, 0), v=(0, 0, 1)),
         Plate("tapa", 25.0, ((-160, -160), (160, -160), (160, 160), (-160, 160)),
               origin=(face + 262.5, 0, 0), u=(0, 1, 0), v=(0, 0, 1)),
         Cut("viga", "tapa"), Weld("a", "placa", "tapa"), Weld("b", "viga", "tapa")])
    webs = []
    for name, side in (("ángulo 1", 1.0), ("ángulo 2", -1.0))[:angles]:
        joint.operations += [
            Shape(name, "L4X4X3/8", 150.0, (face, side * half, 0.0), (0.0, 0.0, -side),
                  (1.0, 0.0, 0.0)),
            Bolts(f"apoyo {name[-1]}", (f"{name}.leg_y", "columna.top"),
                  tuple((side * 66.0, z) for z in rows), 19.05, u=(0, 1, 0), v=(0, 0, 1))]
        webs.append(f"{name}.leg_z")
    through = (webs[0], "placa", *webs[1:])
    joint.operations.append(Bolts("placa", through, tuple((face + 66.0, z) for z in rows), 19.05,
                                  u=(1, 0, 0), v=(0, 0, 1)))
    return joint


def test_an_angle_alone_is_not_a_pair():
    assert walls.pairs(resolve(hung(1))) == []
    assert len(walls.pairs(resolve(hung()))) == 1


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
def test_prying_takes_the_pull_of_the_plate(tmp_path):
    N, joint = 120e3, hung()
    combo = fj.Combination("U", Method.LRFD, {"viga": Forces("viga", N=N)})
    (side,) = fj.solve_combination(joint, combo, tmp_path, fast=True, threads=2)
    assert side.results.converged
    (found,) = (c for c in side.checks if c.id.startswith("free_joint.prying."))
    (pair,) = walls.pairs(resolve(joint))
    hand = max(walls._prying(leg, N / 4, Method.LRFD, "U").ratio for leg in pair.legs)
    assert found.ratio == pytest.approx(hand, rel=0.03)
    # the bolts of the model pull more than their share: they have the prying
    pulls = [t for g in ("apoyo 1", "apoyo 2") for _, t in side.results.bolts[g]]
    assert sum(pulls) > 1.02 * N
