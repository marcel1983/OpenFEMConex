# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Spliced chord and supports of a truss: data, statics by hand, layout, report and scene."""

import json
import math
import re
from pathlib import Path

import pytest
from openconex.connections.truss.chord_splice import SplicedChordJoint, cut_forces
from openconex.connections.truss.column_gusset import TrussColumnGusset, column_moment
from openconex.connections.truss.gusset_joint import GussetJoint, edge_forces
from openconex.connections.truss.seat import TrussSeat, seat_reaction
from openconex.units import UnitSystem

from openfemconex import gusset_joint_advice as ga
from openfemconex import gusset_joint_project as gj
from openfemconex import truss_end_project as te
from openfemconex.report import check_title

UNITS = UnitSystem()
EXAMPLE = Path(__file__).parents[1] / "examples" / "apoyo_empalme_armadura.ocnx"


def example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"]


def data_of(kind, config="", **blocks):
    data = gj.new_connection("NC-1", kind)
    if config:
        data["configuration"] = config
    for name, block in blocks.items():
        data[name] = {**(data.get(name) or {}), **block}
    return data


def spliced(kind="plate_joint_angles", config="k", **splice):
    data = gj.new_connection("NC-1", kind, config)
    data["splice"] = {"on": True, **splice}
    return data


def ratios(data):
    results = gj.run(data, UNITS)
    return results, {c.id: c.ratio for c in results.all_checks() if c.applicable}


def forces_of(data):
    joint = gj.build(data, UNITS)
    combo = gj.combinations(data, UNITS)[-1]
    return joint, combo.forces(joint), combo.values


# -- what the user sees by default
@pytest.mark.parametrize("config", ["k", "n", "kt", "t"])
@pytest.mark.parametrize("kind", ["plate_joint_angles", "plate_joint_tee"])
def test_spliced_templates_pass(kind, config):
    data = spliced(kind, config)
    results, _ = ratios(data)
    joint = gj.build(data, UNITS)
    assert isinstance(joint, SplicedChordJoint) and joint.plate is not None
    assert results.ok, [(c.id, c.ratio) for c in results.all_checks() if c.ratio > 1]
    assert gj.has_model(joint)
    assert gj.curve_runs(data, joint) == ["chord.tension", "chord.compression"]
    assert gj.curve_runs({**data, "curves": False}, joint) == []


@pytest.mark.parametrize("support", te.SUPPORTS)
@pytest.mark.parametrize("config", ["d", "n"])
def test_seat_templates_pass(config, support):
    data = data_of("plate_joint_seat", config, seat=te.support_data(support))
    if config == "n":
        for case in data["cases"]:
            case["PM"] = "-10 kN"
    results, _ = ratios(data)
    assert isinstance(gj.build(data, UNITS), TrussSeat)
    assert results.ok, [(c.id, c.ratio) for c in results.all_checks() if c.ratio > 1]


@pytest.mark.parametrize("connection", te.CONNECTIONS)
@pytest.mark.parametrize("config", ["lower", "upper", "both"])
def test_column_templates_pass(config, connection):
    data = data_of("plate_joint_column", config, column={"connection": connection})
    if config != "lower":
        for case, p, n in zip(data["cases"], (-60.0, -45.0), (42.4, 31.8), strict=True):
            case["PR"] = f"{p} kN"
            if config == "upper":  # the chord balances its only diagonal
                case.pop("PL")
                case["PM"] = f"{n} kN"
            else:
                case["PM"] = "0 kN"
    results, _ = ratios(data)
    assert isinstance(gj.build(data, UNITS), TrussColumnGusset)
    assert results.ok, [(c.id, c.ratio) for c in results.all_checks() if c.ratio > 1]


def test_example_passes_and_its_splice_has_the_plate():
    joints = [gj.build(d, UNITS) for d in example()]
    assert isinstance(joints[0], SplicedChordJoint) and joints[0].plate is not None
    assert {type(j) for j in joints} == {SplicedChordJoint, TrussSeat, TrussColumnGusset}
    for data in example():
        assert ratios(data)[0].ok, data["name"]


