# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the moment connections to HSS columns.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_hss_moment_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/mh_*.png`` in Spanish and English. The
drawings are the program's own SVG sketches, written here; they are not taken from
AISC or any other source.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_chevron_help import DIM, _arrow, _beam, _line, _text  # noqa: E402
from render_shear_tab_help import DEFS, STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"
TUBE = 'style="fill:#a9b4c2;stroke:#3e4a59;stroke-width:1.2"'
VOID = 'style="fill:#ffffff;stroke:#3e4a59;stroke-width:1"'
PLATE = 'style="fill:#6f93bd;stroke:#33567f;stroke-width:1.2"'
PLAN_PLATE = 'style="fill:#cfdcea;stroke:#33567f;stroke-width:1.4"'
STRIP = 'style="fill:#e8a55a;opacity:.55"'
FLANGE = 'style="fill:#b9cbdd;stroke:#4f6f93;stroke-width:1.2"'
WELD = 'style="fill:#b8651b"'
BOLT = 'style="fill:#ffffff;stroke:#1c2227;stroke-width:1.5"'


def _rect(x, y, w, h, style: str) -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" {style}/>'


def _path(points, style: str) -> str:
    return f'<path d="M{"L".join(f"{x:.1f} {y:.1f}" for x, y in points)}z" {style}/>'


def _svg(width: int, height: int, body: str) -> str:
    return (f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">{DEFS}{body}'
            + _text(14, height - 12, "$legend", "m") + "</svg>")


def _column(x0: float, x1: float, y0: float, y1: float) -> str:
    """Elevation of the tube, with its walls."""
    return (_rect(x0, y0, x1 - x0, y1 - y0, TUBE)
            + "".join(_line(x, y0, x, y1, 'class="dash"') for x in (x0 + 6, x1 - 6)))


def _web(x: float, y: float, gap: float) -> str:
    """Single plate on the web, with three bolts."""
    return _rect(x, y - 30, gap + 46, 60, PLATE) + "".join(
        f'<circle cx="{x + gap + 26:.1f}" cy="{y + v}" r="4" {BOLT}/>' for v in (-19, 0, 19))


FACE = ("direct", "internal")
"""Details with the beam flanges welded to the face."""
X0, X1, TOP, D = 70.0, 140.0, 100.0, 110.0
"""Column faces, top of the beam and its depth in the elevations."""


def _flange_bolts(x: float, n: int, plate: float) -> str:
    out = ""
    for i in range(n):
        for y in (TOP - plate - 5, TOP + D - 11):
            out += _rect(x + 24 * i - 3, y, 6, plate + 16, BOLT)
    return out


def _elevation(detail: str) -> str:
    gap = 0.0 if detail in FACE else 10.0
    tp, mid = 8.0, TOP + D / 2
    out = _beam(X1 + gap, 330, TOP, D, 8.0)
    out += _column(X0, X1, 34, 286) + _web(X1, mid, gap)
    if detail in FACE:
        for y, s in ((TOP, -1), (TOP + D, 1)):
            out += _path([(X1, y), (X1 + 9, y), (X1, y + 9 * s)], WELD)
        if detail == "internal":
            for y in (TOP, TOP + D - 8):
                out += _rect(X0 + 6, y, X1 - X0 - 12, 8, PLATE)
                for yy, s in ((y, -1), (y + 8, 1)):
                    for x, h in ((X0 + 6, 6), (X1 - 6, -6)):
                        out += _path([(x, yy), (x + h, yy), (x, yy + 6 * s)], WELD)
    elif detail == "tee":
        for y in (TOP - tp / 2, TOP + D + tp / 2):
            out += _rect(X1, y - 27, 8, 54, PLATE) + _rect(X1 + 8, y - tp / 2, 78, tp, PLATE)
        out += _flange_bolts(X1 + 44, 2, tp)
    else:
        through = detail == "through"
        far = X1 + 134
        for y in (TOP - tp, TOP + D):
            left = X0 - 16 if through else X0 - 30
            out += _rect(left, y, far - left, tp, PLATE)
            if not through:  # behind the plate the tube goes on
                out += "".join(_line(x, y, x, y + tp, 'class="dash"') for x in (X0, X1))
            for yy, up in ((y, -1), (y + tp, 1)):
                out += _path([(X1, yy), (X1 + 7, yy), (X1, yy + 7 * up)], WELD)
                out += _path([(X0, yy), (X0 - 7, yy), (X0, yy + 7 * up)], WELD)
        out += _flange_bolts(X1 + 40, 4, tp)
    return out


