# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render ``ar_hss.png``, the sketch of the braces at an HSS column for help topic 16.

    .venv/bin/python tools/render_hss_bracing_help.py [--chromium /path/to/chrome]

Plan of a gusset on the face and through the tube, and the yield lines of the wall; the
program's own sketch, in ``src/openfemconex/help/img/<lang>/``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_hss_shear_help import OUT, tri  # noqa: E402
from render_shear_tab_help import STYLE  # noqa: E402

TEXTS = {
    "es": ("Cartela en la cara", "Cartela pasante", "Líneas de fluencia de la pared",
           "una pared toma H", "cada cara toma H", "vista de la cara cargada", "cartela"),
    "en": ("Gusset on the face", "Gusset through the tube", "Yield lines of the wall",
           "one wall takes H", "each face takes H", "view of the loaded face", "gusset"),
}
SUB = '<tspan dy="4" font-size="10">c</tspan>'


def plan(cx: float, title: str, note: str, through: bool) -> str:
    """The tube and the gusset seen from above; the wall bends under H_c."""
    out = [f'<text class="b" x="{cx}" y="40" text-anchor="middle">{title}</text>',
           f'<rect x="{cx - 80}" y="75" width="160" height="150" rx="18" class="web"/>',
           f'<rect x="{cx - 68}" y="87" width="136" height="126" rx="9" fill="#ffffff"/>']
    top = 60 if through else 225
    out.append(f'<rect x="{cx - 7}" y="{top}" width="14" height="{305 - top}" class="plate"/>')
    for s in (1, -1):
        out.append(tri(cx + 7 * s, 225, 11 * s, 11))
        if through:
            out.append(tri(cx + 7 * s, 75, 11 * s, -11))
    if not through:  # the wall pushed in, exaggerated
        out.append(f'<path d="M{cx - 66} 213 Q{cx} 178 {cx + 66} 213" class="lc" fill="none" '
                   'stroke-dasharray="5 4"/>')
    out.append(f'<path d="M{cx} 335 V313" class="lc" stroke-width="3"/>'
               f'<path d="M{cx} 306 l-6 11 h12 z" fill="#1f6fb5"/>'
               f'<text class="m" x="{cx + 14}" y="334">H{SUB}</text>'
               f'<text class="m" x="{cx}" y="365" text-anchor="middle">{note}{SUB}'
               f'<tspan dy="-4">{"/2" if through else ""}</tspan></text>')
    return "".join(out)


def face(cx: float, title: str, note: str, gusset: str) -> str:
    """The loaded face with its yield lines around the gusset."""
    x0, x1, y0, y1 = cx - 80, cx + 80, 130, 240
    out = [f'<text class="b" x="{cx}" y="40" text-anchor="middle">{title}</text>',
           f'<rect x="{x0 - 12}" y="60" width="184" height="260" class="web"/>',
           f'<rect x="{x0}" y="60" width="160" height="260" fill="#ffffff"/>']
    up, low = y0 - 48, y1 + 48
    lines = [(x0, up, x1, up), (x0, low, x1, low), (x0, up, x0, low), (x1, up, x1, low),
             (cx, y0, x0, up), (cx, y0, x1, up), (cx, y1, x0, low), (cx, y1, x1, low),
             (cx - 5, y0, cx - 5, y1), (cx + 5, y0, cx + 5, y1)]
    out += [f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" class="lc" stroke-dasharray="6 4"/>'
            for a, b, c, d in lines]
    out.append(f'<rect x="{cx - 5}" y="{y0}" width="10" height="{y1 - y0}" class="plate"/>'
               f'<text class="m" x="{cx + 14}" y="190">{gusset}</text>'
               f'<text class="m" x="{cx}" y="365" text-anchor="middle">{note}</text>')
    return "".join(out)


def sketch(t: tuple[str, ...]) -> str:
    body = (plan(150, t[0], t[3], False) + plan(430, t[1], t[4], True)
            + face(710, t[2], t[5], t[6]))
    return ('<svg width="860" height="380" viewBox="0 0 860 380" '
            f'xmlns="http://www.w3.org/2000/svg">{body}</svg>')


def main() -> None:
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", help="Chrome or Chromium executable")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        page = browser.new_page(device_scale_factor=1)
        for lang, texts in TEXTS.items():
            page.set_content(f"<!doctype html><meta charset=utf-8>{STYLE}"
                             f"<div class=card>{sketch(texts)}</div>")
            page.locator(".card").screenshot(path=str(OUT / lang / "ar_hss.png"))
        browser.close()


if __name__ == "__main__":
    main()
