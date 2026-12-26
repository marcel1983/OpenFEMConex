# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Buckling of the plates of a free joint: deck, critical load, bow and check."""

import dataclasses
import math
import shutil

import numpy as np
import pytest
from openconex.core.loads import Method

from openfemconex import free_joint_checks as checks
from openfemconex import free_joint_project as fj
from openfemconex import free_joint_report as report
from openfemconex.free_joint import Cut, Forces, FreeJoint, Member, Plate, Weld, buckling, resolve
from openfemconex.free_joint.fem import solve
from openfemconex.free_joint.mesh import build
from openfemconex.free_joint.shapes import profile_of
from openfemconex.free_joint.steels import expected

FACE, WIDTH, LENGTH, T = 177.8, 200.0, 300.0, 10.0
E, FY = 199948.0, 344.738
EULER = 4 * math.pi ** 2 * E * WIDTH * T ** 3 / 12 / LENGTH ** 2
"""A strip held against turning at both ends [N]."""


def strut():
    """A strip of plate between a column and the end plate of a beam."""
    end = FACE + LENGTH
    return FreeJoint("tira", [
        Member("columna", "W14X90", slope=90.0, continuous=True, length=400.0, supported=True,
               ends="fixed"),
        Member("viga", "W14X90", length=end + 300.0, carries=("N",))],
        [Plate("tapa", 30.0, ((-190, -190), (190, -190), (190, 190), (-190, 190)),
               origin=(end + 15, 0, 0), u=(0, 1, 0), v=(0, 0, 1)),
         Cut("viga", "tapa"),
         Plate("tira", T, ((FACE, -WIDTH / 2), (end, -WIDTH / 2), (end, WIDTH / 2),
                           (FACE, WIDTH / 2)), u=(1, 0, 0), v=(0, 1, 0)),
         Weld("a", "tira", "columna.top"), Weld("b", "tira", "tapa"), Weld("c", "viga", "tapa")])


@pytest.fixture(scope="module")
def mesh():
    return build(resolve(strut()), 30.0)


def half_wave(m, name="tira"):
    """A made-up shape: a half wave of the strip along x."""
    shape = np.zeros((m.solid, 3))
    x = m.nodes[:m.solid, 0]
    on = (x > FACE) & (x < FACE + LENGTH)
    shape[on, 2] = np.sin(math.pi * (x[on] - FACE) / LENGTH)
    return buckling.Buckling(5.0, name, shape)


def test_the_critical_loads_are_read_from_the_file_of_calculix(tmp_path):
    path = tmp_path / "x.dat"
    path.write_text("\n     B U C K L I N G   F A C T O R   O U T P U T\n\n"
                    " MODE NO       BUCKLING\n                FACTOR\n\n"
                    "      1  -0.3500000E+01\n      2   0.7250000E+01\n")
    assert buckling._factors(path) == [-3.5, 7.25]
    assert buckling._factors(tmp_path / "no.dat") == []


def test_the_deck_asks_for_the_shapes_of_the_elastic_joint(tmp_path, mesh):
    path = buckling.write_buckling(tmp_path / "p.inp", mesh, [Forces("viga", N=-1e5)], {})
    text = path.read_text().upper()
    assert "*BUCKLE" in text and "*PLASTIC" not in text and "*STATIC" not in text


def test_the_bow_is_a_two_hundredth_of_the_shorter_side(mesh):
    b = half_wave(mesh)
    bent = buckling.bowed(mesh, b)
    assert b.bow == pytest.approx(WIDTH / 200, rel=0.02)
    moved = np.linalg.norm(bent.nodes[:mesh.solid] - mesh.nodes[:mesh.solid], axis=1)
    assert moved.max() == pytest.approx(b.bow, rel=0.02)
    # it follows the side to which the flat joint already goes
    down = np.zeros((mesh.solid, 3))
    down[:, 2] = -1.0
    other = buckling.bowed(mesh, half_wave(mesh), down)
    assert (other.nodes - mesh.nodes)[:mesh.solid, 2].min() == pytest.approx(-b.bow, rel=0.02)


def test_a_member_that_yields_by_design_is_not_bowed(tmp_path, mesh, monkeypatch):
    waves = [half_wave(mesh, "viga.web").shape, np.zeros((mesh.solid, 3))]
    waves[0][:, 2] = 0.0
    p = mesh.plates["viga.web"]
    ids = p.ids(np.arange(len(p.points)), 0) - 1
    waves[0][ids] = np.sin(p.points[:, :1] / 40.0) * p.piece.normal
    waves[1] = half_wave(mesh).shape
    monkeypatch.setattr(buckling, "_factors", lambda _: [3.0, 6.0])
    monkeypatch.setattr(buckling, "_shapes",
                        lambda _: [(np.arange(1, mesh.solid + 1), w) for w in waves])
    first = buckling.read_buckling(tmp_path / "x", mesh)
    assert (first.factor, first.piece) == (3.0, "viga.web")
    text = buckling.write_buckling(tmp_path / "a.inp", mesh, [Forces("viga", N=-1e5)], {})
    assert "\n4" in text.read_text().upper().partition("*BUCKLE")[2]

    yielding = {n: dataclasses.replace(q, piece=dataclasses.replace(
        q.piece, grade=expected(q.piece.grade))) if q.piece.body == "viga" else q
        for n, q in mesh.plates.items()}
    m = dataclasses.replace(mesh, plates=yielding)
    second = buckling.read_buckling(tmp_path / "x", m)
    assert (second.factor, second.piece) == (6.0, "tira")
    monkeypatch.setattr(buckling, "_factors", lambda _: [3.0])
    monkeypatch.setattr(buckling, "_shapes",
                        lambda _: [(np.arange(1, mesh.solid + 1), waves[0])])
    assert buckling.read_buckling(tmp_path / "x", m).factor == math.inf


def test_check_and_advice():
    lrfd, asd = (checks._buckling(4.0, "tira", m, "U") for m in (Method.LRFD, Method.ASD))
    assert lrfd.ratio == pytest.approx(1 / (0.9 * 0.877 * 4))
    assert asd.ratio == pytest.approx(1.67 / (0.877 * 4))
    assert lrfd.id == "free_joint.buckling.tira" and "crítica" in report.advice_for(lrfd.id)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
def test_a_strip_in_compression(tmp_path):
    """The critical load is that of Euler, and the solution comes from the strip with its bow."""
    N = 0.25 * EULER
    combo = fj.Combination("U", Method.LRFD, {"viga": Forces("viga", N=-N)})
    (side,) = fj.solve_combination(strut(), combo, tmp_path, fast=True, threads=2)
    b = side.results.buckling
    assert side.results.converged and b.piece == "tira"
    assert b.factor * N == pytest.approx(EULER, rel=0.20)
    assert b.bow == pytest.approx(1.0, rel=0.05)
    assert any(c.id == "free_joint.buckling.tira" and c.ratio < 1 for c in side.checks)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
def test_the_axial_force_of_a_continuous_member_goes_through_it(tmp_path):
    """Over the yield load of the section, the model only reaches the part that fits."""
    joint = FreeJoint("columna", [
        Member("columna", "W8X31", slope=90.0, continuous=True, supported=True, length=300.0,
               back_length=300.0),
        Member("placa", "W8X31", length=350.0)],
        [Cut("placa", to="columna.top"), Weld("cjp", "placa", "columna.top")])
    full = 0.9 * FY * profile_of("W8X31").area
    _, r = solve(joint, [Forces("columna", N=1.25 * full)], tmp_path, size=30.0)
    assert not r.converged and r.fraction == pytest.approx(0.8, abs=0.06)
