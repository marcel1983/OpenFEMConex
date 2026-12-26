# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""HSS, channels and angles in the free joints, their fittings, slots and contacts."""

import math
import shutil

import numpy as np
import pytest
from openconex.core.shapes import aisc_shapes

from openfemconex.free_joint import (
    Bolts,
    Cut,
    Forces,
    FreeJoint,
    JointError,
    Member,
    Plate,
    Shape,
    Slot,
    Weld,
    resolve,
)
from openfemconex.free_joint.fem import solve, wall_dent
from openfemconex.free_joint.mesh import _section, build
from openfemconex.free_joint.pieces import centroid
from openfemconex.free_joint.shapes import (
    FAMILIES,
    OWN,
    family_of,
    labels,
    own_label,
    own_like,
    own_sizes,
    profile_of,
)

INCH = 25.4


@pytest.mark.parametrize("label", ["W12X65", "C12X20.7", "MC8X20", "L4X3X1/4", "L4X4X1/2",
                                   "2L4X3X3/8X3/8LLBB", "2L4X3X3/8SLBB", "HSS8X6X3/8"])
def test_the_walls_have_the_properties_of_the_catalogue(label):
    s, p = profile_of(label), aisc_shapes().get(label).properties
    corners = 0.07 if s.kind == "HSS" else 0.035  # the tube has no rounded corners
    assert s.area == pytest.approx(p["A"], rel=corners)
    assert s.inertia("y") == pytest.approx(p["Ix"], rel=corners)
    assert s.plastic("y") == pytest.approx(p["Zx"], rel=corners)
    if s.kind != "C":  # the sloping flanges are thicker next to the web
        assert s.inertia("z") == pytest.approx(p["Iy"], rel=corners)
    assert sum(w.width * w.thickness * w.y for w in s.walls) == pytest.approx(0, abs=1e-6)
    assert sum(w.width * w.thickness * w.z for w in s.walls) == pytest.approx(0, abs=1e-6)
    if p["x"]:
        assert -s.back[0] == pytest.approx(p["x"], abs=0.15 * INCH)
    if p["y"]:
        assert -s.back[1] == pytest.approx(p["y"], abs=0.03 * INCH)


def test_the_catalogue_by_families():
    assert {k: family_of(labels(k)[0]) for k in FAMILIES} == {k: k for k in FAMILIES}
    assert not any(label.count("X") == 1 for label in labels("HSS")  # the round ones
                   if label.startswith("HSS"))
    assert profile_of("2L4X3X3/8X3/8LLBB").width == pytest.approx(6.375 * INCH)
    assert profile_of("2L4X3X3/8LLBB", 12.0).width == pytest.approx(6 * INCH + 12)
    for label in ("HSS6.000X0.2", "PL600X200X20", "X1"):
        with pytest.raises(JointError, match="perfil|HSS"):
            profile_of(label)


TWINS = {"W12X65": "I", "HSS8X4X1/4": "RHS", "HSS6X6X3/8": "SHS", "HSS6.625X0.280": "CHS",
         "C10X20": "U", "L6X4X1/2": "L", "2L6X4X1/2LLBB": "2L", "WT8X25": "T"}


@pytest.mark.parametrize("label, key", TWINS.items())
@pytest.mark.parametrize("inches", [False, True])
def test_a_section_with_the_sizes_of_one_of_the_catalogue_is_the_same(label, key, inches):
    own = own_label(key, own_like(key, label), inches)
    a, b = profile_of(label), profile_of(own)
    assert own_sizes(own)[0] == key and family_of(own) == OWN[key].kind
    assert (a.junctions, a.straight("y")) == (b.junctions, b.straight("y"))
    for p, q in zip(a.walls, b.walls, strict=True):
        assert (p.part, p.way) == (q.part, q.way)
        assert (p.y, p.z, p.width, p.thickness) == pytest.approx(
            (q.y, q.z, q.width, q.thickness), abs=0.02)


