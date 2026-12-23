# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Braces at a beam-column joint: project data, combinations, checks and report. The
limit states themselves are validated in OpenConex (``tests/bracing``)."""

import copy
import json
import math
from pathlib import Path

import pytest
from openconex.connections.bracing.corner import (
    BracingForces,
    GussetShear,
    GussetWeld,
    joint_forces,
)
from openconex.connections.moment.fr_moment import MomentConnection
from openconex.connections.shear.check import ShearType
from openconex.units import UnitSystem

from openfemconex import ar_scene, i18n
from openfemconex import bracing_advice as ba
from openfemconex import bracing_project as bp
from openfemconex import bracing_w as bw
from openfemconex import chevron_project as cp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.report import check_title

UNITS = UnitSystem()
EXAMPLE = Path(__file__).parents[1] / "examples" / "arriostres_viga_columna.ocnx"


def ids(results: bp.BracingResults) -> set[str]:
    return {c.id for c in results.all_checks()}


@pytest.mark.parametrize("kind", bp.KINDS)
def test_templates_pass(kind):
    data = bp.new_connection("AR-1", kind)
    assert bp.kind_of(data) == kind
    results = bp.run(data, UNITS)
    assert results.ok
    assert len(results.combos) == 6
    assert results.detailing
    assert all(c.combo == DETAIL_COMBO for c in results.detailing)


@pytest.mark.parametrize("kind", bp.KINDS)
def test_every_check_has_a_title_that_names_its_part(kind):
    for c in bp.run(bp.new_connection("", kind), UNITS).all_checks():
        title = check_title(c)
        assert "bracing" not in title and "check." not in title, c.id
        if c.id.startswith("bracing.upper."):
            assert "superior" in title


def test_connection_types():
    plates = bp.build(bp.new_connection(), UNITS)
    assert isinstance(plates.upper.column, GussetShear) and plates.lower is None
    assert plates.upper.column.connection.type is ShearType.SINGLE_PLATE
    angles = bp.build(bp.new_connection("", "bracing_angles"), UNITS)
    assert angles.beam_column.type is ShearType.DOUBLE_ANGLE and angles.lower is not None
    welded = bp.build(bp.new_connection("", "bracing_welded"), UNITS)
    assert isinstance(welded.upper.column, GussetWeld)
    assert isinstance(welded.beam_column, MomentConnection)
    assert bp.build(bp.new_connection("", "bracing_web"), UNITS).on_web


def test_far_bolts_make_the_plate_extended():
    data = bp.new_connection()
    data["gusset_link"] = {**data["gusset_link"], "a": "5 in"}
    conn = bp.build(data, UNITS)
    assert conn.upper.column.connection.type is ShearType.EXTENDED_SINGLE_PLATE
    assert conn.beam_column.type is ShearType.SINGLE_PLATE


def test_edge_forces_by_hand():
    """Uniform force method for 100 kN of tension: W18X50 (e_b = 9 in), W12X96
    (e_c = 6.35 in), brace at 48 degrees from the horizontal, gusset bolted to the column."""
    conn = bp.build(bp.new_connection(), UNITS)
    P, R = 100e3, 50e3
    jf = joint_forces(conn, BracingForces(upper=P, R_beam=R))
    u = jf.interfaces["upper"]
    theta = math.radians(90 - 48)
    eb, ec = 9.0 * 25.4, 6.35 * 25.4
    # centroid of 3 bolts at 3 in; the plate starts 3 in above the beam, l_ev = 1 1/2 in
    beta = (3 + 1.5 + 3) * 25.4
    alpha = eb * math.tan(theta) - ec + beta * math.tan(theta)
    r = math.hypot(alpha + ec, beta + eb)
    assert u["Hb"] == pytest.approx(P * alpha / r, rel=1e-3)
    assert u["Vb"] == pytest.approx(P * eb / r, rel=1e-3)
    assert u["Vc"] == pytest.approx(P * beta / r, rel=1e-3)
    assert u["Hc"] == pytest.approx(P * ec / r, rel=1e-3)
    # equilibrium with the brace, and what is left for the beam connection
    assert u["Hb"] + u["Hc"] == pytest.approx(P * math.sin(theta))
    assert u["Vb"] + u["Vc"] == pytest.approx(P * math.cos(theta))
    assert jf.V == pytest.approx(R - u["Vb"])
    assert jf.T == pytest.approx(u["Hb"])


def test_combinations_factor_every_force():
    data = bp.new_connection()
    combo = {c.name: c for c in bp.combinations(data, UNITS)}
    c = combo["LRFD-2"]  # 1.2D + 1.6L
    assert c.values["P1"] == pytest.approx(-(1.2 * 40 + 1.6 * 30) * 1e3)
    assert c.values["V"] == pytest.approx((1.2 * 45 + 1.6 * 60) * 1e3)
    signs = {math.copysign(1, combo[n].values["P1"]) for n in ("LRFD-3 +W", "LRFD-4 -W")}
    assert signs == {1.0, -1.0}


def test_unused_load_columns():
    data = bp.new_connection()
    assert "P2" not in bp.used_keys(data) and "M" not in bp.used_keys(data)
    data["cases"][0].update(P2="100 kN", M="10 kN·m")
    values = bp.case_values(data, UNITS)["D"]
    assert values["P2"] == values["M"] == 0.0
    assert "M" in bp.used_keys(bp.new_connection("", "bracing_welded"))


def test_asd_runs():
    data = bp.new_connection()
    data["combinations"] = {"methods": ["ASD"]}
    results = bp.run(data, UNITS)
    assert results.combos and all(r.combo.method.value == "ASD" for r in results.combos)


def test_bolted_braces_and_special_cases():
    data = bp.new_connection("", "bracing_angles")
    for role in bp.ROLES:
        data[role].update(kind="double_angle", section="L6X4X1/2")
    data["upper"].update(lines=2, rows=3)
    data["upper_gusset"]["transfer"] = 0.4
    found = ids(bp.run(data, UNITS))
    assert {"bracing.upper.bolts_angle", "bracing.lower.angle_block_shear",
            "bracing.upper.gusset_block_shear"} <= found
    assert not [i for i in found if i.endswith("brace_weld")]
    plain = bp.new_connection("", "bracing_angles")
    f = BracingForces(upper=100e3)
    moved = joint_forces(bp.build(data, UNITS), f).interfaces["upper"]
    base = joint_forces(bp.build(plain, UNITS), f).interfaces["upper"]
    assert moved["Vb"] < base["Vb"] and moved["Vc"] > base["Vc"]


def test_gusset_bolted_to_the_beam():
    data = bp.new_connection()
    data["upper_gusset"].update(to_beam="angles", length="25 in")
    results = bp.run(data, UNITS)
    assert results.ok
    found = ids(results)
    assert {"bracing.upper.beam.double_angle.bolts_tension", "bracing.upper.beam_flange_prying",
            "bracing.upper.gusset_beam_block_shear"} <= found
    assert "bracing.upper.beam_weld" not in found
    conn = bp.build(data, UNITS)
    assert conn.upper.gap == pytest.approx(12.7)
    data["upper_gusset"]["length"] = "16 in"  # it does not cover the bolts of the angles
    bad = {c.id for c in bp.run(data, UNITS).detailing if c.status.value == "ng"}
    assert "bracing.upper.beam_bolts_inside" in bad


def bolted_tube() -> dict:
    data = bp.new_connection()
    data["upper"].update(kind="hss_bolted", rows=3, lines=2, gage="3 in", tip="24 in",
                         lap_thickness="1 1/4 in")
    data["upper_gusset"]["thickness"] = "1 in"
    return data


def test_tube_bolted_with_a_plate():
    data = bolted_tube()
    results = bp.run(data, UNITS)
    assert results.ok
    assert {"bracing.upper.bolts_lap", "bracing.upper.lap_eccentric", "bracing.upper.brace_weld",
            "bracing.upper.gusset_eccentric"} <= ids(results)
    lap = bp.build(data, UNITS).upper.brace.lap
    assert (lap.thickness, lap.width, lap.free) == pytest.approx((31.75, 177.8, 63.5))
    # thin parts bend with the eccentricity of the compression
    data["upper"]["lap_thickness"] = data["upper_gusset"]["thickness"] = "5/8 in"
    bad = {c.id for c in bp.run(data, UNITS).all_checks() if c.status.value == "ng"}
    assert {"bracing.upper.lap_eccentric", "bracing.upper.gusset_eccentric"} <= bad


@pytest.mark.parametrize("language", ["es", "en"])
def test_report_of_the_bolted_options(language):
    data = bolted_tube()
    data["upper_gusset"].update(to_beam="angles", length="25 in", thickness="1 1/4 in")
    data["upper"]["tip"] = "27 in"
    i18n.set_language(language)
    try:
        html = bp.report_html(data, bp.run(data, UNITS), UNITS, {})
        titles = [check_title(c) for c in bp.run(data, UNITS).all_checks()]
    finally:
        i18n.set_language("es")
    texts = {"es": ("Cartelas a la viga", "soldada en su ranura", "pernos a los ángulos de la viga",
                    "HSS empernado a un lado de la cartela"),
             "en": ("Gussets to the beam", "welded in its slot", "bolts to the angles of the beam",
                    "HSS bolted to one side of the gusset")}
    for text in texts[language]:
        assert text in html, text
    assert not [t for t in titles if "bracing." in t]


def test_work_point_leaves_moments_in_the_members():
    data = bp.new_connection("", "bracing_welded")
    data["upper_gusset"].update(work_x="0 in", work_y="0 in")
    data["upper"]["tip"] = "16 in"
    conn = bp.build(data, UNITS)
    combo = bp.combinations(data, UNITS)[0]
    beam, column = bp.member_moments(conn, combo)
    assert abs(beam) + abs(column) > 0
    html = bp.report_html(data, bp.run(data, UNITS), UNITS, {})
    assert "punto de trabajo excéntrico" in html


@pytest.mark.parametrize(("change", "message"), [
    ({"configuration": "bolted"}, "configuración desconocida"),
    ({"beam_joint": "x"}, "unión de la viga desconocida"),
    ({"beam": "HSS8X8X1/2"}, "viga"),
    ({"eta": 2}, "η"),
    ({"upper": {**bp.BASE["upper"], "kind": "hss_bolted", "lap_width": ""}}, "ancho"),
    ({"upper": {**bp.BASE["upper"], "kind": "hss_bolted", "section": "L4X4X1/2"}}, "perfil"),
    ({"upper_gusset": {**bp.BASE["upper_gusset"], "to_beam": "x"}}, "a la viga desconocida"),
    ({"upper_gusset": {**bp.BASE["upper_gusset"], "to_beam": "angles", "beam_gap": "0 in"}},
     "holgura"),
    ({"support": "web", "beam_joint": "cjp",
      "upper_gusset": {**bp.BASE["upper_gusset"], "to_beam": "angles", "beam_start": "1 in"}},
     "extremo de la viga"),
])
def test_bad_data(change, message):
    with pytest.raises(ValueError, match=message):
        bp.build({**bp.new_connection(), **change}, UNITS)


def test_a_brace_is_needed():
    data = bp.new_connection()
    data["upper"]["use"] = False
    with pytest.raises(ValueError, match="al menos un arriostre"):
        bp.build(data, UNITS)


def test_gusset_only_on_the_beam_needs_cjp_flanges():
    data = bp.new_connection()
    data["upper_gusset"]["to_column"] = False
    with pytest.raises(ValueError, match="CJP"):
        bp.build(data, UNITS)
    data["beam_joint"] = "cjp"
    assert bp.build(data, UNITS).upper.column is None


def test_layout_errors_fail_the_connection():
    data = bp.new_connection()
    data["upper_gusset"]["beam_weld"] = "1/8 in"
    results = bp.run(data, UNITS)
    bad = [c for c in results.detailing if c.status.value == "ng"]
    assert [c.id for c in bad] == ["bracing.upper.beam_weld_min_size"]
    assert not results.ok
    close = bp.new_connection()
    close["upper"]["tip"] = "14 in"  # the brace runs into the beam or the column
    assert "bracing.upper.clearance" in {c.id for c in bp.run(close, UNITS).detailing
                                         if c.status.value == "ng"}


def test_joint_at_the_column_web():
    data = bp.new_connection("", "bracing_web")
    found = ids(bp.run(data, UNITS))
    assert any(i.endswith("column_web_yield_line") for i in found)
    assert not any(i.endswith("column_web_yielding") for i in found)
    data["web_backed"] = True
    applied = {c.id for c in bp.run(data, UNITS).all_checks() if c.applicable}
    assert not any(i.endswith("column_web_yield_line") for i in applied)


def test_advice_for_every_check():
    default = "Revise los datos que intervienen en esta verificación."
    for kind in bp.KINDS:
        for joint in bp.BEAM_JOINTS:
            data = {**bp.new_connection("", kind), "beam_joint": joint}
            for i in ids(bp.run(data, UNITS)):
                assert ba.advice_for(i) != default, i
    data = bolted_tube()
    data["upper_gusset"].update(to_beam="angles", length="25 in")
    for i in ids(bp.run(data, UNITS)):
        assert ba.advice_for(i) != default, i
    assert "HSS" in ba.advice_for("bracing.upper.lap_block_shear")
    assert "ala de la viga" in ba.advice_for("bracing.upper.fem_beam_support_bolt_tension")


# ------------------------------------------------------------------------ AISC 341-22
def seismic_example() -> dict:
    conns = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    return next(c for c in conns if bp.system(c))


def test_scbf_combinations_carry_the_capacity_of_the_braces():
    data = seismic_example()
    usual = {**data, "seismic": {}}
    names = [c.name for c in bp.combinations(usual, UNITS)]
    over = [n for n in names if "Ω0" in n]
    combos = bp.combinations(data, UNITS)
    assert [c.name for c in combos if not c.capacity] == [n for n in names if n not in over]
    assert [c.name for c in combos if c.capacity] == \
        [f"{n} {s}" for n in over for s in ("SCBF-a", "SCBF-b")]
    a, b = [c for c in combos if c.base == over[0]]
    side = bp.build(data, UNITS).upper
    T = 1.3 * side.brace.section.area * 50 * 6.894757  # A500 Gr. C: R_y = 1.3, 50 ksi
    assert a.values["P1"] == pytest.approx(T, rel=1e-3) == b.values["P1"]
    assert b.values["P2"] == pytest.approx(0.3 * a.values["P2"])
    # the beam takes the difference: the force that goes to the column does not change
    base = next(c for c in bp.combinations(usual, UNITS) if c.name == over[0]).values
    for c in (a, b):
        joints = [sum(v[k] * math.sin(side.brace.theta) for k in ("P1", "P2")) + v["N"]
                  for v in (c.values, base)]
        assert joints[0] == pytest.approx(joints[1])


def test_ocbf_caps_the_force_of_the_brace():
    data = seismic_example()
    data["seismic"]["system"] = "OCBF"
    low = [c.values["P1"] for c in bp.combinations(data, UNITS) if c.capacity]
    data["combinations"]["omega0"] = 20.0
    high = [c.values["P1"] for c in bp.combinations(data, UNITS) if c.capacity]
    side = bp.build(data, UNITS).upper
    assert max(low) < max(high) == pytest.approx(
        1.3 * side.brace.section.area * 50 * 6.894757, rel=1e-3)
    assert bp.curve_keys({**data, "curves": False}, bp.build(data, UNITS)) == []


def test_seismic_requirements_and_missing_rotation():
    from openfemconex import ar_curves

    data = seismic_example()
    conn = bp.build(data, UNITS)
    results = bp.run(data, UNITS)
    names = {r.id.split(".")[-1] for r in results.seismic}
    assert {"ductility", "slenderness", "net_area", "hinge_clearance", "beam_weld_ductility",
            "rotation_gap"} <= names
    assert "Falta comprobar el giro" in bp.report_html(data, results, UNITS, {})
    assert tuple(bp.curve_keys({**data, "curves": False}, conn)) == ar_curves.ROTATION_KEYS
    # without plates the slot leaves less net area than the gross one
    data["upper"]["plate_thickness"] = ""
    bad = bp.run(data, UNITS)
    assert not bad.ok
    assert "bracing.upper.net_area" in {r.id for r in bad.seismic if r.ratio > 1.0}


def test_rotation_curves_enter_the_verdict():
    from openfemconex.ar_curves import ROTATION_KEYS, ARCurve

    data = seismic_example()
    results = bp.run(data, UNITS)
    points = [(0.0, 0.0), (0.02, 1e8), (0.04, 1.5e8)]

    def curves(weld):
        return [ARCurve(k, points, [0, .1, .2], [0, w, 2 * w], 5e8, True, EI=6e13)
                for k, w in zip(ROTATION_KEYS, weld, strict=True)]

    results.curves = curves((.1, .1))
    assert results.ok
    found = [r for r in results.seismic if "fem_rotation" in r.id]
    assert [r.ratio for r in found] == pytest.approx([0.025 / 0.04] * 2)
    results.curves = curves((.1, 1.0))  # a fillet at its strength at 0.02 rad
    assert not results.ok
    assert found[0].text_id != found[1].text_id
    # the fillets of the gussets have their own check (F2.6c.4); the strain counts
    c = results.curves[1]
    c.other_weld, c.strain = [0, .2, .3], [0, .5, .9]
    assert results.ok and c.rotation == (0.04, "fin de la curva")
    c.strain = [0, .5, 1.5]
    assert c.rotation[0] == pytest.approx(0.03)
    c.points = [(0.0, 0.0), (0.02, 2e8), (0.022, 1.5e8)]
    c.strain = [0, .1, .2]
    assert c.rotation == (0.022, "pérdida de resistencia")
    results.curves[1] = curves((.1, 1.0))[1]
    assert "Falta comprobar" not in bp.report_html(data, results, UNITS, {})


@pytest.mark.parametrize(("change", "message"), [
    ({"system": "BRBF"}, "sistema"), ({"clearance": "3t"}, "holgura")])
def test_bad_seismic_data(change, message):
    data = seismic_example()
    data["seismic"].update(change)
    with pytest.raises(ValueError, match=message):
        bp.run(data, UNITS)


def test_seismic_design_needs_an_earthquake():
    data = seismic_example()
    data["cases"] = [c for c in data["cases"] if c["type"] != "E"]
    with pytest.raises(ValueError, match="tipo E"):
        bp.run(data, UNITS)


@pytest.mark.parametrize("support", ["flange", "web"])
def test_scbf_with_a_cjp_beam_has_no_rotation_check(support):
    data = {**seismic_example(), "beam_joint": "cjp", "support": support}
    data["seismic"]["clear_length"] = "7 m"
    results = bp.run(data, UNITS)
    keys = {r.id.split(".")[-1] for r in results.all_checks()}
    assert "rotation_gap" not in keys and not bp.must_rotate(data)
    assert any(k.startswith("seismic_web_") for k in keys) == (support == "flange")
    default = "Revise los datos que intervienen en esta verificación."
    for i in {r.id for r in results.all_checks() if r.applicable}:
        assert ba.advice_for(i) != default, i


def test_seismic_report_in_english():
    from openfemconex import i18n

    data = seismic_example()
    i18n.set_language("en")
    try:
        html = bp.report_html(data, bp.run(data, UNITS), UNITS, {})
    finally:
        i18n.set_language("es")
    for text in ("Seismic design to AISC 341-22", "reinforcing plates", "Expected tension",
                 "is still to be checked", "Protected zones"):
        assert text in html, text
    for text in ("Diseño sísmico", "refuerzo", "Zonas protegidas", "Capítulo"):
        assert text not in html, text


def test_report(tmp_path):
    data = bp.new_connection("AR-7", "bracing_angles")
    for case in data["cases"]:
        case["P1"] = f"{8 * float(case['P1'].split()[0])} kN"
    results = bp.run(data, UNITS)
    assert not results.ok
    html = bp.report_html(data, results, UNITS, {"name": "Obra"}, figures="esquemas")
    for text in ("AR-7", "Obra", "Fuerzas en los bordes de las cartelas", "Recomendaciones",
                 "Cartela superior — a la viga", "esquemas/ar_fuerzas.png",
                 "Modelo CalculiX: tramos de la columna"):
        assert text in html, text
    path = bp.report_docx(tmp_path / "r.docx", tmp_path, data, results, UNITS, {},
                          figures=str(Path(bp.__file__).parent / "help" / "img" / "es"))
    assert Path(path).stat().st_size > 20_000


def test_report_with_fem_results_and_curves():
    """Results of the CalculiX model written by hand: the report shows them first."""
    from openfemconex import ar_curves, ar_fem, ar_mesh

    data = bp.new_connection("AR-9")
    conn = bp.build(data, UNITS)
    m = ar_mesh.build_model(conn, fast=True)
    results = bp.run(data, UNITS)
    target = results.combos[0]
    edges = dict.fromkeys(("Hb", "Vb", "Mb", "Vc", "Hc", "Mc"), 1e3)
    res = ar_fem.ARFemResult(
        converged=True, fraction=1.0,
        bolts={g: [(50e3, 12.0, 40e3)] for g in sorted({b.group for b in m.bolts})},
        welds={w.group: (100.0, 100.0) for w in m.welds},
        interfaces={**{role: edges for role in m.brace_ends}, "beam": {"V": 1e3, "T": 1e3}},
        peeq={p.name: 0.0 for p in m.parts}, sideways=dict.fromkeys(m.brace_ends, 1.0),
        axial=dict.fromkeys(m.brace_ends, 1.0))
    checks = ar_fem.fem_checks(conn, res, m, combo=target.combo.name)
    target.fem = [ar_fem.ARFemSide("unión", target.combo.name, res, m, checks, None)]
    results.curves = [ar_curves.ARCurve("moment", [(0.0, 0.0), (0.01, 1e8), (0.02, 1.5e8)],
                                        [0, .1, .2], [0, .1, .2], 5e8, True, EI=6e13)]
    # a bolt past its ultimate deformation (12 mm > 0.34 in) fails the whole connection
    assert not results.ok
    html = bp.report_html(data, results, UNITS, {})
    for text in ("Verificaciones con demandas del FEM", "Fuerzas uniformes (Manual, Parte 13)",
                 "FEM: perno más exigido", "Curva momento-giro", "Momento plástico de la viga"):
        assert text in html, text
    assert html.index("Modelo CalculiX") < html.index("Fuerzas en los bordes de las cartelas")


def test_scene_draws_every_part():
    pytest.importorskip("pyvista")
    from openfemconex import ar_scene

    for kind in bp.KINDS:
        conn = bp.build(bp.new_connection("", kind), UNITS)
        parts = ar_scene.parts(conn)
        assert len(parts) > 8
        assert all(p.mesh.n_points for p in parts)
    parts = ar_scene.parts(bp.build(seismic_example(), UNITS))
    assert sum(p.name == "placas de refuerzo" for p in parts) == 4
    data = bolted_tube()
    data["upper_gusset"].update(to_beam="angles", length="25 in")
    names = [p.name for p in ar_scene.parts(bp.build(data, UNITS))]
    assert names.count("placa del HSS") == 1 and names.count("pernos a la viga") == 8
    assert names.count("pernos del arriostre") == 6


def test_round_hss_with_reinforcing_bars():
    conns = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    from openfemconex import ar_scene

    data = next(c for c in conns if c["name"] == "AR-10")
    conn = bp.build(data, UNITS)
    assert conn.upper.brace.section.round
    names = [p.name for p in ar_scene.parts(conn)]
    assert names.count("placas de refuerzo") == 4
    results = bp.run(data, UNITS)
    html = bp.report_html(data, results, UNITS, {})
    # the bar crosses the slot past the welds too
    assert "barras de refuerzo a 90° de la ranura" in html
    assert "(5 in + 1 1/4 in + 5 in)" in html
    assert "Barras de refuerzo de los HSS redondos" in html
    data["upper"]["plate_width"] = "2 1/2 in"  # its edges stay too far from the tube
    bad = bp.run(data, UNITS)
    assert any(r.id == "bracing.upper.reinforcement_fit" and r.ratio > 1
               for r in bad.all_checks())
    data["upper"]["plate_width"] = "5 in"
    with pytest.raises(ValueError, match="más angostas que el tubo"):
        bp.build(data, UNITS)


def test_example_project_passes():
    conns = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    assert [bp.kind_of(c) for c in conns[:4]] == list(bp.KINDS)
    assert len(conns) == 13
    assert bp.system(conns[6]) == "SCBF"
    for c in conns:
        assert bp.run(c, UNITS).ok, c["name"]


# ------------------------------------------------------------------------- W-shape braces
W_CASES = {
    "tees": ("w_web", {}),
    "angles": ("w_web", {"w_part": "angles", "w_section": "L3X3X1/2"}),
    "welded tees": ("w_web", {"w_joint": "weld"}),
    "claws": ("w_flanges", {}),
    "claws and plates": ("w_flanges", {"w_plates": True}),
}


def w_data(kind: str, template: str = "bracing_plates", **changes) -> dict:
    data = bp.new_connection("AR-1", template)
    for role in ("upper", "lower"):
        if data[role]["use"]:
            data[role].update(copy.deepcopy(bw.DEFAULTS[kind]), kind=kind, **changes)
    return data


@pytest.mark.parametrize("case", W_CASES)
def test_w_brace_passes_with_titles_and_advice(case):
    kind, changes = W_CASES[case]
    results = bp.run(w_data(kind, **changes), UNITS)
    assert results.ok
    found = ids(results)
    assert any("claw_" in i for i in found) is (kind == "w_flanges")
    assert any("web_part_" in i for i in found) is (case != "claws")
    for c in results.all_checks():
        title = check_title(c)
        assert "bracing" not in title and "check." not in title, c.id
        assert ba.advice_for(c.id) != ba.advice_for("unknown"), c.id


@pytest.mark.parametrize("template", ["bracing_welded", "bracing_web"])
def test_w_braces_in_the_other_joints(template):
    kind = "w_flanges" if template == "bracing_welded" else "w_web"
    assert bp.run(w_data(kind, template), UNITS).ok


def test_w_brace_has_the_curves_of_the_other_braces():
    data = w_data("w_web")
    data["curves"] = True
    assert "upper.tension" in bp.curve_keys(data, bp.build(data, UNITS))
    data["curves"] = False
    data["seismic"] = {"system": "SCBF"}  # the 0.025 rad are always solved
    assert bp.curve_keys(data, bp.build(data, UNITS)) == ["moment", "moment.negative"]


def seismic_w(system: str, **changes) -> dict:
    data = w_data("w_flanges", w_plates=True, section="W10X45", tip="34 in", length="4.5 m",
                  **changes)
    data["seismic"] = {"system": system, "clearance": "linear", "clear_length": ""}
    data["cases"].append({"name": "E", "type": "E", "P1": "300 kN"})
    data["combinations"] = {"methods": ["LRFD"], "omega0": 2.0, "SDS": 1.0, "rho": 1.0}
    return data


PLATES = {"plate_thickness": "1/2 in", "plate_width": "7 in", "plate_beyond": "12 in",
          "plate_before": "", "plate_weld": "5/16 in"}


@pytest.mark.parametrize("system", ["OCBF", "SCBF"])
def test_w_brace_seismic_requirements(system):
    results = bp.run(seismic_w(system), UNITS)
    found = {c.id.removeprefix("bracing.upper."): c for c in results.seismic}
    assert max(found["ductility"].ratio, found["web_ductility"].ratio) <= 1
    assert ("net_area" in found) is (system == "SCBF")
    for c in results.all_checks():
        assert "check." not in check_title(c), c.id
        if c.applicable:  # the trace of the force is not a check
            assert ba.advice_for(c.id) != ba.advice_for("unknown"), c.id
    if system == "SCBF":  # expected yielding: 1.1 x 345 MPa on 13.3 in²
        force = max(r.combo.values["P1"] for r in results.combos)
        assert force == pytest.approx(1.1 * 50 * 13.3 * 4448.2, rel=0.005)


def test_w_brace_net_area_with_plates_or_welds():
    def area(**changes):
        return next(c for c in bp.run(seismic_w("SCBF", **changes), UNITS).seismic
                    if c.id.endswith("net_area")).ratio <= 1

    assert not area()
    assert area(**PLATES)
    assert area(w_joint="weld")
    assert not area(w_joint="weld", w_weld_end=False)
    # the plates only apply under bolted angles, with plates on the web
    for changes in ({"w_joint": "weld"}, {"w_plates": False}):
        data = w_data("w_flanges", **{"w_plates": True, **PLATES, **changes})
        assert bp.build(data, UNITS).upper.brace.reinforcement is None


def test_scbf_with_w_brace_asks_for_the_rotation_curves():
    data = seismic_w("SCBF", **PLATES)
    results = bp.run(data, UNITS)
    page = bp.report_html(data, results, UNITS, {"name": "P"}, figures="img")
    assert "resuelva las curvas momento-giro con CalculiX" in page
    assert "en la cara exterior de cada ala" in page
    conn = bp.build(data, UNITS)
    assert any("Clase A" in n for n in ba.installation_notes(data, conn))
    names = [p.name for p in ar_scene.parts(conn)]
    assert names.count("placas de refuerzo") == 2


def test_chevron_does_not_take_w_braces():
    data = cp.new_connection("CV-1", "chevron_inverted")
    data["lower_right"].update(copy.deepcopy(bw.DEFAULTS["w_web"]), kind="w_web")
    with pytest.raises(ValueError, match="todavía no admite arriostres de perfil W"):
        cp.build(data, UNITS)


@pytest.mark.parametrize(("kind", "changes", "message"), [
    ("w_web", {"w_section": "WT99X1"}, "T no válida"),
    ("w_web", {"w_part": "angles", "w_section": "WT5X15"}, "ángulo no válido"),
    ("w_flanges", {"w_section": "X"}, "ángulo no válido"),
    ("w_web", {"w_joint": "glue"}, "unión de las piezas"),
    ("w_web", {"w_grade": "X"}, "acero desconocido"),
    ("w_web", {"w_rows": 1}, "al menos 2"),
    ("w_web", {"w_free": "0 in"}, "mayor que cero"),
    ("w_flanges", {"w_plates": True, "w_plate_rows": 5}, "no pueden entrar en la cartela"),
    ("w_web", {"section": "HSS6X6X1/2"}, "perfil no válido"),
])
def test_bad_data_of_the_w_parts(kind, changes, message):
    with pytest.raises(ValueError, match=message):
        bp.run(w_data(kind, **changes), UNITS)


def test_w_brace_in_the_scene():
    pytest.importorskip("pyvista")

    def names(kind, **changes):
        items = ar_scene.parts(bp.build(w_data(kind, **changes), UNITS))
        assert all(p.mesh.n_points for p in items)
        return [p.name for p in items]

    # tees: two lines of four bolts on the gusset and on the brace; claws: one line in each
    # pair of legs on the gusset and in each of the four legs on the flanges
    assert names("w_web").count("pernos del arriostre") == 16
    assert names("w_web", w_joint="weld").count("pernos del arriostre") == 8
    assert names("w_flanges").count("pernos del arriostre") == 24


def test_w_brace_report():
    data = w_data("w_flanges", w_plates=True)
    page = bp.report_html(data, bp.run(data, UNITS), UNITS, {"name": "P"}, figures="img")
    assert "4 ángulos L4X4X1/2" in page and "a cada lado del alma" in page
    assert "bracing.upper" not in page
