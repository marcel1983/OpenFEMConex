# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Vertical braces at an HSS column: data, wall of the tube by hand, scene, report and example."""

import copy
import json
import math
from pathlib import Path

import pytest
from openconex.units import UnitSystem

from openfemconex import bracing_hss, free_joint_catalog, templates
from openfemconex import bracing_project as bp
from openfemconex.bracing_advice import hss_advice_for
from openfemconex.report import check_title

UNITS = UnitSystem()
EXAMPLE = Path(__file__).parents[1] / "examples" / "arriostres_columna_hss.ocnx"
KINDS = ("bracing_hss", "bracing_hss_through")


def entry(kind="bracing_hss", **changes):
    data = bp.new_connection("AR-1", kind)
    for key, value in changes.items():
        data[key] = {**data[key], **value} if isinstance(value, dict) else value
    return data


def worst(results, name):
    return max((c for c in results.all_checks() if c.id == name and c.applicable),
               key=lambda c: c.ratio)


@pytest.mark.parametrize("kind", KINDS)
def test_templates_pass(kind):
    data = entry(kind)
    results = bp.run(data, UNITS)
    assert results.ok and len(results.combos) > 4
    assert bp.kind_of(data) == kind == templates.connection_kind(data)
    conn = bp.build(data, UNITS)
    assert conn.on_hss and conn.ec == pytest.approx(conn.column.d / 2)
    assert bracing_hss.any_through(conn) is (kind == "bracing_hss_through")
    assert "Mc" in bp.used_keys(data) and "M" not in bp.used_keys(data)
    assert not bp.has_fem(data) and bp.curve_keys(data, conn) == []
    assert "HSS10X10" in bp.summary(data)


def test_a_w_column_keeps_its_loads_and_model():
    data = bp.new_connection("AR-1")
    assert "Mc" not in bp.used_keys(data) and bp.has_fem(data)
    assert not bp.build(data, UNITS).on_hss


@pytest.mark.parametrize("through", [False, True])
def test_the_wall_by_hand(through):
    """Design Guide 24 Table 8-2 with the force of the gusset of the report, and Q_f from the
    axial force and the moment of the column."""
    data = entry(upper_gusset={"through": through}, combinations={"methods": ["LRFD"]})
    conn = bp.build(data, UNITS)
    results = bp.run(data, UNITS)
    check = worst(results, "bracing.upper.column_wall_plastification")
    combo = next(r.combo for r in results.combos if r.combo.name == check.combo)
    joint = bp.joint_forces(conn, combo.forces())
    s, side = conn.column, conn.upper
    from openconex.connections.bracing.brace import gusset_polygon, welded_edges

    brace, ec = bp_placed(conn)
    L = welded_edges(gusset_polygon(brace, ec))[1] - side.brace.gusset.clip
    beta = side.brace.gusset.thickness / s.bf
    Fy = s.material.Fy
    U = combo.values["Nc"] / (Fy * s.area)
    inertia = (s.bf * s.d**3 - (s.bf - 2 * s.t) * (s.d - 2 * s.t) ** 3) / 12
    U += combo.values["Mc"] / (Fy * inertia / (s.d / 2))
    Qf = 1 - 0.3 * U * (1 + U)
    Rn = Fy * s.t**2 * (2 * L / s.bf / (1 - beta) + 4 / math.sqrt(1 - beta)) * Qf
    want = abs(joint.interfaces["upper"]["Hc"]) / (Rn * (2 if through else 1))
    assert check.ratio == pytest.approx(want, rel=0.02)


def bp_placed(conn):
    from openconex.connections.bracing.corner import placed_brace

    return placed_brace(conn, "upper")


def test_the_forces_of_the_column_count():
    data = entry()
    calm = worst(bp.run(data, UNITS), "bracing.upper.column_wall_plastification").ratio
    for case in data["cases"][:2]:
        case.update(Nc="900 kN", Mc="40 kN·m")
    loaded = worst(bp.run(data, UNITS), "bracing.upper.column_wall_plastification").ratio
    assert loaded > 1.1 * calm


def test_the_side_that_takes_the_joint():
    narrow = bp.build(entry(column="HSS12X8X1/2"), UNITS).column
    wide = bp.build(entry(column="HSS12X8X1/2", column_turned=True), UNITS).column
    assert narrow.bf == pytest.approx(wide.d) and narrow.d == pytest.approx(wide.bf)
    assert narrow.bf < narrow.d


def test_the_end_of_the_column():
    ids = {c.id for c in bp.run(entry(), UNITS).detailing}
    assert "bracing.upper.column_end_distance" not in ids
    near = bp.run(entry(column_end_distance="450 mm"), UNITS)
    check = worst(near, "bracing.upper.column_end_distance")
    assert check.status.value == "ng" and not near.ok


