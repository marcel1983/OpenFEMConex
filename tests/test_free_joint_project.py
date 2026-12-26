# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Free joint as a connection of the project: data, errors, loads and a solved combination."""

import copy
import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from openconex.core.loads import Method

from openfemconex import free_joint_project as fj
from openfemconex.free_joint import JointError, resolve
from openfemconex.free_joint.fem import WeldLine
from openfemconex.free_joint.shapes import GRADES, profile_of
from openfemconex.units import convert_data, display_units

SI, US = display_units("SI_kN_m"), display_units("US")
EXAMPLE = Path(__file__).parents[1] / "examples" / "nudo_libre.ocnx"


def test_new_connection_and_example_can_be_built():
    data = fj.new_connection()
    assert json.loads(json.dumps(data)) == data
    r = resolve(fj.build(data, SI))
    assert len(r.bolts) == 3 and [e.group for e in r.edges if e.size] == ["filetes"]
    example = json.loads(EXAMPLE.read_text(encoding="utf-8"))["openfemconex"]["connections"][0]
    r = resolve(fj.build(example, SI))
    assert len(r.joint.members) == 4 and r.loose() == []


def test_units_do_not_change_the_joint():
    data = fj.new_connection()
    a = resolve(fj.build(data, SI))
    b = resolve(fj.build(convert_data(data, US), US))
    for x, y in zip(a.bolts, b.bolts, strict=True):
        assert y.point == pytest.approx(x.point, abs=0.01)
    assert b.pieces["placa"].area == pytest.approx(a.pieces["placa"].area, rel=1e-3)


def test_the_error_names_the_operation_and_the_draft_stops_there():
    data = fj.new_connection()
    data["operations"][2]["x"] = "2000 mm"
    joint, found = fj.draft(data, SI)
    assert joint is not None and found.failed == 2 and "placa" in found.pieces
    assert found.error.startswith("operación 3, Pernos «pernos»: el perno 1 cae fuera")
    assert "viga.web" not in found.error
    with pytest.raises(JointError, match="operación 3"):
        fj.build(data, SI)
    data["operations"][1]["thickness"] = ""
    found = fj.draft(data, SI)[1]
    assert found.failed == 1 and "falta el espesor" in found.error


@pytest.mark.parametrize("change, text", [
    ({"section": "W999"}, "barra «viga»: no se encontró el perfil"),
    ({"length": "x"}, "valor no válido"), ({"azimuth": "nan"}, "valor no válido"),
    ({"grade": "?"}, "acero desconocido")])
def test_a_bar_without_valid_data(change, text):
    data = fj.new_connection()
    data["members"][1].update(change)
    joint, found = fj.draft(data, SI)
    assert joint is None and text in found.error


def test_loose_pieces_are_named_as_the_user_reads_them():
    data = fj.new_connection()
    del data["operations"][2:]
    with pytest.raises(JointError, match="viga: alma"):
        fj.build(data, SI)


def test_bolts_take_their_pieces_in_any_order():
    data = fj.new_connection()
    a = resolve(fj.build(data, SI)).bolts
    data["operations"][2]["pieces"].reverse()
    b = resolve(fj.build(data, SI)).bolts
    assert {x.pieces for x in a} == {("placa", "viga.web")} or \
        {x.pieces for x in a} == {("viga.web", "placa")}
    assert set(b[0].pieces) == set(a[0].pieces) and len(b[0].planes) == 1
    assert b[0].planes[0] == pytest.approx(a[0].planes[0], abs=0.05)


def test_orientation_and_turn():
    row = fj.new_operation("Plate", "p", plane="yz", angle=90.0)
    plate = fj._operation(0, row, SI)
    assert plate.u == pytest.approx((0, 0, 1)) and plate.v == pytest.approx((0, -1, 0))
    row = fj.new_operation("Plate", "p", plane="free", u="1, 1, 0", v="0, 0, 2")
    assert fj._operation(0, row, SI).u == (1.0, 1.0, 0.0)
    row["u"] = "1, 1"
    with pytest.raises(fj.OperationError, match="tres números"):
        fj._operation(0, row, SI)


def test_grid_of_bolts():
    row = fj.new_operation("Bolts", "b", pieces=["p", "q"], columns=2, rows=2, gage="100 mm",
                           pitch="80 mm")
    assert sorted(fj._operation(0, row, SI).points) == [(-50, -40), (-50, 40), (50, -40), (50, 40)]
    row["rows"] = 1.5
    with pytest.raises(fj.OperationError, match="número entero"):
        fj._operation(0, row, SI)


