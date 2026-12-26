# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""AISC 341-22, AISC 358-22 and ACI 318-19 §17.10 in the free joints: against hand calculations and
against the connections of the catalogue that they come from."""

import json
import math
import shutil
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from openconex.core.loads import Method
from openconex.core.materials import STEELS

from openfemconex import bracing_project, chevron_project, hss_splice_project, splice_project
from openfemconex import free_joint_catalog as catalogue
from openfemconex import free_joint_project as fj
from openfemconex import free_joint_report as report
from openfemconex import free_joint_seismic as fs
from openfemconex.brace_seismic import HSS
from openfemconex.free_joint import JointError, Member, resolve
from openfemconex.free_joint.steels import expected, grade_of
from openfemconex.free_joint_curves import FreeCurve
from openfemconex.gui.free_joint_panel import MEMBER_FIELDS
from openfemconex.i18n import set_language
from openfemconex.report import check_title
from openfemconex.units import display_units

SI, US = display_units("SI_kN_m"), display_units("US")
EXAMPLES = Path(__file__).parents[1] / "examples"


def example(file: str, name: str) -> dict:
    data = json.loads((EXAMPLES / f"{file}.ocnx").read_text(encoding="utf-8"))
    return next(c for c in data["openfemconex"]["connections"] if c["name"].startswith(name))


def base_plate(file: str) -> dict:
    from openfemconex import base_plates

    data = json.loads((EXAMPLES / f"{file}.ocnx").read_text(encoding="utf-8"))
    return {**base_plates.tree(data, base_plates.indexes(data)[0]), "type": "base_plate"}


def free(data: dict, units=SI):
    """(entry, joint, its combinations by name, requirements by key and member)."""
    entry, _ = catalogue.convert(data, units)
    joint, combos = fj.build(entry, units), fj.combinations(entry, units)
    checks = fs.requirements(resolve(joint), fs.roles(entry, units), combos)
    return entry, joint, {c.name: c for c in combos}, {c.id: c for c in checks}


# ------------------------------------------------------------------------- expected strengths
def test_the_expected_steel_scales_both_strengths():
    s, e = STEELS["ASTM A992"], grade_of(expected("ASTM A992"))
    assert e.Fy == pytest.approx(1.1 * s.Fy) and e.Fu == pytest.approx(1.1 * s.Fu)
    assert expected(expected("ASTM A992")) == expected("ASTM A992")
    with pytest.raises(ValueError, match="A3.2"):
        expected("acero sin R_y")


def test_the_strengths_of_a_brace_by_hand():
    m = Member("a", "HSS4X4X3/8", grade="ASTM A500 Gr. C (rectangular)")
    cap = fs.capacity(m, fs.Role("SCBF", 3600.0))
    A, r = 4.78 * 25.4 ** 2, 1.47 * 25.4
    Fye = HSS[m.grade][0] * STEELS[m.grade].Fy
    Fe = math.pi ** 2 * 199948 / (3600 / r) ** 2
    assert cap.tension == pytest.approx(Fye * A, rel=1e-3)
    Fne = 0.658 ** (Fye / Fe) * Fye if Fye / Fe <= 2.25 else 0.877 * Fe
    assert cap.compression == pytest.approx(Fne * A / 0.877, rel=2e-3)
    assert fs.capacity(m, fs.Role("SCBF")).compression == cap.tension


def test_a_section_by_its_own_sizes_has_no_table():
    m = Member("a", "PL600X200X20X12", grade="ASTM A572 Gr. 50")
    assert fs.area_of(m) == pytest.approx(2 * 200 * 20 + 560 * 12)
    assert fs.web_ratio(m) == pytest.approx(560 / 12)


# ------------------------------------------------------------------------- against the catalogue
@pytest.mark.parametrize("file, name, module, keys", [
    ("arriostres_chevron", "CH-7", chevron_project,
     {"Plr": "inferior derecho", "Pll": "inferior izquierdo"}),
    ("arriostres_chevron", "CH-8", chevron_project,
     {"Plr": "inferior derecho", "Pll": "inferior izquierdo", "Pur": "superior derecho",
      "Pul": "superior izquierdo"}),
    ("arriostres_viga_columna", "AR-7", bracing_project,
     {"P1": "arriostre superior", "P2": "arriostre inferior", "N": "viga"}),
    ("arriostres_viga_columna", "AR-13", bracing_project,
     {"P1": "arriostre superior", "N": "viga"})])
def test_the_braces_deliver_what_they_do_in_the_catalogue(file, name, module, keys):
    data = example(file, name)
    _, _, combos, _ = free(data)
    theirs = {r.combo.name: r.combo.values for r in module.run(data, SI).combos}
    assert set(theirs) == set(combos)
    for combo, values in theirs.items():
        for key, member in keys.items():
            f = combos[combo].forces.get(member)
            assert (f.N if f else 0.0) == pytest.approx(values.get(key) or 0.0, rel=0.002, abs=10)


@pytest.mark.parametrize("file, name, module, pairs", [
    ("arriostres_chevron", "CH-7", chevron_project, {
        "seismic_ductility.inferior derecho": "lower.right.ductility",
        "seismic_slenderness.inferior derecho": "lower.right.slenderness",
        "seismic_net_area.inferior derecho": "lower.right.net_area",
        "seismic_clearance.inferior derecho|cartela inferior": "lower.right.hinge_clearance",
        "seismic_gusset_weld.inferior derecho|filetes cartela inferior":
            "lower.beam_weld_ductility"}),
    ("arriostres_chevron", "CH-8", chevron_project, {
        "seismic_web_ductility.superior derecho": "upper.right.web_ductility",
        "seismic_slenderness.superior derecho": "upper.right.slenderness"}),
    ("arriostres_chevron", "CH-9", chevron_project, {
        "seismic_clearance.inferior izquierdo|cartela inferior": "lower.left.hinge_clearance"}),
    ("arriostres_viga_columna", "AR-13", bracing_project, {
        "seismic_clearance.arriostre superior|cartela superior": "upper.hinge_clearance",
        "seismic_gusset_weld.arriostre superior|filetes cartela superior columna":
            "upper.column_weld_ductility"})])
def test_the_requirements_of_the_braces_are_those_of_the_catalogue(file, name, module, pairs):
    data = example(file, name)
    _, _, _, checks = free(data)
    theirs = {c.id: c for c in module.run(data, SI).seismic}
    for ours, other in pairs.items():
        a, b = checks[f"free_joint.{ours}"], theirs[f"bracing.{other}"]
        assert a.ratio == pytest.approx(b.ratio, rel=0.03), ours


@pytest.mark.parametrize("file, name", [
    ("momento_soldado", "MS-2"), ("momento_soldado", "MS-3"), ("momento_soldado", "MS-5"),
    ("placa_extremo", "PE-2")])
def test_the_plastic_hinge_and_the_column_of_a_moment_frame(file, name):
    from openfemconex import end_plate_project as module

    data = example(file, name)
    entry, joint, combos, checks = free(data)
    mc = module.build(data, SI)
    theirs = {c.id: c for c in module.run(data, SI).seismic}
    ends = [combos[f"AISC 358 {k}"].forces["viga"] for k in "+−"]
    assert ends[0].My == pytest.approx(-ends[1].My) and ends[0].Vz < 0
    assert combos["AISC 358 +"].prequalified
    s = mc.seismic  # theirs is at the face, with the gravity load between it and the hinge
    more = s.gravity_load * (float(entry["members"][1]["hinge"].split()[0]) - mc.column.d / 2)
    assert -ends[0].Vz + more == pytest.approx(theirs["seismic.beam_shear"].demand, rel=0.002)
    column = checks["free_joint.seismic_strong_column.columna"]
    other = theirs["seismic.column_beam_ratio"]
    assert column.capacity == pytest.approx(other.capacity, rel=0.002)
    if not mc.two_sided:  # the free joint has one beam alone
        assert column.demand == pytest.approx(other.demand, rel=0.002)
    assert checks["free_joint.seismic_panel_zone.columna"].ratio == pytest.approx(
        theirs["seismic.panel_zone_thickness"].ratio, rel=0.01)


@pytest.mark.parametrize("configuration", ["bolted", "groove"])
def test_the_splice_of_a_column(configuration):
    data = splice_project.new_connection("E", "column", configuration)
    data["seismic"] = {"system": "SMF", "story_height": "14 ft", "splice_height": "5 ft"}
    _, _, combos, checks = free(data, US)
    theirs = {r.combo.name: r.combo for r in splice_project.run(data, US).combos
              if r.combo.capacity}
    assert {"D2.5b", "D2.5c"} <= set(theirs) and set(theirs) <= set(combos)
    for name, c in theirs.items():
        f = combos[name].forces["columna superior"]
        assert (f.My, abs(f.Vz), abs(f.Vy)) == pytest.approx((c.M, c.V, c.Vw), rel=0.02, abs=10)
    assert checks["free_joint.seismic_location.columna superior"].ratio == pytest.approx(0.8)
    assert ("free_joint.seismic_groove.columna superior" in checks) == (configuration == "groove")


def test_the_splice_of_a_beam_stays_out_of_the_protected_zone():
    data = splice_project.new_connection("E", "beam", "bolted")
    data["seismic"] = {"system": "SMF", "distance": "4 ft", "protected": "5 ft", "expected": True}
    _, _, combos, checks = free(data, US)
    assert "RyFyZx" in combos
    assert checks["free_joint.seismic_protected_zone.viga derecha"].status.value == "ng"
    data["seismic"]["expected"] = False
    assert "RyFyZx" not in free(data, US)[2]


def test_the_splice_of_a_tube():
    data = hss_splice_project.new_connection("T", "butt_plate")
    data["seismic"] = {"system": "SFRS", "Ry": 0, "story_height": "3.5 m"}
    _, _, combos, _ = free(data)
    theirs = {r.combo.name: r.combo for r in hss_splice_project.run(data, SI).combos}
    assert abs(combos["D2.5c"].forces["tubo B"].Vz) == pytest.approx(
        theirs["D2.5c"].values["Vz"], rel=0.002)


def test_the_brace_of_a_base_plate():
    _, _, combos, checks = free(base_plate("placa_base_arriostre_w_scbf"))
    c = combos["LRFD-5 +E Ω0 SCBF-a"]
    assert c.expected == ("arriostre +x",)
    assert c.forces["arriostre +x"].N == pytest.approx(
        checks["free_joint.seismic_force.arriostre +x"].capacity)


# ------------------------------------------------------------------------- the data
def frame(**row) -> dict:
    """The first joint of the program with its beam in a special moment frame."""
    data = fj.new_connection()
    data["members"][1] |= {"seismic": "SMF", "hinge": "300 mm", "hinge_span": "7 m",
                           "gravity_shear": "50 kN", "carries": ["Vz", "My"], **row}
    return data


def test_the_hinge_of_a_beam_by_hand():
    data = frame()
    m = fj.build(data, SI).members[1]
    s = STEELS[m.grade]
    Mpr = min((s.Fy + s.Fu) / (2 * s.Fy), 1.2) * 1.1 * s.Fy * fs.plastic_of(m)
    c = {c.name: c for c in fj.combinations(data, SI)}["AISC 358 +"]
    f = c.forces[m.name]
    assert f.My == pytest.approx(Mpr) and f.position == 300
    assert f.Vz == pytest.approx(-2 * Mpr / 7000 - 50e3)
    assert not c.prequalified and c.method is Method.LRFD


@pytest.mark.parametrize("row, text", [
    ({"hinge": ""}, "rótula"), ({"seismic": "EBF"}, "desconocido"),
    ({"carries": ["Vz"]}, "marque My"), ({"grade": "ASTM A572 Gr. 60"}, "R_y")])
def test_what_is_missing_is_said(row, text):
    with pytest.raises(JointError, match=text):
        fj.combinations(frame(**row), SI)


def test_a_brace_needs_an_earthquake():
    data = frame()
    data["members"][1] |= {"seismic": "SCBF"}
    with pytest.raises(JointError, match="sismo"):
        fj.combinations(data, SI)


def test_without_a_role_nothing_changes():
    data = fj.new_connection()
    before = fj.combinations(data, SI)
    assert not any(c.expected or c.prequalified for c in before)
    assert fs.requirements(resolve(fj.build(data, SI)), fs.roles(data, SI), before) == []
    assert fs.notes(resolve(fj.build(data, SI)), {}) == []


def test_the_drift_of_the_curve():
    data = frame()
    joint, who = fj.build(data, SI), fs.roles(data, SI)
    m = joint.members[1]
    Mp = STEELS[m.grade].Fy * fs.plastic_of(m)

    def curve(turn: float, share: float):
        points = [(0.0, 0.0), (0.005, share * Mp), (turn, share * Mp)]
        return FreeCurve(f"{m.name}|My|+", points=points, bolt=[0.0] * 3, weld=[0.0] * 3,
                         tension=[0.0] * 3, reference=Mp, converged=True)

    good, = fs.drift_checks(joint, who, [curve(0.05, 1.0)])
    assert good.ratio == pytest.approx(0.8)
    weak, = fs.drift_checks(joint, who, [curve(0.05, 0.7)])
    assert weak.status.value == "ng"
    short, = fs.drift_checks(joint, who, [curve(0.01, 1.0)])
    assert short.status.value == "ng" and short.demand == 0.04


# ------------------------------------------------------------------------- concrete
def test_the_anchors_with_the_amplified_earthquake():
    entry, _, combos, _ = free(example("placa_embebida", "PE-7"))
    block = next(o for o in entry["operations"] if o["op"] == "Concrete")
    assert block["seismic"] == "overstrength"
    quakes = [c for c in combos.values() if c.quake is not None]
    assert quakes and any(c.quake.strong for c in quakes)
    assert all(0 <= c.quake.share <= 1 for c in quakes)


# ------------------------------------------------------------------------- report and window
def results(data: dict) -> tuple[dict, fj.JointResults]:
    entry, _, combos, checks = free(data)
    return entry, fj.JointResults([fj.ComboResult(c) for c in combos.values()],
                                  seismic=list(checks.values()))


@pytest.mark.parametrize("file, name", [
    ("arriostres_chevron", "CH-7"), ("momento_soldado", "MS-3"), ("arriostres_chevron", "CH-8")])
def test_the_report_has_the_seismic_design(file, name):
    entry, found = results(example(file, name))
    page = report.report_html(entry, found, SI, {})
    assert "Diseño sísmico" in page and "AISC 341-22" in page and "De dónde sale" in page
    for c in found.seismic:
        assert check_title(c) != c.id and (
            not c.applicable or c.id.split(".")[1] in report.ADVICE)
    set_language("en")
    try:
        page = report.report_html(entry, found, SI, {})
        assert "Seismic design" in page and "Brace of an" in page or "Beam of an" in page
        for text in ("resistencia esperada", "Papel en", "zona de panel", "deriva"):
            assert text not in page
    finally:
        set_language("es")


def test_every_seismic_check_has_advice():
    for key in ("anchor_ductile", "anchor_stretch", "seismic_pjp", "seismic_drift"):
        assert key in report.ADVICE


def test_the_form_shows_the_fields_of_the_role():
    shown = {system: {f.key for f in MEMBER_FIELDS if f.when is None or f.when(
        {"seismic": system, "section": "W12X26"})} for system in fs.ROLES}
    assert "hinge" in shown["SMF"] and "hinge" not in shown["SCBF"]
    assert "gusset" in shown["SCBF"] and "gusset" not in shown["OCBF"]
    assert "story_height" in shown["SFRS"] and "brace_length" not in shown[""]


def test_the_flange_of_a_beam_breaks_as_in_the_catalogue():
    """AISC 358-22 Eq. 7.5-1 and the block shear of the flange, that cannot cross the web."""
    from openfemconex import end_plate_project as module
    from openfemconex import free_joint_checks as checks

    data = example("momento_soldado", "MS-5")
    entry, _, combos, _ = free(data)
    run = module.run(data, SI)
    theirs = {(c.combo, c.id): c for r in run.combos for c in r.checks}
    rupture = next(c for c in run.seismic if c.id == "seismic.bfp_beam_flange_rupture")
    for name in ("U", "AISC 358 +"):
        combo = combos[name]
        joint = fs.expected_joint(fj.build(entry, SI), combo.expected)
        m = SimpleNamespace(source=resolve(joint))
        flange, along = m.source.pieces["viga.top"], joint.member("viga").axes()[0]
        bolts = [b for b in m.source.bolts if b.group == "pernos superior"]
        grid = checks.grid_of([flange.local(b.point)[:2] for b in bolts])
        pull = -(flange.axes @ along)[:2]  # the plate pulls the flange towards the column
        k = int(abs(grid.axes @ pull).argmax())
        row = checks._seen(grid, k, math.copysign(1.0, grid.axes[k] @ pull), bolts[0].point[:0])
        block = checks._block(checks.Edges(m.source), flange, row, bolts[0].hole)
        assert block[3] == 1.0 and block[0] == pytest.approx(
            2 * flange.thickness * (6 * 76.2 + 1.75 * 25.4), rel=0.01)
        c = checks._flange(m, flange, row, bolts[0].hole + checks.HOLE_ALLOWANCE,
                           list(combo.forces.values()), combo.method, name)
        if name == "U":
            s = STEELS[joint.member("viga").grade]
            other = theirs["U", "moment.beam_flexural_rupture"]
            assert not other.applicable  # the flange yields before: the plastic moment is left
            assert c.capacity == pytest.approx(0.9 * s.Fy * fs.plastic_of(joint.member("viga")))
            assert c.demand < other.demand  # at the last row, not at the face of the column
        else:
            assert (c.demand, c.capacity) == pytest.approx((rupture.demand, rupture.capacity),
                                                           rel=0.002)


def test_a_brace_bolted_by_its_web_breaks_as_in_the_catalogue():
    """The whole net section with its shear lag, not the web as a loose plate."""
    from openfemconex import bracing_project as module
    from openfemconex import free_joint_checks as checks

    data = example("arriostres_viga_columna", "AR-11")
    entry, _, combos, _ = free(data)
    run = module.run(data, SI)
    combo = next(c for c in combos.values() if c.forces["arriostre superior"].N > 0)
    theirs = next(c for r in run.combos for c in r.checks
                  if c.combo == combo.name and c.id == "bracing.upper.member_rupture")
    m = SimpleNamespace(source=resolve(fj.build(entry, SI)))
    web = m.source.pieces["arriostre superior.web"]
    along = m.source.joint.member("arriostre superior").axes()[0]
    bolts = [b for b in m.source.bolts if web.name in b.pieces]
    grid = checks.grid_of([web.local(b.point)[:2] for b in bolts])
    pull = -(web.axes @ along)[:2]
    k = int(abs(grid.axes @ pull).argmax())
    row = checks._seen(grid, k, math.copysign(1.0, grid.axes[k] @ pull), bolts[0].point[:0])
    c = checks._through_web(m, web, row, list(combo.forces.values()), combo.method, combo.name)
    assert (c.demand, c.capacity) == pytest.approx((theirs.demand, theirs.capacity), rel=0.002)


# ------------------------------------------------------------------------- the model
@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX is not installed")
def test_a_beam_that_yields_does_not_fail_by_its_own_strain(tmp_path):
    data = frame()
    joint, who = fj.build(data, SI), fs.roles(data, SI)
    combo = next(c for c in fj.combinations(data, SI) if c.name == "AISC 358 +")
    # part of the load: the joint of this example is not sized for the hinge
    combo = replace(combo, forces={k: replace(f, Vz=0.3 * f.Vz, My=0.3 * f.My)
                                   for k, f in combo.forces.items()})
    side, = fj.solve_combination(joint, combo, tmp_path, fast=True, roles=who)
    beam = joint.members[1].name
    strained = {c.id for c in side.checks if c.id.startswith("free_joint.strain.")}
    assert strained and not any(f".{beam}." in k for k in strained)
