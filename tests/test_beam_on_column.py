# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Beam continuous over a column: project data, OpenConex engine, scene and report."""

import json
import math
from pathlib import Path

import pytest

from openfemconex import beam_on_column_project as bp
from openfemconex.beam_on_column_advice import (
    ADVICE,
    installation_notes,
    limitations,
    recommendations,
)
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.report import check_title
from openfemconex.units import convert_data, display_units

SI = display_units("SI_kN_m")
US = display_units("US")
EXAMPLE = Path(__file__).parents[1] / "examples" / "viga_sobre_columna.ocnx"
KIP = 4448.2216


def new(config, **changes):
    data = bp.new_connection("x", f"beam_on_column_{config}")
    for key, value in changes.items():
        data[key] = {**data[key], **value} if isinstance(value, dict) else value
    return data


def ratios(results, combo=None):
    out = {}
    for r in results.combos:
        if combo in (None, r.combo.name):
            for c in r.checks:
                if c.applicable:
                    key = c.id.removeprefix("beam_on_column.")
                    out[key] = max(out.get(key, 0.0), c.ratio)
    return out


def example(name):
    project = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    return next(c for c in project["openfemconex"]["connections"] if c["name"] == name)


@pytest.mark.parametrize("kind", list(bp.KINDS))
def test_every_template_builds_runs_and_passes(kind):
    data = bp.new_connection("x", kind)
    assert bp.kind_of(data) == kind
    conn = bp.build(data, SI)
    assert conn.configuration == bp.CONFIGURATIONS[bp.KINDS[kind]][0]
    res = bp.run(data, SI)
    assert res.ok, [(c.id, c.ratio) for c in res.all_checks() if c.status.value == "ng"]
    assert res.detailing and all(c.combo == DETAIL_COMBO for c in res.detailing)
    # a complete restraint is not the check that governs
    assert all(r.worst.id != "beam_on_column.support_restraint" for r in res.combos)
    assert "W18X50" in bp.summary(data) and "HSS8X8X3/8" in bp.summary(data)


def test_example_6_1_of_design_guide_24():
    """LRFD of the example: P = 45 kip and M = 27 kip-ft. The bolt pulls 7.60 kip, the
    column face takes 60.2 kip and its wall resists 78.6 kip."""
    res = bp.run(example("VSC-1"), US)
    combo = next(r for r in res.combos if r.combo.name == "LRFD-2")
    by_id = {c.id: c for c in combo.checks}
    assert by_id["beam_on_column.bolt_tension"].demand / KIP == pytest.approx(7.60, rel=0.01)
    wall = by_id["beam_on_column.column_wall_yielding"]
    assert wall.demand / KIP == pytest.approx(60.2, rel=0.01)
    assert wall.capacity / KIP == pytest.approx(78.6, rel=0.01)
    assert by_id["beam_on_column.web_yielding"].capacity / KIP == pytest.approx(116, rel=0.01)


def test_data_maps_to_the_engine():
    data = new("stiffened", column="W10X49", orientation="across", eccentricity="5 mm",
               milled=False, plate={"length": "16 in", "width": "12 in"},
               bolts={"spacing": "13 in", "slip_critical": True},
               stiffeners={"pairs": 1, "flange_weld": "6 mm"},
               brace={"use": True, "strength": "20 kN", "stiffness": "3 kN/mm"},
               beam_side={"Cd": "2", "flange_brace_spacing": "2 m"})
    conn = bp.build(data, SI)
    assert conn.turned and not conn.milled and conn.eccentricity == pytest.approx(5.0)
    assert conn.bolts.slip_critical and conn.bolts.pretension > 100e3  # 3/4 in A325
    assert conn.bolts.spacing == pytest.approx(330.2)
    assert conn.stiffeners.pairs == 1 and conn.stiffener_flange_weld == pytest.approx(6.0)
    assert conn.brace.strength == pytest.approx(20e3)
    assert conn.brace.stiffness == pytest.approx(3000.0)
    assert conn.beam.Cd == 2.0 and conn.beam.flange_brace_spacing == pytest.approx(2000.0)
    assert conn.beam.k1 == pytest.approx(13 / 16 * 25.4, rel=0.05)  # catalogue
    assert conn.column_length == pytest.approx(4000.0)
    assert "bolt_slip" in ratios(bp.run(data, SI))


def test_loads_reach_the_engine_with_their_signs():
    f = bp.Combination("c", values={"V1": 1.0, "V2": 2.0, "M1": 3.0, "M2": 4.0, "P": 5.0,
                                    "Hx": 6.0, "Hy": 7.0}).forces()
    assert (f.V_left, f.V_right, f.M_left, f.M_right, f.P_top, f.Hx, f.Hy) == tuple(
        float(k) for k in range(1, 8))
    data = new("bolted")
    combos = {c.name: c for c in bp.combinations(data, SI)}
    assert combos["LRFD-2"].values["V1"] == pytest.approx(1.2 * 40e3 + 1.6 * 50e3)


