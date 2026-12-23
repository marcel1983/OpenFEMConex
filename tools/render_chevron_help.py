# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the chevron braces.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_chevron_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/ch_*.png`` in Spanish and English. The
drawings are the program's own SVG sketches, written here; they are not taken from
AISC or any other source.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_shear_tab_help import DEFS, STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"
GUSSET = '<path d="{d}" style="fill:#e9c79b;stroke:#a8691f;stroke-width:1.2"/>'
TUBE = 'style="fill:#b9cba3;stroke:#5f7a3f;stroke-width:1.2"'
DIM = 'class="dim" marker-start="url(#ad)" marker-end="url(#ad)"'


def _beam(x0: float, x1: float, top: float, d: float, tf: float = 6.0) -> str:
    w = x1 - x0
    return (f'<rect class="web" x="{x0}" y="{top}" width="{w}" height="{d}"/>'
            f'<rect class="flg" x="{x0}" y="{top}" width="{w}" height="{tf}"/>'
            f'<rect class="flg" x="{x0}" y="{top + d - tf}" width="{w}" height="{tf}"/>')


def _line(x1, y1, x2, y2, attrs: str) -> str:
    return f'<line {attrs} x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>'


def _arrow(x1, y1, x2, y2, kind: str) -> str:
    return _line(x1, y1, x2, y2, f'class="l{kind}" marker-end="url(#a{kind})"')


def _text(x: float, y: float, text: str, cls: str = "lbl") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}">{text}</text>'


def _gusset(cx: float, y: float, way: int, s: float = 1.0) -> str:
    """Gusset on the flange at ``y``, up (``way`` = -1) or down (1), with its two braces at
    45 degrees whose axes cross at the middle of a beam 50 deep."""
    points = ((-58, 0), (58, 0), (72, 26), (50, 50), (-50, 50), (-72, 26))
    d = "M" + "L".join(f"{cx + s * u:.1f} {y + way * s * w:.1f}" for u, w in points) + "z"
    out = GUSSET.format(d=d)
    out += (f'<rect class="weld" x="{cx - 58 * s:.1f}" y="{y if way > 0 else y - 3}" '
            f'width="{116 * s:.1f}" height="3"/>')
    for side in (1, -1):
        turn = 45 * way * side
        out += (f'<g transform="translate({cx + side * 37 * s:.1f},{y + way * 12 * s:.1f}) '
                f'rotate({turn if side > 0 else 180 + turn})">'
                f'<rect x="0" y="{-9 * s:.1f}" width="{76 * s:.1f}" height="{18 * s:.1f}" {TUBE}/>'
                f'<path class="weld" d="M0 {-11.5 * s:.1f}h{34 * s:.1f}v2.5h-{34 * s:.1f}z '
                f'M0 {9 * s:.1f}h{34 * s:.1f}v2.5h-{34 * s:.1f}z"/></g>')
    return out


def _configurations() -> str:
    cells = []
    for i, ways in enumerate(((1,), (-1,), (1, -1))):
        top = {0: 60.0, 1: 130.0, 2: 95.0}[i]
        body = _beam(10, 250, top, 50)
        body += "".join(_gusset(130, top + (50 if w > 0 else 0), w) for w in ways)
        cells.append(f'<g transform="translate({8 + i * 280},0)">{body}'
                     + _text(10, 252, f"$c{i}", "b") + _text(10, 271, f"$n{i}", "m") + "</g>")
    return (f'<svg width="850" height="310" viewBox="0 0 850 310">{DEFS}{"".join(cells)}'
            + _text(14, 298, "$legend", "m") + "</svg>")


