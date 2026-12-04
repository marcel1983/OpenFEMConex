# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the beam and column splices.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_splice_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/empalme_*.png`` in Spanish and English. The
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


def _bolt_line(x: float, y0: float, y1: float) -> str:
    return f'<line class="bolt" x1="{x}" y1="{y0}" x2="{x}" y2="{y1}"/>'


def _dots(xs, ys, r: float = 4.0) -> str:
    return "".join(f'<circle class="hole" cx="{x}" cy="{y}" r="{r}"/>' for x in xs for y in ys)


def _hbolts(ys, x_left: float, x_right: float) -> str:
    """Horizontal bolts through both flanges of a column, at heights ``ys``."""
    return "".join(f'<line class="bolt" x1="148" y1="{y}" x2="{x_left}" y2="{y}"/>'
                   f'<line class="bolt" x1="{x_right}" y1="{y}" x2="352" y2="{y}"/>'
                   for y in ys)


# beam splice in elevation: flanges at y 80-92 and 238-250, gap at x 300-310
BEAM = Template(f"""
<svg width="720" height="360" viewBox="0 0 620 330">{DEFS}
 <rect class="web" x="30" y="92" width="270" height="146"/>
 <rect class="web" x="310" y="92" width="270" height="146"/>
 <rect class="flg" x="30" y="80" width="270" height="12"/>
 <rect class="flg" x="310" y="80" width="270" height="12"/>
 <rect class="flg" x="30" y="238" width="270" height="12"/>
 <rect class="flg" x="310" y="238" width="270" height="12"/>
 <rect class="plate" x="190" y="68" width="230" height="12"/>
 <rect class="plate" x="190" y="250" width="230" height="12"/>
 <rect class="plate" x="200" y="92" width="100" height="8"/>
 <rect class="plate" x="310" y="92" width="100" height="8"/>
 <rect class="plate" x="250" y="125" width="110" height="80" opacity=".85"/>
 {''.join(_bolt_line(x, 62, 104) + _bolt_line(x, 234, 268) for x in (210, 240, 270, 340, 370, 400))}
 {_dots((268, 342), (140, 165, 190))}
 <line x1="420" y1="58" x2="520" y2="58" class="lt" marker-end="url(#at)"/>
 <text x="450" y="50" class="lbl t">$tension</text>
 <line x1="520" y1="274" x2="420" y2="274" class="lc" marker-end="url(#ac)"/>
 <text x="450" y="292" class="lbl c">$compression</text>
 <line x1="305" y1="170" x2="305" y2="118" class="lv" marker-end="url(#av)"/>
 <text x="312" y="122" class="b">V</text>
 <path d="M565 120 a 48 48 0 1 1 0 90" class="lv" marker-end="url(#av)"/>
 <text x="590" y="170" class="b">M</text>
 <path class="dim" d="M268 220 H305 M268 214 V226 M305 214 V226"/>
 <text x="262" y="236" class="m">e</text>
 <text x="40" y="70" class="m">$left</text><text x="500" y="320" class="m">$right</text>
 <text x="320" y="318" class="m">$gap</text>
 <line x1="330" y1="306" x2="306" y2="252" class="dim"/>
 <text x="40" y="318" class="m">$inner</text>
 <line x1="90" y1="306" x2="205" y2="100" class="dim"/>
</svg>""")

