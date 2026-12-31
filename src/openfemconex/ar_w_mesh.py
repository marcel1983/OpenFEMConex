# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Mesh of the end of a W-shape brace, its web in the plane of the gusset, and of the parts
that join it to the gusset, for :mod:`.ar_mesh`.

The brace stops short of the gusset. On each side of its web and of the gusset goes a tee,
two angles back to back (meshed as one tee) or a plate; on the outer face of each flange, or
of its reinforcing plate, two angles. Each part is meshed on its own:

* its bolts follow the mean motion of the nodes around each hole, as in the other joints.
  Those on the flanges are perpendicular to them, so inclined in the axes of the model
  (:attr:`.ar_mesh.Bolt.frame`);
* its longitudinal fillets are springs from the edges of the part to the brace. The
  transverse fillet at the end of a part is left out: its strength is not counted;
* contact without friction with the gusset and with the web or the flange.

The fillers between a web part and the thinner of the web and the gusset are taken as rigid:
bolts, fillets and contacts go through them, and the bolts lose the strength of AISC 360-22
J5.2. The fillets of the root of the W shape and of the parts are not modelled.
"""

from __future__ import annotations

import numpy as np
from openconex.connections.bracing.brace import BraceBolts, joint_of, steel_grade
from openconex.connections.bracing.wbrace import (
    ClawAngles,
    PartKind,
    PartWeld,
    WebParts,
    claw_angle,
    flange_face,
)
from openconex.connections.splice.splice import filler_factor
from openconex.core.shapes import aisc_shapes

from openfemconex.holes import hole_diameter
from openfemconex.mesh import MeshError
from openfemconex.model import E_STEEL, Steel
from openfemconex.shear_tab_fem import K_CLAMP, _Grid

__all__ = ["bolt_stations", "build_w", "part_ends", "tee_stem", "web_face"]

FLANGE_DEPTH = 30.0
"""Nodes of a flange that follow a bolt: up to this distance along the bolt [mm]."""


def tee_stem(label: str) -> float:
    """Thickness of the stem of a tee of the catalogue."""
    return float(aisc_shapes().get(label).properties["tw"] or 0.0)


def web_face(brace) -> float:
    """From the middle of the gusset to the inner face of the parts on the web."""
    return max(brace.gusset.thickness, brace.section.tw) / 2


def bolt_stations(brace, part: WebParts | ClawAngles) -> tuple[list[float], list[float]]:
    """Bolts of a part along the brace, from the work point: (on the gusset, on the
    brace; none when it is welded)."""
    far, g, m = joint_of(brace).s_start, part.gusset, part.brace
    on_brace = [brace.section_end + m.end + i * m.pitch for i in range(m.rows)] \
        if isinstance(m, BraceBolts) else []
    return [far - i * g.pitch for i in range(g.rows)], on_brace


def part_ends(brace, part: WebParts | ClawAngles) -> tuple[float, float]:
    """Start and end of a part along the brace, from the work point."""
    on_gusset, on_brace = bolt_stations(brace, part)
    end = on_brace[-1] + part.gusset.end if on_brace \
        else brace.section_end + part.brace.length  # type: ignore[union-attr]
    return on_gusset[-1] - part.gusset.end, end


def _holes(positions: list[float], d: float) -> list[float]:
    """Mesh lines at the edges and the middle of the holes of the bolts of diameter ``d``."""
    return [v + k * hole_diameter(d) / 2 for v in positions for k in (-1, 0, 1)]


def _cells(grid: _Grid, p, ss, ts, ys, solid) -> list:
    """Hexahedra between the lines along the brace, across it and out of the gusset plane
    whose centre (t, y) is ``solid``."""
    out = []
    for t0, t1 in zip(ts, ts[1:], strict=False):
        for y0, y1 in zip(ys, ys[1:], strict=False):
            if solid((t0 + t1) / 2, (y0 + y1) / 2):
                out += [[grid.node(*p.along(s, t, y)) for y in (y0, y1)
                         for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
                        for s0, s1 in zip(ss, ss[1:], strict=False)]
    return out


def _snap(lines: list[float], keys) -> list[float]:
    for v in keys:
        lines[int(np.argmin(np.abs(np.asarray(lines) - v)))] = v
    return lines


def _signed(a: list[float], k: float) -> list[float]:
    return a if k > 0 else [-v for v in reversed(a)]


def _steel(grade: str, conn) -> Steel:
    st = steel_grade(grade, conn.library)
    return Steel(st.Fy, st.Fu)


def build_w(b, conn, p, end: float, poly, FEXX: float) -> None:
    """The W shape from its end to ``end``, its reinforcing plates and its parts."""
    from openfemconex.ar_mesh import (
        _add_plates,
        _layers,
        _lines,
        _merge,
        _refined,
        _within,
        plate_span,
    )

    brace, h = p.brace, b.size
    sec, joint, tg = brace.section, brace.w_end, brace.gusset.thickness
    H, W, tw = sec.height / 2, sec.width / 2, sec.tw / 2
    plates = plate_span(brace)
    start, reduced = brace.section_end, brace.reduced_section
    near = max(reduced, plates[1] if plates else 0.0) + sec.height / 2
    along, across, out = [reduced, *plates], [], [-W, W, -tw, tw]
    snap_s, snap_t = [reduced, *plates], []
    if joint.web is not None:
        half = joint.web.section.width / 2
        m = joint.web.brace
        if isinstance(m, BraceBolts):
            along += _holes(bolt_stations(brace, joint.web)[1], m.bolt.diameter)
            across += _holes([(i - (m.lines - 1) / 2) * m.gage for i in range(m.lines)],
                             m.bolt.diameter)
        else:
            across, snap_t = [-half, half], [-half, half]
            along.append(start + m.length)
            snap_s.append(start + m.length)
    if joint.flanges is not None:
        m = joint.flanges.brace
        if isinstance(m, BraceBolts):
            along += _holes(bolt_stations(brace, joint.flanges)[1], m.bolt.diameter)
            line = tg / 2 + m.gage_heel
            out += _holes([-line, line], m.bolt.diameter)
        else:
            along.append(start + m.length)
            snap_s.append(start + m.length)
    pw = brace.plates.width / 2 if plates else 0.0
    if plates:
        out += [-pw, pw]
    ss = _snap(_refined(along, start, end, (start, min(near, end)), 1.3 * h), snap_s)
    inner = _lines(_merge([v for v in across if abs(v) < H - sec.t], h,
                          (-H + sec.t, H - sec.t)), -H + sec.t, H - sec.t, 1.6 * h)
    ts = _layers(-H, -H + sec.t, 2)[:-1] + _snap(inner, snap_t) + _layers(H - sec.t, H, 2)[1:]
    ys = _snap(_lines(_merge([v for v in out if abs(v) < W], 0.7 * h, (-W, W, -tw, tw)),
                      -W, W, 1.5 * h), [-pw, pw] if plates and pw < W else [])
    ys = sorted({*ys, 0.0})
    grid = _Grid(b.nodes, 0)
    cells = _cells(grid, p, ss, ts, ys, lambda t, y: abs(t) > H - sec.t or abs(y) < tw)
    name = f"{p.role}.brace"
    if plates:
        r = brace.plates
        spans = _within(ss, *plates)
        lines = [spans[0][0], *[s1 for _, s1 in spans]]
        width = [v for v in ys if abs(v) <= pw + 1e-3]
        extra = [c for k in (1.0, -1.0) for c in _cells(
            grid, p, lines, _signed(_layers(H, H + r.thickness, 2), k), width,
            lambda t, y: True)]
        _add_plates(b, conn, p, extra, f"{name}.plates")
    b.add(name, cells, _steel(brace.grade, conn), "brace",
          lambda x, y, z: p.axis(x, z)[0] > near, p.role)
    if joint.web is not None:
        _web_parts(b, conn, p, poly, FEXX, name)
    if joint.flanges is not None:
        _claws(b, conn, p, poly, FEXX, name, bool(plates))


def _part_lines(b, brace, part) -> list[float]:
    """Mesh lines of a part along the brace."""
    from openfemconex.ar_mesh import _span

    s0, s1 = part_ends(brace, part)
    on_gusset, on_brace = bolt_stations(brace, part)
    keys = [s0, s1, brace.section_end, *_holes(on_gusset, part.gusset.bolt.diameter)]
    if on_brace:
        keys += _holes(on_brace, part.brace.bolt.diameter)
    return _snap(_span(keys, 1.2 * b.size), [brace.section_end])


def _direction(p) -> np.ndarray:
    return np.array([p.frame.e[0], 0.0, p.sign * p.frame.e[1]])


def _web_parts(b, conn, p, poly, FEXX: float, name: str) -> None:
    from openconex.connections.bracing.brace import _inside

    from openfemconex.ar_mesh import _bearing, _layers, _span

    brace, h = p.brace, b.size
    web, sec, tg = brace.w_end.web, brace.section, brace.gusset.thickness
    part, g, m = web.section, web.gusset, web.brace
    steel, st = _steel(web.grade, conn), steel_grade(brace.grade, conn.library)
    gus = steel_grade(brace.gusset.grade, conn.library)
    face, half, t = web_face(brace), part.width / 2, part.t
    on_gusset, on_brace = bolt_stations(brace, web)
    lines = [(i - (g.lines - 1) / 2) * g.gage for i in range(g.lines)]
    rib = {PartKind.TEE: lambda: tee_stem(part.label) / 2, PartKind.ANGLES: lambda: t,
           PartKind.PLATE: lambda: 0.0}[part.kind]()
    ss = _part_lines(b, brace, web)
    keys = [-half, half, *_holes(lines, g.bolt.diameter)]
    if isinstance(m, BraceBolts):
        keys += _holes([(i - (m.lines - 1) / 2) * m.gage for i in range(m.lines)],
                       m.bolt.diameter)
    ts = _span(keys, 1.2 * h)
    if rib:
        ts = sorted({*[v for v in ts if abs(v) > rib + 0.3 * h], -rib, 0.0, rib})
    ys = _layers(face, face + t, 2)
    if rib:
        ys = ys[:-1] + _span([face + t, face + part.depth], 1.5 * h)
    r_g = min(g.bolt.Fnv * g.bolt.area * filler_factor(max(sec.tw - tg, 0.0)),
              _bearing(g.bolt, t, steel.Fu), _bearing(g.bolt, tg, gus.Fu) / 2)
    reach = 4.0 + abs(sec.tw - tg) / 2
    for i, k in enumerate((-1.0, 1.0)):
        grid = _Grid(b.nodes, 0)
        q = f"{p.role}.web_part{i + 1}"
        b.add(q, _cells(grid, p, ss, ts, _signed(ys, k),
                        lambda v, y: abs(y) < face + t or abs(v) < rib),
              steel, "web_part", role=p.role)
        for n, (s, v) in enumerate((s, v) for s in on_gusset for v in lines):
            b.bolt(f"{p.role}.part_gusset", n, 1, p.along(s, v, k * face), g.bolt, q, p.gusset,
                   r_g, K_CLAMP)
        if isinstance(m, BraceBolts):
            r_m = min(m.bolt.Fnv * m.bolt.area * filler_factor(max(tg - sec.tw, 0.0)),
                      _bearing(m.bolt, t, steel.Fu), _bearing(m.bolt, sec.tw, st.Fu) / 2)
            for n, (s, v) in enumerate((s, (j - (m.lines - 1) / 2) * m.gage) for s in on_brace
                                       for j in range(m.lines)):
                b.bolt(f"{p.role}.part_brace", n, 1, p.along(s, v, k * face), m.bolt, q, name,
                       r_m, K_CLAMP)
        else:
            leg = max(m.size - max(tg - sec.tw, 0.0) / 2, 0.1)
            for n, side in enumerate((-half, half)):
                ids = b.select(q, lambda x, y, z, v=side, y0=k * face: abs(y - y0) < 1e-3
                               and abs(p.axis(x, z)[1] - v) < 1e-3
                               and p.axis(x, z)[0] > brace.section_end - 1e-3)
                b.weld(f"{p.role}.part_weld", ids, _direction(p), name, lambda x, y, z: (x, y, z),
                       lambda x, y, z: 1.0, leg, FEXX, mean=True, line=2 * i + n, reach=reach)

        def on_face(x, y, z, y0=k * face) -> bool:
            return abs(y - y0) < 1e-3

        def on_web(x, y, z) -> bool:
            s, v = p.axis(x, z)
            return s > brace.section_end - 1e-3 and abs(v) < sec.height / 2 - sec.t

        b.contact(q, on_face, 1, int(k), p.gusset, lambda x, y, z: _inside(poly, p.local(x, z)),
                  E_STEEL / t, reach=reach)
        b.contact(q, on_face, 1, int(k), name, on_web, E_STEEL / t, reach=reach)


def _claws(b, conn, p, poly, FEXX: float, name: str, plates: bool) -> None:
    from openconex.connections.bracing.brace import _inside

    from openfemconex.ar_mesh import _bearing, _layers, _span

    brace, h = p.brace, b.size
    claws, sec, half = brace.w_end.flanges, brace.section, brace.gusset.thickness / 2
    a, g, m = claw_angle(claws), claws.gusset, claws.brace
    steel, st = _steel(claws.grade, conn), steel_grade(brace.grade, conn.library)
    gus = steel_grade(brace.gusset.grade, conn.library)
    F, t = flange_face(brace), a.t
    on_gusset, on_brace = bolt_stations(brace, claws)
    if isinstance(m, PartWeld) and half + a.leg_flange > sec.width / 2 + 1.0:
        raise MeshError("los ángulos sobresalen del ala del arriostre: no hay dónde soldar su "
                        "punta; use un ala de ángulo más corta")
    ss = _part_lines(b, brace, claws)
    ts = _layers(F, F + t, 2)[:-1] + _span(
        [F + t, F + a.leg_gusset, *_holes([F + g.gage_heel], g.bolt.diameter)], 1.2 * h)
    keys = [half + t, half + a.leg_flange]
    if isinstance(m, BraceBolts):
        keys += _holes([half + m.gage_heel], m.bolt.diameter)
    ys = _layers(half, half + t, 2)[:-1] + _span(keys, 1.2 * h)
    r_g = min(g.bolt.Fnv * g.bolt.area, _bearing(g.bolt, t, steel.Fu),
              _bearing(g.bolt, 2 * half, gus.Fu) / 2)
    e = _direction(p)
    count = 0
    for i, k in enumerate((1.0, -1.0)):
        # away from the flange: the direction of its bolts
        n = k * np.array([p.frame.n[0], 0.0, p.sign * p.frame.n[1]])
        frame = np.array([e, [0.0, 1.0, 0.0], n])
        for j, side in enumerate((-1.0, 1.0)):
            grid = _Grid(b.nodes, 0)
            q = f"{p.role}.claw{2 * i + j + 1}"
            b.add(q, _cells(grid, p, ss, _signed(ts, k), _signed(ys, side),
                            lambda v, y: abs(v) < F + t or abs(y) < half + t),
                  steel, "claw", role=p.role)
            for r, s in enumerate(on_gusset):
                b.bolt(f"{p.role}.claw_gusset", i * g.rows + r, 1,
                       p.along(s, k * (F + g.gage_heel), side * half), g.bolt, q, p.gusset, r_g,
                       K_CLAMP)
            if isinstance(m, BraceBolts):
                r_m = min(m.bolt.Fnv * m.bolt.area, _bearing(m.bolt, t, steel.Fu),
                          _bearing(m.bolt, sec.t, st.Fu))
                for s in on_brace:
                    b.bolt(f"{p.role}.claw_brace", count, 2,
                           p.along(s, k * F, side * (half + m.gage_heel)), m.bolt, q, name, r_m,
                           K_CLAMP, frame=frame, depth=FLANGE_DEPTH + F - sec.height / 2)
                    count += 1
            else:
                _claw_welds(b, p, m, q, name, 2 * (2 * i + j), k * F, side,
                            (half, half + a.leg_flange), FEXX)
            b.contact(q, lambda x, y, z, y0=side * half: abs(y - y0) < 1e-3, 1, int(side),
                      p.gusset, lambda x, y, z: _inside(poly, p.local(x, z)), E_STEEL / t)
            width = min(brace.plates.width, sec.width) / 2 if plates else sec.width / 2
            b.contact(q, lambda x, y, z, v=k * F: abs(p.axis(x, z)[1] - v) < 1e-3,
                      tuple(float(v) for v in n), 1, f"{name}.plates" if plates else name,
                      lambda x, y, z, width=width: abs(y) < width + 1e-3
                      and p.axis(x, z)[0] > brace.section_end - 1e-3, E_STEEL / t)


def _claw_welds(b, p, weld: PartWeld, part: str, name: str, line: int, face: float, side: float,
                edges: tuple[float, float], FEXX: float) -> None:
    """Fillets along the heel and the toe of a claw angle on the flange."""
    for n, y0 in enumerate(edges):
        if n == 0 and not weld.heel:
            continue
        ids = b.select(part, lambda x, y, z, y0=side * y0: abs(y - y0) < 1e-3
                       and abs(p.axis(x, z)[1] - face) < 1e-3
                       and p.axis(x, z)[0] > p.brace.section_end - 1e-3)
        b.weld(f"{p.role}.claw_weld", ids, _direction(p), name, lambda x, y, z: (x, y, z),
               lambda x, y, z: 1.0, weld.size, FEXX, mean=True, line=line + n)
