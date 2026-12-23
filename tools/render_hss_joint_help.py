# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the HSS truss joints.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_hss_joint_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/hj_*.png`` in Spanish and English. The
drawings are the program's own SVG sketches, written here; they are not taken from
AISC or any other source.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from string import Template

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_chevron_help import DIM, _arrow, _line, _text  # noqa: E402
from render_shear_tab_help import DEFS, STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"
CHORD = 'style="fill:#a9bccf;stroke:#4f6f93;stroke-width:1.4"'
BRANCH = 'style="fill:#b9cba3;stroke:#5f7a3f;stroke-width:1.4"'
RED = 'style="fill:none;stroke:#c0392b;stroke-width:2.4"'


def _chord(x0: float, x1: float, top: float, h: float) -> str:
    return f'<rect x="{x0}" y="{top}" width="{x1 - x0}" height="{h}" {CHORD}/>'


def _unit(angle: float, lean: int, up: int = 1) -> tuple[float, float]:
    a = math.radians(angle)
    return lean * math.cos(a), -up * math.sin(a)


def _branch(x: float, y: float, angle: float, lean: int, h: float, length: float,
            up: int = 1) -> str:
    """Branch with the centre of its foot at (x, y) on a horizontal face."""
    dx, dy = _unit(angle, lean, up)
    pts = []
    for a, far in ((-h / 2, False), (-h / 2, True), (h / 2, True), (h / 2, False)):
        s = length if far else -a * dx / dy
        pts.append(f"{x - a * dy + s * dx:.1f} {y + a * dx + s * dy:.1f}")
    return f'<path d="M{"L".join(pts)}z" {BRANCH}/>'


def _force(x: float, y: float, angle: float, lean: int, start: float, kind: str,
           up: int = 1, size: float = 44.0) -> str:
    """Force at the end of a branch: away from the joint in tension, towards it otherwise."""
    dx, dy = _unit(angle, lean, up)
    near = (x + (start + 6) * dx, y + (start + 6) * dy)
    far = (x + (start + 6 + size) * dx, y + (start + 6 + size) * dy)
    return _arrow(*near, *far, "t") if kind == "t" else _arrow(*far, *near, "c")


def _svg(width: int, height: int, body: str) -> str:
    return (f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">{DEFS}{body}'
            + _text(14, height - 12, "$legend", "m") + "</svg>")


def _configurations() -> str:
    top, h, b = 122.0, 40.0, 26.0
    joints = (
        ([(105, 60, 1, 1)], None), ([(105 + 20, 45, 1, 1), (105 - 20, 45, -1, -1)], None),
        ([(74, 45, -1, 1), (136, 45, 1, 1)], None), ([(92, 45, -1, 1), (118, 45, 1, 1)], 1))
    out = ""
    for i, (members, _) in enumerate(joints):
        body = ""
        for x, angle, lean, up in members:
            body += _branch(x, top if up > 0 else top + h, angle, lean, b, 92 if up > 0 else 70, up)
        body += _chord(10, 200, top, h)
        out += (f'<g transform="translate({8 + i * 212},0)">{body}' + _text(10, 250, f"$c{i}", "b")
                + _text(10, 270, f"$n{i}", "m") + "</g>")
    return _svg(860, 308, out)