# column splice in elevation: upper column (shallower) on top, fillers, finished ends
COLUMN = Template(f"""
<svg width="620" height="440" viewBox="0 0 520 420">{DEFS}
 <rect class="web" x="190" y="20" width="120" height="180"/>
 <rect class="flg" x="178" y="20" width="12" height="180"/>
 <rect class="flg" x="310" y="20" width="12" height="180"/>
 <rect class="web" x="180" y="200" width="140" height="200"/>
 <rect class="flg" x="168" y="200" width="12" height="200"/>
 <rect class="flg" x="320" y="200" width="12" height="200"/>
 <rect x="168" y="110" width="10" height="90" fill="#c9a86a"/>
 <rect x="322" y="110" width="10" height="90" fill="#c9a86a"/>
 <rect class="plate" x="156" y="110" width="12" height="190"/>
 <rect class="plate" x="332" y="110" width="12" height="190"/>
 {_hbolts((130, 155, 180), 196, 304)}
 {_hbolts((220, 245, 270), 186, 314)}
 <line x1="168" y1="200" x2="332" y2="200" class="gap"/>
 <line x1="250" y1="0" x2="250" y2="60" class="lc" marker-end="url(#ac)"/>
 <text x="258" y="20" class="b c">P</text>
 <line x1="100" y1="170" x2="100" y2="120" class="lt" marker-end="url(#at)"/>
 <text x="20" y="110" class="lbl t">$tension</text>
 <line x1="400" y1="120" x2="400" y2="170" class="lc" marker-end="url(#ac)"/>
 <text x="370" y="110" class="lbl c">$bearing</text>
 <text x="360" y="205" class="m">$finished</text>
 <text x="20" y="330" class="m">$filler</text>
 <line x1="80" y1="320" x2="170" y2="160" class="dim"/>
 <text x="340" y="45" class="m">$upper</text>
 <text x="340" y="385" class="m">$lower</text>
</svg>""")

# dimensions of the flange plates and bolts, in plan of one flange
DIMENSIONS = Template(f"""
<svg width="700" height="330" viewBox="0 0 600 300">{DEFS}
 <rect class="flg" x="20" y="70" width="275" height="140" opacity=".55"/>
 <rect class="flg" x="305" y="70" width="275" height="140" opacity=".55"/>
 <rect class="plate" x="175" y="90" width="250" height="100"/>
 {_dots((205, 235, 265), (115, 165), 5)}
 {_dots((335, 365, 395), (115, 165), 5)}
 <line x1="295" y1="60" x2="295" y2="220" class="dash"/>
 <line x1="305" y1="60" x2="305" y2="220" class="dash"/>
 <path class="dim" d="M265 240 H295 M265 234 V246 M295 234 V246"/>
 <text x="262" y="262" class="lbl">$lev_member</text>
 <path class="dim" d="M175 240 H205 M175 234 V246 M205 234 V246"/>
 <text x="168" y="262" class="lbl">$lev_plate</text>
 <path class="dim" d="M205 40 H235 M205 34 V46 M235 34 V46"/>
 <text x="215" y="30" class="lbl">$spacing</text>
 <path class="dim" d="M470 115 V165 M464 115 H476 M464 165 H476"/>
 <text x="480" y="145" class="lbl">$gage</text>
 <path class="dim" d="M440 90 V190 M434 90 H446 M434 190 H446"/>
 <text x="410" y="60" class="lbl">$width</text>
 <line x1="425" y1="64" x2="438" y2="92" class="dim"/>
 <text x="300" y="290" class="m">$gap</text>
 <text x="25" y="62" class="m">$member</text>
</svg>""")

TEXTS = {
    "es": {
        "viga_fuerzas": dict(tension="T = M/d − P·Af/A", compression="C = M/d + P·Af/A",
                             left="viga", right="viga", gap="separación entre extremos",
                             inner="cubreplacas interiores (opcionales)"),
        "columna_fuerzas": dict(tension="T neta en las placas", bearing="C por contacto",
                                finished="extremos fresados", filler="relleno",
                                upper="superior: menor peralte", lower="inferior"),
        "cotas": dict(lev_member="lev,m", lev_plate="lev,p", spacing="s", gage="g",
                      width="ancho", gap="separación (eje del empalme)",
                      member="ala del miembro"),
    },
    "en": {
        "viga_fuerzas": dict(tension="T = M/d − P·Af/A", compression="C = M/d + P·Af/A",
                             left="beam", right="beam", gap="gap between the ends",
                             inner="inner plates (optional)"),
        "columna_fuerzas": dict(tension="net T in the plates", bearing="C by bearing",
                                finished="finished ends", filler="filler",
                                upper="upper: shallower", lower="lower"),
        "cotas": dict(lev_member="lev,m", lev_plate="lev,p", spacing="s", gage="g",
                      width="width", gap="gap (splice centreline)", member="member flange"),
    },
}

FIGURES = {"viga_fuerzas": BEAM, "columna_fuerzas": COLUMN, "cotas": DIMENSIONS}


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
                path = OUT / lang / f"empalme_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
