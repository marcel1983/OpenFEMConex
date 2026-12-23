# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help topic of the truss joints with a gusset plate.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_gusset_joint_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/gj_*.png`` in Spanish and English. The
drawings are the program's own SVG sketches: the elevations take their geometry from the
model of a joint; none comes from AISC or any other source.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from string import Template

from openconex.connections.bracing.brace import brace_outline, frame_of, joint_of, whitmore
from openconex.connections.truss.gusset_joint import (
    AngleChord,
    GussetJoint,
    HSSChord,
    TeeChord,
    gusset_outline,
    placed_members,
)

from openfemconex.gusset_joint_project import build, new_connection
from openfemconex.units import display_units

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_chevron_help import DIM, _arrow, _line, _text  # noqa: E402
from render_shear_tab_help import DEFS, STYLE  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"
CHORD = 'style="fill:#a9bccf;stroke:#4f6f93;stroke-width:1.4"'
MEMBER = 'style="fill:#b9cba3;stroke:#5f7a3f;stroke-width:1.4"'
PLATE = 'style="fill:#f0d9b8;stroke:#a8763a;stroke-width:1.4"'
RED = 'style="fill:none;stroke:#c0392b;stroke-width:2.6"'
BLUE = 'style="fill:none;stroke:#1f6fb2;stroke-width:2.6"'
GREEN = 'style="fill:none;stroke:#1d8a5a;stroke-width:2.6"'
VIOLET = 'style="fill:none;stroke:#8a5cc2;stroke-width:2.6"'
WELD = 'style="fill:none;stroke:#1c2227;stroke-width:3.6"'


def _svg(width: int, height: int, body: str) -> str:
    return (f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">{DEFS}{body}'
            + _text(14, height - 12, "$legend", "m") + "</svg>")


def _poly(points, style: str, close: bool = True) -> str:
    d = "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    return f'<path d="M{d}{"z" if close else ""}" {style}/>'


def _rect(x: float, y: float, w: float, h: float, style: str) -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" {style}/>'


class View:
    """Elevation of a joint: the node at (x, y) and ``s`` pixels per mm."""

    def __init__(self, joint: GussetJoint, x: float, y: float, s: float) -> None:
        self.joint, self.x, self.y, self.s = joint, x, y, s
        self.members = placed_members(joint)
        self.edge = y - joint.node * s
        """Level of the edge of the gusset at the chord."""

    def at(self, u: float, w: float) -> tuple[float, float]:
        """Point ``u`` to the right of the node and ``w`` above the edge."""
        return self.x + self.s * u, self.edge - self.s * w

    def on(self, side: str, s: float, t: float = 0.0) -> tuple[float, float]:
        """Point at ``s`` from the node along a member and ``t`` across it."""
        m = self.members[side]
        u, w = frame_of(m, -m.offset).at(s, t)
        return self.at(-u if side == "left" else u, w)

    def chord(self, reach: float = 1.9) -> str:
        chord = self.joint.chord
        h = {AngleChord: lambda: chord.leg, TeeChord: lambda: chord.d,
             HSSChord: lambda: chord.shape.d}[type(chord)]() * self.s
        t = chord.shape.tf if isinstance(chord, HSSChord) else \
            chord.t if isinstance(chord, AngleChord) else chord.tf
        left = self.x - self.s * self.joint.left_edge - reach * h
        right = self.x + self.s * self.joint.right_edge + reach * h
        top = self.y - chord.e * self.s
        out = _rect(left, top, right - left, h, CHORD)
        for level in ((top + t * self.s, top + h - t * self.s) if isinstance(chord, HSSChord)
                      else (top + h - t * self.s,)):
            out += _line(left, level, right, level, 'style="stroke:#4f6f93;stroke-width:1"')
        self.left, self.right, self.top, self.bottom = left, right, top, top + h
        return out + _line(left - 6, self.y, right + 6, self.y, 'class="dash"')

    def plate(self) -> str:
        return _poly([self.at(*p) for p in gusset_outline(self.joint)], PLATE)

    def member(self, side: str, beyond: float = 170.0) -> str:
        m = self.members[side]
        way = -1 if side == "left" else 1
        points = brace_outline(m, -m.offset, beyond)
        return _poly([self.at(way * u, w) for u, w in points], MEMBER)

    def all(self, beyond: float = 170.0, reach: float = 1.9) -> str:
        return self.plate() + self.chord(reach) + "".join(
            self.member(side, beyond) for side in self.members)

    def far(self, side: str, beyond: float) -> float:
        """Distance from the node to the drawn end of a member."""
        m = self.members[side]
        return max(joint_of(m).s_start, m.section_end) + beyond

    def axis(self, side: str, to: float) -> str:
        return _line(*self.on(side, 0.0), *self.on(side, to), 'class="dash"')

    def force(self, side: str, start: float, tension: bool, size: float) -> str:
        near, far = self.on(side, start), self.on(side, start + size)
        return _arrow(*near, *far, "t") if tension else _arrow(*far, *near, "c")