def _geometry() -> str:
    out = ""
    # K with gap
    top, h, b = 170.0, 80.0, 48.0
    axis, half = top + h / 2, b / 2 * math.sqrt(2)
    x1, x2 = 145.0, 283.0
    cross = (x1 + x2) / 2
    ycross = top + (x2 - x1) / 2
    out += _branch(x1, top, 45, -1, b, 150) + _branch(x2, top, 45, 1, b, 150)
    out += _chord(20, 408, top, h) + _line(14, axis, 414, axis, 'class="dash"')
    for x, lean in ((x1, -1), (x2, 1)):
        out += _line(x + lean * 118, top - 118, cross, ycross, 'class="dash"')
    out += f'<circle cx="{cross}" cy="{ycross}" r="4"/>'
    out += _line(cross - 28, axis, cross - 28, ycross, DIM) + _text(cross - 42, axis + 19, "e")
    y = top - 12
    out += _line(x1 + half, y, x2 - half, y, DIM) + _text(cross - 4, y - 7, "g")
    out += f'<path class="dash" d="M{x2 + 78} {top}A78 78 0 0 0 {x2 + 55} {top - 55}"/>'
    out += _text(x2 + 80, top - 26, "θ")
    out += _line(28, top, 28, top + h, DIM) + _text(34, axis - 6, "H")
    out += _text(x1 - 112, top - 76, "1", "b") + _text(x2 + 104, top - 76, "2", "b")
    out += _text(20, 24, "$c0", "b")
    # K overlapped, the right branch on the left one
    ox = 440.0
    x1, x2 = ox + 178, ox + 178 + half
    out += _branch(x2, top, 45, 1, b, 150) + _branch(x1, top, 45, -1, b, 150)
    out += _chord(ox + 10, ox + 398, top, h) + _line(ox + 4, axis, ox + 404, axis, 'class="dash"')
    cross, ycross = (x1 + x2) / 2, top + (x2 - x1) / 2
    for x, lean in ((x1, -1), (x2, 1)):
        out += _line(x + lean * 118, top - 118, cross, ycross, 'class="dash"')
    out += f'<circle cx="{cross}" cy="{ycross}" r="4"/>'
    out += _line(cross, ycross, cross + 44, ycross, 'class="dim"')
    out += _line(cross + 38, ycross, cross + 38, axis, DIM) + _text(cross + 44, axis - 5, "−e")
    y = top + 16 + h
    out += _line(x2 - half, y, x2 + half, y, DIM) + _text(x2 + half + 6, y + 5, "p")
    out += _line(x2 - half, y + 20, x1 + half, y + 20, DIM) + _text(x1 + half + 6, y + 26, "q")
    for x, d in ((x2 - half, 20), (x1 + half, 20), (x2 + half, 0)):
        out += _line(x, top + 4, x, y + d + 4, 'class="dim" stroke-dasharray="2 3"')
    out += _text(ox + 20, 24, "$c1", "b") + _text(ox + 140, 24, "$ov")
    return _svg(860, 334, out)


def _signs() -> str:
    top, h, b, face = 200.0, 70.0, 44.0, 200.0
    x1, x2 = 190.0, 320.0
    out = _branch(x1, top, 50, -1, b, 120) + _branch(x2, top, 50, 1, b, 120)
    out += _chord(110, 400, top, h)
    out += _force(x1, face, 50, -1, 120, "t") + _text(38, 78, "N1 (+)", "lbl t")
    out += _force(x2, face, 50, 1, 120, "t") + _text(432, 78, "N2 (+)", "lbl t")
    y = top + h / 2
    out += _arrow(104, y, 58, y, "t") + _text(44, y - 10, "N0 (+)", "lbl t")
    out += _arrow(100, y + 58, 100, y + 14, "s") + _text(64, y + 74, "V0 (+)", "lbl s")
    out += (f'<path class="lv" d="M46 {y + 34}A36 36 0 0 1 46 {y - 34}" marker-end="url(#av)"/>'
            + _text(4, y + 52, "M0 (+)"))
    mid = (x1 + x2) / 2
    out += _arrow(mid, top + h + 4, mid, top + h + 48, "t") + _text(mid + 8, top + h + 42,
                                                                   "F0 (+)", "lbl t")
    out += _arrow(406, y, 452, y, "t") + _text(412, y - 10, "$right", "lbl t")
    # T with moments
    x = 640.0
    out += _branch(x, top, 90, 1, b, 110) + _chord(540, 740, top, h)
    out += (f'<path class="lv" d="M{x + 40} {top - 116}A40 40 0 0 0 {x - 40} {top - 116}" '
            'marker-end="url(#av)"/>') + _text(x + 48, top - 112, "$ip")
    out += _text(540, top + h + 28, "$mop") + _text(540, top + h + 48, "$mop2")
    out += _text(20, 24, "$c0", "b") + _text(540, 24, "$c1", "b")
    return _svg(860, 370, out)


