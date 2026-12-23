# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the beam continuous over a column.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_beam_on_column_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/vc_*.png`` in Spanish and English. The
drawings are the program's own SVG sketches, written here; they are not taken from AISC
or any other source.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_shear_tab_help import DEFS, STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"
COLUMN = 'style="fill:#c9d5e2;stroke:#4f6f93;stroke-width:1.2"'
PLATE = 'style="fill:#5b7ba6;stroke:#3d5676;stroke-width:1"'
STIFF = 'style="fill:#3f5f88"'
BOLT = 'style="fill:#d98c3f;stroke:#9a5a1c;stroke-width:.8"'
STRIP = 'style="fill:#e9b7ae;stroke:#c0392b;stroke-width:1.4"'
BRACE = 'style="stroke:#c98f3a;stroke-width:6;stroke-linecap:round"'
GROUND = 'class="sup"'
DIM = 'class="dim" marker-start="url(#ad)" marker-end="url(#ad)"'


def _line(x1, y1, x2, y2, attrs: str) -> str:
    return f'<line {attrs} x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>'


def _arrow(x1, y1, x2, y2, kind: str) -> str:
    return _line(x1, y1, x2, y2, f'class="l{kind}" marker-end="url(#a{kind})"')


def _text(x: float, y: float, text: str, cls: str = "lbl", anchor: str = "start") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" text-anchor="{anchor}">{text}</text>'


def _rect(x, y, w, h, attrs: str) -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" {attrs}/>'


def _path(d: str, attrs: str) -> str:
    return f'<path d="{d}" {attrs}/>'


def _svg(w: int, h: int, body: str) -> str:
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{DEFS}{body}'
            + _text(14, h - 12, "$legend", "m") + "</svg>")


def _elevation(cx: float, top: float, *, left: float = 84, right: float = 84, d: float = 78,
               col: float = 40, depth: float = 70, plate: float = 76, tp: float = 6,
               bolts: bool = True, stiff: bool = False) -> str:
    """Beam from the side, over the plate and the top of the column at ``cx``."""
    x0, x1 = cx - left, cx + right
    low = top + d
    out = _rect(x0, top + 6, x1 - x0, d - 12, 'class="web"')
    out += _rect(x0, top, x1 - x0, 6, 'class="flg"') + _rect(x0, low - 6, x1 - x0, 6,
                                                             'class="flg"')
    if stiff:
        for x in (cx - col / 2 + 2, cx + col / 2 - 2):
            out += _rect(x - 2, top + 6, 4, d - 12, STIFF)
    out += _rect(cx - col / 2, low + tp, col, depth, COLUMN)
    out += _rect(cx - plate / 2, low, plate, tp, PLATE)
    if bolts:
        for x in (cx - plate / 2 + 9, cx + plate / 2 - 9):
            out += _rect(x - 2.5, low - 12, 5, tp + 18, BOLT)
            out += _rect(x - 5, low - 11, 10, 5, BOLT) + _rect(x - 5, low + tp, 10, 5, BOLT)
    return out


def _configurations() -> str:
    cells = (_elevation(96, 30), _elevation(96, 30, stiff=True),
             _elevation(96, 30, bolts=False, plate=52, stiff=True),
             _elevation(96, 30, right=44, stiff=True))
    out = ""
    for i, cell in enumerate(cells):
        out += (f'<g transform="translate({12 + i * 200},0)">{cell}'
                + _text(96, 212, f"$c{i}", "b", "middle")
                + _text(96, 231, f"$n{i}", "m", "middle") + "</g>")
    return _svg(820, 268, out)


def _moment(x: float, y: float, side: int) -> str:
    """Moment that puts the bottom flange in tension on the side ``side`` of the joint."""
    return _path(f"M{x} {y + 26}A30 30 0 0 {1 if side < 0 else 0} {x} {y - 26}",
                 'class="lv" marker-end="url(#av)"')


