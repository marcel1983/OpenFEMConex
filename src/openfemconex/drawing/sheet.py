# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Sheets of the drawings: layers (U.S. National CAD Standard names), text, dimensions, weld
symbols (AWS A2.4), title block and viewports.

The model is at full size in millimetres. The height of a text or symbol is its height on
paper times the scale of its view.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

import ezdxf
from ezdxf import bbox, units
from ezdxf.enums import TextEntityAlignment as Align
from ezdxf.fonts import fonts

from openfemconex.i18n import tr

__all__ = ["Align", "Format", "Frame", "Pen", "new_document", "sheet", "text_width"]

LINETYPES = {"CENTER": [12.5, -2.5, 2.5, -2.5], "HIDDEN": [3.0, -1.5]}
"""Dashes (+) and gaps (-) in millimetres of paper."""

LAYERS = (  # name, colour on the screen, line type, line weight in 1/100 mm
    ("S-GRID", 8, "CENTER", 18), ("S-COLS", 4, "CONTINUOUS", 50),
    ("S-BEAM", 4, "CONTINUOUS", 50), ("S-METL", 2, "CONTINUOUS", 35),
    ("S-METL-BOLT", 6, "CONTINUOUS", 25), ("S-METL-WELD", 1, "CONTINUOUS", 25),
    ("S-ABLT", 1, "CONTINUOUS", 35), ("S-FNDN", 5, "CONTINUOUS", 50),
    ("S-FNDN-RBAR", 1, "CONTINUOUS", 70), ("S-BRAC", 6, "CONTINUOUS", 50),
    ("S-DETL-MBND", 8, "CONTINUOUS", 18), ("S-DETL-HIDD", 9, "HIDDEN", 25),
    ("S-ANNO-DIMS", 3, "CONTINUOUS", 25), ("S-ANNO-TEXT", 7, "CONTINUOUS", 25),
    ("S-ANNO-NOTE", 7, "CONTINUOUS", 25), ("S-ANNO-SYMB", 7, "CONTINUOUS", 25),
    ("S-ANNO-TITL", 7, "CONTINUOUS", 35), ("S-ANNO-SCHD", 7, "CONTINUOUS", 25),
    ("S-ANNO-TTLB", 7, "CONTINUOUS", 50), ("S-ANNO-NPLT", 8, "CONTINUOUS", 18),
)
FONT = "arial.ttf"
STYLE = "EST"
TEXT, SUBTITLE, TITLE, SHEET = 2.5, 3.5, 5.0, 7.0
"""Heights of the text on paper [mm]."""

IMPERIAL_SCALES = {1: 'TAMAÑO REAL', 2: "6\"=1'-0\"", 4: "3\"=1'-0\"", 8: "1 1/2\"=1'-0\"",
                   12: "1\"=1'-0\"", 16: "3/4\"=1'-0\"", 24: "1/2\"=1'-0\"",
                   48: "1/4\"=1'-0\"", 96: "1/8\"=1'-0\""}
METRIC_SCALES = (1, 2, 5, 10, 20, 50, 100)


@dataclass(frozen=True)
class Format:
    """How the drawing writes lengths, weights and scales, and the size of its paper."""

    imperial: bool = False

    @property
    def paper(self) -> tuple[float, float]:
        return (431.8, 279.4) if self.imperial else (420.0, 297.0)  # ANSI B, ISO A3

    @property
    def scales(self) -> tuple[int, ...]:
        return tuple(IMPERIAL_SCALES) if self.imperial else METRIC_SCALES

    def scale(self, value: float) -> str:
        if self.imperial:
            text = IMPERIAL_SCALES[int(value)]
            return tr(text) if value == 1 else text
        return f"1:{value:g}"

    def length(self, mm: float) -> str:
        """A length: inches with fractions to 1/16, or millimetres with one decimal."""
        if not self.imperial:
            return f"{math.floor(mm * 10 + 0.55) / 10:.1f}".removesuffix(".0")
        inches = mm / 25.4
        near = Fraction(round(inches * 16), 16)
        if abs(float(near) - inches) > 0.004:
            return f'{inches:.3f}"'
        whole, rest = divmod(near, 1)
        if not rest:
            return f'{whole}"'
        return f'{whole} {rest}"' if whole else f'{rest}"'

    def mass(self, kg: float) -> str:
        return f"{kg / 0.45359237:.1f} lb" if self.imperial else f"{kg:.1f} kg"


def new_document() -> Any:
    doc = ezdxf.new("R2013")
    doc.units = units.MM
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LTSCALE"] = 1
    doc.header["$PSLTSCALE"] = 1  # the same dashes in every viewport
    for name, pattern in LINETYPES.items():
        doc.linetypes.add(name, pattern=[sum(abs(v) for v in pattern), *pattern])
    doc.styles.add(STYLE, font=FONT)
    for name, color, linetype, weight in LAYERS:
        doc.layers.add(name, color=color, linetype=linetype, lineweight=weight)
    doc.layers.get("S-ANNO-NPLT").dxf.plot = 0
    return doc