def _joint(kind: str = "plate_joint_angles", config: str = "k", **right) -> GussetJoint:
    data = new_connection("", kind, config)
    data["right"].update(right)
    return build(data, display_units("SI"))


def _configurations() -> str:
    out = ""
    for i, config in enumerate(("k", "n", "kt", "t")):
        v = View(_joint(config=config), {1: 78.0}.get(i, 102.0), 126.0, 0.21)
        out += (f'<g transform="translate({6 + i * 212},0)">{v.all(180.0, 0.7)}'
                + _text(10, 178, f"$c{i}", "b") + _text(10, 198, f"$n{i}", "m") + "</g>")
    return _svg(860, 234, out)


def _box(x: float, y: float, w: float, h: float, t: float) -> str:
    return (f'<path fill-rule="evenodd" d="M{x} {y}h{w}v{h}h-{w}z M{x + t} {y + t}v{h - 2 * t}'
            f'h{w - 2 * t}v-{h - 2 * t}z" {CHORD}/>')


def _fillet(x: float, y: float, dx: float, dy: float) -> str:
    return f'<path class="weld" d="M{x} {y}h{dx}L{x} {y + dy}z"/>'


def _chords() -> str:
    """Cross-sections of the four ways to join the gusset to the chord."""
    cells, tg, cx, low = [], 9.0, 96.0, 220.0

    def angles(bolts: bool) -> str:
        leg, b, t, body = 100.0, 58.0, 7.0, ""
        body += _rect(cx - tg / 2, 46, tg, low - 46, PLATE)
        for s in (-1, 1):
            x = cx + s * tg / 2
            body += _poly([(x, low), (x + s * b, low), (x + s * b, low - t), (x + s * t, low - t),
                           (x + s * t, low - leg), (x, low - leg)], CHORD)
            if not bolts:
                body += _fillet(x, low - leg, s * 9, -9) + _fillet(x, low, s * 9, 9)
        if bolts:
            y = low - 56
            body += _line(cx - 21, y, cx + 21, y, 'style="stroke:#1c2227;stroke-width:7"')
            for s in (-1, 1):
                body += _rect(cx + s * 16 - 4, y - 11, 8, 22, 'style="fill:#5b6670"')
        return body

    cells.append(angles(False) + _text(118, 112, "$toe", "m") + _text(118, 246, "$heel", "m"))
    cells.append(angles(True))
    d, t = 100.0, 9.0
    cells.append(_rect(cx - t / 2, 46, t, low - d - 46, PLATE)
                 + _rect(cx - t / 2, low - d, t, d, CHORD)
                 + _rect(cx - 56, low - 11, 112, 11, CHORD)
                 + _poly([(cx - 8, low - d - 6), (cx + 8, low - d - 6), (cx, low - d + 6)],
                         'class="weld"') + _text(112, 122, "$groove", "m"))
    face = low - 110
    tube = _box(cx - 55, face, 110, 110, 7)
    cells.append(tube + _rect(cx - tg / 2, 46, tg, face - 46, PLATE)
                 + _fillet(cx - tg / 2, face, -9, -9) + _fillet(cx + tg / 2, face, 9, -9)
                 + f'<path d="M{cx - tg / 2} {face}v128h{tg}v-128" '
                   'style="fill:none;stroke:#a8763a;stroke-width:1.6;stroke-dasharray:5 3"/>'
                 + _text(108, 100, "$face", "m"))
    out = "".join(f'<g transform="translate({6 + i * 212},0)">{c}' + _text(10, 26, f"$c{i}", "b")
                  + _text(10, 276, f"$n{i}", "m") + _text(10, 294, f"$m{i}", "m") + "</g>"
                  for i, c in enumerate(cells))
    return _svg(860, 330, out)