def test_an_i_with_different_flanges():
    s = profile_of("PI600X200X16X300X25X12")
    areas = 200 * 16, 300 * 25, 559 * 12
    assert s.area == sum(areas) and (s.depth, s.width) == (600, 300)
    low = (areas[0] * 592 + areas[1] * 12.5 + areas[2] * (25 + 559 / 2)) / s.area
    assert s.wall("bottom").z == pytest.approx(12.5 - low)
    assert s.wall("top").z == pytest.approx(592 - low)
    # half of the area at each side of the plastic axis
    half = (s.area / 2 - areas[1]) / 12
    Z = (areas[1] * (12.5 + half) + 12 * half ** 2 / 2 + 12 * (559 - half) ** 2 / 2
         + areas[0] * (559 - half + 8))
    assert s.plastic("y") == pytest.approx(Z)


def test_a_box_of_plates():
    s = profile_of("BOX400X300X20X16")
    assert s.area == 2 * 300 * 20 + 2 * 360 * 16
    assert s.inertia("y") == pytest.approx((300 * 400 ** 3 - 268 * 360 ** 3) / 12)
    assert s.inertia("z") == pytest.approx((400 * 300 ** 3 - 360 * 268 ** 3) / 12)
    assert s.torsion == pytest.approx(0.6 * 2 * 16 * 380 * 284)


@pytest.mark.parametrize("label", ["RHS100X50X30", "CHS100X60", "PL100X200X60X12", "U100X8X6X10",
                                   "T10X100X12X5", "L100X75X90mm", "BOX400X300X20X160"])
def test_sizes_that_do_not_make_a_section_are_refused(label):
    with pytest.raises(JointError, match="no forman una sección"):
        profile_of(label)


def one(section: str, **values) -> FreeJoint:
    return FreeJoint("una", [Member("a", section, supported=True, length=600, **values)])


@pytest.mark.parametrize("section", ["C8X11.5", "L4X3X3/8", "2L4X4X1/2X3/8", "HSS6X4X1/4",
                                     "PI300X100X10X160X16X8", "BOX200X150X12X8", "U200X75X11X8",
                                     "L100X75X8mm", "T200X200X16X10"])
def test_a_shape_is_one_body(section):
    r, s = resolve(one(section)), profile_of(section)
    assert len(r.edges) == len(s.junctions) * (1 if s.kind != "HSS" else 1)
    m = build(r, 25.0)
    areas = sum(float(p.areas().sum()) * p.piece.thickness for p in m.plates.values())
    assert areas == pytest.approx(600 * s.area, rel=1e-6)
    # the same moments of area in space, from the centroid
    y, z = (sum(p.piece.origin[k] * p.piece.area * p.piece.thickness for p in m.plates.values())
            for k in (1, 2))
    assert (y, z) == pytest.approx((0, 0), abs=1e-3)


def test_the_back_of_an_angle_at_the_node():
    r = resolve(one("L4X3X3/8", reference="back", offset=(10.0, 20.0)))
    long, short = r.pieces["a.leg_z"], r.pieces["a.leg_y"]
    corners = np.array([p.world(q, w * p.thickness / 2) for p in (long, short)
                        for q in p.outline for w in (-1, 1)])
    assert corners.min(axis=0)[1:] == pytest.approx([10, 20])
    assert corners.max(axis=0)[1:] == pytest.approx([10 + 3 * INCH, 20 + 4 * INCH])
    at = centroid(r.joint.member("a"))
    assert r.ends[0].point[1:] == pytest.approx(at)
    assert at[0] > 10 and at[1] > 20


# ------------------------------------------------------------------------- a slotted tube
def slotted() -> FreeJoint:
    """An HSS brace with a slot for a gusset that hangs from a W beam."""
    return FreeJoint("riostra", [
        Member("viga", "W12X40", supported=True, continuous=True, length=300),
        Member("riostra", "HSS4X4X1/4", slope=-90, length=700, carries=("N",))], [
        Cut("riostra", point=(0, 0, -250), normal=(0, 0, -1)),
        Plate("cartela", 12.7, ((-120, -400), (120, -400), (120, 0), (-120, 0)),
              cut_to=("viga.bottom",)),
        Slot("riostra", "cartela", 160.0),
        Weld("filetes", "riostra", "cartela", 6.0),
        Weld("cartela-viga", "cartela", "viga.bottom", 8.0)])