def text_width(text: str, height: float = TEXT) -> float:
    return float(fonts.make_font(FONT, height).text_width(text))


def _dimstyle(doc, scale: float) -> str:
    name = f"EST-{scale:g}"
    if name not in doc.dimstyles:
        doc.dimstyles.add(name, dxfattribs={
            "dimtxsty": STYLE, "dimscale": scale, "dimtxt": TEXT, "dimasz": 2.0, "dimexe": 1.25,
            "dimexo": 1.5, "dimgap": 0.8, "dimtad": 1, "dimtih": 0, "dimtoh": 0, "dimlunit": 2,
            "dimdec": 1, "dimdsep": ord("."), "dimzin": 8, "dimlwd": 25, "dimlwe": 18,
            "dimtmove": 0})
    return name


@dataclass
class Pen:
    """Draws in the model space, or in a sheet, at one scale and from one origin."""

    doc: Any
    space: Any
    scale: float = 1.0
    origin: tuple[float, float] = (0.0, 0.0)

    def __post_init__(self) -> None:
        self.first = len(self.space)

    @property
    def entities(self) -> list:
        return list(self.space)[self.first:]

    def at(self, p) -> tuple[float, float]:
        return float(p[0]) + self.origin[0], float(p[1]) + self.origin[1]

    def line(self, p, q, layer: str, **attribs) -> None:
        self.space.add_line(self.at(p), self.at(q), dxfattribs={"layer": layer, **attribs})

    def polyline(self, points, layer: str, close: bool = True, **attribs) -> None:
        self.space.add_lwpolyline([self.at(p) for p in points], close=close,
                                  dxfattribs={"layer": layer, **attribs})

    def circle(self, center, radius: float, layer: str) -> None:
        self.space.add_circle(self.at(center), radius, dxfattribs={"layer": layer})

    def slot(self, center, width: float, length: float, layer: str) -> None:
        """A slot along the horizontal."""
        x, y = self.at(center)
        r, h = width / 2, (length - width) / 2
        self.space.add_lwpolyline([(x - h, y - r, 0), (x + h, y - r, 1), (x + h, y + r, 0),
                                   (x - h, y + r, 1)], format="xyb", close=True,
                                  dxfattribs={"layer": layer})

    def solid(self, points, layer: str) -> None:
        self.space.add_solid([self.at(p) for p in points], dxfattribs={"layer": layer})

    def text(self, text: str, p, height: float = TEXT, layer: str = "S-ANNO-TEXT",
             align: Align = Align.LEFT) -> None:
        self.space.add_text(text, height=height * self.scale,
                            dxfattribs={"layer": layer, "style": STYLE}
                            ).set_placement(self.at(p), align=align)

    def arrow(self, tip, away) -> None:
        angle = math.atan2(away[1] - tip[1], away[0] - tip[0])
        a, w = 2.5 * self.scale, 0.42 * self.scale
        x, y = tip[0] + a * math.cos(angle), tip[1] + a * math.sin(angle)
        nx, ny = -math.sin(angle) * w, math.cos(angle) * w
        self.solid([tip, (x + nx, y + ny), (x - nx, y - ny)], "S-ANNO-SYMB")

    def leader(self, tip, elbow, end) -> None:
        self.line(tip, elbow, "S-ANNO-SYMB")
        self.line(elbow, end, "S-ANNO-SYMB")
        self.arrow(tip, elbow)

    def dimension(self, p1, p2, base: float, vertical: bool, fmt: Format,
                  text: str = "", place: int = 0) -> None:
        """A linear dimension whose line is at the coordinate ``base``. A text wider than
        its dimension goes before it (``place`` -1), after it (1) or to the other side of
        the line (0)."""
        size = abs(p2[1] - p1[1]) if vertical else abs(p2[0] - p1[0])
        if not text and fmt.length(size) != f"{size:.1f}".removesuffix(".0"):
            text = fmt.length(size)
        at = (base, p1[1]) if vertical else (p1[0], base)
        location = None
        k = 1 if vertical else 0
        wide = text_width(text or fmt.length(size)) * self.scale
        if wide > size - 0.8 * self.scale:
            low, high = sorted((p1[k], p2[k]))
            along = {-1: low - wide / 2 - 0.8 * self.scale, 0: (low + high) / 2,
                     1: high + wide / 2 + 0.8 * self.scale}[place]
            # above the line, as the others; below it between two dimensions
            away = (2.05 if place else -2.05) * self.scale
            location = self.at((base - away, along) if vertical else (along, base + away))
        self.space.add_linear_dim(
            location=location, base=self.at(at), p1=self.at(p1), p2=self.at(p2),
            angle=90 if vertical else 0, text=text or "<>",
            dimstyle=_dimstyle(self.doc, self.scale),
            dxfattribs={"layer": "S-ANNO-DIMS"}).render()

    def aligned(self, p1, p2, base: float, fmt: Format, text: str = "") -> None:
        """A dimension parallel to the line from ``p1`` to ``p2``, ``base`` at its left."""
        size = math.dist(p1, p2)
        if p2[0] < p1[0] - 1e-6 or (abs(p2[0] - p1[0]) <= 1e-6 and p2[1] < p1[1]):
            p1, p2, base = p2, p1, -base  # its text reads from below or from the right
        self.space.add_aligned_dim(
            p1=self.at(p1), p2=self.at(p2), distance=base, text=text or fmt.length(size),
            dimstyle=_dimstyle(self.doc, self.scale),
            dxfattribs={"layer": "S-ANNO-DIMS"}).render()

    def angle(self, center, first: float, last: float, radius: float, sides=(True, True)
              ) -> None:
        """An arc with its angle between two directions [rad], less than 180° apart; ``sides``
        draws each direction."""
        s, layer = self.scale, "S-ANNO-DIMS"
        turn = (last - first + math.pi) % (2 * math.pi) - math.pi
        a, b = (first, first + turn) if turn > 0 else (first + turn, first)
        self.space.add_arc(self.at(center), radius, math.degrees(a), math.degrees(b),
                           dxfattribs={"layer": layer})

        def out(angle: float, r: float) -> tuple[float, float]:
            return center[0] + r * math.cos(angle), center[1] + r * math.sin(angle)

        for angle, shown in ((first, sides[0]), (last, sides[1])):
            if shown:
                self.line(center, out(angle, radius + 1.5 * s), layer)
        text = f"{math.degrees(abs(turn)):.1f}".removesuffix(".0") + "°"
        half = abs(math.cos((a + b) / 2)) * text_width(text) / 2
        self.text(text, out((a + b) / 2, radius + (1.8 + half) * s), layer=layer,
                  align=Align.MIDDLE_CENTER)

    def weld(self, tip, elbow, *, kind: str = "fillet", size: str = "", other: str = "",
             sides: str = "arrow", length: str = "", around: bool = False, field: bool = False,
             tail: str = "", direction: int = 1) -> float:
        """An AWS A2.4 symbol whose reference line starts at ``elbow``; returns its length on
        paper. ``sides``: arrow (below the line), other (above) or both."""
        s, layer = self.scale, "S-ANNO-SYMB"
        x, y = elbow
        before = max(text_width(size), text_width(other)) + 3.0
        after = text_width(length) + 6.0
        reach = before + after
        end = (x + direction * reach * s, y)
        self.leader(tip, elbow, end)
        left = min(x, end[0]) + before * s  # the vertical leg is always at the left
        for sign in {"arrow": (-1,), "other": (1,), "both": (-1, 1)}[sides]:
            if kind == "fillet":
                self.polyline([(left, y), (left, y + sign * 3 * s), (left + 3 * s, y)], layer,
                              close=False)
            elif kind == "bevel":
                self.line((left, y), (left, y + sign * 3 * s), layer)
                self.line((left, y), (left + 3 * s, y + sign * 3 * s), layer)
            else:  # flare bevel
                self.line((left, y), (left, y + sign * 3 * s), layer)
                x_, y_ = self.at((left + 3.6 * s, y))
                self.space.add_arc((x_, y_ + sign * 3 * s), 3 * s,
                                   *((180, 270) if sign > 0 else (90, 180)),
                                   dxfattribs={"layer": layer})
            middle = y + sign * 1.9 * s
            value = (other or size) if sign > 0 and sides == "both" else size
            if value:
                self.text(value, (left - 0.8 * s, middle), layer=layer,
                          align=Align.MIDDLE_RIGHT)
            if length:
                self.text(length, (left + 3.8 * s, middle), layer=layer,
                          align=Align.MIDDLE_LEFT)
        if around:
            self.circle(elbow, 1.2 * s, layer)
        if field:
            self.line(elbow, (x, y + 6 * s), layer)
            self.solid([(x, y + 6 * s), (x, y + 4 * s), (x + direction * 3 * s, y + 5 * s)],
                       layer)
        if tail:
            for sign in (-1, 1):
                self.line(end, (end[0] + direction * 2.5 * s, y + sign * 2.5 * s), layer)
            self.text(tail, (end[0] + direction * 3.2 * s, y), layer=layer,
                      align=Align.MIDDLE_LEFT if direction > 0 else Align.MIDDLE_RIGHT)
            reach += 4.0 + text_width(tail)
        return reach

    def box(self) -> tuple[float, float, float, float]:
        """x0, y0, x1, y1 of what was drawn, from the origin."""
        box = bbox.extents(self.entities)
        return (box.extmin.x - self.origin[0], box.extmin.y - self.origin[1],
                box.extmax.x - self.origin[0], box.extmax.y - self.origin[1])


