# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the single-plate shear connection.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_shear_tab_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/corte_simple_*.png`` in Spanish and English.
The drawings are the program's own SVG sketches, written here; they are not taken from
AISC or any other source.
"""

from __future__ import annotations

import argparse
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
 .hole{fill:#ffffff;stroke:#1c2227;stroke-width:1.6}.weld{fill:#2e4a6b}
 .sup{fill:none;stroke:#1c2227;stroke-width:1.4}.dash{stroke:#5b6670;stroke-width:1;
 stroke-dasharray:4 3;fill:none}.dim{stroke:#5b6670;stroke-width:.9;fill:none}
 .lbl{font-size:13px;fill:#1c2227}.m{font-size:12px;fill:#5b6670}
 .b{font-size:15px;font-weight:600;fill:#1c2227}
 .t{fill:#c0392b}.c{fill:#1f6fb2}.s{fill:#1d8a5a}.f{fill:#8a5cc2}
 .lt{stroke:#c0392b;fill:none;stroke-width:2}.lc{stroke:#1f6fb2;fill:none;stroke-width:2}
 .ls{stroke:#1d8a5a;fill:none;stroke-width:2}.lv{stroke:#1c2227;fill:none;stroke-width:2}
 .lf{stroke:#8a5cc2;fill:none;stroke-width:2}.grid{stroke:#d5dade;stroke-width:1}
 .gap{stroke:#1f6fb2;stroke-width:4;opacity:.55}.bolt{stroke:#1c2227;stroke-width:3}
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
 <marker id="av" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7"
  orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#1c2227"/></marker>
 <marker id="ad" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6"
  orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#5b6670"/></marker>
 <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse"
  patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" class="sup"/></pattern>
</defs>
"""


def _bolts(x: float, ys, r: float = 4.5) -> str:
    return "".join(f'<circle class="hole" cx="{x}" cy="{y}" r="{r}"/>' for y in ys)


CONFIGURATIONS = Template(f"""
<svg width="660" height="230" viewBox="0 0 660 230">{DEFS}
<g>
 <rect class="flg" x="18" y="8" width="12" height="154"/>
 <rect class="web" x="52" y="42" width="146" height="86"/>
 <rect class="flg" x="52" y="35" width="146" height="7"/>
 <rect class="flg" x="52" y="128" width="146" height="7"/>
 <rect class="plate" x="30" y="50" width="50" height="70"/>
 <path class="weld" d="M30 50l5 0l-5 5z M30 120l5 0l-5 -5z"/>
 {_bolts(66, (60, 77, 94, 111))}
 <text x="10" y="190" class="b">$conv</text>
 <text x="10" y="210" class="m">$conv_note</text>
</g>
<g transform="translate(220 0)">
 <rect class="web" x="14" y="8" width="8" height="154"/>
 <line x1="72" y1="8" x2="72" y2="162" class="dash"/>
 <text x="76" y="20" class="m">$tips</text>
 <rect class="web" x="96" y="42" width="102" height="86"/>
 <rect class="flg" x="96" y="35" width="102" height="7"/>
 <rect class="flg" x="96" y="128" width="102" height="7"/>
 <rect class="plate" x="22" y="50" width="112" height="70"/>
 {_bolts(108, (60, 77, 94, 111))}{_bolts(122, (60, 77, 94, 111))}
 <text x="10" y="190" class="b">$ext</text>
 <text x="10" y="210" class="m">$ext_note</text>
</g>
<g transform="translate(440 0)">
 <rect class="flg" x="4" y="16" width="44" height="7"/>
 <rect class="web" x="23" y="23" width="6" height="128"/>
 <rect class="flg" x="4" y="151" width="44" height="7"/>
 <rect class="flg" x="96" y="16" width="102" height="7"/>
 <path class="web" d="M34 50 L96 50 L96 23 L198 23 L198 140 L34 140 Z"/>
 <rect class="flg" x="34" y="140" width="164" height="7"/>
 <rect class="plate" x="29" y="58" width="48" height="70"/>
 {_bolts(64, (68, 85, 102, 119))}
 <text x="110" y="42" class="m">$cope</text>
 <text x="10" y="190" class="b">$girder</text>
 <text x="10" y="210" class="m">$girder_note</text>
</g>
</svg>""")