def _forces() -> str:
    cx, top, d, s = 210.0, 40.0, 90.0, 1.75
    wy, flange = top + d / 2, top + d
    out = _beam(20, 400, top, d, 9) + _gusset(cx, flange, 1, s)
    out += _line(20, wy, 400, wy, 'class="dash"')
    for side in (1, -1):
        out += _line(cx, wy, cx + side * 200, wy + 200, 'class="dash"')
    out += f'<circle cx="{cx}" cy="{wy}" r="4.5"/>' + _text(cx + 8, wy - 8, "$wp")
    out += _arrow(cx + 172, wy + 172, cx + 208, wy + 208, "t") + _text(cx + 212, wy + 196,
                                                                       "P_$r", "lbl t")
    out += _arrow(cx - 208, wy + 208, cx - 172, wy + 172, "c") + _text(cx - 190, wy + 216,
                                                                       "P_$l", "lbl c")
    out += f'<path class="dash" d="M{cx + 62} {wy}A62 62 0 0 1 {cx + 44} {wy + 44}"/>'
    out += _text(cx + 66, wy + 28, "γ")
    out += _line(cx, flange, cx, flange + 50 * s + 14, 'class="lf" stroke-dasharray="6 4"')
    out += _text(cx - 34, flange + 50 * s + 30, "$cut", "lbl f")
    x = 412.0
    out += _line(x, wy, x, flange, DIM) + _text(x + 6, (wy + flange) / 2 + 5, "e")
    y = flange + 50 * s + 58
    out += _line(cx - 58 * s, y, cx + 58 * s, y, DIM) + _text(cx - 3, y - 6, "L")
    # the forces on the edge of the gusset, apart
    ox, oy = 640.0, 92.0
    d2 = f"M{ox - 150} {oy}H{ox + 150}L{ox + 178} {oy + 56}L{ox + 134} {oy + 100}H{ox - 134}" \
         f"L{ox - 178} {oy + 56}z"
    out += GUSSET.format(d=d2) + _text(ox - 170, 24, "$n0", "b")
    out += _arrow(ox, oy - 6, ox - 62, oy - 6, "s") + _text(ox - 80, oy - 10, "V", "lbl s")
    out += _arrow(ox, oy - 4, ox, oy - 46, "t") + _text(ox + 7, oy - 34, "N", "lbl t")
    out += (f'<path class="lv" d="M{ox + 112} {oy - 10}A26 26 0 0 0 {ox + 66} {oy - 10}" '
            'marker-end="url(#av)"/>') + _text(ox + 116, oy - 20, "M")
    out += _line(ox, oy + 4, ox, oy + 100, 'class="lf" stroke-dasharray="6 4"')
    out += _arrow(ox, oy + 52, ox - 46, oy + 52, "t") + _text(ox - 66, oy + 48, "N'", "lbl t")
    out += _arrow(ox + 5, oy + 72, ox + 5, oy + 34, "s") + _text(ox + 11, oy + 48, "V'", "lbl s")
    out += (f'<path class="lv" d="M{ox - 26} {oy + 92}A20 20 0 0 1 {ox - 26} {oy + 66}" '
            'marker-end="url(#av)"/>') + _text(ox - 58, oy + 86, "M'")
    out += "".join(_text(ox - 170, oy + 134 + i * 22, f"$n{i + 1}") for i in range(5))
    return (f'<svg width="860" height="366" viewBox="0 0 860 366">{DEFS}{out}'
            + _text(14, 354, "$legend", "m") + "</svg>")


def _effect_cell(x: float, concentrated: bool) -> str:
    """Gusset under the beam, its forces on the flange and the shear diagram of the beam."""
    top, d, half, z = 48.0, 60.0, 110.0, 40.0
    cx, flange, base = x + 190, top + 60.0, 262.0
    out = _beam(x + 20, x + 360, top, d, 7)
    out += GUSSET.format(d=f"M{cx - half} {flange}h{2 * half}l16 30l-24 26h-{2 * half - 16}"
                           "l-24 -26z")
    width = z if concentrated else half
    for side, kind in ((1, "t"), (-1, "c")):
        a = cx + side * half - (width if side > 0 else 0)
        n = 3 if concentrated else 6
        for i in range(n):
            u = a + width * (i + 0.5) / n
            y = (flange + 34, flange + 4) if side < 0 else (flange + 4, flange + 34)
            out += _arrow(u, y[0], u, y[1], kind)
    label = "R_z" if concentrated else "2M/L"
    out += _text(cx - half + 14, flange + 50, label, "lbl c")
    out += _text(cx + half - 44, flange + 50, label, "lbl t")
    peak = 38.0 if concentrated else 62.0
    points = ([(-half, 0), (-half + z, peak), (half - z, peak), (half, 0)] if concentrated
              else [(-half, 0), (0, peak), (half, 0)])
    path = "L".join(f"{cx + u} {base - v}" for u, v in points)
    out += (f'<path d="M{path}z" style="fill:#1d8a5a;fill-opacity:.22;stroke:#1d8a5a;'
            'stroke-width:1.8"/>')
    out += _line(x + 20, base, x + 360, base, 'class="sup"')
    out += _text(cx + half + 8, base - 8, "$v", "lbl s")
    out += _text(cx - 32 if concentrated else cx - 22, base - peak - 7,
                 "M/(L − z)" if concentrated else "2M/L", "lbl s")
    y = base + 20
    out += _line(cx - half, y, cx + half, y, DIM) + _text(cx - 4, y + 16, "L")
    if concentrated:
        out += _line(cx + half - z, y + 14, cx + half, y + 14, DIM)
        out += _text(cx + half - z / 2 - 4, y + 30, "z")
    return out + _text(x + 20, 26, "$c1" if concentrated else "$c0", "b")


def _effect() -> str:
    return (f'<svg width="820" height="346" viewBox="0 0 820 346">{DEFS}'
            f'{_effect_cell(0, False)}{_effect_cell(410, True)}'
            + _text(14, 334, "$legend", "m") + "</svg>")


