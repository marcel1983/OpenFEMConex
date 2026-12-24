# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the support of a truss against a column: mesh, deck, checks, curves."""

import math
import shutil

import numpy as np
import pytest
from openconex.connections.truss.gusset_joint import GussetJointForces
from openconex.units import UnitSystem

from openfemconex import ar_fem, gj_column_fem, gj_column_mesh, gj_curves
from openfemconex import gusset_joint_project as gj
from openfemconex import truss_end_project as te
from openfemconex.gj_column_mesh import COLUMN_WELD, LINK, PLATE_WELD, SUPPORT
from openfemconex.gj_fem import Push, edge_weld_line

UNITS = UnitSystem()
needs_ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
CUBE = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                 [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) / 8.0


def against(config="lower", cases=None, **column):
    data = te.new_connection("NC-1", "plate_joint_column")
    data["configuration"] = config
    data["column"].update(column)
    if cases:
        data["cases"] = cases
    return data


BOTH = [{"name": "D", "type": "D", "PL": "100 kN", "PM": "0 kN", "PR": "-100 kN"}]
UPPER = [{"name": "D", "type": "D", "PR": "-100 kN", "PM": "70.7 kN"}]
CASES = {
    "placa simple": against(),
    "nudo en el eje": against(node="axis"),
    "soldada": against(connection="weld"),
    "ángulos": against(connection="angles"),
    "placa de extremo": against(connection="end_plate"),
    "columna que termina": against(near_end=True),
    "alma, placa simple": against(side="web"),
    "alma, soldada": against(side="web", connection="weld"),
    "alma, ángulos": against(side="web", connection="angles", section="W14X90"),
    "alma, placa de extremo": against(side="web", connection="end_plate"),
    "alma con otra armadura detrás": against(side="web", connection="end_plate", backed=True),
    "dos diagonales": against("both", BOTH),
    "diagonal superior": against("upper", UPPER, connection="weld"),
}


def model(case):
    j = gj.build(CASES[case], UNITS)
    return j, gj_column_mesh.build_model(j, fast=True)


# ------------------------------------------------------------------------- mesh and deck
@pytest.mark.parametrize("case", CASES)
def test_mesh(case):
    j, m = model(case)
    c = CASES[case]["column"]
    for part in m.parts:
        x = m.nodes[part.cells - 1]
        assert (np.linalg.det(np.einsum("na,enb->eab", CUBE, x)) > 0.0).all(), part.name
    # the column goes on past the gusset, unless it ends at the joint
    low, top = m.beam_x
    column = next(p for p in m.parts if p.name == "column")
    z = m.nodes[np.unique(column.cells) - 1][:, 2]
    assert (z.min(), z.max()) == pytest.approx((low, top), abs=1e-6)
    assert low < -j.bottom_edge - 50.0 and top > j.top_edge
    assert bool(len(m.top_held)) == bool(c.get("near_end"))
    assert bool(len(m.web_fixed)) == bool(c.get("backed"))
    groups = {w.group for w in m.welds} | {b.group for b in m.bolts}
    expected = {"weld": {COLUMN_WELD}, "plate": {LINK}, "angles": {LINK, SUPPORT},
                "end_plate": {PLATE_WELD, SUPPORT}}[c["connection"]]
    assert groups & {COLUMN_WELD, PLATE_WELD, SUPPORT, LINK} == expected
    # the members reach away from the column, with their own slope
    assert set(m.brace_axes) == set(j.joint.members)
    assert m.brace_axes["middle"] == pytest.approx((1.0, 0.0), abs=1e-9)
    assert all(ex > 0 for ex, _ in m.brace_axes.values())
    if "left" in m.brace_axes:
        assert m.brace_axes["left"][1] < 0
    if "right" in m.brace_axes:
        assert m.brace_axes["right"][1] > 0


def test_deck(tmp_path):
    j, m = model("placa simple")
    f = GussetJointForces(left=100e3, middle=-70e3)
    text = gj_column_fem.write_inp(tmp_path / "m.inp", m, j, f).read_text()
    num = gj_column_fem.numbering(m)
    assert f"\n{num.left[0]}, 1, 3\n" in text and f"\n{num.right[0]}, 1, 2\n" in text
    cload = [q.split(",") for q in text.split("*CLOAD\n")[1].split("*")[0].splitlines()]
    assert {int(a): float(c) for a, _, c in cload} == {
        num.braces["left"][2]: 100e3, num.braces["middle"][2]: -70e3}
    pushed = gj_column_fem.write_inp(tmp_path / "p.inp", m, j, GussetJointForces(),
                                     push=Push({"left": 8.0, "middle": -8.0})).read_text()
    assert "*CLOAD" not in pushed and "-8.000000e+00" in pushed
    j, m = model("columna que termina")
    assert "TOPHELD, 1, 2" in gj_column_fem.write_inp(tmp_path / "t.inp", m, j, f).read_text()
    j, m = model("alma con otra armadura detrás")
    assert "WEBFIXED, 1, 1" in gj_column_fem.write_inp(tmp_path / "w.inp", m, j, f).read_text()