@dataclass
class Frame:
    """A sheet and its free area."""

    pen: Pen
    x0: float
    y0: float
    x1: float
    y1: float

    def viewport(self, view: Pen, origin: tuple[float, float], margin: float = 3.0) -> None:
        """Show a view with its origin at a point of the sheet."""
        x0, y0, x1, y1 = view.box()
        s = view.scale
        width, height = (x1 - x0) / s + 2 * margin, (y1 - y0) / s + 2 * margin
        middle = (x0 + x1) / 2, (y0 + y1) / 2
        self.pen.space.add_viewport(
            center=(origin[0] + middle[0] / s, origin[1] + middle[1] / s), size=(width, height),
            view_center_point=view.at(middle), view_height=height * s,
            dxfattribs={"layer": "S-ANNO-NPLT"})

    def title(self, p, number: str, title: str, scale: str) -> None:
        x, y = p
        pen, layer = self.pen, "S-ANNO-TITL"
        pen.circle((x + 4, y), 4, layer)
        pen.text(number, (x + 4, y), SUBTITLE, layer, Align.MIDDLE_CENTER)
        pen.text(title, (x + 10, y + 1.2), SUBTITLE, layer)
        pen.line((x + 8, y), (x + 12 + text_width(title, SUBTITLE), y), layer)
        pen.text(scale, (x + 10, y - 3.8), TEXT, layer)


