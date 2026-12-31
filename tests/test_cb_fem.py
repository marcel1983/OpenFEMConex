# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the column supported on a beam."""

import shutil

import numpy as np
import pytest

from openfemconex import cb_fem as F
from openfemconex import column_on_beam_project as cp
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
CONFIGS = ("bolted", "stiffened", "welded", "through")


def conn_of(config: str, cases: list | None = None):
    data = cp.new_connection("x", f"column_on_beam_{config}")
    if cases is not None:
        data["cases"] = cases
        data["combinations"] = {"methods": ["LRFD"]}
    return data, cp.build(data, SI)


UPLIFT = [{"name": "W", "type": "W", "N": "150 kN", "My": "30 kN·m", "Vy": "10 kN"}]


@pytest.mark.parametrize("config", CONFIGS)
def test_every_template_meshes(config):
    data, conn = conn_of(config)
    m = F.build_model(conn)
    plated = config != "welded"
    sides = ["top", "bottom"] if config == "through" else ["top"]
    assert [w.side for w in m.welds] == sides
    per_plate = conn.bolts.rows * conn.bolts.columns if plated else 0
    assert len(m.bolts) == per_plate * len(sides)
    assert all(len(b.plate) and len(b.flange) for b in m.bolts)
    assert bool(m.contact) == plated and len(m.surfaces) == 2 * len(sides) * plated
    col = conn.column
    for w in m.welds:
        assert len(w.faces) == len(w.stations) == len(w.lengths) == len(w.position)
        # the whole outline is welded: all around a W, the outside of an HSS
        outline = (2 * (col.length + col.width) if not col.is_w else
                   2 * col.width + 2 * (col.width - col.shape.tw) + 4 * col.shape.tf
                   + 2 * (col.length - 2 * col.shape.tf))
        assert sum(w.lengths) == pytest.approx(outline, rel=0.01)
        assert all(w.stations)
    assert (len(m.stiffeners) > 0) == cp.stiffened(data)
    # every hexahedron has a positive volume
    for cells in (m.beam, m.columns, m.plates, m.stiffeners):
        if len(cells):
            c = m.nodes[cells[:, :8] - 1]
            vol = np.einsum("ij,ij->i", c[:, 1] - c[:, 0],
                            np.cross(c[:, 3] - c[:, 0], c[:, 4] - c[:, 0]))
            assert (vol > 0).all()


def test_the_column_keeps_its_faces_next_to_the_stiffeners():
    """A stiffener edge less than 0.05 h from a column face must not move the face."""
    _, conn = conn_of("stiffened")
    m = F.build_model(conn)
    x = m.nodes[m.columns - 1][:, :, 0]
    assert x.min() == pytest.approx(-conn.column.length / 2)
    assert x.max() == pytest.approx(conn.column.length / 2)


def round_conn(config: str = "bolted", column: str = "HSS8.625X0.375", **changes):
    data = cp.new_connection("x", f"column_on_beam_{config}")
    data.update(column=column, combinations={"methods": ["LRFD"]}, **changes)
    return data, cp.build(data, SI)


def _guides_follow_their_faces(m) -> None:
    for guide, face in m.guides:
        assert sum(w for _, w in face) == pytest.approx(1.0)
        at = sum(w * m.nodes[n - 1] for n, w in face)
        assert at == pytest.approx(m.nodes[guide - 1], abs=0.02)


@pytest.mark.parametrize("config", ("bolted", "stiffened", "through"))
def test_round_column_meshes(config):
    _, conn = round_conn(config)
    m = F.build_model(conn, fast=True)
    R, t = conn.column.shape.d / 2, conn.column.shape.t
    e = conn.eccentricity
    nodes = m.nodes[np.unique(m.columns) - 1]
    radii = np.hypot(nodes[:, 0], nodes[:, 1] - e)
    assert set(np.round(radii, 2)) <= {round(R, 2), round(R - t, 2)} | {
        round(R + s, 2) for s in (-0.01, 0.01)} | {round(R - t + s, 2) for s in (-0.01, 0.01)}
    _guides_follow_their_faces(m)
    tied = {b for w in m.welds for _, b in w.pairs}
    assert tied == {g for g, _ in m.guides}
    for w in m.welds:
        assert w.round and all(len(s) == 2 for s in w.stations)
        assert sum(w.lengths) == pytest.approx(2 * np.pi * R, rel=0.005)
        # the column and guide nodes of a pair coincide
        for a, b in w.pairs:
            assert m.nodes[a - 1] == pytest.approx(m.nodes[b - 1], abs=1e-3)
    c = m.nodes[m.columns - 1]
    vol = np.einsum("ij,ij->i", c[:, 1] - c[:, 0],
                    np.cross(c[:, 3] - c[:, 0], c[:, 4] - c[:, 0]))
    assert (vol > 0).all()


