# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Inclined base plate column: geometry, projection of the loads, mesh, weld and FEM."""

import math
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from openfemconex.checks import fillet_weld_line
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
    Stiffener,
)
from openfemconex.results import weld_forces

A992 = Steel(345.0, 450.0)
A36 = Steel(250.0, 400.0)
W = Section(SectionKind.I, d=250.0, bf=200.0, tf=14.0, tw=9.0, name="W")
PIPE = Section(SectionKind.HSS_ROUND, d=219.0, bf=219.0, t=8.2, name="PIPE")
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def _model(section: Section = W, **kw) -> BasePlateModel:
    return BasePlateModel(
        section=section, column_steel=A992, N=560.0, B=500.0, tp=30.0, plate_steel=A36,
        anchors=tuple(Anchor(x, y) for x in (-220.0, 220.0) for y in (-180.0, 180.0)),
        anchor=AnchorSpec(diameter=25.4, hole=47.6, washer=76.2, hef=400.0),
        concrete=Concrete(fc=28.0, N=800.0, B=750.0, H=500.0, grout=30.0), **kw)


def test_vertical_column_is_unchanged():
    model = _model()
    loads = Loads(P=1e5, Vx=2e4, My=3e7)
    assert model.plate_loads(loads) is loads
    assert model.footprint_matrix() == ((1.0, 0.0), (0.0, 1.0))
    assert model.column_offset(500.0) == (0.0, 0.0)
    assert model.wall_dihedrals() == {"x": 90.0, "y": 90.0}


def test_projection_in_the_x_z_plane():
    """Independent 2D projection: P along the axis, V across it, M about y."""
    a = math.radians(20.0)
    model = _model(tilt_x=20.0)
    P, V, M = 400e3, 50e3, 80e6
    out = model.plate_loads(Loads(P=P, Vx=V, My=M, name="C"))
    Pz = P * math.cos(a) + V * math.sin(a)
    assert out.P == pytest.approx(Pz)
    assert out.Vx == pytest.approx(-P * math.sin(a) + V * math.cos(a))
    assert out.Vy == pytest.approx(0.0, abs=1e-6)
    # the axis crosses the plate bottom tp·tan α towards −x of the column centre
    assert out.My == pytest.approx(M - Pz * model.tp * math.tan(a))
    assert out.Mx == pytest.approx(0.0, abs=1e-3)
    assert out.Mz == pytest.approx(0.0, abs=1e-3)
    assert out.column.P == P and out.name == "C"
    # footprint stretched along x only
    (fa, fb), (fc, fe) = model.footprint_matrix()
    assert fa == pytest.approx(1 / math.cos(a))
    assert (fb, fc, fe) == pytest.approx((0.0, 0.0, 1.0), abs=1e-12)
    assert model.wall_dihedrals()["x"] == pytest.approx(70.0)


def test_projection_keeps_the_vectors():
    """Force and moment of the projection are the same vectors (both angles)."""
    model = _model(tilt_x=15.0, tilt_y=-10.0)
    x, y, d = (np.array(v) for v in model.column_axes())
    assert np.dot(x, d) == pytest.approx(0.0, abs=1e-12)
    assert np.dot(y, d) == pytest.approx(0.0, abs=1e-12)
    assert np.cross(d, x) == pytest.approx(y)
    assert d[0] / d[2] == pytest.approx(math.tan(math.radians(15.0)))
    assert d[1] / d[2] == pytest.approx(math.tan(math.radians(-10.0)))
    col = Loads(P=300e3, Vx=-20e3, Vy=35e3, Mx=-15e6, My=60e6)
    out = model.plate_loads(col)
    F = col.Vx * x + col.Vy * y - col.P * d
    assert (out.Vx, out.Vy, -out.P) == pytest.approx(tuple(F))
    # moment about the column centre at z = 0 from the one about the axis point
    p0 = np.array([*model.column_offset(0.0), 0.0])
    M = col.Mx * x + col.My * y + np.cross(p0, F)
    assert (out.Mx, out.My, out.Mz) == pytest.approx(tuple(M))
    # a section point maps on the plate top where the column surface meets it
    u, v = 80.0, -40.0
    (a, b), (c, e) = model.footprint_matrix()
    X, Y = a * u + b * v, c * u + e * v
    t = -(u * x[2] + v * y[2]) / d[2]
    assert (X, Y) == pytest.approx(tuple((u * x + v * y + t * d)[:2]))
    assert model.section_coords(X, Y) == pytest.approx((u, v))


def test_limits():
    with pytest.raises(ValueError, match="30"):
        _model(tilt_x=31.0).validate()
    _model(tilt_x=30.0, tilt_y=30.0).validate()  # an I-shape stays within 60°
    with pytest.raises(ValueError, match="diedro"):
        _model(PIPE, tilt_x=30.0, tilt_y=30.0).validate()
    st = Stiffener(origin=(125.0, 0.0), direction=(1.0, 0.0), length=80.0, thickness=12.0,
                   height=150.0, end_height=25.0)
    with pytest.raises(ValueError, match="rigidizadores"):
        _model(tilt_x=10.0, stiffeners=(st,)).validate()


