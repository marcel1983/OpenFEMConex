# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the column supported on a beam.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_column_on_beam_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/cv_*.png`` in Spanish and English. The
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

D, TF, TW = 70.0, 6.0, 4.0
"""Beam depth, flange and web thickness of the sketches (px)."""
CX, TOP = 80.0, 70.0
"""Column axis and top of the beam in each cell."""
BL = 150.0
"""Drawn length of the beam."""


def _beam() -> str:
    """Beam in elevation (along x): flanges and web."""
    x = CX - BL / 2
    return (f'<rect class="web" x="{x}" y="{TOP}" width="{BL}" height="{D}"/>'
            f'<rect class="flg" x="{x}" y="{TOP}" width="{BL}" height="{TF}"/>'
            f'<rect class="flg" x="{x}" y="{TOP + D - TF}" width="{BL}" height="{TF}"/>')


def _column(y0: float, y1: float, w: float = 34.0) -> str:
    """W column in elevation (flanges cross the beam): two flanges and the web."""
    y, h = min(y0, y1), abs(y1 - y0)
    return (f'<rect class="web" x="{CX - w / 2}" y="{y}" width="{w}" height="{h}"/>'
            f'<rect class="flg" x="{CX - w / 2}" y="{y}" width="4" height="{h}"/>'
            f'<rect class="flg" x="{CX + w / 2 - 4}" y="{y}" width="4" height="{h}"/>')


def _plate(y: float, t: float = 5.0, length: float = 80.0) -> str:
    return (f'<rect class="plate" x="{CX - length / 2}" y="{y}" width="{length}" '
            f'height="{t}"/>')


def _bolts(y0: float, y1: float, xs=(-31.0, 31.0)) -> str:
    return "".join(f'<line class="bolt" x1="{CX + x}" y1="{y0}" x2="{CX + x}" y2="{y1}"/>'
                   for x in xs)


def _stiffeners(full: bool = True) -> str:
    y1 = TOP + D - TF if full else TOP + D / 2
    return "".join(f'<rect class="plate" x="{CX + x - 2}" y="{TOP + TF}" width="4" '
                   f'height="{y1 - TOP - TF}"/>' for x in (-15.0, 15.0))


def _weld(y: float, w: float = 34.0, up: bool = True) -> str:
    s = -1 if up else 1
    return "".join(f'<path class="weld" d="M{CX + x} {y}l{d * 5} 0l{-d * 5} {s * 5}z"/>'
                   for x, d in ((-w / 2, -1), (w / 2, 1)))


def _cell(i: int, title: str, body: str) -> str:
    cx, cy = 14 + (i % 4) * 170, 10
    return (f'<g transform="translate({cx},{cy})">{body}'
            f'<text x="2" y="236" class="b">{title}</text></g>')


def _configurations() -> str:
    tp = 5.0
    a1 = (_beam() + _column(10, TOP - tp) + _plate(TOP - tp) + _weld(TOP - tp)
          + _bolts(TOP - tp - 4, TOP + TF + 4))
    a2 = a1 + _stiffeners()
    a3 = _beam() + _column(10, TOP) + _weld(TOP)
    a4 = (_beam() + _column(10, TOP - tp) + _plate(TOP - tp) + _weld(TOP - tp)
          + _bolts(TOP - tp - 4, TOP + TF + 4) + _stiffeners()
          + _plate(TOP + D) + _column(TOP + D + tp, 215) + _weld(TOP + D + tp, up=False)
          + _bolts(TOP + D - TF - 4, TOP + D + tp + 4))
    cells = [a1, a2, a3, a4]
    return "".join(_cell(i, f"${{c{i}}}", b) for i, b in enumerate(cells))


CONFIGURATIONS = Template(f"""
<svg width="690" height="290" viewBox="0 0 690 290">{DEFS}
{_configurations()}
<text x="16" y="266" class="m">$legend</text>
<text x="16" y="283" class="m">$legend2</text>
</svg>""")


