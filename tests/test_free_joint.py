# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Free joints: pieces, mesh and laws. The CalculiX cases are in ``test_free_joint_fem.py``."""

import json
import math

import numpy as np
import pytest
from openconex.core.loads import Method
from openconex.core.shapes import aisc_shapes

from openfemconex.free_joint import (
    Bolts,
    Cut,
    EndPlate,
    Forces,
    FreeJoint,
    JointError,
    Member,
    Plate,
    Weld,
    resolve,
)
from openfemconex.free_joint.fem import (
    _bolt_springs,
    _held,
    _tension_law,
    end_loads,
    held,
    swayless,
    weld_curve,
    weld_limit,
    weld_strength,
)
from openfemconex.free_joint.mesh import build
from openfemconex.free_joint.pieces import standard_hole

INCH = 25.4


def shape_of(label):
    return aisc_shapes().get(label).to_ishape()


def shear_tab(**changes) -> FreeJoint:
    """A W16X50 on the flange of a W14X90 with a plate, four bolts and two fillets."""
    column, beam = shape_of("W14X90"), shape_of("W16X50")
    face, t = column.d / 2, 0.25 * INCH
    line = face + 3 * INCH
    half, end = 5.75 * INCH, face + 4.5 * INCH
    operations = {
        "cut": Cut("viga", to="columna.top", gap=0.5 * INCH),
        "plate": Plate("placa", t, ((0, -half), (end, -half), (end, half), (0, half)),
                       origin=(0, beam.tw / 2 + t / 2, 0), member="viga",
                       cut_to=("columna.top",)),
        "bolts": Bolts("pernos", ("placa", "viga.web"),
                       tuple((line, (1.5 - k) * 3 * INCH) for k in range(4)), 0.75 * INCH),
        "weld": Weld("soldadura", "placa", "columna.top", 3 / 16 * INCH), **changes}
    return FreeJoint("placa simple", [
        Member("columna", "W14X90", slope=90, continuous=True, length=600, back_length=600,
               supported=True),
        Member("viga", "W16X50", length=face + 900, carries=("N", "Vz", "My"))],
        [o for o in operations.values() if o is not None])


# ------------------------------------------------------------------------- pieces
def test_axes_are_right_handed_with_the_web_in_a_vertical_plane():
    for azimuth, slope, roll in ((0, 0, 0), (30, 40, 0), (200, -60, 25), (0, 90, 0), (0, -90, 0)):
        x, y, z = Member("b", "W8X21", azimuth, slope, roll).axes()
        assert np.cross(x, y) == pytest.approx(z, abs=1e-12)
        if roll == 0:
            assert y[2] == pytest.approx(0, abs=1e-12)  # the web stays in a vertical plane


def test_the_pieces_of_a_shear_tab():
    r = resolve(shear_tab())
    column, beam = shape_of("W14X90"), shape_of("W16X50")
    assert set(r.pieces) == {f"{m}.{p}" for m in ("columna", "viga")
                             for p in ("web", "top", "bottom")} | {"placa"}
    plate = np.array(r.pieces["placa"].outline)
    assert np.ptp(plate, axis=0) == pytest.approx([4.5 * INCH, 11.5 * INCH])
    web = np.array(r.pieces["viga.web"].outline)
    assert web[:, 0].min() == pytest.approx(column.d / 2 + 0.5 * INCH)
    assert np.ptp(web[:, 1]) == pytest.approx(beam.d - 2 * beam.tf)
    assert [h[2] for h in r.pieces["placa"].holes] == [pytest.approx(13 / 16 * INCH)] * 4
    assert len(r.bolts) == 4 and all(len(b.planes) == 1 for b in r.bolts)
    weld = next(e for e in r.edges if e.group == "soldadura")
    assert np.linalg.norm(weld.end - weld.start) == pytest.approx(11.5 * INCH)
    assert weld.faces == (1, -1)


def test_the_joint_goes_through_a_file():
    joint = shear_tab()
    again = FreeJoint.from_dict(json.loads(json.dumps(joint.to_dict())))
    assert again == joint


