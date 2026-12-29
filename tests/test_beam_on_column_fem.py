# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the beam continuous over a column: mesh, deck, checks and curves."""

import re
import shutil

import numpy as np
import pytest
from openconex.connections.beam_on_column.support import check_beam_on_column
from openconex.units import UnitSystem

from openfemconex import bc_fem as F
from openfemconex import beam_on_column_project as bp
from openfemconex.results import read_dat

SI = UnitSystem()


def conn_of(config, **changes):
    data = bp.new_connection("j", config)
    for key, value in changes.items():
        if isinstance(value, dict):
            data[key].update(value)
        else:
            data[key] = value
    return bp.build(data, SI)


def combo(**values):
    return bp.Combination("C", values=values)


@pytest.mark.parametrize("config", list(bp.CONFIGURATIONS))
def test_every_template_meshes(config):
    conn = conn_of(config)
    m = F.build_model(conn, fast=True)
    assert len(m.bolts) == (4 if conn.bolts is not None else 0)
    assert [w.side for w in m.welds] == (["top"] if conn.bolts else ["top", "plate"])
    assert len(m.stiffeners) == 0 if config == "bolted" else len(m.stiffeners) > 0
    for cells in (m.beam, m.columns, m.plates):
        c = m.nodes[cells - 1]
        assert (np.einsum("ij,ij->i", c[:, 1] - c[:, 0],
                          np.cross(c[:, 3] - c[:, 0], c[:, 4] - c[:, 0])) > 0).all()
    right = conn.beam.end_distance or 1.5 * conn.beam.shape.d
    assert m.beam_x[1] == pytest.approx(right) and m.beam_x[0] <= -1.5 * conn.beam.shape.d + 1


def test_plate_weld_follows_both_flange_edges():
    conn = conn_of("welded")
    weld = F.build_model(conn, fast=True).welds[1]
    assert sum(weld.lengths) == pytest.approx(2 * conn.plate.length, rel=1e-6)
    assert set(weld.faces) == {0, 1}


def test_an_offset_moves_the_column_and_not_the_plate():
    conn = conn_of("bolted", eccentricity="10 mm", plate={"width": "10 in"},
                   column="HSS8X8X3/8")
    m = F.build_model(conn, fast=True)
    real = m.nodes * F.TURN
    y = real[np.unique(m.columns) - 1, 1]
    assert (y.min() + y.max()) / 2 == pytest.approx(10.0)
    assert {round(b.y, 3) for b in m.bolts} == {-conn.bolts.gage / 2, conn.bolts.gage / 2}


def test_beam_ending_before_the_end_of_the_plate():
    conn = conn_of("end", beam_side={"end_distance": "6.6 in"})
    m = F.build_model(conn, fast=True)
    assert m.nodes[np.unique(m.beam) - 1, 0].max() == pytest.approx(6.6 * 25.4)
    assert m.nodes[np.unique(m.plates) - 1, 0].max() == pytest.approx(conn.plate.length / 2)


def total(path, m):
    """(force, moment about the column axis on the bottom face of the beam) of the *CLOAD of
    the last step, in the axes of the connection."""
    text = path.read_text()
    points = {}
    for line in text.split("*NODE, NSET=NALL\n")[1].split("*ELEMENT")[0].splitlines():
        i, *xyz = line.split(",")
        points[int(i)] = np.array([float(v) for v in xyz])
    rots = {int(a) for a in re.findall(r"ROT NODE=(\d+)", text)}
    F_, M_ = np.zeros(3), np.zeros(3)
    for part in text.split("*CLOAD\n")[1:]:
        for line in part.split("*")[0].splitlines():
            i, dof, value = line.split(",")
            v = np.zeros(3)
            v[int(dof) - 1] = float(value)
            if int(i) in rots:
                M_ += v
            else:
                F_ += v
                M_ += np.cross(points[int(i)], v)
    return F_ * F.TURN, M_ * F.TURN


