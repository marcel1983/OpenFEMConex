# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Free joints: checks, curves and report, with made-up results of the model."""

import dataclasses
import re
from pathlib import Path

import numpy as np
import pytest
from openconex.core.loads import Method
from openconex.core.shapes import aisc_shapes

from openfemconex import free_joint_checks as checks
from openfemconex import free_joint_curves as curves
from openfemconex import free_joint_project as fj
from openfemconex import free_joint_report as report
from openfemconex.free_joint import (
    Bolts,
    Cope,
    Cut,
    Forces,
    FreeJoint,
    JointError,
    Member,
    Plate,
    Weld,
    resolve,
)
from openfemconex.free_joint.fem import FreeResult, WeldLine
from openfemconex.free_joint.mesh import build, plane_mesh
from openfemconex.i18n import set_language
from openfemconex.report import check_title
from openfemconex.units import display_units
from openfemconex.verdict import passes
from test_free_joint import INCH, shear_tab
from test_report_english import spanish_texts

SI = display_units("SI_kN_m")
V = 40e3
"""Shear of each bolt of the shear tab [N]."""
FY, FU = 344.738, 448.159
"""ASTM A572 Gr. 50 [MPa]."""

def shape_of(label):
    return aisc_shapes().get(label).to_ishape()


@pytest.fixture(scope="module")
def mesh():
    return build(resolve(shear_tab()), 25.0)


def result(m, V=V, strain=0.01, stretch=0.2, q=400.0, converged=True):
    """What CalculiX would give with the same shear on every bolt."""
    planes = [np.array([0.0, 0.0, -V]) for _ in m.planes]
    n = 20
    line = WeldLine("soldadura", "placa", "columna.top", np.arange(n), np.full(n, 10.0),
                    np.tile([0.0, 0.0, 10 * q], (n, 1)), np.zeros(n), np.zeros(n),
                    np.full(n, stretch), np.array([0.0, 0.0, 1.0]), 3 / 16 * INCH, 482.633)
    names = {name: 0.0 for name in m.source.pieces} | {"placa": strain}
    return FreeResult(converged, 1.0 if converged else 0.6,
                      {"pernos": [(V, 0.0)] * len(m.planes)}, planes, [line], names,
                      {"viga": (np.zeros(3), np.zeros(3))}, slips=[np.zeros(3)] * len(planes))


def by_id(found):
    return {c.id.removeprefix("free_joint."): c for c in found}


def test_a_model_that_stops_at_the_peak_of_the_member_that_yields(mesh):
    from openfemconex.free_joint.steels import expected

    pieces = {n: dataclasses.replace(p, grade=expected(p.grade)) if p.body == "viga" else p
              for n, p in mesh.source.pieces.items()}
    m = dataclasses.replace(mesh, source=dataclasses.replace(mesh.source, pieces=pieces))

    def found(fraction, beam):
        r = result(m, converged=False)
        r.fraction = fraction
        r.strain["viga.top"] = beam
        return by_id(checks.fem_checks(m, r, Method.LRFD, "U"))

    peak = found(0.99, 0.03)
    assert not peak["fem_delivered"].applicable and "fem_converged" not in peak
    for other in (found(0.97, 0.03), found(0.99, 0.005)):  # too soon, or the plate gives way
        assert other["fem_converged"].ratio > 1


def test_checks_of_a_shear_tab_by_hand(mesh):
    found = by_id(checks.fem_checks(mesh, result(mesh), Method.LRFD, "U"))
    t, dh = 0.25 * INCH, (13 / 16 + 1 / 16) * INCH
    # downwards: four bolts at 3 in, 1.25 in to the lower edge and 1.5 in to the free side
    gross, net = t * 10.25 * INCH, t * (10.25 * INCH - 3.5 * dh)
    tension = t * (1.5 * INCH - 0.5 * dh)
    block = min(0.6 * FU * net, 0.6 * FY * gross) + FU * tension
    c = found["block_shear.pernos|placa"]
    assert c.demand == pytest.approx(4 * V) and c.capacity == pytest.approx(0.75 * block, rel=2e-3)
    # the plate is held at its welded side: shear rupture of the whole line of bolts
    c = found["net_shear.pernos|placa"]
    assert c.capacity == pytest.approx(0.75 * 0.6 * FU * t * (11.5 * INCH - 4 * dh), rel=2e-3)
    c = found["tearout.pernos|placa"]  # clear distance of the last bolt: 1.25 in − 13/32 in
    assert c.capacity == pytest.approx(0.75 * 1.2 * (1.25 - 13 / 32) * INCH * t * FU, rel=2e-3)
    c = found["bearing.pernos|placa"]
    assert c.capacity == pytest.approx(0.75 * 2.4 * 0.75 * INCH * t * FU, rel=2e-3)
    c = found["weld.soldadura"]  # parallel to its axis
    assert c.demand == pytest.approx(400) and c.capacity == pytest.approx(
        0.75 * 0.6 * 482.633 * 3 / 16 * INCH / 2 ** 0.5, rel=2e-3)
    # the web of the beam is held by its flanges and goes on: nothing to tear out
    assert "block_shear.pernos|viga.web" not in found
    assert found["strain.placa"].ratio == pytest.approx(0.2)
    assert found["weld_stretch.soldadura"].ratio == pytest.approx(0.2)