@pytest.mark.parametrize(("change", "text"), [
    ({"weld": None}, "placa"),
    ({"weld": Weld("s", "placa", "viga.top", 5.0)}, "ningún borde"),
    ({"weld": Weld("s", "placa", "nada", 5.0)}, "nada"),
    ({"bolts": Bolts("p", ("placa", "viga.web"), ((0.0, 0.0),), 19.0)}, "cae fuera"),
    ({"bolts": Bolts("p", ("placa", "viga.top"), ((250.0, 0.0),), 19.0)}, "paralelas"),
    ({"bolts": Bolts("p", ("placa", "columna.web"), ((250.0, 0.0),), 19.0)}, "cae fuera"),
])
def test_bad_joints_say_what_is_wrong(change, text):
    with pytest.raises(JointError, match=text):
        resolve(shear_tab(**change))


def test_unknown_data_is_refused():
    data = shear_tab().to_dict()
    data["operations"][0]["op"] = "Magic"
    with pytest.raises(JointError, match="Magic"):
        FreeJoint.from_dict(data)


def test_end_plate_on_a_sloping_beam():
    joint = FreeJoint("n", [
        Member("columna", "W12X65", slope=90, continuous=True, supported=True),
        Member("viga", "W12X26", slope=20.0)],
        [EndPlate("placa", "viga", "columna.top", 20.0, 200.0, 220.0, -220.0),
         Bolts("pernos", ("placa", "columna.top"), ((-60, 200), (60, 200), (-60, -200), (60, -200)),
               19.0, member="", origin=(shape_of("W12X65").d / 2, 0,
                                        shape_of("W12X65").d / 2 * math.tan(math.radians(20))),
               u=(0, 1, 0), v=(0, 0, 1)),
         Weld("ala", "viga.top", "placa"), Weld("ala2", "viga.bottom", "placa"),
         Weld("alma", "viga.web", "placa", 6.0)])
    r = resolve(joint)
    plate = r.pieces["placa"]
    assert abs(plate.normal[0]) == pytest.approx(1.0)  # on the face of the column
    # the web is cut square to the plate, not to the beam
    web = r.pieces["viga.web"]
    near = sorted(web.world(p)[0] for p in web.outline)[:2]
    assert near == pytest.approx([shape_of("W12X65").d / 2 + 20.0] * 2)


def test_standard_holes():
    assert standard_hole(0.75 * INCH) == pytest.approx(13 / 16 * INCH)
    assert standard_hole(1.0 * INCH) == pytest.approx(1.125 * INCH)


# ------------------------------------------------------------------------- mesh
@pytest.fixture(scope="module")
def mesh():
    return build(resolve(shear_tab()), 25.0)


def test_the_mesh_has_the_volume_of_the_pieces(mesh):
    corners = [(0, 1, 3, 4), (1, 2, 3, 6), (1, 3, 4, 6), (3, 4, 6, 7), (1, 4, 5, 6)]
    for name in ("placa", "viga.web"):
        plate = mesh.plates[name]
        x = mesh.nodes[plate.cells - 1]
        volume = sum(abs(np.einsum("ij,ij->i", np.cross(x[:, b] - x[:, a], x[:, c] - x[:, a]),
                                   x[:, d] - x[:, a])).sum() / 6 for a, b, c, d in corners)
        p = np.array(plate.piece.outline)
        q = np.roll(p, -1, axis=0)
        area = abs((p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]).sum()) / 2
        holes = sum(math.pi * d**2 / 4 for _, _, d in plate.piece.holes)
        assert volume == pytest.approx((area - holes) * plate.piece.thickness, rel=0.005)


def test_the_fillets_add_up_to_their_edges(mesh):
    fillets = [w for w in mesh.fillets if w.edge.group == "soldadura"]
    assert len(fillets) == 2
    for w in fillets:
        assert sum(w.lengths) == pytest.approx(11.5 * INCH)
        assert np.linalg.norm(w.normal) == pytest.approx(1.0)


