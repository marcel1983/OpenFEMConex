# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Braces at a beam-column joint: project data, combinations, checks and report. The
limit states themselves are validated in OpenConex (``tests/bracing``)."""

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

from openfemconex import bracing_advice as ba
from openfemconex import bracing_project as bp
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


def test_report_of_a_joint_without_fem():
    data = bp.new_connection("AR-8", "bracing_welded")
    html = bp.report_html(data, bp.run(data, UNITS), UNITS, {})
    assert "las cartelas soldadas, las vigas con alas CJP" in html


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


def test_example_project_passes():
    conns = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]
    assert [bp.kind_of(c) for c in conns[:4]] == list(bp.KINDS)
    assert len(conns) == 6
    for c in conns:
        assert bp.run(c, UNITS).ok, c["name"]
