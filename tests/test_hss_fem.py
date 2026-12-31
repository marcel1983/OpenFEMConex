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
WELDED = tuple(c for c in F.FEM_CONFIGURATIONS if c != "side_plates")
"""The configurations with plates welded to the tubes (S-1 is bolted only)."""


def conn_of(config: str):
    data = hp.new_connection("x", f"splice_hss_{config}")
    return data, hp.build(data, SI)


@pytest.mark.parametrize("config", WELDED)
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
    assert text.count("*RIGID BODY") == 2  # the ends: the bolts follow the steel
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


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
@pytest.mark.parametrize("config", ["round_flange", "flange_four_sides"])
def test_lightly_loaded_bolts_balance_the_tension(tmp_path, config):
    """The contact only pushes: the bolts take at least the axial tension, also when it is
    small."""
    data = hp.new_connection("x", f"splice_hss_{config}")
    data["cases"] = [{"name": "P", "type": "D", "N": "30 kN", "My": "2 kN·m"}]
    conn, combo = hp.build(data, SI), hp.combinations(data, SI)[0]
    r = F.solve_combination(conn, combo, tmp_path, fast=True)[0].results
    assert r.converged
    assert sum(r.bolt_tension) > combo.values["N"]


def test_curve_deck_turns_the_loaded_end(tmp_path):
    _, conn = conn_of("flange_two_sides")
    m = F.build_model(conn, fast=True)
    text = F.write_inp(tmp_path / "c.inp", m, F.FemLoads(F.CURVE), rotation=0.05).read_text()
    assert "*CLOAD" not in text and "FREQUENCY=1" in text
    n = len(m.nodes) + 4 * len(m.bolts)
    assert f"{n + 4}, 2, 2, {0.05:.6e}" in text


def test_curve_properties():
    c = F.HSSCurve([(0.0, 0.0), (0.01, 50e6), (0.02, 80e6), (0.04, 90e6)],
                   [0.0, 100e3, 200e3, 260e3], 250e3, 100e6, 1e13, 1000.0, True)
    assert c.theta_bolt == pytest.approx(0.02 + 0.02 * 50 / 60)
    assert c.M_u == pytest.approx(80e6 + 10e6 * 50 / 60)
    assert c.limit == "rotura del primer perno a tracción"
    assert c.K_i == pytest.approx(5e9)  # M_p/3 on the first segment
    assert c.stiffness_ratio == pytest.approx(5e9 * 1000 / 1e13)


def test_who_has_the_curve():
    beam = hp.new_connection("x", "splice_hss_flange_two_sides")
    column = hp.new_connection("x", "splice_hss_flange_four_sides")
    groove = hp.new_connection("x", "splice_hss_groove")
    groove["member"] = "beam"
    assert hp.wants_curve(beam) and not hp.wants_curve(column)
    column["curve"] = True
    assert hp.wants_curve(column) and not hp.wants_curve(groove)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_moment_rotation_of_the_beam_template(tmp_path):
    """HSS8×4×3/8 beam with 1 in flanges on two sides (fast mesh): the curve reaches the
    plastic moment of the tube and the first bolt reaches F_nt A_b on the way."""
    data, conn = conn_of("flange_two_sides")
    c = F.moment_rotation(conn, tmp_path, fast=True)
    assert len(c.points) > 5 and c.converged
    assert c.M_max > 0.95 * c.Mp
    assert c.theta_bolt is not None and c.M_u < c.Mp
    assert 0.3 < c.stiffness_ratio < 1.2
    html = hp.report_html(data, hp.HSSResults(hp.run(data, SI).combos, curve=c), SI,
                          {"name": "P"})
    assert "Curva momento-giro" in html and "M_u / M_p" in html
    assert F.curve_figure(c, tmp_path / "c.png", SI).exists()


def _ribbed(config: str, **stiffeners):
    data = hp.new_connection("x", f"splice_hss_{config}")
    data["stiffeners"] = {**hp.STIFFENERS, **stiffeners}
    return data


@pytest.mark.parametrize("config", WELDED)
def test_stiffeners_are_meshed_and_tied(config, tmp_path):
    from openconex.connections.splice.hss import stiffener_layout

    data = _ribbed(config)
    conn = hp.build(data, SI)
    m = F.build_model(conn, fast=True)
    ribs = stiffener_layout(conn)
    assert len(m.ribs) and len(m.rib_welds) == len(ribs)
    assert all(w.pairs for w in m.rib_welds)
    # every stiffener node lies on the side of its tube, between the plate and L_st
    xs = m.nodes[np.unique(m.ribs) - 1, 0]
    assert xs.min() > m.ends[0] and xs.max() < m.ends[1]
    deck = F.write_inp(tmp_path / "r.inp", m, F.fem_loads(hp.combinations(data, SI)[0]))
    text = deck.read_text()
    assert "ELSET=RIBS" in text and "*MATERIAL, NAME=RIBSTEEL" in text
    plain = F.build_model(hp.build(hp.new_connection("x", f"splice_hss_{config}"), SI),
                          fast=True)
    assert not len(plain.ribs) and not plain.rib_ties


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_dg24_example_7_3_with_ribs_needs_a_much_thinner_flange(tmp_path):
    """DG24 Ex. 7.3 (HSS6.625×0.375, six 7/8 in bolts, P_u = 150 kips) needs t_p ≥
    0.610 in without stiffeners (and 1 1/2 in with the elastic prying of the model). With
    a 1/2 in rib between each pair of bolts a 3/4 in flange carries it: the FEM bolt
    tension (elastic prying included) passes and neither the ribs nor the flange
    yield."""
    data = _ribbed("round_flange")
    data["flange"]["thickness_a"] = "3/4 in"
    data["cases"] = [{"name": "P", "type": "D", "N": "150 kip"}]
    data["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "P", "method": "LRFD",
                                        "factors": {"P": 1.0}}]}
    conn, combo = hp.build(data, US), hp.combinations(data, US)[0]
    side = F.solve_combination(conn, combo, tmp_path, fast=True)[0]
    r = side.results
    assert r.converged
    per_bolt = 150 * 4448.22 / 6
    assert per_bolt < max(r.bolt_tension) < 1.8 * per_bolt
    assert r.peeq["stiffeners"] < 0.002 and r.peeq["plates"] < 0.002
    ids = {c.id: c for c in side.checks}
    assert ids["hss_splice.fem_bolt_tension"].ratio < 1.0
    assert ids["hss_splice.fem_stiffener_weld_a"].ratio < 1.0
    assert "hss_splice.fem_stiffener_strain" in ids


