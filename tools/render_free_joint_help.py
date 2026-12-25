# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the free joint.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_free_joint_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/fl_*.png`` in Spanish and English. The drawings are
the program's own; the curves come from the laws that the model uses.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from string import Template

from openfemconex.free_joint.shapes import profile_of

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_chevron_help import DIM, _arrow, _line, _text  # noqa: E402
from render_shear_tab_help import DEFS, STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"
PLATE = 'style="fill:#f0d9b8;stroke:#a8763a;stroke-width:1.4"'
BLOCK = 'style="fill:#e58f82;fill-opacity:.55;stroke:none"'
RED = 'style="fill:none;stroke:#c0392b;stroke-width:2.8"'
BLUE = 'style="fill:none;stroke:#1f6fb2;stroke-width:2.8"'
AXIS = 'style="fill:none;stroke:#444;stroke-width:1.2"'
GUIDE = 'style="fill:none;stroke:#777;stroke-width:1.1;stroke-dasharray:5 4"'
HOLE = 'style="fill:#fff;stroke:#555;stroke-width:1.2"'
WELD = 'style="fill:none;stroke:#1c2227;stroke-width:5"'


def _svg(width: int, height: int, body: str) -> str:
    return (f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">{DEFS}{body}'
            + _text(14, height - 12, "$legend", "m") + "</svg>")


def _poly(points, style: str, close: bool = True) -> str:
    d = "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    return f'<path d="M{d}{"z" if close else ""}" {style}/>'


def _rect(x: float, y: float, w: float, h: float, style: str) -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" {style}/>'


def _circle(x: float, y: float, r: float, style: str) -> str:
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" {style}/>'


def _axes(x: float, y: float, w: float, h: float) -> str:
    return _poly([(x, y - h), (x, y), (x + w, y)], AXIS, False)


def checks() -> str:
    """The laws of bolts and fillets with their limits, and the circle of the average strain."""
    w, h, y = 200.0, 140.0, 225.0
    out = []
    x = 50.0  # bolt: R = R_ult (1 − e^(−10Δ))^0.55, Δ in inches
    sx = w / 0.40
    curve = [(x + sx * d, y - 0.85 * h * (1 - math.exp(-10 * d)) ** 0.55)
             for d in (0.34 * (k / 60) ** 2 for k in range(61))]
    end = curve[-1]
    out += [_text(x - 30, 30, "$bolt", "b"), _axes(x, y, w, h), _poly(curve, BLUE, False),
            _line(end[0], y, *end, GUIDE), _circle(*end, 4.5, 'fill="#c0392b"'),
            _text(end[0] - 22, y + 18, "8.6 mm"), _text(x - 30, y - h - 8, "$force"),
            _text(x + 4, y + 18, "$slip"),
            _text(x + 30, y - 45, "$bolt_note"), _text(x + 30, y - 28, "$bolt_note2")]
    x = 330.0  # fillets at 0° and 90°: R(p) = [p (1.9 − 0.9 p)]^0.3 (1 + 0.5 sin^1.5 θ)
    leg = 0.25
    sx = w / (0.20 * leg)
    for theta, style, name in ((0.0, BLUE, "0°"), (90.0, RED, "90°")):
        dm, du = 0.209 * (theta + 2) ** -0.32 * leg, min(1.087 * (theta + 6) ** -0.65, 0.17) * leg
        top = 1 + 0.5 * math.sin(math.radians(theta)) ** 1.5
        curve = []
        for k in range(61):
            d = du * (k / 60) ** 2
            p = d / dm
            curve.append((x + sx * d, y - 0.6 * h * top * max(p * (1.9 - 0.9 * p), 0.0) ** 0.3))
        out += [_poly(curve, style, False), _circle(*curve[-1], 4.5, 'fill="#c0392b"'),
                _text(curve[-1][0] + 8, curve[-1][1] + 4, name)]
    out += [_text(x - 30, 30, "$weld", "b"), _axes(x, y, w, h), _text(x - 30, y - h - 8, "$force"),
            _text(x + 4, y + 18, "$stretch"), _text(x + 62, y - 30, "$weld_note")]
    x = 610.0  # strain averaged in a circle
    out += [_text(x - 10, 30, "$strain", "b"), _rect(x, y - h + 6, 190, h - 6, PLATE)]
    for k in range(1, 8):
        out.append(_line(x + 190 * k / 8, y - h + 6, x + 190 * k / 8, y,
                         'style="stroke:#d5b98f;stroke-width:1"'))
    for k in range(1, 6):
        out.append(_line(x, y - (h - 6) * k / 6, x + 190, y - (h - 6) * k / 6,
                         'style="stroke:#d5b98f;stroke-width:1"'))
    cx, cy = x + 95, y - (h - 6) / 2
    out += [_rect(cx, cy - 22.3, 23.75, 22.3, 'style="fill:#c0392b;fill-opacity:.8"'),
            _circle(cx + 12, cy - 11, 44, 'style="fill:#e58f82;fill-opacity:.45;stroke:#c0392b;'
                                          'stroke-width:2"'),
            _line(cx + 12, cy - 11, cx + 56, cy - 11, DIM), _text(cx + 14, cy - 15, "12.5 mm"),
            _text(x, y + 18, "$strain_note")]
    return _svg(840, 290, "".join(out))


