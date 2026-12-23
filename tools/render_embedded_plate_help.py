# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the embedded plate.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_embedded_plate_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/pe_*.png`` in Spanish and English. The
drawings are the program's own SVG sketches, written here; they are not taken from
ACI, AISC or any other source.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_shear_tab_help import DEFS, STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"
CONCRETE = 'style="fill:#d9d9d6;stroke:#8d8d88;stroke-width:1.2"'
CONE = 'style="fill:#e9b7ae;fill-opacity:.75;stroke:#c0392b;stroke-width:1.4;' \
       'stroke-dasharray:5 3"'
STUD = 'style="fill:#d98c3f;stroke:#9a5a1c;stroke-width:.8"'
STEEL = 'style="fill:#5b7ba6;stroke:#3d5676;stroke-width:1"'
DIM = 'class="dim" marker-start="url(#ad)" marker-end="url(#ad)"'


def _line(x1, y1, x2, y2, attrs: str) -> str:
    return f'<line {attrs} x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>'


def _arrow(x1, y1, x2, y2, kind: str) -> str:
    return _line(x1, y1, x2, y2, f'class="l{kind}" marker-end="url(#a{kind})"')


def _text(x: float, y: float, text: str, cls: str = "lbl", anchor: str = "start") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" text-anchor="{anchor}">{text}</text>'


def _rect(x, y, w, h, attrs: str) -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" {attrs}/>'


def _path(d: str, attrs: str) -> str:
    return f'<path d="{d}" {attrs}/>'


def _stud(x: float, y: float, length: float = 76.0, d: float = 9.0) -> str:
    """Stud from the back of the plate at ``x`` into the concrete, to the left."""
    return (_rect(x - length, y - d / 2, length, d, STUD)
            + _rect(x - length, y - d * 0.85, 6, 1.7 * d, STUD))


def _dot(x: float, y: float, r: float = 4.5) -> str:
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" {STUD}/>'


def _ring(x: float, y: float) -> str:
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9" '
            'style="fill:#fff;stroke:#404040;stroke-width:1.2"/>')


def _svg(w: int, h: int, body: str) -> str:
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{DEFS}{body}'
            + _text(14, h - 12, "$legend", "m") + "</svg>")


def _forces() -> str:
    face, t = 190.0, 14.0
    out = _rect(60, 24, face - 60, 290, CONCRETE)
    ys = (112.0, 170.0, 228.0)
    out += "".join(_stud(face - t, y) for y in ys)
    out += _rect(face - t, 86, t, 168, STEEL)
    # the beam, its shear tab and the bolts
    out += _rect(face + 12, 76, 208, 10, 'class="flg"') + _rect(face + 12, 254, 208, 10,
                                                             'class="flg"')
    out += _rect(face + 12, 86, 208, 168, 'class="web"')
    out += _rect(face, 122, 84, 96, 'class="plate"')
    bolt = face + 56
    out += "".join(f'<circle class="hole" cx="{bolt}" cy="{y}" r="5"/>' for y in (140, 170, 200))
    out += _arrow(bolt, 24, bolt, 128, "s") + _text(bolt + 8, 50, "V", "lbl s")
    out += _arrow(face + 288, 170, face + 236, 170, "c") + _text(face + 250, 160, "P", "lbl c")
    out += _line(face, 284, bolt, 284, DIM) + _text((face + bolt) / 2, 301, "a", anchor="middle")
    out += _line(face, 264, face, 292, 'class="dash"') + _line(bolt, 206, bolt, 292,
                                                               'class="dash"')
    # what reaches the concrete, apart
    x, w = 640.0, 14.0
    out += _rect(x - 130, 60, 130, 240, CONCRETE)
    out += "".join(_stud(x - w, y) for y in ys) + _rect(x - w, 86, w, 168, STEEL)
    out += _arrow(x - 96, 112, x - 128, 112, "t") + _text(x - 126, 102, "T", "lbl t")
    out += _arrow(x - 96, 170, x - 114, 170, "t")
    for i, y in enumerate((200, 212, 224, 236, 246)):
        out += _arrow(x - w - 14 - 5 * i, y, x - w, y, "c")
    out += _text(x - 66, 268, "C", "lbl c")
    out += _arrow(x + 16, 128, x + 16, 206, "s") + _text(x + 24, 172, "V", "lbl s")
    out += (_path(f"M{x + 48} 128A46 46 0 0 1 {x + 48} 212", 'class="lv" '
                  'marker-end="url(#av)"') + _text(x + 78, 174, "M = V·a"))
    out += _text(60, 340, "$c0", "b") + _text(510, 340, "$c1", "b")
    return _svg(810, 378, out)


