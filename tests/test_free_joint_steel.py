# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Round tubes, tees, built-up beams, variable depth, groove welds edge to edge and bolts of tubes
in free joints."""

import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest
from openconex.core.checks import Status
from openconex.core.loads import Method
from openconex.core.materials import STEELS
from openconex.core.shapes import aisc_shapes

from openfemconex import free_joint_catalog as catalogue
from openfemconex import free_joint_checks as checks
from openfemconex import free_joint_project as fj
from openfemconex import free_joint_walls as walls
from openfemconex.free_joint import (
    Bolts,
    Cut,
    Forces,
    FreeJoint,
    JointError,
    Member,
    Plate,
    Reduce,
    Taper,
    Weld,
    resolve,
)
from openfemconex.free_joint.fem import FreeResult, WeldLine
from openfemconex.free_joint.mesh import build
from openfemconex.free_joint.shapes import profile_of
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
EXAMPLES = Path(__file__).parents[1] / "examples"
ROUND = "ASTM A500 Gr. C (round)"
ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")


def example(name):
    return next(c for path in sorted(EXAMPLES.glob("*.ocnx"))
                for c in (json.loads(path.read_text(encoding="utf-8")).get("openfemconex") or {})
                .get("connections") or () if c["name"].startswith(name))


def beam(*operations, section="W18X50", **values):
    kw = {"length": 1500.0, "back_length": 1500.0, "supported": True, "continuous": True}
    return resolve(FreeJoint("v", [Member("viga", section, **{**kw, **values})], [*operations]))


# ------------------------------------------------------------------------- shapes
@pytest.mark.parametrize("label", ["HSS6.000X0.250", "HSS16.000X0.500", "PIPE4STD"])
def test_a_round_tube_keeps_its_area(label):
    p, s = aisc_shapes().get(label).properties, profile_of(label)
    assert s.kind == "O" and len(s.walls) % 4 == 0
    assert sum(w.width * w.thickness for w in s.walls) == pytest.approx(p["A"], rel=0.035)
    assert s.inertia("y") == pytest.approx(p["Ix"], rel=0.05)
    assert {"face_0", "face_90", "face_180", "face_270"} <= {w.part for w in s.walls}


def test_a_built_up_beam_by_its_sizes():
    s = profile_of("PL600X200X20X12")
    area = 2 * 200 * 20 + 560 * 12
    assert s.kind == "I" and sum(w.width * w.thickness for w in s.walls) == pytest.approx(area)
    inches = profile_of("PL24X8X3/4X1/2in")
    assert inches.depth == pytest.approx(24 * 25.4)
    assert inches.wall("web").thickness == pytest.approx(12.7)


# ------------------------------------------------------------------------- variable depth
def test_a_flange_that_turns_and_the_web_that_follows_it():
    r = beam(Taper("viga", "bottom", 200.0, 10.0, 400.0))
    assert {"viga.bottom", "viga.bottom_2", "viga.bottom_3"} <= set(r.pieces)
    flat, slope, last = (r.pieces[f"viga.{k}"] for k in ("bottom", "bottom_2", "bottom_3"))
    assert abs(slope.normal @ flat.normal) == pytest.approx(math.cos(math.radians(10)))
    assert last.origin[2] - flat.origin[2] == pytest.approx(400 * math.tan(math.radians(10)))
    # each stretch is joined to the next one and to the web, all along
    rolled = {(e.piece, e.to) for e in r.edges if e.group == "viga.rolled"}
    assert {("viga.bottom_2", "viga.bottom"), ("viga.bottom_3", "viga.bottom_2")} <= rolled
    assert {("viga.web", f"viga.{k}") for k in ("top", "bottom", "bottom_2", "bottom_3")} <= rolled


def test_both_sides_of_a_continuous_member():
    r = beam(Taper("viga", "bottom", 200.0, 5.0), Taper("viga", "bottom", 200.0, 5.0, back=True))
    parts = [r.pieces[f"viga.bottom_{k}"] for k in (2, 3, 4, 5)]
    ends = [p.world(p.outline[1]) for p in parts]
    assert ends[1][0] == pytest.approx(-ends[3][0]) and ends[1][2] == pytest.approx(ends[3][2])


@pytest.mark.parametrize("operation, why", [
    (Taper("viga", "bottom", 200.0, 50.0), "45"),
    (Taper("viga", "bottom", 200.0, 30.0, 700.0), "cuarto"),
    (Taper("viga", "bottom", 200.0, 5.0, 1400.0), "no cabe"),
    (Taper("viga", "web", 200.0, 5.0), "ala"),
    (Reduce("viga", 100.0, 300.0, 30.0), "extremo")])
def test_what_a_flange_cannot_do(operation, why):
    with pytest.raises(JointError, match=why):
        beam(operation)


def test_a_reduced_section():
    r = beam(Reduce("viga", 100.0, 300.0, 30.0), continuous=False, ends="fixed")
    whole = profile_of("W18X50").wall("top")
    for part in ("top", "bottom"):
        p = r.pieces[f"viga.{part}"]
        x, y = np.array(p.outline).T
        assert np.abs(y[np.abs(x - 250.0) < 1e-6]) == pytest.approx([whole.width / 2 - 30.0] * 2)
        area = 0.5 * abs(x @ np.roll(y, 1) - y @ np.roll(x, 1))
        # a shallow arc takes about two thirds of its rectangle
        assert 1500 * whole.width - area == pytest.approx(2 * 2 / 3 * 300 * 30, rel=0.03)
    with pytest.raises(JointError, match="40 %"):
        beam(Reduce("viga", 100.0, 300.0, 70.0), continuous=False, ends="fixed")


# ------------------------------------------------------------------------- edge to edge
def butt(weld, thickness=20.0):
    """Two plates welded by their edges, between two beams that hold and pull."""
    plate = {"u": (1, 0, 0), "v": (0, 1, 0)}
    return FreeJoint("tope", [
        Member("a", "W12X50", azimuth=180.0, supported=True, ends="fixed", length=600.0),
        Member("b", "W12X50", length=600.0, carries=("N",))],
        [Cut("a", point=(-220.0, 0, 0), normal=(-1, 0, 0)),
         Cut("b", point=(220.0, 0, 0), normal=(1, 0, 0)),
         Plate("tapa a", 25.0, ((-160, -160), (160, -160), (160, 160), (-160, 160)),
               origin=(-207.5, 0, 0), u=(0, 1, 0), v=(0, 0, 1)),
         Plate("tapa b", 25.0, ((-160, -160), (160, -160), (160, 160), (-160, 160)),
               origin=(207.5, 0, 0), u=(0, 1, 0), v=(0, 0, 1)),
         Plate("pa", thickness, ((-195, -75), (0, -75), (0, 75), (-195, 75)), **plate),
         Plate("pb", thickness, ((0, -75), (195, -75), (195, 75), (0, 75)), **plate),
         Weld("w1", "a", "tapa a"), Weld("w2", "b", "tapa b"), Weld("w3", "pa", "tapa a"),
         Weld("w4", "pb", "tapa b"), weld])


def test_a_groove_joins_two_edges():
    r = resolve(butt(Weld("tope", "pa", "pb", throat=8.0)))
    (e,) = (e for e in r.edges if e.group == "tope")
    assert e.groove and np.linalg.norm(np.asarray(e.end) - e.start) == pytest.approx(150.0)
    assert not [c for c in checks.layout(r) if ".weld_throat" in c.id and c.status is not Status.OK]
    thin = resolve(butt(Weld("tope", "pa", "pb", throat=4.0)))
    (bad,) = (c for c in checks.layout(thin) if ".weld_throat" in c.id)
    assert bad.status is not Status.OK and checks.least_throat(20.0) == 8
    with pytest.raises(JointError, match="toca"):  # a fillet needs a face
        resolve(butt(Weld("tope", "pa", "pb", 8.0)))


def test_strength_of_a_partial_groove():
    line = WeldLine("t", "a", "b", np.array([50.0]), np.array([100.0]),
                    np.array([[100e3, 0.0, 0.0]]), np.zeros(1), np.zeros(1), np.zeros(1),
                    np.array([0.0, 1.0, 0.0]), 8 * math.sqrt(2), 482.633, groove=True)
    r = checks._groove_check(line, 1000.0, Method.LRFD, "U")
    assert r.capacity == pytest.approx(0.75 * 0.60 * 482.633 * 8)


@pytest.mark.ccx
@ccx
def test_a_partial_groove_carries_the_pull(tmp_path):
    N, joint = 120e3, butt(Weld("tope", "pa", "pb", throat=8.0))
    combo = fj.Combination("U", Method.LRFD, {"b": Forces("b", N=N)})
    (side,) = fj.solve_combination(joint, combo, tmp_path, fast=True, threads=2)
    assert side.results.converged
    lines = [w for w in side.results.welds if w.group == "tope"]
    assert abs(sum(w.forces.sum(axis=0)[0] for w in lines)) == pytest.approx(N, rel=0.02)
    (found,) = (c for c in side.checks if c.id == "free_joint.weld.tope")
    hand = N / 150 / (0.75 * 0.60 * 482.633 * 8)
    assert hand <= found.ratio < 1.35 * hand


# ------------------------------------------------------------------------- bolts of a tube
def side_plates(**bolt):
    """Two plates at the sides of a tube, with bolts through it or blind ones."""
    half = 0.5 * profile_of("HSS6X6X3/8").depth
    ways = {"u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0)}
    tube = Member("tubo", "HSS6X6X3/8", supported=True, continuous=True, length=500.0,
                  back_length=500.0, grade="ASTM A500 Gr. C (rectangular)")
    plates = [Plate(f"placa {k}", 10.0, ((-60, -60), (60, -60), (60, 60), (-60, 60)),
                    origin=(0, 0, z * (half + 5)), **ways) for k, z in (("s", 1), ("i", -1))]
    points = ((-30.0, 0.0), (30.0, 0.0))
    if bolt:
        ties = [Bolts(f"pernos {k}", (f"placa {k}", f"tubo.face_{w}"), points, 16.0,
                      hole=26.0, **ways, **bolt) for k, w in (("s", "zp"), ("i", "zn"))]
    else:
        ties = [Bolts("pernos", ("placa s", "tubo.face_zp", "tubo.face_zn", "placa i"), points,
                      19.05, **ways)]
    return resolve(FreeJoint("lados", [tube], [*plates, *ties]))


def test_a_bolt_through_a_tube_and_a_blind_one():
    through = side_plates()
    assert len(through.bolts) == 2 and all(b.gap for b in through.bolts)
    blind = side_plates(shear=80e3, tension=60e3, phi=0.75)
    assert len(blind.bolts) == 4 and all(b.blind for b in blind.bolts)
    b = blind.bolts[0]
    got = {c.id.split(".")[1]: c for c in checks._blind_checks(b, "g", [(30e3, 15e3)],
                                                               Method.LRFD, "U")}
    assert got["bolt_shear"].ratio == pytest.approx(30 / 60)
    assert got["bolt_tension"].ratio == pytest.approx(15 / 45)
    assert any("fabricante" in n for n in checks.unformulated(blind))


# ------------------------------------------------------------------------- wall of a round tube
def test_a_round_branch_by_hand():
    joint = FreeJoint("T", [
        Member("cordón", "HSS10.000X0.500", grade=ROUND, supported=True, continuous=True,
               length=600.0, back_length=600.0),
        Member("rama", "HSS5.000X0.250", slope=90.0, grade=ROUND, length=400.0)],
        [Cut("rama", to="cordón"), Weld("filetes", "rama", "cordón", 6.0)])
    source = resolve(joint)
    assert walls.is_round(source, "cordón")
    mesh, P = build(source, 40.0), 60e3
    around = sum(float(np.linalg.norm(np.subtract(e.end, e.start))) for e in source.edges
                 if e.group == "filetes")
    lines = []
    for e in source.edges:
        if e.group != "filetes":
            continue
        start, end = np.asarray(e.start), np.asarray(e.end)
        long = float(np.linalg.norm(end - start))
        zero = np.zeros(1)
        lines.append(WeldLine(e.group, e.piece, e.to, np.array([long / 2]), np.array([long]),
                              np.array([[0.0, 0.0, -P * long / around]]), zero, zero, zero,
                              (end - start) / long, e.size, 482.633, start=start))
    res = FreeResult(True, 1.0, {}, [], lines, {}, {})
    found = {c.id.split(".")[1]: c for c in walls.wall_checks(mesh, res, [Forces("rama", N=P)],
                                                              Method.LRFD, "U")}
    D, t = (aisc_shapes().get("HSS10.000X0.500").properties[k] for k in ("OD", "tdes"))
    beta, gamma, Fy = 0.5, D / 2 / t, STEELS[ROUND].Fy
    c = found["wall_yield"]
    Qf = next((s.value for s in c.steps if s.symbol == "Q_f"), 1.0)
    Rn = Fy * t**2 * (3.1 + 15.6 * beta**2) * gamma**0.2 * Qf
    assert c.ratio == pytest.approx(P / (0.90 * Rn), rel=0.03)
    punching = 0.6 * Fy * t * math.pi * 5 * 25.4
    assert found["wall_punching"].ratio == pytest.approx(P / (0.95 * punching), rel=0.03)


# ------------------------------------------------------------------------- from the catalogue
@pytest.mark.parametrize("name, kind, count", [
    ("VSC-7", "Taper", 2), ("VSC-8", "Plate", 21), ("MS-3", "Reduce", 1)])
def test_beams_of_variable_depth_come_from_the_catalogue(name, kind, count):
    entry, _ = catalogue.convert(example(name), SI)
    assert sum(o["op"] == kind for o in entry["operations"]) == count
    offered = set(fj.piece_names(entry))
    assert set(resolve(fj.build(entry, SI)).pieces) <= offered


def test_names_of_the_new_pieces():
    assert fj.piece_label("tubo.face_45") == "tubo: cara a 45°"
    assert fj.piece_label("viga.bottom_2") == "viga: ala −z, tramo 2"
    assert fj.piece_label("cordón.stem") == "cordón: alma"
    assert "viga: ala −z, tramo 2" in fj._readable("no toca a «viga.bottom_2»")
