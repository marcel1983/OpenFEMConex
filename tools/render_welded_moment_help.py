# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the welded and flange-plated moment
connections.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_welded_moment_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/ms_*.png`` in Spanish and English. The
drawings are the program's own SVG sketches, written here; they are not taken from
AISC, AWS or any other source.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_shear_tab_help import DEFS, STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"

CF, TOP, D, TF = 26.0, 40.0, 90.0, 7.0
"""Column face x, beam top, beam depth and flange thickness of the sketches (px)."""
BL = 110.0
"""Drawn length of the beam."""


def _column(x0: float = CF) -> str:
    """Column flange in elevation (strong axis), cut above and below."""
    return f'<rect class="flg" x="{x0 - 10}" y="8" width="10" height="{2 * TOP + D - 16}"/>'


def _beam(gap: float = 0.0, top: float = TOP, rbs: bool = False) -> str:
    x = CF + gap
    out = (f'<rect class="web" x="{x}" y="{top + TF}" width="{BL}" height="{D - 2 * TF}"/>'
           f'<rect class="flg" x="{x}" y="{top}" width="{BL}" height="{TF}"/>'
           f'<rect class="flg" x="{x}" y="{top + D - TF}" width="{BL}" height="{TF}"/>')
    if rbs:
        out += (f'<path class="hole" d="M{x + 22} {top - 1}q18 9 36 0z"/>'
                f'<path class="hole" d="M{x + 22} {top + D + 1}q18 -9 36 0z"/>')
    return out


def _cjp(top: float = TOP) -> str:
    return "".join(f'<path class="weld" d="M{CF} {y}l6 0l-6 {TF}z"/>'
                   for y in (top, top + D - TF))


def _web_plate(welded: bool = False) -> str:
    y0, h = TOP + 22, D - 44
    out = (f'<rect class="plate" x="{CF}" y="{y0}" width="30" height="{h}"/>'
           f'<path class="weld" d="M{CF} {y0}l4 0l-4 4z M{CF} {y0 + h}l4 0l-4 -4z"/>')
    out += "".join(f'<circle class="hole" cx="{CF + 18}" cy="{y0 + 9 + i * (h - 18) / 2}" '
                   f'r="3.5"/>' for i in range(3))
    if welded:
        out += f'<rect class="weld" x="{CF + 28}" y="{y0}" width="3" height="{h}"/>'
    return out


def _holes() -> str:
    return "".join(f'<path class="hole" d="M{CF} {y}h10q4 0 4 {s * 6}v{s * 3}h-14z"/>'
                   for y, s in ((TOP + TF, 1), (TOP + D - TF, -1)))


def _flange_plates(bolted: bool) -> str:
    out = ""
    for y, s in ((TOP - 6, -1), (TOP + D, 1)):
        out += f'<rect class="plate" x="{CF}" y="{y}" width="70" height="6"/>'
        out += f'<path class="weld" d="M{CF} {y + (0 if s < 0 else 6)}l6 0l-6 {s * 6}z"/>'
        if bolted:
            out += "".join(f'<line class="bolt" x1="{CF + x}" y1="{y - 4 if s < 0 else y}" '
                           f'x2="{CF + x}" y2="{y + 10 if s < 0 else y + 14}"/>'
                           for x in (30, 44, 58))
        else:
            out += f'<path class="weld" d="M{CF + 70} {y}l5 {3}l-5 3z"/>'
    return out


def _cell(i: int, title: str, body: str) -> str:
    return (f'<g transform="translate({10 + i * 160},14)">{body}'
            f'<text x="16" y="{2 * TOP + D + 26}" class="b">{title}</text></g>')


def _configurations() -> str:
    cells = [
        _column() + _beam(2) + _cjp() + _holes() + _web_plate(),
        _column() + _beam(2) + _cjp() + _holes() + _web_plate(welded=True),
        _column() + _beam(2, rbs=True) + _cjp() + _holes() + _web_plate(),
        _column() + _beam(12) + _flange_plates(False) + _web_plate(),
        _column() + _beam(12) + _flange_plates(True) + _web_plate(),
    ]
    body = "".join(_cell(i, f"$c{i}", c) for i, c in enumerate(cells))
    return (f'<svg width="820" height="250" viewBox="0 0 820 250">{DEFS}{body}'
            f'<text x="16" y="236" class="m">$legend</text></svg>')


