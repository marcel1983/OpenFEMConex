# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the braces at the base plate.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_brace_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/arriostres_*.png`` in Spanish and English.
The drawings are the program's own SVG sketches, written here; they are not taken from
AISC or any other source.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from string import Template

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"

STYLE = """
<style>
 body{margin:0;background:#ffffff;font-family:Inter,"Segoe UI",Arial,sans-serif}
 .card{display:inline-block;padding:10px;background:#f6f7f8;border:1px solid #d5dade;
       border-radius:8px}
 svg{display:block}
 .flg{fill:#4f6f93}.web{fill:#a9bccf}.plate{fill:#dfe6ee;stroke:#4f6f93;stroke-width:1.2}
 .gus{fill:#f3e3c3;stroke:#a6772c;stroke-width:1.4}.brace{fill:#cdd9e5;stroke:#4f6f93;
 stroke-width:1.2}.conc{fill:#eceae4;stroke:#8c8778;stroke-width:1}
 .weld{fill:#2e4a6b}.hole{fill:#ffffff;stroke:#1c2227;stroke-width:1.4}
 .axis{stroke:#5b6670;stroke-width:1;stroke-dasharray:8 3 2 3;fill:none}
 .dash{stroke:#5b6670;stroke-width:1;stroke-dasharray:4 3;fill:none}
 .dim{stroke:#5b6670;stroke-width:.9;fill:none}
 .lbl{font-size:13px;fill:#1c2227}.m{font-size:12px;fill:#5b6670}
 .b{font-size:15px;font-weight:600;fill:#1c2227}
 .t{fill:#c0392b}.c{fill:#1f6fb2}.s{fill:#1d8a5a}.f{fill:#8a5cc2}
 .lt{stroke:#c0392b;fill:none;stroke-width:2.2}.lc{stroke:#1f6fb2;fill:none;stroke-width:2.2}
 .ls{stroke:#1d8a5a;fill:none;stroke-width:2.2}.lf{stroke:#8a5cc2;fill:none;stroke-width:2}
 .wm{stroke:#8a5cc2;stroke-width:3;fill:none}
 .rein{fill:#e4d8f3;stroke:#8a5cc2;stroke-width:1.4}
</style>
"""

DEFS = """
<defs>
 <marker id="at" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7"
  orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#c0392b"/></marker>
 <marker id="ac" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7"
  orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#1f6fb2"/></marker>
 <marker id="as" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7"
  orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#1d8a5a"/></marker>
 <marker id="af" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7"
  orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#8a5cc2"/></marker>
 <marker id="ad" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6"
  orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#5b6670"/></marker>
</defs>
"""


def _brace(x0: float, y0: float, ang: float, s0: float, s1: float, half: float) -> str:
    """Brace drawn as a band along the axis from (x0, y0) (SVG y down), angle from the
    horizontal in degrees, between s0 and s1, half width ``half``."""
    c, s = math.cos(math.radians(ang)), -math.sin(math.radians(ang))
    nx, ny = -s, c

    def p(a, t):
        return f"{x0 + a * c + t * nx:.1f},{y0 + a * s + t * ny:.1f}"
    return (f'<polygon class="brace" points="{p(s0, half)} {p(s1, half)} {p(s1, -half)} '
            f'{p(s0, -half)}"/>')


def _gusset(base, x0, y0, ang, s0, s1, half) -> str:
    """Gusset outline: convex hull of ``base`` and the tongue that carries the brace
    from ``s0`` to ``s1`` along its axis, ``half`` to each side."""
    pts = list(base) + [_pt(x0, y0, ang, a, t) for a in (s0, s1) for t in (half, -half)]
    pts = sorted(set((round(x, 1), round(y, 1)) for x, y in pts))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for q in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0:
            lower.pop()
        lower.append(q)
    for q in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0:
            upper.pop()
        upper.append(q)
    hull = lower[:-1] + upper[:-1]
    return '<polygon class="gus" points="' + " ".join(f"{x},{y}" for x, y in hull) + '"/>'


def _pt(x0, y0, ang, a, t=0.0):
    c, s = math.cos(math.radians(ang)), -math.sin(math.radians(ang))
    return x0 + a * c + t * (-s), y0 + a * s + t * c