def _forces() -> str:
    """Elevation along the beam: column with N and My on the plate, bolt tension on the
    tension side, contact (compression) under the other, dispersion in the web."""
    cx, top, d, tf, tp = 210.0, 150.0, 120.0, 9.0, 8.0
    bl, pl, w = 360.0, 190.0, 70.0
    x0 = cx - bl / 2
    out = (f'<rect class="web" x="{x0}" y="{top}" width="{bl}" height="{d}"/>'
           f'<rect class="flg" x="{x0}" y="{top}" width="{bl}" height="{tf}"/>'
           f'<rect class="flg" x="{x0}" y="{top + d - tf}" width="{bl}" height="{tf}"/>'
           f'<rect class="plate" x="{cx - pl / 2}" y="{top - tp}" width="{pl}" '
           f'height="{tp}"/>'
           f'<rect class="web" x="{cx - w / 2}" y="30" width="{w}" height="{top - tp - 30}"/>'
           f'<rect class="flg" x="{cx - w / 2}" y="30" width="6" height="{top - tp - 30}"/>'
           f'<rect class="flg" x="{cx + w / 2 - 6}" y="30" width="6" '
           f'height="{top - tp - 30}"/>')
    # contact zone under the right part of the plate (compression side)
    c0 = cx - 10
    out += (f'<rect x="{c0}" y="{top - tp}" width="{cx + pl / 2 - c0}" height="{tp}" '
            f'fill="#1f6fb2" opacity=".35"/>'
            f'<text x="{cx + pl / 2 + 6}" y="{top - 2}" class="lbl c">$contact</text>')
    # bolts: left bolt in tension, right in the contact zone
    for x in (cx - 75, cx + 75):
        out += (f'<line class="bolt" x1="{x}" y1="{top - tp - 6}" x2="{x}" '
                f'y2="{top + tf + 6}"/>')
    out += (f'<line class="lt" x1="{cx - 75}" y1="{top - tp - 8}" x2="{cx - 75}" '
            f'y2="{top - tp - 44}" marker-end="url(#at)"/>'
            f'<text x="{cx - 70}" y="{top - tp - 36}" class="lbl t">T</text>')
    # load at the column
    out += (f'<line class="lc" x1="{cx}" y1="0" x2="{cx}" y2="26" marker-end="url(#ac)"/>'
            f'<text x="{cx + 6}" y="14" class="lbl c">N</text>'
            f'<path class="lv" d="M{cx - 50} 52 a 50 50 0 0 1 100 0" '
            f'marker-end="url(#av)"/><text x="{cx + 54}" y="50" class="lbl">My</text>')
    # dispersion 2.5 k in the web (crippling / yielding) under the contact
    k = 2.5 * tf
    out += (f'<path class="dash" d="M{c0} {top + tf}l{-k} {k} M{cx + pl / 2} {top + tf}'
            f'l{k} {k}"/>'
            f'<line class="dim" x1="{c0 - k}" y1="{top + tf + k + 8}" x2="{cx + pl / 2 + k}" '
            f'y2="{top + tf + k + 8}" marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{c0}" y="{top + tf + k + 22}" class="m">$disp</text>')
    # axes
    ox, oy = 14.0, 120.0
    out += (f'<line class="lv" x1="{ox}" y1="{oy}" x2="{ox + 30}" y2="{oy}" '
            f'marker-end="url(#av)"/><text x="{ox + 34}" y="{oy + 4}" class="lbl">x</text>'
            f'<line class="lv" x1="{ox}" y1="{oy}" x2="{ox}" y2="{oy - 30}" '
            f'marker-end="url(#av)"/><text x="{ox - 4}" y="{oy - 36}" class="lbl">z</text>')
    tx = 420.0
    lines = ["$n1", "$n2", "$n3", "$n4", "$n5", "$n6", "$n7", "$n8", "$n9", "$n10"]
    out += "".join(f'<text x="{tx}" y="{40 + 22 * i}" class="{"b" if i == 0 else "lbl"}">'
                   f'{t}</text>' for i, t in enumerate(lines))
    out += f'<text x="{tx}" y="{40 + 22 * 11}" class="m">$legend</text>'
    return out