def _section(x: float, cone: str = "", plate_h: float = 84.0) -> str:
    """Horizontal cell: concrete with the plate and one stud pulled to the right."""
    face = x + 130
    return (_rect(x, 30, 130, 170, CONCRETE) + cone
            + _stud(face - 10, 115, 74) + _rect(face - 10, 115 - plate_h / 2, 10, plate_h, STEEL)
            + _arrow(face, 115, face + 34, 115, "t") + _text(face + 14, 105, "N", "lbl t"))


def _tension() -> str:
    cells = []
    x = 0.0
    neck = _path("M72 107l5 4-5 4 5 4-5 4", 'style="fill:none;stroke:#c0392b;stroke-width:2.2"')
    cone = _path("M52 105L130 -8V238L52 125z", CONE)
    pull = _path("M46 103h34v24h-34z", CONE)
    side = _path("M46 108L22 74 0 66V164L22 156 46 122z", CONE)
    for i, (extra, over) in enumerate((("", neck), (cone, ""), (pull, ""), (side, ""))):
        clip = f'<clipPath id="k{i}"><rect x="0" y="30" width="130" height="170"/></clipPath>'
        body = clip + _section(x, f'<g clip-path="url(#k{i})">{extra}</g>') + over
        if i == 3:
            body = (clip + _rect(0, 30, 130, 170, CONCRETE)
                    + f'<g clip-path="url(#k{i})">'
                    + _path("M46 172L22 138 0 128V200H46z", CONE) + "</g>"
                    + _stud(120, 168, 74) + _rect(120, 126, 10, 74, STEEL)
                    + _arrow(130, 168, 164, 168, "t") + _text(144, 158, "N", "lbl t"))
            body = body.replace("M46 172L22 138 0 128V200H46z",
                                "M34 200C40 188 42 178 46 160H52C56 178 58 188 64 200z")
            body += _text(8, 218, "$edge", "m")
        body += _text(0, 238, f"$c{i}", "b") + _text(0, 257, f"$n{i}", "m")
        cells.append(f'<g transform="translate({16 + i * 204},0)">{body}</g>')
    return _svg(830, 292, "".join(cells))


def _front(w: float, h: float, cx: float, cy: float) -> str:
    """Front view of the concrete with the plate and its four studs."""
    out = _rect(0, 30, w, h, CONCRETE)
    return out + _rect(cx - 34, cy - 42, 68, 84, 'style="fill:#5b7ba6;fill-opacity:.35;'
                                               'stroke:#3d5676;stroke-width:1.2"')


def _studs4(cx: float, cy: float) -> str:
    return "".join(_dot(cx + sx * 22, cy + sy * 28) for sx in (-1, 1) for sy in (-1, 1))


def _shear() -> str:
    cells = []
    clip = '<clipPath id="q{i}"><rect x="0" y="30" width="{w}" height="170"/></clipPath>'
    # toward the bottom edge: from the far row
    cx, cy = 80.0, 112.0
    cone = _path(f"M{cx - 22} {cy - 28}H{cx + 22}L{cx + 200} {cy + 92}H{cx - 200}z", CONE)
    cells.append(clip.format(i=0, w=160) + _front(160, 170, cx, cy)
                 + f'<g clip-path="url(#q0)">{cone}</g>' + _studs4(cx, cy)
                 + _arrow(cx, cy - 8, cx, cy + 34, "s") + _text(cx + 7, cy + 14, "V", "lbl s"))
    # parallel to the side edges of a column
    cx = 60.0
    cone = _path(f"M{cx + 22} {cy - 28}V{cy + 28}L-90 {cy + 190}V{cy - 190}z", CONE)
    cells.append(clip.format(i=1, w=120) + _front(120, 170, cx, cy)
                 + f'<g clip-path="url(#q1)">{cone}</g>' + _studs4(cx, cy)
                 + _arrow(cx, cy - 8, cx, cy + 34, "s") + _text(cx + 7, cy + 14, "V", "lbl s"))
    # torsion of a tab off the centre
    body = _front(120, 170, cx, cy) + _studs4(cx, cy)
    body += _rect(cx + 11, cy - 26, 6, 52, STEEL)
    body += _arrow(cx + 14, cy - 30, cx + 14, cy + 40, "s") + _text(cx + 40, cy + 32, "V",
                                                                       "lbl s")
    for sx, sy, dx in ((-1, -1, 26), (1, -1, 26), (-1, 1, -26), (1, 1, -26)):
        out_x, out_y = cx + sx * 22, cy + sy * 28
        body += _arrow(out_x, out_y, out_x + dx, out_y, "t")
    body += _line(cx, cy + 52, cx + 14, cy + 52, DIM) + _text(cx + 20, cy + 60, "x")
    cells.append(body)
    # pryout, a section
    body = _rect(0, 30, 130, 170, CONCRETE)
    body += ('<clipPath id="q3"><rect x="0" y="30" width="130" height="170"/></clipPath>'
             '<g clip-path="url(#q3)">' + _path("M52 108L130 10V108z", CONE) + "</g>")
    body += _stud(120, 113, 70) + _rect(120, 72, 10, 84, STEEL)
    body += _arrow(142, 92, 142, 134, "s") + _text(149, 118, "V", "lbl s")
    cells.append(body)
    out = ""
    for i, body in enumerate(cells):
        body += _text(0, 226, f"$c{i}", "b") + _text(0, 245, f"$n{i}", "m")
        out += f'<g transform="translate({16 + i * 212},0)">{body}</g>'
    return _svg(860, 280, out)


