# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of a truss joint with a spliced chord: mesh, statics, deck, curves, report."""

import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest
from openconex.connections.truss.chord_splice import _axes, cut_forces, piece_actions
from openconex.units import UnitSystem

from openfemconex import ar_fem, gj_curves, gj_splice_fem, gj_splice_mesh
from openfemconex import gusset_joint_project as gj
from openfemconex import truss_end_project as te
from openfemconex.ar_fem import CJP
from openfemconex.holes import hole_diameter

UNITS = UnitSystem()
EXAMPLE = Path(__file__).parents[1] / "examples" / "apoyo_empalme_armadura.ocnx"
needs_ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
CUBE = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                 [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) / 8.0


def example(name, **splice):
    connections = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    data = next(c for c in connections if c["name"].startswith(name))
    data["splice"].update(splice)
    return data


def spliced(kind="plate_joint_angles", config="k", **splice):
    data = gj.new_connection("NC-1", kind, config)
    data["splice"] = {"on": True, **splice}
    return data


def volume(m, part):
    x = m.nodes[part.cells - 1]
    return 8.0 * np.linalg.det(np.einsum("na,enb->eab", CUBE, x)).sum()


CASES = {
    "2L": spliced(),
    "2L sin placa": spliced(plate=False),
    "2L con quiebre": spliced(slope_left="-8", slope_right="3"),
    "2L con relleno": spliced(section_right="L4X3X1/4", shift="3/8 in"),
    "2L con cartela empernada": {**spliced(), "chord": {**spliced()["chord"],
                                                        "section": "L5X3X3/8",
                                                        "joint": "bolts"}},
    "T": spliced("plate_joint_tee"),
    "T en cumbrera, soldada": spliced("plate_joint_tee", "kt", slope_left="8", slope_right="8",
                                      plate_joint="weld"),
}


# ------------------------------------------------------------------------- mesh
@pytest.mark.parametrize("case", CASES)
def test_mesh(case):
    j = gj.build(CASES[case], UNITS)
    m = gj_splice_mesh.build_model(j, fast=True)
    for part in m.parts:
        x = m.nodes[part.cells - 1]
        assert (np.linalg.det(np.einsum("na,enb->eab", CUBE, x)) > 0.0).all(), part.name
    # each piece goes from its end to its cut section with the area of its shape
    for side, p in j.pieces.items():
        parts = [q for q in m.parts if q.name.startswith(f"chord_{side}")]
        far = _axes(j, side).of(m.beam_points[side])[0]
        assert sum(volume(m, q) for q in parts) == pytest.approx(
            p.chord.area * (far - p.setback), rel=0.05)
        assert len(m.beam_ends[side]) >= 20
    # the weights give the motion of the node of the joint
    xyz = sum(w * m.nodes[i - 1] for i, w in m.axis)
    assert xyz[[0, 2]] == pytest.approx([0.0, 0.0], abs=1e-6)
    groups = {w.group for w in m.welds} | {b.group for b in m.bolts}
    plate = {f"chord_{s}.plate" for s in j.pieces}
    assert plate <= groups if j.plate is not None else not plate & groups
    assert CJP in groups or {f"chord_{s}.web" for s in j.pieces} <= groups


@pytest.mark.parametrize("case", ["2L", "2L con quiebre", "2L con relleno",
                                  "T en cumbrera, soldada"])
def test_the_plate_crosses_the_cut_in_one_part(case):
    j = gj.build(CASES[case], UNITS)
    m = gj_splice_mesh.build_model(j, fast=True)
    plate, pl = m.part(gj_splice_mesh.PLATE), j.plate
    runs = {s: te.plate_run(j, s) for s in j.pieces}
    filler = sum(f * pl.width * (runs[s] - j.pieces[s].setback)
                 for s, f in zip(("left", "right"), j.filler, strict=True))
    holes = sum(math.pi / 4 * hole_diameter(b.d)**2 * (
        pl.thickness + (j.filler[0] if b.point[0] < j.cut else j.filler[1]))
                for b in m.bolts if b.group.endswith(".plate"))
    assert volume(m, plate) == pytest.approx(
        pl.thickness * pl.width * sum(runs.values()) + filler - holes, rel=0.02)
    # it touches the outstanding legs of both pieces, and the pieces do not touch each other
    x = m.nodes[plate.cells - 1].mean(axis=1)[:, 0]
    assert x.min() < j.cut < x.max()
    for side, p in j.pieces.items():
        ax, node = _axes(j, side), j.chord_left.chord.e
        for q in (q for q in m.parts if q.name.startswith(f"chord_{side}")):
            s = [ax.of((x, z - node))[0] for x, _, z in m.nodes[np.unique(q.cells) - 1]]
            assert min(s) == pytest.approx(p.setback, abs=1e-3)
    level = [ax.of((x, z - j.chord_left.chord.e))[1] for i, _, axis, *_ in m.contacts
             if axis != 1 and m.nodes[i - 1][0] > j.cut
             for ax in [_axes(j, "right")] for x, _, z in [m.nodes[i - 1]]]
    assert level and np.abs(level).max() < 1e-3