def test_a_plate_in_the_slot_of_a_tube():
    r = resolve(slotted())
    walls = [p for p in r.pieces.values() if p.body == "riostra"]
    cut = [p for p in walls if len(p.outline) == 8]
    assert len(walls) == 4 and len(cut) == 2
    gross = 4 * INCH * 450
    assert cut[0].area == pytest.approx(gross - 160 * 12.7) \
        or cut[0].area == pytest.approx(gross - 160 * 12.7 - 2 * cut[0].thickness * 450)
    edges = [e for e in r.edges if e.group == "filetes"]
    assert len(edges) == 4  # two sides of each slot, not its bottom
    for e in edges:
        assert np.linalg.norm(e.end - e.start) == pytest.approx(150)  # the gusset ends before
        p = r.pieces[e.piece]
        assert len(e.faces) == 1
        out = e.faces[0] * p.normal
        assert out @ (p.origin - [0, 0, p.origin[2]]) > 0  # outside the tube
    m = build(r, 25.0)
    normals = [f.normal @ np.array([0, 1, 0]) for f in m.fillets if f.edge.group == "filetes"]
    assert sorted(np.round(normals)) == [-1, -1, 1, 1]


def test_slots_say_what_is_wrong():
    joint = slotted()
    joint.operations[2] = Slot("riostra", "cartela", 900.0)
    with pytest.raises(JointError, match="más larga"):
        resolve(joint)
    joint.operations[2] = Slot("viga", "cartela", 100.0)
    with pytest.raises(JointError, match="tubos"):
        resolve(joint)


# ------------------------------------------------------------------------- fittings
def seat() -> FreeJoint:
    """A W beam on a seat angle welded to a column, with a gap at its end."""
    column, beam = (aisc_shapes().get(n).to_ishape() for n in ("W12X65", "W12X26"))
    face = column.d / 2
    return FreeJoint("asiento", [
        Member("columna", "W12X65", slope=90, supported=True, continuous=True),
        Member("viga", "W12X26", length=900, carries=("N", "Vz"))], [
        Cut("viga", "columna.top", 12.0),
        Shape("asiento", "L6X4X1/2", 150.0, (face, 0, -beam.d / 2), u=(0, 1, 0), v=(0, 0, -1)),
        Weld("filetes", "asiento", "columna.top", 8.0),
        Bolts("pernos", ("asiento.leg_y", "viga.bottom"), ((face + 60, -40), (face + 60, 40)),
              20.0, u=(1, 0, 0), v=(0, 1, 0))])


def test_a_seat_angle():
    r = resolve(seat())
    down, out = r.pieces["asiento.leg_z"], r.pieces["asiento.leg_y"]
    beam = aisc_shapes().get("W12X26").to_ishape()
    assert down.origin[2] == pytest.approx(-beam.d / 2 - 3 * INCH)
    assert out.origin[2] == pytest.approx(-beam.d / 2 - INCH / 4)
    welded = {(e.piece, e.index) for e in r.edges if e.group == "filetes"}
    assert {p for p, _ in welded} == {"asiento.leg_z"}  # the outstanding leg starts beyond it
    assert len(welded) == 4
    assert ("viga.bottom", "asiento.leg_y") in r.touching() \
        or ("asiento.leg_y", "viga.bottom") in r.touching()


