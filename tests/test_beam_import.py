# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Simple shear connections from the beam forces of ETABS and SAP2000."""

import os

import pytest
from openconex.core.shapes import aisc_shapes
from openconex.io.csi import Table
from openconex.units import Kind, parse
from openpyxl import Workbook

from openfemconex import beam_import, shear_tab_project
from openfemconex.beam_import import COMBINATIONS, connection_of, groups, read_beams
from openfemconex.units import display_units

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from PySide6.QtCore import Qt  # noqa: E402

UNITS = display_units("SI_kN_m")

POINTS = {"1": (0, 0, 0), "2": (0, 0, 4), "3": (9, 0, 0), "4": (9, 0, 4), "5": (0, 6, 4),
          "6": (9, 6, 4), "7": (3, 0, 4), "8": (3, 6, 4), "9": (3, 8, 4), "10": (0, 0, 8)}
"""Coordinates in metres."""
FRAMES = {  # joints, section, released ends, load kN/m
    "C1": ("1", "2", "W14X90", None, 0), "C1b": ("2", "10", "W12X53", None, 0),
    "C2": ("3", "4", "W14X90", None, 0), "B1": ("2", "4", "W18X50", (1, 1), 10),
    "G1": ("5", "6", "W24X76", (0, 0), 10), "B2": ("8", "7", "W16X26", (1, 1), 20),
    "B3": ("8", "9", "W16X26", (1, 0), 5)}
"""B2 arrives inside B1 and G1, which are not divided there; B3 has a free end."""
ANGLES = {"C2": 90}
CASES = (("DEAD", "LinStatic", 1.0, 10.0), ("LIVE", "LinStatic", 2.0, -4.0),
         ("COMB1", "Combination", 4.4, 5.6))
"""Name, type, factor of the uniform load and axial force (tension positive)."""


def table(name, columns, units, rows):
    return Table(name, columns, units, [dict(zip(columns, r, strict=True)) for r in rows])


def forces(frame, moment=0.0):
    """Rows of case, type, station, P, V2, M3 of a beam with a uniform load."""
    i, j, _, _, w = FRAMES[frame]
    L = sum((a - b) ** 2 for a, b in zip(POINTS[i], POINTS[j], strict=True)) ** 0.5
    for case, kind, factor, P in CASES:
        q = w * factor
        for x in (0.0, L / 4, L / 2, L):
            yield case, kind, x, P, q * (x - L / 2), q * x * (L - x) / 2 - moment


def sap(releases=True):
    beams = [f for f in FRAMES if f[0] != "C"]
    tables = [
        table("Joint Coordinates", ["Joint", "XorR", "Y", "Z"], ["", "m", "m", "m"],
              [(k, *v) for k, v in POINTS.items()]),
        table("Connectivity - Frame", ["Frame", "JointI", "JointJ"], [""] * 3,
              [(k, *v[:2]) for k, v in FRAMES.items()]),
        table("Frame Section Assignments", ["Frame", "AnalSect"], [""] * 2,
              [(k, v[2]) for k, v in FRAMES.items()]),
        table("Frame Section Properties 01 - General", ["SectionName", "Material", "Shape"],
              [""] * 3, [(s, "A992Fy50", "I/Wide Flange") for s in {
                  v[2] for v in FRAMES.values()}]),
        table("Frame Local Axes Assignments 1 - Typical", ["Frame", "Angle"], ["", "Degrees"],
              list(ANGLES.items())),
        table("Load Case Definitions", ["Case", "DesignType"], [""] * 2,
              [("DEAD", "Dead"), ("LIVE", "Live")]),
        table("Element Forces - Frames", ["Frame", "Station", "OutputCase", "CaseType",
                                          "StepType", "P", "V2", "M3"],
              ["", "m", "", "", "", "KN", "KN", "KN-m"],
              [(f, x, c, k, None, P, V, M) for f in beams
               for c, k, x, P, V, M in forces(f, 50.0 if f == "G1" else 0.0)])]
    if releases:
        tables.append(table("Frame Release Assignments 1 - General", ["Frame", "M3I", "M3J"],
                            [""] * 3, [(f, *("Yes" if r else "No" for r in FRAMES[f][3]))
                                       for f in beams]))
    return {t.name: t for t in tables}