@pytest.mark.parametrize("config", ["bolted", "stiffened", "end"])
def test_the_loads_reach_the_column_as_in_the_analytic_design(config, tmp_path):
    conn = conn_of(config)
    c = combo(V1=80e3, V2=0.0 if config == "end" else 95e3, M1=-70e6,
              M2=0.0 if config == "end" else -95e6, P=30e3, Hx=6e3, Hy=4e3)
    checks = check_beam_on_column(conn, c.forces(), c.method, c.name)
    hold = F.lateral(checks)
    assert hold.held == (config == "bolted")
    m = F._loaded_ends(F.build_model(conn, fast=True), conn, c.values)
    assert len(m.beam_x) == (1 if config == "end" else 2)
    path = F.write_inp(tmp_path / "c.inp", m, conn, c, hold)
    force, moment = total(path, m)
    top = bp.column_forces(conn, c.forces())
    push = 4e3 + hold.bracing
    assert force == pytest.approx([6e3, -push, -top.P], rel=1e-5)
    assert moment[1] == pytest.approx(top.My, rel=1e-5)
    assert abs(moment[0]) == pytest.approx(push * conn.beam.shape.d, rel=1e-5)
    assert path.read_text().count("*STEP") == F.steps_of(c, hold) == (
        2 if config == "bolted" else 1)


@pytest.mark.parametrize("slope", [10.0, -15.0])
@pytest.mark.parametrize("config", ["bolted", "stiffened", "end"])
def test_a_vertical_reaction_goes_down_the_column_of_a_sloped_beam(config, slope, tmp_path):
    conn = conn_of(config, slope=slope, plate={"length": "15 in"},
                   bolts={"spacing": "11.5 in"})
    end = config == "end"
    c = bp.Combination("C", slope=slope, values={
        "V1": 80e3, "V2": 0.0 if end else 95e3, "M1": -70e6, "M2": 0.0 if end else -95e6,
        "P": 30e3, "Hx": 6e3})
    hold = F.lateral(check_beam_on_column(conn, c.forces(), c.method, c.name))
    m = F._loaded_ends(F.build_model(conn, fast=True), conn, c.values)
    force, moment = total(F.write_inp(tmp_path / "c.inp", m, conn, c, hold), m)
    top = bp.column_forces(conn, c.forces())
    assert [force[0], force[2]] == pytest.approx([top.Vx, -top.P], rel=1e-5)
    # at the top of the column, under the plate: the analytic design leaves out H_x t_p
    under = moment[1] + top.Vx * conn.tp
    assert under == pytest.approx(top.My + 6e3 * conn.tp / np.cos(np.radians(slope)), rel=1e-5)
    real = F.turn_of(conn) @ (F.TURN * force)
    vertical = 80e3 + (0 if end else 95e3) + 30e3
    assert [real[0], real[2]] == pytest.approx([6e3, -vertical], rel=1e-5)
    assert (top.N, top.V) == (pytest.approx(vertical), pytest.approx(6e3))


VARIABLE = {
    "tapered": {"kind": "tapered", "bottom_right": 9.0, "top_left": -3.0, "top_right": 3.0},
    "haunched": {"kind": "haunched", "haunch_left": "50 in"},
}


@pytest.mark.parametrize("config", ["bolted", "stiffened", "welded", "end"])
@pytest.mark.parametrize("kind", list(VARIABLE))
def test_mesh_of_a_variable_beam(kind, config):
    conn = conn_of(config, profile=VARIABLE[kind])
    m = F.build_model(conn, fast=True)
    for cells in (m.beam, m.stiffeners, m.plates):
        c = m.nodes[cells - 1]
        assert (np.einsum("ij,ij->i", c[:, 1] - c[:, 0],
                          np.cross(c[:, 3] - c[:, 0], c[:, 4] - c[:, 0])) > 0).all()
    s, p = conn.beam.shape, conn.beam.profile
    real = m.nodes[np.unique(m.beam) - 1] * F.TURN
    # the bottom flange is flat on the plate and then rises; the top one follows its angle
    angles = p.bottom(s)
    for x, angle, top in ((m.beam_x[0], angles[0], p.top_left),
                          (m.beam_x[1], angles[1], p.top_right)):
        z = real[np.abs(real[:, 0] - x) < 1e-6, 2]
        out = max(abs(x) - p.flat / 2, 0.0)
        assert z.min() == pytest.approx(out * np.tan(np.radians(angle)), abs=1e-6)
        assert z.max() == pytest.approx(s.d - abs(x) * np.tan(np.radians(top)))
    if p.haunch is not None:
        assert m.beam_x[0] > -p.haunch.left
        # the flange of the rolled beam stays level
        assert np.isclose(real[:, 2], s.d - p.haunch.beam.d).any()
    # stiffeners at the breaks, besides those over the column
    at = m.nodes[np.unique(m.stiffeners) - 1, 0]
    assert np.isclose(at, -p.flat / 2 - p.stiffeners.thickness / 2).any()