# ------------------------------------------------------------------ configurations
CONFIGURATIONS = Template(f"""
<svg width="700" height="316" viewBox="0 0 700 316">{DEFS}
<g transform="translate(20 10)">
 <text x="0" y="14" class="b">$plan</text>
 <rect class="plate" x="40" y="40" width="200" height="200"/>
 <rect class="flg" x="104" y="88" width="10" height="104"/>
 <rect class="flg" x="166" y="88" width="10" height="104"/>
 <rect class="web" x="114" y="136" width="52" height="8"/>
 <rect class="gus" x="176" y="137" width="62" height="6"/>
 <rect class="gus" x="42" y="137" width="62" height="6"/>
 <rect class="gus" x="137" y="144" width="6" height="94"/>
 <rect class="gus" x="137" y="42" width="6" height="94"/>
 <text x="246" y="145" class="lbl">+x</text><text x="10" y="145" class="lbl">−x</text>
 <text x="148" y="236" class="lbl">−y</text><text x="148" y="54" class="lbl">+y</text>
 <line x1="140" y1="140" x2="140" y2="140" class="dim"/>
 <text x="0" y="268" class="m">$plan_note1</text>
 <text x="0" y="284" class="m">$plan_note2</text>
</g>
<g transform="translate(300 10)">
 <text x="0" y="14" class="b">$elev_x</text>
 <rect class="conc" x="0" y="224" width="180" height="30"/>
 <rect class="plate" x="0" y="212" width="180" height="12"/>
 <rect class="flg" x="20" y="30" width="12" height="182"/>
 {_gusset([(32, 212), (120, 212), (32, 120)], 26, 212, 45, 110, 175, 22)}
 <path class="weld" d="M38 212h80v-4h-80z M32 126v84h4v-84z"/>
 {_brace(26, 212, 45, 125, 215, 13)}
 <line x1="26" y1="212" x2="{_pt(26, 212, 45, 215)[0]:.1f}" y2="{_pt(26, 212, 45, 215)[1]:.1f}"
  class="axis"/>
 <text x="40" y="276" class="m">$weld_both</text>
</g>
<g transform="translate(500 10)">
 <text x="0" y="14" class="b">$elev_y</text>
 <rect class="conc" x="0" y="224" width="180" height="30"/>
 <rect class="plate" x="0" y="212" width="180" height="12"/>
 <rect class="web" x="20" y="30" width="8" height="182"/>
 <rect class="flg" x="28" y="30" width="34" height="182" opacity=".35"/>
 {_gusset([(36, 212), (124, 212), (36, 120)], 24, 212, 45, 114, 178, 22)}
 <path class="weld" d="M42 212h80v-4h-80z"/>
 <line x1="28" y1="100" x2="36" y2="100" class="dim" marker-end="url(#ad)"
  marker-start="url(#ad)"/>
 <text x="30" y="94" class="m">$gap</text>
 {_brace(24, 212, 45, 128, 215, 13)}
 <text x="0" y="276" class="m">$plate_only1</text>
 <text x="0" y="292" class="m">$plate_only2</text>
</g>
</svg>
""")

