# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""HSS truss joints: project data, combinations, checks, report and scene. The limit states
themselves are validated in OpenConex (``tests/truss/test_hss_joint.py``)."""

import json
import math
from pathlib import Path

import pytest
from openconex.units import UnitSystem

from openfemconex import hss_joint_advice as ha
from openfemconex import hss_joint_project as hj
from openfemconex.report import check_title

UNITS = UnitSystem()
EXAMPLE = Path(__file__).parents[1] / "examples" / "nudos_armadura_hss.ocnx"
IN = 25.4
ROUND = {"section": "HSS4.000X0.250", "weld": "develop", "size": "1/2 in"}


def examples() -> list[dict]:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]


def joint(kind: str = "tube_joint_k_gap", cases: dict | None = None, **blocks) -> dict:
    data = hj.new_connection("", kind)
    for key, value in blocks.items():
        data[key] = {**data[key], **value} if isinstance(value, dict) else value
    if cases is not None:
        data["cases"] = [{"name": "D", "type": "D", **cases}]
    return data


def heavy(kind: str, factor: float = 4) -> dict:
    data = joint(kind)
    for case in data["cases"]:
        for key in ("N1", "N2"):
            if key in case:
                case[key] = f"{factor * float(case[key].split()[0])} kN"
    return data


def failing(results: hj.JointResults) -> set[str]:
    return {c.id for c in results.all_checks() if c.applicable and c.status.value == "ng"}


@pytest.mark.parametrize("kind", hj.KINDS)
def test_templates_pass(kind):
    data = hj.new_connection("NA-1", kind)
    assert hj.kind_of(data) == kind
    results = hj.run(data, UNITS)
    assert results.ok and len(results.combos) == 2
    assert not hj.is_limit(hj.governing(results.all_checks()))


def test_examples_pass():
    connections = examples()
    assert {hj.kind_of(d) for d in connections} == set(hj.KINDS)
    for data in connections:
        assert hj.run(data, UNITS).ok, data["name"]


def test_every_check_has_a_title_and_advice():
    default = "Revise los datos que intervienen en esta verificación."
    for data in [*examples(), *map(heavy, hj.KINDS)]:
        for c in hj.run(data, UNITS).all_checks():
            title = check_title(c)
            assert "hss_joint" not in title and "check." not in title, c.id
            assert ha.advice_for(c.id) != default, c.id
            if c.id[-1] in "12" and not c.id.endswith("12"):
                assert f"diagonal {c.id[-1]}" in title


def test_titles_name_the_branch_and_the_type():
    titles = {c.id: check_title(c) for c in hj.run(examples()[5], UNITS).all_checks()}
    assert titles["hss_joint.chord_plastification.k1"].endswith(" · diagonal 1 como K")
    assert titles["hss_joint.chord_plastification.x1"].endswith(" · diagonal 1 como X")
    assert titles["hss_joint.weld.2"].endswith(" · diagonal 2")
    assert titles["hss_joint.chord_section.left"].endswith(" · a la izquierda")


def test_gap_and_eccentricity_are_two_ways_of_the_same_joint():
    """HSS8X8 with two HSS5X5 at 45 degrees: e = (5·√2 + g)/2 - 4."""
    by_gap = hj.build(joint(noding={"gap": "2 in"}), UNITS)
    e = (5 * math.sqrt(2) + 2) / 2 - 4
    assert by_gap.eccentricity / IN == pytest.approx(e)
    by_e = hj.build(joint(noding={"by": "eccentricity", "eccentricity": f"{e} in"}), UNITS)
    assert by_e.gap / IN == pytest.approx(2.0)


def test_overlap_is_measured_on_the_overlapping_branch():
    data = joint("tube_joint_k_overlap", branch_2={"section": "HSS4X4X1/4", "same": False},
                 noding={"overlap": 40.0, "overlapping": "2"})
    model = hj.build(data, UNITS)
    assert model.overlap == pytest.approx(40.0)
    assert model.gap / IN == pytest.approx(-0.4 * 4 * math.sqrt(2))


@pytest.mark.parametrize("kind, e, message", [
    ("tube_joint_k_gap", "-3 in", "se traslapan"), ("tube_joint_k_overlap", "2 in",
                                                    "no se traslapan")])
def test_eccentricity_that_changes_the_type_is_refused(kind, e, message):
    data = joint(kind, noding={"by": "eccentricity", "eccentricity": e})
    with pytest.raises(ValueError, match=message):
        hj.build(data, UNITS)


@pytest.mark.parametrize("change, message", [
    ({"chord": {"section": "HSS8.625X0.375"}}, "redondo"),
    ({"chord": {"section": "HSS4X4X1/4"}}, "más ancha"),
    ({"branch_1": {"section": "HSS4.000X0.250"}}, "desarrolla la pared"),
    ({"branch_1": {"angle": 10.0}}, "entre 15° y 90°"),
    ({"branch_1": {"size": ""}}, "falta el filete"),
    ({"branch_1": {"section": "W8X31"}}, "tubo HSS"),
    ({"noding": {"gap": ""}}, "falta la separación")])
def test_bad_data_in_spanish(change, message):
    with pytest.raises(ValueError, match=message):
        hj.build(joint(**change), UNITS)


def test_turned_tube_changes_the_side_in_the_plane():
    data = joint(chord={"section": "HSS10X8X3/8"})
    assert hj.build(data, UNITS).H / IN == pytest.approx(10)
    data["chord"]["turned"] = True
    model = hj.build(data, UNITS)
    assert (model.H / IN, model.B / IN) == (pytest.approx(8), pytest.approx(10))


def test_right_side_of_the_chord_by_equilibrium():
    """-100 kN and +100 kN at 45 degrees: the chord gains 2 · 100 · cos 45 of compression."""
    data = joint(cases={"N1": "-100 kN", "N2": "100 kN", "N0": "-50 kN"})
    model = hj.build(data, UNITS)
    c = next(c for c in hj.combinations(data, UNITS) if c.factors == {"D": 1.4})
    f = c.forces(model)
    assert f.left.N == pytest.approx(-70e3)
    assert f.right.N == pytest.approx(-70e3 - 2 * 140e3 * math.cos(math.radians(45)))
    assert f.left.V == pytest.approx(0, abs=1e-6) and f.right.V == pytest.approx(0, abs=1e-6)


def test_shear_of_the_chord_by_halves_unless_it_is_given():
    data = joint("tube_joint_ty", {"N1": "-100 kN"}, branch_1={"angle": 90.0})
    model = hj.build(data, UNITS)
    f = hj.combinations(data, UNITS)[0].forces(model)
    assert f.left.V == pytest.approx(70e3) and f.right.V == pytest.approx(-70e3)
    data["cases"][0]["V0"] = "100 kN"
    f = hj.combinations(data, UNITS)[0].forces(model)
    assert f.left.V == pytest.approx(140e3) and f.right.V == pytest.approx(0, abs=1e-6)


def test_a_purlin_turns_part_of_the_k_into_an_x():
    data = joint(cases={"N1": "-100 kN", "N2": "70 kN"})
    model = hj.build(data, UNITS)

    def share() -> dict[str, float]:
        return hj.shares(model, hj.combinations(data, UNITS)[0].forces(model))[0]

    assert share() == pytest.approx({"k": 0.7, "y": 0.3, "x": 0.0})
    data["cases"][0]["F0"] = f"{-30 * math.sin(math.radians(45))} kN"
    assert share() == pytest.approx({"k": 0.7, "y": 0.0, "x": 0.3}, abs=1e-6)


def test_columns_that_do_not_apply_are_ignored():
    data = joint(cases={"N1": "-10 kN", "N2": "10 kN", "Mi1": "50 kN·m"})
    assert "Mi1" not in hj.used_keys(data)
    assert hj.combinations(data, UNITS)[0].values["Mi1"] == 0
    assert hj.ignored_loads(data) == ["M1 plano"]
    assert "M1 plano" in hj.warnings(hj.build(data, UNITS), data)[0]
    assert "M1 plano" in hj.report_html(data, hj.run(data, UNITS), UNITS, {})
    data["cases"][0]["Mi1"] = "0 kN·m"
    assert hj.ignored_loads(data) == []
    round_branch = joint("tube_joint_ty", branch_1=ROUND)
    assert not hj.moments_allowed(round_branch)
    round_branch["chord"]["section"] = "HSS8.625X0.375"
    assert hj.moments_allowed(round_branch)


def test_outside_the_limits_the_joint_fails():
    data = joint("tube_joint_ty", {"N1": "1 kN"}, chord={"section": "HSS12X12X1/2"},
                 branch_1={"section": "HSS2X2X1/4", "size": "3/16 in"})
    results = hj.run(data, UNITS)
    assert not results.ok
    assert failing(results) == {"hss_joint.limit_width_ratio"}
    assert hj.governing(results.all_checks()).id == "hss_joint.limit_width_ratio"


def test_each_limit_appears_once_with_its_worst_combination():
    results = hj.run(examples()[0], UNITS)
    ids = [c.id for c in results.limits]
    assert len(ids) == len(set(ids)) and len(results.combos) > 2
    for c in results.limits:
        assert c.ratio == max(x.ratio for x in results.all_checks() if x.id == c.id)


def test_alternatives_pass():
    data = heavy("tube_joint_ty", 3)
    assert not hj.run(data, UNITS).ok
    found = hj.alternatives(data, UNITS)
    assert any("cordón HSS8X8X" in t for t in found)
    label = next(t for t in found if "cordón" in t).split("cordón ")[1].split()[0]
    data["chord"]["section"] = label
    assert hj.run(data, UNITS).ok


def test_warnings():
    assert hj.warnings(hj.build(joint(), UNITS)) == []
    flat = hj.build(joint(branch_1={"angle": 25.0}), UNITS)
    assert "25°" in hj.warnings(flat)[0]
    apart = hj.build(joint(noding={"gap": "8 in"}), UNITS)
    assert any("dos nudos Y" in t for t in hj.warnings(apart))


def test_eccentricity_moment_is_not_counted_twice():
    data = joint(noding={"gap": "4 in"})

    def ratio() -> float:
        return max(c.ratio for c in hj.run(data, UNITS).all_checks()
                   if c.id == "hss_joint.chord_section.left")

    apart = ratio()
    data["noding"]["included"] = True
    assert ratio() < apart


def test_report():
    data = examples()[5]
    results = hj.run(data, UNITS)
    page = hj.report_html(data, results, UNITS, {"name": "P"}, figures="img")
    for text in ("Límites de aplicación", "Como K", "73 %", "Geometría que resulta",
                 "Requisitos de instalación", "Alcance y limitaciones"):
        assert text in page, text
    assert "no hay recomendaciones" in page
    bad = heavy("tube_joint_ty", 3)
    page = hj.report_html(bad, hj.run(bad, UNITS), UNITS, {})
    assert "Perfiles que cumplen" in page and "Con el cordón" in page


# -- scene ---------------------------------------------------------------------------------
@pytest.mark.parametrize("data", [
    *(joint(k) for k in hj.KINDS),
    joint("tube_joint_ty", chord={"section": "HSS8.625X0.375"}, branch_1=ROUND),
    joint("tube_joint_k_overlap", chord={"section": "HSS8.625X0.375"}, branch_1=ROUND),
    joint("tube_joint_k_gap", branch_1=ROUND)])
def test_scene_puts_the_branches_on_the_chord(data):
    pytest.importorskip("pyvista")
    from openfemconex import hss_joint_scene as scene

    model = hj.build(data, UNITS)
    names = {p.name for p in scene.parts(model)}
    assert names == {"cordón", "diagonales", "soldaduras"}
    feet = [scene.foot(model, i) for i in range(len(model.branches))]
    for i, points in enumerate(feet):
        if model.overlapped and i == model.overlapping:
            continue
        for _, y, z in points:
            top = model.H / 2 if not model.is_round else math.sqrt((model.H / 2) ** 2 - y ** 2)
            assert z == pytest.approx(model.face(i) * top)
    if model.kind == "K" and not model.is_round:
        gap = min(p[0] for p in feet[1]) - max(p[0] for p in feet[0])
        if model.overlapped:
            assert max(p[2] for p in feet[1]) > model.H / 2 + 1
        else:
            assert gap == pytest.approx(model.gap)