def _forces() -> str:
    out = _arrow(336, TOP - 4, 384, TOP - 4, "t") + _text(390, TOP + 1, "M/d", "lbl t")
    out += _arrow(384, TOP + D + 4, 336, TOP + D + 4, "c")
    return out + _text(390, TOP + D + 9, "M/d", "lbl c")


def _plan(detail: str) -> str:
    """The flange level seen from above, the beam to the right."""
    x0, x1, y0, y1 = 520.0, 610.0, 115.0, 205.0
    mid, bf = 160.0, 25.0
    out = ""
    gap = 0.0 if detail in FACE else 10.0
    beam = _rect(x1 + gap, mid - bf, 836 - x1 - gap, 2 * bf, FLANGE)
    tube = _rect(x0, y0, x1 - x0, y1 - y0, TUBE) + _rect(x0 + 7, y0 + 7, 76, 76, VOID)

    def bolts(x: float, n: int) -> str:
        return "".join(f'<circle cx="{x + 24 * i}" cy="{mid + s}" r="4.4" {BOLT}/>'
                       for i in range(n) for s in (-13, 13))

    if detail == "direct":
        out += tube + beam + _rect(x1, mid - bf, 6, 2 * bf, WELD)
        out += _line(x1 + 26, y0, x1 + 26, y1, 'class="dim"')
        out += _text(x1 + 34, y0 + 4, "$wall")
    elif detail == "internal":
        out += tube + beam + _rect(x1, mid - bf, 6, 2 * bf, WELD)
        out += _rect(x0 + 7, y0 + 7, 76, 76, PLAN_PLATE)
        out += _rect(x0 + 9.5, y0 + 9.5, 71, 71, 'style="fill:none;stroke:#b8651b;stroke-width:5"')
        for y in (y0 + 20, y1 - 20):
            out += _arrow(x0 + 24, y, x1 - 16, y, "t")
        out += _text(x0 - 4, y0 - 22, "$around")
    elif detail == "tee":
        out += tube + beam + _rect(x1 + 8, y0 - 2, 78, y1 - y0 + 4, PLAN_PLATE)
        out += _rect(x1, y0 - 2, 8, y1 - y0 + 4, PLATE) + bolts(x1 + 44, 2)
        for y in (y0 - 2, y1 - 5):
            out += _rect(x1 - 6, y, 6, 7, WELD)
        out += _text(x1 - 72, y1 + 30, "$corner")
    else:
        w = 34.0
        far = x1 + 134
        if detail == "ring":
            shape = [(x0 - w, y0 - w), (x1, y0 - w), (x1 + 46, mid - 34), (far, mid - 34),
                     (far, mid + 34), (x1 + 46, mid + 34), (x1, y1 + w), (x0 - w, y1 + w)]
            out += beam + _path(shape, PLAN_PLATE)
            out += _rect(x0, y0 - w, x1 - x0, w, STRIP) + _rect(x0, y1, x1 - x0, w, STRIP)
            out += tube + bolts(x1 + 40, 4)
            for y in (y0 - w / 2, y1 + w / 2):
                out += _arrow(x0 + 14, y, x1 - 8, y, "t")
            out += _line(x0 - w - 12, y0 - w, x0 - w - 12, y0, DIM) \
                + _text(x0 - w - 38, y0 - w / 2 + 4, "w_s") + _text(x0 - 4, y0 - w - 10, "$strip")
        else:
            out += beam + _rect(x0 - 16, y0 - 12, far - x0 + 16, y1 - y0 + 24, PLAN_PLATE)
            out += _rect(x0, y0, x1 - x0, y1 - y0,
                         'style="fill:none;stroke:#b8651b;stroke-width:5"')
            out += _rect(x0 + 5, y0 + 5, 80, 80, 'class="dash"') + bolts(x1 + 40, 4)
            out += _text(x0 - 4, y0 - 22, "$around")
    return out


