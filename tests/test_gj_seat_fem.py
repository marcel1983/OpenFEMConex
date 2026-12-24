# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the support of a truss on a seat: mesh, statics, deck, curves, report."""

import math
import shutil

import numpy as np
import pytest
from openconex.connections.truss.seat import SeatColumn, _shape, seat_reaction
from openconex.core.loads import Method
from openconex.units import UnitSystem

from openfemconex import ar_fem, gj_curves, gj_seat_fem, gj_seat_mesh
from openfemconex import gusset_joint_project as gj
from openfemconex import truss_end_project as te

UNITS = UnitSystem()
needs_ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
CUBE = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                 [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) / 8.0
UPLIFT = [{"name": "D", "type": "D", "PR": "60 kN", "N0": "-42.4 kN"}]


def seated(config="d", chord=None, cases=None, **seat):
    data = te.new_connection("NC-1", "plate_joint_seat")
    data["configuration"] = config
    data["seat"].update(seat)
    data["chord"].update(chord or {})
    if cases:
        data["cases"] = cases
    return data


HUNG = {"side": "gusset", "plate": True, "plate_width": "8 in"}
CASES = {
    "columna W": seated(),
    "columna W girada, con placa": seated(turned=True, plate=True),
    "columna HSS": seated(section="HSS8X8X3/8"),
    "columna redonda": seated(section="HSS8.625X0.322"),
    "viga transversal": seated(**te.support_data("beam")),
    "viga paralela que termina, con rigidizadores": seated(
        **{**te.support_data("beam"), "parallel": True, "beam_end": True,
           "beam_stiffened": True}),
    "concreto": seated(**te.support_data("concrete")),
    "deslizante": seated(sliding=True),
    "con rigidizadores": seated(stiffeners=True, offset="4 in"),
    "con parte a la diagonal": seated(offset="50 mm", share=40.0),
    "colgada": seated(**HUNG),
    "cordón T": seated(chord={"kind": "tee", "section": "WT6X25"}),
    "cordón HSS": seated(chord={"kind": "hss", "section": "HSS6X6X3/8"}, **te.TUBE_SEAT),
    "montante y diagonal": seated("n", cases=[{"name": "D", "type": "D", "PR": "-120 kN",
                                               "PM": "-60 kN", "N0": "84.8 kN"}]),
}


def model(case, **options):
    j = gj.build(CASES[case], UNITS)
    return j, gj_seat_mesh.build_model(j, fast=True, **options)


# ------------------------------------------------------------------------- mesh
@pytest.mark.parametrize("case", CASES)
def test_mesh(case):
    j, m = model(case)
    for part in m.parts:
        x = m.nodes[part.cells - 1]
        assert (np.linalg.det(np.einsum("na,enb->eab", CUBE, x)) > 0.0).all(), part.name
    # the contact covers the seat, at the level of the support
    pairs = m.contacts[slice(*m.bearing)]
    x = np.array([m.nodes[c[0] - 1] for c in pairs])
    assert np.allclose(x[:, 2], gj_seat_mesh.level_of(j), atol=1e-6)
    assert x[:, 0].min() >= j.offset - j.length / 2 - 1.0
    assert x[:, 0].max() <= j.offset + j.length / 2 + 1.0
    # the support holds nodes of its own only, away from the seat
    held = m.nodes[m.held - 1]
    assert len(held) > 10 and not set(m.held) & {c[0] for c in pairs}
    # the chord ends next to the seat and has a cut on the other side only
    assert len(m.beam_ends[1]) >= 20 and m.beam_x[1] > j.offset + j.length / 2
    groups = {w.group for w in m.welds} | {b.group for b in m.bolts}
    assert (gj_seat_mesh.SLIDING if j.slide is not None else gj_seat_mesh.BOLTS) in groups
    assert (gj_seat_mesh.PLATE_WELD in groups) == (j.plate is not None)
    assert (gj_seat_mesh.STIFFENER_WELD in groups) == (j.stiffeners is not None)
    assert (gj_seat_mesh.COLUMN_WELD in groups) == isinstance(j.support, SeatColumn)
    # the pictures of a hung truss show it below its support
    assert (m.turn[2] < 0) == j.gusset_side


