# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Embedded plate in concrete: project data, combinations, checks and report. The limit
states themselves are validated in OpenConex (``tests/embedded_plate``)."""

import json
from copy import deepcopy
from pathlib import Path

import pytest
from openconex.units import UnitSystem

from openfemconex import embedded_plate_advice as ea
from openfemconex import embedded_plate_project as ep
from openfemconex import i18n
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.report import check_title

UNITS = UnitSystem()
EXAMPLE = Path(__file__).parents[1] / "examples" / "placa_embebida.ocnx"
IN, KIP = 25.4, 4448.22


def ids(results: ep.EmbeddedResults) -> set[str]:
    return {c.id for c in results.all_checks()}


def failing(results: ep.EmbeddedResults) -> set[str]:
    return {c.id for c in results.all_checks() if c.status.value == "ng"}


def examples() -> list[dict]:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]


def changed(kind: str = "embedded_wall", **change) -> dict:
    """A template with ``{block: {key: value}}`` replaced."""
    data = ep.new_connection("PE-1", kind)
    for key, value in change.items():
        if isinstance(value, dict):
            data[key].update(value)
        else:
            data[key] = value
    return data


def ratio(data: dict, check_id: str) -> float:
    return max(c.ratio for c in ep.run(data, UNITS).all_checks() if c.id == check_id)


@pytest.mark.parametrize("kind", ep.KINDS)
def test_templates_pass(kind):
    data = ep.new_connection("PE-1", kind)
    assert ep.kind_of(data) == kind
    results = ep.run(data, UNITS)
    assert results.ok and not results.blocked
    assert results.combos and results.detailing
    assert all(c.combo == DETAIL_COMBO for c in results.detailing)
    assert {r.combo.method.value for r in results.combos} == {"LRFD"}


def test_examples_pass():
    connections = examples()
    assert {ep.kind_of(d) for d in connections} == set(ep.KINDS)
    assert {d["configuration"] for d in connections} == set(ep.CONFIGURATIONS)
    for data in connections:
        assert ep.run(data, UNITS).ok, data["name"]


def test_every_check_has_a_title_and_advice():
    default = "Revise los datos que intervienen en esta verificación."
    for data in examples():
        for c in ep.run(data, UNITS).all_checks():
            title = check_title(c)
            assert "embedded_plate" not in title and "anchor." not in title, c.id
            assert "check." not in title, c.id
            assert ea.advice_for(c.id) != default, c.id


def test_combinations_factor_every_force():
    data = changed(cases=[{"name": "D", "type": "D", "V": "10 kip"},
                          {"name": "L", "type": "L", "V": "20 kip", "P": "-5 kip"}])
    combo = {c.name: c for c in ep.combinations(data, UNITS)}["LRFD-2"]  # 1.2D + 1.6L
    assert combo.V == pytest.approx(44 * KIP, rel=1e-4)
    assert combo.P == pytest.approx(-8 * KIP, rel=1e-4)


def test_stud_forces_balance_the_moment_by_hand():
    """Tension of the studs = compression of the concrete, and their couple is V·a."""
    data = changed(embedded={"tolerance_x": "0 in", "tolerance_y": "0 in"})
    model = ep.build(data, UNITS)
    combo = max(ep.combinations(data, UNITS), key=lambda c: c.V)
    forces, compression = ep.stud_forces(model, combo)
    tension = [t for t, _ in forces]
    assert sum(tension) == pytest.approx(compression, rel=1e-6)
    assert sum(v for _, v in forces) == pytest.approx(combo.V, rel=1e-6)
    moment = combo.V * 3 * IN
    height = 14 * IN
    assert moment / height < compression < moment / (0.3 * height)


def test_axial_tension_of_the_beam_goes_to_the_studs():
    data = changed(cases=[{"name": "D", "type": "D", "V": "0 kip", "P": "-10 kip"}])
    model = ep.build(data, UNITS)
    combo = max(ep.combinations(data, UNITS), key=lambda c: -c.P)
    forces, compression = ep.stud_forces(model, combo)
    assert sum(t for t, _ in forces) == pytest.approx(-combo.P, rel=1e-6)
    assert compression == pytest.approx(0.0, abs=1.0)


def test_distance_a_and_tolerance_raise_the_demand():
    base = ratio(changed(), "anchor.concrete_breakout_tension")
    near = ratio(changed(plate={"a": "2 1/2 in"}), "anchor.concrete_breakout_tension")
    exact = ratio(changed(embedded={"tolerance_x": "0 in", "tolerance_y": "0 in"}),
                  "anchor.concrete_breakout_tension")
    assert near < base and exact < base


def test_a_bottom_edge_adds_the_breakout_toward_it():
    free, edge = ep.run(changed(), UNITS), ep.run(changed(member={"bottom": "12 in"}), UNITS)
    assert ids(edge) - ids(free)
    assert max(c.ratio for r in edge.combos for c in r.checks) > max(
        c.ratio for r in free.combos for c in r.checks if c.applicable)


def test_options_add_their_checks():
    base = ids(ep.run(changed(), UNITS))
    bars = ids(ep.run(changed(bars={"use": True}), UNITS))
    assert any("member" in i for i in bars - base)
    sewn = ids(ep.run(changed(tension_bars={"use": True}), UNITS))
    assert any("reinforcement" in i for i in sewn - base)


def test_layout_errors_fail_the_connection():
    results = ep.run(changed(studs={"pitch": "2 in", "gage": "2 in"}), UNITS)
    assert not results.ok
    assert any("spacing" in i for i in failing(results))
    results = ep.run(changed(member={"right": "5 in"}), UNITS)
    assert not results.ok
    assert any("cover" in i for i in failing(results))


def test_the_governing_check_is_a_strength_unless_a_dimension_fails():
    good = ep.run(changed(), UNITS)
    assert ep.governing(good.all_checks()).combo != DETAIL_COMBO
    bad = ep.run(changed(studs={"pitch": "2 in"}), UNITS)
    worst = ep.governing(bad.all_checks())
    assert worst.status.value == "ng"


@pytest.mark.parametrize(("change", "message"), [
    ({"studs": {"diameter": "0.7 in"}}, "estándar"),
    ({"studs": {"rows": 1, "cols": 1}}, "al menos dos"),
    ({"studs": {"length": "1/2 in"}}, "cortos"),
    ({"studs": {"length": "20 in"}}, "atraviesan"),
    ({"embedded": {"tab_y": "6 in"}}, "placa simple se sale"),
    ({"embedded": {"tolerance_x": "-1 in"}}, "negativa"),
    ({"member": {"right": "2 in"}}, "sale del concreto"),
    ({"member": {"thickness": "0 in"}}, "espesor del concreto"),
])
def test_bad_data(change, message):
    with pytest.raises(ValueError, match=message):
        ep.run(changed(**change), UNITS)


def test_report_and_word(tmp_path):
    wall, column = examples()[3], examples()[4]
    for data in (wall, column):
        results = ep.run(data, UNITS)
        html = ep.report_html(data, results, UNITS, {"name": "P"}, figures="img")
        for text in ("Fuerzas en los pernos de cabeza", "instalación", "§17.10",
                     "Tolerancia", "Roturas del concreto a corte"):
            assert text.lower() in html.lower(), text
        out = tmp_path / "r.docx"
        ep.report_docx(out, tmp_path, data, results, UNITS, {"name": "P"})
        assert out.stat().st_size > 10_000


def test_report_of_a_failure_recommends():
    data = changed(cases=[{"name": "L", "type": "L", "V": "120 kip"}])
    results = ep.run(data, UNITS)
    assert not results.ok
    assert "Use pernos de cabeza más largos" in ep.report_html(data, results, UNITS, {})


def test_run_does_not_change_the_data():
    data = ep.new_connection()
    before = deepcopy(data)
    ep.run(data, UNITS)
    assert data == before


def test_scene_has_every_part():
    pytest.importorskip("pyvista")
    from openfemconex.embedded_plate_scene import parts

    base = len(parts(ep.build(changed(), UNITS)))
    assert base > 10
    assert len(parts(ep.build(examples()[3], UNITS))) > base  # hairpins
    assert len(parts(ep.build(examples()[4], UNITS))) > base  # tension bars


def test_titles_in_english():
    i18n.set_language("en")
    try:
        titles = [check_title(c) for d in examples() for c in ep.run(d, UNITS).all_checks()]
    finally:
        i18n.set_language("es")
    assert not [t for t in titles if "embedded_plate." in t or "perno" in t.lower()]


# -- earthquake, ACI 318-19 §17.10 --------------------------------------------------------
def seismic(option: str = "overstrength", V: str = "2 kip", P: str = "8 kip", **block) -> dict:
    data = changed(member={"thickness": "16 in", "fc": "5 ksi"},
                   studs={"length": "10 3/16 in", "pitch": "6 in", "gage": "7 in"},
                   embedded={"width": "12 in", "height": "17 in", "thickness": "1 in"},
                   seismic={"use": True, "option": option, **block},
                   combinations={"SDS": 1.0, "rho": 1.3, "omega0": 2.5})
    data["cases"].append({"name": "E", "type": "E", "V": V, "P": P})
    return data


def by_name(data: dict) -> dict:
    return {r.combo.name: r for r in ep.run(data, UNITS).combos}


def of(result, check_id: str):
    return next(c for c in result.checks if c.id == check_id)


CONE = "anchor.concrete_breakout_tension"


def test_overstrength_combinations_carry_the_earthquake_at_strength_level():
    data = seismic()
    combos = {c.name: c for c in ep.combinations(data, UNITS)}
    strong = next(c for n, c in combos.items() if "Ω0" in n and "-E" in n)
    assert strong.factors["E"] == pytest.approx(-2.5)
    # E = 1.3 (ρ) at strength level; 0.2 S_DS D is the vertical part.
    assert strong.demand.strength.P == pytest.approx(-1.3 * 8 * KIP, rel=1e-4)
    assert strong.P == pytest.approx(-2.5 * 8 * KIP, rel=1e-4)
    d = strong.factors["D"]
    sign = 1 if d > 1 else -1
    assert strong.demand.quake.V2 == pytest.approx((-1.3 * 2 + sign * 0.2 * 6) * KIP, rel=1e-4)
    assert all(c.demand is None for c in combos.values() if "E" not in c.factors)
    model = ep.build(data, UNITS)
    s = ep.scope(model, strong)
    assert s.tension and s.tension_share > 0.2
    # the same combination without the seismic design: 0.75 only changes the concrete
    data["seismic"]["use"] = False
    plain, quake = by_name(data)[strong.name], ep.check(model, strong)
    cone = next(c for c in quake if c.id == CONE)
    assert cone.ratio == pytest.approx(of(plain, CONE).ratio / 0.75, rel=1e-6)


def test_small_earthquake_keeps_the_strength_level():
    """An earthquake below 20 % asks for nothing, whatever Ω0 is."""
    data = seismic(V="1 kip", P="0 kip")
    data["combinations"].update(SDS=0.0)
    model = ep.build(data, UNITS)
    c = next(c for c in ep.combinations(data, UNITS) if c.demand and "Ω0" in c.name
             and c.V > 0 and "L" in c.factors and c.factors["E"] > 0)
    s = ep.scope(model, c)
    assert not s.tension and not s.shear
    pull, push = ep.design_forces(model, c)
    assert pull == push == c.demand.strength


def test_ductile_studs():
    data = seismic("ductile")
    data["studs"].update(diameter="1/2 in", length="8 1/8 in")
    found = [c for r in by_name(data).values() for c in r.checks]
    steel = [c for c in found if c.id == "anchor.ductile_steel"]
    stretch = [c for c in found if c.id == "embedded_plate.stretch_length"]
    assert steel and stretch and all(c.status.value == "ok" for c in stretch)
    assert stretch[0].demand == pytest.approx(4 * IN)
    # a larger stud is stronger than the same concrete
    data["studs"].update(diameter="7/8 in", length="8 3/16 in")
    worse = [c for r in by_name(data).values() for c in r.checks if c.id == "anchor.ductile_steel"]
    assert max(c.ratio for c in worse) > max(c.ratio for c in steel)
    assert ea.advice_for("anchor.ductile_steel") != ea.advice_for("nothing")
    assert "sismo" in check_title(steel[0])


def test_yielding_of_the_tab_adds_its_combinations():
    data = seismic("yield")
    results = by_name(data)
    assert not any("Ω0" in n for n in results)
    grown = {n: r for n, r in results.items() if r.combo.base}
    assert grown and all(n.endswith("fluencia") for n in grown)
    for r in grown.values():
        base = results[r.combo.base]
        assert r.combo.V / base.combo.V == pytest.approx(r.combo.P / base.combo.P)
        # the tab keeps the earthquake at strength level
        assert of(r, "single_plate.bolts").ratio == pytest.approx(
            of(base, "single_plate.bolts").ratio)
    assert not any(c.yielding for c in ep.fem_combinations([r.combo for r in results.values()]))
    data["seismic"]["Ry"] = "0.9"
    with pytest.raises(ValueError, match="R_y"):
        ep.run(data, UNITS)


def test_largest_force_of_the_beam():
    data = seismic("maximum")
    with pytest.raises(ValueError, match="reacción máxima"):
        ep.run(data, UNITS)
    data["seismic"].update(Vmax="30 kip", Pmax="20 kip")
    grown = [r.combo for r in by_name(data).values() if r.combo.base]
    assert grown and all(abs(c.V) == pytest.approx(30 * KIP, rel=1e-4) for c in grown)
    assert {round(abs(c.P) / KIP, 3) for c in grown} == {20.0}


def test_seismic_design_needs_an_earthquake():
    data = changed(seismic={"use": True})
    with pytest.raises(ValueError, match="tipo E"):
        ep.run(data, UNITS)
    data = seismic()
    data["combinations"].pop("omega0")
    with pytest.raises(ValueError, match="sobrerresistencia"):
        ep.run(data, UNITS)


def test_seismic_block_of_the_report():
    data = seismic()
    html = ep.report_html(data, ep.run(data, UNITS), UNITS, {})
    assert "Diseño sísmico de los anclajes" in html and "17.10.5.4" in html
    assert "articulación plástica" in html and "sin activar la página Sismo" not in html
    data = changed()
    html = ep.report_html(data, ep.run(data, UNITS), UNITS, {})
    assert "Diseño sísmico de los anclajes" not in html
    assert "sin activar la página Sismo" in html
