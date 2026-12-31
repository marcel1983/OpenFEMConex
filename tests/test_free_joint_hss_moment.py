# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Moment connections to HSS columns as free joints: tubes that plates cross, flare-bevel welds at
the corners of a tube and the conversion of the five details."""

import copy
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest
from openconex.core.loads import Method
from openconex.units import Kind, parse

from openfemconex import free_joint_catalog as catalogue
from openfemconex import free_joint_project as fj
from openfemconex import free_joint_report as report
from openfemconex import hss_moment_project, shear_tab_project
from openfemconex.free_joint import (
    Cross,
    Cut,
    Forces,
    FreeJoint,
    JointError,
    Member,
    Plate,
    Weld,
    resolve,
)
from openfemconex.free_joint.mesh import build
from openfemconex.free_joint.shapes import profile_of
from openfemconex.hc_mesh import has_fem
from openfemconex.i18n import set_language
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
EXAMPLES = Path(__file__).parents[1] / "examples"
GRADE = "ASTM A500 Gr. C (rectangular)"
FLAT = {"u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0)}
ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")


def force(text):
    return parse(text, Kind.FORCE) if text else 0.0


def example(name, **changes):
    file = EXAMPLES / ("momento_columna_hss.ocnx" if name.startswith("MT") else
                       "corte_columna_hss.ocnx")
    found = json.loads(file.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    return {**copy.deepcopy(next(c for c in found if c["name"].startswith(name))), **changes}


def square(half):
    return ((-half, -half), (half, -half), (half, half), (-half, half))


def crossed(whole="member", section="HSS10X10X1/2", half=200.0, levels=(150.0,), more=(), **plate):
    """A tube in line with z that goes through horizontal plates."""
    tube = Member("tubo", section, slope=90.0, continuous=True, supported=True, length=500.0,
                  back_length=500.0,
                  grade=GRADE if section.count("X") == 2 else "ASTM A500 Gr. C (round)")
    ops = []
    for i, z in enumerate(levels):
        ops += [Plate(f"placa {i}", 12.7, square(half), origin=(0.0, 0.0, z), **{**FLAT, **plate}),
                Cross("tubo", f"placa {i}", whole)]
    return FreeJoint("cruce", [tube], [*ops, *more])


# ------------------------------------------------------------------------- tube and plate
@pytest.mark.parametrize("section", ["HSS10X10X1/2", "HSS12X8X3/8", "HSS8.625X0.322"])
def test_a_plate_around_a_tube(section):
    joint = crossed(section=section, more=[Weld("filete", "placa 0", "tubo", 6.0, sides=2)])
    r = resolve(joint)
    plate, tube = r.pieces["placa 0"], profile_of(section)
    (hole,) = plate.openings
    x, y = np.array(hole).T
    area = abs(x @ np.roll(y, -1) - y @ np.roll(x, -1)) / 2
    outside = tube.depth * tube.width if tube.kind == "HSS" else math.pi / 4 * tube.depth ** 2
    assert area == pytest.approx(outside, rel=0.05)
    walls_ = [p for n, p in r.pieces.items() if n.startswith("tubo.")]
    assert len(walls_) == len(tube.walls) and not any(p.openings for p in walls_)
    welds = [e for e in r.edges if e.group == "filete"]
    assert len(welds) == len(tube.walls) and {e.piece for e in welds} == {"placa 0"}
    assert sum(np.linalg.norm(e.end - e.start) for e in welds) == pytest.approx(
        2 * (tube.depth + tube.width) if tube.kind == "HSS" else math.pi * tube.depth, rel=0.05)
    assert FreeJoint.from_dict(joint.to_dict()).operations == joint.operations


def test_plates_that_cut_a_tube():
    joint = crossed("plate", levels=(150.0, -150.0), more=[
        Weld("arriba", "tubo", "placa 0", 6.0), Weld("abajo", "tubo", "placa 1", 6.0)])
    r = resolve(joint)
    assert not r.pieces["placa 0"].openings
    long = {}
    for name, p in r.pieces.items():
        if name.startswith("tubo.face_zp"):
            z = [p.world(q)[2] for q in p.outline]
            long[name] = (round(min(z), 2), round(max(z), 2))
    # the stretch with the node keeps its name
    assert long == {"tubo.face_zp": (-143.65, 143.65), "tubo.face_zp_2": (156.35, 500.0),
                    "tubo.face_zp_3": (-500.0, -156.35)}
    for group in ("arriba", "abajo"):  # at both sides of its plate
        assert len([e for e in r.edges if e.group == group]) == 8
    # each stretch is a closed tube, and only the two far ones are held at their ends
    assert len([e for e in r.edges if e.group == "tubo.rolled"]) == 12
    assert fj.piece_label("tubo.face_zp_2") == "tubo: cara +z, tramo 2"
    build(r, 40.0)


@pytest.mark.parametrize("joint, why", [
    (crossed(half=100.0), "no rodea el tubo"),
    (crossed("plate", half=100.0), "no cubre todo el tubo"),
    (crossed("otro"), "qué queda entero"),
    (crossed(levels=(700.0,)), "no cruza todas las caras"),
    (crossed(v=(0.0, 0.0, 1.0)), "no es perpendicular"),
    (crossed(section="W14X90"), "es para tubos")])
def test_what_a_crossing_cannot_do(joint, why):
    with pytest.raises(JointError, match=why):
        resolve(joint)


# ------------------------------------------------------------------------- flare-bevel welds
def on_face(width, process="SMAW", offset=0.0, section="HSS8X8X1/2"):
    half = profile_of(section).depth / 2
    tube = Member("tubo", section, continuous=True, supported=True, length=500.0,
                  back_length=500.0, grade=GRADE)
    plate = Plate("placa", 12.7, ((-100, -width / 2), (100, -width / 2), (100, width / 2),
                                  (-100, width / 2)), origin=(0.0, offset, half + 6.35), **FLAT)
    return FreeJoint("ranura", [tube], [plate, Weld("ranura", "tubo.face_zp", "placa",
                                                    flare=process)])


def test_a_flare_weld_takes_its_throat_from_the_corner():
    r = resolve(on_face(203.2))
    a, b = (e for e in r.edges if e.group == "ranura")
    t = r.pieces["tubo.face_zp"].thickness
    for e in (a, b):  # R = 2t and 5/16 R for SMAW (AISC 360-22 Table J2.2)
        assert e.groove and e.size * math.sqrt(0.5) == pytest.approx(5 / 16 * 2 * t, rel=1e-3)
        assert np.linalg.norm(e.end - e.start) == pytest.approx(200.0, abs=0.1)
    assert sorted((a.start[1], b.start[1])) == pytest.approx([-101.6, 101.6], abs=0.1)
    c, _ = (e for e in resolve(on_face(203.2, "FCAW-G")).edges if e.group == "ranura")
    assert c.size == pytest.approx(2 * a.size, rel=1e-3)  # 5/8 R


def test_a_piece_that_ends_before_the_corner_is_welded_at_its_edge():
    r = resolve(on_face(180.0))  # 11.6 mm before each side, less than 2t
    found = [e for e in r.edges if e.group == "ranura"]
    assert {e.piece for e in found} == {"placa"} and len(found) == 2
    with pytest.raises(JointError, match="ranura acampanada"):
        resolve(on_face(120.0))


@pytest.mark.ccx
@ccx
def test_the_pull_goes_through_a_plate_that_cuts_the_tube(tmp_path):
    P, section = 90e3, "HSS4X4X1/4"
    tube = Member("tubo", section, slope=-90.0, supported=True, length=350.0, grade=GRADE)
    post = Member("poste", section, slope=90.0, length=250.0, grade=GRADE, carries=("N",))
    joint = FreeJoint("pasante", [tube, post], [
        Plate("tapa", 12.7, square(80.0), **FLAT), Cut("poste", "tapa"), Cut("tubo", "tapa"),
        Weld("arriba", "poste", "tapa", 6.0), Weld("abajo", "tubo", "tapa", 6.0),
        Plate("pasante", 12.7, square(80.0), origin=(0.0, 0.0, -150.0), **FLAT),
        Cross("tubo", "pasante", "plate"), Weld("filete", "tubo", "pasante", 6.0)])
    combo = fj.Combination("U", Method.LRFD, {"poste": Forces("poste", N=P)})
    (side,) = fj.solve_combination(joint, combo, tmp_path, fast=True, threads=2)
    assert side.results.converged
    for stretch in ("", "_2"):  # all of it reaches the plate and leaves it
        welds = [w for w in side.results.welds if w.group == "filete" and (
            w.piece.endswith("_2") == bool(stretch))]
        assert len(welds) == 4
        assert abs(sum(w.forces.sum(axis=0)[2] for w in welds)) == pytest.approx(P, rel=0.02)


# ------------------------------------------------------------------------- the five details
@pytest.mark.parametrize("name, groups", [
    ("MT-1", {"diafragma superior columna": 4, "diafragma inferior columna": 4}),
    ("MT-2", {"ala superior": 1, "ala inferior": 1, "filetes alma": 1}),
    ("MT-3", {"placa superior columna": 8, "placa inferior columna": 8}),
    ("MT-4", {"ranura WT superior": 2, "ranura WT inferior": 2}),
    ("MT-7", {"diafragma superior caras": 2, "diafragma superior lados": 2, "ala superior": 1})])
def test_welds_of_each_detail(name, groups):
    data = example(name)
    r = resolve(catalogue.rebuild(data, SI).joint)
    for group, count in groups.items():
        assert len([e for e in r.edges if e.group == group]) == count, group
    around = [e for e in r.edges if e.group.endswith("columna")]
    assert all(e.bearing for e in around)  # the compression goes in contact, as in the catalogue
    mc = hss_moment_project.build(data, SI)
    rows = len([b for b in r.bolts if b.group.startswith("pernos alma")])
    assert rows == mc.web.rows * (2 if mc.two_sided else 1)


@pytest.mark.parametrize("changes", [
    {"column_turned": True}, {"column_end_distance": "150 mm"}, {"two_sided": True},
    {"flange_weld": "fillet", "flange_weld_size": "3/8 in"}, {"web_plate": {"enabled": False}}])
@pytest.mark.parametrize("name", ["MT-2", "MT-3", "MT-4", "MT-5", "MT-7"])
def test_every_option_becomes_rows_that_can_be_solved(name, changes):
    data = example(name)
    data.update({k: {**data[k], **v} if isinstance(v, dict) else v for k, v in changes.items()})
    try:
        mc = hss_moment_project.build(data, SI)
    except ValueError:
        pytest.skip("the catalogue does not take it")
    if not has_fem(mc):  # the plate or the tee is narrower than the tube
        with pytest.raises(catalogue.NotYet, match="más angostas"):
            catalogue.convert(data, SI)
        return
    entry, notes = catalogue.convert(data, SI)
    r = resolve(fj.build(entry, SI))
    build(r, fj.mesh_size(None, True))
    assert ("columna girada" in str(notes)) == ("column_turned" in changes)
    beams = [m for m in entry["members"] if m["name"].startswith("viga")]
    assert len(beams) == 1 + bool(data["two_sided"])
    if "column_end_distance" in changes:
        top = max(p.world(q)[2] for n, p in r.pieces.items() if n.startswith("columna")
                  for q in p.outline)
        assert top == pytest.approx(0.0, abs=0.1)
    for combo in fj.combinations(entry, SI):
        assert "viga" in combo.forces


def test_the_weld_of_a_tapered_diaphragm_goes_along_the_whole_lap():
    """Where the plate is wider than the flange it is welded at the edges of the flange, and past
    there at its own edges."""
    data = example("MT-5")
    r = resolve(catalogue.rebuild(data, SI).joint)
    found = [e for e in r.edges if e.group.startswith("diafragma superior viga")]
    assert {e.piece for e in found} == {"viga.top", "diafragma superior"}
    end = [e for e in found if abs(e.start[0] - e.end[0]) < 1e-6]
    assert len(end) == 1
    for side in (1, -1):
        x = sorted((min(e.start[0], e.end[0]), max(e.start[0], e.end[0])) for e in found
                   if not any(e is q for q in end) and e.start[1] * side > 0)
        assert x[0][0] == pytest.approx(127.0 + 12.7, abs=0.1)  # from the end of the beam
        assert x[-1][1] == pytest.approx(127.0 + 12.7 + 304.8, abs=0.1)
        assert all(a[1] == pytest.approx(b[0], abs=0.1) for a, b in zip(x, x[1:], strict=False))


def test_the_web_stays_away_from_the_column():
    r = resolve(catalogue.rebuild(example("MT-2"), SI).joint)
    ends = {k: min(p.world(q)[0] for q in p.outline)
            for k, p in ((k, r.pieces[f"viga.{k}"]) for k in ("web", "top", "bottom"))}
    assert ends["top"] == ends["bottom"] == pytest.approx(127.0, abs=0.01)  # on the face
    assert ends["web"] == pytest.approx(127.0 + 12.7, abs=0.01)
    tube = Member("tubo", "HSS4X4X1/4", length=500.0, grade=GRADE, supported=True)
    with pytest.raises(JointError, match="con alma"):
        resolve(FreeJoint("x", [tube], [Cut("tubo", web=5.0)]))


def test_the_axial_force_of_the_column_is_the_one_under_the_beams():
    data = example("MT-3")
    entry, _ = catalogue.convert(data, SI)
    own = hss_moment_project.case_values(data, SI)
    for case in entry["cases"]:
        v = own[case["name"]]
        above = force(case["loads"].get("columna", {}).get("N"))
        assert above == pytest.approx(v["V"] + v["V2"] - v["Pc"], abs=20.0)


def test_angles_at_the_corners_of_a_tube():
    data = example("CH-3")
    assert shear_tab_project.build(data, SI).corner_weld
    r = resolve(catalogue.rebuild(data, SI).joint)
    found = [e for e in r.edges if e.group.startswith("ranura")]
    assert len(found) == 2 and all(e.groove for e in found)
    assert sorted(e.start[1] for e in found) == pytest.approx([-76.2, 76.2], abs=0.1)


@pytest.mark.parametrize("name, text, english", [
    ("MT-1", "rodea el tubo", "goes around the tube"),
    ("MT-3", "corta el tubo", "cuts the tube"), ("MT-4", "ranura acampanada", "flare-bevel")])
def test_the_report_names_them(name, text, english):
    r = resolve(catalogue.rebuild(example(name), SI).joint)
    assert text in str(report._operation_rows(r, SI)) + " ".join(report.installation_notes(r))
    set_language("en")
    try:
        assert english in str(report._operation_rows(r, SI))
    finally:
        set_language("es")