@pytest.mark.parametrize("kind", list(VARIABLE))
def test_loads_of_a_variable_beam_reach_the_column(kind, tmp_path):
    conn = conn_of("stiffened", profile=VARIABLE[kind])
    c = combo(V1=80e3, V2=95e3, M1=-70e6, M2=-95e6, P=30e3, Hx=6e3)
    hold = F.lateral(check_beam_on_column(conn, c.forces(), c.method, c.name))
    m = F.build_model(conn, fast=True)
    force, moment = total(F.write_inp(tmp_path / "c.inp", m, conn, c, hold), m)
    top = bp.column_forces(conn, c.forces())
    assert [force[0], force[2]] == pytest.approx([6e3, -top.P], rel=1e-5)
    assert moment[1] == pytest.approx(top.My, rel=1e-5)


def test_both_welds_of_a_plate_about_as_wide_as_the_flange():
    conn = conn_of("welded", profile={"kind": "tapered", "flange_width": "200 mm"},
                   plate={"width": "8 in"})
    weld = F.build_model(conn, fast=True).welds[1]
    assert sum(weld.lengths) == pytest.approx(2 * conn.plate.length, rel=1e-6)


def test_the_column_of_a_sloped_beam_stays_vertical():
    conn = conn_of("stiffened", slope=12.0, plate={"length": "15 in"},
                   bolts={"spacing": "11.5 in"})
    m = F.build_model(conn, fast=True)
    real = m.nodes @ F.turn_of(conn).T
    c = real[np.unique(m.columns) - 1]
    # the sides of the prism are vertical: its width does not change from the true section
    assert np.ptp(c[:, 0]) == pytest.approx(conn.column.length, rel=1e-6)
    ids = np.unique(m.beam)
    face = real[ids[np.abs(m.nodes[ids - 1, 2]) < 1e-6] - 1]
    assert np.polyfit(face[:, 0], face[:, 2], 1) == pytest.approx(
        [np.tan(np.radians(12.0)), 0.0], abs=1e-6)
    assert {w.dihedral for w in m.welds} == {78.0}


def test_bracing_force_is_that_of_the_analytic_trace():
    conn = conn_of("stiffened")
    c = combo(V1=100e3, V2=100e3, M1=-100e6, M2=-120e6)
    hold = F.lateral(check_beam_on_column(conn, c.forces(), c.method, c.name))
    s = conn.beam.shape
    assert hold.bracing == pytest.approx(0.01 * 200e3 + 0.02 * 120e6 / (s.d - s.tf))


def test_checks_have_their_own_names_and_spanish_titles():
    from openfemconex.report import TITLES

    conn = conn_of("welded")
    m = F.build_model(conn, fast=True)
    res = F.FemResult(False, 0.5, [], [], {"top": (100.0, 10.0), "plate": (5.0, 300.0)},
                      {"beam": 0.01, "column": 0.0, "plate": 0.0, "stiffeners": 0.0})
    checks = F.fem_checks(conn, res, m, combo="C")
    ids = {c.id for c in checks}
    assert {"beam_on_column.fem_plate_weld", "beam_on_column.fem_converged",
            "beam_on_column.fem_stiffener_strain"} <= ids
    assert ids <= set(TITLES)
    assert next(c for c in checks if c.id.endswith("converged")).status.value == "ng"


