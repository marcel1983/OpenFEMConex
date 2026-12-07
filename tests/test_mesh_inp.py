# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
from pathlib import Path

import numpy as np
import pytest

from openfemconex.inp import anchor_stiffness, write_inp
from openfemconex.mesh import build_mesh
from openfemconex.model import (
    Anchor,
    AnchorSpec,
    BasePlateModel,
    Concrete,
    Loads,
    MeshSettings,
    Section,
    SectionKind,
    Steel,
)

A992 = Steel(345.0, 450.0)
A36 = Steel(250.0, 400.0)


def _model(section: Section) -> BasePlateModel:
    return BasePlateModel(
        section=section, column_steel=A992, N=500.0, B=450.0, tp=30.0, plate_steel=A36,
        anchors=tuple(Anchor(x, y) for x in (-190.0, 190.0) for y in (-150.0, 150.0)),
        anchor=AnchorSpec(diameter=25.4, hole=47.6, washer=76.2, hef=400.0),
        concrete=Concrete(fc=28.0, N=700.0, B=650.0, H=500.0, grout=30.0))


SECTIONS = {
    "W": Section(SectionKind.I, d=250.0, bf=200.0, tf=14.0, tw=9.0, name="W"),
    "HSS": Section(SectionKind.HSS_RECT, d=250.0, bf=150.0, t=9.5, name="HSS"),
    "PIPE": Section(SectionKind.HSS_ROUND, d=219.0, bf=219.0, t=8.2, name="PIPE"),
}


def _hex_volumes(nodes: np.ndarray, conn: np.ndarray) -> np.ndarray:
    p = nodes[conn - 1]
    # volume from the three mean edge vectors (exact for prisms extruded along z)
    a = (p[:, [1, 2, 5, 6]] - p[:, [0, 3, 4, 7]]).mean(axis=1)
    b = (p[:, [3, 2, 7, 6]] - p[:, [0, 1, 4, 5]]).mean(axis=1)
    c = (p[:, 4:] - p[:, :4]).mean(axis=1)
    return np.einsum("ij,ij->i", np.cross(a, b), c)


@pytest.mark.parametrize("name", SECTIONS)
def test_mesh_is_valid_and_conforming(name):
    model = _model(SECTIONS[name])
    mesh = build_mesh(model, MeshSettings(size_fine=10.0))
    for part, conn in mesh.parts.items():
        assert conn.min() >= 1 and conn.max() <= len(mesh.nodes)
        assert (_hex_volumes(mesh.nodes, conn) > 0).all(), part
    # the plate bottom covers the plate minus the holes
    holes = len(model.anchors) * np.pi * model.anchor.hole**2 / 4
    assert mesh.plate_bottom_area.sum() == pytest.approx(model.N * model.B - holes, rel=5e-3)
    # column and plate share the footprint nodes
    assert set(mesh.footprint_nodes) <= set(mesh.parts["PLATE"].ravel())
    assert set(mesh.footprint_nodes) <= set(mesh.parts["COLUMN"].ravel())
    # column volume matches the section area
    s = model.section
    area = {"W": 2 * s.bf * s.tf + (s.d - 2 * s.tf) * s.tw,
            "HSS": s.d * s.bf - (s.d - 2 * s.t) * (s.bf - 2 * s.t),
            "PIPE": np.pi / 4 * (s.d**2 - (s.d - 2 * s.t) ** 2)}[name]
    volume = _hex_volumes(mesh.nodes, mesh.parts["COLUMN"]).sum()
    assert volume == pytest.approx(area * model.Lc, rel=1e-2)
    for w in mesh.washer_weights:
        assert w.sum() == pytest.approx(1.0)
    assert np.allclose(mesh.nodes[mesh.column_top_nodes - 1, 2], model.tp + model.Lc)


def test_inp_has_the_expected_cards(tmp_path: Path):
    model = _model(SECTIONS["W"])
    mesh = build_mesh(model, MeshSettings(size_fine=12.0))
    loads = Loads(P=500e3, Vx=40e3, My=80e6, name="C1")
    num = write_inp(tmp_path / "c1.inp", model, mesh, loads)
    text = (tmp_path / "c1.inp").read_text()
    for card in ("*ELEMENT, TYPE=C3D8I, ELSET=PLATE", "*PLASTIC", "*CONTACT PAIR",
                 "*FRICTION", "*EQUATION", "*SPRING, ELSET=RODAX, NONLINEAR", "*RIGID BODY",
                 "*STATIC", "*CONTACT FILE"):
        assert card in text
    h = model.tp + model.Lc
    assert f"{num.load_ref}, 3, {-loads.P:.8e}" in text
    # the moment at the column top is reduced by the shear lever arm
    assert f"{num.load_rot}, 2, {loads.My - loads.Vx * h:.8e}" in text
    assert len(num.anchor_ref) == 4


def test_anchor_stiffness():
    model = _model(SECTIONS["W"])
    ks = anchor_stiffness(model)
    area = np.pi * 25.4**2 / 4
    assert ks.axial == pytest.approx(200000.0 * area / (400.0 + 30.0 + 30.0))
    assert ks.compression < 0.01 * ks.axial


def test_washer_outside_plate_is_rejected():
    model = _model(SECTIONS["W"])
    bad = BasePlateModel(**{**model.__dict__, "anchors": (Anchor(240.0, 0.0),)})
    with pytest.raises(ValueError, match="washer"):
        build_mesh(bad)