DIMENSIONS = Template(f"""
<svg width="700" height="420" viewBox="0 0 700 420">{DEFS}
 <rect class="flg" x="60" y="30" width="20" height="370"/>
 <path class="web" d="M100 120 L190 120 L190 92 L680 92 L680 320 L100 320 Z"/>
 <rect class="flg" x="190" y="80" width="490" height="12"/>
 <rect class="flg" x="100" y="320" width="580" height="12"/>
 <line x1="60" y1="80" x2="190" y2="80" class="dash"/>
 <rect class="plate" x="80" y="140" width="80" height="160"/>
 <path class="weld" d="M80 140l8 0l-8 8z M80 300l8 0l-8 -8z"/>
 {_bolts(140, (160, 200, 240, 280), 6)}
 <!-- a, l_eh of the plate, setback and beam web edge distance -->
 <path class="dim" d="M80 340 V380 M140 286 V380 M160 300 V380 M100 332 V358"/>
 <path class="dim" d="M80 372 H160 M100 350 H140"/>
 <text x="104" y="368" class="lbl">a</text>
 <text x="142" y="396" class="lbl">l_eh</text>
 <text x="200" y="354" class="m">$beam_leh</text>
 <line x1="142" y1="350" x2="196" y2="350" class="dim"/>
 <path class="dim" d="M80 50 H100 M100 44 V120"/>
 <text x="58" y="22" class="lbl">$setback</text>
 <line x1="74" y1="26" x2="88" y2="48" class="dim"/>
 <!-- vertical: l_ev, s, first bolt -->
 <path class="dim" d="M172 140 V160 M166 140 H178 M166 160 H178"/>
 <text x="180" y="155" class="lbl">l_ev</text>
 <path class="dim" d="M172 200 V240 M166 200 H178 M166 240 H178"/>
 <text x="180" y="225" class="lbl">s</text>
 <path class="dim" d="M260 92 V160 M254 160 H266"/>
 <line x1="146" y1="160" x2="266" y2="160" class="dash"/>
 <text x="268" y="130" class="lbl">$top</text>
 <!-- cope -->
 <path class="dim" d="M100 68 H190 M100 62 V74 M190 62 V74"/>
 <text x="132" y="62" class="lbl">c</text>
 <path class="dim" d="M210 92 V120 M204 120 H216"/>
 <line x1="190" y1="120" x2="216" y2="120" class="dash"/>
 <text x="220" y="112" class="lbl">d_c</text>
 <text x="400" y="200" class="m">$beam</text>
 <text x="14" y="414" class="m">$support</text>
 <text x="380" y="380" class="m">$note1</text>
 <text x="380" y="398" class="m">$note2</text>
</svg>""")

FORCES = Template(f"""
<svg width="700" height="340" viewBox="0 0 520 330">{DEFS}
 <rect class="flg" x="50" y="20" width="22" height="290"/>
 <text x="20" y="14" class="m">$support</text>
 <rect class="web" x="130" y="95" width="370" height="150"/>
 <rect class="flg" x="130" y="82" width="370" height="13"/>
 <rect class="flg" x="130" y="245" width="370" height="13"/>
 <rect class="plate" x="72" y="108" width="110" height="124"/>
 <path class="weld" d="M72 108 l10 0 l-10 10z M72 232 l10 0 l-10 -10z"/>
 {_bolts(154, (122, 152, 182, 212), 8)}
 <path class="dim" d="M72 285 H154 M72 278 V292 M154 270 V292 M113 278 V292"/>
 <text x="94" y="302" class="lbl">a</text><text x="116" y="280" class="m">e = a/2</text>
 <line x1="154" y1="40" x2="154" y2="100" class="lv" marker-end="url(#av)"/>
 <text x="162" y="52" class="b">V</text>
 <line x1="168" y1="122" x2="190" y2="114" class="ls" marker-end="url(#as)"/>
 <line x1="168" y1="152" x2="186" y2="150" class="ls" marker-end="url(#as)"/>
 <line x1="140" y1="182" x2="120" y2="185" class="ls" marker-end="url(#as)"/>
 <line x1="140" y1="212" x2="118" y2="220" class="ls" marker-end="url(#as)"/>
 <text x="196" y="118" class="lbl s">$bolt_force</text>
 <path d="M60 140 a 26 26 0 0 0 0 60" class="lt" marker-end="url(#at)"/>
 <text x="8" y="176" class="lbl t">V·e</text>
 <path d="M430 70 a 60 60 0 0 1 50 40" class="lc" marker-end="url(#ac)"/>
 <text x="380" y="62" class="lbl c">$rotation</text>
 <line x1="72" y1="262" x2="130" y2="262" class="gap"/>
 <text x="190" y="275" class="m">$gap</text>
 <line x1="188" y1="271" x2="132" y2="263" class="dim"/>
</svg>""")