def test_the_example_needs_its_plate():
    data = example()[0]
    _, plate = ratios(data)
    data["splice"]["plate"] = False
    results, alone = ratios(data)
    assert not results.ok
    assert alone["chord_splice.cut_gusset"] > 1 > plate["chord_splice.cut_gusset"]
    assert any("sin placa en las alas" in w for w in gj.warnings(gj.build(data, UNITS), data))


def test_plain_joints_are_untouched():
    for kind in gj.KINDS:
        assert type(gj.build(gj.new_connection("", kind), UNITS)) is GussetJoint
    data = gj.new_connection("", "plate_joint_hss")
    data["splice"] = {"on": True}  # a tube is spliced away from the joint
    assert type(gj.build(data, UNITS)) is GussetJoint


# -- statics by hand
def test_force_at_the_cut():
    """Chord on the left and its diagonal, about the centre of gusset and plate."""
    data = spliced()
    joint, f, v = forces_of(data)
    x = max(cut_forces(joint, f), key=lambda x: abs(x.N))
    c = math.cos(math.radians(45.0))
    # the left chord pulls to the left and its diagonal in tension adds to it
    assert abs(x.N) == pytest.approx(max(v["N0"] - v["PL"] * c, v["N0"] + v["PL"] * c, key=abs),
                                     rel=1e-6)


def test_reaction_of_a_seat():
    data = data_of("plate_joint_seat")
    joint, f, v = forces_of(data)
    r = seat_reaction(joint, f)
    c = math.cos(math.radians(45.0))
    assert r.R == pytest.approx(-v["PR"] * c, rel=1e-6)
    assert r.H == pytest.approx(-(v["PR"] * c + v["N0"]), abs=1.0)
    data["seat"]["offset"] = "50 mm"
    joint, f, _ = forces_of(data)
    moved = seat_reaction(joint, f)
    assert abs(moved.M - r.M) == pytest.approx(50.0 * r.R, rel=1e-6)


def test_share_of_the_diagonal():
    data = data_of("plate_joint_seat", seat={"offset": "50 mm", "share": 40.0})
    assert gj.build(data, UNITS).chord_share == pytest.approx(0.6)
    assert any(i.endswith("member_bending") for i in ratios(data)[1])


def test_sliding_seat_only_carries_friction():
    data = data_of("plate_joint_seat", seat={"sliding": True})
    _, balanced = ratios(data)
    assert "truss_seat.slide_friction" not in balanced  # 0.03 kN of rounding are not a force
    for case in data["cases"]:
        case["N0"] = "30 kN"
    results, pushed = ratios(data)
    assert pushed["truss_seat.slide_friction"] > 1 and not results.ok


def test_angles_against_a_column_are_from_the_chord():
    data = data_of("plate_joint_column", "both")
    data["left"]["angle"] = 30.0
    data["right"]["angle"] = 40.0
    for case in data["cases"]:
        case["PR"] = "-20 kN"
    joint, f, v = forces_of(data)
    e = edge_forces(joint.joint, f)
    low, up = math.radians(30.0), math.radians(40.0)
    assert abs(e.N) == pytest.approx(abs(
        v["PM"] + v["PL"] * math.cos(low) + v["PR"] * math.cos(up)), rel=1e-6)
    assert abs(e.V) == pytest.approx(abs(
        v["PR"] * math.sin(up) - v["PL"] * math.sin(low)), rel=1e-6)
    assert column_moment(joint, f) != 0.0


# -- layout and data
def test_tight_bolts_are_errors():
    data = spliced(pitch="1 1/2 in")
    results, r = ratios(data)
    assert not results.ok
    assert any("plate_bolt" in i and i.endswith("min_spacing") and x > 1 for i, x in r.items())
    data = data_of("plate_joint_seat", seat={"cap_width": "9 in", "plate": True, "gage": "8 in"})
    results, r = ratios(data)
    assert not results.ok and r["truss_seat.support_bolt_min_edge"] > 1