def block() -> str:
    """Block shear, Whitmore section and net shear section of a grid of bolts."""
    out = []
    rows = [(i, j) for i in range(3) for j in range(2)]

    def holes(x: float, y: float, dx: float, dy: float, cells) -> str:
        return "".join(_circle(x + dx * i, y + dy * j, 7, HOLE) for i, j in cells)

    x, y = 40.0, 70.0  # block shear: the force goes to the free edge on the right
    out += [_text(x - 10, 30, "$block", "b"), _rect(x, y, 200, 130, PLATE),
            _rect(x + 60, y + 35, 140, 60, BLOCK), holes(x + 60, y + 35, 45, 60, rows),
            _poly([(x + 60, y + 35), (x + 200, y + 35)], BLUE, False),
            _poly([(x + 60, y + 95), (x + 200, y + 95)], BLUE, False),
            _poly([(x + 60, y + 35), (x + 60, y + 95)], RED, False),
            _arrow(x + 200, y + 65, x + 234, y + 65, "v"),
            _text(x + 95, y + 20, "$shear_line"), _text(x + 8, y + 70, "$tension_line")]
    x = 330.0  # Whitmore: the plate continues to the right, the force pulls to the left
    out += [_text(x - 10, 30, "$whitmore", "b"), _rect(x, y - 10, 190, 150, PLATE),
            holes(x + 35, y + 35, 45, 60, rows)]
    reach = 90 * math.tan(math.radians(30))
    out += [_line(x + 35, y + 35, x + 125, y + 35 - reach, GUIDE.replace("#777", "#1f6fb2")),
            _line(x + 35, y + 95, x + 125, y + 95 + reach, GUIDE.replace("#777", "#1f6fb2")),
            _poly([(x + 125, y + 35 - min(reach, 45)), (x + 125, y + 95 + min(reach, 45))], RED,
                  False), _arrow(x, y + 65, x - 30, y + 65, "v"), _text(x + 40, y + 10, "30°"),
            _text(x + 134, y + 70, "$net")]
    x = 610.0  # net shear: plate welded at its left edge, force downwards
    column = [(0, j) for j in range(3)]
    out += [_text(x - 10, 30, "$net_shear", "b"), _rect(x + 20, y - 10, 110, 150, PLATE),
            _line(x + 20, y - 10, x + 20, y + 140, WELD), holes(x + 85, y + 20, 0, 45, column),
            _poly([(x + 85, y - 10), (x + 85, y + 140)], BLUE, False),
            _arrow(x + 160, y + 20, x + 160, y + 90, "v"), _text(x - 12, y + 160, "$welded")]
    return _svg(840, 290, "".join(out))


def shapes() -> str:
    """Walls, axes and back of each shape, from the profiles of the model."""
    out, y = [], 150.0
    names = {"W12X50": ("$w", {"top": ("$zp", 0, -10), "web": ("$web", 12, 34),
                               "bottom": ("$zn", 0, 20)}),
             "HSS7X5X1/2": ("$hss", {"face_zp": ("$zp", 0, -10), "face_zn": ("$zn", 0, 20),
                                     "face_yp": ("$yp", 12, 34), "face_yn": ("$yn", -12, 34)}),
             "C10X30": ("$c", {"top": ("$zp", 14, -10), "web": ("$web", -12, 34),
                               "bottom": ("$zn", 14, 20)}),
             "L6X4X1/2": ("$l", {"leg_z": ("$lz", 12, -30), "leg_y": ("$ly", 14, 20)}),
             "2L6X4X1/2LLBB": ("$ll", {"leg_z1": ("$lz1", 12, -30), "leg_y1": ("$ly1", 22, 20),
                                   "leg_z2": ("$lz2", -12, -30), "leg_y2": ("$ly2", -22, 20)})}
    for (label, (title, parts)), x in zip(names.items(), (75, 235, 385, 530, 705), strict=True):
        p = profile_of(label, 12.0 if title == "$ll" else 0.0)
        s = 105 / p.depth if title in ("$w", "$c") else 0.62
        if title != "$ll":
            out.append(_text(x - 55, 30, title, "b"))
        else:
            out.append(_text(x - 75, 30, title, "b"))
        for w in p.walls:
            b, h = (w.thickness, w.width) if w.way == "z" else (w.width, w.thickness)
            out.append(_rect(x + s * (w.y - b / 2), y - s * (w.z + h / 2), s * b, s * h, PLATE))
        for part, (text, dx, dy) in parts.items():
            w = p.wall(part)
            side = 0.0 if w.way == "y" else (s * w.thickness / 2) * (1 if dx > 0 else -1)
            anchor = "middle" if w.way == "y" else "start" if dx > 0 else "end"
            at = 0.0 if w.way == "y" else dy
            row = (y - s * w.z + (dy if w.way == "y" else 0)) + at
            out.append(_text(x + s * w.y + side + (dx if w.way == "z" else dx), row, text)
                       .replace("<text ", f'<text text-anchor="{anchor}" '))
        out += [_circle(x, y, 3.5, 'fill="#1f6fb2"'),
                _arrow(x, y, x + 34, y, "v"), _arrow(x, y, x, y - 34, "v")]
        if title in ("$c", "$l", "$ll"):
            out.append(_circle(x + s * p.back[0], y - s * p.back[1], 4.5, 'fill="#c0392b"'))
    return _svg(840, 270, "".join(out))


