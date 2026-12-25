# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Connections from Excel: the tables of ETABS and SAP2000, and the template of loads."""

import copy
import os

import numpy as np
import pytest
from openconex.core.loads import LoadType
from openconex.io.csi import Table
from openconex.units import Kind, parse
from openpyxl import Workbook, load_workbook

from openfemconex import load_sheets
from openfemconex import support_import as si
from openfemconex.load_cases import load_combinations, merge_places
from openfemconex.units import display_units

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openfemconex.gui import import_plan  # noqa: E402
from openfemconex.gui.connection_picker import TYPES  # noqa: E402
from openfemconex.gui.import_dialog import ImportDialog  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402

UNITS = display_units("SI_kN_m")
YES, NO = ["Yes"] * 6, ["Yes"] * 3 + ["No"] * 3


def table(name, columns, units, rows):
    return Table(name, columns, units, [dict(zip(columns, r, strict=True)) for r in rows])


def sap(reactions=None, sections=(("W14X90", "A992Fy50", "I/Wide Flange", 356, 369, 18, 11.2),),
        columns=("W14X90",) * 3, restraints=(YES, YES, YES), angles=(0, 0, 0), base=True):
    """Tables of SAP2000 with a column on each joint."""
    joints = [str(i + 1) for i in range(len(columns))]
    if reactions is None:
        reactions = [[j, c, "LinStatic", None, *f] for j in joints for c, f in (
            ("DEAD", (1, 2, 100, 3, 4, 0)), ("LIVE", (0, 0, 50, 0, 0, 0)),
            ("WX", (10, 0, 5 * int(j), 0, -20, 0)))]
    out = [
        table("Joint Coordinates", ["Joint", "GlobalX", "GlobalY", "GlobalZ"],
              ["", "m", "m", "m"], [[j, int(j) * 6, 0, 0] for j in joints]),
        table("Joint Restraint Assignments", ["Joint", "U1", "U2", "U3", "R1", "R2", "R3"],
              [""] * 7, [[j, *r] for j, r in zip(joints, restraints, strict=True)]),
        table("Load Case Definitions", ["Case", "Type", "DesignType"], [""] * 3,
              [["DEAD", "LinStatic", "Dead"], ["LIVE", "LinStatic", "Live"],
               ["WX", "LinStatic", "Wind"], ["SX", "LinStatic", "Quake"],
               ["NX", "LinStatic", "Notional"]]),
        table("Joint Reactions", ["Joint", "OutputCase", "CaseType", "StepType", "F1", "F2",
                                  "F3", "M1", "M2", "M3"],
              ["", "", "", "", "KN", "KN", "KN", "KN-m", "KN-m", "KN-m"], reactions),
        table("Connectivity - Frame", ["Frame", "JointI", "JointJ", "CentroidX", "CentroidY",
                                       "CentroidZ"], ["", "", "", "m", "m", "m"],
              [[f"C{j}", j, f"T{j}", int(j) * 6, 0, 2] for j in joints]),
        table("Frame Section Assignments", ["Frame", "AnalSect"], ["", ""],
              [[f"C{j}", s] for j, s in zip(joints, columns, strict=True)]),
        table("Frame Local Axes Assignments 1 - Typical", ["Frame", "Angle"], ["", "Degrees"],
              [[f"C{j}", a] for j, a in zip(joints, angles, strict=True)]),
        table("Frame Section Properties 01 - General",
              ["SectionName", "Material", "Shape", "t3", "t2", "tf", "tw"],
              ["", "", "", "mm", "mm", "mm", "mm"], [list(s) for s in sections])]
    if base:
        total = {}
        for row in reactions:
            if row[3] is None:
                total[row[1]] = np.add(total.get(row[1], np.zeros(3)), row[4:7])
        out.append(table("Base Reactions", ["OutputCase", "CaseType", "StepType", "GlobalFX",
                                            "GlobalFY", "GlobalFZ"],
                         ["", "", "", "KN", "KN", "KN"],
                         [[c, "LinStatic", None, *map(float, f)] for c, f in total.items()]))
    return {t.name: t for t in out}


