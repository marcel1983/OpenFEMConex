# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the truss support on an HSS column (truss_fem)."""

import math
import re
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from openconex.connections.truss.support import resultant

from openfemconex import truss_fem as F
from openfemconex import truss_project as trp
from openfemconex.tr_scene import stiffener_levels
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
GRAVITY = {"CS_N": "252.4 kN", "CS_Vz": "42.7 kN", "CI_N": "-406.3 kN", "CI_Vz": "-93.4 kN",
           "D_N": "-136.5 kN", "Pc": "-378.7 kN"}
"""Simultaneous member forces of the drawn detail (LRFD), as in test_truss_support."""


def gravity():
    data = trp.new_connection("AA-1")
    data["cases"] = [{"name": "U", "type": "D", **GRAVITY}]
    data["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "G", "method": "LRFD", "factors": {"U": 1.0}}]}
    conn, geometry = trp.fem_connection(data, SI)
    return conn, geometry, trp.combinations(data, SI)[0]


@pytest.fixture(scope="module")
def coarse():
    conn, geometry, combo = gravity()
    return conn, geometry, combo, F.build_model(conn, geometry, size=80.0)


def test_the_mesh_has_every_part(coarse):
    conn, _, _, m = coarse
    assert len(m.bolts) == 18
    assert all(len(b.column) >= 4 and len(b.truss) >= 4 for b in m.bolts)
    assert {ml.role for ml in m.members} == {"top_chord", "bottom_chord", "diagonal"}
    # a node belongs to one rigid body at most
    bodies = [set(b.column) for b in m.bolts] + [set(b.truss) for b in m.bolts] + \
        [set(ml.nodes) for ml in m.members] + [set(m.bottom), set(m.top)]
    seen: set = set()
    for body in bodies:
        assert not seen & body
        seen |= body
    for name in ("CPFRONT", "TPBACK", "WALL", "CPBACK"):
        assert len(m.surfaces[name][1]) > 0
    # every stiffener is welded on both legs, on both sides of the column
    levels = stiffener_levels(conn)
    for kind in ("stiffener_plate", "stiffener_wall"):
        lines = [w for w in m.welds if w.kind == kind]
        assert len(lines) == 2 * len(levels) and all(w.pairs for w in lines)
    assert all(w.pairs for w in m.welds if w.kind == "corner")
    assert not m.elastic.all() and m.elastic.any()


def test_end_stiffeners_stay_on_the_column_plate(coarse):
    conn = coarse[0]
    cp, t = conn.column_plate, conn.column.stiffener.thickness
    levels = stiffener_levels(conn)
    assert min(levels) >= -cp.bottom + t / 2 - 1e-9 and max(levels) <= cp.top - t / 2 + 1e-9
    assert len(levels) == conn.bolts.rows + 1


def test_loads_are_the_analytic_resultant(coarse):
    """The member forces of the model, summed at the bolt-group centroid, are the
    resultant of the analytic design."""
    conn, _, combo, m = coarse
    loads = F.fem_loads(conn, combo)
    R = resultant(conn, combo.forces())
    force, moment = np.zeros(3), np.zeros(3)
    for ml in m.members:
        v = np.array(loads.members[ml.role])
        force += v[:3]
        moment += v[3:] + np.cross(ml.point, v[:3])
    assert force[0] == pytest.approx(R.N)
    assert force[2] == pytest.approx(R.V)
    assert moment[1] == pytest.approx(R.M)
    assert loads.P == pytest.approx(-378.7e3)


def test_the_deck(coarse, tmp_path):
    conn, _, combo, m = coarse
    text = F.write_inp(tmp_path / "G.inp", m, F.fem_loads(conn, combo)).read_text()
    assert text.count("*CONTACT PAIR") == 2
    assert text.count("*RIGID BODY") == 3 + 2  # members and ends of the column, no bolts
    assert "TYPE=GAPUNI" not in text
    # the loads go in with a sticky contact, which two more steps release
    assert text.count("*STEP") == 3 and text.count("*CLOAD") == 1
    assert text.count("*CHANGE SURFACE BEHAVIOR, INTERACTION=STEEL") == 2
    laws = re.findall(r"OVERCLOSURE=LINEAR\n\S+, (\S+)\n", text)
    assert [float(v) for v in laws] == [0.5, 0.1, F.CONTACT_TENSION]


def test_an_unfinished_release_keeps_the_last_solution(coarse, monkeypatch):
    """The first step carries the whole load: if a later one fails, the result stands and
    says how much tension its contacts still hold."""
    from types import SimpleNamespace

    from openfemconex import results

    m = coarse[3]
    monkeypatch.setattr(results, "read_dat", lambda path: {})
    monkeypatch.setattr(results, "read_frd", lambda path: {})
    monkeypatch.setattr(F, "bolt_forces", lambda *a: ([], []))
    monkeypatch.setattr(F, "weld_forces", lambda *a: [])
    monkeypatch.setattr(F, "_peeq", lambda *a: {})

    def read(step, time, converged=False):
        run = SimpleNamespace(converged=converged, step=step, step_time=time, seconds=1.0,
                              increments=4)
        r = F.read_result(Path("x"), m, run)
        return r.converged, r.fraction, r.contact_tension

    assert read(1, 0.6) == (False, 0.6, 0.5)
    assert read(1, 1.0) == (True, 1.0, 0.5)
    assert read(2, 1.0) == (True, 1.0, 0.1)
    assert read(3, 1.0, True) == (True, 1.0, F.CONTACT_TENSION)


def test_checks_from_a_result(coarse):
    """The FEM checks of a made-up result: the bolt with the largest tension, the
    stiffener welds and the strains."""
    conn, _, _, m = coarse
    n = len(m.bolts)
    res = F.FemResult(True, 1.0, [100e3] + [0.0] * (n - 1), [10e3] * n,
                      {"column": 0.06, "column_plate": 0.0, "truss_plate": 0.0,
                       "stiffeners": 0.01},
                      [(0.0, 50e3, 0.0) if w.kind == "stiffener_wall" else (0.0, 0.0, 0.0)
                       for w in m.welds])
    checks = {c.id: c for c in F.fem_checks(conn, res, m, combo="G")}
    assert set(checks) == {"truss.fem_bolt_tension", "truss.fem_bolt_shear",
                           "truss.fem_stiffener_wall_weld", "truss.fem_stiffener_plate_weld",
                           "truss.fem_column_strain", "truss.fem_column_plate_strain",
                           "truss.fem_truss_plate_strain", "truss.fem_stiffener_strain"}
    # 1-1/4 in A325-N: φ F'nt A_b with f_rv = 10 kN / A_b
    ab = math.pi * (1.25 * 25.4) ** 2 / 4
    assert checks["truss.fem_bolt_tension"].demand == pytest.approx(100e3)
    assert 0.75 * 620.5 * ab * 0.99 < checks["truss.fem_bolt_tension"].capacity < \
        0.75 * 620.5 * ab * 1.01
    assert checks["truss.fem_column_strain"].status.value == "ng"
    weld = checks["truss.fem_stiffener_wall_weld"]
    assert weld.demand > 0 and weld.ratio < 1


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_drawn_detail(tmp_path):
    """The gravity combination of the validation detail (200 mm stiffener legs): the top
    chord pulls the top rows of bolts, the bottom of the plates bears, the HSS wall
    under the stiffeners stays well below 5 % of plastic strain."""
    conn, geometry, combo = gravity()
    side = F.solve_combination((conn, geometry), combo, tmp_path, size=80.0)[0]
    r, m = side.results, side.model
    assert r.converged and r.fraction == pytest.approx(1.0)
    rows = sorted({round(b.z) for b in m.bolts})
    top = [t for t, b in zip(r.bolt_tension, m.bolts) if round(b.z) == rows[-1]]
    bottom = [t for t, b in zip(r.bolt_tension, m.bolts) if round(b.z) == rows[0]]
    # the top chord (252 kN) is taken by the top rows, with prying
    assert min(top) > 252.4e3 / 2
    assert max(bottom) < 0.2 * min(top)
    assert r.peeq["column"] < 0.05
    ids = {c.id for c in side.checks}
    assert {"truss.fem_bolt_tension", "truss.fem_column_strain"} <= ids
    assert side.vtu.exists()


def test_report_puts_the_fem_first(coarse):
    """A combination solved with CalculiX: its model table, its checks and then the
    analytic ones, in the report."""
    conn, _, combo, m = coarse
    data = trp.new_connection("AA-1")
    data["cases"] = [{"name": "U", "type": "D", **GRAVITY}]
    data["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "G", "method": "LRFD", "factors": {"U": 1.0}}]}
    results = trp.run(data, SI)
    n = len(m.bolts)
    res = F.FemResult(True, 1.0, [300e3] + [0.0] * (n - 1), [10e3] * n,
                      {"column": 0.004, "column_plate": 0.0, "truss_plate": 0.0,
                       "stiffeners": 0.001}, [(0.0, 0.0, 0.0)] * len(m.welds), 3.0)
    side = F.FemSide("apoyo", "G", res, m, F.fem_checks(conn, res, m, combo="G"))
    results.combos[0].fem = [side]
    html = trp.report_html(data, results, SI, {"name": "Nave"})
    assert "Modelo de elementos finitos con CalculiX" in html
    fem, analytic = html.index("Modelo CalculiX"), html.index("Verificaciones analíticas")
    assert fem < analytic
    assert "FEM: perno más traccionado" in html
    assert "Perno más traccionado (con efecto palanca)" in html


# ------------------------------------------------------------------------- W column
def w_column():
    data = trp.new_connection("AA-2", trp.KIND_W)
    conn, geometry = trp.fem_connection(data, SI)
    return data, conn, geometry, trp.combinations(data, SI)


def test_w_column_model_has_no_column_plate():
    """W column: flanges and web are one body, the truss plate bears on the flange and
    the bolts go through it; no column plate, stiffeners or column welds."""
    _, conn, geometry, _ = w_column()
    m = F.build_model(conn, geometry, size=80.0)
    s = conn.column.shape
    assert len(m.column_plate) == 0 and len(m.stiffeners) == 0 and not m.welds
    assert len(m.bolts) == conn.bolts.rows * conn.bolts.columns
    for b in m.bolts:  # the column washer is on the flange
        assert np.all(m.nodes[b.column - 1, 0] >= -s.tf - 1e-6)
        assert len(b.truss) >= 4
    assert len(m.surfaces["CPFRONT"][1]) and len(m.surfaces["TPBACK"][1])
    assert not len(m.surfaces["WALL"][1]) and m.plate_contact
    # the web is meshed: a cell centre on the column axis, half way through the depth
    centres = m.nodes[m.column - 1].mean(axis=1)
    web = (np.abs(centres[:, 1]) < s.tw) & (np.abs(centres[:, 0] + s.d / 2) < s.d / 4)
    assert web.any()


def test_w_column_deck_and_checks(tmp_path):
    _, conn, geometry, combos = w_column()
    m = F.build_model(conn, geometry, size=80.0)
    path = F.write_inp(tmp_path / "w.inp", m, F.fem_loads(conn, combos[1]))
    text = path.read_text()
    assert "*SURFACE, NAME=WALL" not in text and "CPBACK" not in text
    assert text.count("*CONTACT PAIR") == 1
    n = len(m.bolts)
    res = F.FemResult(True, 1.0, [50e3] * n, [10e3] * n,
                      {"column": 0.0, "column_plate": 0.0, "truss_plate": 0.0,
                       "stiffeners": 0.0}, [], 3.0)
    ids = {c.id for c in F.fem_checks(conn, res, m, combo="G")}
    assert "truss.fem_column_plate_strain" not in ids
    assert "truss.fem_stiffener_strain" not in ids
    assert {"truss.fem_bolt_tension", "truss.fem_column_strain"} <= ids


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_w_column(tmp_path):
    """The second LRFD combination of the W template: converges, the top row takes the
    top chord with some prying and the flange stays elastic."""
    data, conn, geometry, combos = w_column()
    side = F.solve_combination((conn, geometry), combos[1], tmp_path, size=80.0)[0]
    r, m = side.results, side.model
    assert r.converged
    top = max(b.z for b in m.bolts)
    t_top = [t for t, b in zip(r.bolt_tension, m.bolts) if b.z == top]
    chord = 136e3  # top chord of LRFD-2
    assert chord / 4 < min(t_top) < chord
    assert r.peeq["column"] < 0.002
    results = trp.run(data, SI)
    results.combos[1].fem = [side]
    html = trp.report_html(data, results, SI, {"name": "Nave"})
    assert "columna W (ala y alma" in html


def scaled(combo, factor):
    return replace(combo, values={k: factor * v for k, v in combo.values.items()})


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
@pytest.mark.parametrize("column", ["hss", "w"])
def test_lightly_loaded_bolts_take_their_share(tmp_path, column):
    """A contact that held the plates together gave bolts with almost no tension at a low
    load. The plates are elastic there, so the tension follows the load."""
    light = 0.25
    if column == "hss":
        conn, geometry, full = gravity()
        reference = 318e3  # the whole load, test_solve_the_drawn_detail
    else:
        _, conn, geometry, combos = w_column()
        full = combos[1]
        side = F.solve_combination((conn, geometry), full, tmp_path / "1", size=80.0)[0]
        reference = max(side.results.bolt_tension)
    side = F.solve_combination((conn, geometry), scaled(full, light), tmp_path / "2",
                               size=80.0)[0]
    r = side.results
    assert r.converged and r.contact_tension == F.CONTACT_TENSION
    assert max(r.bolt_tension) == pytest.approx(light * reference, rel=0.1)


# ------------------------------------------------------------------------- curve
def test_curve_properties():
    """K_s at λ = 1, the first bolt rupture interpolated, the limit."""
    M = 100e6
    points = [(0.0, 0.0), (0.001, 50e6), (0.002, 100e6), (0.005, 150e6), (0.010, 200e6)]
    c = F.TrussCurve("G", M, points, [0.0, 50e3, 100e3, 300e3, 500e3], 400e3, False, 2.0)
    assert c.theta == pytest.approx(0.002)
    assert c.K_s == pytest.approx(M / 0.002)
    assert c.K_i == pytest.approx(50e6 / 0.001)
    assert c.lambda_bolt == pytest.approx(1.75)
    assert c.lambda_u == pytest.approx(1.75)
    assert c.limit == "rotura del primer perno a tracción"
    c = F.TrussCurve("G", M, points[:3], [0.0, 1.0, 2.0], 400e3, False, 2.0)
    assert c.lambda_bolt is None and c.lambda_u == pytest.approx(1.0)
    assert c.limit.startswith("fluencia")
    blocks = F.curve_blocks(c, SI, "curva.png")
    assert blocks[0] == ("h2", F.CURVE) and blocks[-1][0] == "figs"


def test_curve_combination_and_factor():
    data, conn, _, combos = w_column()
    data["curve"] = True
    best = trp.curve_combination(data, SI)
    assert best.name == F.governing_combination(conn, combos).name
    data["curve_combination"] = combos[0].name
    assert trp.curve_combination(data, SI).name == combos[0].name
    data["curve_combination"] = "XX"
    with pytest.raises(ValueError, match="no existe"):
        trp.curve_combination(data, SI)
    f = F.curve_factor(conn, best)
    assert F.CURVE_FACTOR <= f <= F.CURVE_FACTOR_MAX


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_curve_of_the_w_column(tmp_path):
    """The W template under its governing combination: the curve rises from zero, its
    secant stiffness is positive and the report shows it."""
    data, conn, geometry, combos = w_column()
    combo = F.governing_combination(conn, combos)
    curve = F.moment_rotation((conn, geometry), combo, tmp_path, size=80.0, fast=True)
    assert len(curve.points) > 10
    assert all(t1 >= t0 for (t0, _), (t1, _) in zip(curve.points, curve.points[1:]))
    assert curve.K_s > 0 and curve.lambda_u >= 1.0
    assert F.curve_figure(curve, tmp_path / "c.png").exists()
    results = trp.run(data, SI)
    results.curve = curve
    html = trp.report_html(data, results, SI, {"name": "Nave"})
    assert "Curva momento-giro" in html and "K_s = M/θ" in html