def _forces() -> str:
    cx, top = 200.0, 70.0
    out = _elevation(cx, top, left=110, right=110, d=100, col=56, plate=104, depth=90)
    for x, name in ((cx - 128, "1"), (cx + 128, "2")):
        out += _arrow(x, top + 18, x, top + 82, "s")
        out += _text(x - 8 if name == "1" else x + 8, top + 58, f"V{name}", "lbl s",
                     "end" if name == "1" else "start")
    out += _moment(cx - 104, top + 132, -1) + _text(cx - 150, top + 140, "M1")
    out += _moment(cx + 104, top + 132, 1) + _text(cx + 126, top + 140, "M2")
    out += _arrow(cx, 22, cx, top - 3, "c") + _text(cx + 8, 40, "P", "lbl c")
    out += _arrow(cx + 40, 46, cx + 92, 46, "s") + _text(cx + 98, 50, "Hx", "lbl s")
    # bolts pivot at the face of the column
    c2, low = 510.0, 150.0
    out += _elevation(c2, 60, left=88, right=88, d=90, col=70, plate=136, depth=100)
    out += _arrow(c2 - 59, low + 24, c2 - 59, low + 64, "t") + _text(c2 - 78, low + 62, "T",
                                                                   "lbl t")
    out += _arrow(c2 + 33, low + 62, c2 + 33, low + 10, "c") + _text(c2 + 42, low + 50, "C",
                                                                   "lbl c")
    out += _line(c2 - 59, low + 84, c2 + 33, low + 84, DIM)
    # strip of the column wall under the web, across the beam
    c3 = 730.0
    out += _rect(c3 - 38, 60, 76, 8, 'class="flg"') + _rect(c3 - 38, 142, 76, 8, 'class="flg"')
    out += _rect(c3 - 4, 68, 8, 74, 'class="web"')
    out += _rect(c3 - 56, 150, 112, 7, PLATE) + _rect(c3 - 48, 157, 96, 92, COLUMN)
    out += _rect(c3 - 30, 157, 60, 34, STRIP)
    out += _line(c3 - 9, 142, c3 - 30, 157, 'class="dash"')
    out += _line(c3 + 9, 142, c3 + 30, 157, 'class="dash"')
    out += _line(c3 - 30, 206, c3 + 30, 206, DIM) + _text(c3, 222, "w", "lbl", "middle")
    for i, x in enumerate((cx, c2, c3)):
        out += _text(x, 284, f"$c{i}", "b", "middle") + _text(x, 303, f"$n{i}", "m", "middle")
    return _svg(840, 342, out)


def _section(cx: float, dx: float = 0.0, stiff: bool = False) -> str:
    """Section across the beam; ``dx``: sway of the bottom flange and the column top."""
    top, low = 60.0, 150.0
    out = _path(f"M{cx - 4} {top + 8}L{cx + 4} {top + 8}L{cx + 4 + dx} {low - 8}"
                f"L{cx - 4 + dx} {low - 8}z", 'class="web"')
    out += _rect(cx - 36, top, 72, 8, 'class="flg"') + _rect(cx - 36 + dx, low - 8, 72, 8,
                                                             'class="flg"')
    if stiff:
        out += _rect(cx - 34, top + 8, 29, 74, STIFF) + _rect(cx + 5, top + 8, 29, 74, STIFF)
    out += _rect(cx - 46 + dx, low, 92, 7, PLATE)
    out += _path(f"M{cx - 30 + dx} {low + 7}H{cx + 30 + dx}L{cx + 30} 262H{cx - 30}z", COLUMN)
    # the top flange is held
    out += _line(cx + 36, top + 4, cx + 62, top + 4, GROUND)
    out += "".join(_line(cx + 62, top - 8 + 6 * k, cx + 70, top - 14 + 6 * k, GROUND)
                   for k in range(5)) + _line(cx + 62, top - 12, cx + 62, top + 20, GROUND)
    # pin at the base
    return out + _path(f"M{cx} 262L{cx - 12} 280H{cx + 12}z", GROUND)