def write(path, tables):
    book = Workbook()
    book.remove(book.active)
    for i, t in enumerate(tables.values()):
        ws = book.create_sheet(f"T{i}")
        ws.append([f"TABLE:  {t.name}"])
        ws.append(t.columns)
        ws.append([u or "Text" for u in t.units])
        for row in t.rows:
            ws.append([row[c] for c in t.columns])
    book.save(path)
    return path


def force(case, key):
    return parse(case[key], Kind.MOMENT if key[0] == "M" else Kind.FORCE) / (
        1e6 if key[0] == "M" else 1e3) if key in case else 0.0


# ---------------------------------------------------------------- ETABS and SAP2000
def test_equal_bases_make_one_connection_combined_joint_by_joint():
    model = si.read_model(sap())
    assert all(s.ok for s in model.sums) and len(model.sums) == 3
    (base,) = si.bases(model, units=UNITS, reduce=False)
    assert base.joints == ["1", "2", "3"] and base.fixed and base.grade == "ASTM A992"
    assert [c["name"] for c in base.cases][:3] == ["1: DEAD", "1: LIVE", "1: WX"]
    single = si.bases(model, units=UNITS, separate=True)
    assert [b.joints for b in single] == [["1"], ["2"], ["3"]]
    assert base.count == sum(b.count for b in single)
    for c in base.combinations["custom"]:
        assert len({n.split(":")[0] for n in c["factors"]}) == 1  # never two joints
    for key in "PTVM":
        assert base.extremes[key] == pytest.approx(max(b.extremes[key] for b in single))


def test_the_load_on_the_plate_is_the_opposite_of_the_reaction_in_the_column_axes():
    reactions = [["1", "DEAD", "LinStatic", None, 1, 2, 100, 3, 4, 0]]
    (flat,) = si.bases(si.read_model(sap(reactions, columns=("W14X90",), restraints=(YES,),
                                         angles=(0,))), units=UNITS)
    case = flat.cases[0]
    assert [force(case, k) for k in ("P", "V", "M", "V_weak", "M_weak")] == pytest.approx(
        [100, -1, -4, -2, -3])
    model = si.read_model(sap(reactions, columns=("W14X90",), restraints=(YES,), angles=(90,)))
    (turned,) = si.bases(model, units=UNITS)
    # the local axis 2 is now the global Y, and 3 the global -X
    assert [force(turned.cases[0], k) for k in ("P", "V", "M", "V_weak", "M_weak")
            ] == pytest.approx([100, -2, 3, 1, -4])
    assert model.sums[0].ok  # the sum goes back to the global axes


def test_a_support_missing_in_the_tables_shows_in_the_sum():
    tables = sap()
    rows = tables["Joint Restraint Assignments"].rows
    del rows[-1]  # a spring is not a restraint
    model = si.read_model(tables)
    assert not any(s.ok for s in model.sums if s.case != "none")
    assert all(s.model is None for s in si.read_model(sap(base=False)).sums)


def test_sections_and_supports_split_the_groups():
    sections = (("W14X90", "A992Fy50", "I/Wide Flange", 356, 369, 18, 11.2),
                ("HSS6X6X.375", "A500GrC", "Box/Tube", 152.4, 152.4, 8.9, 8.9),
                ("ARMADA", "S355", "I/Wide Flange", 400, 300, 20, 12),
                ("C30X30", "4000Psi", "Concrete Rectangular", 300, 300, 0, 0))
    names = ("W14X90", "W14X90", "HSS6X6X.375", "ARMADA", "C30X30")
    model = si.read_model(sap(sections=sections, columns=names, angles=(0,) * 5,
                              restraints=(YES, NO, YES, YES, YES)))
    found = {b.name: b for b in si.bases(model, units=UNITS)}
    assert set(found) == {"PB-W14X90 empotrada", "PB-W14X90 articulada", "PB-HSS6X6X.375",
                          "PB-ARMADA", "PB-C30X30"}
    assert found["PB-HSS6X6X.375"].column == "HSS6X6X3/8"
    assert found["PB-HSS6X6X.375"].grade == "ASTM A500 Gr. C (rectangular)"
    built = found["PB-ARMADA"]
    assert built.column["d"] == "400 mm" and built.column["grade"] == "ASTM A992"
    assert "S355" in built.notes[0]
    assert "no es una columna de acero" in found["PB-C30X30"].error