def _stiffeners() -> str:
    top, d, cx = 40.0, 120.0, 210.0
    out = _beam(30, 390, top, d, 9)
    out += GUSSET.format(d=f"M{cx - 120} {top + d}h240l18 40l-30 34h-216l-30 -34z")
    for x in (cx - 96, cx + 96):
        out += f'<rect class="plate" x="{x - 5}" y="{top + 9}" width="10" height="{d - 18}"/>'
        out += (f'<path class="weld" d="M{x - 9} {top + 18}h4v{d - 36}h-4z '
                f'M{x + 5} {top + 18}h4v{d - 36}h-4z"/>')
    y = top + d + 30
    out += _arrow(cx - 96, y + 14, cx - 96, y - 26, "c") + _text(cx - 88, y + 8, "R_z", "lbl c")
    out += _arrow(cx + 96, y - 26, cx + 96, y + 14, "t") + _text(cx + 64, y + 8, "R_z", "lbl t")
    y = top + d + 96
    out += _line(cx + 96, y, cx + 120, y, DIM) + _text(cx + 128, y + 5, "$inset")
    out += _line(cx + 96, top + d + 40, cx + 96, y, 'class="dash"')
    out += _line(cx + 120, top + d, cx + 120, y, 'class="dash"')
    # section of the beam
    sx, bf = 580.0, 150.0
    out += (f'<rect class="flg" x="{sx - bf / 2}" y="{top}" width="{bf}" height="9"/>'
            f'<rect class="flg" x="{sx - bf / 2}" y="{top + d - 9}" width="{bf}" height="9"/>'
            f'<rect class="web" x="{sx - 5}" y="{top + 9}" width="10" height="{d - 18}"/>')
    for s in (1, -1):
        a, b, c = sx + s * 5, sx + s * 64, s * 12
        out += (f'<path class="plate" d="M{a + c} {top + 9}H{b}V{top + d - 9}H{a + c}'
                f'L{a} {top + d - 21}V{top + 21}z"/>')
    out += GUSSET.format(d=f"M{sx - 7} {top + d}h14v74h-14z")
    out += _line(sx + 5, top + d + 26, sx + 64, top + d + 26, DIM)
    out += _text(sx + 30, top + d + 42, "b_s")
    return (f'<svg width="760" height="296" viewBox="0 0 760 296">{DEFS}{out}'
            + _text(30, 24, "$c0", "b") + _text(505, 24, "$c1", "b")
            + _text(14, 284, "$legend", "m") + "</svg>")


FIGURES = {"configuraciones": Template(_configurations()), "fuerzas": Template(_forces()),
           "efecto": Template(_effect()), "atiezadores": Template(_stiffeners())}

TEXTS = {
    "es": {
        "configuraciones": {
            "c0": "V invertida", "n0": "cartela en el ala inferior",
            "c1": "V", "n1": "cartela en el ala superior",
            "c2": "X de dos pisos", "n2": "una cartela en cada ala",
            "legend": "Elevación de la viga entre las columnas. Esquemas propios, sin escala."},
        "fuerzas": {
            "wp": "punto de trabajo", "r": "der", "l": "izq", "cut": "sección vertical",
            "n0": "Fuerzas sobre la cartela",
            "n1": "En la viga: V, N y el momento M = e V − x_c N.",
            "n2": "En la sección vertical: N', V' y M'.",
            "n3": "Con un arriostre en tracción y el otro en",
            "n4": "compresión, V y M son grandes y N es pequeña.",
            "n5": "La cartela larga reparte M en más alma de viga.",
            "legend": "V invertida, con el arriostre derecho en tracción y el izquierdo en "
                      "compresión. Rojo: tracción o normal; azul: compresión; verde: cortante."},
        "efecto": {
            "c0": "Esfuerzo uniforme", "c1": "Esfuerzo concentrado", "v": "cortante",
            "legend": "Fuerzas de la cartela sobre la viga por el momento M y cortante que dejan "
                      "en ella. Esquemas propios, sin escala."},
        "atiezadores": {
            "c0": "Atiezadores en los extremos", "c1": "Corte de la viga",
            "inset": "del extremo al atiezador",
            "legend": "Las fuerzas R_z del momento pasan del ala al alma por los atiezadores. "
                      "Esquemas propios, sin escala."},
    },
    "en": {
        "configuraciones": {
            "c0": "Inverted V", "n0": "gusset on the bottom flange",
            "c1": "V", "n1": "gusset on the top flange",
            "c2": "Two-storey X", "n2": "one gusset on each flange",
            "legend": "Elevation of the beam between the columns. The program's own sketches, "
                      "not to scale."},
        "fuerzas": {
            "wp": "work point", "r": "R", "l": "L", "cut": "vertical section",
            "n0": "Forces on the gusset",
            "n1": "At the beam: V, N and the moment M = e V − x_c N.",
            "n2": "On the vertical section: N', V' and M'.",
            "n3": "With one brace in tension and the other in",
            "n4": "compression, V and M are large and N is small.",
            "n5": "A long gusset spreads M over more beam web.",
            "legend": "Inverted V, with the right brace in tension and the left one in "
                      "compression. Red: tension or normal; blue: compression; green: shear."},
        "efecto": {
            "c0": "Uniform stress", "c1": "Concentrated stress", "v": "shear",
            "legend": "Forces of the gusset on the beam from the moment M and the shear that they "
                      "leave in it. The program's own sketches, not to scale."},
        "atiezadores": {
            "c0": "Stiffeners at the ends", "c1": "Section of the beam",
            "inset": "from the end to the stiffener",
            "legend": "The forces R_z of the moment go from the flange to the web through the "
                      "stiffeners. The program's own sketches, not to scale."},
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
                path = OUT / lang / f"ch_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
