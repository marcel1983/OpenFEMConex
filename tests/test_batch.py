# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Every connection of a project solved together."""

import os
from types import SimpleNamespace

import pytest
from openconex.core.checks import CheckResult
from openconex.units import Kind

from openfemconex import batch

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["OPENFEMCONEX_NO_3D"] = "1"

from openpyxl import load_workbook  # noqa: E402
from PySide6.QtCore import Qt, QThread, Signal  # noqa: E402
from PySide6.QtWidgets import QMessageBox  # noqa: E402

import openfemconex.gui.angle_splice_window as asw  # noqa: E402
import openfemconex.gui.main as main_window  # noqa: E402
from openfemconex.gui import batch_window  # noqa: E402
from openfemconex.gui.batch_window import PREFIX  # noqa: E402
from openfemconex.gui.connection_picker import TYPES  # noqa: E402
from openfemconex.gui.main import MainWindow  # noqa: E402
from openfemconex.gui.state import ProjectState  # noqa: E402
from openfemconex.gui.through_bolt_panel import ThroughBoltEditor  # noqa: E402
from openfemconex.runner import CcxError  # noqa: E402

ANGLES = "splice_double_angle"


def check(cid, demand, combo="", applicable=True):
    return CheckResult(id=cid, text_id=cid, demand=demand, capacity=1.0, kind=Kind.FORCE,
                       clause="", combo=combo, applicable=applicable)


# ---------------------------------------------------------------- combinations that govern
def test_the_largest_ratio_of_each_check_chooses_its_combination():
    combos = [("A", [check("bolt", 0.2), check("weld", 0.9), check("edge", 0.95)]),
              ("B", [check("bolt", 0.5), check("weld", 0.1), check("edge", 0.95)]),
              ("C", [check("bolt", 0.4), check("weld", 0.8), check("edge", 0.95)])]
    assert batch.governing_combinations(combos) == ["A", "B"]  # the edge is the same in all
    assert batch.governing_combinations(combos, 1) == ["A"]


def test_a_check_that_only_applies_in_one_combination_chooses_it():
    combos = [("A", [check("comp", 0.5)]), ("B", [check("comp", 0.6), check("tens", 0.1)]),
              ("C", [check("comp", 0.9, applicable=False)])]
    assert batch.governing_combinations(combos) == ["B"]
    combos[0][1].append(check("lift", 0.3))
    assert batch.governing_combinations(combos) == ["B", "A"]


def test_a_check_without_capacity(tmp_path):
    none = check("comp", 0.5).model_copy(update={"capacity": 0.0})
    combos = [("A", [check("comp", 0.5)]), ("B", [none])]
    assert batch.governing_combinations(combos) == ["B"]
    row = batch.Row(0, "a", "b", batch.NG, none.ratio)
    sheet = load_workbook(batch.write_xlsx(tmp_path / "r.xlsx", [row])).worksheets[0]
    assert sheet["D5"].value == "∞"


def test_without_differences_the_first_one_is_solved():
    assert batch.governing_combinations([("A", []), ("B", [])]) == ["A"]
    assert batch.governing_combinations([]) == []


# ---------------------------------------------------------------- window
@pytest.fixture
def window(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "_confirm_discard", lambda: True)

    def dialog(*args, **_kw):
        raise AssertionError(f"dialog: {args[1:]}")

    for name in ("warning", "information", "critical"):
        monkeypatch.setattr(QMessageBox, name, dialog)
    return w


def project(w, *kinds):
    w.state.new(kinds[0])
    for kind in kinds[1:]:
        w.state.add_connection(kind)
    for i, conn in enumerate(w.state.connections()):
        if conn["type"] == "angle_splice":  # the template has only one combination
            case = conn["cases"][0]
            w.state.set_connection(i, {
                **conn, "combinations": {"methods": ["LRFD"], "include_code": True},
                "cases": [{**case, "name": n, "type": n, "N": "150 kN"} for n in "DL"]})
    w._select_first()


def run(w, qtbot, timeout=60_000):
    w.solve_all()
    assert w.batch_running
    qtbot.waitUntil(lambda: not w.batch_running, timeout=timeout)
    return w.batch_rows()


