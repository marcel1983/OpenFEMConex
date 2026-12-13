# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the sketch of the seats on an HSS column for help topic 08.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_hss_seat_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/corte_simple_asiento_hss_esquema.png`` in
Spanish and English: the plan of the HSS face with the workable flat B - 3t, the
stiffener and the seat plate welds 0.2 l on each side, and the side view of the
stiffened seat with the wall that bends between the sidewalls. The drawing is the
program's own SVG sketch; it is not taken from AISC or any other source.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_shear_tab_help import STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"

SVG = Template("""
<svg width="760" height="330" viewBox="0 0 760 330" xmlns="http://www.w3.org/2000/svg">
 <text class="b" x="20" y="24">$plan</text>
 <rect x="60" y="150" width="240" height="150" rx="22" class="web"/>
 <rect x="74" y="164" width="212" height="122" rx="12" fill="#ffffff"/>
 <rect x="130" y="60" width="100" height="90" class="plate"/>
 <rect x="174" y="62" width="12" height="88" class="flg"/>
 <rect x="144" y="146" width="72" height="5" class="weld"/>
 <line x1="82" y1="140" x2="278" y2="140" class="dim"/>
 <line x1="82" y1="134" x2="82" y2="146" class="dim"/>
 <line x1="278" y1="134" x2="278" y2="146" class="dim"/>
 <text class="m" x="236" y="132">$flat</text>
 <line x1="144" y1="48" x2="216" y2="48" class="dim"/>
 <line x1="144" y1="42" x2="144" y2="54" class="dim"/>
 <line x1="216" y1="42" x2="216" y2="54" class="dim"/>
 <text class="m" x="128" y="38">$weld</text>
 <line x1="60" y1="316" x2="300" y2="316" class="dim"/>
 <text class="m" x="170" y="312">B</text>
 <text class="m" x="236" y="80">W</text>
 <text class="lbl" x="96" y="226">$hss</text>

 <text class="b" x="400" y="24">$side</text>
 <rect x="420" y="40" width="22" height="280" class="web"/>
 <rect x="442" y="96" width="260" height="10" class="flg"/>
 <rect x="442" y="106" width="260" height="20" class="web"/>
 <rect x="442" y="126" width="110" height="9" class="plate"/>
 <path d="M442 135 h96 l-96 140 z" class="flg"/>
 <rect x="442" y="135" width="5" height="140" class="weld"/>
 <rect x="442" y="126" width="5" height="9" class="weld"/>
 <line x1="494" y1="70" x2="494" y2="118" class="lv"/>
 <path d="M494 122 l-6 -10 h12 z" class="t"/>
 <text class="lbl" x="502" y="80">R</text>
 <line x1="442" y1="300" x2="538" y2="300" class="dim"/>
 <text class="m" x="484" y="316">W</text>
 <line x1="560" y1="135" x2="560" y2="275" class="dim"/>
 <text class="m" x="566" y="210">l</text>
 <path d="M431 150 q-14 60 0 120" class="lc"/>
 <text class="m" x="590" y="160">$wall1</text>
 <text class="m" x="590" y="178">$wall2</text>
 <text class="m" x="590" y="196">$wall3</text>
</svg>
""")

TEXTS = {
    "es": {"plan": "Planta de la cara", "flat": "B − 3t", "weld": "0,2 l + t_s + 0,2 l",
           "hss": "pared de espesor t", "side": "Vista lateral",
           "wall1": "La pared se flexiona entre", "wall2": "las paredes laterales:",
           "wall3": "tabla 10-15 (k·t²/W)"},
    "en": {"plan": "Plan of the face", "flat": "B − 3t", "weld": "0.2 l + t_s + 0.2 l",
           "hss": "wall of thickness t", "side": "Side view",
           "wall1": "The wall bends between", "wall2": "the sidewalls:",
           "wall3": "Table 10-15 (k·t²/W)"},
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
            page.set_content(f"<!doctype html><meta charset=utf-8>{STYLE}"
                             f"<div class=card>{SVG.substitute(texts)}</div>")
            path = OUT / lang / "corte_simple_asiento_hss_esquema.png"
            page.locator(".card").screenshot(path=str(path))
            print(path)
        browser.close()


if __name__ == "__main__":
    main()
