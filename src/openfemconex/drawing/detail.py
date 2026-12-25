# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The drawing of one connection: what a type says of its pieces (:class:`Detail`) and the
sheets made from it: the views, the detail of each plate, the bill of materials and the
notes. Units: mm."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np

from openfemconex.drawing.sheet import (
    SUBTITLE,
    TEXT,
    Align,
    Format,
    Frame,
    Pen,
    fit,
    new_document,
    sheet,
    text_width,
)
from openfemconex.drawing.solids import Body, Flat, Shank, bodies, congruent, drill, flat, shank
from openfemconex.drawing.views import Projection, project
from openfemconex.i18n import tr

__all__ = ["Angle", "Bolts", "Detail", "Dim", "Item", "Line", "Plate", "Row", "Slant", "View",
           "Weld", "document", "plates", "rows"]

DENSITY = 7.85e-6
"""Steel [kg/mm³]."""

FRONT, SIDE, PLAN = "front", "side", "plan"


@dataclass
class Item:
    """What the pieces of one name of the 3D view are."""

    label: str
    grade: str = ""
    section: str = ""
    """Rolled section or bar: one row of the bill, without a detail when ``member``."""
    member: bool = False
    quantity: int = 0
    """Number of pieces; 0 counts the plates of the 3D view."""
    length: float = 0.0
    mass: float = 0.0
    """Mass of each one [kg], for the sections with a known length."""
    layer: str = "S-METL"
    note: tuple[str | Callable[[Format], str], tuple[float, float, float]] | None = None
    """Text for the elevation and the point it shows, for what is not a piece of steel; it
    does not go in the bill."""
    clear: bool = False
    """It hides nothing: what is inside shows."""
    along: tuple[float, float, float] | None = None
    """Direction in which a member is cut; None for its longest side."""
    bent: bool = False
    """All its flat parts are the legs of one bent plate."""


@dataclass
class Bolts:
    """The bolts of one name and diameter."""

    label: str
    grade: str
    diameter: float
    name: str = "pernos"
    hole: float = 0.0
    """Width of the hole [mm]."""
    slot: float = 0.0
    """Length of the slot [mm]; 0 for a round hole."""
    slot_axis: tuple[float, float, float] | None = None
    """Direction of the slots; None when the data does not give it."""
    slotted: tuple[str, ...] = ()
    """Pieces that have the slots; empty: all."""
    kind: str = ""
    """Letters of the type of hole (STD, SSL, ...)."""
    axis: tuple[float, float, float] | None = None
    """Direction of the bolts, when others of the same diameter go another way."""
    joint: str = ""
    """Snug-tight, pretensioned or slip-critical."""
    row: Callable[[Format], str] | None = None
    """What the bill says instead of the thickness that they clamp."""
    stud: bool = False
    """Welded to the face of a plate, without holes."""


@dataclass
class Weld:
    """A weld, shown with its symbol in one view."""

    label: str
    point: tuple[float, float, float]
    size: float = 0.0
    """Leg of the fillet; 0: to be defined."""
    view: str = FRONT
    kind: str = "fillet"
    """fillet, bevel or flare."""
    sides: str = "both"
    """arrow, other or both."""
    length: float = 0.0
    around: bool = False
    field: bool = False
    tail: str = ""
    quantity: int = 1
    effective: bool = False
    """The size is the effective throat of a partial penetration weld, in parentheses."""


@dataclass
class Dim:
    """A chain of dimensions in one view, through points of the model."""

    points: list[tuple[float, float, float]]
    vertical: bool = False
    view: str = FRONT
    row: int = 0
    """0 is the nearest line to the view."""


@dataclass
class Line:
    """A line that is not the edge of a piece: a centre line or a bar."""

    view: str
    start: tuple[float, float, float]
    end: tuple[float, float, float]
    layer: str = "S-GRID"
    weight: int | None = None
    """In 1/100 mm; None for that of the layer."""


@dataclass
class Angle:
    """The angle between two directions from a point of the model, in one view."""

    point: tuple[float, float, float]
    first: tuple[float, float, float]
    last: tuple[float, float, float]
    view: str = FRONT
    radius: float = 11.0
    """Of its arc on paper [mm]."""


@dataclass
class Slant:
    """Bolts in lines that are not square to their plate, such as those of a brace on its
    gusset: the detail of the plate dimensions them along their lines."""

    points: list[tuple[float, float, float]]
    direction: tuple[float, float, float]


@dataclass
class View:
    key: str
    title: str
    toward: tuple[float, float, float]
    up: tuple[float, float, float] = (0.0, 0.0, 1.0)
    show: Callable[[Body], bool] | None = None
    """Which pieces it draws; None for all of them."""


@dataclass
class Detail:
    """Everything the sheets need of one connection."""

    name: str
    title: str
    parts: list[Any]
    items: dict[str, Item]
    views: list[View]
    bolts: list[Bolts] = field(default_factory=list)
    welds: list[Weld] = field(default_factory=list)
    dims: list[Dim] = field(default_factory=list)
    notes: list[str | Callable[[Format], str]] = field(default_factory=list)
    """A note with a length is a function of the format of the drawing."""
    pending: list[str] = field(default_factory=list)
    """Data that the project does not have."""
    electrode: str = ""
    info: dict[str, str] = field(default_factory=dict)
    axes: list[Line] = field(default_factory=list)
    angles: list[Angle] = field(default_factory=list)
    slants: list[Slant] = field(default_factory=list)

    @property
    def missing(self) -> list[str]:
        """What the sheets show as to be defined."""
        return [tr("material de «{p}»", p=tr(i.label)) for i in self.items.values()
                if not i.grade and i.note is None] + self.pending


@dataclass
class Plate:
    """A piece with its own detail."""

    mark: str
    item: Item
    shape: Flat
    quantity: int
    name: str
    """Its name in the 3D view."""
    part: str = ""
    """Which leg, for the angles."""
    bodies: list[Body] = field(default_factory=list)
    """Those of the 3D view."""

    @property
    def mass(self) -> float:
        return self.shape.area * self.shape.thickness * DENSITY


@dataclass
class Row:
    """A row of the bill of materials."""

    mark: str
    quantity: int
    description: str
    material: str
    mass: float = 0.0
    """Of all of them [kg]; 0: not given."""


