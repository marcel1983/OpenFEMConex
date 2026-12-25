# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Every connection of a project solved together: which combinations go to CalculiX, the
table of results, its Excel summary and the index of the reports. No Qt here; the window
that runs it is :mod:`openfemconex.gui.batch_window`.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from html import escape
from math import isfinite
from pathlib import Path
from urllib.parse import quote

from openconex.core.checks import CheckResult

from openfemconex.i18n import language, tr
from openfemconex.report import _CSS, check_title, combo_text
from openfemconex.verdict import passes, source, utilization, worst

__all__ = ["DEFAULT_LIMIT", "ComboRow", "Row", "combo_row", "governing_combinations",
           "render_index", "write_xlsx"]

DEFAULT_LIMIT = 3
"""Combinations of each connection that go to CalculiX, at most."""

PENDING = "Sin resolver"
STALE = "Desactualizada"
RUNNING = "Resolviendo"
OK = "Cumple"
NG = "No cumple"
INCOMPLETE = "Incompleta"
ERROR = "Error"

NO_CAPACITY = 1e9
"""Ratio of a check without capacity, to compare it with the others."""
CLOSE = 0.999
"""A combination this close to the largest ratio of a check covers it too."""


def governing_combinations(combos: Iterable[tuple[str, Sequence[CheckResult]]],
                           limit: int = DEFAULT_LIMIT) -> list[str]:
    """Names of the combinations that give the largest ratio of some check, from the
    largest ratio to the smallest, ``limit`` at most.

    ``combos``: name and analytic checks of each load combination. A check with the same
    ratio in all of them (a dimension) does not choose any.
    """
    ratios: dict[str, dict[str, float]] = {}
    names: list[str] = []
    for name, checks in combos:
        names.append(name)
        for c in checks:
            if c.applicable:
                own = ratios.setdefault(c.id, {})
                own[name] = max(own.get(name, 0.0), min(utilization(c), NO_CAPACITY))
    peaks = []
    for own in ratios.values():
        top = max(own, key=own.__getitem__)
        if len(own) < len(names) or own[top] - min(own.values()) > 1e-6 * abs(own[top]):
            peaks.append((own[top], top, own))
    peaks.sort(key=lambda p: -p[0])
    chosen: list[str] = []
    for value, top, own in peaks:
        if len(chosen) >= limit:
            break
        if not any(own.get(name, 0.0) >= CLOSE * value for name in chosen):
            chosen.append(top)
    return chosen or names[:1]


@dataclass
class ComboRow:
    """One combination (or another group of checks) of a connection."""

    name: str
    check: str
    ratio: float | None
    method: str
    fem: bool
    ok: bool


def combo_row(name: str, fem: list[CheckResult], analytic: list[CheckResult],
              solved: bool) -> ComboRow:
    every = analytic + fem
    top = worst(every)
    return ComboRow(combo_text(name), check_title(top) if top else "",
                    top.ratio if top else None, tr(source(top, fem)) if top else "", solved,
                    passes(every))


@dataclass
class Row:
    """One connection in the table of results."""

    index: int
    name: str
    kind: str
    """Name of its type, in the language of the interface."""
    state: str = PENDING
    """Spanish; translated when shown."""
    ratio: float | None = None
    check: str = ""
    combo: str = ""
    method: str = ""
    solved: int = 0
    """Load combinations with a CalculiX model."""
    total: int = 0
    note: str = ""
    combos: list[ComboRow] = field(default_factory=list)

    @property
    def fem(self) -> str:
        return tr("{n} de {total}", n=self.solved, total=self.total) if self.total else ""


HEADS = ("Conexión", "Tipo", "Estado", "Ratio", "Verificación que gobierna", "Combinación",
         "Método", "Combinaciones con CalculiX", "Nota")
COMBO_HEADS = ("Conexión", "Combinación", "Verificación que gobierna", "Ratio", "Método",
               "CalculiX", "Estado")
FILLS = {OK: "D8F0DE", NG: "F8D3D7", ERROR: "F8D3D7", INCOMPLETE: "FBE7CC", STALE: "FBE7CC"}