def etabs():
    def objects(kind, column):
        return table(f"{kind} Object Connectivity",
                     ["Unique Name", "Story", column, "UniquePtI", "UniquePtJ"], [""] * 5,
                     [(k, "Story1", k.lower(), *v[:2]) for k, v in FRAMES.items()
                      if (k[0] == "C") == (kind == "Column")])

    beams = [f for f in FRAMES if f[0] != "C"]
    tables = [
        table("Point Object Connectivity", ["UniqueName", "X", "Y", "Z"], ["", "m", "m", "m"],
              [(k, *v) for k, v in POINTS.items()]),
        objects("Beam", "BeamBay"), objects("Column", "ColumnBay"),
        table("Frame Assignments - Section Properties",
              ["UniqueName", "Shape", "Section Property"], [""] * 3,
              [(k, "Steel I/Wide Flange", v[2]) for k, v in FRAMES.items()]),
        table("Frame Assignments - Local Axes", ["UniqueName", "Angle"], ["", "deg"],
              list(ANGLES.items())),
        table("Frame Section Property Definitions - Summary", ["Name", "Material", "Shape"],
              [""] * 3, [(s, "A992Fy50", "Steel I/Wide Flange") for s in {
                  v[2] for v in FRAMES.values()}]),
        table("Load Pattern Definitions", ["Name", "Type"], [""] * 2,
              [("DEAD", "Dead"), ("LIVE", "Live")]),
        table("Frame Assignments - Releases and Partial Fixity", ["UniqueName", "M3I", "M3J"],
              [""] * 3, [(f, *("Yes" if r else "No" for r in FRAMES[f][3])) for f in beams]),
        table("Element Forces - Beams", ["Story", "Beam", "Unique Name", "Output Case",
                                         "Case Type", "Step Type", "Station", "P", "V2", "M3"],
              ["", "", "", "", "", "", "m", "kN", "kN", "kN-m"],
              [("Story1", f.lower(), f, c, k, None, x, P, V, M) for f in beams
               for c, k, x, P, V, M in forces(f, 50.0 if f == "G1" else 0.0)])]
    return {t.name: t for t in tables}


def save(tables, path):
    book = Workbook()
    book.remove(book.active)
    for n, t in enumerate(tables.values()):
        ws = book.create_sheet(f"T{n}")
        for row in ([f"TABLE:  {t.name}"], t.columns, t.units,
                    *(list(r.values()) for r in t.rows)):
            ws.append(row)
    book.save(path)
    return path


def kN(value):
    return parse(f"{value} kN", Kind.FORCE)


@pytest.mark.parametrize("program", [sap, etabs])
def test_the_ends_their_supports_and_their_forces(program):
    model = read_beams(program())
    ends = {(e.frame, e.end): e for e in model.data.ends}
    assert set(ends) == {("B1", "I"), ("B1", "J"), ("B2", "I"), ("B2", "J"), ("B3", "I")}
    found = {k: (e.support.frame, e.kind, e.element) for k, e in ends.items()}
    assert found == {("B1", "I"): ("C1", "column", "flange"),  # the column below, not C1b
                     ("B1", "J"): ("C2", "column", "web"),
                     ("B2", "I"): ("G1", "girder", "web"),
                     ("B2", "J"): ("B1", "girder", "web"),
                     ("B3", "I"): ("G1", "girder", "web")}
    for key, V in ((("B1", "I"), 45), (("B1", "J"), 45), (("B2", "I"), 60), (("B2", "J"), 60)):
        dead, live = (ends[key].forces[c] for c in ("DEAD", "LIVE"))
        assert (dead.V, live.V) == pytest.approx((kN(V), kN(2 * V)))  # down at both ends
        assert (dead.P, live.P) == pytest.approx((kN(-10), kN(4)))  # compression positive
    assert ends["B1", "I"].length == pytest.approx(9000)
    dead = next(c for c in model.checks if c.case == "DEAD")
    assert dead.ok and dead.error == pytest.approx(0, abs=1e-9)
    assert dead.V == pytest.approx(kN(2 * 45 + 2 * 60 + 5))
    if program is etabs:
        assert ends["B1", "I"].label == "b1 Story1-I"