# ------------------------------------------------------------------ pieces
def _shanks(items: list[Body], detail: Detail) -> list[Shank]:
    names = {b.name for b in detail.bolts}
    return [s for b in items if b.name in names and (s := shank(b)) is not None]


def bolts_of(detail: Detail, s: Shank) -> Bolts | None:
    for b in detail.bolts:
        if b.name == s.name and abs(b.diameter - s.diameter) < 0.05 * b.diameter and (
                b.axis is None or abs(s.axis @ np.array(b.axis)) > 0.99):
            return b
    return None


def _marks(detail: Detail) -> dict[str, str]:
    """Letter of the pieces of each name: P for the plates, L for the angles."""
    return {n: "L" if i.section else "P" for n, i in detail.items.items() if not i.member}


def plates(detail: Detail, items: list[Body] | None = None) -> list[Plate]:
    """The different pieces, with their holes, and how many there are of each one."""
    items = items or bodies(detail.parts)
    shanks = _shanks(items, detail)
    studs = {b.name for b in detail.bolts if b.stud}
    marks = _marks(detail)
    out: list[Plate] = []
    count: dict[str, int] = {}
    for name, item in detail.items.items():
        if item.member:
            continue
        found: list[tuple[Flat, list[Body]]] = []
        for b in items:
            if b.name != name or (f := flat(b)) is None:
                continue
            drill(f, [replace(s, start=s.start - f.thickness * s.axis,
                              end=s.end + f.thickness * s.axis) if s.name in studs else s
                      for s in shanks])
            for other, same in found:
                if not item.bent and congruent(f, other):
                    same.append(b)
                    break
            else:
                found.append((f, [b]))
        letter = marks[name]
        if item.section or item.bent:  # legs of the same piece
            count[letter] = count.get(letter, 0) + 1
            mark = f"{letter}{count[letter]}"
            for k, (f, same) in enumerate(found):
                leg = tr("ala {n}", n=k + 1) if len(found) > 1 else ""
                out.append(Plate(mark, item, f, item.quantity or 1, name, leg, same))
            continue
        for f, same in found:
            count[letter] = count.get(letter, 0) + 1
            out.append(Plate(f"{letter}{count[letter]}", item, f, len(same), name, bodies=same))
    return out


def _described(p: Plate, fmt: Format, legs: list[Plate] | None = None) -> str:
    f = p.shape
    if legs and len(legs) > 1:  # bent plate: the legs share the length of the bend
        widths = " + ".join(fmt.length(v.shape.size[0]) for v in legs)
        return f"PL {fmt.length(f.thickness)} x {fmt.length(f.size[1])} x ({widths})"
    if p.item.section:
        return f"{p.item.section} x {fmt.length(p.item.length)}" if p.item.length else (
            p.item.section)
    if f.round:
        return f"PL {fmt.length(f.thickness)} x Ø{fmt.length(f.round)}"
    w, h = sorted(f.size)
    return f"PL {fmt.length(f.thickness)} x {fmt.length(w)} x {fmt.length(h)}"


def grips(detail: Detail, items: list[Body]) -> list[tuple[Bolts, float, int]]:
    """Bolts, thickness of steel that they clamp and how many there are."""
    flats = [f for b in items if b.name in detail.items and (f := flat(b)) is not None]
    out: dict[tuple[int, float], int] = {}
    for s in _shanks(items, detail):
        spec = bolts_of(detail, s)
        if spec is None:
            continue
        total = 0.0
        for f in flats:
            if abs(s.axis @ f.axes[2]) < 0.999:
                continue
            a, b = sorted((f.local(s.start)[2], f.local(s.end)[2]))
            if a < f.thickness / 2 < b and f.holds(f.local(s.start)[:2]):
                total += f.thickness
        key = detail.bolts.index(spec), round(total, 1)
        out[key] = out.get(key, 0) + 1
    return [(detail.bolts[i], g, n) for (i, g), n in out.items()]


def rows(detail: Detail, fmt: Format, items: list[Body] | None = None,
         pieces: list[Plate] | None = None) -> list[Row]:
    """The bill of materials."""
    items = items or bodies(detail.parts)
    pieces = plates(detail, items) if pieces is None else pieces
    present = {b.name for b in items}
    out = [Row("-", i.quantity or 1, i.section if i.section == tr(i.label).upper() else
               f"{tr(i.label).upper()}: {i.section}", i.grade)
           for n, i in detail.items.items() if i.member and i.note is None and n in present]
    seen = set()
    for p in pieces:
        if p.mark in seen:
            continue
        seen.add(p.mark)
        legs = [q for q in pieces if q.mark == p.mark] if p.item.bent else [p]
        mass = p.item.mass if p.item.section else sum(q.mass for q in legs)
        out.append(Row(p.mark, p.quantity,
                       f"{tr(p.item.label).upper()}: {_described(p, fmt, legs)}",
                       p.item.grade, mass * p.quantity))
    for b, grip, n in grips(detail, items):
        what = b.row(fmt) if b.row else tr("agarre {g}", g=fmt.length(grip))
        text = f"{tr(b.label).upper()} Ø{fmt.length(b.diameter)}, {what.upper()}"
        for row in out:  # the same bolts in another direction
            if (row.mark, row.description, row.material) == ("-", text, b.grade):
                row.quantity += n
                break
        else:
            out.append(Row("-", n, text, b.grade))
    return out


# ------------------------------------------------------------------ views
BAND = 8.0
"""Distance between two lines of dimensions on paper [mm]."""
STEP = 9.5
"""Distance between two notes at the side of a view on paper [mm]."""


