# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Seismic design of the braces at the column base (openfemconex.brace_seismic)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest
from openconex.core.loads import LoadCombination, Method
from openconex.core.materials import STEELS
from openconex.core.shapes import aisc_shapes

from openfemconex.brace import Brace, Gusset, column_edge, section_of
from openfemconex.brace_seismic import (
    BraceSeismic,
    _restrained_s,
    alpha_s,
    capacity,
    capacity_combinations,
    expected_ratios,
)
from openfemconex.checks import _seismic_concrete, anchor_pullout
from openfemconex.extras import load_extended
from openfemconex.openconex_bridge import model_of, project_loads
from openfemconex.report import check_title

ROOT = Path(__file__).resolve().parents[1] / "examples"
EXAMPLE = ROOT / "placa_base_arriostres_scbf.ocnx"
BASE = ROOT / "placa_base_arriostres.ocnx"
COLUMN = aisc_shapes().get("W12X96").to_ishape()
HSS_C = STEELS["ASTM A500 Gr. C (rectangular)"]


def hss_brace(**kw) -> Brace:
    g = kw.pop("gusset", Gusset(thickness=19.0, length=320.0, height=350.0, weld_plate=14.0,
                                weld_column=14.0))
    return Brace(kw.pop("face", "+x"), 45.0, section_of("HSS6X6X3/8", "hss"), g,
                 kw.pop("tip", 420.0), weld_length=250.0, length=kw.pop("length", 5000.0),
                 forces=kw.pop("forces", {"D": -20e3, "E": 400e3}), **kw)


def combo(factors, *, seismic=True, overstrength=False, method=Method.LRFD, source="x"):
    return LoadCombination(name="C", method=method, factors=factors, seismic=seismic,
                           overstrength=overstrength, source=source)


def test_expected_ratios_of_table_a3_2():
    assert expected_ratios("ASTM A500 Gr. C (rectangular)", "hss") == (1.3, 1.2)
    assert expected_ratios("ASTM A500 Gr. B (round)", "hss") == (1.4, 1.3)
    assert expected_ratios("ASTM A36", "shape") == (1.5, 1.2)
    assert expected_ratios("ASTM A36", "plate") == (1.3, 1.2)
    assert expected_ratios("ASTM A572 Gr. 50", "plate") == (1.1, 1.2)
    assert expected_ratios("ASTM A1085", "hss") == (1.25, 1.15)
    assert alpha_s(Method.LRFD) == 1.0 and alpha_s(Method.ASD) == 1.5


def test_expected_strengths_by_hand():
    b = hss_brace()
    cap = capacity(b, "SCBF", HSS_C)
    sec = b.section
    Fye = 1.3 * HSS_C.Fy
    assert cap.tension == pytest.approx(Fye * sec.area)
    slender = 5000.0 / sec.r
    Fe = math.pi**2 * HSS_C.E / slender**2
    Fne = 0.658 ** (Fye / Fe) * Fye
    assert cap.Fne == pytest.approx(Fne)
    assert cap.compression == pytest.approx(min(Fye * sec.area, Fne * sec.area / 0.877))
    assert cap.post_buckling == pytest.approx(0.3 * cap.compression)
    ocbf = capacity(b, "OCBF", HSS_C)
    assert ocbf.compression == pytest.approx(Fne * sec.area)
    # no length: the yield strength governs in compression
    short = capacity(hss_brace(length=0.0), "SCBF", HSS_C)
    assert short.compression == pytest.approx(short.tension)


def test_double_angle_radius_uses_the_gusset_gap():
    sec = section_of("L4X4X1/2", "double_angle")
    p = aisc_shapes().get("L4X4X1/2").properties
    a1 = p["A"]
    normal = 2 * (p["Iy"] + a1 * (p["x"] + 8.0) ** 2)
    expected = math.sqrt(min(normal, 2 * p["Ix"]) / (2 * a1))
    assert sec.radius(16.0) == pytest.approx(expected)
    assert section_of("L4X4X1/2", "angle").radius() == pytest.approx(p["rz"])


def test_scbf_combinations_replace_the_overstrength_ones():
    plain = combo({"D": 1.2, "E": 1.0})
    over = combo({"D": 1.2, "E": 2.0}, overstrength=True).model_copy(update={"name": "O"})
    gravity = combo({"D": 1.4}, seismic=False).model_copy(update={"name": "G"})
    out = capacity_combinations([gravity, plain, over], "SCBF")
    assert [c.name for c in out] == ["G", "C", "O SCBF-a", "O SCBF-b"]
    assert out[2].source.endswith("AISC 341-22 F2.3(a)")
    # without overstrength combinations the seismic ones are replaced
    out = capacity_combinations([gravity, plain], "SCBF")
    assert [c.name for c in out] == ["G", "C SCBF-a", "C SCBF-b"]
    assert capacity_combinations([gravity, plain], "OCBF") == [gravity, plain]


def test_scbf_brace_forces_follow_the_sign_of_the_earthquake():
    s = BraceSeismic("SCBF", frozenset({"E"}), STEELS)
    pull, push = hss_brace(), hss_brace(face="-x", forces={"D": -20e3, "E": -300e3})
    a, b = capacity_combinations([combo({"D": 1.2, "E": 1.0})], "SCBF")
    cap = s.capacity(pull)
    assert s.axial(pull, a) == pytest.approx(cap.tension)
    assert s.axial(push, a) == pytest.approx(-cap.compression)
    assert s.axial(push, b) == pytest.approx(-0.3 * cap.compression)
    assert s.axial(pull, b) == pytest.approx(cap.tension)
    asd = capacity_combinations([combo({"D": 1.0, "E": 0.7}, method=Method.ASD)], "SCBF")[0]
    assert s.axial(pull, asd) == pytest.approx(cap.tension / 1.5)
    # combinations that are not capacity design keep the forces of the analysis
    gravity = combo({"D": 1.4}, seismic=False)
    assert s.axial(pull, gravity) == pytest.approx(-28e3)


