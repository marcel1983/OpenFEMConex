# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Drawings of the connections of a project: a DXF file for each one and a PDF with every
sheet. The connections go by their index in the project: -1 is the first base plate and the
others, their place in ``connections``."""

from __future__ import annotations

import copy
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from openfemconex import base_plates
from openfemconex.drawing.base import base_plate
from openfemconex.drawing.describe import DESCRIBERS, describe
from openfemconex.drawing.detail import Detail, document
from openfemconex.drawing.sheet import Format
from openfemconex.units import display_units

__all__ = ["FIRST", "Drawings", "can_draw", "detail_of", "export", "file_name", "indexes",
           "name_of"]

FIRST = 501
"""Number of the first sheet: S-501, of the details of structures."""

Tree = dict[str, Any]


def _connections(data: Tree) -> list[Tree]:
    return (data.get("openfemconex") or {}).get("connections") or []


def indexes(data: Tree) -> list[int]:
    """Every connection of the project, in the order of its tree."""
    first = [-1] if base_plates.TYPE in data else []
    return first + list(range(len(_connections(data))))


def _kind(data: Tree, index: int) -> str:
    return base_plates.TYPE if index < 0 else str(_connections(data)[index].get("type"))


def can_draw(data: Tree, index: int) -> bool:
    """Whether the type of the connection has a drawing."""
    kind = _kind(data, index)
    return kind == base_plates.TYPE or kind in DESCRIBERS


def name_of(data: Tree, index: int) -> str:
    if _kind(data, index) == base_plates.TYPE:
        return base_plates.name_of(data, index)
    return str(_connections(data)[index].get("name") or "").strip()


def detail_of(data: Tree, index: int) -> Detail:
    """What the drawing of a connection shows, with the title block of the project."""
    info = data.get("info") or {}
    if _kind(data, index) == base_plates.TYPE:
        out = base_plate(base_plates.tree(data, index))
    else:
        out = describe(copy.deepcopy(_connections(data)[index]),
                       display_units(info.get("units") or "SI_kN_m"))
    out.info = {key: str(info.get(source) or "") for key, source in (
        ("project", "name"), ("number", "number"), ("client", "client"),
        ("revision", "revision"), ("engineer", "engineer"), ("date", "date"))}
    return out


@dataclass
class Drawings:
    """The files written and what could not be drawn."""

    files: list[Path] = field(default_factory=list)
    pdf: Path | None = None
    sheets: int = 0
    failed: dict[int, str] = field(default_factory=dict)
    """Reason by the index of the connection."""
    pending: dict[int, list[str]] = field(default_factory=dict)
    """Data to be defined of each connection."""


def file_name(name: str, first: int, last: int) -> str:
    """«S-501_S-502_PB-1.dxf», without the characters that a file cannot have."""
    clean = re.sub(r"[^\w.-]+", "_", name).strip("_.") or "conexion"
    number = f"S-{first}" if first == last else f"S-{first}_S-{last}"
    return f"{number}_{clean}.dxf"


def export(data: Tree, chosen: Iterable[int], folder: str | Path, imperial: bool = False,
           first: int = FIRST, pdf: str = "",
           progress: Callable[[int, str], bool] | None = None) -> Drawings:
    """Write the drawings of the connections ``chosen`` in ``folder``.

    ``pdf``: name of the file with all the sheets; empty for none (it needs Qt).
    ``progress`` receives how many are done and the name of the next one, and stops the work
    when it returns False.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    fmt = Format(imperial)
    out, docs = Drawings(), []
    number = first
    for done, index in enumerate(chosen):
        name = name_of(data, index)
        if progress is not None and not progress(done, name):
            break
        try:
            detail = detail_of(data, index)
            doc = document(detail, fmt, number)
        except Exception as exc:  # data that cannot be drawn: the others still go out
            out.failed[index] = str(exc).split("\n")[0] or type(exc).__name__
            continue
        sheets = len(doc.layouts) - 1  # without the model
        path = folder / file_name(detail.name or name, number, number + sheets - 1)
        doc.saveas(path)
        out.files.append(path)
        out.pending[index] = detail.missing
        out.sheets += sheets
        number += sheets
        docs.append(doc)
    if pdf and docs:
        from openfemconex.drawing.plot import write_pdf

        out.pdf = folder / pdf
        write_pdf(docs, out.pdf)
    return out
