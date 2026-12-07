# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Truss support on an HSS column: project data, the OpenConex engine, report and scene."""

import copy
import json
from pathlib import Path

import pytest
from openconex.connections.truss.support import (
    BoltLayout,
    ColumnForces,
    ColumnSide,
    EndForces,
    Panel,
    Plate,
    Stiffener,
    TrussSupport,
    check_truss_support,
)
from openconex.core.loads import Method
from openconex.core.model import BoltSpec

from openfemconex import truss_project as trp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
IN = 25.4
EXAMPLE = Path(__file__).parents[1] / "examples" / "apoyo_armadura.ocnx"


def engine_model(wall_leg: float = 200.0) -> TrussSupport:
    """The validation detail of OpenConex (tests/truss/test_support.py there), written by
    hand: HSS12×12×1/4 column, two 3/4 in plates, 18 bolts of 1-1/4 in, stiffeners."""
    bolt = BoltSpec(diameter=1.25 * IN, grade="ASTM F3125 Gr. A325")
    lay = BoltLayout(bolt, rows=9, columns=2, pitch=270.0, gage=600.0)
    cp = Plate(800.0, 0.75 * IN, 344.7378646584181, 448.1592240559435, top=1138.0,
               bottom=1138.0)
    tp = Plate(800.0, 0.75 * IN, cp.Fy, cp.Fu, top=1197.0, bottom=1267.0)
    st = Stiffener(thickness=0.375 * IN, plate_leg=247.6, wall_leg=wall_leg,
                   weld_size=5 / 16 * IN, Fy=cp.Fy, FEXX=482.633)
    col = ColumnSide(B=12 * IN, H=12 * IN, t=0.233 * IN, Fy=317.1588354857447, stiffener=st,
                     corner_weld_length=2276.0, FEXX=482.633)
    return TrussSupport((), lay, cp, tp, Panel(147.6, 270.0 - 0.375 * IN), Panel(110.0), col)


GRAVITY = {"CS_N": "252.4 kN", "CS_Vz": "42.7 kN", "CI_N": "-406.3 kN", "CI_Vz": "-93.4 kN",
           "D_N": "-136.5 kN", "Pc": "-378.7 kN"}
"""Simultaneous member forces of the drawn detail (LRFD), as in OpenConex."""


