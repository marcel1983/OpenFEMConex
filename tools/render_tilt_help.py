# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the figures of the help section on the inclined base plate column.

    .venv/bin/pip install playwright
    .venv/bin/python tools/render_tilt_help.py [--chromium /path/to/chrome]

Writes ``src/openfemconex/help/img/<lang>/columna_inclinada_*.png`` in Spanish and
English. The drawings are the program's own SVG sketches, computed here; they are not
taken from AISC, AWS or any other source.
"""

from __future__ import annotations

import argparse
import math
import re
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"

STYLE = """
<style>
 body{margin:0;background:#ffffff;font-family:Inter,"Segoe UI",Arial,sans-serif}
 .card{display:inline-block;padding:10px;background:#f6f7f8;border:1px solid #d5dade;
       border-radius:8px}
 svg{display:block}
 .col{fill:#a9bccf;stroke:#4f6f93;stroke-width:1.4}.flg{fill:#4f6f93}
 .plate{fill:#dfe6ee;stroke:#4f6f93;stroke-width:1.2}.conc{fill:#e9e4da;stroke:#8c8170}
 .weld{fill:#2e4a6b}.axis{stroke:#1c2227;stroke-width:1;stroke-dasharray:8 3 2 3;fill:none}
 .dash{stroke:#5b6670;stroke-width:1;stroke-dasharray:4 3;fill:none}
 .ghost{fill:none;stroke:#5b6670;stroke-width:1.2;stroke-dasharray:4 3}
 .dim{stroke:#5b6670;stroke-width:.9;fill:none}.lbl{font-size:13px;fill:#1c2227}
 .m{font-size:12px;fill:#5b6670}.b{font-size:15px;font-weight:600;fill:#1c2227}
 .t{fill:#c0392b}.c{fill:#1f6fb2}.s{fill:#1d8a5a}
 .lt{stroke:#c0392b;fill:none;stroke-width:2.2}.lc{stroke:#1f6fb2;fill:none;stroke-width:2.2}
 .ls{stroke:#1d8a5a;fill:none;stroke-width:2.2}.arc{stroke:#1c2227;fill:none;stroke-width:1}
 .pt{fill:#c0392b}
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
 <marker id="ad" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6"
  orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#5b6670"/></marker>
</defs>
"""

TEXTS = {
    "es": {
        "xz": "Elevación x-z", "yz": "Elevación y-z", "plan": "Planta sobre la placa",
        "vertical": "vertical", "axis": "eje de la columna",
        "ref": "punto de referencia de las cargas", "footprint": "huella (corte horizontal)",
        "section": "sección perpendicular al eje", "loads": "Cargas en los ejes de la columna",
        "proj": "Proyección a los ejes de la placa", "joint": "Unión en T oblicua",
        "acute": "lado agudo", "obtuse": "lado obtuso", "plate": "placa",
        "rule": "ψ ≥ 60° (inclinación ≤ 30°)",
    },
    "en": {
        "xz": "x-z elevation", "yz": "y-z elevation", "plan": "Plan on the plate",
        "vertical": "vertical", "axis": "column axis",
        "ref": "reference point of the loads", "footprint": "footprint (horizontal cut)",
        "section": "section perpendicular to the axis", "loads": "Loads in the column axes",
        "proj": "Projection on the plate axes", "joint": "Skewed T-joint",
        "acute": "acute side", "obtuse": "obtuse side", "plate": "plate",
        "rule": "ψ ≥ 60° (inclination ≤ 30°)",
    },
}


def _poly(points, cls: str) -> str:
    return f'<polygon class="{cls}" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in
                                                       points) + '"/>'


def _line(a, b, cls: str, marker: str = "") -> str:
    m = f' marker-end="url(#{marker})"' if marker else ""
    return (f'<line class="{cls}" x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" '
            f'y2="{b[1]:.1f}"{m}/>')


def _sub(text: str) -> str:
    """``a_{x}b`` as SVG: the subscript lowered and the rest of the text back up."""
    parts = re.split(r"_\{([^}]*)\}", text)
    out = parts[0]
    for k in range(1, len(parts), 2):
        out += (f'<tspan dy="4" font-size="75%">{parts[k]}</tspan>'
                f'<tspan dy="-4">{parts[k + 1] or "&#8203;"}</tspan>')
    return out


def _text(x: float, y: float, text: str, cls: str = "lbl", anchor: str = "start") -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" text-anchor="{anchor}">'
            f'{_sub(text)}</text>')


def elevation(t: dict, title: str, angle: float, width: float, sym: str, dim: str,
              ox: float) -> str:
    """One elevation of a column inclined by ``angle`` [degrees]: plate, concrete,
    column of perpendicular size ``width`` and its stretched cut on the plate."""
    a = math.radians(angle)
    base_y, tp = 250.0, 16.0
    cx = ox + 130.0
    top = base_y - tp  # plate top
    length = 190.0
    ux, uy = math.sin(a), -math.cos(a)  # axis direction (up)
    px, py = math.cos(a), math.sin(a)  # perpendicular (across the column)
    half = width / 2
    foot = half / math.cos(a)
    end = (cx + ux * length, top + uy * length)
    col = [(cx - foot, top), (cx + foot, top),
           (end[0] + px * half, end[1] + py * half), (end[0] - px * half, end[1] - py * half)]
    out = [_text(ox + 10, 22, title, "b"),
           f'<rect class="conc" x="{ox + 20}" y="{base_y}" width="230" height="46"/>',
           f'<rect class="plate" x="{ox + 35}" y="{top}" width="200" height="{tp}"/>',
           _poly(col, "col"),
           _poly([(cx - foot - 7, top), (cx - foot, top), (cx - foot + 7 * ux, top - 7)],
                 "weld"),
           _poly([(cx + foot, top), (cx + foot + 7, top), (cx + foot + 7 * ux, top - 7)],
                 "weld")]
    # axis, vertical and angle
    wp = (cx - ux / uy * tp, base_y)  # axis at the plate bottom
    out += [_line((wp[0] + ux * 10, wp[1] + uy * 10), (cx + ux * (length + 18),
                                                        top + uy * (length + 18)), "axis"),
            _line((cx, top), (cx, top - length - 10), "dash"),
            _text(cx - 4, top - length - 4, t["vertical"], "m", "end"),
            _text(end[0] + 14, end[1] + 10, t["axis"], "m")]
    r = 90.0
    out.append(f'<path class="arc" d="M{cx:.1f},{top - r:.1f} A{r},{r} 0 0 1 '
               f'{cx + r * ux:.1f},{top + r * uy:.1f}"/>')
    mid = a / 2
    out.append(_text(cx + (r + 8) * math.sin(mid), top - (r + 8) * math.cos(mid), sym, "b"))
    # local axes at mid-height
    h = 0.55 * length
    m = (cx + ux * h, top + uy * h)
    out += [_line(m, (m[0] + ux * 42, m[1] + uy * 42), "ls", "as"),
            _text(m[0] + ux * 46 + 4, m[1] + uy * 46, "z_{l}",
                  "lbl"),
            _line(m, (m[0] + px * 42, m[1] + py * 42), "ls", "as"),
            _text(m[0] + px * 46 + 2, m[1] + py * 46 + 12,
                  ("x" if sym == "α_{x}" else "y")
                  + "_{l}", "lbl")]
    # footprint dimension under the concrete top
    y = base_y + 30
    out += [_line((cx - foot, top + tp + 2), (cx - foot, y + 4), "dim"),
            _line((cx + foot, top + tp + 2), (cx + foot, y + 4), "dim"),
            f'<line class="dim" x1="{cx - foot:.1f}" y1="{y}" x2="{cx + foot:.1f}" y2="{y}" '
            'marker-start="url(#ad)" marker-end="url(#ad)"/>',
            _text(cx, y - 4, dim, "m", "middle"),
            f'<circle class="pt" cx="{wp[0]:.1f}" cy="{wp[1]:.1f}" r="3.5"/>',
            _text(ox + 20, base_y + 64, "● " + t["ref"], "m")]
    return "".join(out)


def plan(t: dict, ox: float) -> str:
    """Footprint of a W-shape stretched along x, with the perpendicular section dashed."""
    cx, cy = ox + 140.0, 150.0
    d, bf, tf, tw = 120.0, 110.0, 12.0, 8.0
    sx = 1 / math.cos(math.radians(25.0))

    def shape(scale: float) -> list[tuple[float, float]]:
        pts = [(-d / 2, -bf / 2), (-d / 2, bf / 2), (-d / 2 + tf, bf / 2), (-d / 2 + tf, tw / 2),
               (d / 2 - tf, tw / 2), (d / 2 - tf, bf / 2), (d / 2, bf / 2), (d / 2, -bf / 2),
               (d / 2 - tf, -bf / 2), (d / 2 - tf, -tw / 2), (-d / 2 + tf, -tw / 2),
               (-d / 2 + tf, -bf / 2)]
        return [(cx + x * scale, cy - y) for x, y in pts]

    y = cy + bf / 2 + 26
    x0, x1 = cx - d / 2 * sx, cx + d / 2 * sx
    return "".join([
        _text(ox + 10, 22, t["plan"], "b"),
        f'<rect class="plate" x="{ox + 25}" y="40" width="230" height="200"/>',
        _poly(shape(sx), "col"), _poly(shape(1.0), "ghost"),
        _line((x0, cy + bf / 2 + 4), (x0, y + 4), "dim"),
        _line((x1, cy + bf / 2 + 4), (x1, y + 4), "dim"),
        f'<line class="dim" x1="{x0:.1f}" y1="{y}" x2="{x1:.1f}" y2="{y}" '
        'marker-start="url(#ad)" marker-end="url(#ad)"/>',
        _text(cx, y - 4, "d / cos α_{x}", "m", "middle"),
        _text(ox + 25, 262, "▭ " + t["footprint"], "m"),
        _text(ox + 25, 280, "┅ " + t["section"], "m"),
    ])


def geometry(t: dict) -> str:
    return (f'<svg width="860" height="330" viewBox="0 0 860 330">{DEFS}'
            + elevation(t, t["xz"], 20.0, 70.0, "α_{x}",
                        "d / cos α_{x}", 0.0)
            + elevation(t, t["yz"], 12.0, 60.0, "α_{y}",
                        "b_{f} / cos α"
                        "_{y}", 280.0)
            + plan(t, 570.0) + "</svg>")


def loads(t: dict) -> str:
    """Forces of the column along and across its axis and their plate components, and
    the skewed T-joint of the weld."""
    a = math.radians(20.0)
    ox, top = 0.0, 250.0
    cx = 150.0
    ux, uy = math.sin(a), -math.cos(a)
    px, py = math.cos(a), math.sin(a)
    end = (cx + ux * 150, top + uy * 150)
    out = [_text(ox + 10, 22, t["loads"], "b"),
           f'<rect class="plate" x="40" y="{top}" width="230" height="14"/>',
           _poly([(cx - 30 / math.cos(a), top), (cx + 30 / math.cos(a), top),
                  (end[0] + px * 30, end[1] + py * 30), (end[0] - px * 30, end[1] - py * 30)],
                 "col"),
           _line((cx, top), (cx + ux * 200, top + uy * 200), "axis")]
    tip = (end[0] + ux * 6, end[1] + uy * 6)
    out += [_line((tip[0] + ux * 60, tip[1] + uy * 60), tip, "lc", "ac"),
            _text(tip[0] + ux * 60 + 10, tip[1] + uy * 60 + 14, "P", "b"),
            _line((end[0] - px * 70, end[1] - py * 70), (end[0] - px * 34, end[1] - py * 34),
                  "lt", "at"),
            _text(end[0] - px * 76, end[1] - py * 76 - 6, "V", "b")]
    # plate components at the reference point
    rp = (cx - ux / uy * 14, top + 14)
    out += [f'<circle class="pt" cx="{rp[0]:.1f}" cy="{rp[1]:.1f}" r="3.5"/>',
            _text(300, 60, t["proj"], "b"),
            _text(300, 90, "P_{z} = P cos α + V sin α"),
            _text(300, 114, "H_{x} = −P sin α + V cos α"),
            _text(300, 138, "M_{y} = M − P_{z}·t_{p}·tan α"),
            _text(300, 168, "3D: F = V_{x} x"
                            "_{l} + V"
                            "_{y} y"
                            "_{l} − P z"
                            "_{l}", "m"),
            _text(300, 186, "M = M_{x} x"
                            "_{l} + M"
                            "_{y} y"
                            "_{l} → (Mx, My, Mz)", "m")]
    # skewed T-joint
    jx, jy = 640.0, 250.0
    psi = math.radians(70.0)
    wx, wy = math.cos(psi), -math.sin(psi)  # wall direction (up, leaning to +x)
    t_w, w = 14.0, 26.0
    wall = [(jx, jy), (jx + t_w, jy), (jx + t_w + wx * 150, jy + wy * 150),
            (jx + wx * 150, jy + wy * 150)]
    acute = [(jx + t_w, jy), (jx + t_w + w, jy), (jx + t_w + w * wx, jy + w * wy)]
    obt = [(jx, jy), (jx - w, jy), (jx + w * wx, jy + w * wy)]
    out += [_text(560, 22, t["joint"], "b"),
            f'<rect class="plate" x="530" y="{jy}" width="260" height="16"/>',
            _poly(wall, "col"), _poly(acute, "weld"), _poly(obt, "weld"),
            f'<path class="arc" d="M{jx + t_w + 70:.1f},{jy:.1f} A70,70 0 0 0 '
            f'{jx + t_w + 70 * wx:.1f},{jy + 70 * wy:.1f}"/>',
            _text(jx + t_w + 76, jy - 22, "ψ", "b"),
            _text(jx + t_w + 8, jy + 36, t["acute"] + ":", "m"),
            _text(jx + t_w + 8, jy + 52, "t_{e} = w cos(ψ/2)", "m"),
            _text(jx - 100, jy + 36, t["obtuse"] + ":", "m"),
            _text(jx - 100, jy + 52, "t_{e} = w sin(ψ/2)", "m"),
            _text(560, 318, t["rule"], "lbl")]
    return f'<svg width="860" height="330" viewBox="0 0 860 330">{DEFS}' + "".join(out) + "</svg>"


FIGURES = {"geometria": geometry, "cargas": loads}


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
            for name, draw in FIGURES.items():
                page.set_content(f"<!doctype html><meta charset=utf-8>{STYLE}"
                                 f"<div class=card>{draw(texts)}</div>")
                path = OUT / lang / f"columna_inclinada_{name}.png"
                page.locator(".card").screenshot(path=str(path))
                print(path)
        browser.close()


if __name__ == "__main__":
    main()