# ------------------------------------------------------------------------- statics and deck
@pytest.mark.parametrize("case", CASES)
def test_deck_is_in_equilibrium(tmp_path, case):
    data = CASES[case]
    for c in data["cases"]:
        c.update(V0="5 kN", F0="-10 kN", H0="4 kN", M0="2 kN*m")
    j = gj.build(data, UNITS)
    f = gj.combinations(data, UNITS)[-1].forces(j)
    m = gj_splice_mesh.build_model(j, fast=True)
    text = gj_splice_fem.write_inp(tmp_path / "m.inp", m, j, f).read_text()
    num, node = gj_splice_fem.numbering(m), j.chord_left.chord.e
    at = {i: np.asarray(p) for i, p in enumerate(m.nodes, start=1)}
    for side, (u, w) in m.beam_points.items():
        at[num.chord[side][0]] = np.array([u, 0.0, node + w])
    turns = {ids[1] for ids in num.chord.values()}
    braces = {ids[2]: side for side, ids in num.braces.items()}
    force, moment = np.zeros(3), 0.0
    for line in text.split("*CLOAD\n")[1].split("*")[0].splitlines():
        i, dof, v = line.split(",")
        i, dof, v = int(i), int(dof), float(v)
        if i in turns:
            assert dof == 2
            moment += v
            continue
        F = np.zeros(3)
        if i in braces:
            ex, ez = m.brace_axes[braces[i]]
            F, x = v * np.array([ex, 0.0, ez]), np.asarray(m.brace_points[braces[i]])
        else:
            F[dof - 1], x = v, at[i]
        force += F
        moment += x[2] * F[0] - x[0] * F[2]
    size = max(abs(f.of(s)) for s in j.base.members)
    assert np.abs(force).max() < 1e-3 * size
    assert abs(moment) < 1.0 * size  # an arm of 1 mm


def test_deck_of_a_curve(tmp_path):
    j = gj.build(CASES["2L"], UNITS)
    m = gj_splice_mesh.build_model(j, fast=True)
    from openconex.connections.truss.gusset_joint import GussetJointForces

    text = gj_splice_fem.write_inp(tmp_path / "m.inp", m, j, GussetJointForces(),
                                   stretch=-7.0).read_text()
    right = gj_splice_fem.numbering(m).chord["right"][0]
    assert "*CLOAD" not in text and f"{right}, 1, 1, -7.0" in text


def test_an_undeveloped_filler_weakens_the_bolts():
    plain = gj_splice_mesh.build_model(gj.build(spliced(plate_grade="ASTM A992"), UNITS), fast=True)
    data = spliced(shift="3/8 in", plate_grade="ASTM A992")
    weak = gj_splice_mesh.build_model(gj.build(data, UNITS), fast=True)
    full = gj_splice_mesh.build_model(
        gj.build({**data, "splice": {**data["splice"], "filler_developed": True}}, UNITS),
        fast=True)

    def least(m):
        return min(b.r_ult for b in m.bolts if b.group == "chord_right.plate")

    assert least(full) == pytest.approx(least(plain))
    assert least(weak) < least(full)


# ------------------------------------------------------------------------- results
def result(j, m, **changes):
    values = dict(converged=True, fraction=1.0, bolts={}, welds={}, interfaces={},
                  peeq={"beam": 0.01, "joint.gusset": 0.02, "chord_plate.link": 0.06,
                        "left.brace": 0.0},
                  sideways={s: 0.1 for s in j.base.members}, axial={s: 0.2 for s in j.base.members},
                  pressure=10.0, seconds=5.0, increments=7, plate=120e3,
                  plate_bolts={"chord_left.plate": [(20e3, 60e3)] * 6,
                               "chord_right.plate": [(1e3, 30e3)] * 6})
    values["bolts"] = {g: [(60e3, 1.0, 0.0)] * 6 for g in ("chord_left.plate",
                                                           "chord_right.plate")}
    values["welds"] = {"chord_left.web": (100.0, 200.0), "chord_right.web": (0.0, 300.0),
                       "left.brace": (0.0, 100.0)}
    values["interfaces"] = {s: {"N": 1e5, "V": 1e3, "F": 120e3} for s in j.pieces}
    return gj_splice_fem.SpliceFemResult(**{**values, **changes})