def own_shapes() -> str:
    """The sizes of the sections that are not in the catalogue."""
    out = []
    marks = {
        "PI200X110X14X160X20X10": ("$plates", "d", {"top": ("b_1", "t_1"), "bottom": ("b_2", "t_2"),
                                                     "web": ("", "t_w")}),
        "BOX190X140X16X11": ("$box", "d", {"face_zn": ("b", "t_1"), "face_yp": ("", "t_2")}),
        "RHS190X110X9": ("$tube", "d", {"face_zn": ("b", ""), "face_yp": ("", "t")}),
        "CHS150X10": ("$round", "", {}),
        "U190X90X14X10": ("$channel", "d", {"bottom": ("b_f", "t_f"), "web": ("", "t_w")}),
        "L160X110X12mm": ("$angle", "a", {"leg_y": ("b", ""), "leg_z": ("", "t")}),
        "T170X150X14X11": ("$tee", "d", {"flange": ("b_f", "t_f"), "stem": ("", "t_w")})}
    y, s = 150.0, 0.55
    for k, (label, (title, high, parts)) in enumerate(marks.items()):
        p, x = profile_of(label), 72.0 + 120 * k
        out.append(_text(x, 30, title, "b").replace("<text ", '<text text-anchor="middle" '))
        if p.kind == "O":
            t = 10.0
            out += [_circle(x, y, s * p.depth / 2, PLATE),
                    _circle(x, y, s * (p.depth / 2 - t), HOLE),
                    _line(x - s * 75, y + 62, x + s * 75, y + 62, DIM), _text(x - 4, y + 78, "D"),
                    _text(x + 32, y - 34, "t")]
            continue
        low = min(w.z - (w.width if w.way == "z" else w.thickness) / 2 for w in p.walls)
        left = min(w.y - (w.width if w.way == "y" else w.thickness) / 2 for w in p.walls)
        dx, dz = -left - p.width / 2, -low - p.depth / 2  # centred in its column

        def at(v: float, z: float, x=x, dx=dx, dz=dz) -> tuple[float, float]:
            return x + s * (v + dx), y - s * (z + dz)

        for w in p.walls:
            b, h = (w.thickness, w.width) if w.way == "z" else (w.width, w.thickness)
            out.append(_rect(*at(w.y - b / 2, w.z + h / 2), s * b, s * h, PLATE))
        out += [_line(x - s * p.width / 2 - 9, y - s * p.depth / 2, x - s * p.width / 2 - 9,
                      y + s * p.depth / 2, DIM), _text(x - s * p.width / 2 - 20, y + 4, high)]
        for part, (wide, thick) in parts.items():
            w = p.wall(part)
            if w.way == "z":
                u, v = at(w.y + w.thickness / 2, w.z)
                out.append(_text(u + 4, v + 4, thick))
                continue
            way = 1 if w.z < 0 else -1  # under the lower wall, over the upper one
            whole = part.startswith("leg")
            half = p.width / 2 if whole else w.width / 2
            u, v = at(w.y - (p.width - w.width) / 2 if whole else w.y, w.z)
            row = v + way * (s * w.thickness / 2 + 9)
            out += [_line(u - s * half, row, u + s * half, row, DIM),
                    _text(u - 5, row + (15 if way > 0 else -6), wide),
                    _text(u + s * half + 3, v + 4, thick)]
    return _svg(870, 270, "".join(out))


def more_shapes() -> str:
    """The tee and the round tube, a groove weld edge to edge and the bolts of a tube."""
    out, x, y = [], 75.0, 145.0
    p = profile_of("WT6X25")
    s = 95 / p.depth
    out.append(_text(x - 55, 30, "$tee", "b"))
    for w in p.walls:
        b, h = (w.thickness, w.width) if w.way == "z" else (w.width, w.thickness)
        out.append(_rect(x + s * (w.y - b / 2), y - s * (w.z + h / 2), s * b, s * h, PLATE))
    stem = p.wall("stem")
    flange = p.wall("flange")
    out += [_text(x + 12, y - s * stem.z - 26, "$stem"),
            _text(x - 10, y - s * flange.z + (-12 if flange.z > stem.z else 22), "$flange"),
            _circle(x, y, 3.5, 'fill="#1f6fb2"'), _arrow(x, y, x + 34, y, "v"),
            _arrow(x, y, x, y - 34, "v")]
    x, n, r = 265.0, 8, 52.0  # round tube: flat faces
    outer, inner = ([(x + k * math.cos(math.pi * (2 * i + 1) / n),
                      y - k * math.sin(math.pi * (2 * i + 1) / n)) for i in range(n)]
                    for k in (r + 5, r - 5))
    out.append(_text(x - 70, 30, "$round", "b"))
    out += [_poly([outer[i], outer[i - 1], inner[i - 1], inner[i]], PLATE) for i in range(n)]
    out += [_circle(x, y, r, GUIDE), _text(x + r + 12, y + 4, "0°"),
            _text(x - 9, y - r - 12, "90°"), _text(x - r - 40, y + 4, "180°"),
            _text(x + 44, y - 46, "45°"),
            _circle(x, y, 3.5, 'fill="#1f6fb2"'), _arrow(x, y, x + 34, y, "v"),
            _arrow(x, y, x, y - 34, "v")]
    x = 420.0  # two edges with a complete and with a partial groove
    out.append(_text(x - 15, 30, "$groove", "b"))
    for top, whole, name in ((68.0, True, "$cjp"), (150.0, False, "$pjp")):
        out += [_rect(x - 10, top, 75, 26, PLATE), _rect(x + 65, top, 75, 26, PLATE)]
        points = [(x + 52, top), (x + 78, top), (x + 65, top + 26)] if whole else \
            [(x + 56, top), (x + 74, top), (x + 65, top + 15)]
        out += [_poly(points, 'style="fill:#1c2227"'), _text(x - 10, top + 46, name)]
        if not whole:
            out += [_line(x + 84, top, x + 84, top + 15, DIM), _text(x + 90, top + 12, "E")]
    x = 620.0  # a bolt through a tube and a blind one
    out.append(_text(x - 15, 30, "$tube", "b"))
    steel = 'style="fill:#8d979f;stroke:#555;stroke-width:1"'
    for left, through, name in ((x, True, "$through"), (x + 115, False, "$blind")):
        out += [_rect(left, 85, 62, 8, PLATE), _rect(left, 155, 62, 8, PLATE),
                _rect(left, 85, 8, 78, PLATE), _rect(left + 54, 85, 8, 78, PLATE),
                _rect(left - 8, 77, 78, 8, PLATE)]
        out += [_rect(left + 27, 68, 8, 110 if through else 46, steel),
                _rect(left + 21, 68, 20, 9, steel)]
        if through:
            out += [_rect(left - 8, 163, 78, 8, PLATE), _rect(left + 21, 171, 20, 10, steel)]
        else:
            out.append(_poly([(left + 20, 93), (left + 42, 93), (left + 36, 114),
                              (left + 26, 114)], steel))
        out.append(_text(left - 8, 206, name))
    return _svg(840, 270, "".join(out))