def fit(text: str, width: float, height: float) -> list[str]:
    """The text in lines no wider than ``width``."""
    lines: list[str] = []
    for word in text.split():
        if lines and text_width(f"{lines[-1]} {word}", height) <= width:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines or [""]


def sheet(doc, name: str, fmt: Format, data: dict[str, str], first: bool) -> Frame:
    """A sheet with its frame and its title block at the right; missing data shows «-»."""
    width, height = fmt.paper
    if first:
        doc.layouts.rename("Layout1", name)
    else:
        doc.layouts.new(name)
    space = doc.layout(name)
    space.page_setup(size=(width, height), margins=(0, 0, 0, 0), units="mm")
    x0, y0, x1, y1 = 20.0, 10.0, width - 10, height - 10
    left = x1 - 65
    pen = Pen(doc, space)
    layer = "S-ANNO-TTLB"
    pen.polyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, lineweight=70)
    pen.line((left, y0), (left, y1), layer)
    rows = (  # from the bottom: height, label, key, height of the text
        (22, "LÁMINA", "sheet", SHEET), (28, "CONTENIDO", "title", SUBTITLE),
        (11, "ESCALA", "scale", TEXT), (11, "FECHA", "date", TEXT),
        (11, "REVISÓ", "checked", TEXT), (11, "DIBUJÓ", "drawn", TEXT),
        (11, "DISEÑÓ", "engineer", TEXT), (11, "REVISIÓN", "revision", TEXT),
        (14, "NÚMERO DE PROYECTO", "number", TEXT), (14, "UBICACIÓN", "place", TEXT),
        (14, "CLIENTE", "client", TEXT), (24, "PROYECTO", "project", SUBTITLE),
    )
    data = {**data, "sheet": name}
    y = y0
    for tall, label, key, size in rows:
        pen.line((left, y + tall), (x1, y + tall), layer, lineweight=25)
        pen.text(tr(label), (left + 2, y + tall - 1.5), layer=layer, align=Align.TOP_LEFT)
        value, room = data.get(key, "").strip() or "-", tall - 5
        lines = fit(value, 61, size)
        if 1.5 * size * len(lines) > room:  # a long one, in smaller letters
            size = TEXT
            lines = fit(value, 61, size)[:max(1, int(room / (1.5 * size)))]
        step = 1.5 * size
        middle = y + (tall - 4) / 2 + step * (len(lines) - 1) / 2
        for i, line in enumerate(lines):
            pen.text(line, ((left + x1) / 2, middle - i * step), size, layer,
                     Align.MIDDLE_CENTER)
        y += tall
    note = tr("Dibujo de detalle para preparar el plano de taller. Lo revisa y aprueba el "
              "ingeniero responsable.").upper()
    lines = fit(note, 60, TEXT)
    for i, line in enumerate(lines):
        pen.text(line, ((left + x1) / 2, (y + y1) / 2 + 2 * (len(lines) - 1) - 4 * i),
                 layer=layer, align=Align.MIDDLE_CENTER)
    return Frame(pen, x0, y0, left, y1)