def test_stiffness_of_the_lateral_curve_is_checked():
    data = bp.new_connection("j", "stiffened")
    results = bp.run(data, SI)
    curve = F.LateralCurve([(0.0, 0.0), (1.0, 14e3), (5.0, 50e3)], [0.0, 1e5, 2e5], 1.5e5,
                           1e-5, True)
    assert curve.K_total == pytest.approx(1 / (1 / 14e3 + 1e-5))
    assert curve.u_bolt == pytest.approx(3.0)
    results.curves["lateral"] = curve
    (check,) = results.curve_checks()
    asked = max(c.demand for r in results.combos for c in r.checks
                if c.id == "beam_on_column.joint_stiffness" and c.applicable)
    assert (check.demand, check.capacity) == (asked, curve.K_total)
    assert results.ok == (check.status.value == "ok") and results.ok
    weak = F.LateralCurve([(0.0, 0.0), (1.0, 100.0)], [0.0, 0.0], 0.0, 1e-5, True)
    results.curves["lateral"] = weak
    assert not results.ok  # the model governs even if the analytic design passes
    braced = bp.run(bp.new_connection("j", "bolted"), SI)
    braced.curves["lateral"] = weak
    assert braced.curve_checks() == [] and braced.ok


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="no ccx")
def test_lightly_loaded_bolts_balance_the_uplift(tmp_path):
    """The contact only pushes: the bolts take at least the uplift, also when it is small."""
    (side,) = F.solve_combination(conn_of("bolted"), combo(V1=-15e3, V2=-15e3), tmp_path,
                                  fast=True)
    assert side.results.converged
    assert sum(side.results.bolt_tension) > 30e3


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="no ccx")
def test_combination_balances_and_the_brace_step_holds_the_flange(tmp_path):
    """The reaction of the column is that of the statics, in both cases across the beam."""
    c = combo(V1=100e3, V2=100e3, M2=-30e6, Hy=3e3)
    for config, held in (("bolted", True), ("stiffened", False)):
        conn = conn_of(config)
        (side,) = F.solve_combination(conn, c, tmp_path / config, fast=True)
        assert side.results.converged and all(x.status.value == "ok" for x in side.checks)
        rf = list(read_dat(tmp_path / config / "C.dat")["forces/COLREF"].values())
        force, moment = rf[0] * F.TURN, rf[1] * F.TURN
        assert force[2] == pytest.approx(200e3, rel=1e-3)
        assert abs(moment[1]) == pytest.approx(30e6, rel=0.02)
        if held:
            assert abs(force[1]) == pytest.approx(3e3, rel=0.2)
        else:
            assert abs(force[1]) > 3e3 + 0.9 * 0.01 * 200e3


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="no ccx")
def test_sloped_beam_balances(tmp_path):
    slope = 10.0
    conn = conn_of("stiffened", slope=slope)
    c = bp.Combination("C", slope=slope, values={"V1": 100e3, "V2": 100e3, "M2": -30e6})
    (side,) = F.solve_combination(conn, c, tmp_path, fast=True)
    assert side.results.converged
    rf = list(read_dat(tmp_path / "C.dat")["forces/COLREF"].values())
    real = F.turn_of(conn) @ rf[0]
    assert real[2] == pytest.approx(200e3, rel=1e-3)
    assert abs(real[0]) < 200
    assert abs(rf[1][1]) == pytest.approx(30e6, rel=0.005)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="no ccx")
def test_haunched_beam_balances(tmp_path):
    conn = conn_of("stiffened", profile=VARIABLE["haunched"])
    (side,) = F.solve_combination(conn, combo(V1=100e3, V2=100e3, M2=-30e6), tmp_path,
                                  fast=True)
    assert side.results.converged and all(x.status.value == "ok" for x in side.checks)
    force, moment = read_dat(tmp_path / "C.dat")["forces/COLREF"].values()
    assert force[2] * F.TURN[2] == pytest.approx(200e3, rel=1e-3)
    assert abs(moment[1]) == pytest.approx(30e6, rel=0.02)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="no ccx")
def test_lateral_curve_is_softer_than_beam_theory(tmp_path):
    conn = conn_of("stiffened")
    curve = F.lateral_curve(conn, tmp_path, fast=True)
    st, s = conn.stiffeners, conn.beam.shape
    inertia = st.pairs * st.thickness * (2 * st.width + s.tw) ** 3 / 12
    theory = 3 * 200e3 * inertia / s.d ** 3
    assert 0.05 * theory < curve.K_joint < theory
    assert curve.converged and len(curve.points) > 10
    forces = [f for _, f in curve.points]
    assert forces == sorted(forces)