# ------------------------------------------------------------------ uniform force method
FORCES = Template(f"""
<svg width="790" height="400" viewBox="0 0 790 400">{DEFS}
 <rect class="conc" x="20" y="330" width="460" height="40"/>
 <rect class="plate" x="20" y="316" width="460" height="14"/>
 <rect class="web" x="40" y="40" width="70" height="276" opacity=".45"/>
 <rect class="flg" x="110" y="40" width="14" height="276"/>
 <line x1="75" y1="30" x2="75" y2="380" class="axis"/>
 {_gusset([(124, 316), (330, 316), (124, 150)], 75, 316, 45, 215, 300, 34)}
 {_brace(75, 316, 45, 235, 360, 16)}
 <line x1="75" y1="316" x2="{_pt(75, 316, 45, 360)[0]:.1f}" y2="{_pt(75, 316, 45, 360)[1]:.1f}"
  class="axis"/>
 <circle cx="75" cy="316" r="4" fill="#1c2227"/>
 <text x="40" y="306" class="lbl">WP</text>
 <line x1="{_pt(75, 316, 45, 380)[0]:.1f}" y1="{_pt(75, 316, 45, 380)[1]:.1f}"
  x2="{_pt(75, 316, 45, 440)[0]:.1f}" y2="{_pt(75, 316, 45, 440)[1]:.1f}" class="lt"
  marker-end="url(#at)"/>
 <text x="{_pt(75, 316, 45, 440)[0] + 6:.1f}" y="{_pt(75, 316, 45, 440)[1] + 4:.1f}"
  class="lbl t">P</text>
 <path d="M75 250 A66 66 0 0 1 122 270" class="dim"/>
 <text x="86" y="244" class="m">θ</text>
 <!-- plate edge -->
 <line x1="227" y1="350" x2="290" y2="350" class="ls" marker-end="url(#as)"/>
 <text x="294" y="354" class="lbl s">H_b = α/r · P</text>
 <line x1="227" y1="395" x2="227" y2="350" class="lc" marker-end="url(#ac)"/>
 <text x="232" y="392" class="lbl c">V_b = e_b/r · P</text>
 <circle cx="227" cy="316" r="3.5" fill="#1d8a5a"/>
 <!-- column edge -->
 <line x1="140" y1="233" x2="140" y2="183" class="ls" marker-end="url(#as)"/>
 <text x="146" y="196" class="lbl s">V_c = β/r · P</text>
 <line x1="124" y1="233" x2="172" y2="233" class="lc" marker-end="url(#ac)"/>
 <text x="146" y="250" class="lbl c">H_c = e_c/r · P</text>
 <circle cx="124" cy="233" r="3.5" fill="#1d8a5a"/>
 <!-- dimensions -->
 <line x1="75" y1="20" x2="124" y2="20" class="dim" marker-start="url(#ad)" marker-end="url(#ad)"/>
 <text x="88" y="16" class="m">e_c</text>
 <line x1="124" y1="30" x2="227" y2="30" class="dim" marker-start="url(#ad)" marker-end="url(#ad)"/>
 <text x="170" y="26" class="m">ᾱ</text>
 <line x1="440" y1="316" x2="440" y2="233" class="dim" marker-start="url(#ad)"
  marker-end="url(#ad)"/>
 <line x1="124" y1="233" x2="440" y2="233" class="dash"/>
 <text x="446" y="278" class="m">β̅</text>
 <text x="500" y="40" class="b">$title</text>
 <text x="500" y="62" class="m">$l1</text>
 <text x="500" y="78" class="m">$l2</text>
 <text x="500" y="94" class="m">$l3</text>
 <text x="500" y="118" class="m">$l4</text>
 <text x="500" y="134" class="m">$l5</text>
 <text x="500" y="158" class="m">$l6</text>
 <text x="500" y="174" class="m">$l7</text>
</svg>
""")