def test_seismic_cases_ask_for_sds():
    rows = [["1", c, "LinStatic", None, 5, 0, 100, 0, 0, 0] for c in ("DEAD", "SX")]
    model = si.read_model(sap(rows, columns=("W14X90",), restraints=(YES,), angles=(0,)))
    assert "S_DS" in si.bases(model, units=UNITS)[0].error
    (base,) = si.bases(model, units=UNITS, options={"SDS": 0.0})
    assert not base.error and base.count > 2


def test_steps_spectra_and_envelopes():
    etabs = {t.name: t for t in (
        table("Point Object Connectivity", ["UniqueName", "X", "Y", "Z"], ["", "m", "m", "m"],
              [["1", 0, 0, 0], ["3", 0, 0, 3]]),
        table("Joint Assignments - Restraints",
              ["UniqueName", "UX", "UY", "UZ", "RX", "RY", "RZ"], [""] * 7, [["1", *YES]]),
        table("Joint Reactions", ["Unique Name", "Output Case", "Case Type", "Step Type",
                                  "Step Number", "FX", "FY", "FZ", "MX", "MY", "MZ"],
              ["", "", "", "", "", "tonf", "tonf", "tonf", "tonf-m", "tonf-m", "tonf-m"],
              [["1", "Dead", "LinStatic", None, None, 0, 0, 10, 0, 0, 0],
               ["1", "EX", "LinStatic", "Step By Step", 1, 3, 0, -1, 0, 5, 0],
               ["1", "EX", "LinStatic", "Step By Step", 2, 2, 0, -2, 0, 9, 0],
               ["1", "SPX", "LinRespSpec", "Max", None, 4, 1, 6, 2, 8, 0],
               ["1", "ENV", "Combination", "Max", None, 1, 0, 30, 0, 2, 0],
               ["1", "ENV", "Combination", "Min", None, -4, 0, -7, 0, -1, 0]]),
        table("Column Object Connectivity", ["Unique Name", "UniquePtI", "UniquePtJ"],
              [""] * 3, [["10", "1", "3"]]),
        table("Frame Assignments - Section Properties",
              ["UniqueName", "Shape", "Section Property"], [""] * 3,
              [["10", "Steel I/Wide Flange", "W14X90"]]),
        table("Frame Section Property Definitions - Summary", ["Name", "Material", "Shape"],
              [""] * 3, [["W14X90", "A992Fy50", "Steel I/Wide Flange"]]),
        table("Load Pattern Definitions", ["Name", "Type"], ["", ""],
              [["Dead", "Dead"], ["EX", "Seismic"]]),
        table("Load Case Definitions - Linear Static", ["Name", "Load Name", "Design Type"],
              [""] * 3, [["Dead", "Dead", "Program Determined"],
                         ["EX", "EX", "Program Determined"]]))}
    model = si.read_model(etabs)
    assert si.case_names(model, si.CASES) == ["Dead", "SPX (Max)", "EX (1)", "EX (2)"]
    (base,) = si.bases(model, units=UNITS, options={"SDS": 0.0})
    assert {c["name"]: c["type"] for c in base.cases} == {
        "Dead": "D", "SPX (Max)": "E", "EX (1)": "E", "EX (2)": "E"}
    assert si.case_names(model, si.COMBINATIONS) == ["ENV (Max)"]
    (base,) = si.bases(model, units=UNITS, source=si.COMBINATIONS, method="ASD")
    top, bottom = base.cases
    assert force(top, "P") == pytest.approx(30 * 9.80665, rel=1e-4)
    assert force(bottom, "P") == pytest.approx(-7 * 9.80665, rel=1e-4)
    for case in base.cases:  # the largest shear and moment go with both axial forces
        assert abs(force(case, "V")) == pytest.approx(4 * 9.80665, rel=1e-4)
        assert abs(force(case, "M")) == pytest.approx(2 * 9.80665, rel=1e-4)
    assert {c["method"] for c in base.combinations["custom"]} == {"ASD"}
    assert base.combinations["include_code"] is False