def test_ocbf_caps_the_overstrength_force():
    s = BraceSeismic("OCBF", frozenset({"E"}), STEELS)
    b = hss_brace(forces={"D": 0.0, "E": 900e3})
    cap = s.capacity(b)
    over = combo({"E": 2.0}, overstrength=True)
    assert s.axial(b, over) == pytest.approx(min(1800e3, cap.tension))
    assert s.axial(b, combo({"E": -3.0}, overstrength=True)) == pytest.approx(-cap.compression)
    small = hss_brace(forces={"E": 100e3})
    assert s.axial(small, over) == pytest.approx(200e3)
    assert s.axial(b, combo({"E": 1.0})) == pytest.approx(900e3)  # not Ω0: unchanged


def test_scbf_checks_in_capacity_combinations():
    s = BraceSeismic("SCBF", frozenset({"E"}), STEELS)
    b = hss_brace()
    a = capacity_combinations([combo({"D": 1.2, "E": 1.0})], "SCBF")[0]
    checks = {r.id.split(".", 2)[-1]: r for r in s.checks(b, a, COLUMN, STEELS)}
    assert "member_yield" not in checks and "member_rupture" not in checks
    assert not checks["seismic_force"].applicable
    for key in ("slenderness", "net_area", "hinge_clearance", "weld_plate_ductility",
                "weld_column_ductility"):
        assert key in checks
        assert not check_title(checks[key]).startswith("check.")
    # slotted HSS: the net area is less than the gross area
    assert checks["net_area"].status.value == "ng"
    # 2t clearance: from the restraint line to the brace end
    ec, _, welded = column_edge(COLUMN, "+x", b.gusset)
    assert checks["hinge_clearance"].capacity == pytest.approx(
        b.tip - _restrained_s(b, ec, welded))
    assert checks["hinge_clearance"].demand == pytest.approx(2 * b.gusset.thickness)
    # F2.6c.4: 0.6 Ry Fy tp, Ry = 1.1 for an A572 Gr. 50 plate
    weld = checks["weld_plate_ductility"]
    assert weld.demand == pytest.approx(0.6 * 1.1 * STEELS["ASTM A572 Gr. 50"].Fy * 19.0)
    assert weld.capacity == pytest.approx(0.75 * 2 * 0.6 * 482.6 * 14.0 / math.sqrt(2), rel=1e-3)


def test_restraint_line_of_a_gusset_on_the_plate_only():
    b = hss_brace(gusset=Gusset(thickness=19.0, length=320.0, height=350.0, to_column=False,
                                gap=10.0))
    ec, _, welded = column_edge(COLUMN, "+x", b.gusset)
    assert not welded
    s = _restrained_s(b, ec, welded)
    assert 0 < s < b.tip


def test_seismic_concrete_factor():
    r = anchor_pullout(1000.0, 28.0, 50e3)
    s = _seismic_concrete(r)
    assert s.capacity == pytest.approx(0.75 * r.capacity)
    assert "17.10.5.4" in s.clause


def test_scbf_example(tmp_path):
    project, extras = load_extended(EXAMPLE)
    s = extras.brace_seismic
    assert s.system == "SCBF" and s.quakes == {"E"}
    loads = project_loads(project, extras)
    names = [c.name for c, _ in loads]
    assert any(n.endswith("SCBF-a") for n in names)
    assert any(n.endswith("SCBF-b") for n in names)
    caps = [s.capacity(b) for b in extras.braces]
    for c, ld in loads:
        if c.name.endswith("SCBF-a"):
            for f, cap in zip(ld.gusset_forces, caps):
                assert f == pytest.approx(cap.tension) or f == pytest.approx(-cap.compression)
    # the base plate receives the capacity forces of the braces
    from openfemconex.brace import braces_of_model

    model = model_of(project, extras=extras)
    a = next(c for c, _ in loads if c.name.endswith("SCBF-a"))
    checks = braces_of_model(extras.braces, a, project.base_plate_model().column, model,
                             project.material_library(), s)
    bad = {r.id.split(".", 2)[-1] for r in checks if r.status.value == "ng"}
    assert bad <= {"net_area"}


def test_ocbf_needs_overstrength_combinations(tmp_path):
    data = json.loads(BASE.read_text(encoding="utf-8"))
    data["openfemconex"]["brace_system"] = "OCBF"
    data["combinations"] = {"methods": ["LRFD"], "include_code": True, "SDS": 1.0}
    path = tmp_path / "ocbf.ocnx"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="Ω0"):
        load_extended(path)
    data["combinations"]["omega0"] = 2.0
    path.write_text(json.dumps(data), encoding="utf-8")
    _, extras = load_extended(path)
    assert extras.brace_seismic.system == "OCBF"


def test_unknown_system_is_rejected(tmp_path):
    data = json.loads(BASE.read_text(encoding="utf-8"))
    data["openfemconex"]["brace_system"] = "EBF"
    path = tmp_path / "x.ocnx"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="desconocido"):
        load_extended(path)
