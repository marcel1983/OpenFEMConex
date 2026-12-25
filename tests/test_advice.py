# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Recommendations for checks that do not pass."""

from dataclasses import replace
from pathlib import Path

import pytest
from openconex.core.loads import Method

from openfemconex import checks as ck
from openfemconex.advice import advise
from openfemconex.extras import load_extended

EXAMPLE = Path(__file__).parents[1] / "examples" / "dg1_2ed_ej_4_7.ocnx"


def _project():
    project, extras = load_extended(EXAMPLE)
    return project, project.base_plate_model(), extras


def test_failing_rod_and_plate_get_a_larger_size():
    project, bp, extras = _project()
    units = project.info.unit_system()
    rod = bp.rod
    tension = ck.anchor_steel_tension(rod.diameter, rod.material.Fu, rod.material.Fy,
                                      4e5, ck.CURRENT)
    plate = ck.plate_bending_tension(1.5e6, 100.0, bp.B, bp.tp, 250.0)
    assert tension.ratio > 1 and plate.ratio > 1
    out = advise(bp, None, [tension, plate], units, ck.CURRENT, extras)
    assert set(out) == {tension.id, plate.id}
    assert "diámetro" in out[tension.id][0]
    assert "espesor de la placa" in out[plate.id][0]


def test_passing_checks_get_no_advice():
    project, bp, extras = _project()
    rod = bp.rod
    ok = ck.anchor_steel_tension(rod.diameter, rod.material.Fu, rod.material.Fy, 1.0,
                                 ck.CURRENT)
    assert advise(bp, None, [ok], project.info.unit_system()) == {}


def test_a_lug_that_fails_in_bearing_is_not_told_to_go_deeper():
    """The lug bears down to two thicknesses (ACI 318-19 §17.11.2.1.1)."""
    project, extras = load_extended(EXAMPLE.with_name("llave_de_cortante.ocnx"))
    bp = project.base_plate_model()
    deep = replace(bp, shear_lug=replace(bp.shear_lug, embedment=2 * bp.shear_lug.embedment))
    bearing = {}
    for name, plate in (("now", bp), ("deep", deep)):
        checks = {r.id: r for r in ck._shear_lug_checks(plate, 0.0, (1e6, 0.0), Method.LRFD, "")}
        bearing[name] = checks["anchor.shear_lug_bearing"]
    lug = bp.shear_lug
    assert bearing["now"].capacity == pytest.approx(
        0.65 * 1.7 * bp.fc * lug.width * 2 * lug.thickness)
    assert bearing["deep"].capacity == pytest.approx(bearing["now"].capacity)
    out = advise(bp, None, [bearing["now"]], project.info.unit_system(), ck.CURRENT, extras)
    assert "dos espesores" in out[bearing["now"].id][0]
