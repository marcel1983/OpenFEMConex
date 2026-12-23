# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the braces at a beam-column joint.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_bracing_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/ar_*.png`` in Spanish and English. The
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

CX, TOP, D, TF = 46.0, 150.0, 50.0, 6.0
"""Column face x, beam top, beam depth and flange thickness of the sketches (px)."""
GUSSET = '<path d="{d}" style="fill:#e9c79b;stroke:#a8691f;stroke-width:1.2"/>'


def _column(web: bool = False) -> str:
    """Column in elevation: seen on its web (joint at the flange) or on its flange tips."""
    h = 2 * TOP + D
    if web:
        return (f'<rect class="web" x="{CX - 6}" y="10" width="6" height="{h - 20}"/>'
                f'<rect x="{CX}" y="10" width="34" height="{h - 20}" '
                f'style="fill:none;stroke:#4f6f93;stroke-dasharray:4 3"/>')
    return (f'<rect class="web" x="{CX - 36}" y="10" width="36" height="{h - 20}"/>'
            f'<rect class="flg" x="{CX - 42}" y="10" width="6" height="{h - 20}"/>'
            f'<rect class="flg" x="{CX - 6}" y="10" width="6" height="{h - 20}"/>')


def _beam(gap: float, length: float = 150.0) -> str:
    x, w = CX + gap, length - gap
    return (f'<rect class="web" x="{x}" y="{TOP}" width="{w}" height="{D}"/>'
            f'<rect class="flg" x="{x}" y="{TOP}" width="{w}" height="{TF}"/>'
            f'<rect class="flg" x="{x}" y="{TOP + D - TF}" width="{w}" height="{TF}"/>')


def _brace(gap: float) -> str:
    """Upper gusset with the end of its brace."""
    x, y = CX + gap, TOP
    d = (f"M{x + 8} {y}H{x + 92}L{x + 104} {y - 62}L{x + 66} {y - 100}H{x}V{y - 8}z")
    return (GUSSET.format(d=d)
            + f'<g transform="translate({x + 47},{y - 47}) rotate(-45)">'
              '<rect x="0" y="-11" width="82" height="22" '
              'style="fill:#b9cba3;stroke:#5f7a3f;stroke-width:1.2"/>'
              '<path class="weld" d="M0 -14h42v3h-42z M0 11h42v3h-42z"/></g>'
            + f'<path class="weld" d="M{x + 8} {y}h84v-3h-84z"/>')


def _plates(y0: float, n: int) -> str:
    h = 14 * n + 4
    return (f'<rect class="plate" x="{CX}" y="{y0}" width="24" height="{h}"/>'
            f'<path class="weld" d="M{CX} {y0}h3v{h}h-3z"/>'
            + "".join(f'<circle class="hole" cx="{CX + 16}" cy="{y0 + 9 + 14 * i}" r="3"/>'
                      for i in range(n)))


def _angles(y0: float, n: int) -> str:
    h = 14 * n + 4
    return (f'<rect class="plate" x="{CX}" y="{y0}" width="24" height="{h}"/>'
            f'<line class="sup" x1="{CX + 4}" y1="{y0}" x2="{CX + 4}" y2="{y0 + h}"/>'
            + "".join(f'<circle class="hole" cx="{CX + 16}" cy="{y0 + 9 + 14 * i}" r="3"/>'
                      f'<line class="bolt" x1="{CX - 9}" y1="{y0 + 9 + 14 * i}" '
                      f'x2="{CX + 7}" y2="{y0 + 9 + 14 * i}"/>' for i in range(n)))


def _cell(i: int, title: str, body: str) -> str:
    return (f'<g transform="translate({8 + i * 212},-10)">{body}'
            f'<text x="6" y="{TOP + D + 78}" class="b">{title}</text>'
            f'<text x="6" y="{TOP + D + 96}" class="m">{title}n</text></g>')