# ------------------------------------------------------------------ Whitmore section
WHITMORE = Template(f"""
<svg width="680" height="360" viewBox="0 0 680 360">{DEFS}
<g>
 <text x="0" y="16" class="b">$hss</text>
 <rect class="plate" x="0" y="306" width="300" height="12"/>
 <rect class="flg" x="20" y="40" width="12" height="266"/>
 {_gusset([(32, 306), (220, 306), (32, 140)], -10, 306, 45, 240, 342, 34)}
 {_brace(-10, 306, 45, 250, 360, 22)}
 <line x1="{_pt(-10, 306, 45, 250, 22)[0]:.1f}" y1="{_pt(-10, 306, 45, 250, 22)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 330, 22)[0]:.1f}" y2="{_pt(-10, 306, 45, 330, 22)[1]:.1f}"
  stroke="#2e4a6b" stroke-width="3"/>
 <line x1="{_pt(-10, 306, 45, 250, -22)[0]:.1f}" y1="{_pt(-10, 306, 45, 250, -22)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 330, -22)[0]:.1f}" y2="{_pt(-10, 306, 45, 330, -22)[1]:.1f}"
  stroke="#2e4a6b" stroke-width="3"/>
 <line x1="{_pt(-10, 306, 45, 330, 22)[0]:.1f}" y1="{_pt(-10, 306, 45, 330, 22)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 250, 68)[0]:.1f}" y2="{_pt(-10, 306, 45, 250, 68)[1]:.1f}"
  class="dash"/>
 <line x1="{_pt(-10, 306, 45, 330, -22)[0]:.1f}" y1="{_pt(-10, 306, 45, 330, -22)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 250, -68)[0]:.1f}" y2="{_pt(-10, 306, 45, 250, -68)[1]:.1f}"
  class="dash"/>
 <line x1="{_pt(-10, 306, 45, 250, 68)[0]:.1f}" y1="{_pt(-10, 306, 45, 250, 68)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 250, -68)[0]:.1f}" y2="{_pt(-10, 306, 45, 250, -68)[1]:.1f}"
  class="wm"/>
 <text x="{_pt(-10, 306, 45, 250, 74)[0]:.1f}" y="{_pt(-10, 306, 45, 250, 74)[1]:.1f}"
  class="lbl f">l_w</text>
 <line x1="{_pt(-10, 306, 45, 250, 0)[0]:.1f}" y1="{_pt(-10, 306, 45, 250, 0)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 80, 0)[0]:.1f}" y2="{_pt(-10, 306, 45, 80, 0)[1]:.1f}" class="lf"/>
 <line x1="{_pt(-10, 306, 45, 250, 60)[0]:.1f}" y1="{_pt(-10, 306, 45, 250, 60)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 133, 60)[0]:.1f}" y2="{_pt(-10, 306, 45, 133, 60)[1]:.1f}"
  class="lf"/>
 <line x1="{_pt(-10, 306, 45, 250, -60)[0]:.1f}" y1="{_pt(-10, 306, 45, 250, -60)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 145, -60)[0]:.1f}" y2="{_pt(-10, 306, 45, 145, -60)[1]:.1f}"
  class="lf"/>
 <text x="98" y="236" class="lbl f">L1</text><text x="60" y="190" class="lbl f">L2</text>
 <text x="150" y="282" class="lbl f">L3</text>
 <text x="190" y="120" class="m">30°</text>
 <text x="0" y="338" class="m">$hss_note1</text>
 <text x="0" y="354" class="m">$hss_note2</text>
</g>
<g transform="translate(350 0)">
 <text x="0" y="16" class="b">$bolted</text>
 <rect class="plate" x="0" y="306" width="300" height="12"/>
 <rect class="flg" x="20" y="40" width="12" height="266"/>
 {_gusset([(32, 306), (220, 306), (32, 140)], -10, 306, 45, 230, 340, 30)}
 {_brace(-10, 306, 45, 236, 360, 14)}
 {"".join(f'<circle class="hole" cx="{_pt(-10, 306, 45, a)[0]:.1f}" '
          f'cy="{_pt(-10, 306, 45, a)[1]:.1f}" r="4.5"/>' for a in (250, 275, 300, 325))}
 <line x1="{_pt(-10, 306, 45, 325)[0]:.1f}" y1="{_pt(-10, 306, 45, 325)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 250, 43)[0]:.1f}" y2="{_pt(-10, 306, 45, 250, 43)[1]:.1f}"
  class="dash"/>
 <line x1="{_pt(-10, 306, 45, 325)[0]:.1f}" y1="{_pt(-10, 306, 45, 325)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 250, -43)[0]:.1f}" y2="{_pt(-10, 306, 45, 250, -43)[1]:.1f}"
  class="dash"/>
 <line x1="{_pt(-10, 306, 45, 250, 43)[0]:.1f}" y1="{_pt(-10, 306, 45, 250, 43)[1]:.1f}"
  x2="{_pt(-10, 306, 45, 250, -43)[0]:.1f}" y2="{_pt(-10, 306, 45, 250, -43)[1]:.1f}"
  class="wm"/>
 <text x="{_pt(-10, 306, 45, 250, 50)[0]:.1f}" y="{_pt(-10, 306, 45, 250, 50)[1]:.1f}"
  class="lbl f">l_w</text>
 <text x="0" y="338" class="m">$bolted_note1</text>
 <text x="0" y="354" class="m">$bolted_note2</text>
</g>
</svg>
""")

