# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Beam and column splices: project data, the OpenConex engine, bolt layout and report."""

import copy
import json
from pathlib import Path

import pytest
from openconex.connections.splice.splice import (
    BeamSplice,
    ColumnSplice,
    check_beam_splice,
    check_column_splice,
)
from openconex.core.loads import Method
from openconex.io.project import Project
from openconex.io.splice_project import splice_model
from openconex.units import Kind, from_internal, to_internal

from openfemconex import splice_project as spp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.units import display_units

US = display_units("US")
EXAMPLE = Path(__file__).parents[1] / "examples" / "empalmes.ocnx"


def kip(v):
    return to_internal(v, "kip", Kind.FORCE)


def kip_ft(v):
    return to_internal(v, "kip*ft", Kind.MOMENT)


def openconex_project(member: str) -> Project:
    """The same splice written as an OpenConex project (its own loader)."""
    data = spp.new_connection(member=member)
    bolt = {"diameter": data["flange"]["bolt_diameter"]}
    flange = {k: data["flange"][k] for k in ("rows", "spacing", "gage", "width", "thickness",
                                              "lev_member", "lev_plate")}
    if data["flange"]["inner_width"]:
        flange.update(inner_width=data["flange"]["inner_width"],
                      inner_thickness=data["flange"]["inner_thickness"])
    web = {k: data["web"][k] for k in ("rows", "spacing", "height", "thickness",
                                        "lev_member", "leh_plate")}
    splice = {"type": member, "grade": data["plate_grade"], "flange": {"bolt": bolt, **flange},
              "web": {"bolt": bolt, **web}}
    if member == "beam":
        splice.update(beam=data["beam"], gap=data["gap"])
    else:
        splice.update(upper=data["upper"], lower=data["lower"], finished_ends=True)
    return Project.model_validate({"format_version": 14, "info": {"units": "US"},
                                   "splice": splice, "cases": [{"name": "D", "type": "D"}]})


@pytest.mark.parametrize("member", ["beam", "column"])
def test_the_model_matches_the_openconex_loader(member):
    """The project data maps to the same engine model as an OpenConex project."""
    ours = spp.build(spp.new_connection(member=member), US)
    theirs = splice_model(openconex_project(member))
    assert type(ours) is type(theirs)
    if member == "beam":
        args = (kip(60), kip_ft(300), kip(-20), Method.LRFD)
        a, b = check_beam_splice(ours, *args), check_beam_splice(theirs, *args)
    else:
        args = (0.0, kip_ft(150), kip(200), Method.LRFD)
        a = check_column_splice(ours, *args, V_weak=kip(20))
        b = check_column_splice(theirs, *args, V_weak=kip(20))
    assert [r.id for r in a] == [r.id for r in b]
    for x, y in zip(a, b, strict=True):
        assert x.capacity == pytest.approx(y.capacity, rel=1e-9), x.id
        assert x.demand == pytest.approx(y.demand, rel=1e-9), x.id


def test_beam_flange_force_is_the_moment_couple():
    """T = M/d with no axial force: 300 kip·ft on a W21X62 (d = 21.0 in) is 171.4 kip."""
    data = spp.new_connection(member="beam")
    data["cases"] = [{"name": "U", "type": "D", "V": "60 kip", "M": "300 kip*ft"}]
    data["combinations"] = {"methods": ["LRFD"], "include_code": False,
                            "custom": [{"name": "U", "method": "LRFD", "factors": {"U": 1.0}}]}
    res = spp.run(data, US)
    bolts = next(c for c in res.combos[0].checks if c.id == "splice.flange_bolts")
    assert from_internal(bolts.demand, Kind.FORCE, "kip") == pytest.approx(3600 / 21.0,
                                                                           rel=2e-3)


def test_bolt_layout_is_a_block_of_its_own():
    res = spp.run(spp.new_connection(member="beam"), US)
    ids = {c.id for c in res.detailing}
    assert {"splice.flange_min_spacing", "splice.flange_min_edge", "splice.web_min_spacing",
            "splice.web_min_edge"} <= ids
    assert all(c.combo == DETAIL_COMBO for c in res.detailing)
    assert not any(spp.is_detailing(c) for r in res.combos for c in r.checks)
    assert res.ok