def _members() -> str:
    """The four ways to join a member, seen along the gusset."""
    cells = []
    x0, h, y, end = 62.0, 56.0, 92.0, 206.0
    plate = _poly([(6, 58), (150, 58), (174, 80), (174, 160), (150, 182), (6, 182)], PLATE)
    body = _rect(x0, y, end - x0, h, MEMBER) + _line(x0, y + 6, end, y + 6,
                                                     'style="stroke:#5f7a3f;stroke-width:1"')
    axis = _line(0, y + 18, end + 4, y + 18, 'class="dash"')
    welds = _line(x0, y, x0 + 92, y, WELD) + _line(x0, y + h, x0 + 56, y + h, WELD)
    dims = (_line(x0, y - 14, x0 + 92, y - 14, DIM) + _text(x0 + 2, y - 20, "$heel", "m")
            + _line(x0, y + h + 14, x0 + 56, y + h + 14, DIM)
            + _text(x0 + 2, y + h + 30, "$toe", "m"))
    cells.append(plate + body + axis + welds + dims)

    def bolts(first: float, level: float) -> str:
        return "".join(f'<circle class="hole" cx="{first + 26 * k}" cy="{level}" r="5"/>'
                       for k in range(4))

    cells.append(plate + body + axis + bolts(x0 + 14, y + 32)
                 + _line(x0, y + h + 14, x0 + 14, y + h + 14, DIM)
                 + _line(x0 + 14, y + h + 14, x0 + 40, y + h + 14, DIM)
                 + _text(x0 - 34, y + h + 18, "$end", "m") + _text(x0 + 46, y + h + 18, "$pitch",
                                                                    "m"))
    mid = y + h / 2
    tube = _rect(x0, y, end - x0, h, MEMBER)
    slot = _line(x0, y, x0 + 84, y, WELD) + _line(x0, y + h, x0 + 84, y + h, WELD)
    cells.append(plate + tube + _line(0, mid, end + 4, mid, 'class="dash"') + slot
                 + _line(x0, y + h + 14, x0 + 84, y + h + 14, DIM)
                 + _text(x0 + 8, y + h + 30, "$weld", "m"))
    lap = _rect(40, y - 8, 160, h + 16, 'style="fill:#dfe6ee;stroke:#4f6f93;stroke-width:1.2"')
    small = _poly([(6, 58), (104, 58), (126, 80), (126, 160), (104, 182), (6, 182)], PLATE)
    tube = _rect(140, y, end - 140, h, MEMBER)
    cells.append(small + lap + tube + _line(0, mid, end + 4, mid, 'class="dash"')
                 + "".join(f'<circle class="hole" cx="{u}" cy="{mid + s * 16}" r="5"/>'
                           for u in (56, 82, 108) for s in (-1, 1))
                 + _line(140, y, 200, y, WELD) + _line(140, y + h, 200, y + h, WELD)
                 + _line(108, y + h + 22, 140, y + h + 22, DIM)
                 + _text(100, y + h + 40, "$free", "m"))
    out = "".join(f'<g transform="translate({6 + i * 214},0)">{c}' + _text(6, 26, f"$c{i}", "b")
                  + _text(6, 222, f"$n{i}", "m") + _text(6, 240, f"$m{i}", "m") + "</g>"
                  for i, c in enumerate(cells))
    return _svg(870, 276, out)