class _Picture:
    """One view: its visible lines, cut around the connection, and its notes."""

    def __init__(self, detail: Detail, view: View, items: list[Body], fmt: Format) -> None:
        self.detail, self.view, self.fmt = detail, view, fmt
        if view.show is not None:
            items = [b for b in items if view.show(b)]
        clear = {n for n, i in detail.items.items() if i.clear}
        self.projection: Projection = project(items, view.toward, view.up, clear)
        self.lines = self.projection.lines()
        self.items = items
        self.shanks = _shanks(items, detail)
        members = {n for n, i in detail.items.items() if i.member}
        flat_points = {b.name: [] for b in items}
        for b in items:
            flat_points[b.name].append(self.projection.flat(b.points))
        every = np.concatenate([p for v in flat_points.values() for p in v])
        self.low, self.high = every.min(axis=0), every.max(axis=0)
        core = [p for n, v in flat_points.items() if n not in members for p in v]
        axes = self.projection.axes[:2]
        low, high = self.high.copy(), self.low.copy()
        for n in members & set(flat_points):  # the whole section, and a part of the length
            solid = np.concatenate([b.points for b in items if b.name == n])
            along = detail.items[n].along
            if along is None:
                along = np.linalg.svd(solid - solid.mean(axis=0), full_matrices=False)[2][0]
            p = np.concatenate(flat_points[n])
            sloped = min(abs(axes @ along)) > 0.3  # whole
            for k in (0, 1):
                if sloped or abs(axes[k] @ along) < 0.5:
                    low[k] = min(low[k], p[:, k].min())
                    high[k] = max(high[k], p[:, k].max())
        if core:
            points = np.concatenate(core)
            low = np.minimum(low, points.min(axis=0))
            high = np.maximum(high, points.max(axis=0))
            for d in detail.dims:  # a dimension needs its points only in its direction
                if d.view == view.key:
                    k = 1 if d.vertical else 0
                    at = [self.projection.flat(p)[k] for p in d.points]
                    low[k], high[k] = min(low[k], *at), max(high[k], *at)
            size = max(float((high - low).max()), 300.0)
            # a member that ends near is drawn whole
            near, more = min(0.25 * size, 250.0), min(0.2 * size, 200.0)
            self.low = np.where(low - self.low <= near, self.low, low - more)
            self.high = np.where(self.high - high <= near, self.high, high + more)

    def _clip(self, p, q) -> tuple[np.ndarray, np.ndarray] | None:
        t0, t1, d = 0.0, 1.0, q - p
        for k in (0, 1):
            for sign, limit in ((-1.0, -self.low[k]), (1.0, self.high[k])):
                along, room = sign * d[k], limit - sign * p[k]
                if abs(along) < 1e-12:
                    if room < -1e-6:
                        return None
                elif along > 0:
                    t1 = min(t1, room / along)
                else:
                    t0 = max(t0, room / along)
        return (p + t0 * d, p + t1 * d) if t1 - t0 > 1e-9 else None

    def _layer(self, name: str) -> str:
        if name in self.detail.items:
            return self.detail.items[name].layer
        return "S-METL-BOLT" if any(b.name == name for b in self.detail.bolts) else (
            "S-METL-WELD")

    def draw(self, pen: Pen) -> None:
        cuts: dict[tuple[int, int], list[float]] = {}
        for name, lines in self.lines.items():
            layer = self._layer(name)
            for p, q in lines.segments:
                piece = self._clip(p, q)
                if piece is None:
                    continue
                pen.line(*piece, layer)
                for end, was in zip(piece, (p, q), strict=True):
                    if np.linalg.norm(end - was) > 0.05:
                        for k in (0, 1):
                            for s, limit in ((0, self.low[k]), (1, self.high[k])):
                                if abs(end[k] - limit) < 1e-6 < abs(was[k] - limit):
                                    cuts.setdefault((k, s), []).append(float(end[1 - k]))
        for (k, s), at in cuts.items():
            self._break(pen, k, (self.low, self.high)[s][k], min(at), max(at))
        for v in self.detail.axes:
            if v.view == self.view.key and (piece := self._clip(
                    self.projection.flat(v.start), self.projection.flat(v.end))):
                pen.line(*piece, v.layer, **({"lineweight": v.weight} if v.weight else {}))
        for a in self.detail.angles:
            if a.view == self.view.key:
                origin = self.projection.flat((0.0, 0.0, 0.0))
                first, last = (self.projection.flat(d) - origin for d in (a.first, a.last))
                pen.angle(tuple(self.projection.flat(a.point)), math.atan2(*first[::-1]),
                          math.atan2(*last[::-1]), a.radius * pen.scale)

    @staticmethod
    def _break(pen: Pen, k: int, level: float, a: float, b: float) -> None:
        """A break line across a member cut by the view."""
        s = pen.scale
        a, b, m = a - 2 * s, b + 2 * s, (a + b) / 2
        z = [(a, 0.0), (m - 1.5 * s, 0.0), (m - 0.6 * s, 2 * s), (m + 0.6 * s, -2 * s),
             (m + 1.5 * s, 0.0), (b, 0.0)]
        points = [(level + v, u) if k == 0 else (u, level + v) for u, v in z]
        pen.polyline(points, "S-DETL-MBND", close=False)

    def dims(self, pen: Pen) -> int:
        """Dimensions at the left and below; returns the lines at the left."""
        s, left, drop = pen.scale, 0, 0.0
        for d in self.detail.dims:  # room for a text below the first vertical dimension
            if d.view == self.view.key and d.vertical and len(d.points) > 1:
                a, b = sorted(self.projection.flat(p)[1] for p in d.points)[:2]
                if text_width(self.fmt.length(b - a)) + 0.8 > (b - a) / s and (
                        a - self.low[1] < 10 * s):
                    drop = 6.0
        for d in self.detail.dims:
            if d.view != self.view.key:
                continue
            k = 1 if d.vertical else 0
            points = sorted((np.clip(self.projection.flat(p), self.low, self.high)
                             for p in d.points), key=lambda p: p[k])
            base = ((self.low[0] if d.vertical else self.low[1])
                    - (8 + BAND * d.row + (0.0 if d.vertical else drop)) * s)
            if d.vertical:
                left = max(left, d.row + 1)
            line = chain([p[k] for p in points], self.fmt)
            for m, (i, j, text) in enumerate(line):
                pen.dimension(points[i], points[j], base, d.vertical, self.fmt, text,
                              _place_text(m, len(line)))
        return left

    def _spot(self, name: str, grid: np.ndarray, owner: np.ndarray) -> tuple | None:
        """A visible point inside a piece, far from its edges, and its area."""
        mine = np.array([k for k, b in enumerate(self.items) if b.name == name])
        inside = ((grid > self.low + 1) & (grid < self.high - 1)).all(axis=1)
        points = grid[inside & np.isin(owner, mine)]
        if not len(points):
            return None
        others = grid[~np.isin(owner, mine)]
        sample = points[:: max(1, len(points) // 150)]
        near = others[:: max(1, len(others) // 1500)] if len(others) else grid[:1] - 1e6
        clear = np.min(np.linalg.norm(sample[:, None] - near[None], axis=2), axis=1)
        edge = np.minimum(sample - self.low, self.high - sample).min(axis=1)
        clear = np.minimum(clear, edge)
        # of the clear ones, the nearest to the notes
        good = sample[clear > 0.65 * clear.max()]
        return tuple(good[np.argmax(good[:, 0])]), len(points)

    def spots(self, names: list[str]) -> dict[str, tuple]:
        grid, owner = self.projection.visible()
        cell = float(np.prod(np.ptp(grid, axis=0))) / len(grid)
        out = {}
        for n in names:
            if (found := self._spot(n, grid, owner)) is not None:
                out[n] = found[0], found[1] * cell
        return out

    def notes(self, pen: Pen, labels: list[tuple[tuple, Callable]]) -> None:
        """Notes at the right, in the order of the points they show."""
        if not labels:
            return
        s = pen.scale
        labels = sorted(labels, key=lambda v: -v[0][1])
        x = self.high[0] + 8 * s
        ys = [p[1] for p, _ in labels]
        step = STEP * s
        for _ in range(200):  # push the notes that overlap
            moved = False
            for i in range(len(ys) - 1):
                gap = step - (ys[i] - ys[i + 1])
                if gap > 1e-6:
                    ys[i] += gap / 2
                    ys[i + 1] -= gap / 2
                    moved = True
            if not moved:
                break
        for (tip, draw), y in zip(labels, ys, strict=True):
            draw(pen, tip, (x, y))


def _place_text(i: int, n: int) -> int:
    """Where a long text goes: before the first dimension, after the last one."""
    return -1 if i == 0 else 1 if i == n - 1 else 0


def chain(values: list[float], fmt: Format) -> list[tuple[int, int, str]]:
    """Dimensions between consecutive values; equal ones in a row are written together,
    except the first and the last, which go to an edge."""
    where = [0]
    for i in range(1, len(values)):
        if values[i] - values[where[-1]] > 0.3:
            where.append(i)
    out, i = [], 0
    last = len(where) - 2
    while i < len(where) - 1:
        gap = values[where[i + 1]] - values[where[i]]
        j = i + 1
        while 0 < i and j < last and abs(values[where[j + 1]] - values[where[j]] - gap) < 0.05:
            j += 1
        if j - i >= 3:
            total = values[where[j]] - values[where[i]]
            out.append((where[i], where[j], f"{j - i} @ {fmt.length(gap)} = {fmt.length(total)}"))
            i = j
        else:
            out.append((where[i], where[i + 1], ""))
            i += 1
    return out


# ------------------------------------------------------------------ detail of a plate
def _holes(detail: Detail, p: Plate, fmt: Format) -> dict[int, list[tuple[float, float]]]:
    """Centres of the holes for each kind of bolt."""
    out: dict[int, list[tuple[float, float]]] = {}
    for x, y, d in p.shape.holes:
        for i, b in enumerate(detail.bolts):
            if abs(b.diameter - d) < 0.05 * d and (
                    b.axis is None or abs(p.shape.axes[2] @ np.array(b.axis)) > 0.99):
                out.setdefault(i, []).append((x, y))
                break
    return out


def hole_text(b: Bolts, n: int, fmt: Format, name: str = "") -> str:
    """Number and size of the holes: «4 AGUJ. Ø20.6 STD»."""
    if b.stud:
        return tr("{n} PERNOS DE CABEZA Ø{d}", n=n, d=fmt.length(b.diameter))
    if not b.hole:
        return tr("{n} AGUJ. PARA Ø{d}: POR DEFINIR", n=n, d=fmt.length(b.diameter))
    size = f"Ø{fmt.length(b.hole)}"
    if b.slot > b.hole + 0.01 and (not b.slotted or name in b.slotted):
        size = f"{fmt.length(b.hole)} x {fmt.length(b.slot)}"
    return tr("{n} AGUJ. {size} {kind}", n=n, size=size, kind=b.kind).strip()


def _sloped(p: Plate, group: Slant) -> np.ndarray | None:
    """Direction of a group of bolts on a plate; None when it is square to its sides or is not
    on it."""
    way = p.shape.axes @ np.array(group.direction)
    if abs(way[2]) > 0.01 or min(abs(way[:2])) < 0.01:
        return None
    mine = [p.shape.local(q)[:2] for q in group.points]
    on = [h for h in p.shape.holes if any(math.dist(h[:2], m) < 1.0 for m in mine)]
    return way[:2] if len(on) > 1 else None


def _even(values: list[float], fmt: Format) -> list[tuple[int, int, str]]:
    """Dimensions of a line of bolts without its edges: one for all of them when even."""
    n = len(values) - 1
    if n > 1 and np.ptp(np.diff(values)) < 0.25:
        total = values[-1] - values[0]
        return [(0, n, f"{n} @ {fmt.length(total / n)} = {fmt.length(total)}")]
    return chain(values, fmt)


def _slants(pen: Pen, detail: Detail, p: Plate, fmt: Format, points: list, low
            ) -> list[tuple[float, float]]:
    """Dimensions of the bolts in sloped lines, along them; returns the holes that the square
    dimensions still have to place: the first one of each group and the others."""
    f, s = p.shape, pen.scale
    free = list(points)
    for group in detail.slants:
        if (e := _sloped(p, group)) is None:
            continue
        mine = [f.local(q)[:2] - low for q in group.points]
        found = [q for q in free if any(math.dist(q, m) < 1.0 for m in mine)]
        if len(found) < 2:
            continue
        n = np.array([-e[1], e[0]])
        along = sorted({round(float(np.dot(q, e)), 1) for q in found})
        across = sorted({round(float(np.dot(q, n)), 1) for q in found})
        first = min(found, key=lambda q: (round(float(np.dot(q, e))), float(np.dot(q, n))))
        free = [q for q in free if q not in found or q == first]

        def at(u: float, v: float, e=e, n=n) -> tuple[float, float]:
            return tuple(u * e + v * n)

        beyond = 9 * s
        for v in across:
            pen.line(at(along[0] - beyond, v), at(along[-1] + beyond, v), "S-GRID")
        # the side of the group with more room for the dimensions
        middle = float(np.dot((f.outline - low).mean(axis=0), n))
        side = 1.0 if middle > (across[0] + across[-1]) / 2 else -1.0
        edge = across[-1] if side > 0 else across[0]
        for i, j, text in _even(along, fmt):
            pen.aligned(at(along[i], edge), at(along[j], edge), side * 7 * s, fmt, text)
        for i, j, text in _even(across, fmt):
            pen.aligned(at(along[-1], across[i]), at(along[-1], across[j]), -7 * s, fmt, text)
        slope = math.atan2(e[1], e[0])
        level = 0.0 if e[0] > 0 else math.pi
        # its angle at the other side, from the end where it opens away from the dimensions
        end = along[0]
        if math.cos(level) * n[0] * side > 0:
            end, slope, level = along[-1], slope + math.pi, level + math.pi
        pen.angle(at(end, across[0] if side > 0 else across[-1]), level, slope, 9 * s,
                  (True, False))
    return free


def draw_plate(pen: Pen, detail: Detail, p: Plate, fmt: Format) -> None:
    """The outline with its holes and dimensions, from the lower left corner."""
    f, s = p.shape, pen.scale
    low = f.outline.min(axis=0)
    outline = f.outline - low
    w, h = f.size
    if f.round:
        pen.circle((w / 2, h / 2), f.round / 2, "S-METL")
    else:
        pen.polyline(outline, "S-METL")
    for q in f.inner:
        if (d := np.ptp(q, axis=0)).size and len(q) >= 12:
            pen.circle(q.mean(axis=0) - low, d[0] / 2, "S-METL")
        else:
            pen.polyline(q - low, "S-METL")
    holes = _holes(detail, p, fmt)
    centers: list[tuple[float, float]] = []
    notes = []
    for i, points in holes.items():
        b = detail.bolts[i]
        slotted = b.slot > b.hole + 0.01 and (not b.slotted or p.name in b.slotted)
        for x, y in points:
            c = x - low[0], y - low[1]
            centers.append(c)
            width = b.hole or b.diameter
            along = None if b.slot_axis is None else f.axes[:2] @ np.array(b.slot_axis)
            if slotted and along is not None:
                if abs(along[0]) >= abs(along[1]):
                    pen.slot(c, width, b.slot, "S-METL")
                else:  # vertical slot
                    r, e = width / 2, (b.slot - width) / 2
                    pen.space.add_lwpolyline(
                        [(*pen.at((c[0] + r, c[1] - e)), 0), (*pen.at((c[0] + r, c[1] + e)), 1),
                         (*pen.at((c[0] - r, c[1] + e)), 0), (*pen.at((c[0] - r, c[1] - e)), 1)],
                        format="xyb", close=True, dxfattribs={"layer": "S-METL"})
            else:
                pen.circle(c, width / 2, "S-METL")
            r = 0.5 * max(width, b.slot if slotted else 0.0) + 1.2 * s
            pen.line((c[0] - r, c[1]), (c[0] + r, c[1]), "S-GRID")
            pen.line((c[0], c[1] - r), (c[0], c[1] + r), "S-GRID")
        tip = max(((x - low[0], y - low[1]) for x, y in points), key=lambda q: (q[1], q[0]))
        notes.append((tip, hole_text(b, len(points), fmt, p.name), (b.hole or b.diameter) / 2))
    centers = _slants(pen, detail, p, fmt, centers, low)
    xs, ys = [c[0] for c in centers], [c[1] for c in centers]
    for q in f.inner:
        c = q.mean(axis=0) - low
        size = (f"Ø{fmt.length(float(np.ptp(q[:, 0])))}" if len(q) >= 12 else
                " x ".join(fmt.length(float(v)) for v in np.ptp(q, axis=0)))
        notes.append((tuple(c), tr("ABERTURA {size}", size=size), 0.0))
        xs.append(c[0])
        ys.append(c[1])
    radii = {round(math.dist(c, (w / 2, h / 2)), 1) for c in zip(xs, ys, strict=True)}
    if f.round and len(xs) > 2 and len(radii) == 1:  # a circle of bolts
        around = 2 * radii.pop()
        pen.circle((w / 2, h / 2), around / 2, "S-GRID")
        notes.append(((w / 2 - around / 2 * math.cos(math.pi / 8),
                       h / 2 + around / 2 * math.sin(math.pi / 8)),
                      tr("CÍRCULO DE PERNOS Ø{d}, CADA {a}°", d=fmt.length(around),
                         a=f"{360 / len(xs):g}"), 0.0))
        xs, ys = [], []
    corner_x = [] if f.round else [v for v in outline[:, 0] if 0.5 < v < w - 0.5]
    corner_y = [] if f.round else [v for v in outline[:, 1] if 0.5 < v < h - 0.5]
    # room for the text of the first vertical dimension, below the piece
    first = [min(v) for v in (ys, corner_y) if v]
    drop = 6.0 if any(text_width(fmt.length(v)) + 0.8 > v / s for v in first) else 0.0
    for vertical, centers, corners, total in ((False, xs, corner_x, w), (True, ys, corner_y, h)):
        row = 0
        for values in (centers, corners):
            if not values:
                continue
            line = [0.0, *sorted(values), total]
            base = -(6 + BAND * row + (0.0 if vertical else drop)) * s

            def at(v, vertical=vertical):
                return (0.0, v) if vertical else (v, 0.0)

            links = chain(line, fmt)
            for m, (i, j, text) in enumerate(links):
                pen.dimension(at(line[i]), at(line[j]), base, vertical, fmt, text,
                              _place_text(m, len(links)))
            row += 1
        ends = ((0.0, 0.0), (0.0, total)) if vertical else ((0.0, 0.0), (total, 0.0))
        if f.round and vertical:
            continue
        pen.dimension(*ends, -(6 + BAND * row + (0.0 if vertical else drop)) * s, vertical,
                      fmt, place=-1)
    top = h + 5 * s
    for tip, text, radius in sorted(notes, key=lambda v: -v[0][0]):
        x = min(max(tip[0] + 4 * s, 0.0), w)
        angle = math.atan2(top - tip[1], x - tip[0])
        point = tip[0] + radius * math.cos(angle), tip[1] + radius * math.sin(angle)
        pen.leader(point, (x, top), (x + 2 * s, top))
        pen.text(text, (x + 3 * s, top), align=Align.MIDDLE_LEFT)
        top += 4.5 * s


# ------------------------------------------------------------------ sheets
def _scale(views: list[_Picture], detail: Detail, fmt: Format, labels, room) -> tuple:
    """The largest scale at which the views fit, and their boxes on paper."""
    for scale in fmt.scales:
        doc = new_document()
        boxes = {}
        for v in views:
            pen = Pen(doc, doc.modelspace(), scale)
            _view(v, pen, labels[v.view.key])
            x0, y0, x1, y1 = (c / scale for c in pen.box())
            wide = 18 + text_width(tr(v.view.title), SUBTITLE)
            boxes[v.view.key] = x0, y0, max(x1, x0 + wide), y1
        width, height = _extent(boxes)
        if width <= room[0] and height <= room[1]:
            break
    return scale, boxes


GAP, HEAD = 7.0, 14.5
"""Between two views, and for the title below each one, on paper [mm]."""


def _extent(boxes: dict[str, tuple]) -> tuple[float, float]:
    front = boxes[FRONT]
    left, right = front[0], front[2]
    if PLAN in boxes:
        left, right = min(left, boxes[PLAN][0]), max(right, boxes[PLAN][2])
    low, high = front[1], front[3]
    width, height = right - left, 0.0
    if SIDE in boxes:
        low, high = min(low, boxes[SIDE][1]), max(high, boxes[SIDE][3])
        width += GAP + boxes[SIDE][2] - boxes[SIDE][0]
    height = high - low + HEAD
    if PLAN in boxes:
        height += boxes[PLAN][3] - boxes[PLAN][1] + HEAD + 2
    return width, height


def _view(v: _Picture, pen: Pen, labels: list) -> None:
    v.draw(pen)
    v.dims(pen)
    v.notes(pen, labels)


def _bubble(mark: str, text: str) -> Callable:
    def draw(pen: Pen, tip, elbow) -> None:
        s = pen.scale
        x, y = elbow
        pen.leader(tip, elbow, (x + 2 * s, y))
        if mark:
            pen.circle((x + 5.5 * s, y), 3.5 * s, "S-ANNO-SYMB")
            pen.text(mark, (x + 5.5 * s, y), layer="S-ANNO-SYMB", align=Align.MIDDLE_CENTER)
        if text:
            pen.text(text, (x + (10.5 if mark else 3.0) * s, y), align=Align.MIDDLE_LEFT)
    return draw


def _weld(w: Weld, fmt: Format) -> Callable:
    size = fmt.length(w.size).rstrip('"') if w.size else ""
    size = f"({size})" if w.effective and size else size
    tail = [w.tail] if w.tail else []
    if not w.size and w.kind == "fillet":
        tail.append(tr("POR DEFINIR"))
    if w.quantity > 1:
        tail.append(tr("TÍP."))

    def draw(pen: Pen, tip, elbow) -> None:
        pen.weld(tip, elbow, kind=w.kind, size=size, sides=w.sides,
                 length=fmt.length(w.length).rstrip('"') if w.length else "", around=w.around,
                 field=w.field, tail=", ".join(tail))
    return draw


def _labels(detail: Detail, views: list[_Picture], pieces: list[Plate], fmt: Format
            ) -> dict[str, list]:
    """Notes of each view: the mark of each piece where it shows best, and the welds."""
    out: dict[str, list] = {v.view.key: [] for v in views}
    marks: dict[str, list[str]] = {}
    for p in pieces:
        if p.mark not in marks.setdefault(p.name, []):
            marks[p.name].append(p.mark)
    spots = {v.view.key: v.spots(list(detail.items)) for v in views}
    for name, item in detail.items.items():
        if item.note is not None:
            text, point = item.note
            tip = tuple(next(v for v in views if v.view.key == FRONT).projection.flat(point))
            out[FRONT].append((tip, _bubble("", text(fmt) if callable(text) else text)))
            continue
        if item.member:
            best = max(spots, key=lambda k: spots[k].get(name, (0, 0.0))[1]
                       * (3.0 if k == FRONT else 1.0))
            if name in spots[best]:
                out[best].append((spots[best][name][0], _bubble("", item.section)))
            continue
        for mark in marks.get(name, []):
            mine = [p for p in pieces if p.mark == mark]
            best_place = None
            for v in views:
                found = _place(v, mine)
                if found and (best_place is None or found[1] > 1.2 * best_place[1]):
                    best_place = found[0], found[1], v.view.key
            if best_place:
                out[best_place[2]].append((best_place[0], _bubble(mark, "")))
    for b in detail.bolts:
        best = None
        for v in views:
            mine = [s for s in v.shanks if bolts_of(detail, s) is b]
            for s in mine:
                along = abs(s.axis @ v.projection.axes[2])
                spot = v.projection.flat((s.start + s.end) / 2)
                if (spot < v.low).any() or (spot > v.high).any():
                    continue
                if best is None or along > best[0] + 0.1 or (
                        best[3] == v.view.key and along > 0.9 and spot[0] > best[1][0] - 1
                        and spot[1] < best[1][1]):
                    best = along, spot, len(mine), v.view.key
        if best:
            n = sum(1 for s in views[0].shanks if bolts_of(detail, s) is b)
            size = fmt.length(b.diameter)
            text = (tr("{n} PERNOS DE CABEZA Ø{d}", n=n, d=size) if b.stud
                    else f"{n} Ø{size} {b.grade}")
            out[best[3]].append((tuple(best[1]), _bubble("", text)))
    for w in detail.welds:
        for v in views:
            if v.view.key == w.view:
                out[w.view].append((tuple(v.projection.flat(w.point)), _weld(w, fmt)))
    return out


def _place(v: _Picture, mine: list[Plate]) -> tuple | None:
    """A visible point of a piece in a view and how much of it shows."""
    best = None
    grid, owner = v.projection.visible()
    cell = float(np.prod(np.ptp(grid, axis=0))) / len(grid)
    for k, b in enumerate(v.items):
        if b.name != mine[0].name or (f := flat(b)) is None or not any(
                abs(f.thickness - p.shape.thickness) < 0.5
                and abs(f.area - p.shape.area) < 2e-3 * f.area for p in mine):
            continue
        points = grid[(owner == k) & ((grid > v.low) & (grid < v.high)).all(axis=1)]
        if not len(points):  # thin in this view: its visible lines
            q = v.projection.flat(b.points)
            points, area = q.mean(axis=0)[None], 1e-3
            if (points[0] < v.low).any() or (points[0] > v.high).any():
                continue
        else:
            area = len(points) * cell
        if best is None or area > 1.05 * best[1] or (
                area > 0.95 * best[1] and points[:, 0].max() > best[0][0]):
            right = points[np.argsort(points[:, 0])[int(0.75 * (len(points) - 1))]]
            row = points[np.abs(points[:, 0] - right[0]) < 1e-6]
            spot = row[np.argsort(row[:, 1])[len(row) // 4]]
            best = tuple(spot), area
    return best


def document(detail: Detail, fmt: Format, first: int = 501) -> Any:
    """The sheets of a connection as an ezdxf document: the views, then the plates with the
    bill of materials and the notes."""
    items = bodies(detail.parts)
    pieces = plates(detail, items)
    views = [_Picture(detail, v, items, fmt) for v in detail.views]
    labels = _labels(detail, views, pieces, fmt)
    doc = new_document()
    msp = doc.modelspace()
    data = {**detail.info, "title": f"{detail.name}. {detail.title}".upper()}
    width = fmt.paper[0] - 10 - 65 - 20
    height = fmt.paper[1] - 20
    scale, boxes = _scale(views, detail, fmt, labels, (width - 8, height - 6))
    frame = sheet(doc, f"S-{first}", fmt, {**data, "scale": fmt.scale(scale)}, True)
    _first_sheet(doc, frame, views, labels, boxes, scale, fmt, items, detail)
    _plate_sheets(doc, msp, detail, pieces, items, fmt, data, first + 1)
    return doc


def _first_sheet(doc, frame: Frame, views, labels, boxes, scale, fmt, items, detail) -> None:
    msp = doc.modelspace()
    width, height = _extent(boxes)
    total = frame.x1 - frame.x0, frame.y1 - frame.y0
    x = frame.x0 + (total[0] - width) / 2
    y = frame.y0 + (total[1] - height) / 2
    front = boxes[FRONT]
    side = boxes.get(SIDE)
    plan = boxes.get(PLAN)
    by_key = {v.view.key: v for v in views}
    at_left = side is not None and _side_at_left(by_key[FRONT], by_key[SIDE])
    left = min(front[0], plan[0] if plan else front[0])
    x_front = x - left + ((side[2] - side[0] + GAP) if side and at_left else 0.0)
    low = min(front[1], side[1] if side else front[1])
    y_front = y + HEAD - low
    places = {FRONT: (x_front, y_front)}
    if side:
        right = max(front[2], plan[2] if plan else front[2])
        places[SIDE] = (x - side[0] if at_left else x_front + right + GAP - side[0], y_front)
    if plan:
        top = max(front[3], side[3] if side else front[3])
        places[PLAN] = (x_front, y_front + top + HEAD + 2 - plan[1])
    offset = 0.0
    for n, v in enumerate(views):
        key = v.view.key
        box = boxes[key]
        pen = Pen(doc, msp, scale, (offset - box[0] * scale, 0.0))
        offset += (box[2] - box[0]) * scale + 500
        _view(v, pen, labels[key])
        frame.viewport(pen, places[key])
        under = places[key][1] + (box[1] if key == PLAN else low)
        frame.title((places[key][0] + box[0] + 2, under - 7.5), str(n + 1),
                    tr(v.view.title), fmt.scale(scale))
    if plan and side:  # the corner: the isometric view
        x0 = frame.x0 + 4 if at_left else x_front + max(front[2], plan[2]) + GAP
        x1 = x_front + plan[0] - GAP if at_left else frame.x1 - 4
        y0 = places[PLAN][1] + plan[1] + 2
        y1 = frame.y1 - 4
        if x1 - x0 > 50 and y1 - y0 > 25:
            _isometric(doc, frame, items, detail, by_key[FRONT], (x0, y0, x1, y1), offset,
                       str(len(views) + 1))


def _side_at_left(front: _Picture, side: _Picture) -> bool:
    return float(side.projection.axes[2] @ front.projection.axes[0]) < 0


def _isometric(doc, frame: Frame, items, detail, front: _Picture, room, offset: float,
               number: str) -> None:
    axes = front.projection.axes
    side = -1.0 if any(v.key == SIDE and np.dot(v.toward, axes[0]) < 0 for v in detail.views
                       ) else 1.0
    toward = axes[2] + 0.9 * side * axes[0] + 0.6 * axes[1]
    picture = project(items, toward, axes[1],
                      {n for n, i in detail.items.items() if i.clear})
    lines = picture.lines()
    points = np.concatenate([np.array(v.segments).reshape(-1, 2) for v in lines.values()])
    low, high = points.min(axis=0), points.max(axis=0)
    size = high - low
    scale = max(size[0] / (room[2] - room[0] - 4), size[1] / (room[3] - room[1] - 4))
    pen = Pen(doc, doc.modelspace(), scale, (offset - low[0], -low[1]))
    helper = {n: i.layer for n, i in detail.items.items()}
    for name, v in lines.items():
        for p, q in v.segments:
            pen.line(p, q, helper.get(name, "S-METL-BOLT"), lineweight=18)
    middle = (low + high) / 2 / scale
    frame.viewport(pen, ((room[0] + room[2]) / 2 - middle[0], (room[1] + room[3]) / 2
                         - middle[1]))
    frame.title((room[0], room[1] - 8), number, tr("VISTA ISOMÉTRICA"), tr("SIN ESCALA"))


TABLE = 128.0
"""Width of the bill of materials and the notes on paper [mm]."""


def _table(frame: Frame, bill: list[Row], fmt: Format, x: float, top: float) -> float:
    """The bill of materials from its upper left corner; returns where it ends."""
    pen, layer = frame.pen, "S-ANNO-SCHD"
    columns = ((tr("MARCA"), 14.5), (tr("CANT."), 12.5), (tr("DESCRIPCIÓN"), 51.0),
               (tr("MATERIAL"), 30.0), (tr("PESO"), 20.0))
    edges = [x]
    for _, w in columns:
        edges.append(edges[-1] + w)
    pen.text(tr("LISTA DE MATERIALES"), (x, top - 3.5), SUBTITLE, "S-ANNO-TITL")
    y = top - 6
    start = y
    pen.line((x, y), (edges[-1], y), layer, lineweight=35)

    def row(cells: list[str], heavy: bool = False) -> None:
        nonlocal y
        lines = [fit(c, w - 2.4, TEXT) for c, (_, w) in zip(cells, columns, strict=True)]
        tall = 1.8 + 3.8 * max(map(len, lines))
        for text, left in zip(lines, edges[:-1], strict=True):
            for i, line in enumerate(text):
                pen.text(line, (left + 1.2, y - 3.6 - 3.8 * i), layer=layer)
        y -= tall
        pen.line((x, y), (edges[-1], y), layer, lineweight=35 if heavy else 18)

    row([c for c, _ in columns], True)
    for r in bill:
        row([r.mark, str(r.quantity), r.description, r.material or tr("POR DEFINIR"),
             fmt.mass(r.mass) if r.mass else "-"])
    total = sum(r.mass for r in bill)
    row(["", "", tr("PESO DE PLACAS Y ÁNGULOS"), "", fmt.mass(total) if total else "-"], True)
    for e in edges:
        pen.line((e, start), (e, y), layer, lineweight=18)
    return y


def _notes(frame: Frame, detail: Detail, fmt: Format, x: float, top: float) -> float:
    pen, layer = frame.pen, "S-ANNO-NOTE"
    pen.text(tr("NOTAS"), (x, top - 3.5), SUBTITLE, "S-ANNO-TITL")
    y = top - 8.5
    notes = [tr("COTAS EN PULGADAS.") if fmt.imperial else tr("COTAS EN MILÍMETROS.")]
    if detail.electrode:
        notes.append(tr("SOLDADURAS CON ELECTRODO {e}. SÍMBOLOS SEGÚN AWS A2.4.",
                        e=detail.electrode))
    for b in detail.bolts:
        if b.stud:
            notes.append(tr("Pernos de cabeza Ø{d} soldados a la placa por arco.",
                            d=fmt.length(b.diameter)))
            continue
        notes.append(f"{tr(b.label)} Ø{fmt.length(b.diameter)} {b.grade}: "
                     + (b.joint and f"{tr(b.joint)}; ")
                     + (tr("agujeros {k}", k=b.kind or f"Ø{fmt.length(b.hole)}") if b.hole
                        else tr("agujeros por definir"))
                     + ".")
    notes += [n(fmt) if callable(n) else n for n in detail.notes]
    notes = list(dict.fromkeys(notes))
    if any(b.row is None for b in detail.bolts):
        notes.append(tr("El agarre es el espesor de acero que aprieta cada perno; el largo "
                        "del perno lo define el taller."))
    if detail.missing:
        notes.append(tr("POR DEFINIR") + ": " + "; ".join(detail.missing) + ".")
    for i, note in enumerate(notes, 1):
        for j, line in enumerate(fit(note.upper(), TABLE - 7, TEXT)):
            if not j:
                pen.text(f"{i}.", (x, y), layer=layer)
            pen.text(line, (x + 6, y), layer=layer)
            y -= 4.0
        y -= 0.8
    return y


def _plate_sheets(doc, msp, detail: Detail, pieces: list[Plate], items, fmt: Format,
                  data: dict[str, str], number: int) -> None:
    """Details of the plates from left to right and from the top, with the bill of
    materials and the notes at the right of the first sheet."""
    frame = sheet(doc, f"S-{number}", fmt, {**data, "scale": tr("INDICADA")}, False)
    x = frame.x1 - TABLE - 4
    y = _table(frame, rows(detail, fmt, items, pieces), fmt, x, frame.y1 - 5)
    _notes(frame, detail, fmt, x, y - 6)
    limit = x - 4
    left, top, tall = frame.x0 + 4, frame.y1 - 4, 0.0
    offset = -500.0
    for p in pieces:
        head = [_described(p, fmt) if not p.part else f"{_described(p, fmt)}, {p.part}",
                p.item.grade or tr("POR DEFINIR"), tr("CANT. {n}", n=p.quantity)]
        title = f"{p.mark}  {tr(p.item.label)}".upper()
        wide = 14 + max(text_width(title, SUBTITLE), *(text_width(h) for h in head))
        size = max(p.shape.size)
        # the dimensions of sloped lines need more room
        sloped = any(_sloped(p, g) is not None for g in detail.slants)
        for scale in fmt.scales:
            if size / scale <= (225 if sloped else 130):
                break
        trial = new_document()
        pen = Pen(trial, trial.modelspace(), scale)
        draw_plate(pen, detail, p, fmt)
        box = [c / scale for c in pen.box()]
        w, h = max(box[2] - box[0], wide) + 8, box[3] - box[1] + 26
        if left + w > limit and left > frame.x0 + 5:
            left, top, tall = frame.x0 + 4, top - tall, 0.0
        if top - h < frame.y0 + 2 or left + w > limit:
            number += 1
            frame = sheet(doc, f"S-{number}", fmt, {**data, "scale": tr("INDICADA")}, False)
            limit = frame.x1 - 4
            left, top, tall = frame.x0 + 4, frame.y1 - 4, 0.0
        pen = Pen(doc, msp, scale, (offset - box[2] * scale, -2000.0 * 5))
        offset -= (box[2] - box[0]) * scale + 500
        draw_plate(pen, detail, p, fmt)
        frame.viewport(pen, (left + 1 - box[0], top - 1 - box[3]))
        y = top - 1 - (box[3] - box[1]) - 7
        frame.title((left, y), p.mark, tr(p.item.label).upper(), fmt.scale(scale))
        for i, line in enumerate(head):
            frame.pen.text(line, (left + 10, y - 7.8 - 3.9 * i), layer="S-ANNO-NOTE")
        left += w
        tall = max(tall, h)