def test_rename_follows_every_reference():
    data = fj.new_connection()
    fj.rename(data, "viga", "V-1")
    data["members"][1]["name"] = "V-1"
    fj.build(data, SI)
    assert data["operations"][2]["pieces"] == ["placa", "V-1.web"]
    assert "V-1" in data["cases"][0]["loads"]


def test_stiffeners_touch_web_and_flanges():
    data = fj.new_connection()
    data["operations"] += fj.stiffeners(data, "columna", SI)
    r = resolve(fj.build(data, SI))
    names = [n for n in r.pieces if n.startswith("rigidizador")]
    assert len(names) == 2
    for n in names:
        assert sorted(e.to for e in r.edges if e.piece == n) == \
            ["columna.bottom", "columna.top", "columna.web"]


def test_combinations_and_balance():
    data = fj.new_connection()
    data["combinations"]["methods"] = ["LRFD", "ASD"]
    combos = {c.name: c for c in fj.combinations(data, SI)}
    assert combos["LRFD-2"].forces["viga"].Vz == pytest.approx(-94e3)
    assert {c.method for c in combos.values()} == {Method.LRFD, Method.ASD}
    joint = fj.build(data, SI)
    b = fj.balance(joint, combos["LRFD-2"])
    assert b.force == pytest.approx([0, 0, -94e3]) and not b.given and not b.unbalanced
    assert b.moment == pytest.approx([0, 94e3 * 230, 0])
    # what the column takes: along its axis x, up, and about its y axis
    for case, V in zip(data["cases"], (25, 40), strict=True):
        case["loads"]["columna"] = {"N": f"{V} kN", "My": f"{-V * 0.23} kN*m"}
    axes = joint.member("columna").axes()
    sign = float(axes[1] @ [0, 1, 0])
    for case in data["cases"]:
        value = float(case["loads"]["columna"]["My"].split()[0])
        case["loads"]["columna"]["My"] = f"{sign * value} kN*m"
    b = fj.balance(joint, fj.combinations(data, SI)[1])
    assert b.given and not b.unbalanced
    # its own axial force goes past the node: it is a load, not a part of the balance
    data["cases"][1]["loads"]["columna"]["N"] = "-900 kN"
    assert not fj.balance(joint, fj.combinations(data, SI)[1]).unbalanced
    data["cases"][1]["loads"]["columna"]["My"] = "30 kN*m"
    assert fj.balance(joint, fj.combinations(data, SI)[1]).unbalanced
    joint.member("columna").ends = "fixed"  # now it is the reaction along the column
    data["cases"][1]["loads"]["columna"]["My"] = f"{-sign * 9.2} kN*m"
    assert fj.balance(joint, fj.combinations(data, SI)[1]).unbalanced


def test_forces_that_a_bar_does_not_bring_are_ignored():
    data = fj.new_connection()
    data["cases"][0]["loads"]["viga"]["Vy"] = "7 kN"
    assert fj.combinations(data, SI)[0].forces["viga"].Vy == 0.0
    data["cases"][0]["loads"]["viga"]["Vz"] = "7 m"
    with pytest.raises(ValueError, match="caso D, viga, Vz"):
        fj.combinations(data, SI)


def test_weld_peak_is_a_mean_over_a_tenth():
    n = 40
    forces = np.zeros((n, 3))
    forces[:, 2] = 1000.0
    forces[0, 2] = 5000.0
    w = WeldLine("s", "a", "b", np.arange(n), np.full(n, 10.0), forces, np.zeros(n), np.zeros(n),
                 np.zeros(n), np.array([1.0, 0, 0]), 6.0, 482.6)
    assert fj.weld_peak(w) == pytest.approx((5000 + 3 * 1000) / 40)


def seated() -> dict:
    """The new connection with the beam on a seat angle, and a tube slotted onto a plate."""
    data = fj.new_connection()
    column, beam = data["members"]
    face = f"{column['name']}.top"
    half = profile_of(column["section"]).depth / 2
    data["operations"] += [
        fj.new_operation("Shape", "asiento", section="L6X4X1/2", grade="ASTM A36",
                         length="150 mm", along="+y", up="-z", x=f"{half} mm",
                         z=f"{-profile_of(beam['section']).depth / 2} mm"),
        fj.new_operation("Weld", "soldadura", piece="asiento", to=face, size="8 mm",
                         length="100 mm", start="10 mm"),
    ]
    return data


