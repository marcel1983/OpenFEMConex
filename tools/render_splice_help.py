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

# welded splices: CJP beam (elevation), welded flange plate (plan), PJP column
WELDS = Template(f"""
<svg width="760" height="330" viewBox="0 0 720 310">{DEFS}
 <g transform="translate(10,20)">
  <rect class="flg" x="0" y="20" width="200" height="12"/>
  <rect class="flg" x="0" y="168" width="200" height="12"/>
  <path class="web" d="M0 32 H90 V44 A10 10 0 0 0 100 54 V146 A10 10 0 0 0 90 156 V168 H0 Z"/>
  <path class="web" d="M200 32 H110 V44 A10 10 0 0 1 100 54 V146 A10 10 0 0 1 110 156 V168 H200 Z"/>
  <rect class="weld" x="96" y="20" width="8" height="12"/>
  <rect class="weld" x="96" y="168" width="8" height="12"/>
  <rect class="weld" x="97" y="54" width="6" height="92"/>
  <line x1="130" y1="10" x2="101" y2="24" class="dim"/>
  <text x="120" y="8" class="m">CJP</text>
  <line x1="45" y1="12" x2="92" y2="46" class="dim"/>
  <text x="0" y="8" class="m">$access</text>
  <text x="0" y="230" class="b">$cjp</text>
  <text x="0" y="250" class="m">$cjp_note</text>
 </g>
 <g transform="translate(250,20)">
  <rect class="flg" x="0" y="40" width="98" height="120" opacity=".55"/>
  <rect class="flg" x="104" y="40" width="98" height="120" opacity=".55"/>
  <rect class="plate" x="30" y="60" width="142" height="80"/>
  <rect class="weld" x="40" y="54" width="50" height="6"/>
  <rect class="weld" x="40" y="140" width="50" height="6"/>
  <rect class="weld" x="112" y="54" width="50" height="6"/>
  <rect class="weld" x="112" y="140" width="50" height="6"/>
  <rect class="weld" x="24" y="60" width="6" height="80"/>
  <rect class="weld" x="172" y="60" width="6" height="80"/>
  <path class="dim" d="M40 175 H90 M40 169 V181 M90 169 V181"/>
  <text x="44" y="195" class="lbl">l</text>
  <path class="dim" d="M30 25 H40 M30 19 V31 M40 19 V31"/>
  <text x="14" y="15" class="m">$setback</text>
  <line x1="98" y1="30" x2="98" y2="170" class="dash"/>
  <line x1="104" y1="30" x2="104" y2="170" class="dash"/>
  <line x1="150" y1="186" x2="175" y2="142" class="dim"/>
  <text x="120" y="200" class="m">$transverse</text>
  <text x="0" y="230" class="b">$plates</text>
  <text x="0" y="250" class="m">$plates_note</text>
 </g>
 <g transform="translate(520,20)">
  <rect class="flg" x="20" y="0" width="16" height="100"/>
  <rect class="flg" x="164" y="0" width="16" height="100"/>
  <rect class="web" x="36" y="0" width="128" height="100"/>
  <rect class="flg" x="16" y="104" width="20" height="100"/>
  <rect class="flg" x="164" y="104" width="20" height="100"/>
  <rect class="web" x="36" y="104" width="128" height="100"/>
  <path class="weld" d="M20 100 L36 100 L36 92 Z M180 100 L164 100 L164 92 Z"/>
  <line x1="16" y1="102" x2="184" y2="102" class="gap"/>
  <path class="dim" d="M8 92 V100 M2 92 H14 M2 100 H14"/>
  <text x="-8" y="88" class="lbl">E</text>
  <text x="44" y="60" class="m">$upper</text>
  <text x="44" y="160" class="m">$lower</text>
  <text x="0" y="230" class="b">$pjp</text>
  <text x="0" y="250" class="m">$pjp_note</text>
 </g>
</svg>""")

