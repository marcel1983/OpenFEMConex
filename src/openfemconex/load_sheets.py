# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Loads of any connection type in an Excel file: the template and its reading.

The template has a sheet for each connection type with the columns of its load cases. A row
is a load case of a connection; a connection that repeats in several places (joints, axes)
has a place in each row and takes the loads of all of them. The rows can also be forces
already factored: their type is then ``LRFD`` or ``ASD`` instead of D, L, W...

Two hidden rows keep the type of the sheet and the key of each column, so the titles can be
in any language and the columns in any order.

No Qt here: what each type has comes in :class:`TypeColumns`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from openconex.core.loads import LoadType, Method
from openconex.units import Kind, UnitError, UnitSystem, parse

from openfemconex.i18n import tr

__all__ = ["Column", "Entry", "FACTORED", "MEMBER", "TypeSheet", "case_rows", "is_template",
           "read_sheets", "write_template"]

MARK = "openfemconex-loads-1"
MEMBER = "member"
"""Column with the bar of a joint whose cases have the forces of several: a row for each."""
FIXED = (("name", "Conexión"), ("place", "Ubicación"), ("copy", "Copiar de"),
         ("case", "Caso"), ("type", "Tipo"))
FACTORED = tuple(m.value for m in Method)
TYPES = (*(t.value for t in LoadType), *FACTORED)
FIRST = 7
"""First row with data."""
SPARE = 200
"""Rows ready to fill in."""


@dataclass(frozen=True)
class Column:
    key: str
    label: str
    kind: Kind = Kind.FORCE


@dataclass(frozen=True)
class TypeSheet:
    """A connection type in the template."""

    kind: str
    """Key of the type in the Agregar conexión dialog."""
    title: str
    intro: str
    """What each force is and its sign."""
    columns: tuple[Column, ...]
    rows: tuple[dict[str, Any], ...] = ()
    """Cases to write: ``name``, ``case``, ``type`` and the forces with their unit."""


@dataclass
class Entry:
    """A connection read from a file."""

    kind: str
    name: str
    copy: str = ""
    places: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    custom: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    """Combinations of the places whose rows are already factored."""
    keys: set[str] = field(default_factory=set)
    """Forces with some value."""
    members: dict[str, set[str]] = field(default_factory=dict)
    """The same for each bar, in a type with several."""
    empty: list[str] = field(default_factory=list)
    """Cases without any force."""
    error: str = ""

    @property
    def factored(self) -> bool:
        return any(self.custom.values())