ROTATION = Template(f"""
<svg width="700" height="404" viewBox="0 0 520 300">{DEFS}
 <line x1="70" y1="250" x2="495" y2="250" class="sup"/>
 <line x1="70" y1="250" x2="70" y2="25" class="sup"/>
 <g class="grid"><line x1="70" y1="201" x2="495" y2="201"/><line x1="70" y1="152" x2="495"
  y2="152"/><line x1="70" y1="54" x2="495" y2="54"/></g>
 <g class="m"><text x="36" y="254">0</text><text x="26" y="205">0.01</text>
  <text x="26" y="156">0.02</text><text x="26" y="107">0.03</text><text x="26" y="58">0.04</text>
  <text x="96" y="268">12</text><text x="193" y="268">18</text><text x="290" y="268">24</text>
  <text x="387" y="268">30</text><text x="484" y="268">36</text></g>
 <text x="250" y="290" class="lbl">$x</text>
 <text x="8" y="18" class="lbl">$y</text>
 <line x1="70" y1="103" x2="495" y2="103" class="lc" stroke-dasharray="6 4"/>
 <text x="80" y="96" class="lbl c">$manual</text>
 <line x1="70" y1="194" x2="490" y2="48" class="lt"/>
 <text x="300" y="58" class="lbl t">f = Fy</text>
 <line x1="70" y1="216" x2="490" y2="129" class="ls"/>
 <text x="380" y="160" class="lbl s">f = 0.6 Fy</text>
 <circle cx="296" cy="115" r="4" fill="#c0392b"/>
 <text x="306" y="134" class="m">W16, L/d ≈ 24</text>
</svg>""")

DRIFT = Template(f"""
<svg width="700" height="404" viewBox="0 0 520 300">{DEFS}
 <rect x="40" y="262" width="440" height="10" fill="url(#hatch)" class="sup"/>
 <line x1="120" y1="262" x2="120" y2="70" class="dash"/>
 <line x1="380" y1="262" x2="380" y2="70" class="dash"/>
 <line x1="120" y1="262" x2="160" y2="70" stroke="#4f6f93" stroke-width="7"/>
 <line x1="380" y1="262" x2="420" y2="70" stroke="#4f6f93" stroke-width="7"/>
 <line x1="160" y1="80" x2="420" y2="80" stroke="#a9bccf" stroke-width="9"/>
 <circle cx="160" cy="80" r="7" class="hole"/><circle cx="420" cy="80" r="7" class="hole"/>
 <line x1="120" y1="45" x2="160" y2="45" class="lv" marker-end="url(#av)"/>
 <text x="126" y="38" class="b">Δ</text>
 <text x="58" y="170" class="lbl">h</text>
 <line x1="72" y1="80" x2="72" y2="262" class="dim"/>
 <text x="398" y="215" class="lbl c">$drift</text>
 <text x="185" y="112" class="lbl">$l1</text><text x="185" y="130" class="lbl">$l2</text>
 <text x="185" y="148" class="lbl">$l3</text><text x="185" y="166" class="lbl">$l4</text>
 <text x="185" y="194" class="m">$l5</text><text x="185" y="210" class="m">$l6</text>
</svg>""")

