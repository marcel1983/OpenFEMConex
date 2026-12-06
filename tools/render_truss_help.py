# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the truss support on an HSS column.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_truss_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/armadura_*.png`` in Spanish and English. The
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

ROWS = [70 + 26 * i for i in range(9)]
"""Heights of the bolt rows in the elevation (top to bottom)."""


def _bolts() -> str:
    out = ""
    for i, y in enumerate(ROWS):
        out += f'<line class="bolt" x1="150" y1="{y}" x2="196" y2="{y}"/>'
        if i < 4:  # tension rows: arrows pulling the truss plate away
            w = 2.6 - 0.5 * i
            out += (f'<line x1="200" y1="{y}" x2="{226 + 10 * w}" y2="{y}" class="lt" '
                    f'marker-end="url(#at)"/>')
    for y in [r - 13 for r in ROWS] + [ROWS[-1] + 13]:
        out += f'<path class="plate" d="M150 {y - 2}h-58v4h58z"/>'
    return out


FORCES = Template(f"""
<svg width="720" height="370" viewBox="0 0 660 340">{DEFS}
 <rect class="web" x="40" y="20" width="52" height="300"/>
 <rect class="flg" x="88" y="20" width="4" height="300"/>
 <rect class="plate" x="150" y="52" width="14" height="246"/>
 <rect class="plate" x="164" y="44" width="14" height="262"/>
 <rect x="178" y="66" width="250" height="20" class="flg"/>
 <rect x="178" y="270" width="250" height="20" class="flg"/>
 <path d="M178 270 L330 90" stroke="#4f6f93" stroke-width="10"/>
 {_bolts()}
 <line x1="430" y1="76" x2="500" y2="76" class="lt" marker-end="url(#at)"/>
 <text x="440" y="66" class="lbl t">$top</text>
 <line x1="500" y1="280" x2="430" y2="280" class="lc" marker-end="url(#ac)"/>
 <text x="440" y="302" class="lbl c">$bottom</text>
 <line x1="350" y1="66" x2="330" y2="90" class="lc" marker-end="url(#ac)"/>
 <text x="300" y="150" class="lbl c">$diagonal</text>
 <rect x="150" y="250" width="28" height="48" fill="#1f6fb2" opacity=".25"/>
 <text x="240" y="258" class="lbl c">$contact</text>
 <text x="200" y="40" class="lbl t">$tension</text>
 <text x="96" y="16" class="m">$stiffeners</text>
 <text x="28" y="334" class="m">$column</text>
 <text x="150" y="334" class="m">$plates</text>
 <text x="455" y="170" class="b">$resultant</text>
 <text x="455" y="190" class="m">N, V, H, M</text>
 <text x="455" y="208" class="m">$axes</text>
</svg>""")

TEXTS = {
    "es": {"fuerzas": dict(top="cuerda superior: tracción", bottom="cuerda inferior",
                           diagonal="diagonal", contact="contacto (compresión)",
                           tension="pernos en tracción (eje neutro elástico)",
                           stiffeners="atiezadores entre filas", column="columna HSS",
                           plates="placa de columna y de armadura",
                           resultant="Resultante", axes="en el centro de los pernos")},
    "en": {"fuerzas": dict(top="top chord: tension", bottom="bottom chord",
                           diagonal="diagonal", contact="contact (compression)",
                           tension="bolts in tension (elastic neutral axis)",
                           stiffeners="stiffeners between rows", column="HSS column",
                           plates="column and truss plates",
                           resultant="Resultant", axes="at the bolt-group centre")},
}

FIGURES = {"fuerzas": FORCES}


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
                path = OUT / lang / f"armadura_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
