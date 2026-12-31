# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The last steel connections written as free joints: plates through a tube that goes on, bent
plates, beams to the web of a column, supports and splices of trusses, and sloping beams."""

import copy
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest
from openconex.core.loads import Method

from openfemconex import angle_splice_project as angles
from openfemconex import beam_on_column_project as beams
from openfemconex import bracing_project, hss_splice_project, shear_tab_project
from openfemconex import free_joint_catalog as catalogue
from openfemconex import free_joint_project as fj
from openfemconex.free_joint import (
    Cut,
    Forces,
    FreeJoint,
    JointError,
    Member,
    Plate,
    Slot,
    Weld,
    resolve,
)
from openfemconex.free_joint.mesh import build
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
EXAMPLES = Path(__file__).parents[1] / "examples"
TUBE = "ASTM A500 Gr. C (rectangular)"
ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")


def everything():
    for path in sorted(EXAMPLES.glob("*.ocnx")):
        project = json.loads(path.read_text(encoding="utf-8")).get("openfemconex") or {}
        for c in project.get("connections") or ():
            if c["type"] in catalogue.FAMILIES:
                yield c


def example(name):
    return next(c for c in everything() if c["name"].startswith(name))


def names(joint):
    return {getattr(op, "name", "") for op in joint.operations}


def test_no_connection_of_the_examples_is_left_out():
    left = []
    for c in everything():
        try:
            catalogue.rebuild(c, SI)
        except catalogue.NotYet as error:
            left.append((c["name"], str(error)))
    # the free joint has no flare-bevel groove at the corners of a tube (docs/nudos_libres.md)
    assert [name for name, why in left if "ranura acampanada" not in why] == []
    assert len(left) == 1


@pytest.mark.parametrize("configuration", ["tab_hss", "seated_hss", "single_angle"])
@pytest.mark.parametrize("face", ["B", "H"])
def test_shear_connection_on_each_side_of_a_tube(configuration, face):
    data = shear_tab_project.new_connection(configuration=configuration)
    data.update(support="HSS12X8X1/2", hss_face=face)
    joint = resolve(catalogue.rebuild(data, SI).joint)
    walls = {e.to for e in joint.edges
             if e.to.startswith("columna.") and not e.piece.startswith("columna.")}
    assert walls == {"columna.face_zp" if face == "B" else "columna.face_yp"}


# ------------------------------------------------------------------------- plate through a tube
def through(depth=300.0, **member):
    """A vertical plate through the top and the bottom of a tube that goes on."""
    kw = {"length": 400.0, "back_length": 400.0, "supported": True, "continuous": True,
          "grade": TUBE}
    half, z = 100.0, depth / 2
    return FreeJoint("pasante", [Member("cordón", "HSS6X6X3/8", **{**kw, **member})], [
        Plate("placa", 12.0, ((-half, -z), (half, -z), (half, z), (-half, z)),
              u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0)),
        Slot("cordón", "placa"), Weld("filetes", "cordón", "placa", 6.0)])


def test_a_plate_opens_the_walls_that_it_goes_through():
    r = resolve(through())
    open_ = {k: p for k, p in r.pieces.items() if p.openings}
    assert set(open_) == {"cordón.face_zp", "cordón.face_zn"}
    for p in open_.values():
        x, y = np.array(p.openings[0]).T
        assert abs(x @ np.roll(y, -1) - y @ np.roll(x, -1)) / 2 == pytest.approx(200.0 * 12.0)
        assert not p.covers((0.0, 0.0)) and p.covers((0.0, 20.0)) and p.covers((110.0, 0.0))
    # both long edges of the two openings
    long = [float(np.linalg.norm(e.end - e.start)) for e in r.edges if e.group == "filetes"]
    assert long == pytest.approx([200.0] * 4)


def test_the_mesh_leaves_the_opening_free():
    m = build(resolve(through()), 20.0)
    wall = m.plates["cordón.face_zp"]
    p = m.source.pieces["cordón.face_zp"]
    middles = [wall.points[list(q)].mean(axis=0) for q in wall.quads]
    assert middles and all(p.covers(q) for q in middles)


def test_the_picture_and_the_step_file_have_the_opening():
    from openfemconex.drawing.solids import bodies, flat
    from openfemconex.free_joint.pieces import partial
    from openfemconex.free_joint_scene import parts

    joint = through()
    found = partial(joint)
    (wall,) = (b for b in bodies(parts(joint, found)) if b.name == "cordón.face_zp")
    drawn = flat(wall)
    assert drawn is not None and len(drawn.inner) == 1
    assert drawn.thickness == pytest.approx(found.pieces[wall.name].thickness, abs=0.01)
    assert drawn.area == pytest.approx(found.pieces[wall.name].area - 200.0 * 12.0, rel=1e-3)


def test_what_a_through_plate_cannot_do():
    joint = through(depth=100.0)
    with pytest.raises(JointError, match="no atraviesa"):
        resolve(joint)
    joint = through()
    joint.operations[0].outline = ((-500, -150), (500, -150), (500, 150), (-500, 150))
    with pytest.raises(JointError, match="sale de esa cara"):
        resolve(joint)


@pytest.mark.ccx
@ccx
def test_the_walls_hold_a_through_plate(tmp_path):
    joint, N = through(), 80e3
    joint.members.append(Member("tirante", "HSS2X2X1/4", slope=90.0, length=400.0,
                                carries=("N",), grade=TUBE))
    joint.operations += [_cap(), Cut("tirante", "tapa"), Weld("tope", "tirante", "tapa", 6.0)]
    joint.operations.append(Weld("tapa placa", "placa", "tapa", 6.0))
    combo = fj.Combination("U", Method.LRFD, {"tirante": Forces("tirante", N=N)})
    (side,) = fj.solve_combination(joint, combo, tmp_path, fast=True, threads=2)
    assert side.results.converged
    pull = sum(w.forces.sum(axis=0)[2] for w in side.results.welds if w.group == "filetes")
    assert abs(pull) == pytest.approx(N, rel=0.03)


def _cap():
    return Plate("tapa", 12.0, ((-60, -60), (60, -60), (60, 60), (-60, 60)),
                 origin=(0.0, 0.0, 156.0), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0))


# ------------------------------------------------------------------------- shear and moment
def test_a_bent_plate_is_two_plates_that_meet_at_the_bend():
    done = catalogue.rebuild(shear_tab_project.new_connection("x", "bent_plate"), SI)
    r = resolve(done.joint)
    for k in "AB":
        beam, support = r.pieces[f"placa {k} viga"], r.pieces[f"placa {k} apoyo"]
        assert abs(beam.normal @ support.normal) < 0.95
        assert len([b for b in r.bolts if b.group == f"pernos {k}"]) == 3
        assert {e.group for e in r.edges} >= {f"filete {k}", f"retornos {k}"}
    assert any("radio" in n for n in done.notes)


def test_a_beam_to_the_web_of_the_column():
    joint = catalogue.rebuild(example("MS-6"), SI).joint
    r = resolve(joint)
    assert joint.member("columna").roll == 90.0
    groups = {(e.group, e.to) for e in r.edges}
    assert any(to == "columna.top" for _, to in groups)
    assert any(to == "columna.bottom" for _, to in groups)


def test_the_gusset_steps_over_the_connection_plate():
    data = bracing_project.new_connection("x", "bracing_web")
    data["beam_joint"] = "cjp"
    r = resolve(catalogue.rebuild(data, SI).joint)
    gusset, plate = r.pieces["cartela superior"], r.pieces["placa de conexión superior"]
    beam = r.pieces["viga.top"]
    low = {round(gusset.world(q)[2], 1) for q in gusset.outline}
    for p in (plate, beam):
        top = max(p.world(q)[2] for q in p.outline) + p.thickness / 2
        assert round(top, 1) in low
    assert {"filetes cartela superior placa", "filetes cartela superior viga"} \
        <= {e.group for e in r.edges}


# ------------------------------------------------------------------------- trusses
def test_the_supported_piece_of_a_spliced_chord_is_left_with_its_own_force():
    """The right piece takes what the diagonals and the left piece leave, so what reaches the
    support is the force that the catalogue gives to the left piece."""
    entry, _ = catalogue.convert(example("NC-1 K, cordón 2L empalmado"), SI)
    joint = fj.build(entry, SI)
    assert [m.name for m in joint.members if m.supported] == ["cordón izquierdo"]
    (combo,) = (c for c in fj.combinations(entry, SI) if c.name == "LRFD-2")
    total = sum(np.array([f.N, f.Vy, f.Vz]) @ joint.member(k).axes()
                for k, f in combo.forces.items())
    assert total == pytest.approx([428e3, 0.0, 0.0], rel=0.002, abs=300.0)


@pytest.mark.parametrize("name", ["AA-1", "AA-2"])
def test_a_plate_wider_than_the_tube_is_welded_to_its_corners(name):
    r = resolve(catalogue.rebuild(example(name), SI).joint)
    assert "placa columna" in r.pieces
    corners = [e for e in r.edges if e.piece.startswith("columna.") and e.to == "placa columna"
               or e.to.startswith("columna.") and e.piece == "placa columna"]
    assert corners


# ------------------------------------------------------------------------- beams and splices
def test_a_sloping_beam_leans_the_column():
    data = beams.new_connection("x", next(iter(beams.KINDS)))
    flat = catalogue.rebuild(data, SI)
    data = copy.deepcopy(data)
    data["slope"] = 10.0
    lean = catalogue.rebuild(data, SI)
    column = lean.joint.member("columna")
    up = column.axes()[0]
    assert math.degrees(math.acos(abs(up[2]))) == pytest.approx(10.0, abs=1e-6)
    assert len(resolve(lean.joint).pieces) == len(resolve(flat.joint).pieces)
    # a vertical force stays along the column
    along = dict((c, v) for _, c, v in lean.loads["P"])
    assert abs(along["N"]) == pytest.approx(1.0) and abs(along.get("Vz", 0.0)) < 1e-9


def test_a_horizontal_force_turns_the_top_of_the_column():
    """It goes through the axis of the beam, half its depth and the plate above the column."""
    data = beams.new_connection("x", next(iter(beams.KINDS)))
    c = beams.build(data, SI)
    loads = {q: abs(v) for _, q, v in catalogue.rebuild(data, SI).loads["Hx"]}
    assert loads["Vz"] == pytest.approx(1.0)
    assert loads["My"] == pytest.approx(c.beam.shape.d / 2 + c.plate.thickness, rel=0.01)


def test_plates_in_a_cross_are_welded_to_each_other():
    data = hss_splice_project.new_connection("x", "splice_hss_through_plate")
    single = names(catalogue.rebuild(data, SI).joint)
    data["through"]["cross_width"] = "7 in"
    double = catalogue.rebuild(data, SI).joint
    assert len(names(double)) > len(single)
    r = resolve(double)
    assert len({p.name for p in r.pieces.values() if p.name.startswith("placa")}) == 3


@pytest.mark.parametrize("sizes", [
    {}, {"angle_a": "L5X5X1/2", "angle_b": "L5X5X3/8"}])
def test_angles_inside_angles_take_their_fillers(sizes):
    data = {**angles.new_connection("x", angles.KIND_2L), "configuration": "double_nested", **sizes}
    s = angles.build(data, SI)
    r = resolve(catalogue.rebuild(data, SI).joint)
    assert any("relleno" in p for p in r.pieces) == bool(s.nested_filler)