def _configurations() -> str:
    clip = ('<clipPath id="cut"><rect x="-10" y="10" width="230" height="250"/></clipPath>')
    beam_plate, beam_angles = _plates(TOP + 9, 2), _angles(TOP + 9, 2)
    cjp = "".join(f'<path class="weld" d="M{CX} {y}l8 0l-8 {TF}z"/>'
                  for y in (TOP, TOP + D - TF))
    cells = [
        _column() + _beam(6) + _brace(6) + _plates(TOP - 84, 4) + beam_plate,
        _column() + _beam(6) + _brace(6) + _angles(TOP - 84, 4) + beam_angles,
        _column() + _beam(0) + cjp + _brace(0)
        + f'<path class="weld" d="M{CX} {TOP - 100}h3v92h-3z"/>' + beam_plate,
        _column(web=True) + _beam(6) + _brace(6) + _angles(TOP - 84, 4) + beam_angles,
    ]
    body = "".join(_cell(i, f"$c{i}", f'<g clip-path="url(#cut)">{c}</g>')
                   for i, c in enumerate(cells))
    body = body.replace("$c0n", "$n0").replace("$c1n", "$n1").replace(
        "$c2n", "$n2").replace("$c3n", "$n3")
    return (f'<svg width="860" height="326" viewBox="0 0 860 326">{DEFS}{clip}{body}'
            f'<text x="14" y="314" class="m">$legend</text></svg>')