def test_only_combinations_covered_by_others_are_left_out():
    rng = np.random.default_rng(3)
    rows = [[str(j + 1), c, "LinStatic", None, *rng.normal(0, 30, 2), rng.normal(80, 90),
             *rng.normal(0, 40, 2), 0] for j in range(12) for c in ("DEAD", "LIVE", "WX")]
    model = si.read_model(sap(rows, columns=("W14X90",) * 12, restraints=(YES,) * 12,
                              angles=(0,) * 12))
    (full,) = si.bases(model, units=UNITS, reduce=False)
    (short,) = si.bases(model, units=UNITS)
    assert 0 < short.count < full.count
    assert short.extremes["P"] == full.extremes["P"] and short.extremes["T"] == full.extremes["T"]
    every = np.abs(si._totals(full.cases, load_combinations(full.cases, full.combinations)))
    P = si._totals(full.cases, load_combinations(full.cases, full.combinations))[:, 0]
    kept = si._totals(short.cases, load_combinations(short.cases, short.combinations))
    for row, p in zip(every, P, strict=True):
        cover = kept[(np.abs(kept[:, 1:]) >= row[1:] - 1).all(axis=1), 0]
        assert cover.max() >= p - 1 and cover.min() <= p + 1


def test_the_plate_keeps_its_distances_to_the_column():
    from openfemconex.gui.state import TEMPLATE

    (base,) = si.bases(si.read_model(sap()), units=UNITS)
    pattern = {k: copy.deepcopy(TEMPLATE[k]) for k in ("base_plate", "cases", "combinations")}
    same = si.project_of(base, pattern, UNITS, fit=False)["base_plate"]
    assert (same["N"], same["column"]) == ("560 mm", "W14X90")
    bp = si.project_of(base, pattern, UNITS)["base_plate"]
    N, f = parse(bp["N"], Kind.LENGTH), parse(bp["f"], Kind.LENGTH)
    assert N / 2 - f == pytest.approx(60) and N >= 560 + 355.6 - 323.0
    assert pattern["base_plate"]["N"] == "560 mm"


def test_what_is_wrong_in_a_file_is_said_in_spanish(tmp_path):
    tables = sap()
    del tables["Joint Reactions"]
    with pytest.raises(ValueError, match="faltan estas tablas.*Joint Reactions"):
        si.read_model(tables)
    book = Workbook()
    book.save(tmp_path / "x.xlsx")
    with pytest.raises(ValueError, match="no tiene tablas"):
        si.read_model(tmp_path / "x.xlsx")


# ---------------------------------------------------------------- places
def test_places_do_not_mix():
    cases = [{"name": "D", "type": "D", "V": "1 kN"}, {"name": "L", "type": "L", "V": "2 kN"}]
    one = merge_places({"": cases}, {"methods": ["LRFD"]})
    assert one == (cases, {"methods": ["LRFD"]})
    merged, options = merge_places({"A": cases, "B": cases}, {"methods": ["LRFD"]})
    assert len(load_combinations(merged, options)) == 2 * len(load_combinations(cases, {}))


# ---------------------------------------------------------------- the template
@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(import_plan, "templates_dir", lambda: tmp_path / "plantillas")
    w = MainWindow()
    w._confirm_discard = lambda: True
    qtbot.addWidget(w)
    w.state.new()
    yield w