def gravity_data() -> dict:
    data = trp.new_connection("AA-1")
    data["cases"] = [{"name": "U", "type": "D", **GRAVITY}]
    data["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "G", "method": "LRFD", "factors": {"U": 1.0}}]}
    for role, modulus in (("top_chord", "6e4 mm**2"), ("bottom_chord", "6e4 mm**2"),
                          ("diagonal", "1.5e4 mm**2")):
        data["members"][role]["weld_modulus"] = modulus
    return data


def test_the_model_matches_the_openconex_validation_detail():
    conn = trp.build(trp.new_connection(), SI)
    ref = engine_model()
    for a, b in ((conn.column.B, ref.column.B), (conn.column.H, ref.column.H),
                 (conn.column.t, ref.column.t), (conn.column.Fy, ref.column.Fy),
                 (conn.column.corner_weld_length, ref.column.corner_weld_length),
                 (conn.column_panel.c, ref.column_panel.c),
                 (conn.column_panel.stiffener_spacing, ref.column_panel.stiffener_spacing),
                 (conn.truss_panel.c, ref.truss_panel.c),
                 (conn.column.stiffener.plate_leg, ref.column.stiffener.plate_leg),
                 (conn.column.stiffener.wall_leg, ref.column.stiffener.wall_leg),
                 (conn.column_plate.thickness, ref.column_plate.thickness),
                 (conn.truss_plate.bottom, ref.truss_plate.bottom)):
        assert a == pytest.approx(b, rel=1e-4)
    assert conn.bolts.rows * conn.bolts.columns == 18
    assert [m.role for m in conn.members] == ["top_chord", "bottom_chord", "diagonal"]
    top = conn.member("top_chord")
    assert top.area == pytest.approx(2 * 2825.8, rel=1e-3)  # 2L6X6X3/8 from the catalogue
    assert top.weld_modulus == pytest.approx(1200.0 * 152.4 / 2)  # default: a couple


def test_project_checks_are_the_engine_checks():
    data = gravity_data()
    units = SI
    res = trp.run(data, units)
    assert [r.combo.name for r in res.combos] == ["G"]
    conn = trp.build(data, units)
    forces = {"top_chord": EndForces(N=252.4e3, Vz=42.7e3),
              "bottom_chord": EndForces(N=-406.3e3, Vz=-93.4e3),
              "diagonal": EndForces(N=-136.5e3)}
    direct = check_truss_support(conn, forces, ColumnForces(P=-378.7e3), Method.LRFD, "G")
    mine = {c.id: c.ratio for c in res.combos[0].checks}
    assert mine == pytest.approx({c.id: c.ratio for c in direct})
    worst = res.combos[0].worst
    # stiffeners 200 mm on the HSS wall (Marcel): the wall still governs, and holds
    assert worst.id == "truss.column_wall_plastification"
    assert worst.ratio == pytest.approx(0.854, abs=0.01)
    assert res.ok


def test_the_drawn_150_mm_stiffener_overloads_the_hss_wall():
    data = gravity_data()
    data["stiffener"]["wall_leg"] = "150 mm"  # the drawing
    worst = trp.run(data, SI).combos[0].worst
    # the 1/4 in HSS wall under the stiffeners governs, as in OpenConex (1.21)
    assert worst.id == "truss.column_wall_plastification"
    assert worst.ratio == pytest.approx(1.21, abs=0.02)


def test_bolt_layout_is_a_block_of_its_own():
    res = trp.run(trp.new_connection(), SI)
    assert res.detailing and all(c.combo == DETAIL_COMBO for c in res.detailing)
    assert not any(c.id.endswith(("_min_spacing", "_min_edge")) for r in res.combos
                   for c in r.checks)
    data = trp.new_connection()
    data["bolts"]["pitch"] = "60 mm"
    bad = trp.run(data, SI)
    assert any(c.status.value == "ng" for c in bad.detailing)


def test_members_switch_on_and_off():
    data = trp.new_connection()
    data["members"]["vertical"] = copy.deepcopy(trp.MEMBER_DEFAULTS["vertical"])
    data["members"]["diagonal"] = None
    conn = trp.build(data, SI)
    assert {m.role for m in conn.members} == {"top_chord", "bottom_chord", "vertical"}
    data["cases"] = [{"name": "D", "type": "D", "MO_N": "50 kN"}]
    res = trp.run(data, SI)
    ids = {c.id for r in res.combos for c in r.checks}
    assert "truss.member_weld.vertical" in ids and "truss.member_weld.diagonal" not in ids


def test_without_stiffeners_the_column_plate_is_a_tee():
    data = trp.new_connection()
    data["stiffener"] = None
    conn = trp.build(data, SI)
    assert conn.column.stiffener is None and conn.column_panel.stiffener_spacing is None
    ids = {c.id for r in trp.run(data, SI).combos for c in r.checks}
    assert "truss.column_wall_plastification" not in ids


def test_any_catalogue_section_and_bad_data():
    data = trp.new_connection()
    data["members"]["diagonal"]["section"] = "2L4X4X3/8"
    assert trp.build(data, SI).member("diagonal").area > 0
    for path, value, text in ((("column",), "WT7X45", "HSS rectangular o una W"),
                              (("members", "top_chord", "section"), "XYZ", "perfil no válido"),
                              (("bolts", "gage", ), "200 mm", "fuera de la columna"),
                              (("members", "top_chord", "U"), 1.5, "entre 0 y 1")):
        bad = trp.new_connection()
        node = bad
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
        with pytest.raises(ValueError, match=text):
            trp.build(bad, SI)


def test_slip_critical_bolts_take_the_table_j3_1_pretension():
    data = trp.new_connection()
    data["bolts"]["slip_critical"] = True
    conn = trp.build(data, SI)
    # 1-1/4 in Group 120: 0.70 F_u A_e = 81 kips (AISC 360-22 Table J3.1)
    assert conn.bolts.pretension == pytest.approx(81 * 4448.2216, rel=1e-3)
    ids = {c.id for r in trp.run(data, SI).combos for c in r.checks}
    assert "truss.bolt_slip" in ids


def test_summary_report_and_docx(tmp_path):
    data = gravity_data()
    res = trp.run(data, SI)
    assert "HSS12X12X1/4, 18 pernos" in trp.summary(data)
    html = trp.report_html(data, res, SI, {"name": "P"}, figures="esquemas")
    for text in ("Reporte de verificación", "Requisitos de instalación",
                 "Alcance y limitaciones", "Resultante en el centro de los pernos",
                 "esquemas/armadura_fuerzas.png", "Disposición de pernos",
                 "plastificación de la pared"):
        assert text in html, text
    out = trp.report_docx(tmp_path / "r.docx", tmp_path, data, res, SI, {})
    assert Path(out).exists()


def test_example_file_is_valid():
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    conns = data["openfemconex"]["connections"]
    assert [c["type"] for c in conns] == [trp.TYPE] * 3
    assert [trp.kind_of(c) for c in conns] == [trp.KIND, trp.KIND, trp.KIND_W]
    for c in conns:
        res = trp.run(c, SI)
        assert res.combos and res.ok


def test_copy_is_independent():
    a, b = trp.new_connection("A"), trp.new_connection("B")
    a["members"]["top_chord"]["section"] = "2L8X8X1/2"
    assert b["members"]["top_chord"]["section"] == "2L6X6X3/8"
    assert trp.TEMPLATE["members"]["top_chord"]["section"] == "2L6X6X3/8"


def test_scene_parts():
    pytest.importorskip("pyvista")
    from openfemconex import tr_scene

    data = trp.new_connection()
    data["members"]["vertical"] = copy.deepcopy(trp.MEMBER_DEFAULTS["vertical"])
    conn, geometry = tr_scene.scene_data(data, SI)
    parts = tr_scene.parts(conn, geometry)
    names = {p.name for p in parts}
    assert {"columna", "placa de columna", "placa de armadura", "pernos", "atiezadores",
            "barras"} <= names
    assert len(tr_scene.bolt_points(conn)) == 18
    assert len([p for p in parts if p.name == "atiezadores"]) == 2 * 10
    assert len([p for p in parts if p.name == "barras"]) == 4


def test_w_column_entry():
    """The W column type: the truss plate bolted to the flange, the web checks of
    §J10 instead of the HSS wall, its own notes and scope."""
    from openfemconex import truss_advice

    data = trp.new_connection("AA-2", trp.KIND_W)
    assert trp.is_w(data) and trp.kind_of(data) == trp.KIND_W
    assert trp.kind_of(trp.new_connection()) == trp.KIND
    conn = trp.build(data, SI)
    assert conn.is_w and conn.column_face.thickness == pytest.approx(conn.column.shape.tf)
    res = trp.run(data, SI)
    ids = {c.id for r in res.combos for c in r.checks}
    assert {"truss.column_web_compression", "truss.column_web_crippling",
            "truss.column_flange_prying", "truss.column_flange_bearing"} <= ids
    assert not any(i.startswith(("truss.column_wall", "truss.stiffener",
                                 "truss.column_plate")) for i in ids)
    assert all(r.ok for r in res.combos)
    notes = truss_advice.installation_notes(data, conn)
    assert "ala de la columna W" in notes[0]
    assert not any("Atiezadores" in n for n in notes)
    assert "Columna W" in truss_advice.limitations(data, conn)[0]
    html = trp.report_html(data, res, SI, {"name": "P"})
    assert "W14X132" in html