def test_the_heel_of_a_lapped_angle_is_not_welded_inside():
    """An angle with its short leg on a plate: one fillet at the toe and one at the heel."""
    joint = FreeJoint("angular", [
        Member("a", "L4X3X3/8", reference="back", length=500, supported=True)], [
        Plate("placa", 10.0, ((0, -100), (150, -100), (150, 200), (0, 200)),
              origin=(0, 0, -5.0), v=(0, 1, 0)),
        Weld("filetes", "a", "placa", 6.0, sides=2)])
    edges = [e for e in resolve(joint).edges if e.group == "filetes"]
    heel = [e for e in edges if e.piece == "a.leg_z"]
    toe = [e for e in edges if e.piece == "a.leg_y"]
    assert len(heel) == 1 and len(heel[0].faces) == 1
    # the short edge at the end and the toe
    assert sorted(round(float(np.linalg.norm(e.end - e.start))) for e in toe) == [67, 150]


def test_the_foot_of_a_fillet_turns_with_the_whole_thickness():
    x = np.array([[0.0, 0.0, -5.0], [0.0, 0.0, 0.0], [0.0, 0.0, 5.0]])
    terms = _section(x, np.array([1, 2, 3]), np.array([0.0, 0.0, 9.0]))
    w = np.array([v for _, v in terms])
    assert w.sum() == pytest.approx(1.0) and w @ x[:, 2] == pytest.approx(9.0)
    assert w == pytest.approx([1 / 3 - 0.9, 1 / 3, 1 / 3 + 0.9])
    assert _section(x, np.array([1, 2, 3]), np.array([1.0, 0.0, 9.0])) == []  # not in line


def test_a_filler_presses_on_part_of_the_end_of_a_thicker_plate():
    side = profile_of("W12X26").depth / 2

    def plate(name, t, low, high, y):
        return Plate(name, t, ((low, side), (high, side), (high, side + 80), (low, side + 80)),
                     origin=(0, y, 0), v=(0, 0, 1))

    r = resolve(FreeJoint("placas", [Member("a", "W12X26", length=600, supported=True)], [
        plate("gruesa", 16.0, 100, 200, 0.0), Weld("f1", "gruesa", "a.top", 6.0),
        plate("relleno", 4.0, 200, 300, 6.0), Weld("f2", "relleno", "a.top", 3.0)]))
    assert [(p, q) for p, q, _ in r.bearing()] == [("relleno", "gruesa")]
    m = build(r, 20.0)
    pressed = [c for c in m.contacts if abs(c.normal[0]) > 0.99]
    assert sum(c.area for c in pressed) == pytest.approx(80 * 4, rel=0.02)


@pytest.mark.parametrize("filler", [4.0, 10.0])
def test_a_loose_filler_takes_no_bearing_from_its_bolts(filler):
    """Between two plates the bolt bears on them alone, and its shear is that of §J5.2."""
    a = Member("a", "W12X26", length=600, supported=True)
    web = profile_of(a.section).wall("web").thickness / 2

    def plate(name, t, high, y):
        return Plate(name, t, ((420, -40), (high, -40), (high, 40), (420, 40)), origin=(0, y, 0))

    joint = FreeJoint("placas", [a], [
        plate("suelta", filler, 580, web + filler / 2), plate("otra", 12.0, 700, web + filler + 6),
        Bolts("p", ("a.web", "suelta", "otra"), ((500.0, 0.0),), 20.0)])
    r = resolve(joint)
    assert r.fillers() == {"suelta"}
    inches = filler / 25.4
    factor = 1.0 if inches <= 0.25 else 1 - 0.4 * (inches - 0.25)
    planes = build(r, 20.0).planes
    bolt = r.bolts[0]
    assert [p.series for p in planes] == [2, 2]
    assert [p.strength for p in planes] == pytest.approx([factor * bolt.Fnv * bolt.area] * 2)
    # with a weld it is one more plate, that takes its part
    welded = FreeJoint("placas", joint.members, [
        *joint.operations, Weld("f", "suelta", "a.web", 3.0)])
    assert resolve(welded).fillers() == set()