def test_every_type_has_its_sheet_and_comes_back(window, tmp_path):
    loads = window._type_loads()
    assert set(loads) == {t.key for t in TYPES if t.available}
    path = window.make_loads_template(str(tmp_path / "t.xlsx"), list(loads))
    book = load_workbook(path)
    assert len(book.worksheets) == len(loads) + 1
    for ws in book.worksheets[1:]:
        key = ws["B1"].value
        keys = [c.value for c in ws[2]]
        for r, case in ((load_sheets.FIRST, "D"), (load_sheets.FIRST + 1, "L")):
            ws.cell(r, 1, f"N {key}")
            ws.cell(r, keys.index("case") + 1, case)
            ws.cell(r, keys.index("type") + 1, case)
            ws.cell(r, 7 if key == "free_joint" else 6, 12.5)
            if key == "free_joint":
                ws.cell(r, 6, window.state._new_connection(key, [])["members"][0]["name"])
    book.save(path)
    dialog = ImportDialog(window.state, loads)
    assert dialog.open(path)
    assert not [i.error for i in dialog.items if i.error]
    news = dialog.selected()
    assert len(news) == len(loads)
    for item in news:
        first = loads[next(k for k in loads if item.name == f"N {k}")].forces[0]
        case = item.data["cases"][1]
        forces = next(iter(case["loads"].values())) if "loads" in case else case
        assert parse(forces[first.key], first.kind) == pytest.approx(
            12.5 * parse(f"1 {window.state.units.unit(first.kind)}", first.kind))
        assert item.count > 0


def test_the_template_adds_changes_and_undoes_as_one_change(window, tmp_path):
    state = window.state
    state.add_connection("shear_tab")
    before = copy.deepcopy(state.data)
    path = window.make_loads_template(str(tmp_path / "t.xlsx"), ["base_plate", "shear_tab"])
    dialog = ImportDialog(state, window._type_loads())
    assert dialog.open(path)
    assert [i.unchanged for i in dialog.items] == [True, True] and not dialog.selected()
    book = load_workbook(path)
    ws = book.worksheets[2]
    keys = [c.value for c in ws[2]]
    ws.cell(6, keys.index("V") + 1, "tonf")
    r = load_sheets.FIRST
    ws.cell(r, keys.index("V") + 1, 10)
    ws.cell(r, keys.index("Nc") + 1, 3)  # not for a shear tab on a flange
    rows = [("CS-9", "Eje A", "CS-1", "U1", "LRFD", 5), (None, None, None, "U2", "LRFD", 7),
            (None, "Eje B", None, "U1", "LRFD", "80 kN")]
    for n, (name, place, source, case, kind, V) in enumerate(rows, start=r + 2):
        for key, value in (("name", name), ("place", place), ("copy", source), ("case", case),
                           ("type", kind), ("V", V)):
            ws.cell(n, keys.index(key) + 1, value)
    book.save(path)
    state.data["openfemconex"]["connections"][0]["plate"]["thickness"] = "13 mm"
    state._record()
    dialog = ImportDialog(state, window._type_loads())
    dialog.open(path)
    by = {i.name: i for i in dialog.items}
    assert "N columna" in by["CS-1"].notes[0]
    steps = len(state._undo)
    window.add_imported(dialog.selected())
    assert len(state._undo) == steps + 1
    old, new = state.connections()
    assert old["cases"][0]["V"] == "10 tf" and new["name"] == "CS-9"
    assert new["plate"] == old["plate"] and new["plate"]["thickness"] == "13 mm"
    combos = load_combinations(new["cases"], new["combinations"])
    assert [c.name for c in combos] == ["Eje A: U1", "Eje A: U2", "Eje B: U1"]
    assert window.mode == "shear_tab"
    window.undo()
    window.undo()
    assert state.data["base_plate"] == before["base_plate"] and len(state.connections()) == 1