AXIAL = Template(f"""
<svg width="700" height="404" viewBox="0 0 520 300">{DEFS}
 <rect class="plate" x="30" y="40" width="200" height="200"/>
 <text x="36" y="34" class="m">$corner</text>
 <circle class="hole" cx="130" cy="140" r="14"/>
 <line x1="130" y1="140" x2="130" y2="228" class="lv" marker-end="url(#av)"/>
 <text x="104" y="222" class="b">V</text>
 <line x1="130" y1="140" x2="212" y2="140" class="ls" marker-end="url(#as)"/>
 <text x="196" y="132" class="b s">N</text>
 <line x1="130" y1="140" x2="196" y2="220" class="lt" marker-end="url(#at)"/>
 <text x="200" y="214" class="b t">R</text>
 <text x="138" y="196" class="lbl">θ</text>
 <text x="36" y="266" class="m">$tear1</text><text x="36" y="282" class="m">$tear2</text>
 <g transform="translate(270 0)">
  <rect class="flg" x="10" y="40" width="14" height="220"/>
  <rect class="plate" x="24" y="110" width="140" height="80"/>
  <circle class="hole" cx="140" cy="150" r="7"/>
  <path d="M24 150 C 70 150, 110 160, 164 172" class="lc" stroke-dasharray="5 4"/>
  <line x1="230" y1="150" x2="170" y2="150" class="lc" marker-end="url(#ac)"/>
  <text x="196" y="142" class="b c">P</text>
  <path class="dim" d="M24 215 H140"/><text x="70" y="232" class="lbl">a</text>
  <text x="10" y="30" class="m">$comp1</text>
  <text x="40" y="96" class="m">$comp2</text>
  <text x="34" y="262" class="m">$tens1</text><text x="34" y="278" class="m">$tens2</text>
 </g>
</svg>""")

SUPPORTS = Template(f"""
<svg width="700" height="288" viewBox="0 0 560 230">{DEFS}
 <rect class="flg" x="30" y="60" width="7" height="90"/>
 <rect class="flg" x="88" y="60" width="7" height="90"/>
 <rect class="web" x="37" y="102" width="51" height="5"/>
 <rect class="web" x="112" y="85" width="64" height="40" opacity=".55"/>
 <rect class="flg" x="112" y="102" width="64" height="5"/>
 <rect x="95" y="107" width="34" height="5" fill="#8a5cc2"/>
 <line x1="120" y1="96" x2="120" y2="118" class="bolt"/>
 <text x="20" y="20" class="b">$a</text>
 <text x="20" y="180" class="m">$a1</text><text x="20" y="196" class="m">$a2</text>
 <g transform="translate(190 0)">
  <rect class="flg" x="20" y="55" width="90" height="7"/>
  <rect class="flg" x="20" y="148" width="90" height="7"/>
  <rect class="web" x="62" y="62" width="5" height="86"/>
  <line x1="110" y1="45" x2="110" y2="165" class="dash"/>
  <rect class="web" x="88" y="85" width="82" height="40" opacity=".55"/>
  <rect class="flg" x="88" y="102" width="82" height="5"/>
  <rect x="67" y="107" width="85" height="5" fill="#8a5cc2"/>
  <line x1="128" y1="96" x2="128" y2="118" class="bolt"/>
  <line x1="142" y1="96" x2="142" y2="118" class="bolt"/>
  <text x="10" y="20" class="b">$b</text>
  <text x="10" y="180" class="m">$b1</text><text x="10" y="196" class="m">$b2</text>
  <text x="10" y="212" class="m">$b3</text>
 </g>
 <g transform="translate(380 0)">
  <rect class="flg" x="25" y="30" width="44" height="170" opacity=".9"/>
  <line x1="47" y1="30" x2="47" y2="200" class="dash"/>
  <rect class="web" x="88" y="85" width="82" height="40" opacity=".55"/>
  <rect class="flg" x="49" y="102" width="121" height="5"/>
  <rect x="52" y="107" width="44" height="5" fill="#8a5cc2"/>
  <line x1="82" y1="96" x2="82" y2="118" class="bolt"/>
  <text x="10" y="20" class="b">$c</text>
  <text x="80" y="180" class="m">$c1</text><text x="80" y="196" class="m">$c2</text>
  <text x="80" y="212" class="m">$c3</text>
 </g>
</svg>""")