def _split() -> str:
    top, h, b = 150.0, 48.0, 30.0
    out = ""
    for i in range(3):
        ox = 10 + i * 284
        body = ""
        if i == 0:
            body += _branch(92, top, 45, -1, b, 90) + _branch(172, top, 45, 1, b, 90)
            body += _chord(16, 250, top, h)
            body += _force(92, top, 45, -1, 90, "c") + _force(172, top, 45, 1, 90, "t")
            body += _arrow(112, top - 6, 152, top - 6, "v")
        else:
            body += _branch(118, top, 45, 1, b, 90) + _chord(16, 250, top, h)
            body += _force(118, top, 45, 1, 90, "c")
        if i == 1:
            for x, way in ((34, -1), (232, -1)):
                body += _arrow(x, top + h / 2 + 20, x, top + h / 2 + 20 * way, "s")
        if i == 2:
            body += _arrow(118, top + h + 48, 118, top + h + 5, "c")
            body += _line(118, top + 4, 118, top + h - 4, 'class="lf" stroke-dasharray="5 4"')
        out += (f'<g transform="translate({ox},0)">{body}' + _text(16, 24, f"$c{i}", "b")
                + _text(16, 276, f"$n{i}") + _text(16, 296, f"$m{i}", "m") + "</g>")
    return _svg(860, 336, out)


def _tube(x: float, y: float, w: float, t: float) -> str:
    return (f'<path fill-rule="evenodd" d="M{x} {y}h{w}v{w}h-{w}z M{x + t} {y + t}v{w - 2 * t}'
            f'h{w - 2 * t}v-{w - 2 * t}z" {CHORD}/>')


def _walls(x0: float, x1: float, y: float, height: float, t: float) -> str:
    return "".join(f'<rect x="{x}" y="{y - height}" width="{t}" height="{height}" {BRANCH}/>'
                   for x in (x0, x1 - t))


def _modes() -> str:
    top, w, t, x = 120.0, 110.0, 8.0, 48.0
    cells = []
    # plastification of the face
    body = _tube(x, top, w, t) + _walls(x + 28, x + 82, top, 60, 6)
    body += f'<path d="M{x + 3} {top + 4}Q{x + 24} {top + 6} {x + 32} {top + 24}H{x + 78}' \
            f'Q{x + 86} {top + 6} {x + w - 3} {top + 4}" {RED} stroke-dasharray="6 3"/>'
    cells.append(body + _arrow(x + 55, top - 88, x + 55, top - 30, "c"))
    # punching
    body = _tube(x, top, w, t) + _walls(x + 28, x + 82, top, 60, 6)
    body += "".join(f'<path d="M{u} {top - 3}v{t + 6}" {RED}/>' for u in (x + 26, x + 84))
    cells.append(body + _arrow(x + 55, top - 30, x + 55, top - 88, "t"))
    # sidewalls
    body = _tube(x, top, w, t) + _walls(x, x + w, top, 60, 6)
    for u, way in ((x + 4, -1), (x + w - 4, 1)):
        body += f'<path d="M{u} {top + 4}Q{u + way * 34} {top + w / 2} {u} {top + w - 4}" {RED} ' \
                'stroke-dasharray="6 3"/>'
    cells.append(body + _arrow(x + 55, top - 88, x + 55, top - 30, "c"))
    # uneven stress in the wall of the branch across the chord
    body = _tube(x, top, w, t) + f'<rect x="{x + 14}" y="{top - 60}" width="82" height="60" ' \
                                 f"{BRANCH}/>"
    for u, size in ((18, 44), (28, 26), (41, 12), (55, 8), (69, 12), (82, 26), (92, 44)):
        body += _arrow(x + u, top - 2, x + u, top - 2 - size, "t")
    cells.append(body)
    out = "".join(f'<g transform="translate({6 + i * 212},0)">{c}' + _text(10, 24, f"$c{i}", "b")
                  + _text(10, 256, f"$n{i}") + _text(10, 275, f"$m{i}") + "</g>"
                  for i, c in enumerate(cells))
    return _svg(860, 312, out)