# ------------------------------------------------------------------------- statics and deck
@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("uplift", [False, True])
def test_loads_leave_the_reaction_at_the_middle_of_the_seat(tmp_path, case, uplift):
    """The loads of the deck and the reaction of the calculation are in equilibrium."""
    j, m = model(case)
    data = CASES[case]
    f = gj.combinations(data, UNITS)[-1].forces(j)
    if uplift:
        f = type(f)(**{k: -v for k, v in vars(f).items()})
    r = seat_reaction(j, f)
    act = gj_seat_fem.cut_actions(j, f, m)
    H = act.push if j.slide is not None else r.H
    up, z = gj_seat_mesh.up_of(j), gj_seat_mesh.level_of(j)
    loads = [(j.offset, z, H, up * r.R), (m.beam_x[1], 0.0, act.N, act.V)]
    for side, (ex, ez) in m.brace_axes.items():
        x, _, w = m.brace_points[side]
        loads.append((x, w, f.of(side) * ex, f.of(side) * ez))
    size = max(abs(f.of(s)) for s in j.joint.members)
    assert abs(sum(q[2] for q in loads)) < 1e-6 * size
    assert abs(sum(q[3] for q in loads)) < 1e-6 * size
    moment = sum(z * Fx - x * Fz for x, z, Fx, Fz in loads) + act.M + sum(act.turns.values())
    assert abs(moment) < 1e-3 * size
    assert bool(act.turns) == (case == "con parte a la diagonal")
    # what the deck applies
    text = gj_seat_fem.write_inp(tmp_path / "m.inp", m, j, f).read_text()
    ref, rot = gj_seat_fem.numbering(m).right
    cload = [line.split(",") for line in text.split("*CLOAD\n")[1].split("*")[0].splitlines()]
    given = {(int(a), int(b)): float(c) for a, b, c in cload}
    assert given.get((rot, 2), 0.0) == pytest.approx(act.M, rel=1e-5, abs=1.0)
    assert act.uplift == (r.R <= 0.01 * size)
    assert (f"\n{ref}, 3, 3\n" in text) == act.uplift
    assert ((ref, 3) in given) == (not act.uplift and abs(act.V) > 1e-9)
    assert (f"\n{ref}, 1, 1\n" in text) == (j.slide is not None)
    pushed = sum(v for (i, dof), v in given.items() if dof == 1 and i in
                 {c[0] for c in m.contacts[slice(*m.bearing)]})
    assert pushed == pytest.approx(act.push, abs=1e-3 * size)


def test_a_seat_without_bolts_has_no_model_in_uplift(tmp_path):
    data = seated(bolts=False, plate=True, cases=UPLIFT)
    j = gj.build(data, UNITS)
    results = gj.run(data, UNITS)
    assert not results.ok
    assert gj.solve_combination(j, results.combos[-1].combo, tmp_path) == []
    assert not list(tmp_path.iterdir())
    assert gj.curve_runs(data, j) == ["right.compression"]
    assert gj.curve_runs(seated(), gj.build(seated(), UNITS)) == ["right.tension",
                                                                  "right.compression"]


def test_deck_of_a_curve(tmp_path):
    from openconex.connections.truss.seat import SeatForces

    j, m = model("columna W")
    text = gj_seat_fem.write_inp(tmp_path / "m.inp", m, j, SeatForces(),
                                 push=gj_seat_fem.Push({"right": -8.0})).read_text()
    ref, _ = gj_seat_fem.numbering(m).right
    assert f"\n{ref}, 1, 1\n" in text and f"\n{ref}, 3, 3\n" in text
    assert "*CLOAD" not in text and "-8.000000e+00" in text


def test_law_of_the_contact():
    j, m = model("columna W")
    pairs = m.contacts[slice(*m.bearing)]
    u = {c[0]: (0.0, 0.0, 0.01 * -c[3]) for c in pairs}
    F, x, y = gj_seat_fem.bearing_force(u, m, j)
    assert F == pytest.approx(0.01 * sum(c[4] for c in pairs), rel=0.05)
    k = np.array([c[4] for c in pairs])
    middle = k @ np.array([m.nodes[c[0] - 1][0] for c in pairs]) / k.sum() - j.offset
    assert (x, y) == pytest.approx((middle, 0.0), abs=1e-3)
    opened = {c[0]: (0.0, 0.0, 1.0 * c[3]) for c in pairs}
    assert abs(gj_seat_fem.bearing_force(opened, m, j)[0]) < 0.02 * F


# ------------------------------------------------------------------------- checks and report
def result(j, m, **changes):
    strain = {"joint.gusset": 0.01, "beam": 0.01, "right.brace": 0.0, "seat.link": 0.06,
              "seat.stiffener": 0.01, "cap.link": 0.02, "column": 0.03, "concrete": 0.0}
    names = {p.name for p in m.parts}
    if gj_seat_mesh.PLATE not in names:
        del strain["seat.link"]
    values = dict(
        converged=True, fraction=1.0, pressure=100.0, seconds=30.0, increments=8,
        bolts={b.group: [(20e3, 0.5, 0.0)] * 2 for b in m.bolts},
        welds={w.group: (100.0, 200.0) for w in m.welds if w.group != ar_fem.CJP},
        interfaces={"chord": {"N": -100e3, "V": -100e3, "M": 1e6}}, peeq=strain,
        sideways={"right": 0.1}, axial={"right": 0.2}, reaction=135e3, horizontal=0.0,
        centre=(1.0, 0.0), pressed=136e3, seat_bolts=[(60e3, 10e3), (40e3, 10e3)])
    return gj_seat_fem.SeatFemResult(**{**values, **changes})


def checks_of(case, **changes):
    j, m = model(case)
    checks = gj_seat_fem.fem_checks(j, result(j, m, **changes), m, combo="LRFD-2")
    return j, m, {c.id: c for c in checks}


