# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the W beams to HSS columns: mesh, loads, checks, report and tests."""

import copy
import json
from pathlib import Path

import numpy as np
import pytest
from openconex.connections.moment.hss_column import HSSDetail, HSSMomentConnection
from openconex.core.loads import Method
from openconex.core.materials import STEELS
from openconex.core.model import HSSShape, IShape

from openfemconex import hc_fem
from openfemconex import hss_moment_project as mh
from openfemconex.end_plate_fem import MomentRotation
from openfemconex.hc_fem import HCFemResult, HCFemSide, fem_checks
from openfemconex.hc_mesh import build_mesh, has_fem
from openfemconex.hss_moment_advice import advice_for
from openfemconex.hss_moment_scene import Layout
from openfemconex.report import check_title
from openfemconex.runner import CcxError, find_ccx
from openfemconex.units import display_units

EXAMPLE = Path(__file__).parents[1] / "examples" / "momento_columna_hss.ocnx"
UNITS = display_units("SI")
CONNECTIONS = {c["name"].split()[0]: c for c in json.loads(
    EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]}
try:
    find_ccx()
    HAS_CCX = True
except CcxError:
    HAS_CCX = False
needs_ccx = pytest.mark.skipif(not HAS_CCX, reason="CalculiX no está instalado")


def volumes(m):
    for cells in m.cells().values():
        if len(cells):
            p = m.nodes[cells - 1]
            c = p[:, [1, 3, 4]] if cells.shape[1] == 8 else p[:, [1, 2, 3]]
            e = c - p[:, :1]
            yield np.einsum("ij,ij->i", np.cross(e[:, 0], e[:, 1]), e[:, 2])


def coarse(name, **changes):
    data = copy.deepcopy(CONNECTIONS[name])
    data.update(changes)
    mc = mh.build(data, UNITS)
    return mc, build_mesh(mc, mh.layout(data, UNITS), 20.0)


# ------------------------------------------------------------------ which ones have a model
def test_details_with_a_model():
    found = {n for n, c in CONNECTIONS.items() if has_fem(mh.build(c, UNITS))}
    assert found == set(CONNECTIONS)
    wide = dict(CONNECTIONS["MT-2"], beam="W16X100", column="HSS8X8X1/2")
    assert not has_fem(mh.build(wide, UNITS))  # the flange does not fit on the face
    short = copy.deepcopy(CONNECTIONS["MT-4"])
    short["tee"]["length"] = "7 in"
    assert not has_fem(mh.build(short, UNITS))  # the WT does not reach both corners


# ------------------------------------------------------------------ mesh
@pytest.mark.parametrize("name", CONNECTIONS)
def test_mesh(name):
    mc, m = coarse(name)
    assert all((v > 0).all() for v in volumes(m))
    used = np.unique(np.concatenate([c.ravel() for c in m.cells().values()]))
    # the nodes left in no element are inside a hole
    centres = np.array([(b.x, b.y, b.z) for side in m.sides for b in side.bolts])
    for p in np.delete(m.nodes, used - 1, axis=0):
        assert np.linalg.norm(centres - p, axis=1).min() < 40.0
    assert len(m.sides) == (2 if mc.two_sided else 1)
    assert m.nodes[m.column.ravel() - 1, 1].max() == pytest.approx(mc.B / 2)
    assert m.nodes[m.column.ravel() - 1, 0].min() == pytest.approx(-mc.H)
    assert len(m.plates) == (0 if mc.detail is HSSDetail.WELDED_DIRECTLY else 2)
    half = {HSSDetail.EXTERNAL_DIAPHRAGM: mc.B / 2 + mc.strip,
            HSSDetail.THROUGH_PLATE: mc.top.width / 2 if mc.top else 0,
            HSSDetail.WT: mc.tee.length / 2 if mc.tee else 0,
            HSSDetail.INTERNAL_DIAPHRAGM: mc.B / 2 - mc.column.t}[mc.detail] if m.plates else 0
    for p in m.plates:
        assert m.nodes[p.cells.ravel() - 1, 1].max() == pytest.approx(half, abs=0.6)
        assert p.column_weld and all(p.column_weld.values())
    for s in m.sides:
        bolts = [b for b in s.bolts if b.flange == 0]
        assert len(bolts) == mc.web.rows and s.web_weld
        flange = [b for b in s.bolts if b.flange]
        assert len(flange) == (4 * mc.rows if name in ("MT-1", "MT-3", "MT-4") else 0)
        assert bool(s.beam_weld) == (name == "MT-5")