def test_a_support_without_restraint_does_not_comply():
    for data in (new("bolted", brace={"use": False}),
                 new("stiffened", stiffeners={"full_depth": False}),
                 new("stiffened", beam_side={"top_flange_braced": False})):
        res = bp.run(data, SI)
        assert not res.ok
        assert ratios(res)["support_restraint"] > 1
        title, advice = recommendations(res.all_checks())[0]
        assert "sujeción lateral" in title and "riostra" in advice[0]


def test_welded_without_a_plate():
    data = new("welded", cap_plate=False, column="HSS6X6X3/8")
    conn = bp.build(data, SI)
    assert conn.plate is None and conn.bolts is None and conn.configuration == "VC-3"
    ids = ratios(bp.run(data, SI))
    assert "plate_weld" not in ids and "bolt_tension" not in ids


def test_invalid_data_is_explained_in_spanish():
    cases = ((new("end", beam_side={"end_distance": ""}), "falta la distancia"),
             (new("end", beam_side={"end_distance": "2 in"}), "queda sobre la columna"),
             (new("bolted", plate={"width": "7 in"}), "no cabe bajo la placa"),
             (new("bolted", eccentricity="1 in"), "no cabe bajo la placa"),
             (new("bolted", bolts={"spacing": "7 in"}), "fuera de la columna"),
             (new("bolted", brace={"stiffness": ""}), "la rigidez de la riostra"),
             (new("bolted", beam_side={"Cd": "x"}), "C_d"),
             (new("bolted", column_length=""), "largo no arriostrado"),
             (new("bolted", beam="HSS8X8X1/4"), "perfil W"))
    for data, text in cases:
        with pytest.raises(ValueError, match=text):
            bp.build(data, SI)


def test_bad_gage_is_a_layout_error():
    res = bp.run(new("bolted", bolts={"gage": "1 3/4 in"}), SI)
    assert not res.ok
    bad = {c.id for c in res.detailing if c.status.value == "ng"}
    assert "beam_on_column.beam_flange_gage" in bad


def test_units_do_not_change_the_result():
    data = new("bolted")
    assert ratios(bp.run(convert_data(data, US), US)) == pytest.approx(
        ratios(bp.run(data, SI)), rel=2e-3)


def test_every_check_has_a_title_and_its_own_advice():
    ids = {c.id for kind in bp.KINDS for c in bp.run(bp.new_connection("x", kind),
                                                     SI).all_checks()}
    for key in ids:
        text = next(a for prefix, a in ADVICE if key.startswith(prefix))
        assert text != ADVICE[-1][1], key
    for c in bp.run(bp.new_connection("x"), SI).all_checks():
        assert check_title(c) != c.id


def test_scene_parts():
    pytest.importorskip("pyvista")
    from openfemconex import bc_scene

    def names(config):
        return [p.name for p in bc_scene.parts(bp.build(new(config), SI))]

    bolted, end = names("bolted"), names("end")
    assert bolted.count("pernos") == 4 and "riostra del ala inferior" in bolted
    assert "atiezadores" not in bolted
    assert end.count("atiezadores") == 4 and "riostra del ala inferior" not in end
    assert "pernos" not in names("welded")
    conn = bp.build(new("end"), SI)
    assert bc_scene.beam_ends(conn)[1] == pytest.approx(254.0)
    # the stiffeners stand over the two walls of the tube
    assert bc_scene.stiffener_xs(conn)[1] == pytest.approx(
        (conn.column.length - conn.column.face_thickness) / 2)


def test_sloped_beam():
    data = bp.new_connection("j", "stiffened")
    data["slope"] = "10°"
    conn = bp.build(data, SI)
    assert conn.slope == 10.0 and "10°" in bp.summary(data)
    vertical = bp.combinations(data, SI)[0]
    data["vertical_loads"] = False
    along = bp.combinations(data, SI)[0]
    assert along.forces().Hx == along.values["Hx"]
    v = vertical.values
    assert vertical.forces().Hx == pytest.approx(
        v["Hx"] * math.cos(math.radians(10))
        - (v["V1"] + v["V2"] + v["P"]) * math.sin(math.radians(10)))
    assert bp.column_forces(conn, vertical.forces()).V == pytest.approx(v["Hx"], abs=1e-6)
    # the meshes: beam up toward +x, column vertical under the origin
    from openfemconex import bc_scene

    column = [p.mesh.bounds for p in bc_scene.parts(conn) if p.name == "columna"]
    assert max(b[1] for b in column) - min(b[0] for b in column) == pytest.approx(
        conn.column.length, rel=1e-6)
    data["slope"] = 16
    with pytest.raises(ValueError, match="15°"):
        bp.build(data, SI)
    data["slope"] = "x"
    with pytest.raises(ValueError, match="pendiente"):
        bp.build(data, SI)