def test_inclined_round_column_keeps_its_section():
    """The mesh stands on the ellipse of the cut and its section across the axis is the
    circle of the tube."""
    from openfemconex.model import column_axes

    data = cp.new_connection("x", "column_on_beam_bolted")
    data.update(column="HSS8.625X0.375", tilt_x=20.0, tilt_y=10.0)
    data["plate"]["length"] = "18 in"
    conn = cp.build(data, SI)
    m = F.build_model(conn, fast=True)
    nodes = m.nodes[np.unique(m.columns) - 1]
    z0 = nodes[:, 2].min()
    _, _, axis = column_axes(20.0, 10.0)
    rel = nodes - (0.0, conn.eccentricity, z0)
    distance = np.linalg.norm(np.cross(rel, axis), axis=1)
    R, t = conn.column.shape.d / 2, conn.column.shape.t
    assert distance.max() == pytest.approx(R, abs=0.02)
    assert distance.min() == pytest.approx(R - t, abs=0.02)
    foot = nodes[nodes[:, 2] < z0 + 1e-3]
    assert np.abs(foot[:, 0]).max() > 1.05 * R
    _guides_follow_their_faces(m)


def test_round_column_wider_than_the_flange_is_an_error():
    _, conn = round_conn("welded", "HSS10.000X0.375")
    assert conn.column.length > conn.beam.shape.bf
    with pytest.raises(ValueError, match="se sale de la placa o del ala"):
        F.build_model(conn, fast=True)


def test_ring_fit_keeps_the_linear_distribution_and_drops_a_local_peak():
    theta = 2 * np.pi * np.arange(32) / 32
    q = np.column_stack([100 + 50 * np.cos(theta) - 20 * np.sin(theta),
                         np.zeros(32), 30 * np.cos(2 * theta)])
    w = np.full(32, 20.0)
    assert F._fit_ring(theta, q, w) == pytest.approx(q, abs=1e-9)
    spike = q.copy()
    spike[0, 0] += 100
    fit = F._fit_ring(theta, spike, w)[:, 0]
    assert 150 < fit.max() < 200 and fit.sum() == pytest.approx(spike[:, 0].sum())


def test_bending_of_a_round_column():
    from openconex.core.shapes import aisc_shapes

    _, conn = round_conn()
    p = aisc_shapes().get("HSS8.625X0.375").properties
    for axis in ("x", "y"):
        Mp, EI = F._bending(conn, axis)
        assert Mp / conn.column.Fy == pytest.approx(p["Zx"], rel=0.01)
        assert EI / F.E_STEEL == pytest.approx(p["Ix"], rel=0.01)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
@pytest.mark.parametrize("config, column", (("bolted", "HSS8.625X0.375"),
                                            ("welded", "HSS6.625X0.375"),
                                            ("hss", "HSS5.000X0.250")))
def test_round_column_solves(tmp_path, config, column):
    from openfemconex.results import read_dat

    case = {"name": "D", "type": "D", "N": "60 kN", "My": "6 kN·m", "Vy": "5 kN"}
    data, conn = round_conn(config, column, cases=[case])
    combo = max((c for c in cp.combinations(data, SI) if c.any_load()),
                key=lambda c: c.values["N"])
    side = F.solve_combination(conn, combo, tmp_path, threads=2, fast=True)[0]
    r, m = side.results, side.model
    assert r.converged
    dat = read_dat(side.vtu.with_suffix(".dat"))
    w = m.welds[0]
    forces = F.weld_stations(dat["displacements/WELDNODES"], m, w)
    v = combo.values
    # the .dat has 7 digits: 1e-7 mm in a tie of 1.6e8 N/mm are 16 N, in each of 32 ties
    assert sum(forces) == pytest.approx([0.0, v["Vy"], v["N"]], rel=0.01, abs=250)
    # the moment of the stations about the y axis is that of the load
    x = m.nodes[[w.pairs[s[1]][0] - 1 for s in w.stations], 0]
    assert abs(sum(f[2] * xi for f, xi in zip(forces, x))) == pytest.approx(v["My"], rel=0.06)
    analytic = {c.id: c for c in cp.check(conn, combo)}
    fem = {c.id: c for c in side.checks}
    # linear distribution of the elastic method, plus the concentration over the web of
    # the beam (1.92 in A-1; 1.90 with a square HSS8X8X3/8 and the same load)
    q = np.hypot(*r.weld["top"])
    assert 0.9 < q / analytic["column_on_beam.column_weld"].demand < 2.2
    if config == "bolted":
        a = analytic["column_on_beam.bolt_tension"].demand
        assert 0.9 * a < max(r.bolt_tension) < 1.6 * a
    assert {"column_on_beam.fem_column_weld", "column_on_beam.fem_column_strain"} <= set(fem)


