# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the bolted angle splice."""

import shutil

import pytest

from openfemconex import angle_fem as F
from openfemconex import angle_splice_project as asp
from openfemconex.units import display_units

SI = display_units("SI_kN_m")


def config(name: str) -> dict:
    data = asp.new_connection("x", asp.KIND_2L if name in asp.DOUBLE else asp.KIND_L)
    data["configuration"] = name
    return data


@pytest.fixture(scope="module")
def chord():
    data = asp.new_connection("EA-1")
    conn = asp.build(data, SI)
    return data, conn, asp.combinations(data, SI)[0], F.build_model(conn, fast=True)


@pytest.mark.parametrize("name", list(asp.CONFIGURATIONS))
def test_every_configuration_meshes_with_its_bolts(name):
    conn = asp.build(config(name), SI)
    m = F.build_model(conn, fast=True)
    cubes = asp.bolt_count(conn)
    if conn.kind.value == "double_central":  # a double-shear bolt is one cube per angle
        cubes += sum(sp.rows * sp.lines * 2 for leg, sp in conn.legs() if conn.central(leg))
    assert len(m.bolts) == cubes
    assert all(len(b.member) and len(b.element) for b in m.bolts)
    assert len(m.elements) and len(m.fixed_end) and len(m.loaded_end)
    assert {b.side for b in m.bolts} == {-1, 1}


def test_bolt_strength_of_one_plane(chord):
    """A325-N 5/8 in in single shear: F_nv A_b = 372 × 198 mm² = 73.7 kN, less than the
    bearing on the 3/8 in angle (2.4 d t F_u = 133 kN)."""
    _, _, _, m = chord
    assert {round(b.r_ult / 1e3, 1) for b in m.bolts} == {73.7}


def test_central_plate_bolts_take_half_the_bearing_of_the_plate():
    data = config("double_central")
    data["v"]["thickness"] = "1/4 in"
    data["back_gap"] = "1/4 in"
    conn = asp.build(data, SI)
    m = F.build_model(conn, fast=True)
    central = [b for b in m.bolts if b.leg == "v"]
    plate = 2.4 * 15.875 * 6.35 * 448.2 / 2
    assert max(b.r_ult for b in central) == pytest.approx(plate, rel=0.01)


def test_the_deck(chord, tmp_path):
    _, _, combo, m = chord
    f = combo.forces()
    text = F.write_inp(tmp_path / "LE1.inp", m, F.FemLoads("LE1", f.N)).read_text()
    assert text.count("*RIGID BODY") == 2 * len(m.bolts) + 2
    assert "TILT1" in text and "CLAMP2" in text and "CLAMP3" in text
    assert f"{421e3:.6e}" in text


def test_checks_from_a_result(chord):
    _, conn, _, m = chord
    n = len(m.bolts)
    res = F.FemResult(True, 1.0, [30e3] * n, [1.0] * (n - 1) + [10.0], 2.0, 0.06, 0.0)
    checks = {c.id: c for c in F.fem_checks(conn, res, m, combo="LE1")}
    assert set(checks) == {"angle_splice.fem_v_bolt", "angle_splice.fem_h_bolt",
                           "angle_splice.fem_element_strain", "angle_splice.fem_member_strain"}
    assert checks["angle_splice.fem_h_bolt"].ratio > 1  # Δ past Δ_max
    assert checks["angle_splice.fem_v_bolt"].ratio < 1
    assert checks["angle_splice.fem_member_strain"].status.value == "ng"


def test_report_puts_the_fem_first(chord):
    data, conn, _, m = chord
    results = asp.run(data, SI)
    n = len(m.bolts)
    res = F.FemResult(True, 1.0, [33.8e3] * n, [1.0] * n, 2.3, 0.0, 0.0, 40.0, 7)
    side = F.FemSide("empalme", "LE1", res, m, F.fem_checks(conn, res, m, combo="LE1"))
    results.combos[0].fem = [side]
    html = asp.report_html(data, results, SI, {"name": "P"})
    assert "Modelo de elementos finitos con CalculiX" in html
    assert html.index("Modelo CalculiX") < html.index("Verificaciones analíticas")
    assert "Perno más cargado del ala vertical" in html
    assert "FEM: perno más exigido del ala vertical" in html


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_solve_the_drawn_chord(tmp_path, chord):
    """The 2L6×6×3/8 chord under N = 421 kN (fast mesh): the most loaded bolt takes
    about 34 kN (34.8 kN in the independent FEM of the project memoria, 34.9 kN in the
    analytic design) and nothing yields."""
    _, conn, combo, _ = chord
    side = F.solve_combination(conn, combo, tmp_path, fast=True)[0]
    r, m = side.results, side.model
    assert r.converged and r.fraction == pytest.approx(1.0)
    v = max(f for b, f in zip(m.bolts, r.bolt_forces) if b.leg == "v")
    assert v == pytest.approx(34.8e3, rel=0.05)
    assert sum(f for b, f in zip(m.bolts, r.bolt_forces) if b.side > 0) == \
        pytest.approx(421e3, rel=0.03)
    assert r.member_peeq < 0.002 and r.element_peeq < 0.002
    assert side.vtu.exists()