def depth() -> str:
    """A beam of variable depth from its side, and a reduced beam section from above."""
    out, x, y = [], 60.0, 80.0
    turn, end, far = (x + 110, y + 130), (x + 290, y + 78), (x + 345, y + 78)
    web = [(x, y), (far[0], y), far, end, turn, (x, turn[1])]
    out += [_text(x - 30, 30, "$taper", "b"), _poly(web, PLATE),
            _rect(x, y - 8, far[0] - x, 8, PLATE),
            _poly([(x, turn[1]), turn, end, far, (far[0], far[1] + 8), (end[0] + 1, end[1] + 8),
                   (turn[0] + 1, turn[1] + 8), (x, turn[1] + 8)], PLATE),
            _line(x, y - 22, x, y + 168, GUIDE), _text(x - 14, y - 28, "$node"),
            _line(x, y + 158, turn[0], y + 158, DIM), _text(x + 34, y + 174, "$start"),
            _line(turn[0], y + 158, end[0], y + 158, DIM), _text(x + 178, y + 174, "$length"),
            _line(*turn, turn[0] + 120, turn[1], GUIDE), _text(turn[0] + 74, turn[1] - 6, "α"),
            _text(x + 20, turn[1] - 10, "1"), _text(x + 196, y + 92, "2"),
            _text(far[0] - 26, far[1] - 8, "3")]
    x, y, a, b, c, half = 520.0, 130.0, 45.0, 150.0, 20.0, 52.0
    r = (4 * c * c + b * b) / (8 * c)
    arc = [(x + a + b * k / 20, c - r + math.sqrt(r * r - (b * k / 20 - b / 2) ** 2))
           for k in range(21)]
    top = [(x, y - half), *((u, y - half + max(d, 0.0)) for u, d in arc), (x + 270, y - half)]
    out += [_text(x - 30, 30, "$rbs", "b"), _rect(x - 26, y - 75, 26, 150, HOLE),
            _poly(top + [(u, 2 * y - v) for u, v in top[::-1]], PLATE),
            _line(x, y, x + 270, y, GUIDE),
            _line(x, y + 72, x + a, y + 72, DIM), _text(x + a / 2 - 4, y + 88, "a"),
            _line(x + a, y + 72, x + a + b, y + 72, DIM), _text(x + a + b / 2 - 4, y + 88, "b"),
            _line(x + a + b / 2, y - half, x + a + b / 2, y - half + c, DIM),
            _text(x + a + b / 2 + 8, y - half + 6, "c")]
    return _svg(840, 290, "".join(out))


def buckling() -> str:
    """The shape that buckles, and what the bow does to the load."""
    out, x, y = [], 60.0, 74.0  # a gusset seen from its edge, flat and with its bow
    out.append(_text(x - 30, 30, "$shape", "b"))
    for dx, bend, style in ((20.0, 0.0, PLATE), (120.0, 26.0, PLATE)):
        mid = [(x + dx + bend * math.sin(math.pi * k / 24), y + 160 * k / 24) for k in range(25)]
        out += [_poly([(a - 4, b) for a, b in mid] + [(a + 4, b) for a, b in mid[::-1]], style),
                _arrow(x + dx, y - 28, x + dx, y - 6, "v"),
                _arrow(x + dx, y + 188, x + dx, y + 166, "v")]
    out += [_line(x + 120, y, x + 120, y + 160, GUIDE),
            _line(x + 120, y + 80, x + 146, y + 80, DIM), _text(x + 156, y + 84, "$bow"),
            _text(x + 2, y + 84, "a").replace("<text ", '<text text-anchor="end" ')]
    w, h, x, y = 250.0, 140.0, 400.0, 225.0  # load against sideways movement
    top = y - 0.80 * h
    curve = []
    for k in range(61):  # elastic growth of a bow, cut by the yielding of its section
        d = w * (k / 60) ** 2
        curve.append((x + d, y - 0.80 * h * d / (d + 34) * math.exp(-d / 330)))
    peak = min(curve, key=lambda p: p[1])
    out += [_text(x - 30, 30, "$curve", "b"), _axes(x, y, w, h),
            _line(x, top, x + w, top, GUIDE), _text(x + w - 96, top - 8, "$critical"),
            _poly([(x, y), (x, top)], RED, False), _text(x + 8, top + 18, "$flat"),
            _poly(curve, BLUE, False), _circle(*peak, 4.5, 'fill="#c0392b"'),
            _text(peak[0] - 20, peak[1] + 24, "$strength"),
            _text(x - 30, y - h - 8, "$load"), _text(x + 4, y + 18, "$side")]
    return _svg(840, 290, "".join(out))