# ------------------------------------------------------------------ forces on the base plate
PLATE = Template(f"""
<svg width="700" height="310" viewBox="0 -14 700 324">{DEFS}
 <rect class="conc" x="20" y="232" width="320" height="40"/>
 <rect class="plate" x="40" y="212" width="280" height="20"/>
 <rect class="flg" x="150" y="20" width="12" height="192"/>
 <rect class="flg" x="198" y="20" width="12" height="192"/>
 <line x1="180" y1="10" x2="180" y2="290" class="axis"/>
 {_gusset([(210, 212), (290, 212), (210, 140)], 180, 212, 45, 118, 170, 22)}
 {_brace(180, 212, 45, 130, 225, 12)}
 <circle cx="180" cy="212" r="4" fill="#1c2227"/>
 <text x="140" y="206" class="lbl">WP</text>
 <line x1="{_pt(180, 212, 45, 240)[0]:.1f}" y1="{_pt(180, 212, 45, 240)[1]:.1f}"
  x2="{_pt(180, 212, 45, 280)[0]:.1f}" y2="{_pt(180, 212, 45, 280)[1]:.1f}" class="lt"
  marker-end="url(#at)"/>
 <text x="{_pt(180, 212, 45, 280)[0] + 6:.1f}" y="{_pt(180, 212, 45, 280)[1] + 4:.1f}"
  class="lbl t">P</text>
 <line x1="330" y1="212" x2="330" y2="232" class="dim" marker-start="url(#ad)"
  marker-end="url(#ad)"/>
 <text x="336" y="226" class="m">t_p − e_b</text>
 <line x1="180" y1="252" x2="250" y2="252" class="ls" marker-end="url(#as)"/>
 <text x="214" y="248" class="lbl s">ΔV</text>
 <line x1="180" y1="292" x2="180" y2="252" class="lc" marker-end="url(#ac)"/>
 <text x="186" y="290" class="lbl c">−ΔP</text>
 <path d="M120 262 A40 40 0 0 0 120 222" class="lf" marker-end="url(#af)"/>
 <text x="94" y="246" class="lbl f">ΔM</text>
 <text x="430" y="40" class="b">$title</text>
 <text x="430" y="66" class="lbl">ΔP = −P sin φ</text>
 <text x="430" y="88" class="lbl">ΔV = P cos φ</text>
 <text x="430" y="110" class="lbl">ΔM = ΔV (t_p − e_b)</text>
 <text x="430" y="140" class="m">$n1</text>
 <text x="430" y="156" class="m">$n2</text>
 <text x="430" y="172" class="m">$n3</text>
 <text x="430" y="196" class="m">$n4</text>
 <text x="430" y="212" class="m">$n5</text>
</svg>
""")

# ------------------------------------------------------------------ seismic design (AISC 341)
_S_R = (220 + 10) * math.cos(math.radians(45))  # restraint line: end of the plate weld
_S_T = _S_R + 34  # brace end, 2t beyond
SEISMIC = Template(f"""
<svg width="760" height="370" viewBox="0 0 760 370">{DEFS}
<g>
 <text x="0" y="16" class="b">$clear</text>
 <rect class="plate" x="0" y="306" width="300" height="12"/>
 <rect class="flg" x="20" y="40" width="12" height="266"/>
 {_gusset([(32, 306), (220, 306), (32, 140)], -10, 306, 45, _S_T + 20, _S_T + 110, 34)}
 <path class="weld" d="M38 306h182v-4h-182z M32 146v158h4v-158z"/>
 {_brace(-10, 306, 45, _S_T, 360, 22)}
 <line x1="{_pt(-10, 306, 45, _S_R, 175)[0]:.1f}" y1="{_pt(-10, 306, 45, _S_R, 175)[1]:.1f}"
  x2="{_pt(-10, 306, 45, _S_R, -70)[0]:.1f}" y2="{_pt(-10, 306, 45, _S_R, -70)[1]:.1f}"
  class="lf"/>
 <line x1="{_pt(-10, 306, 45, _S_T, 24)[0]:.1f}" y1="{_pt(-10, 306, 45, _S_T, 24)[1]:.1f}"
  x2="{_pt(-10, 306, 45, _S_T, 52)[0]:.1f}" y2="{_pt(-10, 306, 45, _S_T, 52)[1]:.1f}"
  class="dash"/>
 <line x1="{_pt(-10, 306, 45, _S_R, 46)[0]:.1f}" y1="{_pt(-10, 306, 45, _S_R, 46)[1]:.1f}"
  x2="{_pt(-10, 306, 45, _S_T, 46)[0]:.1f}" y2="{_pt(-10, 306, 45, _S_T, 46)[1]:.1f}"
  class="dim" marker-start="url(#ad)" marker-end="url(#ad)"/>
 <text x="{_pt(-10, 306, 45, _S_R + 10, 62)[0]:.1f}"
  y="{_pt(-10, 306, 45, _S_R + 10, 62)[1]:.1f}" class="lbl">≥ 2t</text>
 <text x="{_pt(-10, 306, 45, _S_R, 120)[0] + 8:.1f}"
  y="{_pt(-10, 306, 45, _S_R, 120)[1]:.1f}" class="lbl f">$line</text>
 <circle cx="220" cy="306" r="4" fill="#8a5cc2"/>
 <line x1="-10" y1="306" x2="{_pt(-10, 306, 45, 360)[0]:.1f}"
  y2="{_pt(-10, 306, 45, 360)[1]:.1f}" class="axis"/>
 <text x="0" y="344" class="m">$clear_note1</text>
 <text x="0" y="360" class="m">$clear_note2</text>
</g>
<g transform="translate(360 0)">
 <text x="0" y="16" class="b">$cap</text>
 <rect class="conc" x="20" y="250" width="360" height="30"/>
 <rect class="plate" x="70" y="238" width="260" height="12"/>
 <rect class="flg" x="186" y="40" width="10" height="198"/>
 <rect class="flg" x="204" y="40" width="10" height="198"/>
 {_gusset([(214, 238), (290, 238), (214, 170)], 200, 238, 45, 95, 140, 18)}
 {_gusset([(186, 238), (110, 238), (186, 170)], 200, 238, 135, 95, 140, 18)}
 {_brace(200, 238, 45, 100, 200, 9)}
 {_brace(200, 238, 135, 100, 200, 9)}
 <line x1="{_pt(200, 238, 45, 210)[0]:.1f}" y1="{_pt(200, 238, 45, 210)[1]:.1f}"
  x2="{_pt(200, 238, 45, 250)[0]:.1f}" y2="{_pt(200, 238, 45, 250)[1]:.1f}" class="lt"
  marker-end="url(#at)"/>
 <text x="{_pt(200, 238, 45, 205)[0] - 110:.1f}" y="{_pt(200, 238, 45, 250)[1] - 8:.1f}"
  class="lbl t">T = R_y F_y A_g / α_s</text>
 <line x1="{_pt(200, 238, 135, 250)[0]:.1f}" y1="{_pt(200, 238, 135, 250)[1]:.1f}"
  x2="{_pt(200, 238, 135, 210)[0]:.1f}" y2="{_pt(200, 238, 135, 210)[1]:.1f}" class="lc"
  marker-end="url(#ac)"/>
 <text x="0" y="{_pt(200, 238, 45, 250)[1] - 8:.1f}" class="lbl c">C / α_s</text>
 <text x="0" y="300" class="m">$cap_a</text>
 <text x="0" y="316" class="m">$cap_b</text>
 <text x="0" y="340" class="m">$cap_c</text>
 <text x="0" y="356" class="m">$cap_d</text>
</g>
</svg>
""")