# ------------------------------------------------------------------------- S-1
def _volumes_positive(m, cells) -> bool:
    c = m.nodes[cells[:, :8] - 1]
    vol = np.einsum("ij,ij->i", c[:, 1] - c[:, 0],
                    np.cross(c[:, 3] - c[:, 0], c[:, 4] - c[:, 0]))
    return bool((vol > 0).all())


def test_side_plates_mesh_and_deck(tmp_path):
    """S-1 template (HSS8×8×1/2, plates on the four faces, through bolts): one connector
    per bolt and face (two per through bolt) along y or z, a contact pair per plate, no
    welds."""
    data, conn = conn_of("side_plates")
    m = F.build_model(conn, fast=True)
    assert len(m.bolts) == 2 * hp.bolt_count(conn)
    assert {b.axis for b in m.bolts} == {1, 2}
    assert all(len(b.a) and len(b.b) for b in m.bolts)
    assert not m.welds and not m.ties and len(m.pairs) == 4
    assert all(len(cells) for _, cells, _ in m.surfaces.values())
    assert _volumes_positive(m, m.plate_a) and _volumes_positive(m, m.plate_b)
    assert _volumes_positive(m, m.tube_a)
    text = F.write_inp(tmp_path / "s.inp", m, F.fem_loads(hp.combinations(data, SI)[0])
                       ).read_text()
    assert text.count("*CONTACT PAIR") == 4 and "ELSET=TIE" not in text
    assert "ELSET=B1D3" in text and "WELDNODES" not in text


def test_side_plates_fillers_and_bearing_ends():
    """Tubes of different depth: the filler is meshed with its plate (thicker over the
    smaller tube); finished ends with no gap add the bearing of the tube ends."""
    data = hp.new_connection("x", "splice_hss_side_plates")
    data["tube_b"] = "HSS8X6X1/2"
    data["side"]["faces"] = "z"
    data["side"]["gap"] = "0 in"
    data["finished_ends"] = True
    conn = hp.build(data, SI)
    m = F.build_model(conn, fast=True)
    assert not len(m.plate_b) and ("TBEND", "TAEND") in m.pairs
    z = np.abs(m.nodes[np.unique(m.plate_a) - 1, 2])
    assert z.min() == pytest.approx(conn.tube_b.d / 2, abs=0.01)


def test_side_curve_marks_the_shear_rupture():
    c = F.HSSCurve([(0.0, 0.0), (0.01, 50e6), (0.02, 80e6)], [0.0, 100e3, 200e3], 150e3,
                   100e6, 1e13, 1000.0, True, shear=True)
    assert c.theta_bolt == pytest.approx(0.015)
    assert c.limit == "rotura del primer perno a cortante"


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_side_plates_axial_tension_matches_the_analytic_share(tmp_path):
    """Pure tension on the S-1 template: each tube has 24 connectors (6 bolts on each
    of the four faces), so each one takes N/24 in shear, as in the analytic design."""
    data, conn = conn_of("side_plates")
    data["cases"] = [{"name": "P", "type": "D", "N": "500 kN"}]
    data["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "P", "method": "LRFD",
                                        "factors": {"P": 1.0}}]}
    conn, combo = hp.build(data, SI), hp.combinations(data, SI)[0]
    side = F.solve_combination(conn, combo, tmp_path, fast=True)[0]
    r = side.results
    assert r.converged
    assert np.mean(r.bolt_shear) == pytest.approx(500e3 / 24, rel=0.05)
    assert max(r.bolt_shear) < 1.1 * 500e3 / 24
    ids = {c.id for c in side.checks}
    assert {"hss_splice.fem_bolt_shear", "hss_splice.fem_bolt_tension"} <= ids


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_side_plates_moment_rotation(tmp_path):
    """The S-1 template as a beam (fast mesh): the first bolt reaches F_nv A_b in shear
    before the plastic moment of the tube."""
    data, conn = conn_of("side_plates")
    c = F.moment_rotation(conn, tmp_path, fast=True)
    assert c.converged and c.shear
    assert c.theta_bolt is not None and 0.7 * c.Mp < c.M_u < c.Mp


def test_large_blind_bolt_holes_beside_the_lines_of_the_other_plates():
    """The holes of a blind bolt are large: next to them pass the grid lines of the staggered
    bolts of the other pair of plates, which must not join the patch of the hole."""
    data, _ = conn_of("side_plates")
    data["side"].update(faces="both", bolt_type="blind", blind_name="PC", blind_shear="180 kN",
                        blind_hole="1.3125 in")
    m = F.build_model(hp.build(data, SI), fast=True)
    for cells in (m.tubes, m.plate_a, m.plate_b):
        x = m.nodes[cells - 1]
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (1, 5), (2, 6), (3, 7)):
            assert np.linalg.norm(x[:, a] - x[:, b], axis=1).min() > 1.0