def walls() -> str:
    """Yield lines on the wall of a tube, and the prying of an angle."""
    out, x, y = [], 60.0, 70.0  # wall seen from the front, with the patch in its middle
    cx, cy, B, b, lb = x + 150, y + 65, 130.0, 50.0, 84.0
    reach = B / 2 * math.sqrt(1 - b / B)
    ends = [(cx - lb / 2, cy - b / 2), (cx + lb / 2, cy - b / 2),
            (cx + lb / 2, cy + b / 2), (cx - lb / 2, cy + b / 2)]
    far = [(cx - lb / 2 - reach, cy - B / 2), (cx + lb / 2 + reach, cy - B / 2),
           (cx + lb / 2 + reach, cy + B / 2), (cx - lb / 2 - reach, cy + B / 2)]
    out += [_text(x - 30, 30, "$wall", "b"), _rect(x - 30, y, 360, B, PLATE)]
    out += [_line(*p, *q, RED) for p, q in zip(ends, far, strict=True)]
    out += [_poly(far, RED), _poly(ends, 'style="fill:#e58f82;fill-opacity:.55;stroke:#c0392b;'
                                         'stroke-width:2.8"'),
            _line(x + 312, y, x + 312, y + B, DIM), _text(x + 318, cy + 4, "B"),
            _text(cx - 4, cy + 4, "P"), _line(ends[3][0], y + B + 14, ends[2][0], y + B + 14, DIM),
            _text(cx - 5, y + B + 30, "l_b"),
            _line(ends[1][0] + 8, ends[1][1], ends[1][0] + 8, ends[2][1], DIM),
            _text(ends[1][0] + 14, cy + 4, "b")]
    x, y = 520.0, 70.0  # angle seen from its end: the support is on the left
    out += [_text(x - 30, 30, "$angle", "b"),
            _rect(x - 30, y - 10, 24, 160, 'style="fill:#dfe4e8;stroke:#777;stroke-width:1.2"'),
            _poly([(x - 6, y + 140), (x + 10, y + 48), (x + 130, y + 48), (x + 130, y + 60),
                   (x + 20, y + 60), (x + 6, y + 140)], PLATE),
            _arrow(x + 130, y + 54, x + 168, y + 54, "v"), _text(x + 172, y + 58, "T"),
            _arrow(x + 1, y + 102, x - 42, y + 102, "v"), _text(x - 76, y + 106, "$bolt"),
            _arrow(x - 40, y + 138, x - 8, y + 138, "v"), _text(x - 56, y + 142, "q"),
            _line(x + 34, y + 54, x + 34, y + 102, DIM), _text(x + 40, y + 82, "b"),
            _line(x + 34, y + 102, x + 34, y + 140, DIM), _text(x + 40, y + 126, "a"),
            _text(x + 66, y + 104, "$pry1"), _text(x + 66, y + 122, "$pry2")]
    return _svg(840, 290, "".join(out))


STONE = 'style="fill:#e7e4dc;stroke:#8d8878;stroke-width:1.4"'
MORTAR = 'style="fill:#c9c2b0;stroke:#8d8878;stroke-width:1.2"'
STEEL = 'style="fill:#9fb3c8;stroke:#4a6078;stroke-width:1.3"'
ROD = 'style="stroke:#4a6078;stroke-width:6"'