REINFORCEMENT = Template(f"""
<svg width="1160" height="300" viewBox="0 0 1160 300">{DEFS}
<g>
 <text x="0" y="16" class="b">$hss</text>
 <rect class="brace" x="60" y="60" width="140" height="140"/>
 <rect fill="#f6f7f8" x="70" y="70" width="120" height="120"/>
 <rect class="gus" x="124" y="30" width="12" height="200"/>
 <rect class="rein" x="200" y="95" width="14" height="70"/>
 <rect class="rein" x="46" y="95" width="14" height="70"/>
 <path class="weld" d="M200 95 L200 87 L208 95Z M200 165 L200 173 L208 165Z"/>
 <path class="weld" d="M60 95 L60 87 L52 95Z M60 165 L60 173 L52 165Z"/>
 <line x1="130" y1="22" x2="130" y2="240" class="axis"/>
 <line x1="130" y1="250" x2="207" y2="250" class="dim" marker-start="url(#ad)"
  marker-end="url(#ad)"/>
 <text x="150" y="268" class="lbl">d_r</text>
 <text x="218" y="132" class="lbl f">$plate</text>
 <text x="140" y="44" class="m">$gusset</text>
 <text x="0" y="290" class="m">$hss_note</text>
</g>
<g transform="translate(270 0)">
 <text x="0" y="16" class="b">$pipe</text>
 <circle class="brace" cx="130" cy="130" r="70"/>
 <circle fill="#f6f7f8" cx="130" cy="130" r="60"/>
 <rect class="gus" x="124" y="30" width="12" height="200"/>
 <rect class="rein" x="200" y="116" width="28" height="28"/>
 <rect class="rein" x="32" y="116" width="28" height="28"/>
 <path class="weld" d="M200 116 L197 106 L210 116Z M200 144 L197 154 L210 144Z"/>
 <path class="weld" d="M60 116 L63 106 L50 116Z M60 144 L63 154 L50 144Z"/>
 <line x1="130" y1="22" x2="130" y2="240" class="axis"/>
 <line x1="130" y1="250" x2="214" y2="250" class="dim" marker-start="url(#ad)"
  marker-end="url(#ad)"/>
 <text x="154" y="268" class="lbl">d_r</text>
 <text x="206" y="98" class="lbl f">$bar</text>
 <text x="140" y="44" class="m">$gusset</text>
 <text x="0" y="290" class="m">$pipe_note</text>
</g>
<g transform="translate(550 0)">
 <text x="0" y="16" class="b">$angles</text>
 <rect class="gus" x="124" y="30" width="12" height="200"/>
 <path class="brace" d="M112 60 H124 V200 H54 V188 H112Z"/>
 <path class="brace" d="M148 60 H136 V200 H206 V188 H148Z"/>
 <rect class="rein" x="64" y="200" width="50" height="12"/>
 <rect class="rein" x="146" y="200" width="50" height="12"/>
 <path class="weld" d="M64 200 L56 200 L64 208Z M114 200 L122 200 L114 208Z"/>
 <path class="weld" d="M196 200 L204 200 L196 208Z M146 200 L138 200 L146 208Z"/>
 <rect class="hole" x="98" y="104" width="64" height="12"/>
 <line x1="124" y1="240" x2="89" y2="240" class="dim" marker-start="url(#ad)"
  marker-end="url(#ad)"/>
 <text x="92" y="258" class="lbl">d_r</text>
 <text x="150" y="232" class="lbl f">$plate</text>
 <text x="140" y="44" class="m">$gusset</text>
 <text x="0" y="290" class="m">$angles_note</text>
</g>
<g transform="translate(820 0)">
 <text x="0" y="16" class="b">$elev</text>
 <path class="gus" d="M0 60 L170 115 L170 145 L0 220Z"/>
 <rect class="brace" x="60" y="100" width="270" height="60"/>
 <rect class="gus" x="60" y="124" width="110" height="12"/>
 <rect class="rein" x="95" y="112" width="160" height="36"/>
 <line x1="95" y1="112" x2="255" y2="112" class="wm"/>
 <line x1="95" y1="148" x2="255" y2="148" class="wm"/>
 <line x1="175" y1="86" x2="175" y2="200" class="dash"/>
 <line x1="150" y1="60" x2="150" y2="200" class="dash"/>
 <text x="156" y="72" class="m">$reduced</text>
 <line x1="95" y1="186" x2="150" y2="186" class="dim" marker-start="url(#ad)"
  marker-end="url(#ad)"/>
 <line x1="175" y1="186" x2="255" y2="186" class="dim" marker-start="url(#ad)"
  marker-end="url(#ad)"/>
 <text x="98" y="204" class="lbl">$before</text>
 <text x="184" y="204" class="lbl">$beyond</text>
 <text x="0" y="250" class="m">$dev1</text>
 <text x="0" y="266" class="m">$dev2</text>
 <text x="0" y="290" class="m">$ae</text>
</g>
</svg>
""")