FORCES = Template(f"""
<svg width="820" height="300" viewBox="0 0 820 300">{DEFS}
{_forces()}
</svg>""")

def _tube_elevation(x0: float, top: float, length: float, h: float, t: float) -> str:
    """Rectangular HSS in elevation: the walls as bands, the inside light."""
    return (f'<rect class="web" x="{x0}" y="{top}" width="{length}" height="{h}"/>'
            f'<rect class="flg" x="{x0}" y="{top}" width="{length}" height="{t}"/>'
            f'<rect class="flg" x="{x0}" y="{top + h - t}" width="{length}" height="{t}"/>')


def _hss_beam() -> str:
    """B-1: column on a rectangular HSS beam, welded directly and on a plate (elevations),
    and the section across the beam with B, t and the footprint B_b."""
    top, h, t, bl = 120.0, 80.0, 6.0, 180.0
    out = ""
    for i, plate in enumerate((False, True)):
        cx = 110.0 + 230.0 * i
        tp = 8.0 if plate else 0.0
        w = 50.0
        out += _tube_elevation(cx - bl / 2, top, bl, h, t)
        if plate:
            out += (f'<rect class="plate" x="{cx - 45}" y="{top - tp}" width="90" '
                    f'height="{tp}"/>'
                    f'<path class="weld" d="M{cx - 45} {top}l-5 0l5 -5z M{cx + 45} {top}l5 0'
                    f'l-5 -5z"/>')
        y0 = top - tp
        out += (f'<rect class="web" x="{cx - w / 2}" y="20" width="{w}" height="{y0 - 20}"/>'
                f'<rect class="flg" x="{cx - w / 2}" y="20" width="5" height="{y0 - 20}"/>'
                f'<rect class="flg" x="{cx + w / 2 - 5}" y="20" width="5" '
                f'height="{y0 - 20}"/>'
                f'<path class="weld" d="M{cx - w / 2} {y0}l-5 0l5 -5z M{cx + w / 2} {y0}l5 0'
                f'l-5 -5z"/>'
                f'<text x="{cx - bl / 2}" y="{top + h + 24}" class="b">$c{i}</text>')
    # section across the beam
    cx, B, H = 600.0, 110.0, 80.0
    out += (f'<rect class="flg" x="{cx - B / 2}" y="{top}" width="{B}" height="{H}"/>'
            f'<rect fill="#ffffff" x="{cx - B / 2 + t}" y="{top + t}" width="{B - 2 * t}" '
            f'height="{H - 2 * t}"/>')
    bb = 70.0
    out += (f'<rect class="web" x="{cx - bb / 2}" y="20" width="{bb}" height="{top - 20}"/>'
            f'<rect class="flg" x="{cx - bb / 2}" y="20" width="5" height="{top - 20}"/>'
            f'<rect class="flg" x="{cx + bb / 2 - 5}" y="20" width="5" height="{top - 20}"/>'
            f'<line class="dim" x1="{cx - bb / 2}" y1="12" x2="{cx + bb / 2}" y2="12" '
            f'marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{cx - 8}" y="9" class="lbl">B_b</text>'
            f'<line class="dim" x1="{cx - B / 2}" y1="{top + H + 10}" x2="{cx + B / 2}" '
            f'y2="{top + H + 10}" marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{cx - 4}" y="{top + H + 24}" class="lbl">B</text>'
            f'<text x="{cx + B / 2 + 6}" y="{top + 10}" class="lbl">t</text>'
            f'<text x="{cx - B / 2}" y="{top + H + 44}" class="b">$c2</text>')
    out += (f'<text x="16" y="{top + H + 66}" class="m">$legend</text>'
            f'<text x="16" y="{top + H + 83}" class="m">$legend2</text>')
    return out