def test_bolts_too_close_are_an_error():
    """Marcel's rule: a bolt under the minimum spacing or edge distance fails the
    connection even when the strengths pass."""
    data = spp.new_connection(member="column")
    data["flange"]["spacing"] = "2 in"   # < 2 2/3 · 7/8 in = 2.33 in
    data["flange"]["lev_plate"] = "1 in"  # < 1 1/8 in (Table J3.4, 7/8 in bolts)
    res = spp.run(data, US)
    bad = {c.id for c in res.detailing if c.status.value == "ng"}
    assert {"splice.flange_min_spacing", "splice.flange_min_edge"} <= bad
    assert not res.ok
    html = spp.report_html(data, res, US, {})
    assert DETAIL_COMBO in html and "No cumple" in html


def test_column_without_web_plates_and_weak_axis_shear():
    data = spp.new_connection(member="column")
    data["web"] = None
    splice = spp.build(data, US)
    assert isinstance(splice, ColumnSplice) and splice.web is None
    assert splice.filler == pytest.approx((14.7 - 14.0) / 2 * 25.4, abs=1.0)
    res = spp.run(data, US)
    wind = [r for r in res.combos if "W" in r.combo.name]
    assert wind and all(abs(r.combo.Vw) > 0 for r in wind)
    assert not any(c.id.startswith("splice.web") for r in res.combos for c in r.checks)


def test_beam_needs_web_plates_and_known_data():
    data = spp.new_connection(member="beam")
    data["web"] = None
    with pytest.raises(ValueError):
        spp.build(data, US)
    data = spp.new_connection(member="beam")
    data["flange"]["inner_thickness"] = ""
    with pytest.raises(ValueError, match="interiores"):
        spp.build(data, US)
    data = spp.new_connection(member="beam")
    data["plate_grade"] = "Acero X"
    with pytest.raises(ValueError, match="acero"):
        spp.build(data, US)


def test_kinds_summary_and_report():
    beam, column = spp.new_connection(member="beam"), spp.new_connection(member="column")
    assert spp.kind_of(beam) == "splice_beam" and spp.kind_of(column) == "splice_column"
    assert "W21X62" in spp.summary(beam) and "W14X90 sobre W14X132" in spp.summary(column)
    for data in (beam, column):
        res = spp.run(data, US)
        html = spp.report_html(data, res, US, {"name": "P"}, figures="esquemas")
        assert "Reporte de verificación" in html and "Requisitos de instalación" in html
        assert "Alcance y limitaciones" in html
        assert ("empalme_columna_fuerzas" if data is column else "empalme_viga_fuerzas") in html


def test_report_docx(tmp_path):
    data = spp.new_connection(member="column")
    out = spp.report_docx(tmp_path / "r.docx", tmp_path, data, spp.run(data, US), US, {})
    assert Path(out).exists()


def test_example_file_is_valid():
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    conns = data["openfemconex"]["connections"]
    assert {c["member"] for c in conns} == {"beam", "column"}
    for c in conns:
        res = spp.run(c, US)
        assert res.combos and res.ok


def test_scene_parts():
    pytest.importorskip("pyvista")
    from openfemconex import sp_scene

    for member in ("beam", "column"):
        splice = spp.build(spp.new_connection(member=member), US)
        parts = sp_scene.parts(splice)
        names = {p.name for p in parts}
        assert {"miembro", "cubreplacas", "pernos"} <= names
        n_flange = len(sp_scene.flange_bolts(splice))
        assert n_flange == 2 * 2 * splice.flange.rows
        if member == "column":
            assert "rellenos" in names
            zmin, zmax = parts[0].mesh.bounds[4:6]
            assert zmax - zmin > 500  # turned upright


def test_copy_is_independent():
    a = spp.new_connection("A", "beam")
    b = spp.new_connection("B", "beam")
    a["flange"]["rows"] = 9
    assert b["flange"]["rows"] == 4 and copy.deepcopy(a)["name"] == "A"
    assert isinstance(spp.build(b, US), BeamSplice)