def _detail(detail: str):
    def draw() -> str:
        out = _elevation(detail) + _forces() + _plan(detail)
        out += _text(20, 22, "$c0", "b") + _text(470, 22, "$c1", "b")
        out += _text(470, 290, "$n0") + _text(470, 310, "$n1")
        return _svg(860, 350, out)
    return draw


def _all() -> str:
    out = ""
    for i, detail in enumerate(("ring", "direct", "through", "tee", "internal")):
        out += (f'<g transform="translate({4 + i * 214},0) scale(.62)">{_elevation(detail)}</g>'
                + _text(18 + i * 214, 206, f"$c{i}", "b") + _text(18 + i * 214, 226, f"$n{i}", "m"))
    return _svg(1074, 262, out)


def _turn(x: float, y: float, r: float, clockwise: bool, label: str, tx: float, ty: float) -> str:
    a, b, sweep = (x, y - r), (x, y + r), int(clockwise)
    return (f'<path class="lv" d="M{a[0]} {a[1]}A{r} {r} 0 0 {sweep} {b[0]} {b[1]}" '
            f'marker-end="url(#av)"/>' + _text(tx, ty, label))


def _signs() -> str:
    x0, x1, top, d = 380.0, 450.0, 120.0, 90.0
    mid = top + d / 2
    out = _beam(x1, 650, top, d, 7.0) + _beam(180, x0, top, d, 7.0) + _column(x0, x1, 62, 270)
    out += _arrow(664, mid - 50, 664, mid + 50, "s") + _text(672, mid + 48, "V (+)", "lbl s")
    out += _turn(700, mid, 34, True, "M (+)", 740, mid - 22)
    out += _arrow(656, mid, 696, mid, "t") + _text(704, mid + 5, "P", "lbl t")
    out += _arrow(166, mid - 50, 166, mid + 50, "s") + _text(116, mid + 48, "V2 (+)", "lbl s")
    out += _turn(130, mid, 34, False, "M2 (+)", 44, mid - 22)
    out += _arrow((x0 + x1) / 2, 18, (x0 + x1) / 2, 58, "c") + _text(424, 36, "Pc (+)", "lbl c")
    out += _text(476, 60, "Mc, Vc: $column", "m")
    out += _text(20, 300, "$n0") + _text(20, 320, "$n1")
    return _svg(860, 358, out)


FIGURES = {name: Template(draw()) for name, draw in (
    ("detalles", _all), ("external_diaphragm", _detail("ring")),
    ("welded_directly", _detail("direct")), ("through_plate", _detail("through")),
    ("wt", _detail("tee")), ("internal_diaphragm", _detail("internal")), ("signos", _signs))}