def case_rows(name: str, cases: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Rows of the template for a connection of the project; ``loads`` in a case has the
    forces of each bar, which go in a row of their own."""
    out = []
    for c in cases:
        row = {**{k: v for k, v in c.items() if k not in ("name", "loads")}, "name": name,
               "case": c.get("name", "")}
        out += [{**row, MEMBER: bar, **forces} for bar, forces in (c.get("loads") or {}).items()
                ] or [row]
    return out


# ---------------------------------------------------------------- writing
def write_template(path: str | Path, sheets: Sequence[TypeSheet], units: UnitSystem) -> Path:
    """Write the template, with the cases that ``sheets`` bring. Returns its path."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    book = Workbook()
    help_ = book.active
    help_.title = tr("Instrucciones")
    help_.column_dimensions["A"].width = 110
    help_.page_setup.fitToHeight = 0
    help_.sheet_properties.pageSetUpPr.fitToPage = True
    for r, line in enumerate(_instructions(), start=1):
        cell = help_.cell(r, 1, line)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        if r == 1:
            cell.font = Font(bold=True, size=14)
    head = PatternFill("solid", fgColor="DCE6F2")
    unit_fill = PatternFill("solid", fgColor="FFF6D6")
    names = {help_.title}
    for sheet in sheets:
        ws = book.create_sheet(_sheet_name(sheet.title, names))
        columns = [*(Column(k, label, Kind.DIMENSIONLESS) for k, label in FIXED),
                   *sheet.columns]
        ws.append([MARK, sheet.kind])
        ws.append([c.key for c in columns])
        for r in (1, 2):
            ws.row_dimensions[r].hidden = True
        ws.cell(3, 1, sheet.title).font = Font(bold=True, size=14)
        cell = ws.cell(4, 1, sheet.intro)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=4, end_row=4, start_column=1, end_column=max(len(columns), 9))
        ws.row_dimensions[4].height = 15 * (2 + len(sheet.intro) // 110)
        widths = {}
        for c, column in enumerate(columns, start=1):
            unit = _unit_of(column.kind, units)
            top, below = ws.cell(5, c, tr(column.label)), ws.cell(6, c, unit or None)
            top.font, top.fill = Font(bold=True), head
            below.fill = unit_fill if unit else head
            top.alignment = below.alignment = Alignment(horizontal="center", wrap_text=True)
            widths[c] = {"name": 18, "place": 14, "copy": 20, "case": 16, "type": 9,
                         MEMBER: 14}.get(column.key, 13)
            ws.column_dimensions[get_column_letter(c)].width = widths[c]
        for r, row in enumerate(sheet.rows, start=FIRST):
            for c, column in enumerate(columns, start=1):
                value = row.get(column.key)
                if value in (None, ""):
                    continue
                if column.kind is not Kind.DIMENSIONLESS:
                    value = _number(value, column.kind, units)
                cell = ws.cell(r, c, value)
                if isinstance(value, str):
                    cell.data_type = "s"
        last = FIRST + max(SPARE, len(sheet.rows) + SPARE)
        _choices(ws, DataValidation, [c.key for c in columns].index("type") + 1, FIRST, last,
                 TYPES, get_column_letter)
        for c, column in enumerate(columns, start=1):
            if column.kind is Kind.FORCE:
                _choices(ws, DataValidation, c, 6, 6, FORCE_UNITS, get_column_letter)
            elif column.kind is Kind.MOMENT:
                _choices(ws, DataValidation, c, 6, 6, MOMENT_UNITS, get_column_letter)
        ws.freeze_panes = ws.cell(FIRST, 2)
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_title_rows = "5:6"
    if len(sheets):
        book.active = 1
    path = Path(path)
    book.save(path)
    return path


FORCE_UNITS = ("N", "kN", "kgf", "tf", "lbf", "kip")
MOMENT_UNITS = ("N*mm", "kN*m", "kgf*m", "tf*m", "lbf*in", "kip*in", "kip*ft")


def _choices(ws, validation, column: int, first: int, last: int, values: Sequence[str],
             letter) -> None:
    rule = validation(type="list", formula1=f'"{",".join(values)}"', allow_blank=True)
    ws.add_data_validation(rule)
    rule.add(f"{letter(column)}{first}:{letter(column)}{last}")


def _unit_of(kind: Kind, units: UnitSystem) -> str:
    return "" if kind is Kind.DIMENSIONLESS else units.unit(kind).replace("·", "*")


def _number(value: Any, kind: Kind, units: UnitSystem) -> Any:
    """Number in the unit of the column; a text that is not a quantity stays as it is."""
    try:
        return round(parse(str(value), kind, units) / parse(f"1 {_unit_of(kind, units)}", kind), 6)
    except (UnitError, ValueError):
        return str(value)


def _sheet_name(title: str, taken: set[str]) -> str:
    base = re.sub(r"[\[\]:*?/\\']+", " ", title).strip() or "OFC"
    name, n = base[:31].strip(), 2
    while name.casefold() in {t.casefold() for t in taken}:
        tail = f" ({n})"
        name, n = base[:31 - len(tail)].strip() + tail, n + 1
    taken.add(name)
    return name


def _instructions() -> list[str]:
    return [
        tr("Cargas de las conexiones"),
        tr("Cada hoja es de un tipo de conexión y cada fila es un caso de carga de una "
           "conexión. Escriba las filas de una conexión seguidas; si deja el nombre vacío, la "
           "fila es de la conexión de arriba."),
        tr("Conexión: el nombre. Si ya existe en el proyecto, se cambian sus cargas; si no, se "
           "agrega una nueva."),
        tr("Ubicación: opcional. Sirve cuando la misma conexión se repite en varios nodos o "
           "ejes: las combinaciones se forman en cada ubicación por separado y la conexión se "
           "revisa con todas."),
        tr("Copiar de: opcional, para una conexión nueva. El nombre de una conexión del "
           "proyecto, o de una de sus plantillas, de la que toma la geometría y los materiales. "
           "Vacío: los datos iniciales del tipo."),
        tr("Tipo: D, L, Lr, S, R, W, WT o E para un caso de servicio, con el que se forman las "
           "combinaciones de ASCE 7. LRFD o ASD para fuerzas que ya son de una combinación."),
        tr("Barra: solo en los nudos libres. Cada fila tiene las fuerzas de una barra en un "
           "caso; el caso se repite en una fila por barra."),
        tr("La fila amarilla tiene la unidad de cada columna y se puede cambiar. Una celda "
           "también acepta un número con su unidad, como 12 kip."),
        tr("No borre las dos primeras filas, que están ocultas: identifican el tipo y las "
           "columnas."),
    ]


# ---------------------------------------------------------------- reading
def is_template(path: str | Path) -> bool:
    """Whether a workbook has some sheet of this template."""
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    try:
        return any(_mark(ws) for ws in book.worksheets)
    finally:
        book.close()


def _mark(ws) -> bool:
    first = next(ws.iter_rows(min_row=1, max_row=1, max_col=1, values_only=True), (None,))
    return bool(first) and first[0] == MARK


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():  # a joint typed as a number
        value = int(value)
    return str(value).strip()


def _unit_text(value: Any) -> str:
    """A unit as people write it: ``kN·m``, ``tonf-m``."""
    text = re.sub(r"\s*[·\-*]\s*", "*", _text(value))
    return re.sub(r"\bton(ne)?f\b", "tf", text, flags=re.IGNORECASE)


def _quantity(value: Any, kind: Kind, unit: str) -> str:
    """A cell as the project writes it, with its unit; empty when it has nothing."""
    if value is None or _text(value) == "":
        return ""
    if isinstance(value, bool):
        raise ValueError(str(value))
    if isinstance(value, (int, float)):
        text = f"{value:.10g}"
    else:
        text = _text(value)
        if re.fullmatch(r"[-+]?\d+,\d+", text):
            text = text.replace(",", ".")
    match = re.fullmatch(r"([-+]?[\d.]+(?:[eE][-+]?\d+)?)\s*(.*)", text)
    if match is None:
        raise ValueError(text)
    out = f"{match[1]} {_unit_text(match[2]) or unit}"
    parse(out, kind)
    return out


def read_sheets(path: str | Path, kinds: Mapping[str, Sequence[Column]]) -> list[Entry]:
    """The connections of a filled template. ``kinds``: the columns of each type. What is
    wrong in a row leaves its connection with an ``error`` that says where."""
    from openpyxl import load_workbook

    out: list[Entry] = []
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        for ws in book.worksheets:
            if _mark(ws):
                out += _read_sheet(ws.title, list(ws.iter_rows(values_only=True)), kinds)
    finally:
        book.close()
    seen: dict[str, Entry] = {}
    for entry in out:
        if seen.setdefault(entry.name, entry) is not entry:
            entry.error = entry.error or tr("la conexión {name} está en dos hojas",
                                            name=entry.name)
    return out


def _read_sheet(title: str, rows: list[tuple], kinds: Mapping[str, Sequence[Column]]
                ) -> list[Entry]:
    kind = _text(rows[0][1]) if len(rows[0]) > 1 else ""
    if len(rows) < FIRST:
        return []
    if kind not in kinds:
        raise ValueError(tr("hoja {sheet}: este programa no conoce el tipo de conexión {kind}",
                            sheet=title, kind=kind or "—"))
    keys = [_text(v) for v in rows[1]]
    if missing := {k for k, _ in FIXED} - {"copy", "place"} - set(keys):
        raise ValueError(tr("hoja {sheet}: faltan columnas de la plantilla: {names}",
                            sheet=title, names=", ".join(sorted(missing))))
    columns = {c.key: c for c in kinds[kind]}
    bars = columns.pop(MEMBER, None) is not None
    if bars and MEMBER not in keys:
        raise ValueError(tr("hoja {sheet}: faltan columnas de la plantilla: {names}",
                            sheet=title, names=MEMBER))
    units: dict[str, str] = {}
    for key, value in zip(keys, rows[5], strict=False):
        if key in columns:
            units[key] = _unit_text(value)
            try:
                parse(f"1 {units[key]}", columns[key].kind)
            except (UnitError, ValueError) as exc:
                raise ValueError(tr("hoja {sheet}: la unidad de la columna {name} no es válida: "
                                    "{unit}", sheet=title, name=tr(columns[key].label),
                                    unit=_text(value) or "—")) from exc
    entries: dict[str, Entry] = {}
    entry: Entry | None = None
    place = ""
    for r, row in enumerate(rows[FIRST - 1:], start=FIRST):
        cells = dict(zip(keys, row, strict=False))
        if not any(_text(v) for k, v in cells.items() if k):
            continue
        name = _text(cells.get("name"))
        if name:
            entry = entries.setdefault(name, Entry(kind, name))
            place = _text(cells.get("place"))
        else:
            place = _text(cells.get("place")) or place
        if entry is None:
            raise ValueError(tr("hoja {sheet}, fila {row}: falta el nombre de la conexión",
                                sheet=title, row=r))
        entry.copy = entry.copy or _text(cells.get("copy"))
        try:
            _read_row(entry, place, cells, columns, units, bars)
        except ValueError as exc:
            entry.error = entry.error or tr("hoja {sheet}, fila {row}: {error}", sheet=title,
                                            row=r, error=exc)
    for entry in entries.values():
        if len(entry.places) > 1 and "" in entry.places:
            entry.error = entry.error or tr("hoja {sheet}: a unas filas de {name} les falta la "
                                            "ubicación", sheet=title, name=entry.name)
    return list(entries.values())


def _read_row(entry: Entry, place: str, cells: Mapping[str, Any],
              columns: Mapping[str, Column], units: Mapping[str, str], bars: bool) -> None:
    typed = _text(cells.get("type"))
    kind = next((t for t in TYPES if t.casefold() == typed.casefold()), "")
    if not kind:
        raise ValueError(tr("el tipo tiene que ser uno de {names}", names=", ".join(TYPES))
                         if typed else tr("falta el tipo del caso"))
    name = _text(cells.get("case")) or (kind if kind not in FACTORED else "")
    if not name:
        raise ValueError(tr("falta el nombre de la combinación"))
    factored = kind in FACTORED
    cases = entry.places.setdefault(place, [])
    custom = entry.custom.setdefault(place, [])
    bar = _text(cells.get(MEMBER)) if bars else ""
    if bars and not bar:
        raise ValueError(tr("falta la barra a la que corresponden las fuerzas"))
    known = next((c for c in cases if c["name"] == name), None)
    if known is not None and (not bars or bar in known["loads"]):
        raise ValueError(tr("el caso {name} está repetido", name=name))
    if any(entry.places.values()) and factored != entry.factored:
        raise ValueError(tr("una conexión no puede mezclar casos de servicio con fuerzas LRFD o "
                            "ASD"))
    typed_as = "D" if factored else kind
    if known is not None and (known["type"] != typed_as or factored and not any(
            c["name"] == name and c["method"] == kind for c in custom)):
        raise ValueError(tr("el caso {name} tiene dos tipos distintos", name=name))
    forces: dict[str, Any] = {}
    for key, column in columns.items():
        try:
            value = _quantity(cells.get(key), column.kind, units.get(key, ""))
        except (UnitError, ValueError) as exc:
            raise ValueError(tr("{name} no es un número con una unidad válida: {value}",
                                name=tr(column.label), value=_text(cells.get(key)))) from exc
        if value:
            forces[key] = value
            if parse(value, column.kind):
                entry.keys.add(key)
                entry.members.setdefault(bar, set()).add(key)
    if not forces:
        label = f"{name} ({bar})" if bar else name
        entry.empty.append(f"{place}: {label}" if place else label)
    if known is not None:
        known["loads"][bar] = forces
        return
    cases.append({"name": name, "type": typed_as, **({"loads": {bar: forces}} if bars
                                                     else forces)})
    if factored:
        custom.append({"name": name, "method": kind, "factors": {name: 1.0}})
