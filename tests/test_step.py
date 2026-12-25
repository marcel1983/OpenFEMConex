# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The STEP files of the connections."""

import json
import math
from pathlib import Path

import numpy as np
import pytest

from openfemconex import step
from openfemconex.drawing.export import detail_of, indexes
from openfemconex.drawing.solids import Body, bodies, shank

EXAMPLES = Path(__file__).parents[1] / "examples"


def load(name: str) -> dict:
    return json.loads((EXAMPLES / f"{name}.ocnx").read_text(encoding="utf-8"))


def prism(name, x, y, z) -> Body:
    """A box between two corners."""
    p = np.array([[a, b, c] for c in z for b in y for a in x], dtype=float)
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return Body(name, p, [np.array(f) for f in faces])


@pytest.mark.parametrize("name", sorted(p.stem for p in EXAMPLES.glob("*.ocnx")))
def test_every_example(name, tmp_path):
    """``write`` reads each file again: same pieces, names and volumes."""
    data = load(name)
    out = step.export(data, indexes(data), tmp_path)
    assert not out.failed
    assert len(out.files) == len(indexes(data)) == len(list(tmp_path.iterdir()))
    for index in out.files:
        # none goes without its description
        assert not any(s.name in ("Perno", "Pieza") or "soldadura" in s.name
                       for s in step.solids_of(data, index).solids)


def test_plate_with_holes_and_slot(tmp_path):
    plate = prism("placa", (0, 200), (0, 100), (0, 10))
    holes = [step.Hole(np.array([50.0, 50, -20]), np.array([50.0, 50, 30]), 20),
             step.Hole(np.array([150.0, 50, -20]), np.array([150.0, 50, 30]), 20, 40,
                       np.array([1.0, 0, 0])),
             step.Hole(np.array([500.0, 50, -20]), np.array([500.0, 50, 30]), 20)]
    file = tmp_path / "a.step"
    out = step.write(step.Model("A/1", [step.Solid("Placa Ø «ñ» l'x", [plate], holes)]), file)
    circle = math.pi * 100
    assert out == {"Placa Ø «ñ» l'x": pytest.approx(10 * (20000 - 2 * circle - 20 * 20))}
    text = file.read_text(encoding="ascii")
    assert "Open CASCADE STEP translator" not in text.split("DATA;")[1]
    assert "PRODUCT('Placa \\X2\\00D8\\X0\\ \\X2\\00AB00F100BB\\X0\\ l''x'" in text
    assert "MILLI" in text


def test_pieces_with_numbers_and_what_is_embedded(tmp_path):
    rod = prism("a", (40, 60), (40, 60), (0, 80))
    model = step.Model("C", [
        step.Solid("Concreto", [prism("c", (0, 100), (0, 100), (0, 50))], around=True),
        step.Solid("Ancla", [rod]),
        # two parts that share a face are one piece
        step.Solid("Ancla", [prism("b", (200, 220), (0, 20), (0, 10)),
                             prism("b", (200, 220), (0, 20), (10, 30))])])
    file = tmp_path / "c.step"
    out = step.write(model, file)
    assert out == {"Ancla (1)": pytest.approx(32000), "Ancla (2)": pytest.approx(12000),
                   "Concreto": pytest.approx(500000 - 400 * 50)}
    assert [n for n, _ in step.read(file)] == ["C/Ancla (1)", "C/Ancla (2)", "C/Concreto"]


def test_shear_tab_against_hand_volume(tmp_path):
    data = load("corte_simple")
    model = step.solids_of(data, 0)
    out = step.write(model, tmp_path / "x.step")
    detail = detail_of(data, 0)
    bolts = detail.bolts[0]
    plate = next(b for b in bodies(detail.parts) if "P1" in next(
        s.name for s in model.solids if any(b.name == c.name for c in s.bodies)))
    lx, ly, lz = np.ptp(plate.points, axis=0)
    t = min(lx, ly, lz)
    n = sum(1 for k in out if k.startswith("Pernos"))
    hole = math.pi / 4 * bolts.hole**2
    if bolts.slot > bolts.hole and (not bolts.slotted or plate.name in bolts.slotted):
        hole += (bolts.slot - bolts.hole) * bolts.hole
    assert n == 4
    assert out["P1 Placa de corte"] == pytest.approx(lx * ly * lz - n * hole * t, rel=1e-4)


def test_free_joint_shapes_are_one_piece():
    model = step.solids_of(load("nudo_libre"), 0)
    names = [s.name for s in model.solids]
    assert "diagonal W8X21" in names
    assert sum(n.startswith("pernos") for n in names) == 3
    assert any(s.holes for s in model.solids)


def test_a_file_that_comes_back_different_is_not_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(step, "_read", lambda gmsh, path: [])
    data = load("corte_simple")
    out = step.export(data, [0], tmp_path)
    assert list(out.failed) == [0]
    assert not out.files
    assert not list(tmp_path.iterdir())


def test_same_name_and_stop(tmp_path):
    data = load("columna_sobre_viga")
    items = data["openfemconex"]["connections"]
    items[2]["name"] = items[5]["name"] = "Igual"
    out = step.export(data, [2, 5], tmp_path)
    assert [p.name for p in out.files.values()] == ["Igual.step", "Igual_2.step"]
    assert not step.export(data, [2], tmp_path / "b", lambda done, name: False).files


def test_bolt_cut_at_a_slope_is_a_bolt():
    turn = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    ring = np.c_[10 * np.cos(turn), 10 * np.sin(turn), np.zeros(16)]
    top = ring + np.c_[np.zeros((16, 2)), 60 + 0.15 * ring[:, 0]]
    body = Body("p", np.vstack([ring, top]), [
        np.arange(16)[::-1], np.arange(16, 32),
        *(np.array([i, (i + 1) % 16, 16 + (i + 1) % 16, 16 + i]) for i in range(16))])
    found = shank(body)
    assert found.diameter == pytest.approx(20)
    assert abs(found.axis[2]) == pytest.approx(1)