def test_without_releases_the_ends_without_moment_count():
    model = read_beams(sap(releases=False))
    assert {(e.frame, e.end) for e in model.data.ends} == {
        ("B1", "I"), ("B1", "J"), ("B2", "I"), ("B2", "J"), ("B3", "I")}
    assert any("Frame Releases" in n for n in model.notes)


def test_a_wrong_table_fails_the_balance_of_the_beam():
    tables = sap()
    for row in tables["Element Forces - Frames"].rows:
        if row["Frame"] == "B2" and row["OutputCase"] == "LIVE":
            row["V2"] = abs(row["V2"])  # a table pasted without its signs
    checks = {c.case: c for c in read_beams(tables).checks}
    assert checks["DEAD"].ok and not checks["LIVE"].ok
    assert checks["LIVE"].error_at == "B2"


def test_missing_tables_are_named():
    tables = sap()
    del tables["Joint Coordinates"]
    with pytest.raises(ValueError, match="Joint Coordinates"):
        read_beams(tables)
    with pytest.raises(ValueError, match="Element Forces - Beams"):
        read_beams({k: v for k, v in etabs().items() if "Forces" not in k})


def test_equal_ends_make_one_connection_with_the_loads_of_each():
    model = read_beams(sap())
    found = {g.name: g for g in groups(model, options={"methods": ["LRFD"]}, units=UNITS)}
    assert set(found) == {"VC-W18X50-W14X90 ala", "VC-W18X50-W14X90 alma", "VC-W16X26-W24X76",
                          "VC-W16X26-W18X50"}
    both = found["VC-W16X26-W24X76"]
    assert both.ends == ["B2-I", "B3-I"] and not both.error
    assert both.count < both.total  # the light end cannot govern
    assert both.extremes["V"] == pytest.approx(kN(1.2 * 60 + 1.6 * 120))
    assert parse(both.span and f"{both.span} mm", Kind.LENGTH) == pytest.approx(6000)
    assert any("Luces" in n for n in both.notes)
    single = groups(model, separate=True, units=UNITS)
    assert [g.name for g in single] == ["VC-B1-I", "VC-B1-J", "VC-B2-I", "VC-B2-J", "VC-B3-I"]
    factored = groups(model, source=COMBINATIONS, separate=True, units=UNITS)[0]
    assert [(c["name"], c["type"]) for c in factored.cases] == [("COMB1", "D")]
    assert factored.count == 1 and factored.extremes["V"] == pytest.approx(kN(45 * 4.4))


def test_leaving_out_combinations_keeps_the_worst_ones():
    from types import SimpleNamespace

    import numpy as np

    combo = SimpleNamespace(method="LRFD", seismic=False, overstrength=False,
                            allowable_increase=1.0)
    totals = np.array([(0, 100), (50, 80), (-50, 80), (20, 70), (60, 10), (0, -5), (0, 100)])
    assert beam_import._covering(totals, [combo] * 7) == [0, 1, 2, 4, 5]


@pytest.mark.parametrize("configuration", ["", "double_angle", "end_plate", "extended"])
def test_the_connection_fits_the_new_sections(configuration):
    pattern = shear_tab_project.new_connection("VC-1", configuration)
    if configuration == "extended":
        pattern["configuration"] = "extended"
    for group in groups(read_beams(etabs()), units=UNITS):
        data = connection_of(group, pattern, UNITS)
        st = shear_tab_project.build(data, UNITS)
        assert (st.beam.name, st.support.name) == (group.beam, group.support)
        assert st.span == pytest.approx(group.span)
        failed = {c.id for c in shear_tab_project.geometry_checks(st)
                  if c.applicable and c.ratio > 1.0 + 1e-6}
        assert not failed & {"shear_tab.plate_fit_top", "shear_tab.plate_fit_bottom",
                             "shear_tab.cope_depth", "shear_tab.cope_length",
                             "shear_tab.angle_length_min", "shear_tab.plate_length_min"}, group.name
        assert (st.cope is not None) == (group.support_kind == "girder")