def _restraint() -> str:
    out = ""
    x = [120.0, 400.0, 680.0]
    out += _line(x[0] - 38, 146, x[0] - 88, 70, BRACE) + _section(x[0])
    out += _arrow(x[0] + 96, 146, x[0] + 44, 146, "t") + _text(x[0] + 60, 138, "P_br", "lbl t")
    out += _section(x[1], stiff=True)
    out += _arrow(x[1] + 96, 146, x[1] + 44, 146, "t") + _text(x[1] + 60, 138, "P_br", "lbl t")
    out += _section(x[2], dx=30.0)
    out += _line(x[2], 40, x[2], 270, 'class="dash"')
    for i, cx in enumerate(x):
        out += _text(cx, 308, f"$c{i}", "b", "middle") + _text(cx, 327, f"$n{i}", "m", "middle")
        out += _text(cx, 344, f"$m{i}", "m", "middle")
    return _svg(820, 382, out).replace("P_br", 'P<tspan dy="4" font-size="10">br</tspan>')


def _slope() -> str:
    """The sloped support, and the reaction resolved in the axes of the beam."""
    cx, low, a = 220.0, 150.0, 12.0
    # the column is vertical, cut by the underside of the plate
    tan = math.tan(math.radians(a))
    y0 = low + 7 / math.cos(math.radians(a))
    out = _path(f"M{cx - 26} {y0 + 26 * tan:.1f}L{cx + 26} {y0 - 26 * tan:.1f}V252H{cx - 26}z",
                COLUMN)
    beam = _rect(cx - 150, low - 84, 300, 84, 'class="web"')
    beam += _rect(cx - 150, low - 84, 300, 7, 'class="flg"')
    beam += _rect(cx - 150, low - 7, 300, 7, 'class="flg"') + _rect(cx - 56, low, 112, 7, PLATE)
    for x in (cx - 45, cx + 45):
        beam += _rect(x - 2.5, low - 14, 5, 28, BOLT)
        beam += _rect(x - 5, low - 12, 10, 5, BOLT) + _rect(x - 5, low + 7, 10, 5, BOLT)
    for x in (cx - 24, cx + 24):
        beam += _rect(x - 2, low - 77, 4, 70, STIFF)
    out += f'<g transform="rotate({-a} {cx} {low})">{beam}</g>'
    # slope
    out += _line(cx + 60, 236, cx + 150, 236, 'class="dash"')
    out += _line(cx + 60, 236, cx + 150, 236 - 90 * tan, 'class="dash"')
    out += _text(cx + 156, 230, "θ")
    out += _arrow(cx - 16, 14, cx - 16, 58, "c") + _text(cx - 34, 34, "R", "lbl c", "end")
    # triangle of forces, drawn with a larger angle to be read
    x, y, b = 590.0, 60.0, math.radians(22)
    R = 150.0
    foot = (x + R * math.cos(b) * math.sin(b), y + R * math.cos(b) ** 2)
    out += _arrow(x, y, x, y + R, "c") + _text(x - 10, y + R / 2, "R", "lbl c", "end")
    out += _arrow(x, y, *foot, "s") + _text(foot[0] - 8, y + 58, "$n", "lbl s")
    out += _arrow(*foot, x + 3, y + R - 1, "t") + _text(x + 34, y + R + 8, "$t", "lbl t")
    for i, cx in enumerate((cx, x + 20)):
        out += _text(cx, 284, f"$c{i}", "b", "middle") + _text(cx, 303, f"$n{i}", "m", "middle")
    return _svg(820, 342, out)