REAL_SUPPORT = Template(f"""
<svg width="800" height="350" viewBox="0 0 800 350">{DEFS}
 <text x="14" y="22" class="b">$rigid</text>
 <g transform="translate(20 30)">
  <rect x="40" y="10" width="34" height="250" fill="url(#hatch)"/>
  <line x1="74" y1="10" x2="74" y2="260" class="sup"/>
  <polygon class="plate" points="80,55 88,56 82,205 74,205"/>
  <rect class="web" x="88" y="60" width="120" height="140" opacity=".55"/>
  <rect class="flg" x="92" y="40" width="116" height="7"/>
  <rect class="flg" x="92" y="213" width="116" height="7"/>
  <line x1="60" y1="80" x2="96" y2="80" class="bolt"/>
  <line x1="60" y1="130" x2="94" y2="130" class="bolt"/>
  <line x1="60" y1="180" x2="92" y2="180" class="bolt"/>
  <line x1="104" y1="80" x2="140" y2="80" class="lt" marker-end="url(#at)"/>
  <text x="144" y="84" class="lbl t">$tension</text>
  <line x1="100" y1="236" x2="76" y2="208" class="lc" marker-end="url(#ac)"/>
  <text x="88" y="250" class="lbl c">$contact</text>
  <text x="0" y="276" class="m">$r1</text>
  <text x="0" y="292" class="m">$r2</text>
 </g>
 <g transform="translate(270 30)">
  <text x="-6" y="-8" class="b">$real</text>
  <rect x="44" y="4" width="22" height="12" fill="url(#hatch)"/>
  <rect x="44" y="254" width="22" height="12" fill="url(#hatch)"/>
  <rect class="flg" x="52" y="16" width="14" height="238"/>
  <path d="M66 16 C66 60 80 70 80 82 C80 120 66 170 64 205 C63 230 66 240 66 254"
        class="dash" style="stroke:#c0392b;stroke-width:1.6"/>
  <polygon class="plate" points="80,58 88,59 82,207 74,207" opacity=".9"/>
  <rect class="web" x="88" y="60" width="110" height="140" opacity=".55"/>
  <rect class="flg" x="92" y="40" width="106" height="7"/>
  <rect class="flg" x="92" y="213" width="106" height="7"/>
  <line x1="50" y1="82" x2="96" y2="82" class="bolt"/>
  <line x1="50" y1="130" x2="94" y2="130" class="bolt"/>
  <line x1="50" y1="180" x2="92" y2="180" class="bolt"/>
  <line x1="104" y1="82" x2="128" y2="82" class="lt" marker-end="url(#at)"/>
  <text x="132" y="86" class="lbl t">$tension2</text>
  <text x="74" y="10" class="m">$fixed</text>
  <text x="74" y="276" class="m">$fixed</text>
  <text x="-6" y="296" class="m">$s1</text>
  <text x="-6" y="312" class="m">$s2</text>
 </g>
 <g transform="translate(540 30)">
  <text x="0" y="-8" class="b">$kinds</text>
  <rect class="flg" x="20" y="14" width="60" height="6"/>
  <rect class="web" x="47" y="20" width="6" height="40"/>
  <rect class="flg" x="20" y="60" width="60" height="6"/>
  <rect class="plate" x="40" y="66" width="20" height="5"/>
  <rect class="web" x="47" y="71" width="6" height="26" opacity=".55"/>
  <text x="96" y="40" class="m">$k1</text><text x="96" y="56" class="m">$k1b</text>
  <rect class="flg" x="20" y="116" width="6" height="56"/>
  <rect class="flg" x="74" y="116" width="6" height="56"/>
  <rect class="web" x="26" y="141" width="48" height="6"/>
  <rect class="plate" x="40" y="147" width="20" height="5"/>
  <rect class="web" x="47" y="152" width="6" height="24" opacity=".55"/>
  <text x="96" y="140" class="m">$k2</text><text x="96" y="156" class="m">$k2b</text>
  <rect class="flg" x="10" y="200" width="80" height="6"/>
  <rect class="web" x="10" y="206" width="80" height="34"/>
  <rect class="flg" x="10" y="240" width="80" height="6"/>
  <rect class="plate" x="40" y="214" width="20" height="18" opacity=".9"/>
  <text x="96" y="220" class="m">$k3</text><text x="96" y="236" class="m">$k3b</text>
  <text x="0" y="276" class="m">$k4</text><text x="0" y="292" class="m">$k5</text>
 </g>
</svg>""")