def _arrow(x1, y1, x2, y2, kind: str) -> str:
    return (f'<line class="l{kind}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'marker-end="url(#a{kind})"/>')


def _forces() -> str:
    # joint: work point at the crossing of the member axes, brace at 45 degrees
    face, top, ec, eb = 110.0, 250.0, 55.0, 38.0
    wx, wy = face - ec, top + eb
    alpha, beta = 92.0, 92.0 + ec - eb  # Eq. 13-1 with the brace at 45 degrees
    ax, by = face + alpha, top - beta
    left = (
        f'<rect class="web" x="{wx - ec}" y="40" width="{2 * ec}" height="300" '
        'style="fill:#a9bccf;opacity:.45"/>'
        f'<rect class="flg" x="{face - 8}" y="40" width="8" height="300"/>'
        f'<rect class="web" x="{face + 5}" y="{top}" width="245" height="{2 * eb}" '
        'style="fill:#a9bccf;opacity:.45"/>'
        f'<rect class="flg" x="{face + 5}" y="{top}" width="245" height="7"/>'
        + GUSSET.format(d=f"M{face + 14} {top}H{face + 190}L{face + 196} {top - 126}"
                          f"L{face + 118} {top - 205}H{face + 4}V{top - 10}z")
        + f'<line class="dash" x1="{wx}" y1="40" x2="{wx}" y2="340"/>'
          f'<line class="dash" x1="{wx}" y1="{wy}" x2="{face + 250}" y2="{wy}"/>'
          f'<line class="dash" x1="{wx}" y1="{wy}" x2="{wx + 262}" y2="{wy - 262}"/>'
          f'<circle cx="{wx}" cy="{wy}" r="4"/>'
        + _arrow(wx + 195, wy - 195, wx + 262, wy - 262, "t")
        + f'<text x="{wx + 252}" y="{wy - 270}" class="lbl t">P</text>'
          f'<path class="dash" d="M{wx} {wy - 60}A60 60 0 0 1 {wx + 42} {wy - 42}"/>'
          f'<text x="{wx + 14}" y="{wy - 66}" class="lbl">θ</text>'
        # forces of the gusset on the beam and on the column
        + _arrow(ax, top + 4, ax + 48, top + 4, "s")
        + f'<text x="{ax + 52}" y="{top + 20}" class="lbl s">H_b</text>'
        + _arrow(ax, top, ax, top - 42, "t")
        + f'<text x="{ax + 6}" y="{top - 30}" class="lbl t">V_b</text>'
        + _arrow(face - 2, by, face - 2, by - 48, "s")
        + f'<text x="{face - 30}" y="{by - 36}" class="lbl s">V_c</text>'
        + _arrow(face, by, face + 42, by, "t")
        + f'<text x="{face + 46}" y="{by + 5}" class="lbl t">H_c</text>'
          f'<circle cx="{ax}" cy="{top}" r="3.5"/><circle cx="{face}" cy="{by}" r="3.5"/>'
        # dimensions
          f'<line class="dim" x1="{face}" y1="{top + 90}" x2="{ax}" y2="{top + 90}" '
          'marker-start="url(#ad)" marker-end="url(#ad)"/>'
          f'<text x="{face + alpha / 2 - 4}" y="{top + 106}" class="lbl">α</text>'
          f'<line class="dim" x1="{wx}" y1="{top + 90}" x2="{face}" y2="{top + 90}" '
          'marker-start="url(#ad)" marker-end="url(#ad)"/>'
          f'<text x="{wx + ec / 2 - 6}" y="{top + 106}" class="lbl">e_c</text>'
          f'<line class="dim" x1="{face + 232}" y1="{top}" x2="{face + 232}" y2="{by}" '
          'marker-start="url(#ad)" marker-end="url(#ad)"/>'
          f'<text x="{face + 238}" y="{top - beta / 2}" class="lbl">β</text>'
          f'<line class="dim" x1="{face + 232}" y1="{top}" x2="{face + 232}" y2="{wy}" '
          'marker-start="url(#ad)" marker-end="url(#ad)"/>'
          f'<text x="{face + 238}" y="{top + eb / 2 + 4}" class="lbl">e_b</text>')
    lines = "".join(f'<text x="410" y="{58 + i * 24}" class="{"b" if i == 0 else "lbl"}">'
                    f'$n{i}</text>' for i in range(10))
    return (f'<svg width="860" height="396" viewBox="0 0 860 396">{DEFS}{left}{lines}'
            f'<text x="14" y="384" class="m">$legend</text></svg>')


def _hinge(ellipse: bool) -> str:
    """Gusset with the free zone in which it bends when the brace buckles out of plane."""
    x, y, a = 60.0, 300.0, 210.0  # corner of the joint and length of the held edges
    cx, cy = x + a, y - a  # free corner of the rectangle of the held edges
    c = 2 ** -0.5
    gap = 40.0 if ellipse else 16.0
    # distance from the free corner to the end of the brace, towards the joint
    tip = a - gap - 3 if ellipse else -gap
    ux, uy = cx - tip * c, cy + tip * c
    if not ellipse:
        ux, uy = x + a / 2 + gap * c, y - a / 2 - gap * c
    w = 22.0

    def at(s: float, v: float) -> str:
        return f"{ux + (s + v) * c:.1f} {uy - (s - v) * c:.1f}"

    lap = 105.0
    out = (f'<rect class="flg" x="{x - 9}" y="40" width="9" height="300"/>'
           f'<rect class="flg" x="{x}" y="{y}" width="260" height="9"/>'
           + GUSSET.format(d=f"M{x} {y}H{x + a}L{at(lap + 14, w + 14)}L{at(lap + 14, -w - 14)}"
                             f"L{x} {y - a}z")
           + f'<path class="weld" d="M{x} {y - a}h4v{a}h{a - 4}v-4h-{a}z"/>'
           + f'<path d="M{at(0, -w)}L{at(150, -w)}L{at(150, w)}L{at(0, w)}z" '
             'style="fill:#a9bccf;fill-opacity:.75;stroke:#41566b;stroke-width:1.2"/>')
    if ellipse:
        r = a - gap
        out += (f'<path d="M{x} {cy}A{a} {a} 0 0 0 {cx} {y}V{y - gap}A{r} {r} 0 0 1 {x + gap} '
                f'{cy}z" style="fill:#c62828;fill-opacity:.22;stroke:#c62828"/>')
        label = (ux - 78, uy + 40)
    else:
        d = gap * c
        out += (f'<path d="M{x} {y - a}L{x + a} {y}l{d} {-d}L{x + d} {y - a - d}z" '
                'style="fill:#c62828;fill-opacity:.22;stroke:#c62828"/>')
        label = (ux - 62, uy + 34)
    name = "8t" if ellipse else "2t"
    return out + f'<text x="{label[0]:.0f}" y="{label[1]:.0f}" class="lbl t">{name}</text>'


def _seismic() -> str:
    cells = "".join(f'<g transform="translate({i * 420},0)">{_hinge(bool(i))}'
                    f'<text x="50" y="24" class="b">$c{i}</text></g>' for i in (0, 1))
    return (f'<svg width="860" height="370" viewBox="0 0 860 370">{DEFS}{cells}'
            '<text x="14" y="358" class="m">$legend</text></svg>')


def _bolted() -> str:
    """Gusset with double angles on the beam and tube bolted with a plate in its slot."""
    bolt = '<circle class="hole" cx="{}" cy="{}" r="4"/>'
    top = 230.0
    # elevation and section of the gusset on the beam
    a = (f'<rect class="web" x="20" y="{top}" width="190" height="70"/>'
         f'<rect class="flg" x="20" y="{top}" width="190" height="8"/>'
         + GUSSET.format(d=f"M20 {top - 8}H190L200 {top - 110}L120 {top - 180}H20z")
         + f'<rect class="plate" x="50" y="{top - 46}" width="120" height="46"/>'
         f'<line class="sup" x1="50" y1="{top - 7}" x2="170" y2="{top - 7}"/>'
         + "".join(bolt.format(65 + 30 * i, top - 28)
                   + f'<line class="bolt" x1="{65 + 30 * i}" y1="{top - 13}" x2="{65 + 30 * i}" '
                     f'y2="{top + 14}"/>' for i in range(4)))
    x = 300.0
    a += (f'<rect class="web" x="{x - 4}" y="{top}" width="8" height="70"/>'
          f'<rect class="flg" x="{x - 62}" y="{top}" width="124" height="8"/>'
          + GUSSET.format(d=f"M{x - 5} {top - 8}h10v-150h-10z")
          + "".join(f'<path class="plate" d="M{x + s * 5} {top}V{top - 46}h{s * 7}V{top - 7}'
                    f'h{s * 42}v7z"/><line class="bolt" x1="{x + s * 34}" y1="{top - 14}" '
                    f'x2="{x + s * 34}" y2="{top + 15}"/>' for s in (1, -1))
          + f'<line class="bolt" x1="{x - 19}" y1="{top - 28}" x2="{x + 19}" y2="{top - 28}"/>'
          + _arrow(x, top - 160, x, top - 200, "t")
          + f'<text x="{x + 8}" y="{top - 182}" class="lbl t">V_b</text>'
          f'<line class="dim" x1="{x - 34}" y1="{top + 26}" x2="{x + 34}" y2="{top + 26}" '
          'marker-start="url(#ad)" marker-end="url(#ad)"/>'
          f'<text x="{x + 8}" y="{top + 44}" class="lbl">$gage</text>')
    # plan and section along the axis of the bolted tube
    y0, u = 105.0, 450.0
    tube = 'style="fill:#b9cba3;stroke:#5f7a3f;stroke-width:1.2"'
    b = (GUSSET.format(d=f"M{u} {y0 - 62}H{u + 150}V{y0 + 62}H{u}z")
         + f'<rect class="plate" x="{u + 42}" y="{y0 - 36}" width="248" height="72"/>'
         f'<rect x="{u + 175}" y="{y0 - 25}" width="205" height="50" {tube}/>'
         f'<path class="weld" d="M{u + 175} {y0 - 29}h115v4h-115z"/>'
         f'<path class="weld" d="M{u + 175} {y0 + 25}h115v4h-115z"/>'
         + "".join(bolt.format(u + 60 + 33 * i, y0 + s * 17) for i in range(3) for s in (1, -1)))
    z, t = 235.0, 15.0
    b += (GUSSET.format(d=f"M{u} {z}H{u + 150}v{-t}H{u}z")
          + f'<rect class="plate" x="{u + 42}" y="{z}" width="248" height="{t}"/>'
          f'<rect x="{u + 175}" y="{z + t / 2 - 25}" width="205" height="50" '
          'style="fill:#b9cba3;fill-opacity:.45;stroke:#5f7a3f;stroke-width:1.2"/>'
          + "".join(f'<line class="bolt" x1="{u + 60 + 33 * i}" y1="{z - t - 8}" '
                    f'x2="{u + 60 + 33 * i}" y2="{z + t + 8}"/>' for i in range(3))
          + _arrow(u + 10, z - t / 2, u - 34, z - t / 2, "t")
          + _arrow(u + 350, z + t / 2, u + 402, z + t / 2, "t")
          + f'<line class="dash" x1="{u - 40}" y1="{z - t / 2}" x2="{u + 30}" y2="{z - t / 2}"/>'
          f'<line class="dash" x1="{u - 40}" y1="{z + t / 2}" x2="{u + 380}" y2="{z + t / 2}"/>'
          f'<text x="{u - 36}" y="{z + t / 2 + 42}" class="lbl t">e = (t_p + t_g)/2</text>'
          f'<line class="dim" x1="{u + 126}" y1="{y0 + 78}" x2="{u + 175}" y2="{y0 + 78}" '
          'marker-start="url(#ad)" marker-end="url(#ad)"/>'
          f'<text x="{u + 182}" y="{y0 + 82}" class="lbl">$free</text>')
    return (f'<svg width="880" height="350" viewBox="0 0 880 350">{DEFS}{a}{b}'
            '<text x="20" y="24" class="b">$c0</text><text x="450" y="24" class="b">$c1</text>'
            '<text x="14" y="338" class="m">$legend</text></svg>')


def _w_shapes() -> str:
    """W-shape brace joined at its web and at its flanges: front view and section."""
    bolt = '<circle class="hole" cx="{:.0f}" cy="{:.0f}" r="4"/>'
    green = 'style="fill:#b9cba3;stroke:#5f7a3f;stroke-width:1.2"'
    y, h, tf = 130.0, 46.0, 7.0  # axis of the brace, half its depth and its flange

    def view(x: float, flanges: bool) -> str:
        end = x + 158
        out = GUSSET.format(d=f"M{x} {y - 98}H{x + 140}V{y + 98}H{x}z")
        out += (f'<rect x="{end}" y="{y - h}" width="172" height="{2 * h}" {green}/>'
                f'<rect x="{end}" y="{y - h}" width="172" height="{tf}" {green}/>'
                f'<rect x="{end}" y="{y + h - tf}" width="172" height="{tf}" {green}/>')
        rows = [x + 40 + 28 * i for i in range(4)]
        brace = [end + 20 + 28 * i for i in range(4)]
        if not flanges:
            out += f'<rect class="plate" x="{x + 24}" y="{y - 32}" width="256" height="64"/>'
            out += f'<rect class="plate" x="{x + 24}" y="{y - 3}" width="256" height="6"/>'
            return out + "".join(bolt.format(u, y + k * 19) for u in rows + brace
                                 for k in (1, -1))
        for k in (1, -1):
            leg = y + h if k > 0 else y - h - 42
            out += f'<rect class="plate" x="{x + 24}" y="{leg}" width="256" height="42"/>'
            out += (f'<line class="sup" x1="{x + 24}" y1="{y + k * (h + 6)}" x2="{x + 280}" '
                    f'y2="{y + k * (h + 6)}"/>')
            out += "".join(bolt.format(u, y + k * (h + 25)) for u in rows)
            out += "".join(f'<line class="bolt" x1="{u}" y1="{y + k * (h - 15)}" x2="{u}" '
                           f'y2="{y + k * (h + 15)}"/>' for u in brace)
        return out

    def section(x: float, flanges: bool) -> str:
        z = 330.0  # centre of the section, on the brace
        out = (f'<rect x="{x - 46}" y="{z - h}" width="92" height="{tf}" {green}/>'
               f'<rect x="{x - 46}" y="{z + h - tf}" width="92" height="{tf}" {green}/>'
               f'<rect x="{x - 2.5}" y="{z - h + tf}" width="5" height="{2 * (h - tf)}" {green}/>')
        for s in (1, -1):
            if not flanges:
                out += (f'<path class="plate" d="M{x + s * 2.5} {z - 32}h{s * 7}v29h{s * 28}v6'
                        f'h{-s * 28}v29h{-s * 7}z"/>')
                out += (f'<line class="bolt" x1="{x - 17}" y1="{z + s * 19}" x2="{x + 17}" '
                        f'y2="{z + s * 19}"/>')
            else:
                for k in (1, -1):
                    out += (f'<path class="plate" d="M{x + s * 5} {z + k * h}v{k * 42}h{s * 7}'
                            f'v{-k * 35}h{s * 32}v{-k * 7}z"/>'
                            f'<line class="bolt" x1="{x + s * 28}" y1="{z + k * (h - 15)}" '
                            f'x2="{x + s * 28}" y2="{z + k * (h + 15)}"/>')
        return out

    cells = ""
    for i, x in enumerate((20.0, 460.0)):
        cells += (f'<text x="{x}" y="22" class="b">$c{i}</text>' + view(x, bool(i))
                  + section(x + 90, bool(i))
                  + "".join(f'<text x="{x + 160}" y="{290 + 22 * j}" class="lbl">$t{i}{j}</text>'
                            for j in range(4)))
    x = 20.0
    cells += (f'<line class="dim" x1="{x + 124}" y1="{y + 62}" x2="{x + 158}" y2="{y + 62}" '
              'marker-start="url(#ad)" marker-end="url(#ad)"/>'
              f'<text x="{x + 164}" y="{y + 72}" class="lbl">$free</text>')
    return (f'<svg width="880" height="450" viewBox="0 0 880 450">{DEFS}{cells}'
            '<text x="14" y="438" class="m">$legend</text></svg>')


FIGURES = {"perfil_w": Template(_w_shapes()), "empernados": Template(_bolted()),
           "configuraciones": Template(_configurations()), "fuerzas": Template(_forces()),
           "sismico": Template(_seismic())}

TEXTS = {
    "es": {
        "perfil_w": {
            "c0": "Unido por el alma", "c1": "Unido por las alas",
            "free": "de los pernos al arriostre",
            "t00": "Una T, o dos ángulos, a cada", "t01": "lado del alma y de la cartela.",
            "t02": "Pernos en corte doble.", "t03": "",
            "t10": "Cuatro ángulos por fuera de las", "t11": "alas; en la cartela, corte doble,",
            "t12": "y en las alas, corte simple.", "t13": "Placas en el alma, si hacen falta.",
            "legend": "Arriba, vista de frente; abajo, corte por el arriostre. Verde: arriostre; "
                      "ocre: cartela. Esquemas propios, sin escala."},
        "empernados": {
            "c0": "Cartela empernada a la viga", "c1": "HSS empernado con una placa",
            "gage": "gramil", "free": "del último perno al tubo",
            "legend": "Izquierda: elevación y corte. Derecha: vista de frente y de canto; la "
                      "fuerza cambia de plano en e. Esquemas propios, sin escala."},
        "configuraciones": {
            "c0": "C-1 Placas simples", "n0": "soldadas a la columna",
            "c1": "C-2 Ángulos dobles", "n1": "empernados a la columna",
            "c2": "C-3 Soldada", "n2": "y viga con alas CJP",
            "c3": "Alma de la columna", "n3": "entre las alas",
            "legend": "Elevación con el arriostre superior; puede haber otro igual bajo la "
                      "viga. Esquemas propios, sin escala."},
        "fuerzas": {
            "n0": "Cómo viaja la fuerza del arriostre",
            "n1": "1. Arriostre a cartela: cuatro filetes o pernos.",
            "n2": "2. En la cartela se abre a 30° (sección de Whitmore).",
            "n3": "3. A la viga: H_b como cortante, V_b como fuerza normal.",
            "n4": "4. A la columna: V_c como cortante, H_c como fuerza normal.",
            "n5": "5. Las fuerzas pasan por α y β: sin momento en los bordes.",
            "n6": "6. Si los centros reales no coinciden con α y β, queda",
            "n7": "    un momento en la soldadura a la viga.",
            "n8": "7. La unión de la viga toma su reacción, V_b y H_b.",
            "n9": "8. En el alma de la columna, e_c = 0 y H_c = 0.",
            "legend": "Fuerzas de la cartela sobre la viga y la columna, con el arriostre en "
                      "tracción. Rojo: normal; verde: cortante."},
        "sismico": {
            "c0": "Zona libre lineal", "c1": "Zona libre elíptica",
            "legend": "En rojo, la franja que se dobla cuando el arriostre pandea fuera del "
                      "plano; t es el espesor de la cartela. Sin escala."},
    },
    "en": {
        "perfil_w": {
            "c0": "Joined at the web", "c1": "Joined at the flanges",
            "free": "from the bolts to the brace",
            "t00": "One tee, or two angles, on each", "t01": "side of the web and the gusset.",
            "t02": "Bolts in double shear.", "t03": "",
            "t10": "Four angles outside the flanges;", "t11": "double shear in the gusset and",
            "t12": "single shear in the flanges.", "t13": "Plates on the web, if needed.",
            "legend": "Top, front view; bottom, section through the brace. Green: brace; "
                      "ochre: gusset. The program's own sketches, not to scale."},
        "empernados": {
            "c0": "Gusset bolted to the beam", "c1": "HSS bolted with a plate",
            "gage": "gage", "free": "from the last bolt to the tube",
            "legend": "Left: elevation and section. Right: front and edge views; the force "
                      "changes plane by e. The program's own sketches, not to scale."},
        "configuraciones": {
            "c0": "C-1 Single plates", "n0": "welded to the column",
            "c1": "C-2 Double angles", "n1": "bolted to the column",
            "c2": "C-3 Welded", "n2": "and beam with CJP flanges",
            "c3": "Column web", "n3": "between the flanges",
            "legend": "Elevation with the upper brace; there can be another one below the "
                      "beam. The program's own sketches, not to scale."},
        "fuerzas": {
            "n0": "How the force of the brace travels",
            "n1": "1. Brace to gusset: four fillets or bolts.",
            "n2": "2. In the gusset it spreads at 30° (Whitmore section).",
            "n3": "3. To the beam: H_b as shear, V_b as normal force.",
            "n4": "4. To the column: V_c as shear, H_c as normal force.",
            "n5": "5. The forces pass through α and β: no moment on the edges.",
            "n6": "6. When the actual centers are not at α and β, there is",
            "n7": "    a moment in the weld to the beam.",
            "n8": "7. The beam connection takes its reaction, V_b and H_b.",
            "n9": "8. At the column web, e_c = 0 and H_c = 0.",
            "legend": "Forces of the gusset on the beam and the column, with the brace in "
                      "tension. Red: normal; green: shear."},
        "sismico": {
            "c0": "Linear free zone", "c1": "Elliptical free zone",
            "legend": "In red, the strip that bends when the brace buckles out of plane; t is "
                      "the thickness of the gusset. Not to scale."},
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
                path = OUT / lang / f"ar_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
