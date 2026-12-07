# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the bolted splice of single and double
angles.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_angle_splice_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/angulares_*.png`` in Spanish and English. The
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

LEG, T, TP = 78.0, 7.0, 8.0
"""Leg length, angle and plate thickness of the sketches (px)."""
GAGE, W = 40.0, 56.0


def _angle(x: float, y: float, s: float, cls: str = "flg", leg: float = LEG,
           t: float = T) -> str:
    """Angle with its heel at (x, y): vertical leg up, horizontal leg towards s (±1)."""
    xs = x if s > 0 else x - t
    xh = x if s > 0 else x - leg
    return (f'<rect class="{cls}" x="{xs}" y="{y - leg}" width="{t}" height="{leg}"/>'
            f'<rect class="{cls}" x="{xh}" y="{y - t}" width="{leg}" height="{t}"/>')


def _hplate(x: float, y: float, s: float) -> str:
    x0 = x + s * (GAGE - W / 2)
    return f'<rect class="plate" x="{min(x0, x0 + s * W)}" y="{y}" width="{W}" height="{TP}"/>'


def _vplate(x: float, y: float, s: float, t: float = TP) -> str:
    """Plate on the back of the vertical leg of the angle whose heel is at x (the plate
    is on the side -s)."""
    x0 = x - t if s > 0 else x
    return f'<rect class="plate" x="{x0}" y="{y - GAGE - W / 2}" width="{t}" height="{W}"/>'


def _hbolt(x: float, y: float, s: float, top: float, bottom: float) -> str:
    xb = x + s * GAGE
    return f'<line class="bolt" x1="{xb}" y1="{y - top}" x2="{xb}" y2="{y + bottom}"/>'


def _vbolt(x0: float, x1: float, y: float) -> str:
    return f'<line class="bolt" x1="{x0}" y1="{y - GAGE}" x2="{x1}" y2="{y - GAGE}"/>'


