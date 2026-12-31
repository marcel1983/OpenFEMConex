# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Templates of the user: a connection saved with its data and loads, to start others.

A template is a JSON file (``.ocnt``) in the folder of the user. It holds the entry of the
connection as it is in the project, whatever its type: nothing here depends on the fields
of a type. The base plate also takes the blocks of the project that belong to it (loads,
materials, sections and the additions of OpenFEMConex).
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from openconex.io.project import FORMAT_VERSION

from openfemconex import base_plates
from openfemconex.extras import KEY

__all__ = ["EXTENSION", "Template", "TemplateError", "connection_kind", "free_name",
           "from_project", "load", "load_all", "save"]

EXTENSION = ".ocnt"
VERSION = 1
BASE_PLATE = "base_plate"
SHEAR_KINDS = {"through_plate": "shear_through_plate", "single_angle": "shear_single_angle_hss",
               "double_angle": "shear_double_angle", "end_plate": "shear_end_plate",
               "bent_plate": "shear_bent_plate", "seated": "shear_seat",
               "stiffened_seat": "shear_stiffened_seat",
               "bolted_stiffened_seat": "shear_stiffened_seat_bolted"}
"""Configuration of a simple shear connection -> key of the dialog."""


class TemplateError(ValueError):
    """The file is not a template this version can read."""


@dataclass
class Template:
    name: str
    data: dict[str, Any]
    """The entry of the connection, or the blocks of the project of a base plate."""
    base_plate: bool = False
    units: str = ""
    """Unit system of the project it was saved from."""
    path: Path | None = field(default=None, compare=False)

    @property
    def kind(self) -> str:
        """Key of the Agregar conexión dialog, for the picture."""
        return BASE_PLATE if self.base_plate else connection_kind(self.data)


def connection_kind(data: dict[str, Any]) -> str:
    """Key of the Agregar conexión dialog (and of its picture) of a project entry."""
    from openfemconex import (
        angle_splice_project,
        beam_on_column_project,
        bracing_project,
        chevron_project,
        column_on_beam_project,
        embedded_plate_project,
        end_plate_project,
        gusset_joint_project,
        hss_joint_project,
        hss_moment_project,
        hss_splice_project,
        shear_tab_project,
        splice_project,
        truss_project,
        welded_moment,
    )

    kind = str(data.get("type") or "")
    if kind == shear_tab_project.TYPE:
        key = SHEAR_KINDS.get(str(data.get("configuration") or ""), kind)
        on_tube = data.get("support_kind") == "hss_column" and \
            ("seat" in key or key in (kind, "shear_double_angle"))
        return f"{key}_hss" if on_tube else key
    if kind == end_plate_project.TYPE:
        return welded_moment.kind(data)
    for module in (angle_splice_project, beam_on_column_project, bracing_project,
                   chevron_project, column_on_beam_project, embedded_plate_project,
                   gusset_joint_project, hss_joint_project, hss_moment_project,
                   hss_splice_project, splice_project, truss_project):
        if kind == module.TYPE:
            return module.kind_of(data)
    return kind


def free_name(name: str, taken: set[str]) -> str:
    """``name`` when nobody uses it; otherwise the next one: "AR-1" gives "AR-2".

    Only the number after the prefix changes, so a text after it is kept.
    """
    if name and name not in taken:
        return name
    match = re.match(r"([^\W\d]+-)(\d+)(.*)$", name, re.DOTALL)
    if match:
        prefix, number, tail = match[1], int(match[2]), match[3]
        used = {int(m[1]) for t in taken
                if (m := re.match(re.escape(prefix) + r"(\d+)", t)) is not None}
        while number in used:
            number += 1
        return f"{prefix}{number:0{len(match[2])}d}{tail}"
    n = 2
    while f"{name} ({n})" in taken:
        n += 1
    return f"{name} ({n})"


def from_project(data: dict[str, Any], index: int, name: str) -> Template:
    """Template of connection ``index`` of a project tree (-1: the base plate)."""
    units = str((data.get("info") or {}).get("units") or "")
    if base_plates.exists(data, index):
        data, index = base_plates.tree(data, index), -1
    ext = data.get(KEY) or {}
    if index >= 0:
        return Template(name, copy.deepcopy(ext["connections"][index]), units=units)
    blocks = {k: copy.deepcopy(v) for k, v in data.items()
              if k not in ("format_version", "info", KEY)}
    own = {k: copy.deepcopy(v) for k, v in ext.items() if k != "connections"}
    if own:
        blocks[KEY] = own
    return Template(name, blocks, base_plate=True, units=units)


def save(template: Template, folder: Path, overwrite: bool = False) -> Path:
    """Write the template in ``folder``. ``FileExistsError`` when its name is in use."""
    stem = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", template.name).strip(" .")
    if not stem:
        raise TemplateError("la plantilla necesita un nombre")
    folder.mkdir(parents=True, exist_ok=True)
    # the "_" keeps names that Windows reserves (CON, NUL...) usable
    if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", stem.split(".")[0]):
        stem = f"_{stem}"
    path = folder / f"{stem}{EXTENSION}"
    if path.exists() and not overwrite:
        raise FileExistsError(path)
    text = json.dumps({"openfemconex_template": VERSION, "format_version": FORMAT_VERSION,
                       "name": template.name, "base_plate": template.base_plate,
                       "units": template.units,
                       "data": template.data}, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")
    template.path = path
    return path


def load(path: Path) -> Template:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        version = raw["openfemconex_template"]
        data = raw["data"]
        base = bool(raw.get("base_plate"))
        if not isinstance(data, dict) or (BASE_PLATE if base else "type") not in data:
            raise KeyError("data")
        newer = int(version) > VERSION or int(raw.get("format_version", 0)) > FORMAT_VERSION
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise TemplateError(f"{path.name} no es una plantilla de OpenFEMConex") from exc
    if newer:
        raise TemplateError(f"{path.name} es de una versión más nueva de OpenFEMConex")
    return Template(str(raw.get("name") or path.stem), data, base,
                    str(raw.get("units") or ""), path)


def load_all(folder: Path) -> list[Template]:
    """The templates of ``folder`` by name; the files that cannot be read are left out."""
    found = []
    for path in sorted(folder.glob(f"*{EXTENSION}")):
        try:
            template = load(path)
            template.kind  # noqa: B018 - an entry of an unknown type fails here
        except Exception:
            continue
        found.append(template)
    return sorted(found, key=lambda t: t.name.casefold())