def test_what_fails_and_what_did_not_converge(mesh):
    found = by_id(checks.fem_checks(mesh, result(mesh, strain=0.06, stretch=1.1, converged=False),
                                    Method.LRFD, "U"))
    assert {k for k, c in found.items() if not passes([c])} == {
        "fem_converged", "strain.placa", "weld_stretch.soldadura"}


def test_an_inclined_force_combines_both_blocks(mesh):
    edges = checks.Edges(mesh.source)
    tilted = [np.array([-V, 0.0, -V]) for _ in mesh.planes]  # in x, towards the column
    square = [np.array([V, 0.0, 0.0]) for _ in mesh.planes]  # towards the free side
    down = [np.array([0.0, 0.0, -V]) for _ in mesh.planes]

    def block(planes):
        out = checks.group_checks(mesh, planes, edges, Method.LRFD, "U")
        return by_id(out)["block_shear.pernos|placa"].ratio

    both = [a + b for a, b in zip(square, down, strict=True)]
    assert block(both) == pytest.approx(np.hypot(block(square), block(down)))
    assert block(tilted) == pytest.approx(block(down))  # nothing to tear out at the column


@pytest.mark.parametrize("points,lines", [
    ([(0, 0), (75, 0), (0, 75), (75, 75)], (2, 2)),
    ([(0, 0)], (1, 1)),
    ([(0, 0), (30, 40), (60, 80)], (3, 1)),
    ([(0, 0), (75, 0), (37, 60)], None),
])
def test_grids(points, lines):
    grid = checks.grid_of(np.array(points, dtype=float))
    assert (grid and tuple(map(len, grid.places))) == lines


def test_layout(mesh):
    found = by_id(checks.layout(mesh.source))
    edge = found["bolt_edge.pernos|placa"]
    assert edge.ratio == pytest.approx(1.0 / 1.25, rel=1e-3) and "J3.5" in edge.clause
    assert found["bolt_spacing.pernos"].ratio == pytest.approx(2 / 3, rel=1e-2)
    assert "J3.4" in found["bolt_spacing.pernos"].clause
    assert passes(found.values())
    thin = resolve(shear_tab(weld=Weld("soldadura", "placa", "columna.top", 2.0)))
    assert not passes([by_id(checks.layout(thin))["weld_min_size.soldadura"]])


def test_a_group_out_of_a_grid_is_named():
    loose = Bolts("pernos", ("placa", "viga.web"),
                  ((254.0, 100.0), (262.0, 0.0), (250.0, -90.0)), 0.75 * INCH)
    assert "pernos" in checks.unformulated(resolve(shear_tab(bolts=loose)))[0]
    assert checks.unformulated(resolve(shear_tab())) == []


# ------------------------------------------------------------------------- what F3 adds to the core
def beam(*operations) -> dict:
    joint = FreeJoint("x", [Member("columna", "W14X90", slope=90, continuous=True, supported=True),
                            Member("viga", "W16X50", length=1200)],
                      [Cut("viga", to="columna.top"), *operations,
                       Weld("alma", "viga.web", "columna.top", 6.0)])
    return resolve(joint).pieces


def test_copes_and_access_holes():
    s = shape_of("W16X50")
    face = shape_of("W14X90").d / 2
    whole, coped = beam(), beam(Cope("viga", 1, 100.0, 50.0))
    assert whole["viga.web"].area - coped["viga.web"].area == pytest.approx(100 * (50 - s.tf))
    assert min(x for x, _ in coped["viga.top"].outline) == pytest.approx(face + 100)
    assert min(x for x, _ in coped["viga.bottom"].outline) == pytest.approx(face)
    holes = beam(Cope("viga", 0, 60.0, 25.0, False))
    assert whole["viga.web"].area - holes["viga.web"].area == pytest.approx(2 * 60 * 25)
    assert holes["viga.top"].area == pytest.approx(whole["viga.top"].area)
    points, quads = plane_mesh(holes["viga.web"].outline, [], 20.0, 60.0, [])
    assert len(quads) > 50


@pytest.mark.parametrize("cope", [Cope("viga", 1, 100.0, 5.0), Cope("viga", 1, 100.0, 900.0),
                                  Cope("viga", 1, 9000.0, 50.0), Cope("columna", 1, 100.0, 50.0)])