@pytest.mark.parametrize("kind, block, change, message", [
    ("plate_joint_angles", "splice", {"on": True, "slope_left": 35.0}, "30° o menos"),
    ("plate_joint_angles", "splice", {"on": True, "gap": "-5 mm"}, "no puede ser negativa"),
    ("plate_joint_seat", "seat", {"side": "gusset", "plate": False}, "necesita una placa"),
    ("plate_joint_seat", "seat", {"chord_end": "1 in"}, "pasa del extremo del cordón"),
    ("plate_joint_seat", "seat", {"sliding": True, "slot": "1/2 in"}, "más corta que el perno"),
    ("plate_joint_seat", "seat", {"friction": 1.5, "sliding": True}, "entre 0 y 1"),
    ("plate_joint_seat", "seat", {"gage": "8 in"}, "fuera de las alas"),
    ("plate_joint_column", "column", {"section": "HSS8X8X3/8"}, "perfil W"),
])
def test_bad_data_in_spanish(kind, block, change, message):
    data = data_of(kind, **{block: change})
    with pytest.raises(ValueError, match=re.escape(message)):
        gj.build(data, UNITS)


def test_asd_anchors_are_not_checked():
    data = data_of("plate_joint_seat", seat=te.support_data("concrete"))
    data["combinations"]["methods"] = ["ASD"]
    for case in data["cases"]:  # uplift
        case.update(PR="40 kN", N0="-28.3 kN")
    results, r = ratios(data)
    assert not results.ok and r["truss_seat.anchors_lrfd_only"] > 1
    data["combinations"]["methods"] = ["LRFD", "ASD"]  # the LRFD ones do check them
    assert "truss_seat.anchors_lrfd_only" not in ratios(data)[1]


def test_every_check_has_a_title_and_advice():
    for data in example():
        joint = gj.build(data, UNITS)
        extra = [data]
        if te.role(data) == "column":
            extra += [{**data, "column": {**data["column"], "connection": c}}
                      for c in te.CONNECTIONS]
        if te.role(data) == "seat" and data["seat"]["side"] == "away":
            extra += [{**data, "seat": {**data["seat"], "stiffeners": True, "offset": "4 in",
                                         "stiffener_length": "4 in"}}]
        for d in extra:
            for c in gj.run(d, UNITS).all_checks():
                assert check_title(c) != c.id, c.id
                assert ga.advice_for(c.id), c.id
        assert ga.limitations(joint) and ga.installation_notes(data, joint)


# -- report and view
@pytest.mark.parametrize("index", range(8))
def test_report(index):
    data = example()[index]
    page = gj.report_html(data, gj.run(data, UNITS), UNITS, {"name": "P"}, figures="img")
    figure = {"joint": "gj_empalme.png", "seat": "gj_asiento.png",
              "column": "gj_columna.png"}[te.role(data)]
    assert figure in page and "Fuerzas" in page
    if te.spliced(data):
        assert "NCHRP" in page and "no está en AISC" in page
    assert ("ACI 318-19" in page) == (te.block(data, "seat")["support"] == "concrete"
                                      and te.role(data) == "seat")


def test_report_in_word(tmp_path):
    data = example()[0]
    path = gj.report_docx(tmp_path / "r.docx", tmp_path, data, gj.run(data, UNITS), UNITS, {})
    assert path.stat().st_size > 20_000


@pytest.mark.parametrize("index", range(8))
def test_scene(index):
    pytest.importorskip("pyvista")
    from openfemconex.gusset_joint_scene import parts

    data = example()[index]
    joint = gj.build(data, UNITS)
    found = parts(joint)
    names = {p.name for p in found}
    assert {"cartela", "barras"} <= names
    if isinstance(joint, SplicedChordJoint):
        assert "placa de las alas" in names
    elif isinstance(joint, TrussSeat):
        assert names & {"columna", "viga de apoyo", "concreto"}
        level = [p for p in found if p.name in ("placa superior", "viga de apoyo", "concreto")]
        assert min(p.mesh.bounds[4] for p in level) < 0  # what holds it is below the node
    else:
        assert "columna" in names


def test_a_bend_leaves_its_pull_to_both_pieces():
    from openconex.connections.truss.chord_splice import chord_beyond

    data = spliced("plate_joint_tee", "k", slope_left="-6", slope_right="-6")
    joint, f, values = forces_of(data)
    right = chord_beyond(joint, f)
    # the members are balanced across the chord: only the bend is left
    pull = math.sin(math.radians(6.0)) * (f.chord.N + right.N)
    assert f.chord.V == pytest.approx(-right.V) and abs(right.V) > 1e3
    assert 2 * abs(right.V) * math.cos(math.radians(6.0)) == pytest.approx(
        abs(pull), rel=0.02), values
