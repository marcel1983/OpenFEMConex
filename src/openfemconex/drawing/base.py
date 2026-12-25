# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The drawing of a base plate: its pieces, that the 3D view draws in another way, with the
anchors, the concrete, the welds and the dimensions. Units: mm; z = 0 is the bottom of the
plate."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from openfemconex.drawing.detail import (
    FRONT,
    PLAN,
    SIDE,
    Bolts,
    Detail,
    Dim,
    Item,
    Line,
    View,
    Weld,
)
from openfemconex.i18n import tr

__all__ = ["base_plate"]

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def _box(x0, x1, y0, y1, z0, z1):
    import pyvista as pv

    return pv.Box(bounds=(x0, x1, y0, y1, z0, z1))


def _prism(points, along):
    from openfemconex.scenes import _prism as prism

    return prism(points, along)


def _cylinder(x: float, y: float, z0: float, z1: float, diameter: float, sides: int = 24):
    import pyvista as pv

    return pv.Cylinder(center=(x, y, (z0 + z1) / 2), direction=(0, 0, 1), radius=diameter / 2,
                       height=z1 - z0, resolution=sides)


def _column(m) -> list[Any]:
    """The end of the column, inclined or not, cut at the top of the plate."""
    from openfemconex.model import SectionKind

    s = m.section
    size = max(s.d, s.bf or s.d, s.d2)
    height = 2.2 * size
    (a, b), (c, e) = m.footprint_matrix()
    ox, oy = m.column_offset(m.tp + height)

    def at(u: float, v: float, z: float) -> tuple[float, float, float]:
        t = (z - m.tp) / height
        return m.ex + a * u + b * v + t * ox, m.ey + c * u + e * v + t * oy, z

    top = np.array(at(0, 0, m.tp + height)) - at(0, 0, m.tp)
    if s.kind is SectionKind.HSS_ROUND:
        import pyvista as pv

        angles = np.linspace(0, 2 * math.pi, 41)[:-1]
        rings = [[at(r * math.cos(t), r * math.sin(t), m.tp) for t in angles]
                 for r in (s.d / 2, s.d / 2 - s.t)]
        points = np.concatenate([np.array(r) + k * top for r in rings for k in (0, 1)])
        n = len(angles)
        faces: list[int] = []
        for i in range(n):
            j = (i + 1) % n
            for q in ((i, j, n + j, n + i), (2 * n + j, 2 * n + i, 3 * n + i, 3 * n + j),
                      (j, i, 2 * n + i, 2 * n + j), (n + i, n + j, 3 * n + j, 3 * n + i)):
                faces += [4, *q]
        return [pv.PolyData(points, faces=np.array(faces))]
    if s.kind is SectionKind.HSS_RECT:
        d, w, t = s.d / 2, s.bf / 2, s.t
        boxes = [(-d, -w, -d + t, w), (d - t, -w, d, w), (-d + t, -w, d - t, -w + t),
                 (-d + t, w - t, d - t, w)]
    else:
        boxes = s.boxes()
    return [_prism([at(x0, y0, m.tp), at(x1, y0, m.tp), at(x1, y1, m.tp), at(x0, y1, m.tp)],
                   top) for x0, y0, x1, y1 in boxes]


def _lug(m) -> list[Any]:
    lug, depth = m.lug, m.lug.embedment + m.concrete.grout
    t, w = lug.thickness / 2, lug.width / 2
    boxes = {"strong": [(-t, t, -w, w)], "weak": [(-w, w, -t, t)],
             "both": [(-t, t, -w, w), (-w, -t, -t, t), (t, w, -t, t)]}[lug.direction]
    return [_box(m.ex + x0, m.ex + x1, m.ey + y0, m.ey + y1, -depth, 0.0)
            for x0, x1, y0, y1 in boxes]


def _stiffener(s, tp: float):
    (x0, y0), (dx, dy), t = s.origin, s.direction, s.thickness
    n = np.array([-dy, dx, 0.0])
    outline = [(0.0, 0.0), (s.length, 0.0), (s.length, s.end_height), (0.0, s.height)]
    if s.end_height < 0.5:
        outline.pop(2)
    return _prism([np.array([x0 + r * dx, y0 + r * dy, tp + h]) - n * t / 2
                   for r, h in outline], n * t)