def test_stopped_run_is_not_reused(tmp_path, monkeypatch):
    """A run stopped after its first increments leaves .frd/.dat/.sta files: with
    ``reuse`` the same deck must be solved again instead of read as the solution."""
    from openfemconex import solve as solve_mod

    model = _model(SECTIONS["W"])
    loads = Loads(P=500e3, Vx=40e3, My=80e6, name="C1")
    settings = MeshSettings(fast=True)
    inp = solve_mod.solve(model, loads, tmp_path, settings=settings, only_write=True)
    for ext in (".frd", ".dat", ".sta"):  # what a stopped ccx leaves behind
        inp.with_suffix(ext).write_text("partial\n")

    class Ran(Exception):
        pass

    def fake_ccx(*args, **kwargs):
        raise Ran

    monkeypatch.setattr(solve_mod, "run_ccx", fake_ccx)
    with pytest.raises(Ran):
        solve_mod.solve(model, loads, tmp_path, settings=settings, reuse=True)


def _fake_run(seen, converged=True, code=0, log_text="Job finished\n"):
    from openfemconex import runner

    def fake(path, ccx, env, steps, timeout, cancel):
        seen.append((ccx, path.read_text(), env))
        log = path.with_suffix(".log")
        log.write_text(log_text)
        run = runner.CcxRun(inp=path, converged=converged, step=1, step_time=1.0,
                            increments=1, iterations=1, seconds=1.0, log=log)
        return run, code

    return fake


def test_solver_asked_through_the_environment(tmp_path, monkeypatch):
    from openfemconex import runner

    inp = tmp_path / "a.inp"
    text = "*NODE\n1,0,0,0\n*STEP\n*STATIC\n1.,1.\n*END STEP\n*STEP\n*STATIC, SOLVER=SPOOLES\n"
    inp.write_text(text)
    seen = []
    monkeypatch.setattr(runner, "find_ccx", lambda executable=None: "ccx")
    monkeypatch.setattr(runner, "_run", _fake_run(seen))
    monkeypatch.setenv("OPENFEMCONEX_SOLVER", "pastix")
    assert runner.run_ccx(inp, solver="spooles").converged
    assert "*STATIC, SOLVER=PASTIX\n" in seen[0][1]
    assert "*STATIC, SOLVER=SPOOLES\n" in seen[0][1]  # an explicit one stays
    assert inp.read_text() == text  # put back for the reuse of the solution
    monkeypatch.delenv("OPENFEMCONEX_SOLVER")
    runner.run_ccx(inp, solver="spooles")
    assert seen[1][1] == text


def test_pastix_solver_and_fallback(tmp_path, monkeypatch):
    from openfemconex import runner

    inp = tmp_path / "a.inp"
    text = "*NODE\n1,0,0,0\n*STEP\n*STATIC\n1.,1.\n*END STEP\n"
    inp.write_text(text)
    monkeypatch.setattr(runner, "find_ccx", lambda executable=None: "ccx")
    # no ccx with PaStiX: SPOOLES, with a note
    monkeypatch.setattr(runner, "find_ccx_pastix", lambda: None)
    seen = []
    monkeypatch.setattr(runner, "_run", _fake_run(seen))
    run = runner.run_ccx(inp, solver="pastix")
    assert run.solver == "spooles" and "no está instalado" in run.note
    assert seen[0][0] == "ccx"
    # PaStiX available: its ccx, SOLVER=PASTIX, a single-threaded BLAS
    monkeypatch.setattr(runner, "find_ccx_pastix", lambda: "ccx-pastix")
    seen.clear()
    run = runner.run_ccx(inp, solver="pastix", threads=4)
    assert run.solver == "pastix" and not run.note
    assert seen[0][0] == "ccx-pastix" and "*STATIC, SOLVER=PASTIX\n" in seen[0][1]
    assert seen[0][2]["OMP_NUM_THREADS"] == "4" and seen[0][2]["OPENBLAS_NUM_THREADS"] == "1"
    assert inp.read_text() == text
    # an explicit executable is used as it is
    seen.clear()
    assert runner.run_ccx(inp, solver="pastix", executable="mine").solver == "spooles"
    assert seen[0][0] == "ccx"
    # PaStiX killed (out of memory): repeated with SPOOLES, the listener hears of it
    calls, notes = [], []

    def dies_then_works(path, ccx, env, steps, timeout, cancel):
        if ccx == "ccx-pastix":
            return _fake_run(calls, converged=False, code=-9, log_text="iteration 3\n")(
                path, ccx, env, steps, timeout, cancel)
        return _fake_run(calls)(path, ccx, env, steps, timeout, cancel)

    monkeypatch.setattr(runner, "_run", dies_then_works)
    runner.add_note_listener(lambda p, n: notes.append(n))
    try:
        run = runner.run_ccx(inp, solver="pastix")
    finally:
        runner._listeners.clear()
    assert [c[0] for c in calls] == ["ccx-pastix", "ccx"]
    assert run.solver == "spooles" and "PaStiX falló" in run.note and notes == [run.note]
    assert inp.with_suffix(".pastix.log").exists()
    # the model itself does not converge (ccx *ERROR): no second run
    calls.clear()
    monkeypatch.setattr(runner, "_run", _fake_run(
        calls, converged=False, code=201, log_text="*ERROR: too many cutbacks\n"))
    run = runner.run_ccx(inp, solver="pastix")
    assert len(calls) == 1 and run.solver == "pastix" and not run.converged


def test_set_solver():
    from openfemconex import runner

    runner.set_solver("pastix")
    assert runner.solver() == "pastix"
    runner.set_solver("spooles")
    with pytest.raises(ValueError):
        runner.set_solver("mkl")
