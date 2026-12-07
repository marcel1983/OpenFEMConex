# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Bolted splice of single and double angles: project data, the OpenConex engine, report
and scene."""

import copy
import json
from pathlib import Path

import pytest
from openconex.connections.splice.angle import AngleSpliceKind

from openfemconex import angle_splice_project as asp
from openfemconex.angle_splice_advice import installation_notes, limitations, recommendations
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
EXAMPLE = Path(__file__).parents[1] / "examples" / "empalmes_angulares.ocnx"


def config(name: str) -> dict:
    data = asp.new_connection("x", asp.KIND_2L if name in asp.DOUBLE else asp.KIND_L)
    data["configuration"] = name
    return data


def test_the_template_is_the_validation_case():
    """2L6×6×3/8 chord, 2L-1, 28 bolts of 5/8 in, N = 421 kN: the bolt group of the
    vertical leg is at 0.635 (0.631 in the independent FEM memoria), 34.9 kN per bolt."""
    data = asp.new_connection()
    conn = asp.build(data, SI)
    assert conn.kind is AngleSpliceKind.DOUBLE_PLATES
    assert asp.bolt_count(conn) == 28
    res = asp.run(data, SI)
    assert res.ok
    bolts = {c.id: c for c in res.combos[0].checks if "_bolts_" in c.id}
    assert bolts["angle_splice.v_bolts_a"].ratio == pytest.approx(0.635, abs=0.005)
    assert res.detailing and all(c.combo == DETAIL_COMBO for c in res.detailing)


def test_every_configuration_builds_and_runs():
    for name in asp.CONFIGURATIONS:
        res = asp.run(config(name), SI)
        assert res.combos and res.combos[0].checks, name
        assert asp.summary(config(name)).startswith("2L" if name in asp.DOUBLE else "L")


def test_one_leg_plate_carries_flexure():
    res = asp.run(config("one_leg"), SI)
    ids = {c.id for c in res.all_checks() if c.applicable}
    assert "angle_splice.h_element_interaction" in ids
    assert not any(i.startswith("angle_splice.v_") for i in ids)
    assert any("excéntrica" in a for _, (a,) in recommendations(res.all_checks()))


def test_central_plate_without_horizontal_plates():
    data = config("double_central")
    data["h_plates"] = False
    conn = asp.build(data, SI)
    assert conn.h is None and conn.central("v")
    assert asp.bolt_count(conn) == 2 * 3


def test_member_b_of_other_thickness_and_bad_data():
    data = config("nested")
    data["angle_b"] = "L4X4X1/2"
    conn = asp.build(data, SI)
    assert conn.nested_filler == pytest.approx(0.125 * 25.4, abs=0.2)
    bad = copy.deepcopy(data)
    bad["angle_b"] = "L5X5X1/2"
    with pytest.raises(ValueError, match="mismas alas"):
        asp.build(bad, SI)
    bad = copy.deepcopy(data)
    bad["angle_a"] = "W10X49"
    with pytest.raises(ValueError):
        asp.build(bad, SI)
    bad = copy.deepcopy(data)
    bad["configuration"] = "welded"
    with pytest.raises(ValueError, match="configuración"):
        asp.build(bad, SI)


def test_unequal_angle_long_leg():
    data = config("both_legs")
    data["angle_a"] = "L6X4X3/8"
    assert asp.build(data, SI).member_a.leg_v == pytest.approx(152.4, abs=0.5)
    data["long_leg"] = "h"
    assert asp.build(data, SI).member_a.leg_h == pytest.approx(152.4, abs=0.5)


def test_loads_in_both_methods():
    data = asp.new_connection()
    data["cases"] = [{"name": "D", "type": "D", "N": "100 kN", "Mz": "2 kN*m"},
                     {"name": "L", "type": "L", "N": "150 kN"}]
    data["combinations"] = {"methods": ["LRFD", "ASD"]}
    combos = asp.combinations(data, SI)
    assert {c.method.value for c in combos} == {"LRFD", "ASD"}
    res = asp.run(data, SI)
    assert len(res.combos) == len(combos)


def test_slip_critical_adds_the_slip_check():
    data = asp.new_connection()
    data["bolts"]["slip_critical"] = True
    ids = {c.id for c in asp.run(data, SI).all_checks()}
    assert "angle_splice.v_slip_a" in ids


def test_bad_spacing_is_a_layout_error():
    data = asp.new_connection()
    data["v"]["spacing"] = "30 mm"
    res = asp.run(data, SI)
    bad = [c for c in res.detailing if c.status.value == "ng"]
    assert any(c.id == "angle_splice.v_min_spacing" for c in bad)
    assert not res.ok


def test_summary_report_and_docx(tmp_path):
    data = asp.new_connection("EA-1")
    res = asp.run(data, SI)
    assert asp.summary(data) == "2L6X6X3/8, 2L-1 cubreplacas por angular, pernos de 5/8 in"
    html = asp.report_html(data, res, SI, {"name": "P"}, figures="esquemas")
    for text in ("Reporte de verificación", "Requisitos de instalación",
                 "Alcance y limitaciones", "esquemas/angulares_configuraciones.png",
                 "Disposición de pernos", "28 en total", "Fuerza axial de cada ala"):
        assert text in html, text
    out = asp.report_docx(tmp_path / "r.docx", tmp_path, data, res, SI, {})
    assert Path(out).exists()


def test_advice_texts():
    conn = asp.build(config("double_nested"), SI)
    notes = installation_notes({}, conn)
    assert any("anidado" in n for n in notes) and any("espaldas" in n for n in notes)
    assert len(limitations({}, conn)) >= 4


def test_example_file_is_valid():
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    conns = data["openfemconex"]["connections"]
    assert [c["type"] for c in conns] == [asp.TYPE] * 3
    assert [asp.kind_of(c) for c in conns] == [asp.KIND_2L, asp.KIND_L, asp.KIND_2L]
    for c in conns:
        assert asp.run(c, SI).ok, c["name"]


def test_copy_is_independent():
    a, b = asp.new_connection("A"), asp.new_connection("B")
    a["v"]["rows"] = 5
    assert b["v"]["rows"] == 3 and asp.TEMPLATE["v"]["rows"] == 3


def test_scene_parts():
    pytest.importorskip("pyvista")
    from openfemconex import angle_scene

    for name, bolts in (("double_plates", 28), ("double_central", 22), ("one_leg", 6),
                        ("nested", 12)):
        conn = asp.build(config(name), SI)
        parts = angle_scene.parts(conn)
        assert len(angle_scene.bolt_points(conn)) == bolts == asp.bolt_count(conn)
        names = {p.name for p in parts}
        assert {"tramo A", "tramo B", "pernos"} <= names
    conn = asp.build(config("double_central"), SI)
    assert "placa central" in {p.name for p in angle_scene.parts(conn)}
