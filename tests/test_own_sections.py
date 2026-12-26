# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Sections by their own sizes in the connections of the catalogue: each connection with the
sizes of its AISC shapes typed in gives the checks that it has with their names."""

import json
import re
import shutil
from importlib import import_module
from pathlib import Path

import pytest
from openconex.core.own_shapes import own_label
from openconex.core.shapes import aisc_shapes

from openfemconex import free_joint_catalog as catalogue
from openfemconex import free_joint_project as fj
from openfemconex import own_sections as own
from openfemconex.units import display_units

SI = display_units("SI_kN_m")
EXAMPLES = Path(__file__).parents[1] / "examples"
KEYS = {"w": "I", "hss": "RHS", "pipe": "CHS", "angle": "L", "double_angle": "2L", "tee": "T",
        "channel": "U"}
FILLETS = re.compile(
    # distances to the fillet of the shape (k, k_des, k1) and strengths that spread through it
    r"yielding|crippling|tension|_fit|fits_|gage|clearance|cope_depth|connection_width|"
    r"fit_between|yield_line|max_edge|continuity_plate|column_bearing|legs_bending|"
    # built-up: phi of G2.1(b), 0.90, in place of the 1.00 of G2.1(a), and h without fillets
    r"beam_shear|web_buckling|web_ductility|web_compression|"
    # the share of the web of a W brace, by areas: the fillets count as web in the catalogue
    r"bolts_brace_web|bolts_gusset|bolts_web_part|web_part|web_block_shear|gusset_block_shear|"
    r"gusset_beam_edge|"
    # AISC 358 limits: actual depth in place of the nominal one, h/t_w without fillets
    r"seismic\.column_depth|seismic\.column_web_slenderness")
TINY = 0.02
"""Ratio of a check that may be there for one of the two only: compression or no force."""


def twin(data):
    """The same data with the sizes of each shape in the place of its name."""
    if isinstance(data, dict):
        return {k: v if k in ("name", "type", "cases", "combinations") else twin(v)
                for k, v in data.items()}
    if isinstance(data, list):
        return [twin(v) for v in data]
    if isinstance(data, str) and (kind := own.kind_of(data)):
        if aisc_shapes().get(data).type == "PIPE":  # its default steel is another one
            return data
        key = KEYS[kind]
        return own_label(key, own.own_like(key, data), inches=True)
    if data == "ASTM A992":  # a steel of rolled shapes
        return "ASTM A572 Gr. 50"
    return data


def connections():
    for path in sorted(EXAMPLES.glob("*.ocnx")):
        project = json.loads(path.read_text(encoding="utf-8")).get("openfemconex") or {}
        for c in project.get("connections") or ():
            if c["type"] in catalogue.FAMILIES and c["type"] != "base_plate":
                yield pytest.param(c, id=f"{path.stem}-{c['name']}".replace(" ", "_"))


def checks(data):
    module = import_module(f"openfemconex.{catalogue.FAMILIES[data['type']][1]}")
    results = module.run(data, SI)
    if isinstance(results, list):
        found = [c for r in results for c in r.checks]
    else:
        found = results.all_checks
        found = found() if callable(found) else found
    return {(c.id, c.combo, n): c.ratio for n, c in _numbered(c for c in found if c.applicable)}


def _numbered(found):
    seen = {}
    for c in found:
        n = seen[c.id, c.combo] = seen.get((c.id, c.combo), 0) + 1
        yield n, c


@pytest.mark.parametrize("data", list(connections()))
def test_the_sizes_of_a_shape_take_the_place_of_its_name(data):
    other = twin(data)
    if not own.used(other):
        pytest.skip("no shapes")
    a, b = checks(data), checks(other)
    one = {k: {**a, **b}[k] for k in a.keys() ^ b.keys() if not FILLETS.search(k[0])}
    assert a and not {k: v for k, v in one.items() if v > TINY}
    far = {k: (round(v, 3), round(b[k], 3)) for k, v in a.items()
           if k in b and not FILLETS.search(k[0]) and abs(b[k] - v) > 0.09 * max(v, 0.1)}
    assert not far


@pytest.mark.parametrize("data", list(connections()))
def test_it_converts_to_a_free_joint(data):
    other = twin(data)
    if not own.used(other):
        pytest.skip("no shapes")
    try:
        entry, notes = catalogue.convert(data, SI)
    except catalogue.NotYet:
        with pytest.raises(catalogue.NotYet):
            catalogue.convert(other, SI)
        return
    mine, same = catalogue.convert(other, SI)
    assert same == notes
    assert [op.get("op") for op in mine["operations"]] == [op.get("op")
                                                           for op in entry["operations"]]
    for a, b in zip(entry["members"], mine["members"], strict=True):
        assert own.kind_of(a["section"]) == own.kind_of(b["section"]) != ""
    fj.build(mine, SI)


def first_of_each_type():
    seen = set()
    for p in connections():
        kind = p.values[0]["type"]
        if kind not in seen and own.used(twin(p.values[0])):
            seen.add(kind)
            yield pytest.param(p.values[0], id=kind)


@pytest.mark.parametrize("data", list(first_of_each_type()))
def test_the_report_says_that_its_sections_are_not_of_the_catalogue(data):
    module = import_module(f"openfemconex.{catalogue.FAMILIES[data['type']][1]}")
    for d, there in ((data, False), (twin(data), True)):
        text = str(module.report_blocks(d, module.run(d, SI), SI, {}))
        assert ("medidas propias" in text) == there


def test_kinds_of_a_field():
    db = aisc_shapes()
    wide = [n for t in own.I_TYPES for n in db.labels(t)]
    assert own.kinds_for(wide) == ["I"]
    assert own.kinds_for(wide + list(db.labels("HSS"))) == ["I", "RHS", "SHS", "CHS"]
    assert own.kinds_for(list(db.labels("PIPE"))) == ["CHS"]
    assert own.kinds_for([*db.labels("WT"), *db.labels("L")]) == ["L", "T"]
    assert own.kinds_for(["", *db.labels("2L")]) == ["2L"]
    assert own.kind_of("SHS150X8") == "hss" and own.kind_of("CHS168.3X8") == "pipe"
    assert own.kind_of("S12X35") == own.kind_of("PL600X200X20X12") == "w"
    assert own.kind_of("no") == own.kind_of("BOX400X300X20X16") == ""


@pytest.mark.parametrize("label, text", [
    ("PI450X200X16X250X20X10", "nudo libre"), ("BOX400X300X20X16", "nudo libre"),
    ("PL450X200X300X10", "no forman una sección"), ("W18X51", ""), ("PL450X200X16X10", "")])
def test_why_a_section_is_not_taken(label, text):
    assert text in own.why(label) and bool(own.why(label)) == bool(text)


def test_a_built_up_shape_takes_a_steel_of_plates():
    data = {"beam": "PL450X200X16X10", "beam_grade": "ASTM A992", "column": "W14X90",
            "column_grade": "ASTM A992", "brace": {"section": "PL250X250X14X9",
                                                   "grade": "ASTM A992"}}
    for path in (("beam",), ("column",), ("brace", "section")):
        own.plate_steel(data, path)
    assert data["beam_grade"] == data["brace"]["grade"] == "ASTM A572 Gr. 50"
    assert data["column_grade"] == "ASTM A992"


def test_seismic_design_of_a_built_up_beam():
    data = next(p.values[0] for p in connections() if p.values[0]["name"] == "MS-2")
    built = {**data, "beam": twin(data)["beam"]}
    module = import_module("openfemconex.end_plate_project")
    with pytest.raises(ValueError, match="acero de perfiles laminados"):
        module.build(built, SI)
    built["beam_grade"] = "ASTM A572 Gr. 50"
    seismic = module.build(built, SI).seismic
    assert (seismic.Ry_beam, seismic.Rt_beam, seismic.beam_rolled) == (1.1, 1.2, False)
    assert any("AISC 358-22 §2.3" in n for n in own.notes(built))


def test_an_angle_has_its_long_leg_first():
    assert own.normal({"a": ["L75X100X8mm", "2L75X100X8mm", "W12X26"], "b": 2}) == {
        "a": ["L100X75X8mm", "2L75X100X8mm", "W12X26"], "b": 2}


def test_a_slender_web_is_computed():
    """A plate girder that no rolled shape resembles."""
    data = next(p.values[0] for p in connections() if p.values[0]["type"] == "beam_on_column")
    plain, slender = (checks({**data, "beam": f"PL900X250X20X{tw}"}) for tw in (20, 6))
    shear = [k for k in slender if k[0].endswith("beam_shear")]
    assert shear and all(slender[k] > 20 / 6 * plain[k] for k in shear)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="CalculiX no está instalado")
@pytest.mark.parametrize("family, sizes", [
    ("column_on_beam", {"column": "PL260X240X16X10", "beam": "PL480X200X18X8"}),
    ("hss_splice", {"tube_a": "CHS165X9"})])
def test_calculix_solves_them(tmp_path, family, sizes):
    data = next(p.values[0] for p in connections() if p.values[0]["type"] == family
                and set(sizes) <= set(p.values[0]))
    data = {**data, **sizes}
    module = import_module(f"openfemconex.{catalogue.FAMILIES[family][1]}")
    fem = import_module(f"openfemconex.{ {'column_on_beam': 'cb_fem'}.get(family, 'hss_fem')}")
    combo = next(c for c in module.combinations(data, SI) if c.any_load())
    side = fem.solve_combination(module.build(data, SI), combo, tmp_path, fast=True, threads=2)[0]
    assert side.results.converged and side.checks
