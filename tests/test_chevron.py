# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Chevron braces: project data, combinations, checks and report. The limit states
themselves are validated in OpenConex (``tests/bracing``)."""

import copy
import json
import math
from pathlib import Path

import pytest
from openconex.connections.bracing.chevron import ChevronForces, edge_forces
from openconex.units import UnitSystem

from openfemconex import bracing_w as bw
from openfemconex import chevron_advice as ca
from openfemconex import chevron_project as cp
from openfemconex import chevron_seismic as cs
from openfemconex import i18n
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.report import check_title

UNITS = UnitSystem()
EXAMPLE = Path(__file__).parents[1] / "examples" / "arriostres_chevron.ocnx"
IN = 25.4


def ids(results: cp.ChevronResults) -> set[str]:
    return {c.id for c in results.all_checks()}


def failing(results: cp.ChevronResults) -> set[str]:
    return {c.id for c in results.all_checks() if c.status.value == "ng"}


def examples() -> list[dict]:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]


def stiffened() -> dict:
    data = cp.new_connection()
    data["method"] = "concentrated"
    data["stiffeners"]["use"] = True
    return data


def angles() -> dict:
    data = cp.new_connection()
    data["lower_gusset"]["to_beam"] = "angles"
    return data


@pytest.mark.parametrize("kind", cp.KINDS)
def test_templates_pass(kind):
    data = cp.new_connection("CH-1", kind)
    assert cp.kind_of(data) == kind
    results = cp.run(data, UNITS)
    assert results.ok
    assert len(results.combos) == 6
    assert results.detailing
    assert all(c.combo == DETAIL_COMBO for c in results.detailing)


def test_examples_pass():
    connections = examples()
    assert {cp.kind_of(d) for d in connections} == set(cp.KINDS)
    for data in connections:
        results = cp.run(data, UNITS)
        assert results.ok, data["name"]


def test_every_check_has_a_title_and_advice():
    default = "Revise los datos que intervienen en esta verificación."
    for data in [*examples(), stiffened(), angles()]:
        for c in cp.run(data, UNITS).all_checks():
            title = check_title(c)
            assert "bracing" not in title and "check." not in title, c.id
            assert ca.advice_for(c.id) != default or not c.applicable, c.id
            for word, name in (("lower.", "inferior"), ("upper.", "superior"),
                               (".right.", "derecho"), (".left.", "izquierdo")):
                if word in c.id:
                    assert name in title, (c.id, title)


def test_gusset_checks_name_the_gusset():
    titles = {c.id: check_title(c) for c in cp.run(stiffened(), UNITS).all_checks()}
    assert titles["bracing.lower.beam_weld"].startswith("Cartela inferior — ")
    assert titles["bracing.lower.stiffener_weld"].startswith("Cartela inferior — ")
    assert titles["bracing.lower.left.brace_weld"].startswith("Arriostre inferior izquierdo — ")


def test_edge_forces_by_hand():
    """+-100 kN at 45 degrees below a W21X73 (d/2 = 10.6 in), gusset of 20 in on each side:
    N = 0, V = 2 P cos 45 and M = e V."""
    joint = cp.build(cp.new_connection(), UNITS)
    edge = edge_forces(joint, ChevronForces(lower_right=100e3, lower_left=-100e3))["lower"]
    V = 2 * 100e3 * math.cos(math.radians(45))
    assert edge.N == pytest.approx(0.0, abs=1.0)
    assert abs(edge.V) == pytest.approx(V)
    assert abs(edge.M) == pytest.approx(V * 10.6 * IN, rel=1e-3)


def test_chevron_shear_drops_with_the_length_of_the_gusset():
    def shear(length: str) -> float:
        data = cp.new_connection()
        data["lower_gusset"]["right_edge"] = length
        return max(c.demand for r in cp.run(data, UNITS).combos for c in r.checks
                   if c.id == "bracing.beam_shear")

    assert shear("30 in") < shear("20 in")


def test_combinations_factor_every_force():
    data = cp.new_connection("", "chevron_x")
    combo = {c.name: c for c in cp.combinations(data, UNITS)}
    c = combo["LRFD-2"]  # 1.2D + 1.6L
    assert c.values["Plr"] == pytest.approx(-(1.2 * 40 + 1.6 * 30) * 1e3)
    assert c.values["Pul"] == pytest.approx((1.2 * 30 + 1.6 * 20) * 1e3)
    assert c.values["M"] == pytest.approx((1.2 * 60 + 1.6 * 50) * 1e6)
    signs = {math.copysign(1, combo[n].values["Plr"]) for n in ("LRFD-3 +W", "LRFD-4 -W")}
    assert signs == {1.0, -1.0}


def test_unused_load_columns():
    data = cp.new_connection()
    assert cp.used_keys(data) == ("Plr", "Pll", "V", "M", "N")
    data["cases"][0]["Pur"] = "100 kN"
    assert cp.case_values(data, UNITS)["D"]["Pur"] == 0.0
    data["member"]["span"] = ""
    assert cp.used_keys(data) == ("Plr", "Pll", "V")
    assert not any(i.startswith("bracing.beam_flexure") for i in ids(cp.run(data, UNITS)))
    assert cp.used_keys(cp.new_connection("", "chevron_v")) == ("Pur", "Pul", "V", "M", "N")


def test_axial_force_only_when_it_is_given():
    data = cp.new_connection()
    assert all(c.forces().beam_axial is None for c in cp.combinations(data, UNITS))
    data["cases"][0]["N"] = "50 kN"
    c = next(c for c in cp.combinations(data, UNITS) if c.name == "LRFD-2")
    assert c.forces().beam_axial == pytest.approx(1.2 * 50e3)


def test_asd_runs():
    data = cp.new_connection()
    data["combinations"] = {"methods": ["ASD"]}
    results = cp.run(data, UNITS)
    assert results.combos and all(r.combo.method.value == "ASD" for r in results.combos)


def test_left_brace_repeats_the_right_one_until_it_is_released():
    data = cp.new_connection()
    data["lower_right"]["angle"] = 50.0
    joint = cp.build(data, UNITS)
    assert joint.lower.left.theta == joint.lower.right.theta
    data["lower_left"]["same"] = False
    joint = cp.build(data, UNITS)
    assert joint.lower.left.theta != joint.lower.right.theta


def test_options_add_their_checks():
    found = ids(cp.run(angles(), UNITS))
    assert "bracing.lower.beam.double_angle.bolts_tension" in found
    assert "bracing.lower.beam_weld" not in found
    found = ids(cp.run(stiffened(), UNITS))
    assert any("stiffener" in i for i in found)
    data = stiffened()
    data["method"] = "uniform"  # the stiffeners belong to the concentrated method
    assert not any("stiffener" in i for i in ids(cp.run(data, UNITS)))


def test_layout_errors_fail_the_connection():
    data = cp.new_connection()
    data["lower_gusset"]["beam_weld"] = "1/8 in"
    results = cp.run(data, UNITS)
    assert not results.ok
    assert failing(results) == {"bracing.lower.beam_weld_min_size"}
    close = cp.new_connection()
    close["lower_right"]["tip"] = "14 in"
    assert "bracing.lower.right.clearance" in failing(cp.run(close, UNITS))
    tight = cp.new_connection()
    tight["lower_right"].update(kind="double_angle", section="L4X4X1/2", tip="22 in", rows=3,
                                pitch="1 1/2 in")
    assert any("spacing" in i for i in failing(cp.run(tight, UNITS)))
    with pytest.raises(ValueError, match="separación mínima"):  # bolts of the beam angles
        cp.run({**angles(), "bolts": {**cp.BASE["bolts"], "spacing": "1 1/2 in"}}, UNITS)


def gusset(**change) -> dict:
    return {"lower_gusset": {**cp.BASE["lower_gusset"], **change}}


@pytest.mark.parametrize(("change", "message"), [
    ({"configuration": "k"}, "configuración desconocida"),
    ({"method": "x"}, "reparto"),
    ({"beam": "HSS8X8X1/2"}, "viga"),
    (gusset(to_beam="x"), "a la viga desconocida"),
    (gusset(right_edge=""), "largo a la derecha de la cartela inferior"),
    (gusset(to_beam="angles", beam_gap="0 in"), "holgura"),
    ({"method": "concentrated", **gusset(to_beam="angles")}, "soldada a la viga"),
    ({"method": "concentrated", **gusset(zone="30 in")}, "z debe ser menor"),
    ({"method": "concentrated",
      "stiffeners": {**cp.BASE["stiffeners"], "use": True, "inset": "15 in"}}, "cuarto"),
    ({"stiffeners": {**cp.BASE["stiffeners"], "use": True, "clip": "9 in"},
      "method": "concentrated"}, "recorte"),
    ({"member": {**cp.BASE["member"], "position": "9 m"}}, "fuera de la luz"),
    ({"member": {**cp.BASE["member"], "Cb": 0.5}}, "C_b"),
])
def test_bad_data(change, message):
    with pytest.raises(ValueError, match=message):
        cp.run({**cp.new_connection(), **change}, UNITS)


def w_brace(kind: str, conf: str = "chevron_inverted", **change) -> dict:
    """A chevron with W-shape braces: the usual data of ``kind``."""
    data = cp.new_connection("CH-1", conf)
    for role in cp.ROLES:
        data[f"{role}_right"] = {**cp.BRACE, **bw.DEFAULTS[kind], "kind": kind, "grade": "",
                                 "tip": "30 in", **change}
        data[f"{role}_gusset"]["right_edge"] = "26 in"
    return data


@pytest.mark.parametrize("conf", cp.KINDS)
@pytest.mark.parametrize(("kind", "part"), [("w_web", "web_part_"), ("w_flanges", "claw_")])
def test_w_shape_braces(conf, kind, part):
    data = w_brace(kind, conf)
    joint, results = cp.build(data, UNITS), cp.run(data, UNITS)
    assert results.ok
    for role, g in joint.gussets():
        assert g.left.w_end == g.right.w_end  # the left one repeats the right one
        for side in cp.SIDES:
            assert any(i.startswith(f"bracing.{role}.{side}.{part}") for i in ids(results))
    assert "W10X33" in cp.summary(data)
    html = cp.report_html(data, results, UNITS, {})
    assert "según la rigidez de las piezas" in html and "rellenos del espesor" in html


def test_bad_w_brace_names_the_brace():
    with pytest.raises(ValueError, match="arriostre inferior derecho"):
        cp.run(w_brace("w_web", w_section="WT99X1"), UNITS)


def test_scbf_with_w_shape_braces():
    data = next(c for c in examples() if c["name"] == "CH-9")
    results = cp.run(data, UNITS)
    assert {f"bracing.lower.{side}.{k}" for side in cp.SIDES
            for k in ("ductility", "web_ductility", "net_area", "hinge_clearance")} \
        <= {c.id for c in results.seismic}
    # A992, R_y 1.1, and W6X25 of 7.34 in²
    a = next(r.combo for r in results.combos if r.combo.name.endswith("SCBF-a"))
    assert max(a.values["Plr"], a.values["Pll"]) / 4448.2216 == pytest.approx(55 * 7.34, rel=2e-3)
    assert "§D2.2" in cp.report_html(data, results, UNITS, {})
    data["lower_right"]["w_weld_end"] = False  # longitudinal fillets alone lag
    failed = failing(cp.run(data, UNITS))
    assert "bracing.lower.right.net_area" in failed


def test_report_and_word(tmp_path):
    for data in (cp.new_connection("CH-1", "chevron_x"), stiffened()):
        results = cp.run(data, UNITS)
        html = cp.report_html(data, results, UNITS, {"name": "P"})
        for text in ("efecto chevrón", "Borde en la viga", "Fuerzas en la viga",
                     "instalación", "Viga como miembro"):
            assert text in html, text
        out = tmp_path / "r.docx"
        cp.report_docx(out, tmp_path, data, results, UNITS, {"name": "P"})
        assert out.stat().st_size > 10_000
    assert "Atiezadores de la viga" in html


def test_report_of_a_failure_recommends():
    data = cp.new_connection()
    for case in data["cases"]:
        case.update({k: f"{8 * float(case[k].split()[0])} kN" for k in ("Plr", "Pll")})
    results = cp.run(data, UNITS)
    assert not results.ok
    assert "Alargue la cartela sobre la viga" in cp.report_html(data, results, UNITS, {})


def test_scene_has_every_part():
    pytest.importorskip("pyvista")
    from openfemconex.chevron_scene import parts

    one, two = (len(parts(cp.build(cp.new_connection("", k), UNITS)))
                for k in ("chevron_inverted", "chevron_x"))
    assert two > one
    assert len(parts(cp.build(stiffened(), UNITS))) > one
    assert len(parts(cp.build(angles(), UNITS))) > one


def test_titles_in_english():
    i18n.set_language("en")
    try:
        titles = [check_title(c) for d in examples() for c in cp.run(d, UNITS).all_checks()]
    finally:
        i18n.set_language("es")
    assert not [t for t in titles if "bracing." in t or "arriostre" in t.lower()]


# -- seismic design (AISC 341-22) --------------------------------------------------------
def seismic(system="SCBF", **changes) -> dict:
    data = copy.deepcopy(next(d for d in examples() if d["name"] == "CH-7"))
    data["seismic"].update(system=system, **changes)
    return data


def capacity(data) -> dict[str, cp.Combination]:
    return {c.name: c for c in cp.combinations(data, UNITS) if c.capacity}


def test_scbf_combinations_by_hand():
    data = seismic()
    combos = capacity(data)
    assert combos and all(n.endswith(("SCBF-a", "SCBF-b")) for n in combos)
    A = 4.78 * IN ** 2  # HSS4X4X3/8, A500 Gr. C
    T = 1.3 * 50 * 6.894757 * A
    for name, c in combos.items():
        right, left = c.values["Plr"], c.values["Pll"]
        pulled, pushed = (right, left) if "+E" in name else (left, right)
        assert pulled == pytest.approx(T, rel=2e-3)
        assert pushed < 0
        other = combos[name[:-1] + ("b" if name.endswith("a") else "a")]
        ratio = pushed / min(other.values["Plr"], other.values["Pll"])
        assert ratio == pytest.approx(0.3 if name.endswith("b") else 1 / 0.3)
        assert c.fem_forces() == c.forces() == c.beam_forces()


def test_scbf_beam_with_limited_tension():
    combos = capacity(seismic(limited_beam=True))
    for name, c in combos.items():
        beam, joint = c.beam_forces(), c.forces()
        assert (c.fem_forces() == beam) == name.endswith("b")
        if name.endswith("b"):
            assert max(beam.lower_right, beam.lower_left) < max(joint.lower_right,
                                                                joint.lower_left)
    full = {c.id: c.ratio for r in cp.run(seismic(), UNITS).combos for c in r.checks
            if r.combo.name.endswith("SCBF-b")}
    light = {c.id: c.ratio for r in cp.run(seismic(limited_beam=True), UNITS).combos
             for c in r.checks if r.combo.name.endswith("SCBF-b")}
    assert light["bracing.beam_interaction"] < full["bracing.beam_interaction"]
    assert light["bracing.lower.beam_weld"] == full["bracing.lower.beam_weld"]


def test_ocbf_adds_the_beam_with_the_buckled_brace():
    combos = capacity(seismic("OCBF"))
    second = {n for n in combos if n.endswith("OCBF-b")}
    assert second and {n.removesuffix(" OCBF-b") for n in second} == set(combos) - second
    results = cp.run(seismic("OCBF"), UNITS)
    assert not [c for c in results.seismic if "clearance" in c.id or "beam_flange" in c.id]


def test_seismic_requirements_count_in_the_verdict():
    data = seismic()
    results = cp.run(data, UNITS)
    assert results.ok
    assert {"bracing.beam_flange_ductility", "bracing.lower.right.hinge_clearance",
            "bracing.lower.beam_weld_ductility"} <= {c.id for c in results.seismic}
    assert all(c.combo == cs.SEISMIC_COMBO for c in results.seismic)
    data["lower_right"]["tip"] = "24 in"
    results = cp.run(data, UNITS)
    assert not results.ok
    assert "bracing.lower.right.hinge_clearance" in failing(results)


def test_lateral_bracing_is_checked_when_given():
    ids_ = {"bracing.beam_bracing_strength", "bracing.beam_bracing_stiffness"}
    plain = cp.run(seismic(), UNITS)
    assert not [c for c in plain.seismic if c.id in ids_ and c.applicable]
    given = cp.run(seismic(brace_strength="500 kN", brace_stiffness="50 kN/mm"), UNITS)
    assert given.ok and ids_ <= {c.id for c in given.seismic if c.applicable}
    weak = cp.run(seismic(brace_strength="1 kN", brace_stiffness="0.1 kN/mm"), UNITS)
    assert ids_ <= failing(weak)


@pytest.mark.parametrize(("change", "message"), [
    (lambda d: d["member"].update(span=""), "luz"),
    (lambda d: d["lower_right"].update(length=""), "largo"),
    (lambda d: d["seismic"].update(brace_strength="10 kN"), "rigidez"),
    (lambda d: d["seismic"].update(system="X"), "desconocido"),
    (lambda d: d["cases"].__setitem__(slice(None), [c for c in d["cases"] if c["type"] != "E"]),
     "tipo E"),
])
def test_bad_seismic_data(change, message):
    data = seismic()
    change(data)
    with pytest.raises(ValueError, match=message):
        cp.run(data, UNITS)


def test_seismic_advice_and_report():
    data = seismic(limited_beam=True, brace_strength="500 kN", brace_stiffness="50 kN/mm")
    results = cp.run(data, UNITS)
    default = "Revise los datos que intervienen en esta verificación."
    for c in results.all_checks():
        assert "bracing" not in check_title(c), c.id
        assert ca.advice_for(c.id) != default or not c.applicable, c.id
    page = cp.report_html(data, results, UNITS, {"name": "P"}, figures="img")
    for text in ("Diseño sísmico (AISC 341-22)", "Excepción (d)", "SCBF-b", "Zonas protegidas",
                 "Después del pandeo"):
        assert text in page
    assert "Sin requisitos sísmicos" not in page