def test_a_column_that_cannot_be_used_says_why():
    tables = sap()
    for row in tables["Frame Section Assignments"].rows:
        if row["Frame"] == "C2":
            row["AnalSect"] = "COL40X40"
    tables["Frame Section Properties 01 - General"].rows.append(
        {"SectionName": "COL40X40", "Material": "4000Psi", "Shape": "Rectangular"})
    wrong = [g for g in groups(read_beams(tables), units=UNITS) if g.error]
    assert [g.ends for g in wrong] == [["B1-J"]] and "COL40X40" in wrong[0].error
    assert aisc_shapes().get("W14X90")


# ---------------------------------------------------------------- the preview
@pytest.fixture
def window(qtbot, monkeypatch, tmp_path):
    from openfemconex.gui.main import MainWindow

    monkeypatch.setattr("openfemconex.gui.import_plan.templates_dir", lambda: tmp_path)
    window = MainWindow()
    qtbot.addWidget(window)
    return window


def preview(window, path):
    from openfemconex.gui.import_dialog import ImportDialog

    dialog = ImportDialog(window.state, window._type_loads())
    assert dialog.open(path), dialog.message.text()
    return dialog


def test_the_beams_of_a_file_are_added_to_the_project(window, tmp_path):
    from openfemconex.gui.import_dialog import BEAMS

    dialog = preview(window, save(etabs(), tmp_path / "m.xlsx"))
    assert dialog.beams and len(dialog.selected()) == 4
    assert dialog.sums.columnCount() == 9 and dialog.sums.rowCount() == 3
    assert {dialog.sums.item(r, 8).text() for r in range(3)} == {"Igual"}
    dialog.pattern.setCurrentIndex(dialog.pattern.findText("Corte simple con ángulo doble",
                                                           Qt.MatchFlag.MatchStartsWith))
    dialog.refresh()
    before = len(window.state.connections())
    window.add_imported(dialog.selected())
    added = window.state.connections()[before:]
    assert [c["configuration"] for c in added] == ["double_angle"] * 4
    assert not any("revisar la geometría" in n for i in dialog.items for n in i.notes)
    for c in added:
        shear_tab_project.combinations(c, window.state.units)
    window.undo()
    assert len(window.state.connections()) == before
    assert dialog.what.currentData() == BEAMS


def test_a_file_with_bases_and_beams_gives_both(window, tmp_path):
    from openfemconex.gui.import_dialog import BASES, BEAMS

    tables = sap()
    for t in (table("Joint Restraint Assignments", ["Joint", "U1", "U2", "U3", "R1", "R2", "R3"],
                    [""] * 7, [(j, *["Yes"] * 6) for j in ("1", "3")]),
              table("Joint Reactions", ["Joint", "OutputCase", "CaseType", "StepType", "F1",
                                        "F2", "F3", "M1", "M2", "M3"],
                    ["", "", "", "", "KN", "KN", "KN", "KN-m", "KN-m", "KN-m"],
                    [(j, "DEAD", "LinStatic", None, 0, 0, 45, 0, 0, 0) for j in ("1", "3")])):
        tables[t.name] = t
    links = tables["Connectivity - Frame"]
    middle = [[(a + b) / 2 for a, b in zip(*(POINTS[r[k]] for k in ("JointI", "JointJ")),
                                           strict=True)] for r in links.rows]
    tables[links.name] = table(
        links.name, [*links.columns, "CentroidX", "CentroidY", "CentroidZ"],
        [*links.units, "m", "m", "m"],
        [(*r.values(), *m) for r, m in zip(links.rows, middle, strict=True)])
    dialog = preview(window, save(tables, tmp_path / "m.xlsx"))
    assert set(dialog.models) == {BASES, BEAMS} and not dialog.beams
    assert all(i.base for i in dialog.items) and dialog.items
    dialog.what.setCurrentIndex(1)
    dialog._show_model()
    assert dialog.items and not any(i.base for i in dialog.items)
    assert not dialog.table.isColumnHidden(8) and dialog.table.isColumnHidden(9)