def _geometry() -> str:
    v = View(_joint(config="kt"), 400.0, 330.0, 0.62)
    out = v.all(190.0, 0.8)
    for side in v.members:
        out += v.axis(side, v.far(side, 215.0))
    # edges at the chord
    y = v.bottom + 22
    left, right = v.at(-v.joint.left_edge, 0)[0], v.at(v.joint.right_edge, 0)[0]
    for x in (left, v.x, right):
        out += _line(x, v.edge if x != v.x else v.y, x, y + 6,
                     'class="dim" stroke-dasharray="2 3"')
    out += _line(left, y, v.x, y, DIM) + _line(v.x, y, right, y, DIM)
    out += _text(left + 14, y + 20, "$left") + _text(v.x + 22, y + 20, "$right")
    # from the node to the end of the right diagonal, on its axis
    m, j = v.members["right"], joint_of(v.members["right"])
    x, y = v.on("right", m.tip)
    out += (f'<line x1="{v.x}" y1="{v.y}" x2="{x:.1f}" y2="{y:.1f}" class="lc" '
            'marker-start="url(#ac)" marker-end="url(#ac)"/>')
    x, y = v.on("right", 0.86 * m.tip)
    out += _line(x + 5, y, right + 120, y, 'class="dim"') + _text(right + 124, y + 5, "$tip")
    out += f'<circle cx="{v.x}" cy="{v.y}" r="4.5"/>' + _text(v.x - 44, v.y + 18, "$node")
    r = 62.0
    a = math.radians(m.angle)
    out += (f'<path class="dash" d="M{v.x + r:.1f} {v.y}A{r} {r} 0 0 0 {v.x + r * math.cos(a):.1f}'
            f' {v.y - r * math.sin(a):.1f}"/>') + _text(v.x + r + 6, v.y - 10, "θ")
    # what the gusset goes past the joint, along the member
    side = m.section.leg - m.axis_heel + m.gusset.side
    a0, a1 = v.on("right", j.s_start, -side), v.on("right", j.s_start + m.gusset.edge, -side)
    out += _line(*a0, *a1, 'style="stroke:#c0392b;stroke-width:4"')
    out += _line(a1[0] + 4, a1[1] + 6, right + 142, a1[1] + 6, 'class="dim"')
    out += _text(right + 146, a1[1] + 11, "$edge")
    x, y = v.on("left", v.far("left", 100.0))
    out += _text(x - 150, y + 16, "$ml", "m")
    x, y = v.on("middle", v.far("middle", 190.0))
    out += _text(x + 44, y + 14, "$mm", "m")
    x, y = v.on("right", v.far("right", 190.0))
    out += _text(x + 44, y + 6, "$mr", "m")
    out += _text(v.left - 48, v.y + 5, "$chord", "m")
    return _svg(860, 462, out + _text(18, 26, "$c0", "b"))


def _signs() -> str:
    v = View(_joint(config="kt"), 430.0, 280.0, 0.45)
    out = v.all(170.0, 0.8)
    for side, name in (("left", "PL"), ("middle", "PM"), ("right", "PR")):
        far = v.far(side, 180.0)
        out += v.force(side, far, True, 100.0)
        x, y = v.on(side, far + 100.0)
        out += _text(x + {"left": -52.0, "middle": 10.0, "right": 8.0}[side], y + 4,
                     f"{name} (+)", "lbl t")
    y = v.y
    out += _arrow(v.left - 10, y, v.left - 70, y, "t") + _text(v.left - 128, y + 5, "N0 (+)",
                                                              "lbl t")
    out += _arrow(v.right + 10, y, v.right + 70, y, "t") + _text(v.right + 78, y + 5, "$right",
                                                               "lbl t")
    x = v.left - 16
    out += _arrow(x, y + 46, x, y - 44, "s") + _text(x - 22, y - 54, "V0 (+)", "lbl s")
    out += (f'<path class="lv" d="M{x - 14} {y + 40}A44 44 0 0 1 {x - 14} {y - 40}" '
            'marker-end="url(#av)"/>') + _text(x - 92, y + 50, "M0 (+)")
    base = v.bottom + 6
    out += _line(v.x, base + 58, v.x, base + 4, 'class="lf"') + _poly(
        [(v.x - 5, base + 10), (v.x + 5, base + 10), (v.x, base)], 'style="fill:#8a5cc2"')
    out += _text(v.x - 56, base + 52, "F0 (+)", "lbl f")
    out += _line(v.x + 14, base + 34, v.x + 84, base + 34, 'class="lf"') + _poly(
        [(v.x + 82, base + 29), (v.x + 82, base + 39), (v.x + 92, base + 34)],
        'style="fill:#8a5cc2"') + _text(v.x + 98, base + 39, "H0 (+)", "lbl f")
    return _svg(860, 434, out + _text(18, 26, "$c0", "b"))