def write_xlsx(path: str | Path, rows: Sequence[Row], project: str = "") -> Path:
    """Summary of the project in Excel: a sheet with a row for each connection and another
    one with every combination."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    book = Workbook()

    def fill(sheet, first: int, heads: Sequence[str], lines: list[list], widths, state: int,
             ratio: int, states: list[str]) -> None:
        for c, head in enumerate(heads, 1):
            cell = sheet.cell(first, c, tr(head, "column"))
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="E4E8EE")
            cell.alignment = Alignment(wrap_text=True, vertical="center")
        for r, line in enumerate(lines, first + 1):
            for c, value in enumerate(line, 1):
                if isinstance(value, float) and not isfinite(value):
                    value = "∞"  # no capacity; Excel has no such number
                cell = sheet.cell(r, c, value)
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                if isinstance(value, str):
                    cell.data_type = "s"  # a name that starts with "=" is not a formula
            sheet.cell(r, ratio).number_format = "0.00"
            color = FILLS.get(states[r - first - 1])
            if color:
                sheet.cell(r, state).fill = PatternFill("solid", fgColor=color)
        for c, width in enumerate(widths, 1):
            sheet.column_dimensions[get_column_letter(c)].width = width
        sheet.freeze_panes = sheet.cell(first + 1, 1)
        sheet.auto_filter.ref = (f"A{first}:{get_column_letter(len(heads))}"
                                 f"{first + max(len(lines), 1)}")
        sheet.print_title_rows = f"{first}:{first}"
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToHeight = 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True

    sheet = book.active
    sheet.title = tr("Resumen")
    title = sheet.cell(1, 1, tr("Resumen de conexiones") + (f": {project}" if project else ""))
    title.data_type, title.font = "s", Font(bold=True, size=14)
    sheet.cell(2, 1, _intro())
    fill(sheet, 4, HEADS,
         [[r.name, r.kind, tr(r.state), r.ratio, r.check, r.combo, r.method, r.fem, r.note]
          for r in rows], (16, 34, 15, 8, 46, 22, 11, 16, 60), 3, 4, [r.state for r in rows])
    lines = [(r.name, c) for r in rows for c in r.combos]
    fill(book.create_sheet(tr("Combinaciones")), 1, COMBO_HEADS,
         [[name, c.name, c.check, c.ratio, c.method, tr("Sí") if c.fem else tr("No"),
           tr(OK if c.ok else NG)] for name, c in lines], (16, 26, 50, 8, 11, 10, 13), 7, 4,
         [OK if c.ok else NG for _name, c in lines])
    path = Path(path)
    book.save(path)
    return path


def _intro() -> str:
    return tr("Fecha: {date}. En cada verificación rige la mayor razón entre el cálculo "
              "analítico y CalculiX.", date=dt.date.today().isoformat())


def render_index(rows: Sequence[Row], links: dict[int, Path], root: Path,
                 project: str = "") -> str:
    """HTML page that gathers the reports: the table of results with a link to each one.
    ``links``: report of each connection by index, inside ``root``."""
    css = {OK: "ok", NG: "ng", ERROR: "ng"}
    title = tr("Reportes de las conexiones") + (f": {project}" if project else "")
    body = []
    for r in rows:
        name = escape(r.name)
        if r.index in links:
            href = quote(links[r.index].relative_to(root).as_posix())
            name = f'<a href="{href}">{name}</a>'
        ratio = "—" if r.ratio is None else f"{r.ratio:.2f}"
        cells = [name, escape(r.kind),
                 f'<span class="{css.get(r.state, "na")}">{escape(tr(r.state))}</span>',
                 ratio, escape(r.check), escape(r.combo), escape(r.method), escape(r.fem),
                 escape(r.note)]
        body.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    head = "".join(f"<th>{escape(tr(h, 'column'))}</th>" for h in HEADS)
    return (f"<!doctype html><html lang='{language()}'><head><meta charset='utf-8'>"
            f"<title>{escape(title)}</title><style>{_CSS}body{{max-width:1300px}}</style></head>"
            f"<body><h1>{escape(title)}</h1><p>{escape(_intro())}</p><table><thead><tr>{head}"
            f"</tr></thead><tbody>{''.join(body)}</tbody></table></body></html>")
