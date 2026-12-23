# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Truss joints with a gusset: project data, size of the gusset, combinations, checks, report
and scene. The limit states themselves are validated in OpenConex
(``tests/truss/test_gusset_joint.py``)."""

import json
import math
from pathlib import Path

import pytest
from openconex.units import UnitSystem

from openfemconex import gusset_joint_advice as ga
from openfemconex import gusset_joint_project as gj
from openfemconex.report import check_title
from openfemconex.units import display_units

UNITS = UnitSystem()
EXAMPLE = Path(__file__).parents[1] / "examples" / "nudos_armadura_cartela.ocnx"
IN = 25.4


def examples() -> list[dict]:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]


def joint(kind: str = "plate_joint_angles", config: str = "k", cases: dict | None = None,
          **blocks) -> dict:
    data = gj.new_connection("", kind, config)
    for key, value in blocks.items():
        data[key] = {**data[key], **value} if isinstance(value, dict) else value
    if cases is not None:
        data["cases"] = [{"name": "D", "type": "D", **cases}]
    return data


def heavy(kind: str, factor: float = 4, config: str = "k", **blocks) -> dict:
    data = joint(kind, config, **blocks)
    for case in data["cases"]:
        for key in ("PL", "PM", "PR"):
            if key in case:
                case[key] = f"{factor * float(case[key].split()[0])} kN"
    return data


def failing(results: gj.JointResults) -> set[str]:
    return {c.id for c in results.all_checks() if c.applicable and c.status.value == "ng"}


def clearance(data: dict) -> dict[str, float]:
    return {c.id: c.capacity for c in gj.layout(gj.build(data, UNITS)) if "clearance" in c.id}


@pytest.mark.parametrize("config", gj.CONFIGURATIONS)
@pytest.mark.parametrize("kind", gj.KINDS)
def test_templates_pass(kind, config):
    data = gj.new_connection("NC-1", kind, config)
    assert gj.kind_of(data) == kind
    results = gj.run(data, UNITS)
    assert results.ok and len(results.combos) == 2
    assert not gj.is_limit(gj.governing(results.all_checks()))


def test_examples_pass_and_cover_the_kinds():
    connections = examples()
    assert {gj.kind_of(d) for d in connections} == set(gj.KINDS)
    assert {gj.configuration(d) for d in connections} == set(gj.CONFIGURATIONS)
    for data in connections:
        assert gj.run(data, UNITS).ok, data["name"]


def test_every_check_has_a_title_and_advice():
    default = "Revise los datos que intervienen en esta verificación."
    for data in [*examples(), *(heavy(kind) for kind in gj.KINDS)]:
        for c in gj.run(data, UNITS).all_checks():
            title = check_title(c)
            assert "gusset_joint" not in title and "check." not in title, c.id
            assert ga.advice_for(c.id) != default, c.id


def test_titles_name_the_member():
    titles = {c.id: check_title(c) for c in gj.run(joint(config="kt"), UNITS).all_checks()}
    assert "diagonal izquierda" in titles["gusset_joint.left.whitmore_yield"].lower()
    assert "montante" in titles["gusset_joint.middle.whitmore_yield"].lower()
    assert titles["gusset_joint.left_middle.gusset_middle"].endswith(
        "entre la diagonal izquierda y el montante")


# -- size of the gusset --------------------------------------------------------------------
@pytest.mark.parametrize("config", gj.CONFIGURATIONS)
@pytest.mark.parametrize("kind", gj.KINDS)
def test_the_program_leaves_the_clearance(kind, config):
    data = joint(kind, config, gusset={"clearance": "1 in"})
    assert min(clearance(data).values()) >= IN - 0.01


def test_a_typed_size_is_kept_and_may_fail():
    data = joint(gusset={"left_edge": "9 in", "right_edge": "11 in"})
    model = gj.build(data, UNITS)
    assert (model.left_edge / IN, model.right_edge / IN) == (pytest.approx(9),
                                                             pytest.approx(11))
    data["left"]["tip"] = data["right"]["tip"] = "3 in"
    model = gj.build(data, UNITS)
    assert model.left.tip / IN == pytest.approx(3)
    assert "gusset_joint.left.clearance" in failing(gj.run(data, UNITS))


def test_sizes_are_round_in_the_units_of_the_project():
    model = gj.build(joint(), display_units("SI"))
    for value in (model.left.tip, model.left_edge, model.right_edge):
        assert value / 5 == pytest.approx(round(value / 5))


def test_the_right_diagonal_repeats_the_left_one():
    data = joint(left={"section": "L5X3X3/8", "offset": "1 in"}, right={"angle": 60.0})
    model = gj.build(data, UNITS)
    assert model.right.angle == 60 and model.left.angle == 45
    assert model.right.section == model.left.section
    assert model.right.offset / IN == pytest.approx(1)


def test_bolted_chord_reaches_past_its_bolts():
    data = joint(chord={"joint": "bolts", "rows": 9})
    model = gj.build(data, UNITS)
    assert model.length / IN > 8 * 3 + 2 * 0.75
    assert not failing(gj.run(data, UNITS))


# -- bad data ------------------------------------------------------------------------------
@pytest.mark.parametrize("change, message", [
    ({"chord": {"section": "W12X50"}}, "perfil no válido para el cordón"),
    ({"chord": {"kind": "hss", "section": "HSS8.625X0.375"}}, "cuadrado o rectangular"),
    ({"left": {"angle": 10.0}}, "entre 15° y 90°"),
    ({"left": {"section": "W8X31"}}, "la diagonal izquierda"),
    ({"left": {"weld": ""}}, "el filete de la barra"),
    ({"left": {"kind": "double_angle", "lines": 3}}, "1 o 2 líneas"),
    ({"chord": {"joint": "bolts", "rows": 1}}, "un solo perno"),
    ({"left": {"connector_spacing": "24 in"}}, "necesita el largo"),
    ({"gusset": {"thickness": ""}}, "el espesor de la cartela"),
    ({"configuration": "x"}, "configuración desconocida")])
def test_bad_data_in_spanish(change, message):
    with pytest.raises(ValueError, match=message):
        gj.build(joint(**change), UNITS)


def test_tight_bolts_and_edges_are_errors():
    data = joint(chord={"joint": "bolts", "pitch": "1 3/4 in"},
                 left={"kind": "double_angle", "pitch": "1 1/2 in", "end": "1/2 in"})
    bad = failing(gj.run(data, UNITS))
    assert {"gusset_joint.left.bolt_min_spacing", "gusset_joint.left.bolt_min_edge",
            "gusset_joint.chord_bolt_min_spacing"} <= bad


# -- forces --------------------------------------------------------------------------------
def test_right_side_of_the_chord_by_equilibrium():
    """+100 kN and -100 kN at 45 degrees: the chord loses 2 · 100 · cos 45 of tension."""
    data = joint(cases={"PL": "100 kN", "PR": "-100 kN", "N0": "50 kN"})
    model = gj.build(data, UNITS)
    c = next(c for c in gj.combinations(data, UNITS) if c.factors == {"D": 1.4})
    f = c.forces(model)
    right = gj.chord_right(model, f)
    assert f.chord.N == pytest.approx(70e3)
    assert right.N == pytest.approx(70e3 + 2 * 140e3 * math.cos(math.radians(45)))
    assert right.V == pytest.approx(0, abs=1e-6)


def test_shear_of_the_chord_by_halves_unless_it_is_given():
    data = joint(config="t", cases={"PM": "-100 kN", "F0": "20 kN"})
    model = gj.build(data, UNITS)
    f = gj.combinations(data, UNITS)[0].forces(model)
    assert f.chord.V == pytest.approx(1.4 * 40e3)
    assert gj.chord_right(model, f).V == pytest.approx(-1.4 * 40e3)
    data["cases"][0]["V0"] = "80 kN"
    f = gj.combinations(data, UNITS)[0].forces(model)
    assert f.chord.V == pytest.approx(1.4 * 80e3)
    assert gj.chord_right(model, f).V == pytest.approx(0, abs=1e-6)


def test_loads_of_a_member_that_is_not_there_are_told():
    data = joint(config="n")
    data["cases"][0]["PL"] = "30 kN"
    model = gj.build(data, UNITS)
    assert gj.ignored_loads(data) == ["P izquierda"]
    assert any("P izquierda" in t for t in gj.warnings(model, data))
    assert all(c.values["PL"] == 0 for c in gj.combinations(data, UNITS))


def test_methods():
    data = joint(combinations={"methods": ["LRFD", "ASD"]})
    results = gj.run(data, UNITS)
    assert {r.combo.method.value for r in results.combos} == {"LRFD", "ASD"} and results.ok


# -- changes that pass ------------------------------------------------------------------------
@pytest.mark.parametrize("kind, factor, config", [("plate_joint_angles", 4, "k"),
                                                  ("plate_joint_tee", 3, "n"),
                                                  ("plate_joint_hss", 2.6, "k")])
def test_alternatives_give_changes(kind, factor, config):
    data = heavy(kind, factor, config)
    assert not gj.run(data, UNITS).ok
    found = gj.alternatives(data, UNITS)
    assert found and all("cumple en todas las combinaciones" in text for text in found)
    assert data == heavy(kind, factor, config)  # the data stay as they were


def test_a_thicker_gusset_is_named_and_does_pass():
    data = joint(gusset={"thickness": "1/4 in"}, cases={"PL": "240 kN", "PR": "-240 kN"})
    assert not gj.run(data, UNITS).ok
    assert any("cartela de 7.938 mm" in text for text in gj.alternatives(data, UNITS))
    data["gusset"]["thickness"] = "5/16 in"
    assert gj.run(data, UNITS).ok


# -- report and scene ----------------------------------------------------------------------
def test_report_says_where_the_partial_plane_comes_from():
    data = examples()[0]
    results = gj.run(data, UNITS)
    page = gj.report_html(data, results, UNITS, {"name": "P"}, figures="img")
    for text in ("NCHRP 12-84", "Rige", "img/gj_geometria.png", "img/gj_cartela.png",
                 "Cordón a la derecha", "Requisitos de instalación"):
        assert text in page
    assert "gusset_joint." not in page


def test_report_of_a_joint_that_fails_brings_the_changes():
    data = heavy("plate_joint_angles", 4)
    page = gj.report_html(data, gj.run(data, UNITS), UNITS, {"name": "P"})
    assert "Cambios con los que cumplen las verificaciones analíticas" in page


def test_report_in_word(tmp_path):
    data = examples()[4]
    path = gj.report_docx(tmp_path / "r.docx", tmp_path, data, gj.run(data, UNITS), UNITS,
                          {"name": "P"})
    assert Path(path).stat().st_size > 10000


@pytest.mark.parametrize("index", range(7))
def test_scene(index):
    pytest.importorskip("pyvista")
    from openfemconex.gusset_joint_scene import parts

    model = gj.build(examples()[index], UNITS)
    items = parts(model)
    names = {p.name for p in items}
    assert {"cordón", "cartela", "barras"} <= names
    assert all(p.mesh.n_points > 0 for p in items)
    plate = next(p.mesh for p in items if p.name == "cartela")
    assert plate.bounds[3] - plate.bounds[2] == pytest.approx(model.thickness)