def _tolerance() -> str:
    s = 1.5
    cx, cy = 170.0, 150.0
    w, h, tx, ty = 68 * s, 84 * s, 16.0, 16.0
    out = _rect(20, 30, 300, 230, CONCRETE)
    out += _rect(cx - w / 2, cy - h / 2, w, h, 'style="fill:none;stroke:#5b6670;'
                                            'stroke-dasharray:5 4;stroke-width:1.3"')
    mx, my = cx - tx, cy + ty
    out += _rect(mx - w / 2, my - h / 2, w, h, 'style="fill:#5b7ba6;fill-opacity:.35;'
                                            'stroke:#3d5676;stroke-width:1.4"')
    out += "".join(_dot(mx + sx * 33, my + sy * 42, 6) for sx in (-1, 1) for sy in (-1, 1))
    out += _rect(cx - 4, cy - 36, 8, 72, STEEL)
    out += _line(cx, 40, cx, 250, 'class="dash"') + _line(mx, my - 8, mx, my + 8, 'class="lt"')
    out += _line(mx - 8, my, mx + 8, my, 'class="lt"')
    out += _line(mx, 226, cx, 226, DIM) + _text(cx + 6, 231, "tol$sx")
    out += _line(290, cy, 290, my, DIM) + _text(276, cy - 8, "tol$sy")
    out += _line(cx, cy, 300, cy, 'class="dash"') + _line(mx, my, 300, my, 'class="dash"')
    out += "".join(_text(350, 62 + i * 26, f"$n{i}", "b" if i == 0 else "lbl") for i in range(6))
    return _svg(800, 300, out)


def _model() -> str:
    face, t = 250.0, 18.0
    out = _rect(40, 26, face - 40, 280, CONCRETE)
    for x in (40, 92, 144, 196):  # the mesh of the concrete
        out += _line(x, 26, x, 306, 'class="dash"')
    for y in (26, 66, 106, 146, 186, 226, 266, 306):
        out += _line(40, y, face, y, 'class="dash"')
    out += _line(40, 18, face, 18, 'stroke="#404040" stroke-width="3"')
    out += _line(40, 314, face, 314, 'stroke="#404040" stroke-width="3"')
    for y in (110.0, 222.0):
        out += _stud(face - t, y, 110)
        out += _ring(face - t - 16, y)
        out += _text(face - t - 16, y + 4, "2", "m", "middle")
        out += _ring(face - t - 106, y)
        out += _text(face - t - 106, y + 4, "1", "m", "middle")
    out += _rect(face - t, 80, t, 172, STEEL)
    for y in (240, 247):
        out += _arrow(face - t - 26, y, face - t, y, "c")
    out += _ring(face - t - 38, 244)
    out += _text(face - t - 38, 248, "3", "m", "middle")
    out += _rect(face + 12, 80, 150, 8, 'class="flg"') + _rect(face + 12, 246, 150, 8,
                                                             'class="flg"')
    out += _rect(face + 12, 88, 150, 158, 'class="web"') + _rect(face, 116, 72, 100,
                                                                'class="plate"')
    out += "".join(f'<circle class="hole" cx="{face + 48}" cy="{y}" r="5"/>'
                   for y in (138, 166, 194))
    for i in range(7):
        out += _text(446, 70 + 32 * i, f"$n{i}", "b" if i == 0 else "m")
    return _svg(850, 356, out)