TEXTS = {
    "es": {
        "detalles": {
            "c0": "Diafragma externo", "n0": "la placa rodea el tubo",
            "c1": "Alas soldadas", "n1": "directo a la cara del tubo",
            "c2": "Placas pasantes", "n2": "la placa atraviesa el tubo",
            "c3": "WT", "n3": "soldada a las esquinas",
            "c4": "Diafragma interno", "n4": "una placa dentro del tubo",
            "legend": "Elevaciones, con la viga a la derecha. Esquemas propios, sin escala."},
        "external_diaphragm": {
            "c0": "Elevación", "c1": "Planta a la altura del ala", "strip": "franja lateral",
            "n0": "La fuerza del ala rodea el tubo por las dos franjas",
            "n1": "laterales: cada una toma la mitad.",
            "legend": "Rojo: tracción; azul: compresión; ocre: soldadura. Esquemas propios, sin "
                      "escala."},
        "welded_directly": {
            "c0": "Elevación", "c1": "Planta a la altura del ala", "wall": "la cara se dobla",
            "n0": "La cara del tubo es rígida en los bordes y flexible en el",
            "n1": "centro: solo trabaja una parte del ancho del ala.",
            "legend": "Rojo: tracción; azul: compresión; ocre: soldadura. Esquemas propios, sin "
                      "escala."},
        "through_plate": {
            "c0": "Elevación", "c1": "Planta a la altura del ala",
            "around": "soldadura en todo el contorno",
            "n0": "La fuerza pasa de una viga a la otra por la placa. La",
            "n1": "soldadura une los dos tramos de la columna.",
            "legend": "Rojo: tracción; azul: compresión; ocre: soldadura. Esquemas propios, sin "
                      "escala."},
        "wt": {
            "c0": "Elevación", "c1": "Planta a la altura del ala",
            "corner": "soldadura en las dos esquinas",
            "n0": "La WT lleva la fuerza a las dos paredes laterales. Su ala",
            "n1": "se dobla entre ellas.",
            "legend": "Rojo: tracción; azul: compresión; ocre: soldadura. Esquemas propios, sin "
                      "escala."},
        "internal_diaphragm": {
            "c0": "Elevación", "c1": "Planta a la altura del ala",
            "around": "soldadura a las cuatro paredes",
            "n0": "La fuerza cruza la cara cargada, entra en la placa y sale",
            "n1": "por las soldaduras a las dos paredes laterales.",
            "legend": "Rojo: tracción; azul: compresión; ocre: soldadura. Esquemas propios, sin "
                      "escala."},
        "signos": {
            "column": "en el lado más cargado de la columna",
            "n0": "M y M2 del mismo signo se equilibran en la columna (carga de gravedad).",
            "n1": "Con signo contrario se suman en ella (viento o sismo).",
            "legend": "Sentidos positivos. V2 y M2: solo con vigas en las dos caras. Esquema "
                      "propio, sin escala."},
    },
    "en": {
        "detalles": {
            "c0": "External diaphragm", "n0": "the plate goes around the tube",
            "c1": "Welded flanges", "n1": "directly to the face of the tube",
            "c2": "Through plates", "n2": "the plate goes through the tube",
            "c3": "WT", "n3": "welded to the corners",
            "c4": "Internal diaphragm", "n4": "a plate inside the tube",
            "legend": "Elevations, with the beam on the right. The program's own sketches, not to "
                      "scale."},
        "external_diaphragm": {
            "c0": "Elevation", "c1": "Plan at the flange", "strip": "side strip",
            "n0": "The flange force goes around the tube through the two",
            "n1": "side strips: each one takes half of it.",
            "legend": "Red: tension; blue: compression; ochre: weld. The program's own sketches, "
                      "not to scale."},
        "welded_directly": {
            "c0": "Elevation", "c1": "Plan at the flange", "wall": "the face bends",
            "n0": "The face of the tube is stiff at its edges and flexible at",
            "n1": "the middle: only part of the flange width works.",
            "legend": "Red: tension; blue: compression; ochre: weld. The program's own sketches, "
                      "not to scale."},
        "through_plate": {
            "c0": "Elevation", "c1": "Plan at the flange", "around": "weld all around",
            "n0": "The force goes from one beam to the other through the",
            "n1": "plate. The weld joins both pieces of the column.",
            "legend": "Red: tension; blue: compression; ochre: weld. The program's own sketches, "
                      "not to scale."},
        "wt": {
            "c0": "Elevation", "c1": "Plan at the flange", "corner": "weld at both corners",
            "n0": "The WT takes the force to the two side walls. Its flange",
            "n1": "bends between them.",
            "legend": "Red: tension; blue: compression; ochre: weld. The program's own sketches, "
                      "not to scale."},
        "internal_diaphragm": {
            "c0": "Elevation", "c1": "Plan at the flange",
            "around": "weld to the four walls",
            "n0": "The force crosses the loaded face, enters the plate and",
            "n1": "leaves through the welds to the two side walls.",
            "legend": "Red: tension; blue: compression; ochre: weld. The program's own sketches, "
                      "not to scale."},
        "signos": {
            "column": "on the more loaded side of the column",
            "n0": "M and M2 with the same sign balance each other in the column (gravity load).",
            "n1": "With opposite signs they add up in it (wind or earthquake).",
            "legend": "Positive directions. V2 and M2: only with beams on both faces. The "
                      "program's own sketch, not to scale."},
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
                path = OUT / lang / f"mh_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