def test_end_loads_give_the_plate_forces():
    forces = (100e3, 20e3, -5e3, 7e6, 30e6, 2e6)
    H = 400.0
    for sgn in (1.0, -1.0):
        out = F.end_loads(forces, sgn, sgn * H)
        Fv = np.array([out[("ref", k)] for k in (1, 2, 3)])
        Me = np.array([out[("rot", k)] for k in (1, 2, 3)])
        assert Fv == pytest.approx([20e3, -5e3, sgn * 100e3])
        # moment at the plate = moment at the end + (end - plate) x F
        Mp = Me + np.cross([0.0, 0.0, sgn * H], Fv)
        assert Mp == pytest.approx([sgn * 7e6, sgn * 30e6, 2e6])


def test_inp_has_contact_bolts_and_loads(tmp_path):
    data, conn = conn_of("bolted", UPLIFT)
    combo = [c for c in cp.combinations(data, SI) if c.any_load()][0]
    m = F.build_model(conn, fast=True)
    text = F.write_inp(tmp_path / "a.inp", m, F.fem_loads(combo)).read_text()
    assert "*CONTACT PAIR, INTERACTION=STEEL, TYPE=NODE TO SURFACE\nPLTOP, FLTOP" in text
    assert text.count("*RIGID BODY") == 3  # the ends: the bolts follow the steel
    assert text.count("*EQUATION") >= 2 * len(m.bolts)
    assert "*CLOAD" in text and "ELSET=TIE3" in text
    curve = F.write_inp(tmp_path / "c.inp", m, F.FemLoads("c"), rotation=(2, 0.05))
    assert "*CLOAD" not in curve.read_text()


def test_bending_of_the_column():
    from openconex.core.shapes import aisc_shapes

    _, conn = conn_of("bolted")
    fy = conn.column.Fy
    p = aisc_shapes().get("W10X49").properties
    Mp, EI = F._bending(conn, "y")
    # W10X49 strong axis from its rectangles: within the fillets of Z_x and I_x
    assert Mp / fy == pytest.approx(p["Zx"], rel=0.06)
    assert EI / F.E_STEEL == pytest.approx(p["Ix"], rel=0.06)
    Mp, EI = F._bending(conn, "x")
    assert Mp / fy == pytest.approx(p["Zy"], rel=0.06)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_bolted_template_solves(tmp_path):
    data, conn = conn_of("bolted", UPLIFT)
    combo = max((c for c in cp.combinations(data, SI) if c.any_load()),
                key=lambda c: c.values["N"])
    sides = F.solve_combination(conn, combo, tmp_path, threads=2)
    r = sides[0].results
    assert r.converged
    # the bolts on the tension side of M_y (-x) carry the load, with prying
    m = sides[0].model
    worst = max(range(len(m.bolts)), key=lambda k: r.bolt_tension[k])
    assert m.bolts[worst].x < 0
    analytic = {c.id: c for c in cp.check(conn, combo)}
    a = analytic["column_on_beam.bolt_tension"].demand
    assert 0.9 * a < max(r.bolt_tension) < 1.6 * a
    # the weld carries the whole load
    from openfemconex.results import read_dat

    dat = read_dat(sides[0].vtu.with_suffix(".dat"))
    total = sum(F.weld_stations(dat["displacements/WELDNODES"], m, m.welds[0]))
    assert total[2] == pytest.approx(combo.values["N"], rel=0.01)
    ids = {c.id for c in sides[0].checks}
    assert {"column_on_beam.fem_bolt_tension", "column_on_beam.fem_column_weld",
            "column_on_beam.fem_beam_strain"} <= ids
    # the FEM checks enter the verdict of the combination
    res = cp.ComboResult(combo, cp.check(conn, combo), sides)
    assert any(c.id.startswith("column_on_beam.fem_") for c in res.all_checks)
    html = cp.report_html(data, cp.ColumnOnBeamResults([res]), SI, {})
    assert "Modelo CalculiX" in html and "Verificaciones con demandas del FEM" in html


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_lightly_loaded_bolts_balance_the_uplift(tmp_path):
    """The contact only pushes: the bolts take at least the uplift, also when it is small."""
    data, conn = conn_of("bolted", [{"name": "W", "type": "W", "N": "15 kN", "My": "3 kN·m"}])
    combo = max(cp.combinations(data, SI), key=lambda c: c.values["N"])
    r = F.solve_combination(conn, combo, tmp_path, fast=True)[0].results
    assert r.converged
    assert sum(r.bolt_tension) > combo.values["N"]


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_moment_rotation_curve(tmp_path):
    data, conn = conn_of("bolted")
    curve = F.moment_rotation(conn, tmp_path, axis="y", threads=2, fast=True)
    assert len(curve.points) > 5
    moments = [m for _, m in curve.points]
    assert moments[1] > 0 and curve.M_max < curve.Mp
    assert curve.theta_bolt is not None and 0 < curve.M_u <= curve.M_max
    assert 0 < curve.K_i
    path = F.curve_figure(curve, tmp_path / "c.png", SI)
    assert path.exists()
    html = cp.report_html(data, cp.ColumnOnBeamResults([], [], [curve]), SI, {})
    assert "Curva momento-giro (M_y)" in html