def _forces() -> str:
    x0 = 60.0
    body = (f'<g transform="translate({x0 - CF},10)">{_column()}{_beam(2)}{_cjp()}'
            f'{_holes()}{_web_plate()}'
            # flange forces at the face, moment, shear
            f'<line class="lt" x1="{CF + 60}" y1="{TOP + 3}" x2="{CF + 100}" y2="{TOP + 3}" '
            f'marker-end="url(#at)"/>'
            f'<line class="lc" x1="{CF + 100}" y1="{TOP + D - 3}" x2="{CF + 60}" '
            f'y2="{TOP + D - 3}" marker-end="url(#ac)"/>'
            f'<line class="ls" x1="{CF + 85}" y1="{TOP + 30}" x2="{CF + 85}" y2="{TOP + 62}" '
            f'marker-end="url(#as)"/>'
            f'<text x="{CF + 117}" y="{TOP + 8}" class="lbl t">P_f</text>'
            f'<text x="{CF + 117}" y="{TOP + D}" class="lbl c">P_f</text>'
            f'<text x="{CF + 90}" y="{TOP + 50}" class="lbl s">V</text>'
            f'<line class="dim" x1="{CF + 140}" y1="{TOP + TF / 2}" x2="{CF + 140}" '
            f'y2="{TOP + D - TF / 2}" marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{CF + 144}" y="{TOP + D / 2 + 4}" class="m">d_m</text></g>')
    lines = "".join(f'<text x="270" y="{30 + i * 20}" class="{"b" if i == 0 else "lbl"}">'
                    f'$n{i}</text>' for i in range(8))
    return (f'<svg width="740" height="220" viewBox="0 0 740 220">{DEFS}{body}{lines}'
            f'<text x="16" y="208" class="m">$legend</text></svg>')


def _rbs_hole() -> str:
    # plan of the top flange with the reduced section
    x, y, w, bf = 40.0, 40.0, 300.0, 70.0
    a, b, c = 40.0, 90.0, 14.0
    plan = (f'<rect class="flg" x="{x - 12}" y="{y - 20}" width="12" height="{bf + 40}"/>'
            f'<path class="web" d="M{x} {y}h{a}q{b / 2} {2 * c} {b} 0h{w - a - b}v{bf}'
            f'h{-(w - a - b)}q{-b / 2} {-2 * c} {-b} 0h{-a}z" '
            f'style="fill:#a9bccf;stroke:#4f6f93"/>'
            f'<line class="dash" x1="{x + a + b / 2}" y1="{y - 14}" x2="{x + a + b / 2}" '
            f'y2="{y + bf + 14}"/>'
            f'<line class="dim" x1="{x}" y1="{y - 10}" x2="{x + a}" y2="{y - 10}" '
            f'marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{x + a / 2 - 4}" y="{y - 14}" class="lbl">a</text>'
            f'<line class="dim" x1="{x + a}" y1="{y - 10}" x2="{x + a + b}" y2="{y - 10}" '
            f'marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{x + a + b / 2 + 4}" y="{y - 14}" class="lbl">b</text>'
            f'<line class="dim" x1="{x + a + b + 14}" y1="{y}" x2="{x + a + b + 14}" '
            f'y2="{y + c}" marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{x + a + b + 20}" y="{y + c}" class="lbl">c</text>'
            f'<text x="{x + a + b / 2 - 30}" y="{y + bf + 30}" class="m">$hinge</text>'
            f'<text x="{x}" y="{y + bf + 54}" class="b">$t0</text>')
    # elevation of the access hole at the bottom flange
    hx, hy, tf = 420.0, 30.0, 14.0
    hole = (f'<rect class="flg" x="{hx - 14}" y="{hy - 10}" width="14" height="120"/>'
            f'<rect class="web" x="{hx}" y="{hy}" width="240" height="{80 - tf}"/>'
            f'<rect class="flg" x="{hx}" y="{hy + 80 - tf}" width="240" height="{tf}"/>'
            f'<path class="hole" d="M{hx} {hy + 80 - tf}h60q14 0 14 -12q0 -14 -14 -14'
            f'h-60z" style="fill:#ffffff"/>'
            f'<path class="weld" d="M{hx} {hy + 80 - tf}l10 0l-10 {tf}z"/>'
            f'<line class="dim" x1="{hx}" y1="{hy + 80 + 12}" x2="{hx + 74}" '
            f'y2="{hy + 80 + 12}" marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{hx + 20}" y="{hy + 80 + 26}" class="lbl">$len</text>'
            f'<line class="dim" x1="{hx + 90}" y1="{hy + 80 - tf - 26}" x2="{hx + 90}" '
            f'y2="{hy + 80 - tf}" marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{hx + 96}" y="{hy + 80 - tf - 8}" class="lbl">$hgt</text>'
            f'<text x="{hx + 62}" y="{hy + 30}" class="lbl">R</text>'
            f'<text x="{hx}" y="{hy + 144}" class="b">$t1</text>')
    return (f'<svg width="700" height="210" viewBox="0 0 700 210">{DEFS}{plan}{hole}'
            f'<text x="16" y="198" class="m">$legend</text></svg>')