def test_checks_of_a_column():
    _, _, ids = checks_of("columna W girada, con placa")
    seat = {k.split(".fem_")[1] for k in ids if k.startswith("truss_seat.")}
    assert seat == {"bolt", "bolt_tension", "plate_weld", "column_weld", "plate_strain",
                    "stiffener_strain", "cap_strain", "support_strain"}
    assert ids["truss_seat.fem_plate_strain"].ratio == pytest.approx(1.2)
    # the strain of the seat is not that of the gusset or the chord
    assert ids["gusset_joint.fem_gusset_strain"].ratio == pytest.approx(0.2)
    # 60 kN of tension with 10 kN of shear on a 3/4 in A325-X bolt: 0.75 x 90 ksi x 0.442 in2
    assert ids["truss_seat.fem_bolt_tension"].ratio == pytest.approx(60 / 132.7, rel=0.01)


def test_checks_of_concrete_and_slots():
    _, _, ids = checks_of("concreto")
    assert {f"truss_seat.fem_{k}" for k in ("anchor_tension", "anchor_shear", "anchor_interaction",
                                            "concrete_bearing")} <= set(ids)
    assert not {"truss_seat.fem_bolt", "truss_seat.fem_bolt_tension"} & set(ids)
    assert "ACI" in ids["truss_seat.fem_anchor_tension"].clause
    assert "J8" in ids["truss_seat.fem_concrete_bearing"].clause
    # the small tension of a pressed seat is its elongation
    _, _, quiet = checks_of("concreto", seat_bolts=[(300.0, 10e3)] * 2)
    tension = quiet.get("truss_seat.fem_anchor_tension")
    assert tension is None or tension.ratio == 0
    # a bolt in a slot takes no shear
    _, _, ids = checks_of("deslizante", seat_bolts=[(60e3, 0.0)] * 2)
    assert "truss_seat.fem_bolt" not in ids and "truss_seat.fem_bolt_tension" in ids
    j, m = model("concreto")
    asd = gj_seat_fem.fem_checks(j, result(j, m), m, method=Method.ASD)
    assert not any("anchor" in c.id for c in asd)  # ACI 318 has no ASD strengths


def test_report():
    from openfemconex.gusset_joint_advice import recommendations
    from openfemconex.report import check_title

    data = CASES["con rigidizadores"]
    j, m = model("con rigidizadores")
    res = result(j, m, converged=False, fraction=0.8, peeq={"joint.gusset": 0.0, "column": 0.07})
    checks = gj_seat_fem.fem_checks(j, res, m, combo="LRFD-2")
    assert all(check_title(c).startswith("FEM:") for c in checks)
    assert any("alma más gruesa" in str(r) for r in recommendations(checks))
    results = gj.run(data, UNITS)
    combo = results.combos[-1]
    combo.fem = [ar_fem.ARFemSide("unión", combo.combo.name, res, m, checks, None)]
    page = gj.report_html(data, results, UNITS, {})
    for text in ("Modelo CalculiX", "Reacción del asiento", "Centro de la presión", "80 %",
                 "Con rigidizadores, N y M", "sin fricción"):
        assert text in page, text
    assert not results.ok


def test_stiffeners_taller_than_the_gusset_are_an_error():
    with pytest.raises(ValueError, match="más altos que la cartela"):
        gj.build(seated(stiffeners=True, offset="4 in", stiffener_length="7 in"), UNITS)


# ------------------------------------------------------------------------- with CalculiX
@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("case, cases", [("columna W", None), ("concreto", UPLIFT),
                                         ("colgada", None)])
def test_the_support_follows_statics(tmp_path, case, cases):
    data = dict(CASES[case], **({"cases": cases} if cases else {}))
    j = gj.build(data, UNITS)
    combo = gj.combinations(data, UNITS)[-1]
    side = gj.solve_combination(j, combo, tmp_path, fast=True)[0]
    assert side.results.converged and side.vtu.exists()
    f = combo.forces(j)
    size = abs(seat_reaction(j, f).R)
    for key, statics, fem in gj_seat_fem.comparison(j, f, side.results):
        # moments: an arm of 10 mm
        assert fem == pytest.approx(statics, abs=(10.0 if key == "M" else 0.01) * size), key
    if seat_reaction(j, f).R > 0:
        assert math.hypot(*side.results.centre) < 5.0


@pytest.mark.ccx
@needs_ccx
def test_the_stem_of_a_tee_yields_over_the_seat(tmp_path):
    """A stout diagonal pushes on a short seat. The chord goes on 81 mm past it, so the model
    spreads the reaction to both sides: Eq. J10-2. The calculation takes one side, J10-3."""
    data = seated(chord={"kind": "tee", "section": "WT6X25"}, length="1.5 in")
    data["gusset"]["thickness"] = "5/8 in"
    data["right"].update(section="L6X6X1", weld="3/4 in", angle="80")
    j = gj.build(data, UNITS)
    curve = gj_curves.solve_run(j, "right.compression", tmp_path, fast=True)[0]
    reached = max(abs(y) for _, y in curve.points) * math.sin(math.radians(80))
    shape = _shape(j.joint)
    both = 344.7 * shape.tw * (5 * shape.k + j.length)
    assert 0.85 < reached / both < 1.15
    assert reached > 344.7 * shape.tw * (2.5 * shape.k + j.length)