def test_weld_of_the_edge_leaves_out_the_pair_of_its_faces():
    """The fillets of both faces that push against each other carry no load of the joint."""
    _, m = model("alma, soldada")
    w = next(w for w in m.welds if w.group == COLUMN_WELD)
    k = ar_fem.tie_stiffness(m)

    def line(force):
        u = {}
        for (a, b), face, station in zip(w.pairs, np.ravel(w.face), w.station, strict=True):
            n = np.sum(np.asarray(w.station) == station)
            u[a] = tuple(np.asarray(force(face)) * w.lengths[station] / (n * k))
            u[b] = (0.0, 0.0, 0.0)
        return edge_weld_line(u, m, w)

    # 200 N/mm along the column and 100 normal to it: half in each fillet
    normal, shear = line(lambda face: (100.0, 0.0, 200.0))
    assert (normal, shear) == pytest.approx((50.0, 100.0), rel=0.1)
    same = line(lambda face: (100.0, 500.0 * (2.0 * face - 1.0), 200.0))
    assert same == pytest.approx((normal, shear), rel=0.05)


# ------------------------------------------------------------------------- checks and report
def result(m, **changes):
    values = dict(
        converged=True, fraction=1.0, pressure=100.0, seconds=30.0, increments=8,
        bolts={b.group: [(20e3, 0.5, 60e3 if b.group == SUPPORT else 0.0)] * 2 for b in m.bolts},
        welds={w.group: (100.0, 200.0) for w in m.welds if w.group != ar_fem.CJP},
        interfaces={"column": {"N": -100e3, "V": -100e3, "M": 1e6}},
        peeq={"joint.gusset": 0.01, "column": 0.03, "column.link": 0.06, "left.brace": 0.0,
              "middle.brace": 0.0},
        sideways={"left": 0.1, "middle": 0.0}, axial={"left": 0.2, "middle": 0.1})
    return ar_fem.ARFemResult(**{**values, **changes})


def test_checks():
    j, m = model("placa de extremo")
    ids = {c.id: c for c in te._named(j, gj_column_fem.fem_checks(j, result(m), m, combo="U"))}
    own = {k.split(".fem_")[1] for k in ids if k.startswith("truss_column.")}
    assert own == {"support_bolt", "support_bolt_tension", "plate_weld", "link_strain",
                   "column_strain", "gusset_strain"}
    assert ids["truss_column.fem_link_strain"].ratio == pytest.approx(1.2)
    assert ids["truss_column.fem_column_strain"].ratio == pytest.approx(0.6)
    assert ids["truss_column.fem_gusset_strain"].ratio == pytest.approx(0.2)
    # 60 kN on a 3/4 in A325-X bolt: 0.75 x 90 ksi x 0.442 in2
    assert ids["truss_column.fem_support_bolt_tension"].ratio == pytest.approx(60 / 132.7, rel=.01)
    # the members keep the names of the analytic checks
    assert {k.split(".")[1] for k in ids if k.startswith("gusset_joint.")} == {"lower", "chord"}
    j, m = model("soldada")
    own = {c.id for c in gj_column_fem.fem_checks(j, result(m), m)}
    assert "truss_column.fem_column_weld" in own and "truss_column.fem_plate_weld" not in own
    j, m = model("placa simple")
    own = {c.id for c in gj_column_fem.fem_checks(j, result(m), m)}
    assert {"truss_column.fem_link_bolt", "truss_column.fem_link_weld"} <= own


def test_report():
    from openfemconex.gusset_joint_advice import recommendations
    from openfemconex.report import check_title

    data = CASES["placa de extremo"]
    j, m = model("placa de extremo")
    res = result(m, converged=False, fraction=0.8)
    checks = te._named(j, gj_column_fem.fem_checks(j, res, m, combo="LRFD-2"))
    assert all(check_title(c).startswith("FEM:") for c in checks)
    assert any("ángulos que unen la cartela" in str(r) for r in recommendations(checks))
    results = gj.run(data, UNITS)
    combo = results.combos[-1]
    combo.fem = [ar_fem.ARFemSide("unión", combo.combo.name, res, m, checks, None)]
    page = gj.report_html(data, results, UNITS, {})
    for text in ("Modelo CalculiX", "De la cartela a la columna", "N, perpendicular a la columna",
                 "Diagonal inferior: desplazamiento en su eje", "80 %", "tramo articulado"):
        assert text in page, text
    assert "Indentación de la cara" not in page  # the engine uses a stand-in chord
    assert not results.ok