def _braces(m, grades: list[str]) -> list[tuple[str, Any]]:
    """Gussets, with one name for those of the same steel, and the end of each brace."""
    from openfemconex.scenes import _brace_profile

    out = []
    axis = (m.ex, m.ey)
    for i, g in enumerate(m.gussets):
        def at(u, w, b=0.0, g=g) -> np.ndarray:
            return np.array(g.to_global(u, w, m.tp, axis, b))

        normal = at(0, 0, 1) - at(0, 0, 0)
        t = g.thickness
        plate = _prism([at(u, w, -t / 2) for u, w in g.outline], normal * t)
        out.append((f"cartela {grades.index(grades[i])}", plate))
        if g.brace is not None:
            from openfemconex.ar_scene import brace_end

            out += [(f"arriostre {i}", p.mesh) for p in brace_end(
                g.brace, g.ec, lambda p, b=0.0, at=at: at(*p, b), "arriostre")]
            continue
        du, dw = g.direction
        along = (at(g.wp[0] + du, g.wp[1] + dw) - at(*g.wp)) * g.length
        for part in _brace_profile(g):
            ring = [at(g.wp[0] + g.start * du + a * dw, g.wp[1] + g.start * dw - a * du, b)
                    for a, b in part]
            out.append((f"arriostre {i}", _prism(ring, along)))
    return out


def _rebar(m, bottom: float) -> list[Line]:
    """Bars and ties of the pedestal in the elevations."""
    r, c = m.rebar, m.concrete
    bars = r.positions(c.N, c.B) if r is not None else []
    out: list[Line] = []
    if not bars:
        return out
    top = -c.grout - r.cover - r.tie_diameter
    layer = "S-FNDN-RBAR"
    for view, k in ((FRONT, 0), (SIDE, 1)):
        for v in sorted({round(p[k], 1) for p in bars}):
            p = [0.0, 0.0]
            p[k] = v
            out.append(Line(view, (*p, bottom), (*p, top), layer))
        z, half = top + r.tie_diameter / 2, (c.N, c.B)[k] / 2 - r.cover - r.tie_diameter / 2
        while z > bottom + r.cover:
            p, q = [0.0, 0.0], [0.0, 0.0]
            p[k], q[k] = -half, half
            out.append(Line(view, (*p, z), (*q, z), layer, 35))
            z -= r.tie_spacing
    return out