def test_copes_that_do_not_fit(cope):
    with pytest.raises(JointError):
        beam(cope)


def test_a_weld_is_as_long_as_what_touches():
    s, t = shape_of("W16X50"), 19.0
    half = 250.0  # wider than the flange, and it goes past its end
    plate = Plate("cubre", t, ((-100, -110), (half, -110), (half, 110), (-100, 110)),
                  origin=(0, 0, (s.d + t) / 2), u=(1, 0, 0), v=(0, 1, 0))
    joint = FreeJoint("x", [Member("viga", "W16X50", supported=True)],
                      [plate, Weld("s", "cubre", "viga.top", 8.0)])
    (end,) = [e for e in resolve(joint).edges if e.group == "s"]
    assert np.linalg.norm(end.end - end.start) == pytest.approx(s.bf)
    joint.operations[1] = Weld("s", "viga.top", "cubre", 8.0)
    found = sorted(np.linalg.norm(e.end - e.start) for e in resolve(joint).edges if e.group == "s")
    assert found == pytest.approx([s.bf, half, half])
    m = build(resolve(joint), 25.0)
    assert sum(f.lengths.sum() for f in m.fillets if f.edge.group == "s") == pytest.approx(
        s.bf + 2 * half)


# ------------------------------------------------------------------------- curves
def test_one_curve_for_each_loaded_member():
    joint = shear_tab()
    combos = [fj.Combination("A", Method.LRFD, {"viga": Forces("viga", Vz=-50e3)}),
              fj.Combination("B", Method.LRFD, {"viga": Forces("viga", Vz=-90e3, N=20e3)})]
    assert curves.curve_keys(joint, combos) == ["viga|Vz|-"]
    combos[0].forces["viga"].My = 5e6  # a moment goes first
    assert curves.curve_keys(joint, combos) == ["viga|My|+"]
    assert curves.curve_keys(joint, []) == []


def test_the_curve_ends_at_the_first_limit():
    c = curves.FreeCurve("viga|My|+", points=[(0.0, 0.0), (0.01, 100e6), (0.03, 150e6)],
                         bolt=[0.0, 0.2, 0.6], weld=[0.0, 0.5, 0.9], tension=[0.0, 0.5, 1.5],
                         reference=300e6, converged=True)
    assert c.turns and c.member == "viga"
    assert c.at(c.end)[0] == pytest.approx(0.02) and c.limit == curves.TENSION_LIMIT
    assert c.y_u == pytest.approx(125e6)


# ------------------------------------------------------------------------- report
def solved(**kw) -> tuple[dict, fj.JointResults]:
    data = fj.new_connection()
    joint = fj.build(data, SI)
    m = build(resolve(joint), 30.0)
    combo = fj.combinations(data, SI)[-1]
    r = result(m, V=30e3, **kw)
    r.welds[0].group = "filetes"
    side = fj.FemSide("nudo", combo.name, r, m, checks.fem_checks(m, r, combo.method, combo.name))
    others = [fj.ComboResult(c) for c in fj.combinations(data, SI)[:-1]]
    return data, fj.JointResults([*others, fj.ComboResult(combo, [side])],
                                 checks.layout(m.source, fj.piece_label))


def test_a_joint_with_unsolved_combinations_is_not_accepted():
    data, results = solved()
    assert results.missing == ["LRFD-1"] and not results.ok
    page = report.report_html(data, results, SI, {})
    assert "LRFD-1" in page and "Sin verificar" in page
    results.combos = results.combos[1:]
    assert results.ok and not results.missing


def test_the_report_names_what_it_does_not_check():
    data, results = solved()
    page = report.report_html(data, results, SI, {}, figures="esquemas")
    assert "pandeo" in page and "Estados límite sin fórmula" in page
    assert "Apéndice 1" in page and "solo admite LRFD" in page
    for name in set(re.findall(r"esquemas/(\w+\.png)", page)):
        assert Path(report.__file__).parent.joinpath("help", "img", "es", name).exists()


def test_every_check_has_a_title_and_advice(mesh):
    found = checks.fem_checks(mesh, result(mesh, converged=False), Method.ASD, "S") \
        + checks.layout(mesh.source)
    for c in found:
        assert check_title(c) != c.id and c.id.split(".")[1] in report.ADVICE


def test_the_report_in_english():
    set_language("en")
    try:
        data, results = solved(strain=0.07)
        page = report.report_html(data, results, SI, {}, figures="diagrams")
        own = re.compile(r"\b(columna|viga|placa|pernos|filetes)\b")
        left = spanish_texts(own.sub("X", page))
    finally:
        set_language("es")
    assert left == []