def _law_path() -> str:
    """Part 7 bolt law after the hole clearance, in the coordinates of the graph."""
    import math

    pts = ["M40 200", "L70 198"]
    for k in range(1, 41):
        d = 0.34 * k / 40
        f = (1 - math.exp(-10 * d)) ** 0.55
        pts.append(f"L{70 + 160 * k / 40:.1f} {198 - 148 * f:.1f}")
    pts.append("L262 52.6")
    return " ".join(pts)


MODEL = Template(f"""
<svg width="720" height="290" viewBox="0 0 720 290">{DEFS}
 <g>
  <rect x="20" y="20" width="14" height="200" fill="url(#hatch)" class="sup"/>
  <rect class="flg" x="40" y="52" width="320" height="7"/>
  <rect class="flg" x="40" y="171" width="320" height="7"/>
  <rect class="web" x="40" y="59" width="320" height="112" opacity=".7"/>
  <rect class="plate" x="34" y="72" width="52" height="88" opacity=".9"/>
  <path class="weld" d="M34 72l6 0l-6 6z M34 160l6 0l-6 -6z"/>
  {_bolts(64, (86, 106, 126, 146))}
  <line x1="360" y1="20" x2="360" y2="215" class="dash"/>
  <g class="lv">
   <line x1="100" y1="26" x2="100" y2="49" marker-end="url(#av)"/>
   <line x1="160" y1="26" x2="160" y2="49" marker-end="url(#av)"/>
   <line x1="220" y1="26" x2="220" y2="49" marker-end="url(#av)"/>
   <line x1="280" y1="26" x2="280" y2="49" marker-end="url(#av)"/>
   <line x1="340" y1="26" x2="340" y2="49" marker-end="url(#av)"/>
   <line x1="100" y1="26" x2="340" y2="26"/>
  </g>
  <text x="150" y="18" class="lbl">$load</text>
  <path d="M120 52l-5 -7h10z M250 52l-5 -7h10z" class="s"/>
  <text x="112" y="84" class="m">$brace</text>
  <line x1="64" y1="146" x2="112" y2="236" class="dim"/>
  <text x="112" y="250" class="lbl">$bolts</text>
  <text x="112" y="266" class="m">$bolts2</text>
  <text x="2" y="236" class="m">$weld1</text>
  <text x="2" y="252" class="m">$weld2</text>
  <text x="300" y="232" class="m">$mid1</text>
  <text x="300" y="248" class="m">$mid2</text>
 </g>
 <g transform="translate(410 10)">
  <line x1="40" y1="200" x2="275" y2="200" class="dim" marker-end="url(#ad)"/>
  <line x1="40" y1="200" x2="40" y2="25" class="dim" marker-end="url(#ad)"/>
  <line x1="40" y1="52.6" x2="262" y2="52.6" class="dash"/>
  <path d="{_law_path()}" class="ls"/>
  <line x1="230" y1="52" x2="230" y2="200" class="dash"/>
  <path class="gap" d="M40 205H70"/>
  <text x="44" y="222" class="lbl">g</text>
  <text x="200" y="222" class="lbl">$dmax</text>
  <text x="46" y="45" class="lbl">$rd</text>
  <text x="96" y="150" class="m">$law1</text>
  <text x="96" y="166" class="m">$law2</text>
  <text x="150" y="242" class="m">$x</text>
  <text x="0" y="16" class="m">$y</text>
  <text x="0" y="262" class="m">$gap1</text>
  <text x="0" y="278" class="m">$gap2</text>
 </g>
</svg>""")