def _cell(i: int, title: str, body: str) -> str:
    cx, cy = 30 + (i % 3) * 215, 20 + (i // 3) * 175
    return (f'<g transform="translate({cx},{cy})">{body}'
            f'<text x="0" y="150" class="b">{title}</text></g>')


def _configurations() -> str:
    y = 118.0
    cells = []
    # L-1: plate under the horizontal leg
    x = 40.0
    cells.append(_angle(x, y, 1) + _hplate(x, y, 1) + _hbolt(x, y, 1, T + 5, TP + 5))
    # L-2: plates on both legs
    cells.append(_angle(x, y, 1) + _hplate(x, y, 1) + _vplate(x, y, 1)
                 + _hbolt(x, y, 1, T + 5, TP + 5) + _vbolt(x - TP - 5, x + T + 5, y))
    # L-3: nested angle
    cells.append(_angle(x, y, 1) + _angle(x + T, y - T, 1, "plate", LEG - 18, T)
                 + _hbolt(x, y, 1, 2 * T + 5, 5) + _vbolt(x - 5, x + 2 * T + 5, y))
    # 2L-1: plates per angle
    c, g = 95.0, 2 * TP + 4
    body = ""
    for s in (1.0, -1.0):
        xh = c + s * g / 2
        body += (_angle(xh, y, s) + _hplate(xh, y, s) + _vplate(xh, y, s)
                 + _hbolt(xh, y, s, T + 5, TP + 5))
        body += _vbolt(xh - s * (TP + 4), xh + s * (T + 5), y) if s > 0 else \
            _vbolt(xh + s * (T + 5), xh - s * (TP + 4), y)
    cells.append(body)
    # 2L-2: central plate in double shear
    g = 18.0
    body = (f'<rect class="plate" x="{c - TP / 2}" y="{y - GAGE - W / 2}" width="{TP}" '
            f'height="{W}"/>'
            f'<rect x="{c - g / 2}" y="{y - GAGE - W / 2}" width="{(g - TP) / 2}" '
            f'height="{W}" fill="#9aa9b8"/>'
            f'<rect x="{c + TP / 2}" y="{y - GAGE - W / 2}" width="{(g - TP) / 2}" '
            f'height="{W}" fill="#9aa9b8"/>')
    for s in (1.0, -1.0):
        xh = c + s * g / 2
        body += _angle(xh, y, s) + _hplate(xh, y, s) + _hbolt(xh, y, s, T + 5, TP + 5)
    body += _vbolt(c - g / 2 - T - 5, c + g / 2 + T + 5, y)
    cells.append(body)
    # 2L-3: nested angles
    g = 18.0
    body = ""
    for s in (1.0, -1.0):
        xh = c + s * g / 2
        body += (_angle(xh, y, s) + _angle(xh + s * T, y - T, s, "plate", LEG - 18, T)
                 + _hbolt(xh, y, s, 2 * T + 5, 5))
        x0, x1 = sorted((xh - s * 5, xh + s * (2 * T + 5)))
        body += _vbolt(x0, x1, y)
    cells.append(body)
    return "".join(_cell(i, f"${{c{i}}}", b) for i, b in enumerate(cells))


CONFIGURATIONS = Template(f"""
<svg width="680" height="395" viewBox="0 0 680 395">{DEFS}
{_configurations()}
<text x="20" y="370" class="m">$legend</text>
<text x="20" y="387" class="m">$legend2</text>
</svg>""")


def _elevation() -> str:
    """One leg in elevation: two members, the plate and the bolts on each side."""
    y0, h = 150.0, 70.0
    out = (f'<rect class="web" x="300" y="{y0}" width="185" height="{h}"/>'
           f'<rect class="web" x="491" y="{y0}" width="185" height="{h}"/>'
           f'<rect class="plate" x="380" y="{y0 + 6}" width="216" height="{h - 12}" '
           f'opacity=".85"/>')
    for x in (402, 432, 462, 520, 550, 580):
        for yy in (y0 + 22, y0 + 48):
            out += f'<circle class="hole" cx="{x}" cy="{yy}" r="5"/>'
    out += (f'<path class="dash" d="M380 {y0 + 22}H462V{y0 + h}"/>'
            f'<line x1="300" y1="{y0 + h / 2}" x2="250" y2="{y0 + h / 2}" class="lt" '
            f'marker-end="url(#at)"/>'
            f'<line x1="676" y1="{y0 + h / 2}" x2="720" y2="{y0 + h / 2}" class="lt" '
            f'marker-end="url(#at)"/>'
            f'<line x1="488" y1="{y0 - 18}" x2="488" y2="{y0 + h + 18}" class="dash"/>')
    return out


FORCES = Template(f"""
<svg width="760" height="300" viewBox="0 0 760 300">{DEFS}
 {_angle(70, 220, 1, "flg", 120, 12)}
 <circle cx="104" cy="186" r="5" fill="#1c2227"/>
 <text x="112" y="182" class="m">G</text>
 <line x1="64" y1="130" x2="64" y2="60" class="lt" marker-end="url(#at)"/>
 <text x="10" y="56" class="lbl t">F<tspan dy="4" font-size="10">v</tspan></text>
 <line x1="150" y1="234" x2="220" y2="234" class="lt" marker-end="url(#at)"/>
 <text x="226" y="238" class="lbl t">F<tspan dy="4" font-size="10">h</tspan></text>
 <text x="20" y="262" class="b">$section</text>
 <text x="20" y="282" class="m">$split</text>
 {_elevation()}
 <text x="236" y="176" class="lbl t">$leg</text>
 <text x="300" y="140" class="m">$member_a</text>
 <text x="600" y="140" class="m">$member_b</text>
 <text x="455" y="128" class="m">$joint</text>
 <text x="300" y="250" class="m">$bolts</text>
 <text x="300" y="268" class="m">$block</text>
 <text x="300" y="286" class="m">$plate</text>
</svg>""")

TEXTS = {
    "es": {
        "configuraciones": dict(
            c0="L-1 un ala", c1="L-2 ambas alas", c2="L-3 ángulo interior",
            c3="2L-1 placas por angular", c4="2L-2 placa central", c5="2L-3 ángulos interiores",
            legend="Corte por la junta: ángulos en azul oscuro, cubreplacas y ángulos de "
                   "empalme en claro,",
            legend2="rellenos en gris; las líneas negras son los pernos."),
        "fuerzas": dict(
            section="Sección en la junta", split="N, My, Mz → fuerza de cada ala (elástico)",
            leg="F del ala", member_a="tramo A", member_b="tramo B", joint="junta",
            bolts="Pernos: F + V + momento en el plano, método elástico (Parte 7)",
            block="Bloque de cortante del ángulo (línea de trazos) y de la placa (§J4.3)",
            plate="Placa: tracción §J4.1, compresión §J4.4 en la junta"),
    },
    "en": {
        "configuraciones": dict(
            c0="L-1 one leg", c1="L-2 both legs", c2="L-3 nested angle",
            c3="2L-1 plates per angle", c4="2L-2 central plate", c5="2L-3 nested angles",
            legend="Section at the joint: angles in dark blue, splice plates and splice "
                   "angles in light,",
            legend2="fillers in grey; black lines are the bolts."),
        "fuerzas": dict(
            section="Section at the joint", split="N, My, Mz → force of each leg (elastic)",
            leg="leg F", member_a="member A", member_b="member B", joint="joint",
            bolts="Bolts: F + V + in-plane moment, elastic method (Part 7)",
            block="Block shear of the angle (dashed) and of the plate (§J4.3)",
            plate="Plate: tension §J4.1, compression §J4.4 at the joint"),
    },
}

FIGURES = {"configuraciones": CONFIGURATIONS, "fuerzas": FORCES}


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
                path = OUT / lang / f"angulares_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