TEXTS = {
    "es": {
        "configuraciones": dict(
            plan="Planta: una cartela por cara", plan_note1="±x: en el plano del alma, soldada",
            plan_note2="al ala; ±y: junto al alma, solo a la placa", elev_x="Cara ±x",
            elev_y="Cara ±y", weld_both="soldada a la placa y al ala", gap="holgura",
            plate_only1="soldada solo a la placa base", plate_only2="(sin unión al alma)"),
        "fuerzas": dict(
            title="Fuerzas uniformes", l1="α y β ideales: α − β tan θ", l2="= e_b tan θ − e_c",
            l3="r = √((α+e_c)² + (β+e_b)²)", l4="Si ᾱ ≠ α o β̅ ≠ β, quedan",
            l5="pares en los bordes (13-22, 13-24)", l6="θ: ángulo del arriostre",
            l7="con la vertical"),
        "whitmore": dict(
            hss="HSS ranurado y soldado", hss_note1="l_w = H + 2 l tan 30°, desde el inicio",
            hss_note2="de las soldaduras hasta la punta del HSS", bolted="Ángulos empernados",
            bolted_note1="l_w = g + 2 (n − 1) s tan 30°, en el perno",
            bolted_note2="más cercano al punto de trabajo"),
        "placa": dict(
            title="Fuerzas en la placa base", n1="La fuerza del arriostre actúa en el",
            n2="punto de trabajo y se suma a las fuerzas", n3="de la columna en cada combinación.",
            n4="φ: ángulo con la horizontal; e_b: punto", n5="de trabajo bajo la cara superior"),
        "sismico": dict(
            clear="SCBF: zona libre lineal 2t", line="línea de restricción",
            clear_note1="Perpendicular al arriostre por el extremo de la",
            clear_note2="soldadura más alejado; t: espesor de la cartela",
            cap="Fuerzas de capacidad", cap_a="(a) C = C_exp = min(R_y F_y A_g, F_ne A_g/0.877)",
            cap_b="(b) C = 0.3 C_exp (poscrítica)",
            cap_c="OCBF: fuerza con Ω0, limitada a R_y F_y A_g/α_s",
            cap_d="y a min(R_y F_y A_g, F_ne A_g)/α_s; α_s = 1.0 LRFD, 1.5 ASD"),
        "refuerzo": dict(
            hss="HSS rectangular ranurado", plate="placa", gusset="cartela",
            hss_note="Placas en las paredes paralelas a la cartela",
            pipe="HSS redondo ranurado", bar="barra",
            pipe_note="Barras a 90° de la ranura",
            angles="Ángulo doble empernado",
            angles_note="Placas en la cara exterior del ala saliente",
            elev="Elevación a lo largo del arriostre", reduced="sección reducida",
            before="l_antes", beyond="l_después",
            dev1="Filetes a cada lado de la sección reducida para",
            dev2="R_y F_y t_r b_r/α_s de cada placa (SCBF)",
            ae="A_e = U_r (A_n + A_r) ≥ A_g; U_r = 1 − x̄_r/l"),
    },
    "en": {
        "configuraciones": dict(
            plan="Plan: one gusset per face", plan_note1="±x: in the web plane, welded to",
            plan_note2="the flange; ±y: beside the web, plate only", elev_x="Face ±x",
            elev_y="Face ±y", weld_both="welded to the plate and the flange", gap="gap",
            plate_only1="welded to the base plate only", plate_only2="(no weld to the web)"),
        "fuerzas": dict(
            title="Uniform forces", l1="ideal α and β: α − β tan θ", l2="= e_b tan θ − e_c",
            l3="r = √((α+e_c)² + (β+e_b)²)", l4="If ᾱ ≠ α or β̅ ≠ β, couples",
            l5="remain on the edges (13-22, 13-24)", l6="θ: angle of the brace",
            l7="from the vertical"),
        "whitmore": dict(
            hss="Slotted and welded HSS", hss_note1="l_w = H + 2 l tan 30°, from the start",
            hss_note2="of the welds to the tip of the HSS", bolted="Bolted angles",
            bolted_note1="l_w = g + 2 (n − 1) s tan 30°, at the bolt",
            bolted_note2="nearest the work point"),
        "placa": dict(
            title="Forces on the base plate", n1="The brace force acts at the work",
            n2="point and is added to the column forces", n3="in each combination.",
            n4="φ: angle from the horizontal; e_b: work", n5="point below the top face"),
        "sismico": dict(
            clear="SCBF: 2t linear clearance", line="restraint line",
            clear_note1="Perpendicular to the brace through the farthest",
            clear_note2="end of the welds; t: gusset thickness",
            cap="Capacity forces", cap_a="(a) C = C_exp = min(R_y F_y A_g, F_ne A_g/0.877)",
            cap_b="(b) C = 0.3 C_exp (post-buckling)",
            cap_c="OCBF: force with Ω0, capped at R_y F_y A_g/α_s",
            cap_d="and min(R_y F_y A_g, F_ne A_g)/α_s; α_s = 1.0 LRFD, 1.5 ASD"),
        "refuerzo": dict(
            hss="Slotted rectangular HSS", plate="plate", gusset="gusset",
            hss_note="Plates on the walls parallel to the gusset",
            pipe="Slotted round HSS", bar="bar",
            pipe_note="Bars 90° from the slot",
            angles="Bolted double angle",
            angles_note="Plates on the outer face of the outstanding leg",
            elev="Elevation along the brace", reduced="reduced section",
            before="l_before", beyond="l_beyond",
            dev1="Fillets on each side of the reduced section for",
            dev2="R_y F_y t_r b_r/α_s of each plate (SCBF)",
            ae="A_e = U_r (A_n + A_r) ≥ A_g; U_r = 1 − x̄_r/l"),
    },
}

FIGURES = {"configuraciones": CONFIGURATIONS, "fuerzas": FORCES, "whitmore": WHITMORE,
           "placa": PLATE, "sismico": SEISMIC, "refuerzo": REINFORCEMENT}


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
                path = OUT / lang / f"arriostres_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