def test_a_through_plate_parts_the_tube():
    """No node of the tube is shared above and below the plate: only its welds join them."""
    mc, m = coarse("MT-3")
    top = next(p for p in m.plates if p.top)
    z = m.nodes[top.cells.ravel() - 1, 2]
    for cell in m.nodes[m.column - 1][..., 2]:
        assert cell.max() <= z.min() + 0.1 or cell.min() >= z.max() - 0.1
    assert {k.rsplit("_", 1)[1] for k in top.column_weld} == {"up", "down"}


def test_a_wt_is_welded_only_at_the_corners_of_the_tube():
    mc, m = coarse("MT-4")
    for p in m.plates:
        tube = {b for pairs in p.column_weld.values() for _, b in pairs}
        y = np.abs(m.nodes[np.array(sorted(tube)) - 1, 1])
        assert y.min() > mc.B / 2 - 2.1 * mc.column.t


def test_flange_fillets_are_wedges_with_their_leg():
    mc, m = coarse("MT-2", flange_weld="fillet", flange_weld_size="1/2 in")
    wedges = m.cells()["FILLET"]
    assert len(wedges)
    p = m.nodes[wedges.ravel() - 1]
    assert p[:, 0].min() == pytest.approx(0.0) and p[:, 0].max() == pytest.approx(12.7)


# ------------------------------------------------------------------ loads
def test_loads_of_the_piece_of_column():
    data = CONNECTIONS["MT-1"]
    mc = mh.build(data, UNITS)

    def loads(**values):
        return hc_fem.column_loads(mc, mh.Combination("C", values=values).forces())

    assert loads(V=10e3, V2=5e3, M=1e8, M2=1e8, Pc=100e3)[0] == pytest.approx(85e3)
    assert loads(V=10e3, Pc=5e3, M=0.0)[0] == 0.0  # the shear of the beam adds the rest
    # the unbalanced moment already bends the column: half above and half below
    assert loads(M=1e8, M2=0.0, Mc=4e7)[1] == pytest.approx(0.0)
    assert loads(M=1e8, M2=0.0, Mc=7e7)[1] == pytest.approx(2e7)


# ------------------------------------------------------------------ checks and report
def result(**changes):
    values = dict(converged=True, fraction=1.0, indentation=[3.81, -2.0],
                  peeq={"column": 0.01, "beam": 0.002, "web_plate": 0.0}, web_bolt=40e3,
                  flange_bolts=[], web_weld=(100.0, 300.0), seconds=60.0, increments=10)
    return HCFemResult(**{**values, **changes})


def test_checks_of_the_direct_weld():
    mc, m = coarse("MT-2", flange_weld="fillet", flange_weld_size="1/2 in")
    found = {c.id: c for c in fem_checks(mc, result(flange_weld=(800.0, 0.0)), m)}
    assert found["hss_moment.fem_indentation"].ratio == pytest.approx(3.81 / (0.03 * mc.B))
    assert found["hss_moment.fem_strain_column"].ratio == pytest.approx(0.2)
    w = 0.75 * 0.6 * mc.FEXX * 1.5 * 2 * 12.7 * 2**-0.5  # two fillets, loaded across
    assert found["hss_moment.fem_flange_weld"].ratio == pytest.approx(800.0 / w, rel=1e-3)
    asd = {c.id: c for c in fem_checks(mc, result(), m, method=Method.ASD)}
    # the loads of ASD go into the model times 1.5: Omega = 1.5 / phi gives the same ratio
    for key in ("fem_web_bolts", "fem_web_weld"):
        assert asd[f"hss_moment.{key}"].ratio == pytest.approx(
            found[f"hss_moment.{key}"].ratio, rel=1e-3)