def _indentation() -> str:
    # the deformed chord: its face sinks and its side walls bow out
    x, top, w, sunk = 70.0, 130.0, 150.0, 30.0
    left, right, low = x, x + w, top + w
    foot = top + sunk
    out = (f'<path d="M{left} {top}Q{left - 16} {top + w / 2} {left} {low}H{right}'
           f'Q{right + 16} {top + w / 2} {right} {top}Q{right - 12} {top - 4} {right - 38} {foot}'
           f'H{left + 38}Q{left + 12} {top - 4} {left} {top}z" '
           'style="fill:none;stroke:#4f6f93;stroke-width:8;stroke-linejoin:round"/>')
    out += _walls(left + 38, right - 38, foot - 3, 74, 7)
    out += _line(left - 46, top, right + 60, top, 'class="dash"')
    out += _line(right - 34, foot, right + 60, foot, 'class="dash"')
    out += _line(right + 46, top, right + 46, foot, DIM) + _text(right + 54, foot - 8, "δ")
    middle = top + w / 2
    out += _line(left - 46, middle, right + 40, middle, 'class="dash"')
    out += "".join(f'<circle cx="{u}" cy="{middle}" r="4"/>' for u in (left - 8, right + 8))
    out += _text(right + 30, middle + 22, "$middle")
    out += _line(left, low + 18, right, low + 18, DIM) + _text(x + w / 2 - 5, low + 36, "B")
    centre = x + w / 2
    out += _arrow(centre, 34, centre, 84, "c") + _text(10, 24, "$c0", "b")
    # the curve with its marks
    x0, y0 = 480.0, 290.0
    out += _line(x0, y0, x0 + 340, y0, 'class="dim"') + _line(x0, y0, x0, 60, 'class="dim"')
    out += (f'<path d="M{x0} {y0}L{x0 + 34} {y0 - 120}Q{x0 + 52} {y0 - 172} {x0 + 130} '
            f'{y0 - 188}T{x0 + 330} {y0 - 212}" style="fill:none;stroke:#1f5fa8;'
            'stroke-width:2.6"/>')
    for u, h, colour, name in ((70, 169, "#2e9e4f", "1 %"), (210, 199, "#d03040", "3 %")):
        out += _line(x0 + u, y0, x0 + u, y0 - h, 'class="dash"')
        out += f'<circle cx="{x0 + u}" cy="{y0 - h}" r="6" style="fill:{colour}"/>'
        out += _text(x0 + u - 12, y0 + 19, name)
    out += _text(x0 + 286, y0 + 19, "δ / B") + _text(x0 + 10, 56, "$force")
    out += _text(x0 + 82, y0 - 132, "$service") + _text(x0 + 222, y0 - 164, "$limit")
    return _svg(860, 344, out + _text(x0 - 20, 24, "$c1", "b"))


FIGURES = {name: Template(draw()) for name, draw in (
    ("configuraciones", _configurations), ("geometria", _geometry), ("signos", _signs),
    ("reparto", _split), ("estados", _modes),
    ("indentacion", _indentation))}

