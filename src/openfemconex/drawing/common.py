# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""What the descriptions of every type of connection share. Units: mm."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from openfemconex.drawing.detail import (
    DENSITY,
    FRONT,
    Angle,
    Bolts,
    Detail,
    Dim,
    Item,
    Line,
    Slant,
    View,
    Weld,
)

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def minus(v) -> tuple[float, float, float]:
    return tuple(-c for c in v)  # type: ignore[return-value]


def section(name: str) -> str:
    """Designation as in the AISC Manual: W14x90, HSS6x6x3/8, L4x3-1/2x3/8."""
    return str(name).replace("X", "x")


def bounds(parts, name: str) -> tuple[np.ndarray, np.ndarray]:
    """Lowest and highest coordinates of the pieces of one name."""
    b = np.array([p.mesh.bounds for p in parts if p.name == name])
    return b[:, 0::2].min(axis=0), b[:, 1::2].max(axis=0)


def bolts(spec, name: str = "pernos", slot_axis=None, slotted: tuple[str, ...] = (),
          joint: str = "", label: str = "Pernos", axis=None) -> Bolts:
    """The bolts of a ``BoltSpec`` with the size of their holes."""
    width, length = spec.hole_dimensions
    return Bolts(label, spec.grade, spec.diameter, name, width, length, slot_axis, slotted,
                 spec.hole.value, axis, joint)


def fillet(label: str, point, size: float, view: str = FRONT, sides: str = "both",
           zero: str = "CJP", **more) -> Weld:
    """A fillet; without a size, the complete penetration weld that the design takes, or a
    weld to be defined when ``zero`` is empty."""
    point = tuple(float(v) for v in point)
    if size > 0 or not zero:
        return Weld(label, point, size, view, sides=sides, **more)
    tail = ", ".join(t for t in (zero, more.pop("tail", "")) if t)
    return Weld(label, point, 0.0, view, "bevel", "arrow", tail=tail, **more)


def angle_mass(label: str, length: float) -> float:
    """Mass of a piece of a rolled angle [kg]."""
    from openconex.core.shapes import aisc_shapes

    try:
        return float(aisc_shapes().get(label)["A"]) * length * DENSITY
    except (KeyError, ValueError):
        return 0.0


def support_layer(kind: str) -> str:
    return "S-BEAM" if kind == "girder" else "S-COLS"


def whole_legs(pieces, *names: str, turn: np.ndarray | None = None) -> list:
    """The angles, whose second leg starts at the face of the first in the 3D view, with
    both legs from the heel. ``turn``: rows with the directions of their sides, when these
    are not those of the model."""
    import pyvista as pv

    if turn is not None:
        there, back = np.eye(4), np.eye(4)
        there[:3, :3], back[:3, :3] = turn, turn.T
        mine = [i for i, p in enumerate(pieces) if p.name in names]
        square = whole_legs([dataclasses.replace(pieces[i], mesh=pieces[i].mesh.transform(
            there, inplace=False)) for i in mine], *names)
        out = list(pieces)
        for i, p in zip(mine, square, strict=True):
            out[i] = dataclasses.replace(p, mesh=p.mesh.transform(back, inplace=False))
        return out

    out = list(pieces)
    for name in names:
        mine = [i for i, p in enumerate(out) if p.name == name]
        boxes = {i: np.array(out[i].mesh.bounds).reshape(3, 2) for i in mine}
        legs = {i: thin(out[i]) for i in mine}
        for i in mine:
            for j in mine:
                a, b = boxes[i], boxes[j]
                if legs[i] == legs[j] or not all(
                        a[k, 0] <= b[k, 1] + 1e-3 and b[k, 0] <= a[k, 1] + 1e-3
                        for k in range(3)):
                    continue
                # back to back angles touch too: the leg of the same angle reaches the heel
                if (b[legs[i]] > a[legs[i]].min() - 1e-3).all() or (
                        b[legs[i]] < a[legs[i]].max() + 1e-3).all():
                    whole = np.stack([np.minimum(a, b)[:, 0], np.maximum(a, b)[:, 1]], axis=1)
                    whole[legs[i]] = a[legs[i]]
                    out[i] = dataclasses.replace(out[i], mesh=pv.Box(bounds=whole.ravel()))
                    break
    return out


def renamed(pieces, rule: Callable[[Any], str]) -> list:
    """The parts with the names that ``rule`` gives; those without a name are left out."""
    out = []
    for p in pieces:
        if name := rule(p):
            out.append(dataclasses.replace(p, name=name))
    return out


def thin(p) -> int:
    """Axis along which a box is thinnest."""
    b = p.mesh.bounds
    return int(np.argmin([b[1] - b[0], b[3] - b[2], b[5] - b[4]]))


def middle_of(p) -> np.ndarray:
    b = np.array(p.mesh.bounds)
    return (b[0::2] + b[1::2]) / 2


def along_axis(pieces, names, axis: int) -> list[float]:
    """Different coordinates of the centres of the pieces along an axis."""
    values = sorted(float(middle_of(p)[axis]) for p in pieces if p.name in names)
    return [v for i, v in enumerate(values) if not i or v - values[i - 1] > 1.0]


def angle_name(a: float, b: float, t: float) -> str:
    """Designation of an angle given by its legs and thickness [mm]: L4x3-1/2x3/8."""
    from openfemconex.drawing.sheet import Format

    inches = [Format(True).length(v).strip('"').replace(" ", "-")
              for v in (max(a, b), min(a, b), t)]
    return "L" + "x".join(inches)


def bent_mass(a: float, b: float, t: float, length: float) -> float:
    """Mass of a piece of angle from its legs [kg], without its fillet."""
    return (a + b - t) * t * length * DENSITY


@dataclass
class Draft:
    """A drawing while its pieces are described."""

    parts: list[Any]
    items: dict[str, Item] = field(default_factory=dict)
    bolts: list[Bolts] = field(default_factory=list)
    welds: list[Weld] = field(default_factory=list)
    dims: list[Dim] = field(default_factory=list)
    notes: list[Any] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)
    axes: list[Line] = field(default_factory=list)
    angles: list[Angle] = field(default_factory=list)
    slants: list[Slant] = field(default_factory=list)

    @property
    def present(self) -> set[str]:
        return {p.name for p in self.parts}

    def rename(self, rule: Callable[[Any], str]) -> None:
        self.parts = renamed(self.parts, rule)

    def add_bolts(self, spec, name: str = "pernos", **more) -> None:
        """Bolts of a ``BoltSpec``, once for each name, diameter and direction."""
        new = bolts(spec, name, **more)
        if not any((b.name, b.diameter, b.axis) == (new.name, new.diameter, new.axis)
                   for b in self.bolts):
            self.bolts.append(new)

    def detail(self, data, title: str, views: list[View], electrode: str = "") -> Detail:
        present = self.present
        items = {k: v for k, v in self.items.items() if k in present}
        used = [b for b in self.bolts if b.name in present]
        dims = {(d.view, d.vertical, tuple(sorted(
            round(p[2 if d.vertical else 0]) if d.view == FRONT else tuple(np.round(p))
            for p in d.points))): d for d in reversed(self.dims)}  # one of each
        return Detail(data.get("name", ""), title, self.parts, items, views, used, self.welds,
                      list(reversed(dims.values())), self.notes, self.pending, electrode,
                      axes=self.axes, angles=self.angles, slants=self.slants)
