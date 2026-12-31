# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the bolted beam and column splices: mesh, bolts, bearing of the
column ends, input deck, checks from the FEM forces and one solution of each, against
the analytic design of OpenConex."""

import dataclasses
import math
import shutil

import numpy as np
import pytest
from openconex.connections.splice.splice import filler_factor
from openconex.core.loads import Method

from openfemconex import splice_fem as F
from openfemconex import splice_project as spp
from openfemconex.holes import hole_diameter
from openfemconex.shear_tab_fem import BLOCK, DELTA_MAX, design_strength
from openfemconex.units import display_units

US = display_units("US")
KIP = 4448.2216


def model_data(member="beam"):
    data = spp.new_connection("E", member)
    return data, spp.build(data, US)


def worst(member):
    data, splice = model_data(member)
    return splice, max(spp.combinations(data, US), key=lambda c: abs(c.M))


@pytest.fixture(scope="module")
def beam():
    _, splice = model_data("beam")
    return splice, F.build_model(splice, fast=True)


@pytest.fixture(scope="module")
def column():
    _, splice = model_data("column")
    return splice, F.build_model(splice, fast=True)


# -- mesh and bolts -------------------------------------------------------------------
def test_beam_model(beam):
    splice, m = beam
    fl = splice.flange
    n_flange = 2 * 2 * 2 * fl.rows  # two flanges, two sides, two lines
    n_web = 2 * splice.web.rows * splice.web.columns
    assert len([b for b in m.bolts if b.kind == "flange"]) == n_flange
    assert len([b for b in m.bolts if b.kind == "web"]) == n_web
    assert not m.contact  # a beam splice has a gap: no bearing of the ends
    assert m.lower.shape[1] == 8 and len(m.lower) == len(m.upper)
    for b in m.bolts:
        # the steel under the head, around the hole
        assert len(b.member) >= 16 and all(len(ply) >= 16 for ply in b.plates)
        c = m.nodes[b.member - 1]
        axis = int(np.argmax(np.abs(b.frame[2])))
        across = [i for i in range(3) if i != axis]
        r = np.hypot(*(c[:, across] - np.array(b.center)[across]).T)
        d = splice.flange.bolt.diameter
        assert r.min() == pytest.approx(hole_diameter(d) / 2, abs=0.01) and r.max() <= d
    # inner plates: the flange bolts are in double shear, shear governs R_ult
    b = next(b for b in m.bolts if b.kind == "flange")
    assert b.r_ult == pytest.approx(min(2 * fl.bolt.Fnv * fl.bolt.area,
                                        2.4 * fl.bolt.diameter * splice.beam.tf
                                        * splice.beam.material.Fu,
                                        2.4 * fl.bolt.diameter
                                        * (fl.thickness + fl.inner_thickness) * fl.Fu))
    # the far parts of the members stay elastic, the splice zone does not
    assert 0 < m.elastic.sum() < len(m.elastic)
    assert len(m.sections) == 4 and all(len(s) for s in m.sections)


def test_column_model_with_fillers_and_bearing(column):
    splice, m = column
    assert splice.filler > 0 and splice.finished_ends
    assert len(m.contact) > 50
    # every pair of the bearing faces is on the splice line, one node of each column
    lower = set(np.unique(m.lower).tolist())
    for a, b in m.contact:
        assert a in lower and b not in lower
        assert np.allclose(m.nodes[a - 1], m.nodes[b - 1])
        assert abs(m.nodes[a - 1, 0]) < 1e-6
    # the bolts through the fillers (the shallower column) are reduced (§J5.2)
    shallow = -1 if splice.shallow is splice.lower else 1
    fl = splice.flange
    shear = fl.bolt.Fnv * fl.bolt.area
    factor = filler_factor(splice.filler, splice.filler_developed)
    assert factor < 1
    for b in m.bolts:
        if b.kind == "flange" and b.side == shallow:
            assert b.r_ult <= shear * factor + 1e-6
    # no contact without finished ends
    loose = F.build_model(dataclasses.replace(splice, finished_ends=False), fast=True)
    assert not loose.contact


def welded(member, conf):
    return spp.build(spp.new_connection("E", member, conf), US)


def test_cjp_beam_is_one_piece_with_access_holes():
    splice = welded("beam", "cjp")
    m = F.build_model(splice, fast=True)
    assert not m.bolts and not len(m.flange_plates) and not m.contact
    assert [w.kind for w in m.welds] == ["groove", "groove"]
    assert all(w.size == 0 and w.area > 0 for w in m.welds)  # CJP: base metal
    # every pair is on the splice line, one node of each member
    lower = set(np.unique(m.lower).tolist())
    assert len(m.ties) > 50
    for a, b in m.ties:
        assert (a in lower) != (b in lower)
        assert np.allclose(m.nodes[a - 1], m.nodes[b - 1]) and abs(m.nodes[a - 1, 0]) < 1e-6
    # no web cell inside the access holes
    beam = splice.beam
    half, depth = splice.access_hole.length, splice.access_hole.height
    cells = m.nodes[m.members - 1].mean(axis=1)
    web = np.abs(cells[:, 1]) < beam.tw / 2
    hole = web & (np.abs(cells[:, 0]) < half) & (np.abs(cells[:, 2]) > beam.d / 2 - beam.tf
                                                  - depth + 1e-6) & (
        np.abs(cells[:, 2]) < beam.d / 2 - beam.tf)
    assert not hole.any()


def test_welded_plates_have_fillets_on_both_sides():
    splice = welded("beam", "welded_plates")
    m = F.build_model(splice, fast=True)
    fillets = [w for w in m.welds if w.kind == "fillet"]
    transverse = [w for w in m.welds if w.kind == "transverse"]
    assert len(fillets) == 8  # two sides, two flanges, two edges
    weld = splice.plate.weld
    assert len(transverse) == (4 if weld.transverse else 0)
    for w in fillets + transverse:
        assert w.pairs and w.size == pytest.approx(weld.size)
        for a, b in w.pairs:  # plate node, then the flange face under it
            assert np.allclose(m.nodes[a - 1][:2], m.nodes[b - 1][:2])
    assert len([b for b in m.bolts if b.kind == "web"]) > 0


def test_pjp_column_ties_only_the_throat():
    splice = welded("column", "groove")
    m = F.build_model(splice, fast=True)
    grooves = [w for w in m.welds if w.kind == "groove"]
    assert len(grooves) == 2 and all(w.size > 0 for w in grooves)
    if splice.finished_ends:
        assert m.contact  # the rest of the face bears
    tied = {a for a, _ in m.ties} | {b for _, b in m.ties}
    assert not tied & ({a for a, _ in m.contact} | {b for _, b in m.contact})


def test_shop_welded_column_is_welded_below_and_bolted_above():
    m = F.build_model(welded("column", "shop_welded"), fast=True)
    assert {b.side for b in m.bolts if b.kind == "flange"} == {1}
    assert m.welds and all(w.kind in ("fillet", "transverse") for w in m.welds)


def test_weld_checks_from_spring_forces():
    splice = welded("beam", "welded_plates")
    m = F.build_model(splice, fast=True)
    forces = [(300e3, 10e3, 5e3) if w.kind == "fillet" else (0.0, 0.0, 0.0)
              for w in m.welds]
    res = F.FemResult(True, 1.0, [10e3] * len(m.bolts), [0.2] * len(m.bolts), 0.0, 0.0,
                      0.0, 0.0, weld_forces=forces)
    checks = {c.id: c for c in F.fem_checks(splice, res, m)}
    fillet = checks["splice.fem_fillet_weld"]
    w = next(w for w in m.welds if w.kind == "fillet")
    # along the fillet: shear only (no directional increase)... with a little normal
    assert fillet.demand == pytest.approx(math.hypot(300e3, math.hypot(10e3, 5e3))
                                          / w.length, rel=1e-6)
    # a groove weld: tension of the flange against the base metal (CJP)
    cjp = welded("beam", "cjp")
    mc = F.build_model(cjp, fast=True)
    res = F.FemResult(True, 1.0, [], [], 0.0, 0.0, 0.0, 0.0,
                      weld_forces=[(500e3, 0, 0), (-500e3, 0, 0)])
    groove = {c.id: c for c in F.fem_checks(cjp, res, mc)}["splice.fem_groove_weld"]
    wl = mc.welds[0]
    assert groove.demand == pytest.approx(500e3)
    assert groove.capacity == pytest.approx(0.9 * wl.Fy * wl.area)


def test_weld_forces_sum_the_springs():
    m = F.build_model(welded("beam", "cjp"), fast=True)
    wl = m.welds[0]
    u = {}
    for a, b in wl.pairs:
        u[a], u[b] = np.array([1e-3, 0, 0]), np.zeros(3)
    f = F.weld_forces(u, m)[0]
    assert f[0] == pytest.approx(F.tie_stiffness(m) * 1e-3 * len(wl.pairs))


def test_curve_properties():
    points = [(0.0, 0.0), (0.001, 200e6), (0.004, 500e6), (0.01, 600e6), (0.02, 650e6)]
    c = F.SpliceCurve(points, [0.0, 0.5, 3.0, 8.0, 12.0], Mp=900e6, EI=2e5 * 1e9,
                      length=1000.0, converged=True)
    # Δ_max = 0.34 in = 8.636 mm: between 8 and 12 mm, from 0.01 to 0.02 rad
    t = 0.01 + 0.01 * (DELTA_MAX - 8.0) / 4.0
    assert c.theta_bolt == pytest.approx(t)
    assert c.M_u == pytest.approx(600e6 + 50e6 * (t - 0.01) / 0.01)
    assert c.limit == "rotura del primer perno" and c.M_max == pytest.approx(650e6)
    # secant to Mp/3 = 300e6: between 0.001 and 0.004 rad
    theta = 0.001 + 0.003 * 100 / 300
    assert c.K_i == pytest.approx(300e6 / theta)
    assert c.stiffness_ratio == pytest.approx(c.K_i * 1000 / 2e14)
    # W21X62 of the template: Zx = 144 in³, Ix = 1330 in⁴ (AISC catalogue); the plates
    # of the section leave out the fillets of the web
    I, Z = F.section_properties(spp.build(spp.new_connection("E", "beam"), US).beam)
    assert Z == pytest.approx(144 * 25.4 ** 3, rel=0.06)
    assert I == pytest.approx(1330 * 25.4 ** 4, rel=0.06)


def test_curve_deck_turns_the_loaded_end(tmp_path, beam):
    _, m = beam
    text = F.write_inp(tmp_path / "c.inp", m, F.FemLoads(F.CURVE), rotation=0.05).read_text()
    assert "*CLOAD" not in text
    ref = len(m.nodes) + F.BOLT_NODES * len(m.bolts) + 3
    line = text.split("*BOUNDARY\n")[-1].splitlines()[0].split(",")
    assert (int(line[0]), int(line[1]), int(line[2])) == (ref + 1, 2, 2)
    assert float(line[3]) == pytest.approx(-0.05)


# -- deck -----------------------------------------------------------------------------
def test_deck(tmp_path, column):
    splice, m = column
    loads = F.FemLoads("C", V=100e3, M=200e6, P=1000e3, Vw=40e3, Mw=10e6)
    text = F.write_inp(tmp_path / "c.inp", m, loads).read_text()
    assert text.count("*RIGID BODY") == 2  # the ends: the bolts follow the steel
    assert text.count("*STEP") == 1
    assert "TYPE=GAPUNI, ELSET=BEARING" in text and "*GAP, ELSET=BEARING" in text
    assert "*SOLID SECTION, ELSET=FAR, MATERIAL=ELASTIC" in text
    assert "*NODE PRINT, NSET=SECTIONS" in text
    # the forces at the centre of the splice (the reference of the loaded end)
    cload = text.split("*CLOAD\n")[1].split("*")[0].strip().splitlines()
    values = {tuple(int(v) for v in line.split(",")[:2]): float(line.split(",")[2])
              for line in cload}
    ref = len(m.nodes) + F.BOLT_NODES * len(m.bolts) + 3
    assert values[(ref, 1)] == pytest.approx(-1000e3)  # compression pushes down
    assert values[(ref, 3)] == pytest.approx(-100e3)
    assert values[(ref, 2)] == pytest.approx(40e3)
    assert values[(ref + 1, 2)] == pytest.approx(-200e6)
    assert values[(ref + 1, 3)] == pytest.approx(10e6)
    # one law per bolt strength, at the available strength of the method
    laws = text.count("*MATERIAL, NAME=BOLTLAW")
    assert laws == len({round(b.r_ult, 3) for b in m.bolts})
    block = text.split("*MATERIAL, NAME=BOLTLAW1")[1].split("*PLASTIC\n")[1].split("*")[0]
    sigma = max(float(line.split(",")[0]) for line in block.strip().splitlines())
    r = min(b.r_ult for b in m.bolts)
    assert sigma / math.sqrt(3) * BLOCK ** 2 == pytest.approx(
        0.982 * design_strength(r, Method.LRFD), rel=1e-3)


# -- results and checks ---------------------------------------------------------------
def test_bolt_shear_and_section_motion(beam):
    _, m = beam
    n = len(m.nodes)
    u = {}
    for k, b in enumerate(m.bolts):  # the plate side slips 1 mm along x, 5 mm along the bolt
        a = np.array(b.frame[2])
        u[n + F.BOLT_NODES * k + 1] = np.zeros(3)
        u[n + F.BOLT_NODES * k + 3] = np.array([1.0, 0.0, 0.0]) + 5 * a
    assert F.bolt_shears(u, m) == pytest.approx([1.0] * len(m.bolts))
    # the upper section turns by 0.001 rad and moves 0.5 mm towards the lower one
    disp = {}
    for ids, value in zip(m.sections, (0.0, 0.0, -0.5 - 0.001 * m.arms[1] / 2,
                                       -0.5 + 0.001 * m.arms[1] / 2)):
        for i in ids:
            disp[int(i)] = np.array([value, 0.0, 0.0])
    theta, short = F.section_motion(disp, m)
    assert theta == pytest.approx(0.001) and short == pytest.approx(0.5)


def test_checks(beam):
    splice, m = beam
    nb = len(m.bolts)
    defs = [0.5] * nb
    forces = [10e3] * nb
    res = F.FemResult(True, 1.0, forces, defs, 0.002, 0.1, 0.001, 0.0)
    checks = {c.id: c for c in F.fem_checks(splice, res, m)}
    assert set(checks) == {"splice.fem_flange_bolt", "splice.fem_web_bolt",
                           "splice.fem_plate_strain", "splice.fem_member_strain"}
    bolt = checks["splice.fem_flange_bolt"]
    assert bolt.demand == pytest.approx(10e3)
    assert bolt.capacity == pytest.approx(0.75 * m.bolts[0].r_ult)
    # past Δ_max the demand grows with the deformation: the bolt ruptures
    broken = F.FemResult(False, 0.7, forces, [2 * DELTA_MAX] * nb, 0, 0, 0, 0)
    checks = {c.id: c for c in F.fem_checks(splice, broken, m)}
    assert checks["splice.fem_flange_bolt"].ratio == pytest.approx(2.0)
    assert checks["splice.fem_converged"].status.value == "ng"


# -- solution -------------------------------------------------------------------------
@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_beam_splice(tmp_path):
    """The moment goes through the flange plates as the force couple of the analytic
    design, T = M/d: every flange bolt carries about T/n (a little less: the web plates
    take part of the moment)."""
    splice, combo = worst("beam")
    sides = F.solve_combination(splice, combo, tmp_path, fast=True)
    r, m = sides[0].results, sides[0].model
    assert r.converged and r.fraction == pytest.approx(1.0)
    fl = splice.flange
    T = combo.M / splice.beam.d
    per_bolt = T / (2 * fl.rows)
    flange = [f for f, b in zip(r.bolt_forces, m.bolts) if b.kind == "flange"]
    assert 0.8 * per_bolt < np.mean(flange) < 1.02 * per_bolt
    assert max(flange) / min(flange) < 1.2  # the bolts of a flange share the force
    assert all(c.status.value == "ok" for c in sides[0].checks)
    assert r.rotation > 0 and sides[0].vtu.exists()


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_cjp_beam_splice(tmp_path):
    """CJP: the flange welds take the force couple of the moment, a little less than
    T = M/d because the welded web takes its share."""
    splice = welded("beam", "cjp")
    data = spp.new_connection("E", "beam", "cjp")
    combo = max(spp.combinations(data, US), key=lambda c: abs(c.M))
    side = F.solve_combination(splice, combo, tmp_path, fast=True)[0]
    r = side.results
    assert r.converged
    T = combo.M / splice.beam.d
    tension = max(f[0] for f in r.weld_forces)
    assert 0.75 * T < tension < 1.0 * T
    assert sum(f[0] for f in r.weld_forces) == pytest.approx(0, abs=0.05 * T)
    ids = {c.id for c in side.checks}
    assert "splice.fem_groove_weld" in ids


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_curve_of_the_cjp_beam(tmp_path):
    """A CJP splice is as strong as the member: the curve reaches about M_p and its
    stiffness is that of the uncut member."""
    splice = welded("beam", "cjp")
    c = F.moment_rotation(splice, tmp_path, fast=True)
    assert len(c.points) > 5 and c.theta_bolt is None
    assert 0.9 * c.Mp < c.M_max < 1.3 * c.Mp
    assert 0.7 < c.stiffness_ratio < 1.3
    assert c.vtu.exists()


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_column_splice_in_bearing(tmp_path):
    """Finished ends: the compression goes through the bearing of the ends; the plates
    take only a small share, by compatibility with the shortening of the columns."""
    splice, _ = worst("column")
    combo = spp.Combination("P", Method.LRFD, P=1500e3)
    sides = F.solve_combination(splice, combo, tmp_path, fast=True)
    r = sides[0].results
    assert r.converged
    # the bolts of one side carry the whole force of the plates
    assert sum(r.bolt_forces) / 2 < 0.10 * 1500e3
    assert r.shortening > 0


# -- report ---------------------------------------------------------------------------
def test_report_with_the_fem(beam):
    from openfemconex.report import blocks_to_html

    splice, m = beam
    data, _ = model_data("beam")
    results = spp.run(data, US)
    nb = len(m.bolts)
    res = F.FemResult(True, 1.0, [20e3] * nb, [0.5] * nb, 0.004, 0.2, 0.001, 0.0005, 30, 9)
    combo = results.combos[0]
    combo.fem = [F.FemSide("viga", combo.combo.name, res, m,
                           F.fem_checks(splice, res, m, combo=combo.combo.name))]
    html = blocks_to_html(spp.report_blocks(data, results, US, {}))
    assert "Modelo CalculiX" in html and "Verificaciones con demandas del FEM" in html
    assert "FEM: deformación del perno de ala más exigido" in html
    assert "Giro del empalme" in html and "0.00400 rad" in html
    assert "Modelo de elementos finitos con CalculiX" in html
