# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the HSS splices (flanges and butt plate)."""

import shutil

import numpy as np
import pytest

from openfemconex import hss_fem as F
from openfemconex import hss_splice_project as hp
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
US = display_units("US")


def conn_of(config: str):
    data = hp.new_connection("x", f"splice_hss_{config}")
    return data, hp.build(data, SI)


@pytest.mark.parametrize("config", F.FEM_CONFIGURATIONS)
def test_every_fem_configuration_meshes(config):
    data, conn = conn_of(config)
    m = F.build_model(conn, fast=True)
    assert len(m.bolts) == (hp.bolt_count(conn) if conn.kind.flange else 0)
    assert all(len(b.a) and len(b.b) for b in m.bolts)
    assert [w.side for w in m.welds] == ["a", "b"]
    for w in m.welds:
        assert len(w.faces) == len(w.stations) == len(w.lengths) == len(w.position)
        assert set(w.faces) == {0, 1, 2, 3}
    assert len(m.fixed_end) and len(m.loaded_end)
    # every hexahedron has a positive volume (node order of the polar grid)
    for cells in (m.tube_a, m.plate_a):
        c = m.nodes[cells[:, :8] - 1]
        vol = np.einsum("ij,ij->i", c[:, 1] - c[:, 0],
                        np.cross(c[:, 3] - c[:, 0], c[:, 4] - c[:, 0]))
        assert (vol > 0).all()


@pytest.mark.parametrize("config", ("groove", "through_plate"))
def test_analytic_only_configurations_have_no_model(config, tmp_path):
    data, conn = conn_of(config)
    with pytest.raises(ValueError):
        F.build_model(conn)
    combo = hp.combinations(data, SI)[0]
    assert F.solve_combination(conn, combo, tmp_path) == []


def test_weld_perimeter_is_that_of_the_tube():
    """The tributary lengths of the stations add up to the outer perimeter of the
    tube (rounded corners of the rectangular tube taken square)."""
    _, conn = conn_of("flange_four_sides")
    m = F.build_model(conn, fast=True)
    t = conn.tube_a
    assert sum(m.welds[0].lengths) == pytest.approx(2 * (t.bf + t.d), rel=0.02)


def test_the_deck_with_and_without_pretension(tmp_path):
    data, conn = conn_of("flange_four_sides")
    combo = hp.combinations(data, SI)[0]
    loads = F.fem_loads(combo)
    m = F.build_model(conn, fast=True)
    text = F.write_inp(tmp_path / "a.inp", m, loads).read_text()
    assert text.count("*RIGID BODY") == 2 * len(m.bolts) + 2
    assert text.count("*STEP") == 1 and "*CONTACT PAIR" in text
    p = F.build_model(conn, fast=True, pretension=True)
    assert p.pretension == pytest.approx(124.5e3, rel=0.01)  # 3/4 in A325: 28 kips
    text = F.write_inp(tmp_path / "b.inp", p, loads).read_text()
    assert text.count("*STEP") == 2 and p.steps == 2


def test_weld_line_fit_drops_the_corner_peak():
    """A face with a peak at one station: the fitted line is far below the peak, and
    a linear distribution is kept as it is."""
    _, conn = conn_of("flange_four_sides")
    m = F.build_model(conn, fast=True)
    w = m.welds[0]
    k = F.tie_stiffness(m)
    nodes = {}
    for i, st in enumerate(w.stations):
        q = 100.0 * w.lengths[i] / k / len(st)
        if i == 3:
            q *= 3
        for j in st:
            a, b = w.pairs[j]
            nodes[a] = np.zeros(3)
            nodes[b] = np.array([w.sign * q, 0.0, 0.0])
    m.welds = [w]
    fit = F.weld_forces(nodes, m)["a"][0]
    peak = F.weld_forces(nodes, m, peak=True)["a"][0]
    assert peak == pytest.approx(300.0, rel=1e-6)
    assert fit < 0.6 * peak


def test_bolt_tension_governs_by_default():
    data, conn = conn_of("flange_four_sides")
    m = F.build_model(conn, fast=True)
    n = len(m.bolts)
    res = F.FemResult(True, 1.0, [400e3] * n, [1e3] * n, {"a": (500.0, 50.0),
                                                           "b": (500.0, 50.0)},
                      {"tubes": 0.0, "plates": 0.0})
    checks = {c.id: c for c in F.fem_checks(conn, res, m, combo="LE1")}
    assert set(checks) == {"hss_splice.fem_bolt_tension", "hss_splice.fem_bolt_shear",
                           "hss_splice.fem_weld_a", "hss_splice.fem_weld_b",
                           "hss_splice.fem_tube_strain", "hss_splice.fem_plate_strain"}
    assert checks["hss_splice.fem_bolt_tension"].ratio > 1
    informative = {c.id: c for c in F.fem_checks(conn, res, m, combo="LE1",
                                                 prying_governs=False)}
    assert not informative["hss_splice.fem_bolt_tension"].applicable


def test_report_puts_the_fem_first():
    data, conn = conn_of("round_flange")
    results = hp.run(data, SI)
    m = F.build_model(conn, fast=True)
    n = len(m.bolts)
    res = F.FemResult(True, 1.0, [150e3] * n, [2e3] * n, {"a": (900.0, 80.0),
                                                           "b": (900.0, 80.0)},
                      {"tubes": 0.0, "plates": 0.0}, 0.3, 12.0, 9,
                      {"a": (1200.0, 90.0), "b": (1200.0, 90.0)})
    side = F.FemSide("empalme", "LE1", res, m, F.fem_checks(conn, res, m, combo="LE1"))
    results.combos[0].fem = [side]
    html = hp.report_html(data, results, SI, {"name": "P"})
    assert "Modelo de elementos finitos con CalculiX" in html
    assert html.index("Modelo CalculiX") < html.index("Verificaciones analíticas")
    assert "Tracción del perno más cargado" in html
    assert "FEM: soldadura del tubo A a su placa" in html


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_dg24_example_7_4_axial_tension(tmp_path):
    """DG24 Ex. 7.4: HSS6×6×3/8 with a 1 in flange (thicker than t_c = 0.742 in, so no
    prying in the guide), eight 3/4 in bolts, P_u = 164 kips: 91.2 kN per bolt. The
    model, snug tight, adds the elastic prying of a stiff plate (about 40 %); the welds
    take P_u / perimeter on average and nothing yields."""
    data = hp.new_connection("x", "splice_hss_flange_four_sides")
    data["flange"]["thickness_a"] = "1 in"
    data["cases"] = [{"name": "P", "type": "D", "N": "164 kip"}]
    data["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "P", "method": "LRFD",
                                        "factors": {"P": 1.0}}]}
    conn, combo = hp.build(data, US), hp.combinations(data, US)[0]
    side = F.solve_combination(conn, combo, tmp_path, fast=True)[0]
    r = side.results
    assert r.converged
    per_bolt = 164 * 4448.22 / 8
    assert min(r.bolt_tension) > per_bolt
    assert max(r.bolt_tension) < 1.6 * per_bolt
    assert r.peeq["plates"] < 0.002
    assert side.vtu.exists()