@pytest.mark.parametrize(("changes", "message"), [
    ({"configuration": "plates"}, "van soldadas"),
    ({"beam_joint": "angles"}, "procedimiento publicado"),
    ({"beam_joint": "cjp"}, "Momento a columna HSS"),
    ({"beam_link": {"a": "5 in"}}, "convencional"),
    ({"column": "HSS10.000X0.500"}, "cuadrado o rectangular"),
    ({"upper_gusset": {"to_column": False}}, "soldada a la columna"),
    ({"seismic": {"system": "SCBF"}}, "OCBF"),
])
def test_what_has_no_procedure_is_refused(changes, message):
    with pytest.raises(ValueError, match=message):
        bp.run(entry(**changes), UNITS)


def test_the_scene_shows_the_through_plates():
    pytest.importorskip("pyvista")
    from openfemconex import ar_scene

    for kind in KINDS:
        conn = bp.build(entry(kind), UNITS)
        parts = ar_scene.parts(conn)
        back = {p.name for p in parts if p.mesh.bounds[0] < -conn.ec - 1}
        assert back == ({"cartela superior", "placa"} if kind.endswith("through") else set())
        assert sum(p.name == "columna" for p in parts) == 4


def test_the_drawing_has_the_back_welds():
    pytest.importorskip("pyvista")
    from openfemconex.drawing.gussets import bracing

    labels = {}
    for kind in KINDS:
        data = entry(kind)
        detail = bracing(data, bp.build(data, UNITS))
        labels[kind] = {w.label for w in detail.welds}
    back = {"Cartela a la cara posterior", "Placa a la cara posterior"}
    assert not back & labels["bracing_hss"] and back <= labels["bracing_hss_through"]


@pytest.mark.parametrize("kind", KINDS)
def test_each_plate_is_one_piece(kind):
    """A through plate is one part, and not one in front of the wall and one behind."""
    pytest.importorskip("pyvista")
    from openfemconex import ar_scene

    names = [p.name for p in ar_scene.parts(bp.build(entry(kind), UNITS))]
    assert names.count("cartela superior") == 1 and names.count("placa") == 1


def test_every_check_has_title_and_advice():
    data = entry(lower={"use": True}, column_end_distance="1 m")
    checks = [c for d in (data, entry("bracing_hss_through"))
              for c in bp.run(d, UNITS).all_checks()]
    general = hss_advice_for("bracing.upper.unknown")
    for c in checks:
        assert not check_title(c).startswith("bracing."), c.id
        if ".column_wall" in c.id or c.id.endswith(("column_web_shear", "column_material")):
            assert hss_advice_for(c.id) != general, c.id
            assert "ala" not in hss_advice_for(c.id).split(), c.id


def test_report():
    data = entry("bracing_hss_through")
    page = bp.report_html(data, bp.run(data, UNITS), UNITS, {"name": "P"}, figures="img")
    for text in ("Guías de Diseño 24", "ar_hss.png", "las dos caras", "todavía no tiene modelo",
                 "la placa atraviesa la columna", "Q_f"):
        assert text in page, text
    assert "Marque" not in page and "no se resolvió con CalculiX" not in page


@pytest.mark.parametrize("turned", [False, True])
@pytest.mark.parametrize("kind", KINDS)
def test_free_joint(kind, turned):
    """The gusset and the plate of the beam reach the face of the tube, or its two faces."""
    from openfemconex.free_joint import Slot, resolve

    data = entry(kind, column="HSS12X8X1/2", column_turned=turned)
    done = free_joint_catalog.rebuild(data, UNITS)
    slots = {op.to for op in done.joint.operations
             if isinstance(op, Slot) and op.member == "columna"}
    through = kind == "bracing_hss_through"
    assert slots == ({"cartela superior", "placa viga"} if through else set())
    joint = resolve(done.joint)
    for name in ("cartela superior", "placa viga"):
        walls = {e.piece if e.to == name else e.to for e in joint.edges
                 if name in (e.piece, e.to) and "columna" in e.piece + e.to}
        assert len(walls) == (2 if through else 1), (name, walls)


def test_example_file():
    found = json.loads(EXAMPLE.read_text(encoding="utf8"))["openfemconex"]["connections"]
    assert [bp.kind_of(c) for c in found] == [KINDS[0], KINDS[1], KINDS[0], KINDS[1]]
    for data in found:
        before = copy.deepcopy(data)
        assert bp.run(data, UNITS).ok, data["name"]
        assert data == before
    assert any(r.combo.capacity for r in bp.run(found[3], UNITS).combos)
