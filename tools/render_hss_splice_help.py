# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the splice of round, rectangular and square
HSS.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_hss_splice_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/hss_*.png`` in Spanish and English. The
drawings are the program's own SVG sketches, written here; they are not taken from
AISC, CIDECT or any other source.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_shear_tab_help import DEFS, STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"

H, L, T = 44.0, 62.0, 5.0
"""Tube depth, drawn length of each tube and wall thickness of the sketches (px)."""
X0, Y0 = 8.0, 70.0
"""Left end and axis of the elevation in each cell."""


def _tube(x0: float, x1: float, h: float = H) -> str:
    """Tube in elevation between x0 and x1: two walls and the hollow."""
    x, w = min(x0, x1), abs(x1 - x0)
    return (f'<rect class="web" x="{x}" y="{Y0 - h / 2}" width="{w}" height="{h}"/>'
            f'<rect class="flg" x="{x}" y="{Y0 - h / 2}" width="{w}" height="{T}"/>'
            f'<rect class="flg" x="{x}" y="{Y0 + h / 2 - T}" width="{w}" height="{T}"/>')


def _plate(x: float, t: float, h: float) -> str:
    return f'<rect class="plate" x="{x}" y="{Y0 - h / 2}" width="{t}" height="{h}"/>'


def _weld(x: float, s: float, h: float = H) -> str:
    """Fillet triangles at both walls, at the face x of a plate, towards s (±1)."""
    out = ""
    for y in (Y0 - h / 2, Y0 + h / 2):
        dy = -5 if y < Y0 else 5
        out += f'<path class="weld" d="M{x} {y}l{s * 5} 0l{-s * 5} {dy}z"/>'
    return out


def _bolt(x0: float, x1: float, y: float) -> str:
    return f'<line class="bolt" x1="{x0}" y1="{y}" x2="{x1}" y2="{y}"/>'


def _section(cx: float, cy: float, round_: bool, bolts: list[tuple[float, float]],
             size: float = 52.0, tube: float = 30.0) -> str:
    """End view of a flange: plate, tube outline and bolt holes."""
    if round_:
        out = (f'<circle class="plate" cx="{cx}" cy="{cy}" r="{size / 2}"/>'
               f'<circle class="flg" cx="{cx}" cy="{cy}" r="{tube / 2}"/>'
               f'<circle class="web" cx="{cx}" cy="{cy}" r="{tube / 2 - 3}"/>')
    else:
        out = (f'<rect class="plate" x="{cx - size / 2}" y="{cy - size / 2}" '
               f'width="{size}" height="{size}"/>'
               f'<rect class="flg" x="{cx - tube / 2}" y="{cy - tube / 2}" width="{tube}" '
               f'height="{tube}"/>'
               f'<rect class="web" x="{cx - tube / 2 + 3}" y="{cy - tube / 2 + 3}" '
               f'width="{tube - 6}" height="{tube - 6}"/>')
    out += "".join(f'<circle class="hole" cx="{cx + y}" cy="{cy - z}" r="2.6"/>'
                   for y, z in bolts)
    return out


