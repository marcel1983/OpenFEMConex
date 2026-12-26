# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The concrete of the free joints: its block, anchors and shear lug, the conversion of the base
plates, the through-bolts and the embedded plates, and their checks."""

import json
import math
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from openconex.core.loads import Method

from openfemconex import base_plates, step
from openfemconex import free_joint_anchors as anchors
from openfemconex import free_joint_catalog as catalogue
from openfemconex import free_joint_project as fj
from openfemconex import free_joint_report as report
from openfemconex.free_joint import (
    Anchors,
    Concrete,
    Cut,
    Forces,
    FreeJoint,
    JointError,
    Lug,
    Member,
    Plate,
    Weld,
    resolve,
)
from openfemconex.free_joint.fem import AnchorForce, ConcreteForces, solve, swayless
from openfemconex.free_joint.mesh import build
from openfemconex.report import check_title
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
EXAMPLES = Path(__file__).parents[1] / "examples"
KEEP_OUT = {"placa_base_arriostres_scbf", "rigidizadores_tubo"}
"""Examples with a detail that is not converted yet."""


def concrete_examples():
    for path in sorted(EXAMPLES.glob("*.ocnx")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for i in base_plates.indexes(data):
            yield path.stem, {**base_plates.tree(data, i), "type": "base_plate"}
        for c in (data.get("openfemconex") or {}).get("connections") or ():
            if c["type"] in ("through_bolt", "embedded_plate"):
                yield c["name"], c


def column(*more, edges=(400.0, 400.0, 400.0, 400.0), grout=0.0, friction=0.0, shear=False,
           points=((-150, -150), (150, -150), (150, 150), (-150, 150)), **concrete) -> FreeJoint:
    """A W column on a plate of 400 x 400 x 30 mm with four rods."""
    corners = ((-200, -200), (200, -200), (200, 200), (-200, 200))
    return FreeJoint("base", [Member("columna", "W10X45", slope=90, length=500,
                                     carries=("N", "Vy", "Vz", "My", "Mz"))], [
        Plate("placa", 30.0, corners, origin=(0, 0, 15), v=(0, 1, 0)),
        Cut("columna", "placa"),
        Weld("soldadura", "columna", "placa", size=8.0),
        Concrete("concreto", "placa", thickness=600.0, edges=edges, grout=grout,
                 friction=friction, **concrete),
        Anchors("anclas", "concreto", points, 25.4, hef=400.0, shear=shear),
        *more])


# ------------------------------------------------------------------------- the pieces
def test_the_block_and_its_anchors_are_placed_from_the_plate():
    source = resolve(column(Lug("llave", "concreto", 200, 80, 32), grout=25.0))
    (b,) = source.blocks
    assert b.origin == pytest.approx([0, 0, 0]) and b.axes[2] == pytest.approx([0, 0, 1])
    assert b.extent == (-400, 400, -400, 400) and b.total == 625
    assert b.head_level(b.anchors[0]) == pytest.approx(-425)
    assert b.world(150, 150) == pytest.approx([150, 150, 0])
    assert [round(d, 1) for *_, d in source.pieces["placa"].holes] == [47.6] * 4
    assert b.lug.embedment == 80


@pytest.mark.parametrize("change, text", [
    ({"edges": (150.0, 0, 0, 0)}, "se sale del concreto"),
    ({"grout": -5.0}, "no son negativos"),
    ({"held": "arriba"}, "back"),
    ({"points": ((-300, 0), (300, 0))}, "ancla"),
])
def test_a_concrete_that_cannot_be_is_refused(change, text):
    with pytest.raises(JointError, match=text):
        resolve(column(**change))


def test_friction_only_works_where_nothing_else_takes_the_shear():
    links = {name: [q for q in build(resolve(joint), 40.0).links if q.kind == "friction"]
             for name, joint in {
                 "alone": column(friction=0.4), "anchors": column(friction=0.4, shear=True),
                 "lug": column(Lug("llave", "concreto", 200, 80, 32), friction=0.4)}.items()}
    assert links["alone"] and not links["anchors"]
    # the lug takes the shear along u and the friction, that along v
    for q in links["lug"]:
        assert np.linalg.norm(q.across @ np.array([1.0, 0, 0])) == pytest.approx(0, abs=1e-9)
        assert np.linalg.norm(q.across @ np.array([0, 1.0, 0])) == pytest.approx(1)


def test_the_shear_of_the_braces_goes_to_the_base_and_not_to_the_frame():
    """The end of the column does not hold the direction in which a brace pushes it."""
    joint = column()
    joint.members.append(Member("arriostre", "HSS5X5X3/8", slope=45.0, length=600.0))
    axes = joint.member("columna").axes()
    (across,) = [k for k in (1, 2) if abs(axes[k][1]) > 0.5]  # square to the brace
    alone = [Forces("columna", N=-500e3)]
    assert swayless(alone, joint)["columna"] == [1, 2]
    assert swayless([*alone, Forces("arriostre", N=200e3)], joint)["columna"] == [across]


# ------------------------------------------------------------------------- the catalogue
@pytest.mark.parametrize("name, data", [pytest.param(n, d, id=f"{i}-{n}".replace(" ", "_"))
                                        for i, (n, d) in enumerate(concrete_examples())])
def test_the_concrete_connections_become_free_joints(name, data):
    if name in KEEP_OUT:
        with pytest.raises(catalogue.NotYet):
            catalogue.rebuild(data, SI)
        return
    source = resolve(catalogue.rebuild(data, SI).joint)
    entry, notes = catalogue.convert(data, SI, "NL-1")
    build(source, fj.mesh_size(None, True))  # the fast mesh has room for the anchors
    again = resolve(fj.build(json.loads(json.dumps(entry)), SI))
    assert notes and list(again.pieces) == list(source.pieces)
    for a, b in zip(source.blocks, again.blocks, strict=True):
        at, there = (sorted(tuple(np.round(q.at, 1) + 0.0) for q in x.anchors) for x in (a, b))
        assert np.array(at) == pytest.approx(np.array(there), abs=0.2)
        assert (a.total, a.fc, *a.edges) == pytest.approx((b.total, b.fc, *b.edges), abs=0.02)
        assert [(q.hef, q.head, q.shear) for q in a.anchors] == [
            pytest.approx((q.hef, q.head, q.shear), rel=1e-3) for q in b.anchors]
        assert (a.lug is None) == (b.lug is None)
    assert any(c.any_load() for c in fj.combinations(entry, SI))


# ------------------------------------------------------------------------- the checks
class Solved:
    """What the checks read of a solved model, with forces given by hand."""

    size = 20.0

    def __init__(self, joint: FreeJoint, tension, shear, pressed=None, slid=None, lug=(0.0, 0.0)):
        self.source = resolve(joint)
        (b,) = self.source.blocks
        none = np.zeros(2)
        self.concrete = [ConcreteForces(b, [
            AnchorForce(a, t, np.array(v, dtype=float), none)
            for a, t, v in zip(b.anchors, tension, shear, strict=True)],
            pressed or {}, slid or {}, np.array(lug, dtype=float))]

    def checks(self, method=Method.LRFD, forces=()):
        found = anchors.concrete_checks(self, self, method, "C1", forces)
        assert len({r.id for r in found}) == len(found)
        return {r.id.split(".")[1]: r for r in found}


NONE = [(0.0, 0.0)] * 4


def test_shear_that_does_not_reach_the_concrete_is_an_error():
    joint = column(Lug("llave", "concreto", 200, 80, 32))
    push = joint.member("columna").axes() @ np.array([100e3, 0.0, 0.0])
    forces = [Forces("columna", N=0.0, Vy=push[1], Vz=push[2])]
    whole = Solved(joint, [0.0] * 4, NONE, lug=(100e3, 0.0)).checks(forces=forces)
    part = Solved(joint, [0.0] * 4, NONE, lug=(75e3, 0.0)).checks(forces=forces)
    assert "base_shear" not in whole and part["base_shear"].ratio == pytest.approx(5.0)


def test_a_converted_column_takes_the_shear_of_its_braces_to_the_base():
    data = dict(concrete_examples())["placa_base_arriostres"]
    entry, _ = catalogue.convert(data, SI, "NL-1")
    column = next(m for m in entry["members"] if m["name"] == "columna")
    assert {"Vy", "Vz", "My", "Mz"} <= set(column["carries"])


def test_anchors_in_tension():
    found = Solved(column(), [100e3, 0.0, 0.0, 100e3], NONE).checks()
    assert {"anchor_steel_tension", "anchor_pullout", "anchor_breakout_tension",
            "anchor_blowout"} == set(found)
    # φ Ase futa of a 1 in rod of grade 36: 0.75 x 391 mm² x 400 MPa
    assert found["anchor_steel_tension"].capacity == pytest.approx(0.75 * 391 * 400, rel=0.01)
    breakout = found["anchor_breakout_tension"]
    assert breakout.demand == pytest.approx(200e3)
    # with far edges the same two rods spread more
    free = Solved(column(edges=(0.0,) * 4), [100e3, 0.0, 0.0, 100e3], NONE).checks()
    assert free["anchor_breakout_tension"].capacity > 1.3 * breakout.capacity
    assert "anchor_blowout" not in free
    # the same tension in one of the rods breaks out before
    one = Solved(column(edges=(0.0,) * 4), [150e3, 0.0, 0.0, 50e3], NONE).checks()
    assert one["anchor_breakout_tension"].capacity < free["anchor_breakout_tension"].capacity


def test_anchors_in_shear_towards_an_edge():
    pushed = [(20e3, 0.0)] * 4
    found = Solved(column(shear=True), [0.0] * 4, pushed).checks()
    assert {"anchor_steel_shear", "anchor_breakout_shear", "anchor_pryout",
            "anchor_bending"} == set(found)
    assert found["anchor_breakout_shear"].demand == pytest.approx(80e3)
    near, far = (Solved(column(edges=(0.0, edge, 0.0, 0.0), shear=True), [0.0] * 4,
                        pushed).checks()["anchor_breakout_shear"] for edge in (250.0, 400.0))
    assert near.ratio > far.ratio
    # no breakout when the shear goes away from the only edge
    away = Solved(column(edges=(0.0, 250.0, 0.0, 0.0), shear=True), [0.0] * 4,
                  [(-20e3, 0.0)] * 4).checks()
    assert "anchor_breakout_shear" not in away
    both = Solved(column(shear=True), [60e3] * 4, pushed).checks()
    assert both["anchor_interaction"].capacity == pytest.approx(1.2)


def test_with_asd_only_the_checks_of_aisc():
    found = Solved(column(shear=True), [60e3] * 4, [(20e3, 0.0)] * 4,
                   {"placa": (500e3, np.zeros(2), 1e5, 8.0)}).checks(Method.ASD)
    assert set(found) == {"anchor_steel_tension", "concrete_bearing"}


def test_bearing_on_the_area_centred_on_the_compression():
    C = 500e3
    middle = Solved(column(), [0.0] * 4, NONE, {"placa": (C, np.zeros(2), 1e5, 8.0)}).checks()
    assert middle["concrete_bearing"].demand == pytest.approx(C / 400 ** 2)
    # A2/A1 = 4 inside edges at twice the half side
    assert middle["concrete_bearing"].capacity == pytest.approx(0.65 * 1.7 * 28)
    off = Solved(column(), [0.0] * 4, NONE,
                 {"placa": (C, np.array([100.0, 0.0]), 1e5, 8.0)}).checks()
    assert off["concrete_bearing"].demand == pytest.approx(C / (200 * 400))
    # tipped onto its edge: the area of the model
    tipped = Solved(column(), [0.0] * 4, NONE,
                    {"placa": (2e4, np.array([195.0, 0.0]), 2000.0, 12.0)}).checks()
    assert tipped["concrete_bearing"].demand == pytest.approx(2e4 / 2000)


def test_friction_needs_compression():
    slid = {"placa": np.array([60e3, 0.0])}
    joint = column(friction=0.4)
    good = Solved(joint, [0.0] * 4, NONE, {"placa": (500e3, np.zeros(2), 1e5, 8.0)}, slid).checks()
    bad = Solved(joint, [50e3] * 4, NONE, {"placa": (0.0, np.zeros(2), 0.0, 0.0)}, slid).checks()
    assert good["concrete_friction"].ratio < 1 < bad["concrete_friction"].ratio


def test_a_lug_bears_down_to_two_thicknesses():
    def lug(depth):
        joint = column(Lug("llave", "concreto", 200, depth, 25, weld=10))
        return Solved(joint, [0.0] * 4, NONE, lug=(100e3, 0.0)).checks()

    short, long = lug(50.0), lug(120.0)
    assert {"lug_bearing", "lug_breakout", "lug_steel", "lug_weld"} <= set(short)
    assert short["lug_bearing"].capacity == pytest.approx(long["lug_bearing"].capacity)
    assert short["lug_bearing"].capacity == pytest.approx(0.65 * 1.7 * 28 * 200 * 50)
    assert long["lug_breakout"].capacity > short["lug_breakout"].capacity
    assert long["lug_steel"].ratio > short["lug_steel"].ratio


def test_layout_of_the_anchors():
    near = ((-40, -150), (40, -150), (40, 150), (-40, 150))
    found = {r.id.split(".")[1]: r for r in anchors.concrete_layout(resolve(
        column(Lug("llave", "concreto", 200, 200, 32), points=near,
               edges=(400.0, 400.0, 205.0, 400.0))))}
    assert found["anchor_spacing"].ratio == pytest.approx(4 * 25.4 / 80)
    assert found["lug_anchor"].ratio == pytest.approx(2.5 * 200 / 400)
    assert found["anchor_concrete_edge"].ratio > 1  # 55 mm to the edge
    good = {r.id.split(".")[1]: r for r in anchors.concrete_layout(resolve(column()))}
    assert all(r.ratio <= 1 for r in good.values())


def test_every_check_has_its_title_and_its_advice():
    joint = column(Lug("llave", "concreto", 200, 80, 32, weld=8), shear=True)
    model = Solved(joint, [60e3] * 4, [(20e3, 0.0)] * 4,
                   {"placa": (500e3, np.zeros(2), 1e5, 8.0)}, lug=(50e3, 0.0))
    for r in [*anchors.concrete_checks(model, model, Method.LRFD, "C1"),
              *anchors.concrete_layout(model.source)]:
        key = r.id.split(".")[1]
        assert "free_joint" not in check_title(r) and key in report.ADVICE


def test_the_report_names_what_is_not_checked():
    source = resolve(column(shear=True, grout=25.0))
    text = " ".join(report.without_formula(source))
    assert "punzonamiento" in text and "ASD" in text and "arandelas" in text
    notes = " ".join(report.installation_notes(source))
    assert "mortero sin contracción" in notes and "plantilla" in notes


def test_the_step_file_has_the_concrete(tmp_path):
    data = dict(concrete_examples())["llave_de_cortante"]
    entry, _ = catalogue.convert(data, SI)
    model = step._free(entry, SI)
    names = [s.name for s in model.solids]
    assert {"concreto", "mortero", "llave", "placa"} <= set(names)
    assert sum(n.startswith("anclas") for n in names) == 4
    step.write(model, tmp_path / "base.step")
    assert len(step.read(tmp_path / "base.step")) == len(names)


# ------------------------------------------------------------------------- CalculiX
@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
def test_a_base_plate_in_equilibrium(tmp_path):
    """Compression with a large moment: the anchors of one side pull, and with the compression
    they give back the force and the moment."""
    P, M, V = 200e3, 60e6, 30e3
    joint = column(friction=0.4)
    joint.operations[3] = replace(joint.operations[3], thickness=400.0)
    joint.operations[4] = replace(joint.operations[4], hef=300.0)
    m, r = solve(joint, [Forces("columna", N=-P, Vz=V, My=M)], tmp_path, size=40.0,
                 method=Method.LRFD)
    assert r.converged
    (f,) = r.concrete
    T = np.array([a.tension for a in f.anchors])
    C, at, *_ = f.pressed["placa"]
    assert C - T.sum() == pytest.approx(P, rel=0.03)
    moment = C * at[0] - sum(t * a.line.at[0] for t, a in zip(T, f.anchors, strict=True))
    assert abs(moment) == pytest.approx(M, rel=0.05)
    assert math.hypot(*f.slid["placa"][:2]) == pytest.approx(V, rel=0.03)
    assert max(T) > 40e3 and min(T) < 0.1 * max(T)
    assert {c.id.split(".")[1] for c in fj_checks(m, r)} >= {
        "concrete_bearing", "concrete_friction", "anchor_breakout_tension"}


def fj_checks(m, r):
    from openfemconex.free_joint_checks import fem_checks

    return fem_checks(m, r, Method.LRFD, "C1")


def test_a_tube_out_of_the_catalogue_keeps_its_sizes():
    from openconex.core.model import HSSKind, HSSShape

    from openfemconex.free_joint_catalog.concrete import _section

    box = HSSShape(name="tubo", d=100.0, width=200.0, t=8.0)
    assert _section(box) == "RHS200X100X8"
    assert _section(HSSShape(name="caño", kind=HSSKind.ROUND, d=168.3, t=8.0)) == "CHS168.3X8"