# the CalculiX model of a bolted splice: members, plates, bolts, supports and loads
MODEL = Template(f"""
<svg width="720" height="460" viewBox="0 0 620 400">{DEFS}
 <rect x="36" y="70" width="14" height="190" fill="url(#hatch)"/>
 <rect class="web" x="50" y="92" width="240" height="146"/>
 <rect class="web" x="300" y="92" width="240" height="146"/>
 <rect class="flg" x="50" y="80" width="240" height="12"/>
 <rect class="flg" x="300" y="80" width="240" height="12"/>
 <rect class="flg" x="50" y="238" width="240" height="12"/>
 <rect class="flg" x="300" y="238" width="240" height="12"/>
 <rect x="50" y="80" width="80" height="170" fill="#ffffff" opacity=".45"/>
 <rect x="460" y="80" width="80" height="170" fill="#ffffff" opacity=".45"/>
 <rect class="plate" x="180" y="68" width="230" height="12"/>
 <rect class="plate" x="180" y="250" width="230" height="12"/>
 <rect class="plate" x="235" y="125" width="120" height="80" opacity=".85"/>
 {''.join(_bolt_line(x, 62, 98) + _bolt_line(x, 232, 268) for x in (200, 230, 260, 330, 360, 390))}
 {_dots((255, 335), (140, 165, 190))}
 <line x1="540" y1="76" x2="540" y2="254" stroke="#1c2227" stroke-width="5"/>
 <path class="dash" d="M295 165 L540 86 M295 165 L540 165 M295 165 L540 244"/>
 <circle cx="295" cy="165" r="5" fill="#1c2227"/>
 <line x1="295" y1="172" x2="295" y2="222" class="lv" marker-end="url(#av)"/>
 <text x="282" y="236" class="b">V</text>
 <line x1="450" y1="165" x2="302" y2="165" class="lc" marker-end="url(#ac)"/>
 <text x="430" y="158" class="b c">P</text>
 <path d="M288 141 A 25 25 0 1 0 288 189" class="lv" marker-end="url(#av)"/>
 <text x="248" y="140" class="b">M</text>
 <text x="36" y="56" class="m">$fixed</text>
 <text x="60" y="275" class="m">$elastic</text><text x="468" y="275" class="m">$elastic</text>
 <text x="452" y="56" class="m">$rigid</text>
 <text x="230" y="296" class="m">$loads</text>
 <line x1="300" y1="285" x2="296" y2="176" class="dim"/>
 <g transform="translate(40 318)">
  <rect class="flg" x="0" y="34" width="120" height="12"/>
  <rect class="plate" x="0" y="10" width="120" height="12"/>
  <rect x="52" y="22" width="16" height="12" fill="#e8a33a" stroke="#1c2227"/>
  <circle cx="44" cy="40" r="2.5" fill="#c0392b"/><circle cx="60" cy="40" r="2.5" fill="#c0392b"/>
  <circle cx="76" cy="40" r="2.5" fill="#c0392b"/><circle cx="44" cy="16" r="2.5" fill="#1f6fb2"/>
  <circle cx="60" cy="16" r="2.5" fill="#1f6fb2"/><circle cx="76" cy="16" r="2.5" fill="#1f6fb2"/>
  <text x="130" y="24" class="m">$bolt</text>
  <text x="130" y="42" class="m">$patches</text>
 </g>
 <g transform="translate(430 326)">
  <path class="dim" d="M0 60 H150 M0 60 V0"/>
  <path d="M0 60 C 10 20, 40 8, 140 6" class="ls"/>
  <path class="dash" d="M140 6 V60"/>
  <text x="122" y="74" class="m">Δmax</text>
  <text x="-20" y="-10" class="m">$law</text>
 </g>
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
        "modelo": dict(fixed="extremo empotrado", elastic="elástico",
                       rigid="sección rígida",
                       loads="V, M, P en el centro del empalme",
                       bolt="perno: cubo de material de perno",
                       patches="nodos del agujero: cuerpos rígidos",
                       law="R = Rd (1 − e^(−10Δ))^0.55"),
        "soldaduras": dict(access="agujero de acceso", cjp="Viga CJP",
                           cjp_note="metal base de alas y alma", setback="libre",
                           transverse="transversal", plates="Cubreplaca soldada",
                           plates_note="filetes longitudinales l a cada lado",
                           upper="superior", lower="inferior", pjp="Columna PJP",
                           pjp_note="garganta E, extremos fresados"),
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
        "modelo": dict(fixed="fixed end", elastic="elastic", rigid="rigid section",
                       loads="V, M, P at the centre of the splice",
                       bolt="bolt: cube of bolt material",
                       patches="nodes of the hole: rigid bodies",
                       law="R = Rd (1 − e^(−10Δ))^0.55"),
        "soldaduras": dict(access="access hole", cjp="CJP beam",
                           cjp_note="base metal of flanges and web", setback="free",
                           transverse="transverse", plates="Welded plate",
                           plates_note="longitudinal welds l on each side",
                           upper="upper", lower="lower", pjp="PJP column",
                           pjp_note="throat E, finished ends"),
    },
}

FIGURES = {"viga_fuerzas": BEAM, "columna_fuerzas": COLUMN, "cotas": DIMENSIONS,
           "soldaduras": WELDS, "modelo": MODEL}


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