def _sections() -> str:
    data = new_connection("", "plate_joint_angles", "k")
    data["left"].update(kind="hss", section="HSS4X4X1/4")
    v = View(build(data, display_units("SI")), 330.0, 344.0, 0.62)
    chord = v.chord(0.8)
    out = v.plate() + v.member("left", 150.0) + v.member("right", 150.0)
    left, right = v.at(-v.joint.left_edge, 0), v.at(v.joint.right_edge, 0)
    # Whitmore section of the compressed diagonal
    m = v.members["right"]
    j = joint_of(m)
    reach, inside, centre, _ = whitmore(m, -m.offset)
    for way in (1, -1):
        out += _line(*v.on("right", j.s_start, way * j.width0 / 2),
                     *v.on("right", j.s_end, way * reach / 2),
                     'style="stroke:#1f6fb2;stroke-width:1.3;stroke-dasharray:4 3"')
    out += _line(*v.on("right", j.s_end, centre + inside / 2),
                 *v.on("right", j.s_end, centre - inside / 2), BLUE)
    out += chord
    # section between the members, edge at the chord and partial plane of shear
    top = max(w for _, w in gusset_outline(v.joint))
    out += _line(*v.at(0, 0), *v.at(0, top), VIOLET)
    out += _line(*left, *right, GREEN)
    out += _line(*v.at(4, 10), right[0], right[1] - 10 * v.s,
                 'style="stroke:#c0392b;stroke-width:5;opacity:.75"')
    out += v.force("right", v.far("right", 158.0), False, 75.0)
    out += v.force("left", v.far("left", 158.0), True, 75.0)
    x = 668.0
    for i, colour in enumerate(("#1f6fb2", "#c0392b", "#8a5cc2", "#1d8a5a")):
        y = 170 + 52 * i
        out += _rect(x, y - 11, 14, 14, f'style="fill:{colour}"')
        out += _text(x + 22, y, f"$c{i}", "lbl") + _text(x + 22, y + 17, f"$n{i}", "m")
    return _svg(900, 442, out + _text(18, 26, "$title", "b"))


FIGURES = {name: Template(draw()) for name, draw in (
    ("configuraciones", _configurations), ("cordon", _chords), ("barras", _members),
    ("geometria", _geometry), ("signos", _signs), ("cartela", _sections))}