def test_checks_and_report():
    from openfemconex.gusset_joint_advice import recommendations
    from openfemconex.report import check_title

    data = example("NC-1")
    j = gj.build(data, UNITS)
    m = gj_splice_mesh.build_model(j, fast=True)
    res = result(j, m, converged=False, fraction=0.8)
    checks = gj_splice_fem.fem_checks(j, res, m, combo="LRFD-2")
    ids = {c.id: c for c in checks}
    assert set(ids) == {
        *(f"chord_splice.chord_{s}.fem_{k}" for s in ("left", "right")
          for k in ("web_weld", "plate_bolts", "plate_bolts_tension")),
        "gusset_joint.left.fem_brace_weld", "gusset_joint.left.fem_brace_strain",
        "chord_splice.fem_chord_strain", "chord_splice.fem_gusset_strain",
        "chord_splice.fem_plate_strain", "chord_splice.fem_converged"}
    assert ids["chord_splice.fem_plate_strain"].ratio == pytest.approx(1.2)
    assert ids["chord_splice.fem_converged"].status.value == "ng"
    assert all(check_title(c).startswith("FEM:") for c in checks)
    assert recommendations(checks)
    results = gj.run(data, UNITS)
    combo = results.combos[-1]
    combo.fem = [ar_fem.ARFemSide("unión", combo.combo.name, res, m, checks, None)]
    results.curves = curves()
    page = gj.report_html(data, results, UNITS, {}, fem_figures={"curves": {"chord": "c.png"}})
    for text in ("Modelo CalculiX", "Placa de las alas en el corte", "Curvas del cordón",
                 "Cordón en tracción", "Curvas fuerza-desplazamiento del cordón", "80 %"):
        assert text in page, text
    assert not results.ok


def curves():
    points = [(0.0, 0.0), (0.5, 700e3), (1.0, 1200e3), (1.5, 1250e3)]
    return [gj_curves.GJCurve(f"chord.{way}", points, [0.0] * 4, [0, .5, .9, 1.1], 1272e3, True,
                              sideways=[0.0] * 4) for way in ("tension", "compression")]


def test_curves_and_their_figure(tmp_path):
    j = gj.build(CASES["2L"], UNITS)
    assert gj_curves.run_keys(j) == ["chord.tension", "chord.compression"]
    assert gj_curves.run_title("chord.compression") == "Curva con el cordón en compresión"
    figures = gj_curves.curve_figures(curves(), tmp_path)
    assert figures == {"chord": "curva_chord.png"} and (tmp_path / "curva_chord.png").exists()
    with pytest.raises(ValueError):
        gj_splice_fem.solve_run(j, "left.tension", tmp_path)


# ------------------------------------------------------------------------- with CalculiX
@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("name, share", [("NC-1", (0.2, 0.6)), ("NC-2", (0.95, 1.05))])
def test_pieces_follow_statics_and_the_plate_its_section(tmp_path, name, share):
    """``share``: force of the plate over that of the section at the cut. A welded plate takes
    what NCHRP 12-84 gives; the bolts of the other one give more than the weld of the gusset."""
    data = example(name)
    j = gj.build(data, UNITS)
    combo = gj.combinations(data, UNITS)[-1]
    side = gj.solve_combination(j, combo, tmp_path, fast=True)[0]
    assert side.results.converged and side.vtu.exists()
    size = max(abs(a.H) for a in piece_actions(j, combo.forces(j))[0].values())
    for part, _, calculated, fem in gj_splice_fem.comparison(j, combo.forces(j), side.results):
        if part == gj_splice_mesh.PLATE:
            assert share[0] < fem / calculated < share[1]
        else:
            assert fem == pytest.approx(calculated, abs=0.02 * size)
    assert all(c.ratio <= 1.0 for c in side.checks if c.applicable)


def plastic_force(j, f):
    """Force on the axis of the chord that yields the whole section of the gusset at the cut,
    with no hardening: a rectangle with N and M = N e."""
    x = cut_forces(j, f)[0]
    h, e = x.top - x.low, (x.top + x.low) / 2 + j.chord_left.chord.e
    Fy = 344.7
    return Fy * j.base.thickness * (math.sqrt(h * h + 4 * e * e) - 2 * e)


@pytest.mark.ccx
@needs_ccx
def test_a_gusset_alone_reaches_its_plastic_force(tmp_path):
    data = example("NC-1", plate=False, gap="4 in")
    data["gusset"]["thickness"] = "3/8 in"
    j = gj.build(data, UNITS)
    curve = gj_curves.solve_run(j, "chord.tension", tmp_path, fast=True)[0]
    expected = plastic_force(j, gj.combinations(data, UNITS)[-1].forces(j))
    # at an elongation of 2 % of the gap or so, before the steel hardens
    assert np.interp(3.0, *np.array(curve.points).T) == pytest.approx(expected, rel=0.15)