def concrete() -> str:
    """The data of a concrete with its anchors and its lug, its plan, and how it breaks."""
    out = []

    def rod(x: float, top: float, foot: float) -> list[str]:
        return [_line(x, top, x, foot, ROD), _rect(x - 9, foot, 18, 7, STEEL)]

    x, y = 40.0, 95.0  # section
    out += [_text(x - 20, 30, "$section", "b"), _rect(x, y + 20, 250, 125, STONE),
            _rect(x + 55, y + 10, 140, 10, MORTAR), _rect(x + 118, y + 10, 14, 46, STEEL),
            _rect(x + 55, y, 140, 10, PLATE), _rect(x + 105, y - 45, 40, 45, STEEL)]
    for at in (72.0, 178.0):
        out += rod(x + at, y - 9, y + 100)
    out += [_line(x + 218, y + 20, x + 218, y + 100, DIM), _text(x + 222, y + 66, "h_ef"),
            _line(x + 145, y + 20, x + 145, y + 56, DIM), _text(x + 150, y + 46, "h_sl"),
            _line(x + 125, y + 128, x + 250, y + 128, DIM), _text(x + 172, y + 122, "$edge"),
            _line(x + 125, y + 58, x + 125, y + 136, GUIDE), _text(x + 200, y + 15, "$grout"),
            _text(x + 84, y + 50, "$lug")]
    x, y = 350.0, 60.0  # plan: the edges from the centre of the plate
    cx, cy = x + 85, y + 90
    out += [_text(x - 10, 30, "$plan", "b"), _rect(x, y, 200, 180, STONE),
            _rect(cx - 48, cy - 40, 96, 80, PLATE)]
    out += [_circle(cx + i * 34, cy + j * 27, 5, HOLE) for i in (-1, 1) for j in (-1, 1)]
    out += [_arrow(cx, cy, cx + 34, cy, "v"), _text(cx + 22, cy + 16, "u"),
            _arrow(cx, cy, cx, cy - 34, "v"), _text(cx + 6, cy - 24, "v"),
            _line(x, y + 160, cx, y + 160, DIM), _text(x + 32, y + 154, "−u"),
            _line(cx, y + 160, x + 200, y + 160, DIM), _text(cx + 50, y + 154, "+u"),
            _line(x + 180, cy, x + 180, y + 180, DIM), _text(x + 158, cy + 44, "−v"),
            _line(x + 180, y, x + 180, cy, DIM), _text(x + 158, cy - 44, "+v"),
            _line(cx, cy, x + 200, cy, GUIDE), _line(cx, cy, cx, y + 180, GUIDE)]
    x, y = 610.0, 95.0  # breakouts
    out += [_text(x - 20, 30, "$breakout", "b"), _rect(x, y, 200, 145, STONE),
            _poly([(x + 5, y), (x + 65, y + 62), (x + 125, y)], BLOCK),
            *rod(x + 65, y - 22, y + 58),
            _poly([(x + 5, y), (x + 65, y + 62), (x + 125, y)], RED, False),
            _arrow(x + 65, y - 22, x + 65, y - 52, "v"), _text(x + 72, y - 40, "N"),
            _poly([(x + 150, y), (x + 200, y + 72), (x + 200, y)], BLOCK),
            *rod(x + 150, y - 14, y + 50), _poly([(x + 150, y), (x + 200, y + 72)], RED, False),
            _arrow(x + 150, y - 14, x + 188, y - 14, "v"), _text(x + 176, y - 22, "V"),
            _text(x + 20, y + 92, "$cone"), _text(x + 62, y + 128, "$wedge")]
    return _svg(840, 290, "".join(out))


def _pull(x1: float, y1: float, x2: float, y2: float) -> str:
    """Red arrow of a force."""
    n = math.hypot(x2 - x1, y2 - y1)
    c, s = (x2 - x1) / n, (y2 - y1) / n
    tip = [(x2, y2), (x2 - 10 * c + 4 * s, y2 - 10 * s - 4 * c),
           (x2 - 10 * c - 4 * s, y2 - 10 * s + 4 * c)]
    return _line(x1, y1, x2 - 8 * c, y2 - 8 * s, RED) + _poly(tip, 'fill="#c0392b"')


def seismic() -> str:
    """The end of a brace with room to bend, the hinge of a beam and the splice of a column."""
    shape = 'style="fill:#dfe6ec;stroke:#5b6b78;stroke-width:1.4"'
    c, x0, y0 = math.cos(math.radians(45)), 40.0, 250.0

    def at(u: float, v: float) -> tuple[float, float]:
        """A point of the brace, from the corner of the gusset."""
        return x0 + (u - v) * c, y0 - (u + v) * c

    # the gusset between the beam, below, and the column, on the left
    gusset = [(x0, y0), (x0, y0 - 150), at(142, 62), at(205, 26), at(205, -26), at(142, -62),
              (x0 + 150, y0)]
    turns = [k * math.pi / 60 for k in range(31)]
    band = [(x0 + 150 * (1 - math.cos(q)), y0 - 150 * (1 - math.sin(q))) for q in turns]
    out = [_text(14, 28, "$brace", "b"), _poly(gusset, PLATE),
           _line(x0, y0, x0 + 230, y0, AXIS), _line(x0, y0, x0, 60, AXIS),
           _line(x0, y0, x0 + 150, y0, WELD), _line(x0, y0, x0, y0 - 150, WELD),
           _poly(band, BLUE, False), _line(*at(106, -106), *at(106, 106), GUIDE),
           _line(*at(142, -90), *at(142, 14), GUIDE),
           _poly([at(142, -14), at(262, -14), at(262, 14), at(142, 14)], shape),
           _line(*at(107, -84), *at(141, -84), DIM), _text(at(142, -90)[0] + 6, y0 - 34, "2t"),
           _text(*at(70, 0), "$band"), _pull(*at(205, 0), *at(255, 0)),
           _text(at(235, 0)[0] + 22, 100, "$brace_force")]
    x = 350.0  # the beam of a moment frame, with its diagram of moments
    out += [_text(x - 14, 28, "$beam", "b"), _rect(x, 50, 34, 140, PLATE),
            _rect(x + 34, 86, 180, 52, shape), _circle(x + 100, 112, 8, 'fill="#c0392b"'),
            _line(x + 17, 112, x + 100, 112, GUIDE), _text(x + 84, 78, "$hinge"),
            _line(x + 17, 250, x + 214, 250, AXIS),
            _poly([(x + 17, 206), (x + 214, 246)], BLUE, False),
            _line(x + 100, 250, x + 100, 223, RED), _line(x + 100, 122, x + 100, 223, GUIDE),
            _text(x + 108, 215, "M_pr"), _text(x + 16, 202, "$at_node"),
            _text(x + 130, 266, "$moments")]
    x = 640.0  # the splice of a column
    out += [_text(x - 24, 28, "$column", "b"), _rect(x, 140, 60, 110, PLATE),
            _rect(x + 6, 70, 48, 67, shape), _line(x + 6, 138.5, x + 54, 138.5, WELD),
            _pull(x + 11, 100, x + 11, 44), _text(x + 24, 58, "$flange"),
            _pull(x + 54, 104, x + 96, 104), _text(x + 102, 108, "$shear"),
            _text(x + 66, 143, "$splice"),
            _line(x - 26, 250, x + 150, 250, AXIS), _text(x + 66, 244, "$floor")]
    return _svg(850, 320, "".join(out))