def test_checks_of_the_diaphragm():
    mc, m = coarse("MT-1")
    res = result(converged=False, fraction=0.8, flange_bolts=[60e3, 70e3],
                 column_weld=(50.0, 400.0), peeq={"column": 0.0, "beam": 0.0, "diaphragm": 0.06})
    checks = fem_checks(mc, res, m)
    found = {c.id: c for c in checks}
    assert "hss_moment.fem_indentation" not in found
    assert found["hss_moment.fem_convergence"].status.value == "ng"
    assert found["hss_moment.fem_strain_diaphragm"].status.value == "ng"
    assert {"hss_moment.fem_flange_bolts", "hss_moment.fem_column_weld"} <= set(found)
    for c in checks:
        assert check_title(c) != c.id and advice_for(c.id) != advice_for("nothing")
        assert not mh.is_limit(c)


@pytest.mark.parametrize("name, key", (("MT-3", "through_plate"), ("MT-4", "tee"),
                                       ("MT-7", "internal")))
def test_checks_of_the_other_plates(name, key):
    mc, m = coarse(name)
    res = result(flange_bolts=[] if name == "MT-7" else [60e3, 70e3],
                 column_weld=(300.0, 400.0), peeq={key: 0.02})
    checks = fem_checks(mc, res, m)
    found = {c.id: c for c in checks}
    assert found[f"hss_moment.fem_strain_{key}"].ratio == pytest.approx(0.4)
    assert ("hss_moment.fem_indentation" in found) == (name == "MT-7")
    if name == "MT-4":  # flare-bevel weld, SMAW: 5/16 of the radius 2t, phi 0.80
        cap = 0.80 * 0.60 * mc.FEXX * 5 / 16 * 2 * mc.column.t
        assert found["hss_moment.fem_column_weld"].ratio == pytest.approx(500.0 / cap, rel=1e-3)
    for c in checks:
        assert check_title(c) != c.id and advice_for(c.id) != advice_for("nothing")


def test_a_full_penetration_internal_diaphragm_has_no_weld_to_check():
    mc, m = coarse("MT-8")
    found = {c.id for c in fem_checks(mc, result(column_weld=(300.0, 400.0)), m)}
    assert "hss_moment.fem_column_weld" not in found


def curve(mc, stiffness, M_max):
    """Straight up to M_max with K L/EI = stiffness, and flat after it."""
    EI, L = hc_fem.beam_stiffness(mc), 9144.0
    knee = M_max / (stiffness * EI / L)
    return MomentRotation([(0.0, 0.0), (knee, M_max), (0.03, M_max)], M_max, True, L, EI,
                          M_max / 2, 0.0)


@pytest.mark.parametrize("restraint, good, bad, key", (
    ("fr", (30.0, 0.9), (10.0, 0.9), "fem_omf_restraint"),
    ("pr", (10.0, 0.6), (10.0, 0.4), "fem_omf_pr")))
def test_the_curve_checks_the_class_of_an_omf(restraint, good, bad, key):
    data = copy.deepcopy(CONNECTIONS["MT-8"])
    data["seismic"]["restraint"] = restraint
    mc = mh.build(data, UNITS)
    Mp = mc.beam.material.Fy * mh.omf_of(data, UNITS).beam_Zx
    for (k, M), ok in ((good, True), (bad, False)):
        block, = mh.seismic_results(data, UNITS, curve(mc, k, M * Mp))
        c = block.checks[-1]
        assert c.id == f"hss_moment.{key}" and (c.status.value == "ok") == ok
        assert check_title(c) != c.id and advice_for(c.id) != advice_for("nothing")


def test_report_with_the_model_and_the_curve():
    data = CONNECTIONS["MT-2"]
    mc, m = coarse("MT-2")
    results = mh.run(data, UNITS)
    combo = results.combos[0]
    page = mh.report_html(data, results, UNITS, {})
    assert "resuelva con CalculiX" in page and "La curva se calcula con CalculiX" in page
    combo.fem = [HCFemSide("unión", combo.combo.name, result(), m, fem_checks(mc, result(), m))]
    EI = hc_fem.beam_stiffness(mc)
    K = 8 * EI / 9144.0
    results.curve = MomentRotation([(0.0, 0.0), (0.002, 0.002 * K), (0.02, 0.01 * K)], 1.0, True,
                                   9144.0, EI, 0.001 * K, 0.0)
    assert results.curve.classification == "PR"
    page = mh.report_html(data, results, UNITS, {}, fem_figures={"curva": "c.png"})
    for text in ("Modelo CalculiX", "Verificaciones con demandas del FEM", "c.png",
                 "parcialmente restringida", "FEM: desplazamiento de la cara"):
        assert text in page, text
    assert page.index("Modelo CalculiX") < page.index("Verificaciones analíticas</h3>")
    combo.fem[0].checks = fem_checks(mc, result(indentation=[20.0, 0.0]), m)
    assert not combo.ok and not results.ok
    assert mh.governing(results.all_checks()).id == "hss_moment.fem_indentation"