class FakeWorker(QThread):
    """The run of CalculiX of the angle splices, without CalculiX."""

    combo_done, combo_failed = Signal(str, object), Signal(str, str)
    stage, started_combo = Signal(str), Signal(str, str)
    cancelled, curve_done, curve_failed = Signal(), Signal(object), Signal(str)
    asked: list = []
    fail: set = set()
    wait_cancel: set = set()

    def __init__(self, conn, combos, out, *_args, **_kw):
        import threading

        super().__init__()
        self.combos, self.name = combos, out.parent.name
        self.cancel = threading.Event()
        self.plan = SimpleNamespace(threads=1, runs=1)
        FakeWorker.asked.append((self.name, [c.name for c in combos]))

    def run(self):
        if self.name in self.wait_cancel:
            self.cancel.wait(20)
            self.cancelled.emit()
            return
        for c in self.combos:
            if c.name in self.fail:
                self.combo_failed.emit(c.name, "se rompió")
            else:
                side = SimpleNamespace(
                    side="empalme", results=None,
                    checks=[check("fem.check", 0.99, f"{c.name} · FEM")])
                self.combo_done.emit(c.name, [side])


@pytest.fixture
def fake(monkeypatch):
    import openfemconex.gui.angle_splice_panel as panel

    FakeWorker.asked, FakeWorker.fail, FakeWorker.wait_cancel = [], set(), set()
    name = next(n for n in vars(panel) if n.endswith("FemWorker") and n != "FemWorker")
    monkeypatch.setattr(panel, name, FakeWorker)
    monkeypatch.setattr(asw, "find_ccx", lambda *_: "ccx")
    monkeypatch.setattr(main_window.MainWindow, "_tb_combo_done",
                        lambda self, n, sides, editor=None: editor.attach_fem(n, sides))
    monkeypatch.setattr(asw.AngleSpliceWindow, "show_ang_fem", lambda *a, **k: None)
    monkeypatch.setattr(ThroughBoltEditor, "fem_sides", lambda self: [])
    return FakeWorker


def test_the_governing_combinations_go_to_calculix(window, qtbot, fake):
    project(window, ANGLES, ANGLES)
    window.show_batch()
    window.batch_dialog.limit.setValue(1)
    rows = run(window, qtbot)
    assert [r.state for r in rows] == [batch.OK, batch.OK]
    assert len(fake.asked) == 2
    for row, (_name, combos) in zip(rows, fake.asked, strict=True):
        assert combos and row.solved == len(combos) < row.total
        assert (row.ratio, row.method) == (0.99, "FEM")
    assert window.ang.combinations.only is None and window.ribbons.isEnabled()
    # nothing is solved twice
    run(window, qtbot)
    assert len(fake.asked) == 2
    window.batch_dialog.again.setChecked(True)
    run(window, qtbot)
    assert len(fake.asked) == 4


def test_only_what_changed_is_solved_again(window, qtbot, fake):
    project(window, ANGLES, ANGLES)
    run(window, qtbot)
    window.set_mode(window._mode_of(1), 1)
    window.ang.update(("name",), "otra")
    assert window.batch_rows()[1].state == batch.STALE
    assert window.batch_rows()[0].state == batch.OK
    rows = run(window, qtbot)
    assert [a[0] for a in fake.asked[2:]] == ["otra"]
    assert [r.state for r in rows] == [batch.OK, batch.OK]


def test_the_results_solved_by_hand_stay(window, qtbot, fake):
    project(window, ANGLES)
    editor = window.ang
    assert editor.calculate()
    names = [c.name for c in editor.combination_list()]
    governing = batch.governing_combinations(
        [(r.combo.name, r.checks) for r in editor.results if r.combo.name in names], 1)
    other = next(n for n in names if n not in governing)
    side = SimpleNamespace(side="empalme", results=None, checks=[check("fem.check", 0.5)])
    editor.attach_fem(other, [side])
    window.show_batch()
    window.batch_dialog.limit.setValue(1)
    run(window, qtbot)
    assert fake.asked[0][1] == [n for n in names if n in governing]
    assert {r.combo.name for r in editor.results if r.fem} == {other, *governing}