FIGURES = {"fuerzas": Template(_forces()), "traccion": Template(_tension()),
           "corte": Template(_shear()), "tolerancia": Template(_tolerance()),
           "modelo": Template(_model())}

TEXTS = {
    "es": {
        "fuerzas": {
            "c0": "La viga en la placa simple", "c1": "Lo que llega a los pernos de cabeza",
            "legend": "Elevación. Rojo: tracción de los pernos; azul: compresión del concreto; "
                      "verde: corte. Esquemas propios, sin escala."},
        "traccion": {
            "edge": "borde",
            "c0": "Acero", "n0": "se rompe el perno",
            "c1": "Cono de concreto", "n1": "35°, desde la cabeza",
            "c2": "Extracción", "n2": "se aplasta bajo la cabeza",
            "c3": "Descascaramiento", "n3": "cerca de un borde",
            "legend": "Corte por un perno en tracción. Esquemas propios, sin escala."},
        "corte": {
            "c0": "Hacia el borde", "n0": "desde la fila más lejana",
            "c1": "Paralelo al borde", "n1": "hacia el lado de la columna",
            "c2": "Torsión", "n2": "placa simple descentrada",
            "c3": "Palanca trasera", "n3": "el perno gira y rompe atrás",
            "legend": "Los tres primeros, de frente; el último, en corte. Esquemas propios, sin "
                      "escala."},
        "tolerancia": {
            "sx": "_x", "sy": "_y",
            "n0": "La placa se mueve; la viga, no",
            "n1": "Línea de trazos: la placa en su lugar de diseño.",
            "n2": "Azul: la placa donde quedó al colar.",
            "n3": "La placa simple se suelda en la línea de la viga,",
            "n4": "así que queda fuera del centro de los pernos, y",
            "n5": "los pernos pueden quedar más cerca de un borde.",
            "legend": "Vista desde la viga. Esquema propio, sin escala."},
        "modelo": {
            "n0": "Qué une la placa con el concreto",
            "n1": "1. La cabeza jala del concreto; el fuste no se adhiere.",
            "n2": "2. El corte pasa con la ley carga-deslizamiento.",
            "n3": "3. Contacto: la placa solo comprime el concreto.",
            "n4": "La placa embebida, la placa simple y la viga son",
            "n5": "acero elastoplástico; el concreto es elástico.",
            "n6": "Líneas gruesas: donde sigue el muro (fijas).",
            "legend": "Corte vertical del modelo. Esquema propio, sin escala."},
    },
    "en": {
        "fuerzas": {
            "c0": "The beam on the shear tab", "c1": "What reaches the headed studs",
            "legend": "Elevation. Red: tension of the studs; blue: compression of the concrete; "
                      "green: shear. The program's own sketches, not to scale."},
        "traccion": {
            "edge": "edge",
            "c0": "Steel", "n0": "the stud breaks",
            "c1": "Concrete breakout", "n1": "35°, from the head",
            "c2": "Pullout", "n2": "crushing under the head",
            "c3": "Side-face blowout", "n3": "near an edge",
            "legend": "Section through a stud in tension. The program's own sketches, not to "
                      "scale."},
        "corte": {
            "c0": "Toward the edge", "n0": "from the farthest row",
            "c1": "Parallel to the edge", "n1": "toward the side of the column",
            "c2": "Torsion", "n2": "shear tab off the centre",
            "c3": "Pryout", "n3": "the stud turns, breaks behind",
            "legend": "The first three from the front; the last one is a section. The program's "
                      "own sketches, not to scale."},
        "tolerancia": {
            "sx": "_x", "sy": "_y",
            "n0": "The plate moves; the beam does not",
            "n1": "Dashed line: the plate in its design place.",
            "n2": "Blue: the plate where it ended after the pour.",
            "n3": "The shear tab is welded on the line of the beam,",
            "n4": "so it is off the centre of the studs, and the",
            "n5": "studs may be closer to an edge.",
            "legend": "Seen from the beam. The program's own sketch, not to scale."},
        "modelo": {
            "n0": "What joins the plate to the concrete",
            "n1": "1. The head pulls on the concrete; the shank does not bond.",
            "n2": "2. The shear passes with the load-slip law.",
            "n3": "3. Contact: the plate only presses on the concrete.",
            "n4": "The embedded plate, the shear tab and the beam are",
            "n5": "elastic-plastic steel; the concrete is elastic.",
            "n6": "Thick lines: where the wall goes on (fixed).",
            "legend": "Vertical section of the model. The program's own sketch, not to scale."},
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
                path = OUT / lang / f"pe_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