def test_curves_have_the_names_of_a_column():
    keys = {case: gj.curve_runs(CASES[case], gj.build(CASES[case], UNITS))
            for case in ("placa simple", "diagonal superior", "dos diagonales")}
    assert keys["placa simple"] == ["lower.tension", "tie.tension"]
    assert keys["diagonal superior"] == ["tie.tension", "upper.tension"]
    assert all(k.split(".")[0] in ("lower", "upper") for k in keys["dos diagonales"])
    assert gj_curves.run_title("lower.tension") == "Curva con la diagonal inferior en tracción"
    assert gj_curves.curve_title("tie.compression") == "Cordón en compresión"
    curve = gj_curves.GJCurve("tie.tension", points=[(0.0, 0.0), (1.0, 1e5), (2.0, 1.2e5)],
                              bolt=[0.0] * 3, weld=[0.0] * 3, sideways=[0.0] * 3,
                              reference=1e6, converged=True, vtu=None)
    text = str(gj_curves.curve_blocks([curve], UNITS))
    assert "Curvas fuerza-desplazamiento de las barras" in text  # not those of a spliced chord


# ------------------------------------------------------------------------- with CalculiX
@pytest.mark.ccx
@needs_ccx
@pytest.mark.parametrize("case", ["placa simple", "alma, soldada", "dos diagonales"])
def test_the_edge_follows_statics(tmp_path, case):
    data = CASES[case]
    j = gj.build(data, UNITS)
    combo = gj.combinations(data, UNITS)[-1]
    side = gj.solve_combination(j, combo, tmp_path, fast=True)[0]
    assert side.results.converged and side.vtu.exists()
    f = combo.forces(j)
    size = max(abs(f.of(s)) for s in j.joint.members)
    for key, statics, fem in gj_column_fem.comparison(j, f, side.results):
        # moments: an arm of 5 mm
        assert fem == pytest.approx(statics, abs=(5.0 if key == "M" else 0.02) * size), key
    if case == "alma, soldada":  # the fillets, next to the elastic method of the calculation
        analytic = next(c for c in gj.check(j, combo) if c.id == "truss_column.column_weld")
        model_ = next(c for c in side.checks if c.id == "truss_column.fem_column_weld")
        assert 0.7 < model_.ratio / analytic.ratio < 1.1


@pytest.mark.ccx
@needs_ccx
def test_the_web_of_the_column_bends(tmp_path):
    """A chord that pulls on the web alone: the load where the two slopes of the curve meet is
    over the yield lines of the calculation, and the web goes on as a membrane."""
    data = against(side="web", connection="weld")
    data["middle"].update(section="L4X4X1/2", weld="3/8 in", weld_heel="10 in", weld_toe="8 in")
    data["gusset"]["thickness"] = "1/2 in"
    j = gj.build(data, UNITS)
    m = gj_column_mesh.build_model(j, fast=True)
    inp = tmp_path / "web.inp"
    run = ar_fem.solve_deck(inp, lambda p: gj_column_fem.write_inp(
        p, m, j, GussetJointForces(), push=Push({"middle": 12.0}), initial=0.02,
        max_increment=0.05, min_increment=1e-4))
    assert run.converged
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(gj_curves, "runs", lambda joint: {"middle.tension": {"middle": 1.0}})
        curve = gj_curves.read_run(inp.with_suffix(".dat"), m, j.joint, "middle.tension")
    x, y = np.array(curve["middle.tension"]["points"]).T
    first = y[1] / x[1]
    second, start = np.polyfit(x[x > 6.0], y[x > 6.0], 1)
    reached = start / (1.0 - second / first)
    # Design Guide 29, Example 5.5
    shape = j.column
    h = shape.d - 2.0 * shape.k_des
    fillet = next(w.size for w in m.welds if w.group == COLUMN_WELD)
    g = j.joint.thickness + 2.0 * fillet
    mp = 344.7 * shape.tw ** 2 / 4.0
    lines = 8.0 * mp * (math.sqrt(2.0 * h / (h - g)) + (j.bottom_edge + j.top_edge) / 2.0
                        / (h - g))
    assert 1.0 < reached / lines < 1.6
    assert y.max() > 1.5 * reached