TEXTS = {
    "es": {
        "configuraciones": dict(
            conv="Convencional", conv_note="una línea, cerca del apoyo",
            tips="punta de alas", ext="Extendida",
            ext_note="al alma de columna, 1 o 2 líneas", cope="destaje",
            girder="A viga principal", girder_note="viga apoyada destajada"),
        "cotas": dict(
            setback="separación", beam_leh="l_eh,viga = a − sep.",
            top="primer perno", beam="viga", support="apoyo (ala, alma o viga principal)",
            note1="c, d_c: destaje (opcional)",
            note2="l_eh,viga lleva 1/4 in de tolerancia de largo"),
        "fuerzas": dict(
            support="apoyo", bolt_force="fuerza de cada perno",
            rotation="giro θ ≈ 0.03 rad",
            gap="separación: el ala no debe tocar el apoyo al girar"),
        "giro": dict(x="L/d (luz / peralte de la viga)", y="giro θ (rad)",
                     manual="0.03 rad, giro supuesto por el Manual"),
        "deriva": dict(drift="deriva Δ/h", l1="la viga sigue horizontal",
                       l2="y la columna se inclina:", l3="la conexión gira Δ/h más",
                       l4="el giro por gravedad", l5="círculos = conexiones simples",
                       l6="de un pórtico de gravedad"),
        "axial": dict(corner="placa, perno de la esquina inferior",
                      tear1="el desgarre se mide hacia el borde",
                      tear2="en la dirección de R, no solo de V",
                      comp1="compresión: la placa es una ménsula",
                      comp2="pandeo con K = 1.2 y L = a",
                      tens1="la tracción además pide fluencia y",
                      tens2="ruptura de la placa y bloque de corte"),
        "apoyos": dict(a="a · ala de la columna", a1="eje fuerte de la columna",
                       a2="apoyo rígido y grueso", b="b · alma de la columna",
                       b1="la viga entra entre las alas;",
                       b2="pernos fuera de las alas = extendida",
                       b3="el alma se dobla bajo la placa", c="c · viga principal",
                       c1="alma delgada;", c2="destaje para salvar",
                       c3="el ala de la principal"),
        "modelo": dict(
            load="carga repartida: reacción = V", brace="ala superior arriostrada por el piso",
            bolts="cada perno: cubo a corte (x, z)", bolts2="entre la placa y el alma",
            weld1="placa empotrada", weld2="en el apoyo",
            mid1="centro del vano:", mid2="simetría",
            dmax="Δmax = 0.34 in", rd="R_d = φ·R_ult (LRFD) o R_ult/Ω (ASD)",
            law1="R = R_d (1 − e^(−10Δ))^0.55", law2="Manual AISC, Parte 7",
            x="deformación del perno", y="fuerza del perno",
            gap1="g: holgura horizontal del agujero (ranura corta o",
            gap2="estándar); en vertical el perno ya apoya"),
        "apoyo_real": dict(
            rigid="Apoyo rígido", tension="T grande", contact="contacto (palanca)",
            r1="el apoyo no se deforma: toda la", r2="palanca va a los pernos superiores",
            real="Apoyo real (por defecto)", tension2="T menor", fixed="extremo fijo",
            s1="un tramo del apoyo con sus extremos fijos:",
            s2="el ala o el alma se dobla y la palanca baja",
            kinds="Tramo modelado", k1="ala de columna:", k1b="±1 peralte de columna",
            k2="alma de columna:", k2b="entre las alas", k3="viga principal:",
            k3b="±1 peralte a cada lado", k4="acero elastoplástico del apoyo;",
            k5="sus extremos empotrados"),
    },
    "en": {
        "configuraciones": dict(
            conv="Conventional", conv_note="one line, close to the support",
            tips="flange tips", ext="Extended",
            ext_note="to a column web, 1 or 2 lines", cope="cope",
            girder="To a girder", girder_note="supported beam coped"),
        "cotas": dict(
            setback="setback", beam_leh="l_eh,beam = a − setback",
            top="first bolt", beam="beam", support="support (flange, web or girder)",
            note1="c, d_c: cope (optional)",
            note2="l_eh,beam takes 1/4 in. of length underrun"),
        "fuerzas": dict(
            support="support", bolt_force="force on each bolt",
            rotation="rotation θ ≈ 0.03 rad",
            gap="gap: the flange must not touch the support"),
        "giro": dict(x="L/d (span / beam depth)", y="rotation θ (rad)",
                     manual="0.03 rad, rotation assumed by the Manual"),
        "deriva": dict(drift="drift Δ/h", l1="the beam stays level",
                       l2="and the column leans:", l3="the connection rotates Δ/h",
                       l4="plus the gravity rotation", l5="circles = simple connections",
                       l6="of a gravity frame"),
        "axial": dict(corner="plate, bottom corner bolt",
                      tear1="tearout is measured to the edge",
                      tear2="along R, not only along V",
                      comp1="compression: the plate is a cantilever",
                      comp2="buckling with K = 1.2 and L = a",
                      tens1="tension also needs plate yielding,",
                      tens2="rupture and block shear"),
        "apoyos": dict(a="a · column flange", a1="column strong axis",
                       a2="stiff, thick support", b="b · column web",
                       b1="the beam enters between flanges;",
                       b2="bolts beyond the tips = extended",
                       b3="the web bends under the plate", c="c · girder",
                       c1="thin web;", c2="cope to clear", c3="the girder flange"),
        "modelo": dict(
            load="distributed load: reaction = V", brace="top flange braced by the floor",
            bolts="each bolt: cube in shear (x, z)", bolts2="between the plate and the web",
            weld1="plate fixed", weld2="at the support",
            mid1="midspan:", mid2="symmetry",
            dmax="Δmax = 0.34 in.", rd="R_d = φ·R_ult (LRFD) or R_ult/Ω (ASD)",
            law1="R = R_d (1 − e^(−10Δ))^0.55", law2="AISC Manual, Part 7",
            x="bolt deformation", y="bolt force",
            gap1="g: horizontal hole clearance (short slot or",
            gap2="standard); vertically the bolt already bears"),
        "apoyo_real": dict(
            rigid="Rigid support", tension="large T", contact="contact (prying)",
            r1="the support does not deform: all the", r2="prying goes to the top bolts",
            real="Real support (default)", tension2="smaller T", fixed="fixed end",
            s1="a segment of the support with fixed ends:",
            s2="the flange or web bends and prying drops",
            kinds="Modelled segment", k1="column flange:", k1b="±1 column depth",
            k2="column web:", k2b="between the flanges", k3="girder:",
            k3b="±1 depth each side", k4="elastic-plastic support steel;",
            k5="its ends fixed"),
    },
}