HSS_BEAM = Template(f"""
<svg width="700" height="300" viewBox="0 0 700 300">{DEFS}
{_hss_beam()}
</svg>""")

FIGURES = {"configuraciones": CONFIGURATIONS, "fuerzas": FORCES, "viga_hss": HSS_BEAM}

TEXTS = {
    "es": {
        "configuraciones": {
            "c0": "A-1 Placa apernada", "c1": "A-2 Con atiezadores",
            "c2": "A-3 Soldada al ala", "c3": "A-4 Arriba y abajo",
            "legend": "Elevación a lo largo de la viga. La columna puede ser W (en cualquier "
                      "orientación), HSS rectangular o redondo.",
            "legend2": "Cargas: N (tracción y compresión), Vx, Vy, Mx, My y T de la columna; "
                       "Mb de la viga."},
        "fuerzas": {
            "contact": "contacto", "disp": "l_b + 2.5 k a cada lado (§J10.2)",
            "n1": "Camino de las fuerzas",
            "n2": "1. Soldadura de la columna a la placa",
            "n3": "   (elástica; con extremo cepillado, solo tracción).",
            "n4": "2. Pernos: eje neutro elástico (Parte 7);",
            "n5": "   palanca en la placa y en el ala (Parte 9).",
            "n6": "3. Compresión al alma por el contacto:",
            "n7": "   §J10.2 a §J10.5, o a los atiezadores (§J10.8).",
            "n8": "4. Tracción: flexión del ala y alma (§J10.1, §J10.2).",
            "n9": "5. Mx, e·N y Vy: torsión de la viga (DG9).",
            "n10": "6. Placa en voladizo fuera del ala (§J4.5).",
            "legend": "Flecha roja: tracción del perno; azul: contacto."},
        "viga_hss": {
            "c0": "B-1 soldada al tubo", "c1": "B-1 con placa de apoyo",
            "c2": "Corte: β = B_b / B",
            "legend": "La columna es la rama de una unión en T (AISC 360-22, Tablas K3.2 y "
                      "K4.2): plastificación de la cara si β ≤ 0.85,",
            "legend2": "paredes laterales y reparto desigual en la columna si β > 0.85. Con "
                       "placa, la huella se reparte en su espesor."},
    },
    "en": {
        "configuraciones": {
            "c0": "A-1 Bolted plate", "c1": "A-2 With stiffeners",
            "c2": "A-3 Welded to flange", "c3": "A-4 Above and below",
            "legend": "Elevation along the beam. The column may be a W (either orientation), "
                      "a rectangular or a round HSS.",
            "legend2": "Loads: column N (tension and compression), Vx, Vy, Mx, My and T; beam "
                       "moment Mb."},
        "fuerzas": {
            "contact": "contact", "disp": "l_b + 2.5 k each side (§J10.2)",
            "n1": "Load path",
            "n2": "1. Column weld to the plate",
            "n3": "   (elastic; with a milled end, tension only).",
            "n4": "2. Bolts: elastic neutral axis (Part 7);",
            "n5": "   prying on the plate and the flange (Part 9).",
            "n6": "3. Compression into the web through the contact:",
            "n7": "   §J10.2 to §J10.5, or to the stiffeners (§J10.8).",
            "n8": "4. Tension: flange and web (§J10.1, §J10.2).",
            "n9": "5. Mx, e·N and Vy: beam torsion (DG9).",
            "n10": "6. Plate cantilever outside the flange (§J4.5).",
            "legend": "Red arrow: bolt tension; blue: contact."},
        "viga_hss": {
            "c0": "B-1 welded to the tube", "c1": "B-1 with a bearing plate",
            "c2": "Section: β = B_b / B",
            "legend": "The column is the branch of a T-connection (AISC 360-22, Tables K3.2 "
                      "and K4.2): face plastification when β ≤ 0.85,",
            "legend2": "sidewalls and uneven load on the column when β > 0.85. With a "
                       "plate, the footprint spreads through its thickness."},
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
                path = OUT / lang / f"cv_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