def test_example_project_passes_and_reports(tmp_path):
    project = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    conns = project["openfemconex"]["connections"]
    assert {bp.CONFIGURATIONS[c["configuration"]][0] for c in conns} == {
        "VC-1", "VC-2", "VC-3", "VC-4"}
    for data in conns:
        res = bp.run(data, SI)
        assert res.ok, [(c.id, c.ratio) for c in res.all_checks() if c.status.value == "ng"]
        conn = bp.build(data, SI)
        assert installation_notes(data, conn) and limitations(data, conn)
        html = bp.report_html(data, res, SI, {"name": "P"}, figures="esquemas")
        for text in ("Reporte de verificación", "Sujeción lateral en el apoyo",
                     "esquemas/vc_fuerzas.png", "Fuerzas en la cabeza de la columna",
                     "Requisitos de instalación"):
            assert text in html
    out = bp.report_docx(tmp_path / "r.docx", tmp_path, conns[0], bp.run(conns[0], SI), SI, {})
    assert Path(out).stat().st_size > 10_000


# -- variable depth and haunch ------------------------------------------------------------
def test_an_entry_without_the_profile_block_is_a_constant_beam():
    data = new("bolted")
    del data["profile"]
    assert bp.build(data, SI).beam.profile is None


def test_tapered_beam_of_three_plates():
    conn = bp.build(new("stiffened", profile={
        "kind": "tapered", "depth": "26 in", "bottom_left": 4.0, "top_right": 3.0}), SI)
    s, p = conn.beam.shape, conn.beam.profile
    assert (s.d, s.bf, s.tf) == pytest.approx((660.4, 203.2, 12.7))
    assert s.k_des == pytest.approx(12.7 + 6.35) and conn.beam.k1 is None
    assert p.bottom(s) == (4.0, 5.0) and p.top_right == 3.0 and p.haunch is None
    assert p.stiffeners.pairs == 1


def test_haunched_beam_adds_the_haunch_under_the_rolled_beam():
    data = new("stiffened", profile={"kind": "haunched", "haunch_left": "50 in"})
    conn = bp.build(data, SI)
    s, h = conn.beam.shape, conn.beam.profile.haunch
    assert h.beam.name == "W18X50" and s.d == pytest.approx(h.beam.d + 203.2)
    left, right = conn.beam.profile.bottom(s)
    assert math.tan(math.radians(left)) == pytest.approx(203.2 / (1270 - 203.2))
    assert right > left
    assert "acartelada" in bp.summary(data)
    rows = dict(bp._data_rows(data, conn))
    assert "50 in" in rows["Cartela de la viga (VC-8)"]


@pytest.mark.parametrize(("changes", "message"), [
    ({"kind": "tapered", "bottom_left": 35.0}, "30°"),
    ({"kind": "tapered", "bottom_left": -2.0}, "mayor altura sobre la columna"),
    ({"kind": "tapered", "web_weld": ""}, "filete del alma"),
    ({"kind": "haunched", "haunch_left": "6 in"}, "más allá"),
    ({"kind": "haunched", "haunch_right": "0"}, "lado sin cartela"),
    ({"kind": "tapered", "depth": "0.5 in"}, "sección I"),
])
def test_wrong_variable_beams_are_explained_in_spanish(changes, message):
    with pytest.raises(ValueError, match=message):
        bp.build(new("stiffened", profile=changes), SI)


@pytest.mark.parametrize("name", ["VSC-7", "VSC-8"])
def test_variable_depth_examples_comply_with_their_own_checks(name):
    results = bp.run(example(name), SI)
    assert results.ok
    found = ratios(results)
    assert {"kink_stiffener", "kink_stiffener_weld", "web_flange_weld",
            "beam_flexure"} <= set(found)
    layout = {c.id.removeprefix("beam_on_column.") for c in results.detailing}
    assert {"flat_length", "web_weld_min_size"} <= layout


def test_scene_of_a_haunched_and_of_a_tapered_beam():
    from openfemconex import bc_scene

    conn = bp.build(example("VSC-8"), SI)
    beam = [p.mesh for p in bc_scene.parts(conn) if p.name == "viga"]
    assert max(m.bounds[5] for m in beam) == pytest.approx(conn.beam.shape.d)
    x0, x1 = bc_scene.beam_ends(conn)
    assert -x0 > conn.beam.profile.haunch.left and x1 > conn.beam.profile.haunch.right
    conn = bp.build(new("bolted", profile={"kind": "tapered", "top_left": 6.0}), SI)
    beam = [p.mesh for p in bc_scene.parts(conn) if p.name == "viga"]
    # every point of the beam lies between its two inclined flanges
    assert min(m.bounds[4] for m in beam) == pytest.approx(0.0)
    ends = [q for m in beam for q in m.points if abs(q[0] - bc_scene.beam_ends(conn)[0]) < 1e-3]
    half = conn.beam.profile.flat / 2
    x = -bc_scene.beam_ends(conn)[0]
    assert min(q[2] for q in ends) == pytest.approx((x - half) * math.tan(math.radians(5)))
    assert max(q[2] for q in ends) == pytest.approx(
        conn.beam.shape.d - x * math.tan(math.radians(6)))