def base_plate(data: dict[str, Any], units=None) -> Detail:
    """The drawing data of one base plate, from a project tree that has only it
    (:func:`openfemconex.base_plates.tree`)."""
    from openconex.core.bolting import base_plate_hole
    from openconex.io.project import Project
    from openconex.units import Kind, from_internal

    from openfemconex.drawing.types import fillet, section
    from openfemconex.extras import parse_extras, split_data
    from openfemconex.study import Study
    from openfemconex.tb_scene import Part

    base, ext = split_data(data)
    project = Project.model_validate(base)
    extras = parse_extras(project, ext)
    m = Study(project, extras=extras).model()
    bp, own = project.base_plate, data["base_plate"]
    c, grout = m.concrete, m.concrete.grout
    d = m.anchor.diameter
    known = bool(bp.pedestal_N and bp.pedestal_B)
    deep = -grout - m.anchor.hef - max(6 * d, 0.35 * m.anchor.hef)
    if m.lug is not None:
        deep = min(deep, -grout - 1.3 * m.lug.embedment)
    solids: list[tuple[str, Any]] = [("columna", s) for s in _column(m)]
    solids.append(("placa base", _box(-m.N / 2, m.N / 2, -m.B / 2, m.B / 2, 0.0, m.tp)))
    solids.append(("concreto", _box(-c.N / 2, c.N / 2, -c.B / 2, c.B / 2, deep, -grout)))
    if grout > 0:
        solids.append(("mortero", _box(-m.N / 2, m.N / 2, -m.B / 2, m.B / 2, -grout, 0.0)))
    try:
        washer_t = base_plate_hole(from_internal(d, Kind.LENGTH, "in"))[2]
    except ValueError:
        washer_t = 0.0
    given = project.quantity(bp.washer_thickness, Kind.LENGTH) if bp.washer_thickness else 0.0
    washer_t = given or washer_t
    half, head = m.anchor.washer / 2, m.tp + (washer_t or 0.25 * d)
    for a in m.anchors:
        end = -grout - m.anchor.hef
        solids.append(("anclas", _cylinder(a.x, a.y, end - 1.2 * d, head + 1.8 * d, d)))
        solids.append(("anclas", _box(a.x - half, a.x + half, a.y - half, a.y + half, m.tp,
                                      head)))
        solids.append(("anclas", _cylinder(a.x, a.y, head, head + 0.9 * d, 1.75 * d, 6)))
        solids.append(("anclas", _cylinder(a.x, a.y, end - 0.9 * d, end, 1.75 * d, 6)))
    if m.lug is not None:
        solids += [("llave de cortante", s) for s in _lug(m)]
    solids += [("rigidizadores", _stiffener(s, m.tp)) for s in m.stiffeners]
    solids += _braces(m, [b.gusset.grade for b in extras.braces])

    fc = own.get("fc")
    column = bp.column if isinstance(bp.column, str) else (
        m.section.name or getattr(bp.column, "name", "") or "")
    grade = project.base_plate_model().column.grade
    cross = f" + {section(extras.cross.name)}" if extras.cross else ""
    stiff = extras.stiffeners
    items = {
        "columna": Item("Columna", grade, section(column) + cross, True, layer="S-COLS"),
        "placa base": Item("Placa base", bp.plate_grade),
        "rigidizadores": Item("Rigidizador", stiff.grade if stiff else ""),
        "llave de cortante": Item("Llave de cortante",
                                  bp.shear_lug.grade if bp.shear_lug else ""),
        "concreto": Item("Concreto", member=True, layer="S-FNDN", along=Z, clear=True,
                         note=(tr("CONCRETO f'c = {fc}", fc=fc),
                               (c.N / 2 - 0.06 * c.N, 0.0, 0.75 * deep))),
        "mortero": Item("Mortero", member=True, layer="S-FNDN", clear=True, along=Z,
                        note=(lambda fmt: tr("MORTERO DE NIVELACIÓN {t}", t=fmt.length(grout)),
                              (0.46 * m.N, 0.0, -grout / 2)))}
    welds: list[Weld] = []
    pending: list[str] = []
    notes: list = []
    s = m.section
    side = m.ex + s.d / 2
    welds.append(fillet("Columna a la placa base", (side, m.ey, m.tp),
                        0.0 if m.cjp or not bp.flange_weld else m.weld, sides="arrow",
                        around=True, zero="CJP" if m.cjp else ""))
    if not m.cjp and not bp.flange_weld:
        pending.append(tr("soldadura de la columna a la placa base"))
    if m.lug is not None:
        t = m.lug.thickness / 2 if m.lug.direction != "weak" else m.lug.width / 2
        welds.append(fillet("Llave de cortante a la placa base", (m.ex + t, m.ey, 0.0),
                            project.quantity(bp.shear_lug.weld, Kind.LENGTH), zero=""))
    if m.stiffeners:
        # the one that shows best in the elevation
        k = max(range(len(m.stiffeners)), key=lambda i: m.stiffeners[i].direction[0])
        f = m.stiffeners[k]
        size = stiff.weld or 0.0
        p = [f.origin[i] + 0.7 * f.length * f.direction[i] for i in (0, 1)]
        many = {"quantity": len(m.stiffeners), "zero": ""}
        welds.append(fillet("Rigidizador a la placa base", (*p, m.tp), size, **many))
        welds.append(fillet("Rigidizador a la columna", (*f.origin, m.tp + 0.6 * f.height),
                            size, **many))
        if not size:
            pending.append(tr("soldadura de los rigidizadores"))
    axis = (m.ex, m.ey)
    for i, g in enumerate(m.gussets):
        brace = extras.braces[i]
        items.setdefault(f"cartela {i}", Item("Cartela", brace.gusset.grade))
        items[f"arriostre {i}"] = Item(f"{tr('Arriostre')} {brace.name or i + 1}",
                                       brace.grade, section(brace.section.label), True,
                                       2 if brace.section.kind.value == "double_angle" else 1,
                                       layer="S-BRAC")
        view = FRONT if g.face[1] == "x" else SIDE
        us = [u for u, w in g.outline if w < 1.0]
        ws = [w for u, w in g.outline if u < 1.0]
        welds.append(fillet("Cartela a la placa base",
                            g.to_global(0.6 * max(us or [100.0]), 0.0, m.tp, axis),
                            g.weld_plate, view))
        if g.welded_column:
            welds.append(fillet("Cartela a la columna",
                                g.to_global(0.0, 0.6 * max(ws or [100.0]), m.tp, axis),
                                g.weld_column, view))
    if m.gussets:
        notes.append(tr("La unión de cada arriostre con su cartela no está en este plano: sus "
                        "pernos, agujeros y soldaduras son los del diseño del arriostre."))
        if any(b.bolts or b.lap or b.w_end for b in extras.braces):
            pending.append(tr("agujeros de las cartelas para los pernos del arriostre"))

    hef = m.anchor.hef
    rods = Bolts("Anclas", bp.rod_grade, d, "anclas", m.anchor.hole,
                 row=lambda fmt: tr("embebido {h}", h=fmt.length(hef)))
    if not bp.hef:
        pending.append(tr("longitud embebida de las anclas"))
    pending.append(tr("proyección y longitud de rosca de las anclas"))
    if not known:
        pending.append(tr("dimensiones del pedestal o de la zapata"))
    washer = m.anchor.washer
    notes.append(lambda fmt: tr(
        "Tuerca y arandela de placa en cada ancla: {w} x {w}, espesor {t}.",
        w=fmt.length(washer), t=fmt.length(washer_t) if washer_t else tr("POR DEFINIR")))
    if m.anchor.welded_washers:
        notes.append(tr("Arandelas de placa soldadas a la placa base; el tamaño de la "
                        "soldadura está por definir."))
    if m.rebar is not None:
        r = m.rebar
        notes.append(lambda fmt: tr(
            "Refuerzo del pedestal: {n} barras Ø{d}; estribos Ø{t} @ {s}, {k} en la parte "
            "superior; recubrimiento {c}.", n=r.bars, d=fmt.length(r.bar_diameter),
            t=fmt.length(r.tie_diameter), s=fmt.length(r.tie_spacing), k=r.top_ties,
            c=fmt.length(r.cover)))
    if m.hairpins is not None:
        h = m.hairpins
        notes.append(lambda fmt: tr(
            "Horquillas sobre cada ancla: {n} Ø{d}, ramas de {l}.", n=h.count,
            d=fmt.length(h.diameter), l=fmt.length(h.leg_length)))
    if m.tilted:
        notes.append(tr("Columna inclinada: {x}° en la elevación y {y}° en la vista lateral.",
                        x=f"{m.tilt_x:g}", y=f"{m.tilt_y:g}"))
    if m.lug is not None:
        notes.append(tr("Dejar en el concreto un hueco para la llave de cortante, que se "
                        "rellena con el mortero."))

    xs, ys = sorted({round(a.x, 2) for a in m.anchors}), sorted({round(a.y, 2)
                                                                 for a in m.anchors})
    left, low = -c.N / 2, -c.B / 2
    top = -grout
    dims = [Dim([(x, low, 0) for x in (-m.N / 2, *xs, m.N / 2)], view=PLAN),
            Dim([(left, y, 0) for y in (-m.B / 2, *ys, m.B / 2)], True, PLAN),
            Dim([(left, 0, z) for z in (top - hef, top, *((0.0,) if grout else ()), m.tp)],
                True)]
    if known:
        dims.append(Dim([(-c.N / 2, low, 0), (c.N / 2, low, 0)], view=PLAN, row=1))
        dims.append(Dim([(left, -c.B / 2, 0), (left, c.B / 2, 0)], True, PLAN, 1))
    if m.lug is not None:
        dims.append(Dim([(left, 0, top - m.lug.embedment), (left, 0, top)], True, SIDE))
    if m.stiffeners:
        h = max(f.height for f in m.stiffeners)
        dims.append(Dim([(left, 0, m.tp), (left, 0, m.tp + h)], True))
    if m.ex or m.ey:
        dims.append(Dim([(0, 0, deep), (m.ex, 0, deep)]))
        dims.append(Dim([(0, 0, deep), (0, m.ey, deep)], view=SIDE))
    present = {n for n, _ in solids}
    items = {k: v for k, v in items.items() if k in present}
    span = 1.05 * max(c.N, c.B) / 2
    axes = [Line(PLAN, (-span, 0, 0), (span, 0, 0)), Line(PLAN, (0, -span, 0), (0, span, 0)),
            *_rebar(m, deep)]
    views = [View(FRONT, "ELEVACIÓN", tuple(-v for v in Y)),
             View(SIDE, "VISTA LATERAL", X), View(PLAN, "PLANTA", Z, Y)]
    name = (ext.get("connection") or project.info.name or tr("Placa base"))
    return Detail(str(name), tr("Placa base"), [Part(mesh, "", 1.0, n) for n, mesh in solids],
                  items, views, [rods], welds, dims, notes, pending, electrode=bp.electrode,
                  axes=axes)
