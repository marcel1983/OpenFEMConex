# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The base plates of a project: the one of OpenConex and the ones in the list.

The first base plate keeps the place it has always had, the blocks ``base_plate``,
``cases`` and ``combinations`` of the OpenConex project, with its additions in the block of
OpenFEMConex. The others are entries of ``connections`` with the same blocks inside::

    {"type": "base_plate", "name": "PB-2", "base_plate": {...}, "cases": [...],
     "combinations": {...}, "additions": {"anchors": [...], ...}}

The library (materials, bolts, sections and the laws of the steels) belongs to the whole
project. An index of -1 is the first one; the others use their index in the list.
"""

from __future__ import annotations

import copy
from typing import Any

from openfemconex.extras import KEY

__all__ = ["ADDITIONS", "BLOCKS", "LAWS", "SHARED", "TYPE", "additions",
           "entry", "exists", "find", "grades", "holder", "indexes", "merge_library", "name_of",
           "tree"]

TYPE = "base_plate"
BLOCKS = ("base_plate", "cases", "combinations")
SHARED = ("materials", "bolts", "sections")
"""Lists of the project library."""
LAWS = "materials"
"""Block of OpenFEMConex with the laws of the steels, part of the library."""
ADDITIONS = "additions"
NOT_OWN = ("connections", LAWS)

Tree = dict[str, Any]


def _list(data: Tree) -> list[Tree]:
    return (data.get(KEY) or {}).get("connections") or []


def indexes(data: Tree) -> list[int]:
    """Index of each base plate of the project, in the order of the tree."""
    first = [-1] if TYPE in data else []
    return first + [i for i, c in enumerate(_list(data)) if c.get("type") == TYPE]


def exists(data: Tree, index: int) -> bool:
    return index in indexes(data)


def holder(data: Tree, index: int) -> Tree:
    """The dictionary with the blocks of a base plate, to read or edit them."""
    return data if index < 0 else _list(data)[index]


def additions(data: Tree, index: int) -> Tree:
    """The additions of OpenFEMConex to a base plate, to read them."""
    if index >= 0:
        return _list(data)[index].get(ADDITIONS) or {}
    return {k: v for k, v in (data.get(KEY) or {}).items() if k not in NOT_OWN}


def name_of(data: Tree, index: int) -> str:
    """Name of a base plate; the first one may have none."""
    value = (_list(data)[index].get("name") if index >= 0
             else (data.get(KEY) or {}).get("connection"))
    return str(value or "").strip()


def find(data: Tree, name: str) -> int:
    """Index of the base plate called ``name``; ``ValueError`` when there is none."""
    for index in indexes(data):
        if name_of(data, index) == name:
            return index
    known = ", ".join(name_of(data, i) or "(sin nombre)" for i in indexes(data))
    raise ValueError(f"no hay una placa base llamada {name}; el proyecto tiene: {known}")


def tree(data: Tree, index: int) -> Tree:
    """A project with only that base plate, in the format of OpenConex."""
    out = {k: v for k, v in data.items() if k not in (*BLOCKS, KEY)}
    source = holder(data, index)
    out.update({k: source[k] for k in BLOCKS if k in source})
    own = dict(additions(data, index))
    laws = (data.get(KEY) or {}).get(LAWS)
    if laws:
        own[LAWS] = laws
    if index >= 0:
        own["connection"] = name_of(data, index)
    if own:
        out[KEY] = own
    return copy.deepcopy(out)


def entry(project: Tree, name: str) -> Tree:
    """Entry of the list for the base plate of a tree in the format of OpenConex."""
    out: Tree = {"type": TYPE, "name": name}
    out.update({k: copy.deepcopy(project[k]) for k in BLOCKS if k in project})
    own = {k: copy.deepcopy(v) for k, v in (project.get(KEY) or {}).items()
           if k not in (*NOT_OWN, "connection")}
    if own:
        out[ADDITIONS] = own
    return out


def grades(blocks: Tree, own: Tree) -> set[str]:
    """Steels and rod grades that a base plate uses."""
    bp = blocks.get("base_plate") or {}
    parts = [bp, bp.get("shear_lug") or {}, own.get("stiffeners") or {}]
    if isinstance(bp.get("column"), dict):
        parts.append(bp["column"])
    parts += [b for b in own.get("braces") or [] if isinstance(b, dict)]
    return {str(v) for part in parts for k, v in part.items()
            if (k == "grade" or k.endswith("_grade")) and v}


def merge_library(data: Tree, project: Tree) -> list[str]:
    """Add to ``data`` the library entries of another project that it lacks.

    What the project already has stays, because its other base plates use it. Returns the
    names that are defined in another way, which the new base plate takes from ``data``.
    """
    different: list[str] = []
    busy = {g for i in indexes(data) for g in grades(holder(data, i), additions(data, i))}
    for key in SHARED[1:]:
        mine = {_label(e): e for e in data.get(key) or []}
        for e in project.get(key) or []:
            if _label(e) not in mine:
                data.setdefault(key, []).append(copy.deepcopy(e))
            elif mine[_label(e)] != e:
                different.append(_label(e))
    # a steel is its properties and its law; a law alone changes a built-in steel
    ours = {_label(m): m for m in data.get(SHARED[0]) or []}
    theirs = {_label(m): m for m in project.get(SHARED[0]) or []}
    our_laws = (data.get(KEY) or {}).get(LAWS) or {}
    their_laws = (project.get(KEY) or {}).get(LAWS) or {}
    used = grades(project, project.get(KEY) or {})
    for name in sorted({*theirs, *their_laws, *(used & set(our_laws))}):
        if (ours.get(name), our_laws.get(name)) == (theirs.get(name), their_laws.get(name)):
            continue
        # a built-in steel without a law here can take one while nobody uses it
        if name not in ours and name not in our_laws and name not in busy:
            if name in theirs:
                data.setdefault(SHARED[0], []).append(copy.deepcopy(theirs[name]))
            if name in their_laws:
                data.setdefault(KEY, {}).setdefault(LAWS, {})[name] = copy.deepcopy(
                    their_laws[name])
        elif name in used:
            different.append(name)
    return different


def _label(item: Tree) -> str:
    return str(item.get("name") or "")