FIGURES = {"sismico": Template(seismic()), "concreto": Template(concrete()),
           "pandeo": Template(buckling()), "paredes": Template(walls()),
           "perfiles": Template(shapes()), "propias": Template(own_shapes()),
           "piezas": Template(more_shapes()),
           "altura": Template(depth()), "verificaciones": Template(checks()),
           "bloque": Template(block())}
TEXTS = {
    "es": {
        "sismico": {
            "brace": "Arriostre: lugar para doblarse", "beam": "Viga: rótula plástica",
            "column": "Empalme de columna", "hinge": "rótula",
            "splice": "empalme", "floor": "viga", "band": "8t", "brace_force": "R_y F_y A_g",
            "at_node": "en el nudo", "moments": "momento", "flange": "0.5 R_y F_y A_f por ala",
            "shear": "M_pc/H",
            "legend": "En rojo, lo que entrega la barra al fluir. En la cartela, la holgura recta "
                      "de 2t o la curva de 8t, junto a la línea azul."},
        "propias": {
            "plates": "I armada", "box": "Cajón", "tube": "Tubo rect.", "round": "Tubo redondo",
            "channel": "Canal", "angle": "Ángulo", "tee": "T",
            "legend": "Medidas por fuera, con z hacia arriba y y hacia la derecha. En una I de "
                      "alas iguales, b_1 = b_2 = b_f y t_1 = t_2 = t_f."},
        "concreto": {
            "section": "Placa, mortero, anclas y llave", "edge": "borde +u", "grout": "mortero",
            "lug": "llave", "plan": "Bordes, desde el centro",
            "breakout": "Cómo se arranca el concreto", "cone": "cono, en tracción",
            "wedge": "cuña hacia el borde",
            "legend": "h_ef va de la cara del concreto a la cabeza del ancla; h_sl es la "
                      "profundidad de la llave bajo el mortero."},
        "pandeo": {
            "shape": "Pieza comprimida", "bow": "e = a/200", "curve": "Lo que cambia la curvatura",
            "critical": "crítica elástica", "flat": "plana", "strength": "resistencia",
            "load": "Carga", "side": "Desplazamiento lateral",
            "legend": "Una placa perfecta aguanta plana hasta que se pandea de golpe. Con su "
                      "curvatura inicial se dobla desde el principio y cede antes."},
        "paredes": {
            "wall": "Pared de un tubo: líneas de fluencia", "angle": "Ángulo: palanca",
            "bolt": "T + q", "pry1": "La punta del ala empuja", "pry2": "y carga más el perno",
            "legend": "La fuerza P sale de las soldaduras del modelo; la fuerza T, de lo que tira "
                      "la placa que va entre los ángulos."},
        "perfiles": {
            "w": "W", "hss": "HSS rectangular", "c": "Canal", "l": "Ángulo",
            "ll": "Ángulo doble", "zp": "+z", "zn": "−z", "yp": "+y", "yn": "−y", "web": "alma",
            "lz": "ala en z", "ly": "ala en y", "lz1": "z, +y", "ly1": "y, +y", "lz2": "z, −y",
            "ly2": "y, −y",
            "legend": "Azul: centroide, con los ejes y (a la derecha) y z (hacia arriba); x sale "
                      "hacia usted. Rojo: talón o espalda."},
        "piezas": {
            "tee": "Perfil T", "stem": "alma", "flange": "ala", "round": "HSS redondo o tubo",
            "groove": "Ranura de borde a borde", "cjp": "Penetración completa",
            "pjp": "Parcial: garganta E", "tube": "Pernos en un tubo", "through": "Pasante",
            "blind": "Ciego",
            "legend": "Un tubo redondo se modela con caras planas, con la misma área. Cada cara "
                      "lleva su ángulo desde el eje y."},
        "altura": {
            "taper": "Altura variable", "node": "nudo", "start": "empieza a", "length": "largo",
            "rbs": "Sección reducida, desde arriba",
            "legend": "El ala queda en tres tramos, 1, 2 y 3, y el alma la sigue. El corte de la "
                      "sección reducida es un arco igual en los cuatro bordes."},
        "verificaciones": {
            "bolt": "Perno a corte y su agujero", "force": "Fuerza", "slip": "Deformación",
            "bolt_note": "Cede y reparte;", "bolt_note2": "el límite es 0.34 in",
            "weld": "Filete, según la dirección", "stretch": "Deformación",
            "weld_note": "Se rompe al llegar a Δu", "strain": "Deformación plástica",
            "strain_note": "Promedio en el círculo, no el pico",
            "legend": "Las fuerzas salen del modelo; cada una se compara con la resistencia de "
                      "la norma y cada deformación, con su límite."},
        "bloque": {
            "block": "Bloque de cortante", "shear_line": "corte", "tension_line": "tracción",
            "whitmore": "Sección neta en tracción", "net": "neta", "net_shear":
            "Sección neta en cortante", "welded": "borde soldado",
            "legend": "Rojo: tracción. Azul: cortante. Las líneas salen de la posición de los "
                      "pernos, de los bordes libres y de la dirección de la fuerza."}},
    "en": {
        "sismico": {
            "brace": "Brace: room to bend", "beam": "Beam: plastic hinge",
            "column": "Column splice", "hinge": "hinge",
            "splice": "splice", "floor": "beam", "band": "8t", "brace_force": "R_y F_y A_g",
            "at_node": "at the node", "moments": "moment", "flange": "0.5 R_y F_y A_f each flange",
            "shear": "M_pc/H",
            "legend": "In red, what the member delivers when it yields. In the gusset, the "
                      "straight room of 2t or the curved one of 8t, next to the blue line."},
        "propias": {
            "plates": "I of plates", "box": "Box", "tube": "Rect. tube", "round": "Round tube",
            "channel": "Channel", "angle": "Angle", "tee": "T",
            "legend": "Outside sizes, with z up and y to the right. In an I with equal flanges, "
                      "b_1 = b_2 = b_f and t_1 = t_2 = t_f."},
        "concreto": {
            "section": "Plate, grout, anchors and lug", "edge": "+u edge", "grout": "grout",
            "lug": "lug", "plan": "Edges, from the centre",
            "breakout": "How the concrete breaks out", "cone": "cone, in tension",
            "wedge": "wedge towards the edge",
            "legend": "h_ef goes from the face of the concrete to the head of the anchor; h_sl is "
                      "the depth of the lug under the grout."},
        "pandeo": {
            "shape": "Piece in compression", "bow": "e = a/200", "curve": "What the bow changes",
            "critical": "critical elastic", "flat": "flat", "strength": "strength",
            "load": "Load", "side": "Sideways movement",
            "legend": "A perfect plate stays flat until it buckles at once. With its initial bow "
                      "it bends from the start and yields before."},
        "paredes": {
            "wall": "Wall of a tube: yield lines", "angle": "Angle: prying",
            "bolt": "T + q", "pry1": "The toe of the leg pushes", "pry2": "and loads the bolt more",
            "legend": "The force P comes from the welds of the model; the force T, from the pull "
                      "of the plate between the angles."},
        "perfiles": {
            "w": "W", "hss": "Rectangular HSS", "c": "Channel", "l": "Angle",
            "ll": "Double angle", "zp": "+z", "zn": "−z", "yp": "+y", "yn": "−y", "web": "web",
            "lz": "z leg", "ly": "y leg", "lz1": "z, +y", "ly1": "y, +y", "lz2": "z, −y",
            "ly2": "y, −y",
            "legend": "Blue: centroid, with the axes y (to the right) and z (up); x comes towards "
                      "you. Red: heel or back."},
        "piezas": {
            "tee": "Tee", "stem": "stem", "flange": "flange", "round": "Round HSS or pipe",
            "groove": "Groove, edge to edge", "cjp": "Complete penetration",
            "pjp": "Partial: throat E", "tube": "Bolts in a tube", "through": "Through",
            "blind": "Blind",
            "legend": "A round tube is modelled with flat faces and the same area. Each face has "
                      "its angle from the y axis."},
        "altura": {
            "taper": "Variable depth", "node": "node", "start": "starts at", "length": "length",
            "rbs": "Reduced beam section, from above",
            "legend": "The flange has three stretches, 1, 2 and 3, and the web follows it. The "
                      "cut of the reduced section is the same arc at the four edges."},
        "verificaciones": {
            "bolt": "Bolt in shear and its hole", "force": "Force", "slip": "Deformation",
            "bolt_note": "Yields and shares;", "bolt_note2": "the limit is 0.34 in",
            "weld": "Fillet, by its direction", "stretch": "Deformation",
            "weld_note": "It breaks when it reaches Δu", "strain": "Plastic strain",
            "strain_note": "Average in the circle, not the peak",
            "legend": "The forces come from the model; each one is compared with the strength of "
                      "the code and each deformation with its limit."},
        "bloque": {
            "block": "Block shear", "shear_line": "shear", "tension_line": "tension",
            "whitmore": "Net section in tension", "net": "net", "net_shear":
            "Net section in shear", "welded": "welded edge",
            "legend": "Red: tension. Blue: shear. The lines come from the position of the "
                      "bolts, the free edges and the direction of the force."}},
}


def main() -> None:
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", help="Chrome or Chromium executable")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        page = browser.new_page(device_scale_factor=1)
        for lang, figures in TEXTS.items():
            (OUT / lang).mkdir(parents=True, exist_ok=True)
            for name, texts in figures.items():
                svg = FIGURES[name].substitute(texts)
                page.set_content(f"<!doctype html><meta charset=utf-8>{STYLE}"
                                 f"<div class=card>{svg}</div>")
                path = OUT / lang / f"fl_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