def _variable() -> str:
    """Tapered beam and beam with a haunch, and the force at a break of the flange."""
    out = ""
    low, half = 170.0, 40.0
    # tapered: the bottom flange rises from the end of its flat part
    cx, reach, rise = 150.0, 130.0, 26.0
    top = 74.0
    out += _path(f"M{cx - reach} {top}H{cx + reach}V{low - rise}L{cx + half} {low}H{cx - half}"
                 f"L{cx - reach} {low - rise}z", 'class="web"')
    flange = (f"M{cx - reach} {low - rise}L{cx - half} {low}H{cx + half}L{cx + reach} "
              f"{low - rise}v-6L{cx + half} {low - 6}H{cx - half}L{cx - reach} {low - rise - 6}z")
    out += _rect(cx - reach, top, 2 * reach, 6, 'class="flg"') + _path(flange, 'class="flg"')
    # haunched: a rolled beam and a haunch under it
    c2, tip, under = 425.0, 104.0, 34.0
    beam = low - under
    out += _rect(c2 - reach, top, 2 * reach, beam - top, 'class="web"')
    out += _path(f"M{c2 - tip} {beam}L{c2 - half} {low}H{c2 + half}L{c2 + tip} {beam}z",
                 'class="web"')
    for y in (top, beam - 6):
        out += _rect(c2 - reach, y, 2 * reach, 6, 'class="flg"')
    out += _path(f"M{c2 - tip} {beam}L{c2 - half} {low}H{c2 + half}L{c2 + tip} {beam}h-16"
                 f"L{c2 + half} {low - 6}H{c2 - half}L{c2 - tip + 16} {beam}z", 'class="flg"')
    for c, y1 in ((cx, top + 6), (c2, top + 6)):
        for x in (c - half, c + half):
            out += _rect(x - 2, y1, 4, low - 6 - y1, STIFF)
        out += _rect(c - 34, low, 68, 7, PLATE) + _rect(c - 22, low + 7, 44, 70, COLUMN)
        out += _line(c - half, low + 88, c + half, low + 88, DIM)
        out += _text(c + half + 8, low + 92, "$flat", "m")
    # break of a compressed flange
    x, y, a = 700.0, 150.0, math.radians(24)
    c, s = math.cos(a), math.sin(a)
    out += _path(f"M{x - 100} {y - 90}H{x + 100}V{y - 100 * math.tan(a):.1f}L{x} {y}H{x - 100}z",
                 'class="web"')
    out += _path(f"M{x - 100} {y}H{x}L{x + 100} {y - 100 * math.tan(a):.1f}v-8L{x} {y - 8}"
                 f"H{x - 100}z", 'class="flg"')
    out += _arrow(x - 92, y + 14, x - 22, y + 14, "c") + _text(x - 92, y + 32, "F", "lbl c")
    out += _arrow(x + 96 * c + 12, y - 96 * s + 32, x + 28 * c + 12, y - 28 * s + 32, "c")
    out += _text(x + 76, y + 20, "F", "lbl c")
    out += _arrow(x, y + 6, x, y + 62, "t") + _text(x + 8, y + 56, "F $sin α", "lbl t")
    out += _line(x, y, x + 60, y, 'class="dash"') + _text(x + 38, y - 4, "α", "m")
    for i, c in enumerate((cx, c2, x)):
        out += _text(c, 290, f"$c{i}", "b", "middle") + _text(c, 309, f"$n{i}", "m", "middle")
    return _svg(840, 348, out)


FIGURES = {"configuraciones": Template(_configurations()), "fuerzas": Template(_forces()),
           "sujecion": Template(_restraint()), "pendiente": Template(_slope()),
           "variable": Template(_variable())}