def test_inclined_column_is_sheared_along_its_axis():
    import math

    data, _ = conn_of("bolted")
    data.update(tilt_x=20.0, tilt_y=10.0)
    data["plate"]["length"] = "18 in"
    conn = cp.build(data, SI)
    m = F.build_model(conn)
    assert m.lean == pytest.approx((math.tan(math.radians(20)), math.tan(math.radians(10))))
    nodes = m.nodes[np.unique(m.columns) - 1]
    z0 = nodes[:, 2].min()
    top = nodes[nodes[:, 2] > z0 + 1]
    # every column node lies on the footprint moved along the axis
    dx = top[:, 0] - m.lean[0] * (top[:, 2] - z0)
    assert dx.min() >= -conn.column.length / 2 - 1e-6
    assert dx.max() <= conn.column.length / 2 + 1e-6
    assert m.welds[0].dihedral < 90 and m.welds[0].size == conn.weld_size


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_inclined_column_solves_with_the_projected_load(tmp_path):
    data, _ = conn_of("bolted", [{"name": "D", "type": "D", "N": "-300 kN"}])
    data["tilt_x"] = 20.0
    data["plate"]["length"] = "18 in"
    conn = cp.build(data, SI)
    combo = cp.combinations(data, SI)[0]
    sides = F.solve_combination(conn, combo, tmp_path, threads=2)
    r, m = sides[0].results, sides[0].model
    assert r.converged
    from openfemconex.results import read_dat

    dat = read_dat(sides[0].vtu.with_suffix(".dat"))
    total = sum(F.weld_stations(dat["displacements/WELDNODES"], m, m.welds[0]))
    f = cp.beam_axes(conn, combo.forces())
    assert total == pytest.approx([f.Vx, f.Vy, f.N], rel=0.01, abs=50)
    analytic = {c.id: c for c in cp.check(conn, combo)}
    a = analytic["column_on_beam.bolt_shear"].demand
    assert 0.8 * a < max(r.bolt_shear) < 1.4 * a


@pytest.mark.parametrize("plate", (False, True))
def test_hss_beam_meshes(plate):
    data = cp.new_connection("x", "column_on_beam_hss")
    data["hss_plate"] = plate
    m = F.build_model(cp.build(data, SI), fast=True)
    assert [w.side for w in m.welds] == (["top", "plate"] if plate else ["top"])
    assert not m.bolts and len(m.stiffeners) == 0
    # only the cap plate bears on the tube
    assert bool(m.contact) == plate


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
@pytest.mark.parametrize("plate", (False, True))
def test_hss_beam_solves(tmp_path, plate):
    data = cp.new_connection("x", "column_on_beam_hss")
    data["hss_plate"] = plate
    conn = cp.build(data, SI)
    combo = max((c for c in cp.combinations(data, SI) if c.any_load()),
                key=lambda c: -c.values["N"])
    sides = F.solve_combination(conn, combo, tmp_path, threads=2, fast=True)
    assert sides[0].results.converged
    ids = {c.id for c in sides[0].checks}
    assert "column_on_beam.fem_column_weld" in ids
    assert ("column_on_beam.fem_plate_weld" in ids) == plate


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_round_column_of_the_example_passes(tmp_path):
    """CV-8 of the example: 1 in bolts and a 7/16 in fillet pass both ways (with 3/4 in
    bolts the FEM tension, prying included, is 1.22 of the strength)."""
    import json
    from pathlib import Path

    path = Path(__file__).parents[1] / "examples" / "columna_sobre_viga.ocnx"
    project = json.loads(path.read_text(encoding="utf-8"))
    data = next(c for c in project["openfemconex"]["connections"] if c["name"] == "CV-8")
    conn = cp.build(data, SI)
    assert conn.column.is_round
    combo = max(cp.combinations(data, SI), key=lambda c: c.values["N"])
    side = F.solve_combination(conn, combo, tmp_path, threads=2)[0]
    assert side.results.converged
    result = cp.ComboResult(combo, cp.check(conn, combo), [side])
    assert all(c.ratio <= 1.0 for c in result.all_checks if c.applicable)
    assert max(c.ratio for c in side.checks) > 0.8