def test_a_failure_does_not_stop_the_others(window, qtbot, fake):
    project(window, ANGLES, ANGLES, ANGLES)
    conns = window.state.connections()
    window.set_mode(window._mode_of(1), 1)
    path = next(f.path for page in window.ang.PAGES.values() for f in page
                if f.key == "bolt_diameter")
    window.ang.update(path, "no es un valor")
    assert window.state.connections()[1] != conns[1]
    rows = run(window, qtbot)
    assert [r.state for r in rows] == [batch.OK, batch.ERROR, batch.OK]
    assert rows[1].note
    fake.fail = {fake.asked[0][1][0]}
    window.batch_dialog.again.setChecked(True)
    rows = run(window, qtbot)
    # a model without results could change the verdict: it is not a pass
    assert rows[0].state == batch.INCOMPLETE and "se rompió" in rows[0].note
    window.batch_dialog.again.setChecked(False)
    fake.fail, count = set(), len(fake.asked)
    rows = run(window, qtbot)
    assert rows[0].state == batch.OK and len(fake.asked) == count + 2
    assert all(len(a[1]) == 1 for a in fake.asked[count:])  # only the one that failed


def test_stop_and_go_on(window, qtbot, fake):
    project(window, ANGLES, ANGLES, ANGLES)
    names = [c["name"] for c in window.state.connections()]
    fake.wait_cancel = {names[1]}
    window.solve_all()
    assert not window.ribbons.isEnabled()
    window.undo()  # nothing changes meanwhile
    qtbot.waitUntil(lambda: len(fake.asked) == 2, timeout=30_000)
    window.stop_batch()
    qtbot.waitUntil(lambda: not window.batch_running, timeout=30_000)
    assert [r.state for r in window.batch_rows()] == [batch.OK, batch.INCOMPLETE, batch.PENDING]
    fake.wait_cancel = set()
    rows = run(window, qtbot)
    assert [r.state for r in rows] == [batch.OK] * 3
    assert [a[0] for a in fake.asked] == [names[0], names[1], names[1], names[2]]


def test_two_connections_with_the_same_folder(window, qtbot, fake):
    project(window, ANGLES, ANGLES)
    window.set_mode(window._mode_of(1), 1)
    window.ang.update(("name",), window.state.connections()[0]["name"])
    rows = run(window, qtbot)
    assert [r.state for r in rows] == [batch.OK, batch.ERROR]
    assert len(fake.asked) == 1


# ---------------------------------------------------------------- every type
def test_every_type_has_its_commands(window):
    assert set(PREFIX) == set(window.editors())
    for mode, prefix in PREFIX.items():
        assert getattr(window, prefix) is window.editors()[mode]
        assert f"{prefix}_worker" in window.WORKERS
        assert callable(getattr(window, f"solve_{prefix}"))
        assert callable(getattr(window, f"generate_{prefix}_report"))


def one_of_each():
    """A kind of every editor, and the base plate."""
    st, seen, out = ProjectState(), set(), []
    for t in TYPES:
        if t.key == "base_plate":
            continue
        i = st.add_connection(t.key)
        kind = st.connections()[i]["type"]
        if kind not in seen:
            seen.add(kind)
            out.append(t.key)
    return ["base_plate", *out]


def test_a_detail_without_model_is_complete(window, qtbot):
    """A WT that does not reach both corners of the tube has only analytic checks, and the table
    says so."""
    project(window, "moment_hss_wt")
    conn = window.state.connections()[0]
    window.state.set_connection(0, {**conn, "tee": {**conn["tee"], "length": "7 in"}})
    window._select_first()
    row, = run(window, qtbot, 60_000)
    assert row.state != batch.INCOMPLETE and "Sin modelo CalculiX" in row.note


def test_the_table_says_the_same_as_each_connection(window, qtbot, monkeypatch, tmp_path):
    def missing(*_):
        raise CcxError("sin CalculiX")

    import sys

    for name, module in list(sys.modules.items()):
        if name.startswith("openfemconex.gui") and hasattr(module, "find_ccx"):
            monkeypatch.setattr(module, "find_ccx", missing)
    project(window, *one_of_each())
    rows = run(window, qtbot, 240_000)
    assert len(rows) == 17
    for row in rows:
        mode = window._mode_of(row.index)
        assert row.state in (batch.INCOMPLETE, batch.NG), row
        assert "sin CalculiX" in row.note
        assert row.ratio is not None
        window.set_mode(mode, row.index)
        if mode != "base_plate":  # the results are there when going back to it
            text, _color = window.editors()[mode].status()
            assert f"{row.ratio:.2f}" in text and row.check in text
    # Excel
    path = window.export_batch_xlsx(str(tmp_path / "r.xlsx"))
    book = load_workbook(path)
    sheet = book.worksheets[0]
    assert [sheet.cell(r, 1).value for r in range(5, 5 + len(rows))] == [r.name for r in rows]
    assert sheet.cell(5, 4).value == pytest.approx(rows[0].ratio)
    assert book.worksheets[1].max_row == 1 + sum(len(r.combos) for r in rows)
    # reports
    window.state.save(tmp_path / "p.ocnx")
    index = window.generate_batch_reports()
    html = index.read_text(encoding="utf-8")
    assert html.count("<a href=") == len(rows) - 1  # the base plate has no report without FEM
    import re

    for link in re.findall(r'<a href="([^"]+)"', html):
        assert (index.parent / link).is_file()