# ------------------------------------------------------------------ CalculiX
def steel(fy, fu):
    return STEELS["ASTM A992"].model_copy(update={"name": "ensayo", "Fy": fy, "Fu": fu})


TESTS = {
    # face, depth and wall of the tube, its Fy and Fu; d, bf, tf, tw of the beam;
    # moments [kN·m] measured at 3 % of the face
    "P1": ((200, 150, 6.4, 468, 620.7), (203, 102, 6.5, 5.8), (23.93, 24.72)),
    "P3": ((250, 150, 6.4, 444.8, 596.5), (303, 101, 5.7, 5.1), (28.77, 28.71)),
}
"""Tests of I beams fillet-welded all around to rectangular tubes: "Experimental investigation of
welded I-beam to RHS column connections", REM - International Engineering Journal (SciELO)."""


@needs_ccx
@pytest.mark.ccx
@pytest.mark.parametrize("name", TESTS)
def test_reproduces_the_tests_of_beams_welded_to_the_face(name, tmp_path):
    (B, H, t, Fy, Fu), (d, bf, tf, tw), measured = TESTS[name]
    mc = HSSMomentConnection(
        detail=HSSDetail.WELDED_DIRECTLY, beam_Sx=1e5, flange_weld=1.5 * tf,
        beam=IShape(name="I", d=d, bf=bf, tf=tf, tw=tw, grade="b",
                    materials={"b": steel(350, 450)}),
        column=HSSShape(name="RHS", d=H, width=B, t=t, grade="c", materials={"c": steel(Fy, Fu)}))
    m = build_mesh(mc, Layout(0.0, 0.0), 12.0)
    _, points = hc_fem.push_curve(mc, m, tmp_path / "c.inp", 0.05)
    face = [float(np.mean(np.abs(hc_fem.indentations(u, m)[:2]))) for _, u in points]
    M = np.interp(0.03 * B, face, [M / 1e6 for M, _ in points])
    assert M == pytest.approx(np.mean(measured), rel=0.08)


@needs_ccx
@pytest.mark.ccx
@pytest.mark.parametrize("name", ("MT-3", "MT-4", "MT-7"))
def test_solves_the_other_details(name, tmp_path):
    """The flange force of the analytic calculation, above what the web takes, in equilibrium
    with the moment of the beam."""
    data = copy.deepcopy(CONNECTIONS[name])
    data["two_sided"] = False
    mc, at = mh.build(data, UNITS), mh.layout(data, UNITS)
    M = 80e6
    combo = mh.Combination("C", Method.LRFD, {"V": 30e3, "M": M})
    side, = hc_fem.solve_combination(mc, at, combo, tmp_path, size=24.0)
    res = side.results
    assert res.converged and max(res.peeq.values()) < 0.01
    assert all(c.ratio < 1 for c in side.checks)
    if res.flange_bolts:  # each bolt takes its part of M/d or somewhat less
        each = M / mc.beam.d / (2 * mc.rows)
        assert 0.7 * each < max(res.flange_bolts) < 1.35 * each


@needs_ccx
@pytest.mark.ccx
def test_solves_a_combination_and_its_curve(tmp_path):
    data = CONNECTIONS["MT-2"]
    mc, at = mh.build(data, UNITS), mh.layout(data, UNITS)
    combos = mh.combinations(data, UNITS)
    combo = max(combos, key=lambda c: c.M)
    side, = hc_fem.solve_combination(mc, at, combo, tmp_path, size=20.0)
    assert side.results.converged and side.vtu.exists()
    # the top flange pulls the face out and the bottom one pushes it in
    top, bottom = side.results.indentation[:2]
    assert top > 0 > bottom
    curve = hc_fem.moment_rotation(mc, at, 9144.0, combos, tmp_path, size=20.0, rotation=0.02)
    assert curve.converged and curve.classification == "PR"
    assert curve.M_max > combo.M
