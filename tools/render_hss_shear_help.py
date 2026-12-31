# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the pictures of the plates and angles on an HSS column for help topic 08.

    xvfb-run -a .venv/bin/python tools/render_hss_shear_help.py [--chromium /path/to/chrome]

Writes ``corte_simple_hss.png`` (the four connections from the scene of the program, without
text, the same in both languages) and ``corte_simple_hss_esquema.png`` (plan of the welds of
each one, the program's own sketch) in ``src/openfemconex/help/img/<lang>/``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_shear_tab_help import STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"
TEMPLATES = ("tab_hss", "through_plate", "double_angle_hss", "single_angle")

TEXTS = {
    "es": ("Placa en la cara", "Placa pasante", "Ranura acampanada", "Un ángulo",
           "filetes a ambos lados", "ranura y filetes en las dos caras",
           "ángulos hasta las esquinas", "filete en punta y borde inferior"),
    "en": ("Plate on the face", "Through plate", "Flare-bevel groove", "Single angle",
           "fillets on both sides", "slot and fillets at both faces",
           "angles up to the corners", "fillet along toe and bottom edge"),
}


def tube(cx: float, half: float, slot: bool = False) -> str:
    """Plan of the tube, its loaded face at y = 210; with the slots of a through plate."""
    out = (f'<rect x="{cx - half}" y="90" width="{2 * half}" height="120" rx="16" class="web"/>'
           f'<rect x="{cx - half + 10}" y="100" width="{2 * half - 20}" height="100" rx="8" '
           'fill="#ffffff"/>')
    if slot:
        out += "".join(f'<rect x="{cx + 4}" y="{y}" width="10" height="12" fill="#ffffff"/>'
                       for y in (89, 199))
    return out


def tri(x: float, y: float, dx: float, dy: float) -> str:
    return f'<path d="M{x} {y} h{dx} L{x} {y + dy} z" class="weld"/>'


def plan(kind: int, cx: float, title: str, note: str) -> str:
    """One connection seen from above: the beam web goes down from the face."""
    half = 45 if kind == 2 else 70
    out = [f'<text class="b" x="{cx}" y="40" text-anchor="middle">{title}</text>',
           tube(cx, half, kind == 1),
           f'<rect x="{cx - 4}" y="222" width="8" height="98" class="web"/>']
    if kind < 2:
        top = 72 if kind else 210
        out.append(f'<rect x="{cx + 4}" y="{top}" width="10" height="{282 - top}" class="plate"/>')
        out += [tri(cx + 14, 210, 9, 9), tri(cx + 4, 210, -9, 9)]
        if kind:
            out += [tri(cx + 14, 90, 9, -9), tri(cx + 4, 90, -9, -9)]
        bolt = (cx - 12, cx + 22)
    else:
        leg = 58 if kind == 2 else 46
        for s in (1, -1) if kind == 2 else (1,):
            x0 = cx + 4 if s > 0 else cx - 4 - leg
            out.append(f'<rect x="{x0}" y="210" width="{leg}" height="9" class="plate"/>')
            x0 = cx + 4 if s > 0 else cx - 13
            out.append(f'<rect x="{x0}" y="210" width="9" height="72" class="plate"/>')
            if kind == 2:  # the groove between the leg and the rounded corner
                x = cx + s * half
                out.append(f'<path d="M{x - s * 15} 210 h{s * 15} v-15 q0 15 {-s * 15} 15 z" '
                           'class="weld"/>')
            else:
                out.append(tri(cx + 4 + leg, 210, 9, 9))
        bolt = (cx - 21 if kind == 2 else cx - 12, cx + 21)
    out.append(f'<line x1="{bolt[0]}" y1="258" x2="{bolt[1]}" y2="258" class="lc" '
               'stroke-width="5"/>')
    out.append(f'<text class="m" x="{cx}" y="345" text-anchor="middle">{note}</text>')
    return "".join(out)


def sketch(texts: tuple[str, ...]) -> str:
    body = "".join(plan(k, 120 + 235 * k, texts[k], texts[4 + k]) for k in range(4))
    return ('<svg width="950" height="360" viewBox="0 0 950 360" '
            f'xmlns="http://www.w3.org/2000/svg">{body}</svg>')


def scene() -> None:
    import pyvista as pv
    from openconex.units import UnitSystem

    from openfemconex import shear_tab_project as stp
    from openfemconex import st_scene

    p = pv.Plotter(off_screen=True, window_size=(1200, 900), shape=(2, 2), border=False)
    for k, template in enumerate(TEMPLATES):
        p.subplot(k // 2, k % 2)
        p.set_background("white")
        st = stp.build(stp.new_connection(configuration=template), UnitSystem())
        st_scene.draw(p, st)
        # the through plate from behind the column, where it comes out
        p.view_vector((-0.6 if st.through else 0.75, 1.0, 0.4), viewup=(0, 0, 1))
        p.reset_camera()
        focal = (0.0, 0.0, -st.beam.d / 2)
        pos, old = p.camera.position, p.camera.focal_point
        p.camera.focal_point = focal
        p.camera.position = tuple(pos[i] - old[i] + focal[i] for i in range(3))
        p.camera.zoom(1.7)
    for lang in TEXTS:
        p.screenshot(str(OUT / lang / "corte_simple_hss.png"))
    p.close()


def main() -> None:
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", help="Chrome or Chromium executable")
    args = parser.parse_args()
    scene()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        page = browser.new_page(device_scale_factor=1)
        for lang, texts in TEXTS.items():
            page.set_content(f"<!doctype html><meta charset=utf-8>{STYLE}"
                             f"<div class=card>{sketch(texts)}</div>")
            page.locator(".card").screenshot(
                path=str(OUT / lang / "corte_simple_hss_esquema.png"))
        browser.close()


if __name__ == "__main__":
    main()