def test_a_length_of_a_shape_and_a_partial_weld():
    data = seated()
    r = resolve(fj.build(data, SI))
    shape, weld = r.joint.operations[-2:]
    assert (weld.start, weld.length) == (pytest.approx(10), pytest.approx(100))
    assert np.cross(shape.v, shape.u) == pytest.approx([1, 0, 0])  # the seat goes to the beam
    assert ("asiento.leg_y", "viga.bottom") in [(b, a) if a > b else (a, b)
                                                for a, b in r.touching()]
    assert fj.piece_label("asiento.leg_z") == "asiento: ala en z"
    assert fj.walls(data["operations"][-2]) == ["asiento.leg_z", "asiento.leg_y"]
    assert fj.body_names(data) == ["columna", "viga", "asiento"]
    assert fj.body_names(data, len(data["operations"]) - 2) == ["columna", "viga"]
    again = resolve(fj.build(convert_data(data, US), US))
    assert again.pieces["asiento.leg_z"].area == pytest.approx(
        r.pieces["asiento.leg_z"].area, rel=1e-3)


def test_a_fitting_turns_about_its_length():
    data = seated()
    row = data["operations"][-2]
    row["angle"] = 90
    shape = fj.draft({**data, "operations": data["operations"][:-1]}, SI)[0].operations[-1]
    assert shape.u == pytest.approx((0, 1, 0)) and shape.v == pytest.approx((-1, 0, 0))
    row.update(along="+z", angle=0)
    with pytest.raises(JointError, match="a lo largo de él"):
        fj.build(data, SI)


def test_a_slotted_tube():
    data = fj.new_connection()
    data["members"].append(fj.new_member("tubo", section="HSS4X4X1/4", grade=GRADES["HSS"],
                                         length="900 mm"))
    data["operations"] = [
        fj.new_operation("Plate", "cartela", thickness="12 mm", width="500 mm", height="200 mm",
                         x=f"{profile_of('W12X65').depth / 2 + 250} mm"),
        fj.new_operation("Weld", "filetes", piece="cartela", to="columna.top"),
        fj.new_operation("Cut", member="tubo", mode="plane", x="400 mm"),
        fj.new_operation("Slot", member="tubo", to="cartela", length="250 mm"),
        fj.new_operation("Weld", "ranura", piece="tubo", to="cartela", size="5 mm")]
    del data["members"][1]  # the beam
    r = resolve(fj.build(data, SI))
    assert len([e for e in r.edges if e.group == "ranura"]) == 4 and r.loose() == []
    assert fj.walls(data["members"][1])[0] == "tubo.face_zp"
    assert fj.piece_label("tubo.face_yp") == "tubo: cara +y"
    data["operations"][3]["to"] = ""
    with pytest.raises(JointError, match="elija la placa"):
        fj.build(data, SI)


@pytest.mark.ccx
@pytest.mark.skipif(shutil.which("ccx") is None, reason="needs CalculiX")
def test_solved_combination_and_its_picture(tmp_path):
    pv = pytest.importorskip("pyvista")
    data = fj.new_connection()
    joint, combo = fj.build(data, SI), fj.combinations(data, SI)[1]
    started = []
    (side,) = fj.solve_combination(joint, combo, tmp_path, fast=True, threads=2,
                                   started=lambda *a: started.append(a))
    assert side.results.converged and started[0][0] == "LRFD-2"
    ratios = {c.id.removeprefix("free_joint."): c.ratio for c in side.checks}
    assert ratios["bolt_shear.pernos"] == pytest.approx(0.36, abs=0.03)
    assert max(ratios.values()) < 1 and "block_shear.pernos|placa" in ratios
    rows = fj.result_rows(side)
    shear = [v for _, what, v, _ in rows if what == "Corte en el perno"]
    assert shear == pytest.approx([94e3 / 3] * 3, rel=0.03)
    grid = pv.read(side.vtu)
    assert set(grid.point_data) == {"U", "von_Mises", "PEEQ"}
    assert set(np.unique(grid.cell_data["part"])) == {1, 2, 4}
    # the same data: the solution is not repeated
    texts: list[str] = []
    fj.solve_combination(joint, copy.deepcopy(combo), tmp_path, fast=True, progress=texts.append)
    assert any("reutiliza" in t for t in texts)
    empty = fj.Combination("0", Method.LRFD)
    assert fj.solve_combination(joint, empty, tmp_path) == []