def test_the_auxiliary_points_follow_a_rigid_motion(mesh):
    turn = np.array([0.1, -0.2, 0.3])
    moved = np.cross(turn, mesh.nodes) + [1.0, 2.0, 3.0]
    for node, terms in mesh.ties:
        assert sum(w * moved[i - 1] for i, w in terms) == pytest.approx(moved[node - 1], abs=1e-6)


# ------------------------------------------------------------------------- laws and loads
def test_weld_strength_and_law():
    # 1/4 in fillet of E70: 1.392 kips/in per sixteenth (AISC Manual Part 8), LRFD
    r = 0.75 * weld_strength(0.25 * INCH, 70 * 6.894757)
    assert r * INCH / 4448.2216 == pytest.approx(4 * 1.392, rel=1e-3)
    assert weld_strength(6.0, 482.6, 90) == pytest.approx(1.5 * weld_strength(6.0, 482.6))
    law = weld_curve(100.0, 6.0)
    assert law[-1][0] == pytest.approx(100.0)
    assert law[-1][1] == pytest.approx(0.209 * 6.0 * 2**-0.32)
    assert weld_limit(6.0, 0.0) == pytest.approx(0.17 * 6.0)


def test_bolts_pull_up_to_their_strength(mesh):
    plane = mesh.planes[0]
    k, strength = _bolt_springs(plane, None)
    # A325 3/4 in: 90 ksi (Table J3.2)
    assert 4 * strength == pytest.approx(90 * 6.894757 * math.pi / 4 * (0.75 * INCH) ** 2, rel=0.01)
    assert _bolt_springs(plane, Method.LRFD)[1] == pytest.approx(0.75 * strength, rel=1e-6)
    force, stretch = zip(*_tension_law(k, strength), strict=True)
    assert force[2] / stretch[2] == pytest.approx(k)
    assert force[3] < 1.05 * strength and abs(force[0]) < 1e-3 * k * 10


def test_loads_go_to_the_end_with_their_moment(mesh):
    F, M = end_loads(mesh, [Forces("viga", Vz=-1000.0, position=200.0)])["viga"]
    end = next(e for e in mesh.ends if e.member == "viga")
    # the moment about the section where they are given is zero
    assert M + np.cross(end.point - [200.0, 0, 0], F) == pytest.approx([0, 0, 0], abs=1e-6)
    assert F == pytest.approx([0, 0, -1000.0])


def test_forces_that_a_member_does_not_carry_are_held():
    joint = shear_tab()
    assert held(joint, "viga", 1) == ([1], [0, 2])
    assert held(joint, "columna", -1) == ([0, 1, 2], [0])
    rows = _held([np.array([0.6, 0.0, 0.8]), np.array([0.0, 1.0, 0.0])])
    free = np.array([0.8, 0.0, -0.6])
    assert [sum(c * free[k] for k, c in row) for row in rows] == pytest.approx([0, 0])
    first = [row[0][0] for row in rows]
    assert not any(k in first for row in rows for k, _ in row[1:])


def test_a_w_is_welded_on_both_faces_of_its_flanges():
    """The web takes only the middle of the inner face of a flange."""
    joint = FreeJoint("base", [
        Member("viga", "W18X50", supported=True, continuous=True, length=500.0),
        Member("columna", "W10X49", slope=90.0, length=600.0)],
        [Cut("columna", to="viga.top"), Weld("filetes", "columna", "viga.top", 8.0)])
    edges = [e for e in resolve(joint).edges if e.group == "filetes"]
    assert {e.piece.split(".")[1]: len(e.faces) for e in edges} == {"web": 2, "top": 2,
                                                                    "bottom": 2}


def test_a_member_in_compression_does_not_sway_where_it_is_not_loaded():
    assert swayless([Forces("a", N=-1.0, Vz=2.0), Forces("b", N=1.0), Forces("c", N=-1.0),
                     Forces("d", N=-1.0, Mz=1.0)]) == {"a": [1], "c": [1, 2], "d": [2]}