def test_touching_pieces_press_without_bolts():
    joint = FreeJoint("placas", [Member("a", "W12X26", length=600, supported=True)], [
        Plate("apoyada", 10.0, ((100, -60), (300, -60), (300, 60), (100, 60)),
              origin=(0, 0, profile_of("W12X26").depth / 2 + 5), v=(0, 1, 0)),
        Weld("filetes", "apoyada", "a.top", 6.0),
        Plate("de pie", 10.0, ((100, 0), (300, 0), (300, 80), (100, 80)), origin=(
            0, 0, profile_of("W12X26").depth / 2 + 10), v=(0, 0, 1)),
        Weld("filetes 2", "de pie", "apoyada", 6.0, edges=(1,))])
    with pytest.raises(JointError, match="ningún borde"):
        resolve(joint)
    joint.operations[-1] = Weld("filetes 2", "de pie", "apoyada", 6.0)
    r = resolve(joint)
    assert [set(p) for p in r.touching()] == [{"a.top", "apoyada"}]
    assert r.bearing() == []  # its edge is welded
    r.edges = [e for e in r.edges if e.group != "filetes 2"]
    assert [(p, q) for p, q, _ in r.bearing()] == [("de pie", "apoyada")]
    m = build(r, 25.0)
    area = {}
    for c in m.contacts:
        key = tuple(np.round(c.normal) + 0.0)
        area[key] = area.get(key, 0.0) + c.area
    assert sum(area.values()) == pytest.approx(200 * 120 + 200 * 10, rel=0.02)
    assert set(area) == {(0.0, 0.0, 1.0)}  # from the one below to the one above


def test_the_dent_of_a_wall_is_measured_from_its_corners():
    joint = FreeJoint("tubo", [Member("a", "HSS8X8X1/4", length=500, supported=True)])
    m = build(resolve(joint), 25.0)
    p, u = m.plates["a.face_zp"], np.zeros((m.solid, 3))
    assert p.piece.outside == 1
    y = m.nodes[:m.solid, 1]
    u[:, 2] = 3.0 + 0.01 * y  # moves and turns as a whole
    assert wall_dent(p, u) == pytest.approx(0.0, abs=1e-9)
    u[:, 2] += 2.0 * (1 - (y / 101.6) ** 2)
    assert wall_dent(p, u) == pytest.approx(2.0, rel=0.02)
    for part, way in (("face_zp", 2), ("face_zn", -2), ("face_yp", 1), ("face_yn", -1)):
        piece = m.plates["a." + part].piece
        out = piece.outside * piece.normal  # to the outside of the tube
        assert out[abs(way)] == pytest.approx(math.copysign(1, way))


# ------------------------------------------------------------------------- CalculiX
ccx = [pytest.mark.ccx,
       pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")]


@pytest.mark.parametrize("section", [
    pytest.param(s, marks=ccx) for s in ("HSS6X4X1/4", "C8X11.5", "2L4X4X1/2X3/8",
                                              "PI250X120X10X180X16X8", "BOX200X150X12X8")])
def test_a_cantilever_of_each_shape(section, tmp_path):
    """Deflection of beam theory: the walls work together. A plate at the free end and a short
    W beam bring the shear; its moment is zero at the plate."""
    s, L, V, t, arm = profile_of(section), 1200.0, 2000.0, 20.0, 150.0
    joint = FreeJoint("voladizo", [
        Member("a", section, length=L, supported=True),
        Member("b", "W12X65", azimuth=180, length=t + arm, carries=("Vz", "My"))], [
        Plate("placa", t, ((-160, -160), (160, -160), (160, 160), (-160, 160)),
              origin=(-t / 2, 0, 0), u=(0, 1, 0)),
        Cut("b", point=(-t, 0, 0), normal=(-1, 0, 0)),
        Weld("a", "a", "placa"), Weld("b", "b", "placa")])
    _, r = solve(joint, [Forces("b", Vz=-V)], tmp_path, method=None, size=20.0)
    assert r.converged
    EI, GA = 200e3 * s.inertia("y"), 200e3 / 2.6 * s.shear_area("z")
    expected = V * L ** 3 / 3 / EI + V * L / GA + V * L ** 2 / 2 / EI * (t + arm)
    assert -r.ends["b"][0][2] == pytest.approx(expected, rel=0.05)