TEXTS = {
    "es": {
        "configuraciones": {
            "c0": "VC-1", "n0": "Placa apernada", "c1": "VC-2", "n1": "Con atiezadores",
            "c2": "VC-3", "n2": "Soldada", "c3": "VC-4", "n3": "Cerca del extremo",
            "legend": "Elevaciones. Croquis propios del programa, sin escala."},
        "fuerzas": {
            "c0": "Fuerzas de la viga", "n0": "sentidos positivos; Hy, a lo ancho",
            "c1": "Los pernos", "n1": "giran sobre la cara comprimida",
            "c2": "La columna", "n2": "trabaja la franja w bajo el alma",
            "legend": "Las dos primeras de lado; la última, de frente. Croquis propios, sin "
                      "escala."},
        "sujecion": {
            "c0": "Riostra al ala inferior", "n0": "toma la fuerza de la sujeción;",
            "m0": "la junta queda sin ese momento",
            "c1": "Atiezadores de altura completa", "n1": "llevan la fuerza al ala superior;",
            "m1": "la junta recibe el momento P·d",
            "c2": "Sin sujeción", "n2": "la cabeza de la columna se va de lado:",
            "m2": "el apoyo no cumple",
            "legend": "Cortes a lo ancho de la viga; el ala superior está sujeta. Croquis "
                      "propios, sin escala."},
        "pendiente": {
            "n": "R cos θ, contra la placa", "t": "R sen θ, a lo largo de la placa",
            "c0": "La placa sigue a la viga", "n0": "la columna, vertical, se corta en bisel",
            "c1": "La reacción vertical R", "n1": "tiene una parte que toman pernos y soldadura",
            "legend": "El ángulo de la derecha está exagerado. Croquis propios, sin escala."},
        "variable": {
            "flat": "plana", "sin": "sen",
            "c0": "VC-7: altura variable", "n0": "viga armada de tres placas",
            "c1": "VC-8: acartelada", "n1": "viga W con una cartela debajo",
            "c2": "Quiebre del ala comprimida", "n2": "tira del ala hacia afuera del alma",
            "legend": "Con atiezadores en los quiebres. Croquis propios, sin escala."},
    },
    "en": {
        "configuraciones": {
            "c0": "VC-1", "n0": "Bolted plate", "c1": "VC-2", "n1": "With stiffeners",
            "c2": "VC-3", "n2": "Welded", "c3": "VC-4", "n3": "Near the beam end",
            "legend": "Elevations. The program's own sketches, not to scale."},
        "fuerzas": {
            "c0": "Forces of the beam", "n0": "positive directions; Hy, across it",
            "c1": "The bolts", "n1": "pivot at the face in compression",
            "c2": "The column", "n2": "the strip w under the web works",
            "legend": "The first two from the side; the last one from the front. The program's "
                      "own sketches, not to scale."},
        "sujecion": {
            "c0": "Brace to the bottom flange", "n0": "it takes the bracing force;",
            "m0": "the joint has no such moment",
            "c1": "Full-depth stiffeners", "n1": "carry the force to the top flange;",
            "m1": "the joint takes the moment P·d",
            "c2": "No restraint", "n2": "the top of the column sways:",
            "m2": "the support does not comply",
            "legend": "Sections across the beam; the top flange is held. The program's own "
                      "sketches, not to scale."},
        "pendiente": {
            "n": "R cos θ, against the plate", "t": "R sin θ, along the plate",
            "c0": "The plate follows the beam", "n0": "the vertical column is cut on a bevel",
            "c1": "The vertical reaction R", "n1": "has a part that bolts and weld take",
            "legend": "The angle on the right is exaggerated. The program's own sketches, not to "
                      "scale."},
        "variable": {
            "flat": "flat", "sin": "sin",
            "c0": "VC-7: variable depth", "n0": "built-up beam of three plates",
            "c1": "VC-8: haunched", "n1": "W beam with a haunch under it",
            "c2": "Break of the compressed flange", "n2": "pulls the flange off the web",
            "legend": "With stiffeners at the breaks. The program's own sketches, not to "
                      "scale."},
    },
}


def main() -> None:
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", help="Chrome or Chromium executable")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        page = browser.new_page(device_scale_factor=1)
        for lang, texts in TEXTS.items():
            (OUT / lang).mkdir(parents=True, exist_ok=True)
            for name, template in FIGURES.items():
                svg = template.substitute(texts[name])
                page.set_content(f"<!doctype html><meta charset=utf-8>{STYLE}"
                                 f"<div class=card>{svg}</div>")
                path = OUT / lang / f"vc_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
