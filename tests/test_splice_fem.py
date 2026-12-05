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
        assert len(b.member) >= 9 and len(b.plates) >= 9  # a 3 x 3 patch on each face
        # the holes are around the bolt
        c = m.nodes[b.member - 1]
        axis = int(np.argmax(np.abs(b.frame[2])))
        across = [i for i in range(3) if i != axis]
        assert np.abs(c[:, across] - np.array(b.center)[across]).max() <= \
            splice.flange.bolt.diameter / 2 + 1e-2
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


def test_welded_splices_wait_for_phase_4():
    data = spp.new_connection("E", "beam", "cjp")
    with pytest.raises(NotImplementedError):
        F.build_model(spp.build(data, US))


# -- deck -----------------------------------------------------------------------------
def test_deck(tmp_path, column):
    splice, m = column
    loads = F.FemLoads("C", V=100e3, M=200e6, P=1000e3, Vw=40e3, Mw=10e6)
    text = F.write_inp(tmp_path / "c.inp", m, loads).read_text()
    assert text.count("*RIGID BODY") == 2 * len(m.bolts) + 2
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