TEXTS = {
    "es": {
        "configuraciones": {
            "c0": "K", "n0": "dos diagonales", "c1": "N", "n1": "un montante y una diagonal",
            "c2": "KT", "n2": "dos diagonales y un montante", "c3": "T", "n3": "un montante",
            "legend": "Elevación en el plano de la armadura. Esquemas propios."},
        "cordon": {
            "c0": "2L soldado", "n0": "Filetes en las puntas de las alas",
            "m0": "y, si se pide, en los talones", "toe": "punta", "heel": "talón",
            "c1": "2L empernado", "n1": "Pernos en doble corte", "m1": "por las dos alas",
            "c2": "Perfil T (WT)", "n2": "Cartela a tope con el alma,",
            "m2": "penetración completa o parcial", "groove": "a tope",
            "c3": "HSS rectangular", "n3": "Cartela soldada a la cara o,",
            "m3": "a trazos, pasante por el tubo", "face": "cara",
            "legend": "Corte transversal del cordón. Esquemas propios, sin escala."},
        "barras": {
            "c0": "Ángulo soldado", "n0": "Uno, o dos con la cartela", "m0": "entre ellos",
            "heel": "largo en el talón", "toe": "en la punta del ala",
            "c1": "Ángulo empernado", "n1": "Una o dos líneas de pernos", "m1": "en el ala mayor",
            "end": "borde", "pitch": "paso",
            "c2": "HSS ranurado", "n2": "La cartela entra en la ranura:", "m2": "cuatro filetes",
            "weld": "largo del filete",
            "c3": "HSS empernado", "n3": "Placa soldada en la ranura y",
            "m3": "empernada a la cartela", "free": "libre",
            "legend": "La línea a trazos es el eje de la barra. Esquemas propios, sin escala."},
        "geometria": {
            "c0": "Geometría del nudo", "node": "nudo", "left": "borde izquierdo",
            "right": "borde derecho", "tip": "del nudo a la punta de la barra",
            "edge": "más allá de la unión", "ml": "diagonal izquierda", "mm": "montante",
            "mr": "diagonal derecha", "chord": "cordón",
            "legend": "Los ejes de las barras y del cordón se cruzan en el nudo. Esquema propio."},
        "signos": {
            "c0": "Fuerzas positivas", "right": "N der.",
            "legend": "Rojo: tracción; verde: cortante; violeta: carga aplicada en el nudo. El "
                      "lado derecho del cordón sale del equilibrio. Esquema propio."},
        "cartela": {
            "title": "Secciones de la cartela",
            "c0": "Whitmore", "n0": "fluencia, rotura y pandeo",
            "c1": "Plano parcial de corte", "n1": "junto a la diagonal comprimida",
            "c2": "Entre las barras", "n2": "N, V, M y borde libre",
            "c3": "A lo largo del cordón", "n3": "N, V y M en el borde",
            "legend": "Diagonal derecha comprimida e izquierda en tracción. Esquema propio."},
    },
    "en": {
        "configuraciones": {
            "c0": "K", "n0": "two diagonals", "c1": "N", "n1": "a post and a diagonal",
            "c2": "KT", "n2": "two diagonals and a post", "c3": "T", "n3": "a post",
            "legend": "Elevation in the plane of the truss. The program's own sketches."},
        "cordon": {
            "c0": "Welded 2L", "n0": "Fillets at the toes of the legs",
            "m0": "and, if asked for, at the heels", "toe": "toe", "heel": "heel",
            "c1": "Bolted 2L", "n1": "Bolts in double shear", "m1": "through both legs",
            "c2": "Tee (WT)", "n2": "Gusset butted to the stem,",
            "m2": "complete or partial penetration", "groove": "groove weld",
            "c3": "Rectangular HSS", "n3": "Gusset welded to the face or,",
            "m3": "dashed, through the tube", "face": "face",
            "legend": "Cross-section of the chord. The program's own sketches, not to scale."},
        "barras": {
            "c0": "Welded angle", "n0": "One, or two with the gusset", "m0": "between them",
            "heel": "length at the heel", "toe": "at the toe",
            "c1": "Bolted angle", "n1": "One or two lines of bolts", "m1": "in the longer leg",
            "end": "edge", "pitch": "pitch",
            "c2": "Slotted HSS", "n2": "The gusset enters the slot:", "m2": "four fillets",
            "weld": "length of the fillet",
            "c3": "Bolted HSS", "n3": "Plate welded in the slot and",
            "m3": "bolted to the gusset", "free": "free",
            "legend": "The dashed line is the axis of the member. The program's own sketches, not "
                      "to scale."},
        "geometria": {
            "c0": "Geometry of the joint", "node": "node", "left": "left edge",
            "right": "right edge", "tip": "node to the end of the member",
            "edge": "beyond the joint", "ml": "left diagonal", "mm": "post",
            "mr": "right diagonal", "chord": "chord",
            "legend": "The axes of the members and of the chord cross at the node. The program's "
                      "own sketch."},
        "signos": {
            "c0": "Positive forces", "right": "N right",
            "legend": "Red: tension; green: shear; violet: load applied at the node. The right "
                      "side of the chord comes from equilibrium. The program's own sketch."},
        "cartela": {
            "title": "Sections of the gusset",
            "c0": "Whitmore", "n0": "yielding, rupture, buckling",
            "c1": "Partial shear plane", "n1": "beside the compressed diagonal",
            "c2": "Between the members", "n2": "N, V, M and free edge",
            "c3": "Along the chord", "n3": "N, V and M at the edge",
            "legend": "Right diagonal in compression and left one in tension. The program's own "
                      "sketch."},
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
                path = OUT / lang / f"gj_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