FIGURES = {
    "configuraciones": CONFIGURATIONS, "cotas": DIMENSIONS, "fuerzas": FORCES,
    "giro": ROTATION, "deriva": DRIFT, "axial": AXIAL, "apoyos": SUPPORTS, "modelo": MODEL,
    "apoyo_real": REAL_SUPPORT,
}


def main() -> None:
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", help="Chrome or Chromium executable")
    parser.add_argument("--only", nargs="*", help="render only these figures (no curve)")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        page = browser.new_page(device_scale_factor=1)
        for lang, texts in TEXTS.items():
            (OUT / lang).mkdir(parents=True, exist_ok=True)
            for name, template in FIGURES.items():
                if args.only and name not in args.only:
                    continue
                svg = template.substitute(texts[name])
                page.set_content(f"<!doctype html><meta charset=utf-8>{STYLE}"
                                 f"<div class=card>{svg}</div>")
                path = OUT / lang / f"corte_simple_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()
    if not args.only:
        curve_figures()


def curve_figures() -> None:
    """The moment-rotation curve of the help: a schematic curve (own drawing, not a
    result) with the events the program marks."""
    from openfemconex import i18n
    from openfemconex.shear_tab_fem import ShearTabCurve, curve_figure

    thetas = [0.0, 0.005, 0.01, 0.015, 0.02, 0.025, 0.03, 0.035, 0.04, 0.045, 0.05, 0.055,
              0.06, 0.07, 0.08]
    moments = [0, 3.4, 6.8, 10.2, 13.4, 16.5, 17.0, 17.4, 24.0, 28.5, 31.5, 33.6, 35.1,
               37.2, 38.6]
    defs = [0, 0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8, 1.4, 2.0, 2.6, 3.3, 4.0, 5.6, 7.4]
    curve = ShearTabCurve(
        points=[(t, m * 1e6) for t, m in zip(thetas, moments)],
        shears=[0, 44e3, 88e3, 132e3, 176e3] + [220e3] * 10,
        bolt_deformations=defs, flange_closing=[t * 220 for t in thetas], flange_gap=12.7,
        V=220e3, Vs=150e3, span=9144.0, EI=200e3 * 3.0e8, required=0.03, converged=True)
    for lang in TEXTS:
        i18n.set_language(lang)
        path = OUT / lang / "corte_simple_curva.png"
        curve_figure(curve, path)
        print(path)
    i18n.set_language("es")


if __name__ == "__main__":
    main()