TEXTS = {
    "es": {
        "configuraciones": {
            "c0": "T o Y", "n0": "una diagonal (T si θ = 90°)",
            "c1": "X", "n1": "una en cada cara",
            "c2": "K con separación", "n2": "N si una va a 90°",
            "c3": "K con traslape", "n3": "una soldada sobre la otra",
            "legend": "Elevación en el plano de la armadura. Esquemas propios, sin escala."},
        "geometria": {
            "c0": "Con separación", "c1": "Con traslape", "ov": "O_v = 100 q / p",
            "legend": "e va del eje del cordón al cruce de los ejes de las diagonales: positiva "
                      "hacia el lado sin diagonales. Esquemas propios, sin escala."},
        "signos": {
            "c0": "Fuerzas positivas", "c1": "Momentos en la diagonal (T, Y y X)",
            "right": "N der.", "ip": "M plano (+)",
            "mop": "M fuera: gira alrededor del eje", "mop2": "del cordón",
            "legend": "Rojo: tracción; verde: cortante. El lado derecho del cordón sale del "
                      "equilibrio. Esquemas propios."},
        "reparto": {
            "c0": "Como K", "n0": "Se equilibra en la misma cara",
            "m0": "una diagonal empuja y la otra tira",
            "c1": "Como Y", "n1": "La toma el corte del cordón", "m1": "la cara no la equilibra",
            "c2": "Como X", "n2": "Pasa a la cara opuesta", "m2": "por las paredes del cordón",
            "legend": "Destino de la componente perpendicular al cordón. Azul: compresión; rojo: "
                      "tracción; verde: cortante. Esquemas propios."},
        "estados": {
            "c0": "Plastificación", "n0": "La cara del cordón", "m0": "se dobla",
            "c1": "Punzonado", "n1": "La diagonal corta", "m1": "la cara a su alrededor",
            "c2": "Paredes laterales", "n2": "Con β cerca de 1: fluyen,", "m2": "se aplastan o "
                                                                              "pandean",
            "c3": "Fluencia local", "n3": "La pared de la diagonal", "m3": "trabaja en los bordes",
            "legend": "Corte transversal del cordón. Esquemas propios, sin escala."},
        "indentacion": {
            "c0": "Indentación δ de la cara", "c1": "Curva fuerza-indentación",
            "middle": "centro de las paredes", "force": "Fuerza de la diagonal",
            "service": "servicio", "limit": "límite",
            "legend": "Izquierda: corte del cordón, con la deformación exagerada. Esquemas "
                      "propios, sin escala."},
    },
    "en": {
        "configuraciones": {
            "c0": "T or Y", "n0": "one branch (T if θ = 90°)",
            "c1": "X", "n1": "one on each face",
            "c2": "Gapped K", "n2": "N if one is at 90°",
            "c3": "Overlapped K", "n3": "one welded on the other",
            "legend": "Elevation in the plane of the truss. The program's own sketches, not to "
                      "scale."},
        "geometria": {
            "c0": "With a gap", "c1": "Overlapped", "ov": "O_v = 100 q / p",
            "legend": "e goes from the axis of the chord to the crossing of the axes of the "
                      "branches: positive away from the branches. Not to scale."},
        "signos": {
            "c0": "Positive forces", "c1": "Moments in the branch (T, Y and X)",
            "right": "N right", "ip": "M in-plane (+)",
            "mop": "M out-of-plane: turns about", "mop2": "the axis of the chord",
            "legend": "Red: tension; green: shear. The right side of the chord comes from "
                      "equilibrium. The program's own sketches."},
        "reparto": {
            "c0": "As K", "n0": "Balanced on the same face",
            "m0": "one branch pushes and the other pulls",
            "c1": "As Y", "n1": "Taken by shear in the chord", "m1": "the face does not balance it",
            "c2": "As X", "n2": "Goes to the opposite face", "m2": "through the chord walls",
            "legend": "Path of the component normal to the chord. Blue: compression; red: "
                      "tension; green: shear. The program's own sketches."},
        "estados": {
            "c0": "Plastification", "n0": "The face of the chord", "m0": "bends",
            "c1": "Punching", "n1": "The branch shears", "m1": "the face around it",
            "c2": "Sidewalls", "n2": "With β near 1 they yield,", "m2": "cripple or buckle",
            "c3": "Local yielding", "n3": "The wall of the branch", "m3": "works at its edges",
            "legend": "Cross-section of the chord. The program's own sketches, not to scale."},
        "indentacion": {
            "c0": "Indentation δ of the face", "c1": "Force-indentation curve",
            "middle": "middle of the walls", "force": "Force of the branch",
            "service": "service", "limit": "limit",
            "legend": "Left: section of the chord, with its deformation exaggerated. The "
                      "program's own sketches, not to scale."},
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
                path = OUT / lang / f"hj_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