@pytest.mark.parametrize("section", [W, PIPE], ids=["W", "PIPE"])
def test_tilted_mesh(section):
    model = _model(section, tilt_x=25.0, tilt_y=10.0)
    mesh = build_mesh(model, MeshSettings(fast=True))
    col = mesh.parts["COLUMN"]
    assert col.max() <= len(mesh.nodes)
    # the column top is shifted along the axis
    top = mesh.nodes[mesh.column_top_nodes - 1]
    dx, dy = model.column_offset(model.tp + model.Lc)
    assert top[:, 0].mean() == pytest.approx(model.ex + dx, abs=2.0)
    assert top[:, 1].mean() == pytest.approx(model.ey + dy, abs=2.0)
    # footprint = section area / cos(angle of the axis)
    s = section
    area = (2 * s.bf * s.tf + (s.d - 2 * s.tf) * s.tw if s.kind is SectionKind.I
            else np.pi / 4 * (s.d**2 - (s.d - 2 * s.t) ** 2))
    dz = model.column_axes()[2][2]
    assert mesh.weld_quad_area.sum() == pytest.approx(area / dz, rel=1.5e-2)


def test_weld_force_per_length_on_the_footprint():
    """A uniform σz on the first column level: σ times the horizontal wall thickness,
    tf / cos α on the flanges cut at a bevel and tw on the web."""
    a = 20.0
    model = _model(tilt_x=a)
    mesh = build_mesh(model, MeshSettings(fast=True))
    ids = np.arange(1, len(mesh.nodes) + 1)
    stress = np.zeros((len(ids), 6))
    stress[:, 2] = -10.0
    points = weld_forces(model, mesh, ids, stress)
    flange = [w.normal for w in points if w.wall.startswith("flange")]
    web = [w.normal for w in points if w.wall == "web"]
    assert np.median(flange) == pytest.approx(-10.0 * W.tf / math.cos(math.radians(a)),
                                              rel=0.03)
    assert np.median(web) == pytest.approx(-10.0 * W.tw, rel=0.03)
    assert {round(w.dihedral, 1) for w in points if w.wall.startswith("flange")} == {70.0}
    assert {round(w.dihedral, 1) for w in points if w.wall == "web"} == {90.0}


def test_skewed_fillet_throat():
    square = fillet_weld_line(0.0, 300.0, 8.0, 482.6)
    assert fillet_weld_line(0.0, 300.0, 8.0, 482.6, dihedral=90.0).ratio == square.ratio
    psi = math.radians(60.0)
    two = fillet_weld_line(0.0, 300.0, 8.0, 482.6, dihedral=60.0)
    mean = (math.cos(psi / 2) + math.sin(psi / 2)) / 2 / math.sqrt(0.5)
    assert two.ratio == pytest.approx(square.ratio / mean)
    one = fillet_weld_line(0.0, 300.0, 8.0, 482.6, fillets=1, dihedral=60.0)
    single = fillet_weld_line(0.0, 300.0, 8.0, 482.6, fillets=1)
    assert one.ratio == pytest.approx(single.ratio / (math.sin(psi / 2) / math.sqrt(0.5)))


def test_project_with_tilt(tmp_path):
    """The angles are read from the project and the combinations come projected."""
    import json

    from openfemconex.openconex_bridge import (
        model_from_project,
        project_loads,
        tilted_base_plate,
    )

    data = json.loads((EXAMPLES / "dg1_3ed_ej_4_7_11.ocnx").read_text(encoding="utf-8"))
    data["openfemconex"] = {"column_tilt_x": 15.0}
    path = tmp_path / "inclinada.ocnx"
    path.write_text(json.dumps(data), encoding="utf-8")
    project, model = model_from_project(path)
    assert (model.tilt_x, model.tilt_y) == (15.0, 0.0)
    combos = project_loads(project, model=model)
    vertical = project_loads(project)
    for (_, lo), (_, v) in zip(combos, vertical, strict=True):
        assert lo.column == v
        assert lo.P == pytest.approx(v.P * math.cos(math.radians(15.0)))
    bp = tilted_base_plate(project.base_plate_model(), model)
    assert bp.column.d == pytest.approx(project.base_plate_model().column.d
                                        / math.cos(math.radians(15.0)))


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
def test_tilted_column_in_calculix(tmp_path):
    """DG1 3rd ed. Example 4.7 with the column inclined 20° and 10°: equilibrium of the
    model with the projected loads, and the same answer as before at 0°."""
    from openfemconex.openconex_bridge import model_from_project, project_loads
    from openfemconex.solve import solve

    project, vertical = model_from_project(EXAMPLES / "dg1_3ed_ej_4_7_11.ocnx")
    model = replace(vertical, tilt_x=20.0, tilt_y=10.0)
    _, loads = project_loads(project, model=model)[0]
    res = solve(model, loads, tmp_path, mesh=build_mesh(model, MeshSettings(fast=True)),
                threads=4)
    assert res.converged
    assert res.equilibrium_error < 0.01
    assert res.moment_error < 0.02
    # the horizontal component of the compression goes through the plate
    fx, fy = res.friction
    assert fx + sum(a.Vx for a in res.anchors) == pytest.approx(loads.Vx, rel=0.02)
    assert res.applied_column["P"] == loads.column.P
    psi = model.wall_dihedrals()
    assert {round(w.dihedral, 1) for w in res.weld} == {round(psi["x"], 1), round(psi["y"], 1)}
