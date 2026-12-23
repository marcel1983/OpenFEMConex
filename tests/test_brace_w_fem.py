# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""CalculiX model of the end of a W-shape brace at the base plate (brace_w_fem)."""

import math
import shutil
from pathlib import Path

import numpy as np
import pytest
from openconex.connections.bracing.brace import steel_grade
from openconex.core.loads import Method
from openconex.units import UnitSystem

from openfemconex import brace_w_fem as bw
from openfemconex.ar_curves import ARCurve
from openfemconex.ar_fem import ARFemResult
from openfemconex.extras import load_extended
from openfemconex.i18n import set_language
from openfemconex.report import blocks_to_html, check_title
from openfemconex.study import BRACE_DIR, Settings, Study

EXAMPLES = Path(__file__).parents[1] / "examples"
needs_ccx = pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")


def study(name="placa_base_arriostre_w_scbf") -> Study:
    project, extras = load_extended(EXAMPLES / f"{name}.ocnx")
    return Study(project, Settings(fast=True, threads=2), extras)


@pytest.fixture(params=["placa_base_arriostres_w", "placa_base_arriostre_w_scbf"])
def braces(request):
    s = study(request.param)
    return s, s.w_braces()


def test_mesh_is_fixed_at_the_welded_edges(braces):
    s, items = braces
    assert items
    for brace, ec, welded in items:
        m = bw.build_model(brace, ec, welded, s.project.material_library(), fast=True)
        x = m.nodes[m.fixed - 1]
        low, side = np.abs(x[:, 2]) < 1e-3, np.abs(np.abs(x[:, 0]) - ec) < 1e-3
        assert np.all(low | side) if welded else np.all(low)
        assert low.any() and (side & ~low).any() == welded
        # the clip at the corner is free
        assert np.min(np.abs(x[:, 0]) - ec + x[:, 2]) >= brace.gusset.clip - 1e-3
        kinds = {p.kind for p in m.parts}
        assert {"gusset", "brace"} < kinds and kinds & {"web_part", "claw"}
        assert m.bow[bw.ROLE] == bw.imperfection(brace, ec) >= 2.0


def test_deck_loads_or_moves_the_end_of_the_brace(tmp_path):
    s = study()
    brace, ec, welded = s.w_braces()[0]
    m = bw.build_model(brace, ec, welded, s.project.material_library(), fast=True)
    control = bw.numbering(m).braces[bw.ROLE][2]
    text = bw.write_inp(tmp_path / "a.inp", m, -5e5).read_text()
    assert f"*CLOAD\n{control}, 1, -5.000000e+05" in text
    text = bw.write_inp(tmp_path / "b.inp", m, 0.0, push=16.0).read_text()
    assert "*CLOAD" not in text and f"{control}, 1, 1, 1.600000e+01" in text


def test_capacity_combinations_give_the_brace_its_expected_strength():
    s = study()
    brace, _, _ = s.w_braces()[0]
    library = s.project.material_library()
    strong, steels = bw.expected_brace(brace, library)
    plain = steel_grade(brace.grade, library)
    assert steel_grade(strong.grade, steels).Fy == pytest.approx(1.1 * plain.Fy)
    assert steels.get(brace.grade, plain).Fy == plain.Fy  # the gusset may share the grade


def test_each_combination_gets_its_force_and_a_failure_does_not_pass(monkeypatch, tmp_path):
    s, seen = study(), []

    def fake(brace, ec, welded, P, workdir, **kw):
        seen.append((kw["combo"], P, kw["expected"]))
        assert workdir == tmp_path / BRACE_DIR
        raise RuntimeError("no license to converge")

    monkeypatch.setattr(bw, "solve_brace", fake)
    runs = {c.name: s.brace_runs(c, tmp_path) for c, _ in s.combinations()}
    forces = {name: (P, expected) for name, P, expected in seen}
    assert set(forces) == set(runs)
    pulled = [n for n, (P, e) in forces.items() if e and P > 0]
    assert pulled and all("SCBF" in n for n in pulled)
    assert all(e == ("SCBF" in n) for n, (_, e) in forces.items())
    run = runs[pulled[0]][0]
    check = run.checks[0]
    assert check.status.value == "ng" and check.id == "brace.+x.fem_converged"
    assert check_title(check).startswith("Arriostre +x — FEM")
    html = blocks_to_html(bw.run_blocks([run], UnitSystem()))
    assert "no license to converge" in html


def test_projects_without_w_shapes_have_no_brace_models(tmp_path):
    s = study("placa_base_arriostres")
    combo, _ = s.combinations()[0]
    assert s.w_braces() == [] == s.brace_runs(combo, tmp_path) == s.curve_tasks(tmp_path)


def curve(key="+x.compression") -> ARCurve:
    return ARCurve(key, [(0.0, 0.0), (1.0, 4e5), (3.0, 8e5), (6.0, 6e5)], [0.0, 0.1, 0.4, 0.8],
                   [0.0, 0.2, 0.6, 0.7], 2e6, True, sideways=[0.0, 0.1, 2.0, 9.0])


def test_curves_and_results_in_the_report(tmp_path):
    curves = [curve("+x.tension"), curve()]
    units = UnitSystem()
    figures = bw.render_curves(tmp_path, curves, units, BRACE_DIR)
    assert figures == {"+x": f"{BRACE_DIR}/curva_mas_x.png"}
    assert (tmp_path / "curva_mas_x.png").exists()
    html = blocks_to_html(bw.curve_blocks(curves, units, figures))
    assert "Curva del arriostre +x en compresión" in html and "800 kN" in html
    assert "pandeo de la cartela" in html and "resistencia máxima" in html
    res = ARFemResult(True, 1.0, {}, {}, {}, {"gusset": 0.01}, {bw.ROLE: -1.5}, {bw.ROLE: 2.0},
                      pressure=30.0, seconds=60.0, increments=9)
    run = bw.BraceRun("+x", 5e5, res, None)
    set_language("en")
    try:
        text = blocks_to_html(bw.run_blocks([run], units) + bw.curve_blocks(curves, units))
    finally:
        set_language("es")
    assert "Out-of-plane displacement" in text and "gusset buckling" in text
    assert "Curve of brace +x in tension" in text
    assert "arriostre" not in text and "Cartela" not in text


@pytest.mark.ccx
@needs_ccx
def test_calculix_solves_the_end_of_the_brace(tmp_path):
    s = study("placa_base_arriostres_w")
    brace, ec, welded = s.w_braces()[0]
    options = dict(library=s.project.material_library(), fast=True, threads=2)
    run = bw.solve_brace(brace, ec, welded, 3e5, tmp_path, combo="C", method=Method.LRFD,
                         **options)
    r = run.results
    assert r.converged and r.axial[bw.ROLE] > 0
    ids = {c.id for c in run.checks}
    assert "brace.+x.fem_gusset_strain" in ids and all(i.startswith("brace.+x.fem_") for i in ids)
    assert all(c.status.value == "ok" and math.isfinite(c.ratio) for c in run.checks)
    # the bolts of the gusset carry the whole force
    total = sum(f for g, rows in r.bolts.items() if "gusset" in g for f, _, _ in rows)
    assert total >= 0.98 * 3e5
    before = (tmp_path / run.vtu.name).with_suffix(".frd").stat().st_mtime
    again = bw.solve_brace(brace, ec, welded, 3e5, tmp_path, combo="D", **options)
    assert again.checks[0].combo.startswith("D")
    assert (tmp_path / run.vtu.name).with_suffix(".frd").stat().st_mtime == before