FIGURES = {"configuraciones": Template(_configurations()), "fuerzas": Template(_forces()),
           "rbs_agujero": Template(_rbs_hole())}

TEXTS = {
    "es": {
        "configuraciones": {
            "c0": "Alas CJP", "c1": "WUF-W", "c2": "RBS", "c3": "Placas soldadas",
            "c4": "Placas apernadas",
            "legend": "Elevación de la viga en la cara de la columna. La placa del alma toma "
                      "el cortante; las alas o las placas de ala, el momento."},
        "fuerzas": {
            "n0": "Camino de las fuerzas",
            "n1": "1. Fuerza de ala P_f = M / d_m + |P| / 2.",
            "n2": "2. Ala CJP o placa de ala: tracción y compresión.",
            "n3": "3. Columna: flexión local del ala, alma (§J10.1 a §J10.5),",
            "n4": "   placas de continuidad si no alcanza (Guía 13).",
            "n5": "4. Zona de panel (§J10.6) con la parte del momento.",
            "n6": "5. Cortante V: placa del alma, pernos y su soldadura.",
            "n7": "6. Al alma de la columna: placas de conexión (Guía 13 Ap. D).",
            "legend": "Rojo: tracción; azul: compresión; verde: cortante."},
        "rbs_agujero": {
            "t0": "RBS: planta del ala", "t1": "Agujero de acceso (§J1.6)",
            "hinge": "rótula a a + b/2", "len": "largo", "hgt": "alto",
            "legend": "Esquemas propios, sin escala. En WUF-W el agujero sigue además "
                      "AWS D1.8."},
    },
    "en": {
        "configuraciones": {
            "c0": "CJP flanges", "c1": "WUF-W", "c2": "RBS", "c3": "Welded plates",
            "c4": "Bolted plates",
            "legend": "Beam elevation at the column face. The web plate takes the shear; "
                      "the flanges or flange plates, the moment."},
        "fuerzas": {
            "n0": "Load path",
            "n1": "1. Flange force P_f = M / d_m + |P| / 2.",
            "n2": "2. CJP flange or flange plate: tension and compression.",
            "n3": "3. Column: flange local bending, web (§J10.1 to §J10.5),",
            "n4": "   continuity plates if short (Design Guide 13).",
            "n5": "4. Panel zone (§J10.6) with the moment part.",
            "n6": "5. Shear V: web plate, bolts and its weld.",
            "n7": "6. To the column web: connection plates (DG13 App. D).",
            "legend": "Red: tension; blue: compression; green: shear."},
        "rbs_agujero": {
            "t0": "RBS: flange plan", "t1": "Access hole (§J1.6)",
            "hinge": "hinge at a + b/2", "len": "length", "hgt": "height",
            "legend": "The program's own sketches, not to scale. In WUF-W the hole also "
                      "follows AWS D1.8."},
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
                path = OUT / lang / f"ms_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