def test_a_name_is_not_a_formula(tmp_path):
    rows = [batch.Row(0, "=1+1", "Placa base", batch.OK, 0.5)]
    sheet = load_workbook(batch.write_xlsx(tmp_path / "r.xlsx", rows)).worksheets[0]
    assert sheet["A5"].value == "=1+1" and sheet["A5"].data_type == "s"


# ---------------------------------------------------------------- base plate
def test_the_report_names_the_combinations_without_a_model(qtbot):
    st = ProjectState()
    study = st.study()
    names = [c.name for c, _ld in study.combinations()]
    rest = study.unsolved(names[:1])
    assert [n for n, _own in rest] == names[1:]
    assert all(own for _n, own in rest)
    checks = [(c.name, study.preliminary_checks(c, ld)) for c, ld in study.combinations()]
    assert dict(rest)[names[1]] == dict(checks)[names[1]]
    assert study.unsolved(names) == []


@pytest.mark.ccx
def test_the_same_values_as_one_by_one(window, qtbot):
    window.state.settings.fast = True
    project(window, ANGLES, "tube_joint_ty")
    window.show_batch()
    window.batch_dialog.limit.setValue(1)
    rows = run(window, qtbot, 900_000)
    assert [r.solved for r in rows] == [1, 1]
    together = [[(c.name, c.fem, c.ratio) for c in r.combos] for r in rows]
    prefixes = []
    for row in rows:  # the same combinations, by hand and from the start
        mode = window._mode_of(row.index)
        editor = window.editors()[mode]
        solved = {c.name for c in row.combos if c.fem}
        editor.forget()
        window.set_mode(mode, row.index)
        assert not editor.results
        combos = editor.combinations.combos
        for r in range(combos.rowCount()):
            item = combos.item(r, 0)
            item.setCheckState(Qt.CheckState.Checked if item.text() in solved
                               else Qt.CheckState.Unchecked)
        prefix = PREFIX[mode]
        prefixes.append(prefix)
        getattr(window, f"solve_{prefix}")()
        qtbot.waitUntil(lambda p=prefix: getattr(window, f"{p}_worker") is None,
                        timeout=900_000)
    assert len(set(prefixes)) == 2
    alone = [[(c.name, c.fem, c.ratio) for c in r.combos] for r in window.batch_rows()]
    for a, b in zip(together, alone, strict=True):
        assert [x[:2] for x in a] == [x[:2] for x in b]
        assert [x[2] for x in a] == pytest.approx([x[2] for x in b], rel=1e-3)


# ---------------------------------------------------------------- a type that needs its model
@pytest.mark.parametrize("names", [["LRFD-2"], ["LRFD-1", "LRFD-2"]])
def test_a_free_joint_is_not_accepted_without_its_model(window, qtbot, monkeypatch, names):
    from test_free_joint_checks import solved

    project(window, "free_joint")
    side = solved()[1].combos[-1].fem[0]
    asked = []

    def solve(combos):  # as if CalculiX had solved them
        for c in combos:
            asked.append(c.name)
            window.fl.attach_fem(c.name, [side])

    monkeypatch.setattr(window, "_solve_fl_fem", solve)
    monkeypatch.setattr(batch_window, "find_ccx", lambda *_: "ccx")
    if len(names) == 1:
        window.fl.combinations.combos.item(0, 0).setCheckState(Qt.CheckState.Unchecked)
    (row,) = run(window, qtbot)
    assert asked == names and row.solved == len(names)  # the ones ticked in Cargas
    assert row.state == (batch.OK if len(names) == 2 else batch.INCOMPLETE)
    assert ("sin su modelo no están verificadas" in row.note) == (len(names) == 1)
    assert 0 < row.ratio < 1