def test_a_free_joint_has_a_row_for_each_bar(window, tmp_path):
    state = window.state
    state.add_connection("free_joint")
    joint = state.connections()[0]
    path = window.make_loads_template(str(tmp_path / "t.xlsx"), ["free_joint"])
    dialog = ImportDialog(state, window._type_loads())
    assert dialog.open(path)
    assert dialog.items[0].unchanged, dialog.items[0]
    book = load_workbook(path)
    ws = book.worksheets[1]
    keys = [c.value for c in ws[2]]
    rows = sum(len(c["loads"]) for c in joint["cases"])
    bars = [m["name"] for m in joint["members"]]
    for n, bar in enumerate(bars[:2], start=load_sheets.FIRST + rows):
        for key, value in (("name", "NL-9"), ("case", "U1"), ("type", "LRFD"), ("member", bar),
                           ("N", 10 * n)):
            ws.cell(n, keys.index(key) + 1, value)
    for key, value in (("name", "NL-8"), ("case", "D"), ("type", "D"), ("member", "otra"),
                       ("N", 1)):
        ws.cell(load_sheets.FIRST + rows + 2, keys.index(key) + 1, value)
    book.save(path)
    dialog.open(path)
    assert "otra" in dialog.items[2].error
    (new,) = dialog.selected()
    (case,) = new.data["cases"]
    first = load_sheets.FIRST + rows
    assert {b: f["N"] for b, f in case["loads"].items()} == {
        bars[0]: f"{10 * first} kN", bars[1]: f"{10 * (first + 1)} kN"}
    from openfemconex import free_joint_project as fj

    (combo,) = fj.combinations(new.data, state.units)
    assert combo.forces[bars[0]].N == pytest.approx(1e4 * first)


def test_mistakes_in_the_rows_say_where(window, tmp_path):
    path = window.make_loads_template(str(tmp_path / "t.xlsx"), ["shear_tab"])
    ws = (book := load_workbook(path)).worksheets[1]
    keys = [c.value for c in ws[2]]
    rows = [("A", "D", "X", 1), ("B", "D", "D", "doce"), ("C", "D", "D", 1),
            ("C", "U1", "LRFD", 1), ("E", "D", "D", 1), ("E", "D", "D", 2), ("F", "D", "D", 4)]
    for n, row in enumerate(rows, start=load_sheets.FIRST):
        for key, value in zip(("name", "case", "type", "V"), row, strict=True):
            ws.cell(n, keys.index(key) + 1, value)
    ws.cell(load_sheets.FIRST + 6, keys.index("copy") + 1, "no existe")
    book.save(path)
    dialog = ImportDialog(window.state, window._type_loads())
    dialog.open(path)
    errors = {i.name: i.error for i in dialog.items}
    assert "fila 7" in errors["A"] and "D, L" in errors["A"]
    assert "fila 8" in errors["B"] and "doce" in errors["B"]
    assert "mezclar" in errors["C"] and "repetido" in errors["E"]
    assert "no existe" in errors["F"] and not dialog.ok.isEnabled()


# ---------------------------------------------------------------- the preview
def test_preview_of_a_model(window, tmp_path):
    state = window.state
    path = write(tmp_path / "sap.xlsx", sap(columns=("W14X90", "W14X90", "W12X96"), sections=(
        ("W14X90", "A992Fy50", "I/Wide Flange", 356, 369, 18, 11.2),
        ("W12X96", "A992Fy50", "I/Wide Flange", 323, 310, 22.9, 14))))
    dialog = ImportDialog(state, window._type_loads())
    assert dialog.open(path)
    assert [(i.name, i.where, i.notes) for i in dialog.items][1] == ("PB-W12X96", "3", [])
    assert dialog.sums.item(0, 7).text() == "Igual"
    dialog.separate.setChecked(True)
    assert [i.name for i in dialog.items] == ["PB-1", "PB-2", "PB-3"]
    dialog.separate.setChecked(False)
    dialog.table.item(0, 0).setText("Zapata A")
    dialog.table.item(1, 0).setCheckState(dialog.table.item(1, 0).checkState().Unchecked)
    dialog.method.setCurrentText("ASD")
    dialog.refresh()  # the name and the mark stay
    (item,) = dialog.selected()
    assert item.name == "Zapata A"
    window.add_imported([item])
    assert window.mode == "base_plate" and state.base_name(state.active) == "Zapata A"
    assert state.valid, state.error
    assert {c.method.value for c, _ in state.study().combinations()} == {"ASD"}
    window.undo()
    assert state.base_indexes() == [-1]


def test_case_types_of_the_template_are_those_of_the_program():
    assert load_sheets.TYPES == (*(t.value for t in LoadType), "LRFD", "ASD")