def _cell(i: int, title: str, body: str) -> str:
    cx, cy = 20 + (i % 3) * 220, 14 + (i // 3) * 170
    return (f'<g transform="translate({cx},{cy})">{body}'
            f'<text x="0" y="150" class="b">{title}</text></g>')


def _flange(bolts: list[tuple[float, float]], round_: bool) -> str:
    j = X0 + L + 6
    tp, hp = 6.0, H + 34
    body = _tube(X0, X0 + L) + _tube(j + 2 * tp, j + 2 * tp + L)
    body += _plate(j, tp, hp) + _plate(j + tp, tp, hp)
    body += _weld(j, -1) + _weld(j + 2 * tp, 1)
    for y in (Y0 - H / 2 - 9, Y0 + H / 2 + 9):
        body += _bolt(j - 6, j + 2 * tp + 6, y)
    return body + _section(184, 30, round_, bolts)


def _configurations() -> str:
    cells = []
    r = 19.0
    cells.append(_flange([(r * math.cos(a), r * math.sin(a))
                          for a in (math.pi / 6 + k * math.pi / 3 for k in range(6))], True))
    cells.append(_flange([(-8, 20), (8, 20), (-8, -20), (8, -20)], False))
    cells.append(_flange([(-8, 20), (8, 20), (-8, -20), (8, -20), (20, -8), (20, 8),
                          (-20, -8), (-20, 8)], False))
    # W-1: direct groove weld
    j = X0 + L + 10
    body = _tube(X0, j) + _tube(j, j + L)
    for y in (Y0 - H / 2, Y0 + H / 2 - T):
        body += f'<path class="weld" d="M{j - 4} {y}l8 0l-4 {T}z"/>'
    cells.append(body)
    # P-1: butt plate, smaller tube on top
    j, tp = X0 + L + 6, 9.0
    body = _tube(X0, j) + _tube(j + tp, j + tp + L, H - 12) + _plate(j, tp, H + 18)
    body += _weld(j, -1) + _weld(j + tp, 1, H - 12)
    cells.append(body)
    # K-1: through plate across the gap
    g = 14.0
    j = X0 + L
    body = _tube(X0, j) + _tube(j + g, j + g + L)
    body += (f'<rect class="plate" x="{j - 40}" y="{Y0 - 3}" width="{g + 80}" height="6"/>'
             f'<line class="dash" x1="{j - 40}" y1="{Y0 - H / 2}" x2="{j - 40}" '
             f'y2="{Y0 + H / 2}"/>')
    for x in (j - 40, j + g + 40):
        body += f'<path class="weld" d="M{x} {Y0 - 3}l0 -4l4 4z M{x} {Y0 + 3}l0 4l4 -4z"/>'
    cells.append(body)
    # S-1: side plates on the faces, bolts across the tube
    g = 8.0
    j = X0 + L
    body = _tube(X0, j) + _tube(j + g, j + g + L)
    for y in (Y0 - H / 2 - 5, Y0 + H / 2):
        body += f'<rect class="plate" x="{j - 46}" y="{y}" width="{g + 92}" height="5"/>'
    for x in (j - 34, j - 16, j + g + 16, j + g + 34):
        body += (f'<line class="bolt" x1="{x}" y1="{Y0 - H / 2 - 9}" x2="{x}" '
                 f'y2="{Y0 + H / 2 + 9}"/>')
    cells.append(body)
    return "".join(_cell(i, f"${{c{i}}}", b) for i, b in enumerate(cells))


CONFIGURATIONS = Template(f"""
<svg width="680" height="562" viewBox="0 0 680 562">{DEFS}
{_configurations()}
<text x="20" y="534" class="m">$legend</text>
<text x="20" y="551" class="m">$legend2</text>
</svg>""")


def _forces() -> str:
    """End view of a rectangular flange with the bolt tensions and the contact zone."""
    cx, cy, w, h = 170.0, 175.0, 190.0, 230.0
    tube = 110.0
    na = cy - 40  # neutral axis: compression below it
    bolts = [(-45, 92), (45, 92), (-45, -92), (45, -92), (75, 30), (75, -30),
             (-75, 30), (-75, -30)]
    out = (f'<rect class="plate" x="{cx - w / 2}" y="{cy - h / 2}" width="{w}" '
           f'height="{h}"/>'
           f'<rect x="{cx - w / 2}" y="{na}" width="{w}" height="{cy + h / 2 - na}" '
           f'fill="#1f6fb2" opacity=".18"/>'
           f'<rect class="flg" x="{cx - tube / 2}" y="{cy - tube / 2}" width="{tube}" '
           f'height="{tube}" opacity=".85"/>'
           f'<rect class="web" x="{cx - tube / 2 + 7}" y="{cy - tube / 2 + 7}" '
           f'width="{tube - 14}" height="{tube - 14}"/>'
           f'<line class="dash" x1="{cx - w / 2 - 20}" y1="{na}" x2="{cx + w / 2 + 20}" '
           f'y2="{na}"/>'
           f'<text x="{cx + w / 2 + 24}" y="{na + 4}" class="m">$axis</text>'
           f'<text x="{cx - w / 2 + 6}" y="{cy + h / 2 - 8}" class="lbl c">$contact</text>')
    for y, z in bolts:
        px, py = cx + y, cy - z
        out += f'<circle class="hole" cx="{px}" cy="{py}" r="6"/>'
        if py < na:
            length = 0.35 * (na - py)
            out += (f'<line class="lt" x1="{px + 8}" y1="{py}" x2="{px + 8 + length}" '
                    f'y2="{py - length}" marker-end="url(#at)"/>')
    # axes
    ox, oy = 40.0, 330.0
    out += (f'<line class="lv" x1="{ox}" y1="{oy}" x2="{ox + 40}" y2="{oy}" '
            f'marker-end="url(#av)"/><text x="{ox + 44}" y="{oy + 4}" class="lbl">y</text>'
            f'<line class="lv" x1="{ox}" y1="{oy}" x2="{ox}" y2="{oy - 40}" '
            f'marker-end="url(#av)"/><text x="{ox - 4}" y="{oy - 46}" class="lbl">z</text>'
            f'<circle cx="{ox}" cy="{oy}" r="4" fill="none" stroke="#1c2227"/>'
            f'<circle cx="{ox}" cy="{oy}" r="1.2" fill="#1c2227"/>'
            f'<text x="{ox + 8}" y="{oy + 16}" class="lbl">x</text>')
    # notes on the right
    tx = 400.0
    lines = ["$n1", "$n2", "$n3", "$n4", "$n5", "$n6", "$n7", "$n8", "$n9"]
    out += "".join(f'<text x="{tx}" y="{60 + 22 * i}" class="{"b" if i == 0 else "lbl"}">'
                   f'{t}</text>' for i, t in enumerate(lines))
    out += f'<text x="{tx}" y="{60 + 22 * 10}" class="m">$legend</text>'
    return out


FORCES = Template(f"""
<svg width="780" height="360" viewBox="0 0 780 360">{DEFS}
{_forces()}
</svg>""")

def _stiffeners() -> str:
    """Three sketches: end view of a C-2 flange with ribs, elevation of one rib with its
    dimensions, and the yield lines of the panel of a bolt between two ribs."""
    out = ""
    # (1) end view: C-2 flange, bolts on four faces, ribs between bolts and at the walls
    cx, cy, w, tube = 120.0, 150.0, 170.0, 90.0
    out += (f'<rect class="plate" x="{cx - w / 2}" y="{cy - w / 2}" width="{w}" '
            f'height="{w}"/>'
            f'<rect class="flg" x="{cx - tube / 2}" y="{cy - tube / 2}" width="{tube}" '
            f'height="{tube}"/>'
            f'<rect class="web" x="{cx - tube / 2 + 6}" y="{cy - tube / 2 + 6}" '
            f'width="{tube - 12}" height="{tube - 12}"/>')
    edge, line, p = w / 2, tube / 2 + 22, 24.0
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for k in (-1, 1):
            if sx:
                bx, by = cx + sx * line, cy + k * p / 2
            else:
                bx, by = cx + k * p / 2, cy + sy * line
            out += f'<circle class="hole" cx="{bx}" cy="{by}" r="5"/>'
        # rib between the two bolts of the face (in the plane of the axis)
        out_w = edge - tube / 2
        if sx:
            x = cx + tube / 2 if sx > 0 else cx - edge
            out += f'<rect class="weld" x="{x}" y="{cy - 2.5}" width="{out_w}" height="5"/>'
        else:
            y = cy + tube / 2 if sy > 0 else cy - edge
            out += f'<rect class="weld" x="{cx - 2.5}" y="{y}" width="5" height="{out_w}"/>'
    # wall ribs (in line with the side walls, dashed: optional)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = cx + sx * (tube / 2 - 3), cy + sy * tube / 2
            out += (f'<rect x="{x - 2.5}" y="{y if sy > 0 else y - (edge - tube / 2)}" '
                    f'width="5" height="{edge - tube / 2}" fill="none" stroke="#2e4a6b" '
                    f'stroke-dasharray="3 2"/>')
    out += (f'<text x="{cx - w / 2}" y="{cy + w / 2 + 22}" class="lbl">$between</text>'
            f'<text x="{cx - w / 2}" y="{cy + w / 2 + 40}" class="m">$walls</text>'
            f'<text x="20" y="34" class="b">$t1</text>')
    # (2) elevation of a rib: plate, tube, triangle with h_st, L_st, 30 deg and clip
    ox, oy = 460.0, 220.0  # plate face (x) and tube face (y)
    hst, lst, clip = 70.0, 80.0 / math.tan(math.radians(30)), 12.0
    out += (f'<rect class="plate" x="{ox}" y="{oy - hst - 10}" width="14" '
            f'height="{hst + 60}"/>'
            f'<rect class="flg" x="{ox - lst - 40}" y="{oy}" width="{lst + 40}" height="8"/>'
            f'<rect class="web" x="{ox - lst - 40}" y="{oy + 8}" width="{lst + 40}" '
            f'height="40"/>'
            f'<path class="weld" d="M{ox} {oy - clip}L{ox} {oy - hst}L{ox - lst} {oy}'
            f'L{ox - clip} {oy}L{ox - clip} {oy - clip}z" opacity=".85"/>'
            f'<line class="dim" x1="{ox + 24}" y1="{oy}" x2="{ox + 24}" y2="{oy - hst}" '
            f'marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{ox + 30}" y="{oy - hst / 2}" class="lbl">h_st</text>'
            f'<line class="dim" x1="{ox - lst}" y1="{oy + 62}" x2="{ox}" y2="{oy + 62}" '
            f'marker-start="url(#ad)" marker-end="url(#ad)"/>'
            f'<text x="{ox - lst / 2 - 30}" y="{oy + 78}" class="lbl">'
            f'L_st ≥ h_st/tan 30°</text>'
            f'<path class="dim" d="M{ox - lst + 34} {oy}A34 34 0 0 0 {ox - lst + 29.4} '
            f'{oy - 17}"/><text x="{ox - lst + 38}" y="{oy - 6}" class="m">30°</text>'
            f'<text x="{ox - 4}" y="{oy - hst - 18}" class="m">$plate</text>'
            f'<text x="{ox - lst - 36}" y="{oy + 30}" class="m">$tube</text>'
            f'<text x="{ox + 20}" y="{oy + 22}" class="m">$clip</text>'
            f'<text x="{ox - lst - 40}" y="60" class="b">$t2</text>')
    # (3) panel of a bolt between two ribs: yield lines
    px, py, b, pw = 610.0, 100.0, 140.0, 110.0  # tube face at py, ribs at px and px+pw
    out += (f'<rect class="plate" x="{px - 20}" y="{py - 20}" width="{pw + 40}" '
            f'height="{b + 20}"/>'
            f'<rect class="flg" x="{px - 20}" y="{py - 20}" width="{pw + 40}" height="20"/>'
            f'<rect class="weld" x="{px - 2.5}" y="{py}" width="5" height="{b}"/>'
            f'<rect class="weld" x="{px + pw - 2.5}" y="{py}" width="5" height="{b}"/>')
    bx, by = px + pw / 2, py + 48
    out += (f'<path class="lt" d="M{px} {py}L{bx} {by}L{px + pw} {py} M{px} {py + b}'
            f'L{bx} {by}L{px + pw} {py + b} M{px} {py}L{px + pw} {py}"/>'
            f'<circle class="hole" cx="{bx}" cy="{by}" r="6"/>'
            f'<text x="{px - 20}" y="{py + b + 22}" class="lbl">$panel</text>'
            f'<text x="{px - 20}" y="{py + b + 40}" class="m">$panel2</text>'
            f'<text x="{px - 20}" y="{py + b + 56}" class="m">$panel3</text>'
            f'<text x="{px - 20}" y="34" class="b">$t3</text>')
    return out


STIFFENERS = Template(f"""
<svg width="760" height="380" viewBox="0 0 760 380">{DEFS}
{_stiffeners()}
<text x="20" y="350" class="m">$legend</text>
<text x="20" y="367" class="m">$legend2</text>
</svg>""")


def _side_plates() -> str:
    """End view of S-1 with plates on the four faces and the two directions of through
    bolts, and the elevation of one pair with its dimensions."""
    out = ""
    cx, cy, tube, tp = 130.0, 170.0, 110.0, 10.0
    out += (f'<rect class="flg" x="{cx - tube / 2}" y="{cy - tube / 2}" width="{tube}" '
            f'height="{tube}"/>'
            f'<rect class="web" x="{cx - tube / 2 + 8}" y="{cy - tube / 2 + 8}" '
            f'width="{tube - 16}" height="{tube - 16}"/>')
    w = 90.0
    for s in (-1, 1):
        y = cy - tube / 2 - tp if s < 0 else cy + tube / 2
        out += f'<rect class="plate" x="{cx - w / 2}" y="{y}" width="{w}" height="{tp}"/>'
        x = cx - tube / 2 - tp if s < 0 else cx + tube / 2
        out += f'<rect class="plate" x="{x}" y="{cy - w / 2}" width="{tp}" height="{w}"/>'
    for u in (-24, 24):
        out += (f'<line class="bolt" x1="{cx + u}" y1="{cy - tube / 2 - tp - 8}" '
                f'x2="{cx + u}" y2="{cy + tube / 2 + tp + 8}"/>'
                f'<line class="dash" x1="{cx - tube / 2 - tp - 8}" y1="{cy + u}" '
                f'x2="{cx + tube / 2 + tp + 8}" y2="{cy + u}"/>')
    out += (f'<text x="{cx + tube / 2 + 18}" y="{cy - tube / 2 - 6}" class="lbl">+z</text>'
            f'<text x="{cx + tube / 2 + 18}" y="{cy + 4}" class="lbl">+y</text>'
            f'<text x="20" y="34" class="b">$t1</text>'
            f'<text x="20" y="{cy + tube / 2 + 50}" class="lbl">$through</text>'
            f'<text x="20" y="{cy + tube / 2 + 68}" class="m">$stagger</text>')
    # elevation of the ±z pair
    ox, oy, g, Lt, h = 330.0, 170.0, 12.0, 150.0, 70.0
    j = ox + Lt
    for x0, x1 in ((ox, j), (j + g, j + g + Lt)):
        out += (f'<rect class="web" x="{x0}" y="{oy - h / 2}" width="{x1 - x0}" '
                f'height="{h}"/>'
                f'<rect class="flg" x="{x0}" y="{oy - h / 2}" width="{x1 - x0}" '
                f'height="6"/>'
                f'<rect class="flg" x="{x0}" y="{oy + h / 2 - 6}" width="{x1 - x0}" '
                f'height="6"/>')
    lev, sp, lep = 34.0, 40.0, 28.0
    half = g / 2 + lev + sp + lep
    mid = j + g / 2
    for y in (oy - h / 2 - 8, oy + h / 2):
        out += (f'<rect class="plate" x="{mid - half}" y="{y}" width="{2 * half}" '
                f'height="8"/>')
    for s in (-1, 1):
        for k in (0, 1):
            x = mid + s * (g / 2 + lev + k * sp)
            out += (f'<line class="bolt" x1="{x}" y1="{oy - h / 2 - 14}" x2="{x}" '
                    f'y2="{oy + h / 2 + 14}"/>')
    dy = oy + h / 2 + 34
    x1 = mid + g / 2
    for a, b, lbl in ((mid - g / 2, x1, "g"), (x1, x1 + lev, "l_e,m"),
                      (x1 + lev, x1 + lev + sp, "s"),
                      (x1 + lev + sp, x1 + lev + sp + lep, "l_e,p")):
        out += (f'<line class="dim" x1="{a}" y1="{dy}" x2="{b}" y2="{dy}" '
                f'marker-start="url(#ad)" marker-end="url(#ad)"/>'
                f'<text x="{(a + b) / 2 - 3 * len(lbl)}" y="{dy + 16}" class="m">{lbl}</text>')
    out += (f'<text x="{ox}" y="34" class="b">$t2</text>'
            f'<text x="{ox}" y="{oy - h / 2 - 30}" class="m">$plate</text>')
    lines = ["$n1", "$n2", "$n3", "$n4"]
    out += "".join(f'<text x="20" y="{330 + 18 * i}" class="lbl">{t}</text>'
                   for i, t in enumerate(lines))
    return out


SIDE_PLATES = Template(f"""
<svg width="760" height="420" viewBox="0 0 760 420">{DEFS}
{_side_plates()}
<text x="20" y="410" class="m">$legend</text>
</svg>""")


FIGURES = {"configuraciones": CONFIGURATIONS, "fuerzas": FORCES,
           "atiezadores": STIFFENERS, "cubreplacas": SIDE_PLATES}

TEXTS = {
    "es": {
        "atiezadores": {
            "t1": "Atiezadores en una brida C-2",
            "between": "Entre pernos (llenos)",
            "walls": "En línea con las paredes (punteados, opcionales)",
            "t2": "Atiezador (Guía de Diseño 39)", "plate": "brida", "tube": "pared del tubo",
            "clip": "despunte de 1 in",
            "t3": "Panel de un perno",
            "panel": "Líneas de fluencia",
            "panel2": "entre dos atiezadores: Y",
            "panel3": "reemplaza p/b' (Parte 9)",
            "legend": "Esquema propio del programa. Gobierna el menor Y entre la franja en T, "
                      "el panel con dos atiezadores,",
            "legend2": "con uno y el abanico alrededor del perno (interpretación del "
                       "programa)."},
        "configuraciones": {
            "c0": "R-1 Brida redonda", "c1": "C-1 Brida en dos lados",
            "c2": "C-2 Brida en cuatro lados", "c3": "W-1 Soldadura directa",
            "c4": "P-1 Placa de tope", "c5": "K-1 Placa pasante",
            "c6": "S-1 Cubreplacas laterales",
            "legend": "Elevación de la junta (tubo A a la izquierda, tubo B a la derecha) y, "
                      "en las bridas, la vista de frente con los pernos.",
            "legend2": "Las siete configuraciones toman N (tracción y compresión), Vy, Vz, T, "
                       "My y Mz."},
        "cubreplacas": {
            "t1": "Corte del tubo con cubreplacas",
            "through": "Pernos pasantes en ±z (llenos) y en ±y (punteados)",
            "stagger": "a distinta altura para que no se crucen",
            "t2": "Elevación de las cubreplacas ±z", "plate": "cubreplaca",
            "n1": "N, My y Mz: reparto elástico entre las cubreplacas (fuerza y momento en "
                  "su plano).",
            "n2": "Vy a las cubreplacas ±z, Vz a las ±y; la torsión como flujo de corte "
                  "(Bredt).",
            "n3": "Pernos pasantes: un plano de corte por cara. Ciegos: datos del "
                  "fabricante.",
            "n4": "Aplastamiento y desgarro en la cubreplaca y en la pared del tubo "
                  "(§J3.11).",
            "legend": "Esquema propio del programa."},
        "fuerzas": {
            "axis": "eje neutro", "contact": "zona en contacto (compresión)",
            "n1": "Brida con N, My y Mz",
            "n2": "1. Plano de deformaciones: pernos a tracción",
            "n3": "   y bridas en contacto solo a compresión.",
            "n4": "2. Tracción de cada perno (método elástico);",
            "n5": "   la palanca de DG24 al perno más cargado.",
            "n6": "3. V y T a los pernos por corte (polar).",
            "n7": "4. Soldadura del tubo: N/L + M c/I, V/L, T r/J;",
            "n8": "   con extremos cepillados, solo la tracción.",
            "n9": "5. Sección del tubo en la junta (§H1, §H3).",
            "legend": "Las flechas rojas son las tracciones de los pernos."},
    },
    "en": {
        "atiezadores": {
            "t1": "Ribs on a C-2 flange",
            "between": "Between bolts (solid)",
            "walls": "In line with the walls (dashed, optional)",
            "t2": "Rib (Design Guide 39)", "plate": "flange", "tube": "tube wall",
            "clip": "1 in clip",
            "t3": "Panel of a bolt",
            "panel": "Yield lines",
            "panel2": "between two ribs: Y",
            "panel3": "replaces p/b' (Part 9)",
            "legend": "Program's own sketch. The smallest Y of the tee strip, the panel with "
                      "two ribs,",
            "legend2": "with one and the fan around the bolt governs (an interpretation of the "
                       "program)."},
        "configuraciones": {
            "c0": "R-1 Round flange", "c1": "C-1 Flange on two sides",
            "c2": "C-2 Flange on four sides", "c3": "W-1 Direct groove weld",
            "c4": "P-1 Butt plate", "c5": "K-1 Through plate",
            "c6": "S-1 Side plates",
            "legend": "Elevation of the joint (tube A on the left, tube B on the right) and, "
                      "for the flanges, the front view with the bolts.",
            "legend2": "The seven configurations take N (tension and compression), Vy, Vz, T, "
                       "My and Mz."},
        "cubreplacas": {
            "t1": "Tube section with side plates",
            "through": "Through bolts on ±z (solid) and on ±y (dashed)",
            "stagger": "at different levels so that they do not cross",
            "t2": "Elevation of the ±z side plates", "plate": "side plate",
            "n1": "N, My and Mz: elastic share among the side plates (force and in-plane "
                  "moment).",
            "n2": "Vy to the ±z side plates, Vz to the ±y ones; torsion as a shear flow "
                  "(Bredt).",
            "n3": "Through bolts: one shear plane per face. Blind bolts: manufacturer's "
                  "data.",
            "n4": "Bearing and tearout in the side plate and in the tube wall (§J3.11).",
            "legend": "Program's own sketch."},
        "fuerzas": {
            "axis": "neutral axis", "contact": "contact zone (compression)",
            "n1": "Flange with N, My and Mz",
            "n2": "1. Plane of strains: bolts in tension",
            "n3": "   and flanges in contact in compression only.",
            "n4": "2. Tension of each bolt (elastic method);",
            "n5": "   DG24 prying on the most loaded bolt.",
            "n6": "3. V and T to the bolts in shear (polar).",
            "n7": "4. Tube weld: N/L + M c/I, V/L, T r/J;",
            "n8": "   with finished ends, tension only.",
            "n9": "5. Tube section at the joint (§H1, §H3).",
            "legend": "The red arrows are the bolt tensions."},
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
                path = OUT / lang / f"hss_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
