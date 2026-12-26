# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The end of a brace or of a member of a truss on its gusset, for the converters of the bracing
connections and of the truss joints. The gusset is in a vertical plane, y = 0 of the
joint unless another is given."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import numpy as np
from openconex.connections.bracing.brace import Brace, BraceBolts, BraceKind, frame_of, joint_of
from openconex.connections.bracing.wbrace import PartKind, PartWeld, flange_face

from openfemconex.ar_mesh import SLOT_CLEARANCE, bolt_lines, plate_span
from openfemconex.free_joint import Cut, Member, Plate, Slot, Weld
from openfemconex.free_joint.pieces import shape_of
from openfemconex.free_joint_catalog.common import (
    Conversion,
    NotYet,
    bolts,
    double,
    edge,
    fitting,
    rect,
)
from openfemconex.i18n import tr

__all__ = ["brace_end"]

X = np.array([1.0, 0.0, 0.0])
CARRIES = ("N", "Vy", "Vz", "My")
"""The end of a brace moves sideways, and does not twist nor turn out of the plane of the gusset, as
in the models of the catalogue."""


def _vector(v) -> tuple[float, float, float]:
    return tuple(float(q) for q in v)  # type: ignore[return-value]


class _End:
    """The axes of one brace: ``e`` along it and ``n`` across it in the plane of the gusset."""

    def __init__(self, brace: Brace, ec: float, at: Callable[[float, float], tuple[float, float]],
                 along: np.ndarray) -> None:
        f = frame_of(brace, ec)
        self.y = np.cross([0.0, 0.0, 1.0], along)

        def point(s: float, a: float) -> np.ndarray:
            x, z = at(*f.at(s, a))
            return x * along + np.array([0.0, 0.0, z])

        self.o = point(0.0, 0.0)
        self.e, self.n = point(1.0, 0.0) - self.o, point(0.0, 1.0) - self.o

    def at(self, s: float, a: float = 0.0, b: float = 0.0) -> np.ndarray:
        """``s`` along the brace from the work point, ``a`` across it and ``b`` out of its plane."""
        return self.o + s * self.e + a * self.n + b * self.y

    def plane(self, b: float = 0.0) -> dict[str, Any]:
        """The axes of a plate or of a group of bolts parallel to the gusset."""
        return {"origin": _vector(self.at(0.0, 0.0, b)), "u": _vector(self.e),
                "v": _vector(self.n)}


def brace_end(done: Conversion, name: str, brace: Brace, ec: float,
              at: Callable[[float, float], tuple[float, float]], gusset: str,
              along: np.ndarray = X) -> None:
    """Add to the joint of ``done`` a brace with what joins it to the plate ``gusset``. ``at``
    gives (x, z) of the joint for a point (u, w) of the drawing of the gusset; ``along``: the
    horizontal direction of its plane, that of x when it is not given."""
    joint, sec, end = done.joint, brace.section, _End(brace, ec, at, along)
    if brace.reinforcement is not None and sec.kind in (BraceKind.ANGLE, BraceKind.DOUBLE_ANGLE):
        raise NotYet(tr("los refuerzos de un arriostre de ángulos todavía no se convierten"))
    out = float(end.e @ along)
    turn = round(math.degrees(math.atan2(along[1], along[0])), 6)
    m = Member(name, sec.label, azimuth=turn + (0.0 if out > -1e-9 else 180.0),
               slope=math.degrees(math.atan2(end.e[2], abs(out))), carries=CARRIES,
               grade=brace.grade)
    if float(m.axes()[2] @ end.n) < 0:
        m.roll = 180.0
    make = {BraceKind.HSS: _tube, BraceKind.W: _wide_flange}.get(sec.kind, _angles)
    here = make(done, m, brace, end, gusset)
    _, y, z = m.axes()
    m.offset = (float(here @ y), float(here @ z))
    size = max(sec.height, sec.leg, sec.width, 100.0)
    slot = brace.weld_length if sec.kind is BraceKind.HSS else 0.0
    far = max(joint_of(brace).s_start, brace.section_end + slot, *plate_span(brace),
              m.length)
    m.length = far + 2.5 * size + float(end.o @ end.e)
    joint.members.append(m)


def _tube(done: Conversion, m: Member, brace: Brace, end: _End, gusset: str) -> np.ndarray:
    name, ops, start = m.name, done.joint.operations, brace.section_end
    kw = {"electrode": brace.electrode}
    b, to, clear = 0.0, gusset, brace.gusset.edge
    if (lap := brace.lap) is not None:
        b, to, clear = -(brace.gusset.thickness + lap.thickness) / 2, f"placa {name}", 0.0
        g, (ss, across) = brace.bolt_group, bolt_lines(brace)
        half = lap.width / 2
        ops += [Plate(to, lap.thickness, rect(brace.tip, start + brace.weld_length, -half, half),
                      grade=lap.grade, **end.plane(b)),
                bolts(f"pernos {name}", (to, gusset), [(s, a) for s in ss for a in across],
                      g.bolt, **end.plane())]
    ops += [Cut(name, point=_vector(end.at(start)), normal=_vector(end.e)),
            Slot(name, to, brace.weld_length + clear + SLOT_CLEARANCE),
            Weld(f"filetes {name}", name, to, brace.weld, length=brace.weld_length, **kw)]
    if brace.reinforcement is not None:
        r, (s0, s1), w = brace.plates, plate_span(brace), brace.section.width / 2
        faces = ("face_yp", "face_yn")
        if brace.section.round:  # a bar over the middle of a wall of the polygon
            flat, faces = shape_of(m).walls[0], ("face_0", "face_180")
            w = flat.y + flat.thickness / 2
            if r.width > flat.width:
                raise NotYet(tr("una barra de refuerzo más ancha que las caras del polígono de un "
                                "tubo redondo todavía no se puede soldar en un nudo libre"))
        for side in (1.0, -1.0):
            wall = faces[side * float(m.axes()[1] @ end.y) <= 0]
            key = f"refuerzo {name} {'+' if side > 0 else '−'}"
            ops += [Plate(key, r.thickness, rect(s0, s1, -r.width / 2, r.width / 2),
                          grade=r.grade, **end.plane(b + side * (w + r.thickness / 2))),
                    Weld(key.replace("refuerzo", "filetes refuerzo"), key, f"{name}.{wall}",
                         r.weld, edges=(0, 2), **kw)]
    return end.at(0.0, 0.0, b)


def _angles(done: Conversion, m: Member, brace: Brace, end: _End, gusset: str) -> np.ndarray:
    sec, name, ops = brace.section, m.name, done.joint.operations
    heel, t = brace.axis_heel, brace.gusset.thickness
    m.reference, b = "back", 0.0
    if sec.kind is BraceKind.DOUBLE_ANGLE:
        m.section, m.gap = double(sec.label, sec.leg, sec.width), t
        legs = (f"{name}.leg_z1", f"{name}.leg_z2")
    else:
        legs = (f"{name}.leg_z",)
        # the angle is at -y in the catalogue, and its other leg goes along the y axis
        way = float(m.axes()[1] @ end.y)
        b = way * t / 2
        if way > 0:
            done.notes.append(tr("la cara de la cartela en que está el ángulo «{name}»: aquí, la "
                                 "otra", name=name))
    ops.append(Cut(name, point=_vector(end.at(brace.section_end)), normal=_vector(end.e)))
    if (w := brace.fillets) is not None:
        lines = [("talón", 0, w.heel), ("punta", 2, w.toe)]
        for k, leg in enumerate(legs, start=1):
            n = str(k) if len(legs) > 1 else ""
            ops += [Weld(f"{text} {name} {n}".strip(), leg, gusset, brace.weld, edges=(i,),
                         length=length, electrode=brace.electrode) for text, i, length in lines]
            if w.end:
                ops.append(Weld(f"extremo {name} {n}".strip(), leg, gusset, brace.weld,
                                edges=(3,), electrode=brace.electrode))
    else:
        ss, across = bolt_lines(brace)
        ops.append(bolts(f"pernos {name}", (*legs, gusset), [(s, a) for s in ss for a in across],
                         brace.bolt_group.bolt, **end.plane()))
    return end.at(0.0, -heel, b)


# ------------------------------------------------------------------------- W shapes
def _wide_flange(done: Conversion, m: Member, brace: Brace, end: _End, gusset: str) -> np.ndarray:
    parts, name = brace.w_end, m.name
    assert parts is not None
    done.joint.operations.append(Cut(name, point=_vector(end.at(brace.section_end)),
                                     normal=_vector(end.e)))
    done.joint.members.append(m)  # some edges are looked for below
    m.length = joint_of(brace).s_start + 2.0 * brace.section.height
    if parts.web is not None:
        _web_parts(done, name, brace, parts.web, end, gusset)
    if parts.flanges is not None:
        _claws(done, name, brace, parts.flanges, end, gusset)
    done.joint.members.remove(m)
    m.length = max(m.length - 2.0 * brace.section.height, *_reach(brace))
    return end.at(0.0)


def _rows(brace: Brace, joint: BraceBolts | PartWeld, margin: float) -> tuple[float, list[float]]:
    """End of a part on the brace and the positions of its bolts there."""
    start = brace.section_end
    if isinstance(joint, PartWeld):
        return start + joint.length, []
    ss = [start + joint.end + i * joint.pitch for i in range(joint.rows)]
    return ss[-1] + margin, ss


def _reach(brace: Brace) -> list[float]:
    end = brace.w_end
    assert end is not None
    return [_rows(brace, p.brace, p.gusset.end)[0] for p in (end.web, end.flanges)
            if p is not None]


def _web_parts(done: Conversion, name: str, brace: Brace, w, end: _End, gusset: str) -> None:
    from openfemconex.ar_w_mesh import tee_stem

    part, ops, sec = w.section, done.joint.operations, brace.section
    if part.kind is PartKind.ANGLES:
        raise NotYet(tr("los pares de ángulos en el alma de un arriostre W todavía no se "
                        "convierten"))
    tg, far = brace.gusset.thickness, joint_of(brace).s_start
    face, half = max(tg, sec.tw) / 2, part.width / 2
    s1, on_brace = _rows(brace, w.brace, w.gusset.end)
    first = far - (w.gusset.rows - 1) * w.gusset.pitch - w.gusset.end
    d = w.gusset.bolt.diameter
    keys = {1.0: f"alma {name} +", -1.0: f"alma {name} −"}
    fill: dict[str, list[str]] = {gusset: [], name: []}
    for k, key in keys.items():
        ops.append(Plate(key, part.t, rect(first, s1, -half, half), grade=w.grade,
                         **end.plane(k * (face + part.t / 2))))
        if part.kind is PartKind.TEE:
            h = part.depth - part.t
            ops += [Plate(f"nervio {key}", tee_stem(part.label), rect(first, s1, 0.0, h),
                          origin=_vector(end.at(0.0, 0.0, k * (face + part.t))),
                          u=_vector(end.e), v=_vector(k * end.y), grade=w.grade),
                    Weld(f"nervio {key} ala", f"nervio {key}", key)]
        for owner, t, span in ((gusset, tg, (first, min(far + d, brace.section_end - 1.0))),
                               (name, sec.tw, (brace.section_end, s1))):
            if (gap := face - t / 2) > 0.5:
                fill[owner].append(f"relleno {key}")
                # a filler under a welded part takes its fillets, and has its own to the web
                size = w.brace.size if owner == name and isinstance(w.brace, PartWeld) else 0.0
                wide = max(half, min(half + 2 * size, sec.height / 2 - sec.kdes)) if size else half
                ops.append(Plate(f"relleno {key}", gap, rect(*span, -wide, wide),
                                 grade=w.grade, **end.plane(k * (t / 2 + gap / 2))))
                if size:
                    ops.append(Weld(f"filetes relleno {key}", f"relleno {key}", f"{name}.web",
                                    size, edges=(0, 2), electrode=brace.electrode))
    if part.kind is PartKind.TEE:
        done.notes.append(tr("los perfiles T del arriostre «{name}», que aquí son dos placas con "
                             "soldadura completa", name=name))
    lines = [(i - (w.gusset.lines - 1) / 2) * w.gusset.gage for i in range(w.gusset.lines)]
    ops.append(bolts(f"pernos alma {name} cartela", (*keys.values(), *fill[gusset], gusset),
                     [(far - i * w.gusset.pitch, a) for i in range(w.gusset.rows) for a in lines],
                     w.gusset.bolt, **end.plane()))
    if isinstance(w.brace, PartWeld):
        ops += [Weld(f"filetes {key}", key,
                     f"relleno {key}" if fill[name] else f"{name}.web", w.brace.size,
                     edges=(0, 2, 1) if w.brace.end else (0, 2), electrode=brace.electrode)
                for key in keys.values()]
    else:
        ops.append(bolts(f"pernos alma {name}", (*keys.values(), *fill[name], f"{name}.web"),
                         [(s, a) for s in on_brace for a in lines], w.brace.bolt, **end.plane()))


def _claws(done: Conversion, name: str, brace: Brace, c, end: _End, gusset: str) -> None:
    ops, h = done.joint.operations, flange_face(brace)
    tg, far = brace.gusset.thickness, joint_of(brace).s_start
    s0, (s1, on_brace) = brace.tip, _rows(brace, c.brace, c.gusset.end)
    welds = {"electrode": brace.electrode}
    on_gusset, flange_leg = ("leg_z", "leg_y") if c.long_on_gusset else ("leg_y", "leg_z")
    m = next(q for q in done.joint.members if q.name == name)
    up = float(m.axes()[2] @ end.n)
    for k, level in ((1.0, "+"), (-1.0, "−")):
        flange = f"{name}.{'top' if k * up > 0 else 'bottom'}"
        between = []
        if brace.reinforcement is not None:
            r, (p0, p1) = brace.plates, plate_span(brace)
            key = f"refuerzo {name} {level}"
            between = [key]
            ops += [Plate(key, r.thickness, rect(p0, p1, -r.width / 2, r.width / 2),
                          origin=_vector(end.at(0.0, k * (h - r.thickness / 2))),
                          u=_vector(end.e), v=_vector(end.y), grade=r.grade),
                    Weld(f"filetes {key}", key, flange, r.weld, edges=(0, 2), **welds)]
        names = []
        for b, side in ((1.0, "a"), (-1.0, "b")):
            key = f"garra {name} {level}{side}"
            names.append(key)
            long, other = (k * end.n, b * end.y) if c.long_on_gusset else (b * end.y, k * end.n)
            ops.append(fitting(key, c.label, s1 - s0, end.at((s0 + s1) / 2, k * h, b * tg / 2),
                               np.cross(other, long), long, c.grade))
            wall = f"{key}.{flange_leg}"
            if isinstance(c.brace, PartWeld):
                sides = [b * end.y, *([end.e] if c.brace.end else [])]
                ops.append(Weld(f"filetes {key}", wall, flange, c.brace.size, **welds, edges=tuple(
                    dict.fromkeys(edge(done.joint, wall, way) for way in sides))))
                if c.brace.heel:  # the corner of the angle belongs to its other leg
                    leg = f"{key}.{on_gusset}"
                    ops.append(Weld(f"filetes talón {key}", leg, flange, c.brace.size, **welds,
                                    edges=(edge(done.joint, leg, -k * end.n),)))
            else:
                y = b * (tg / 2 + c.brace.gage_heel)
                ops.append(bolts(f"pernos {key}", (wall, *between, flange),
                                 [(s, y) for s in on_brace], c.brace.bolt,
                                 origin=_vector(end.at(0.0, k * h)), u=_vector(end.e),
                                 v=_vector(end.y)))
        a = k * (h + c.gusset.gage_heel)
        ops.append(bolts(f"pernos garras {name} {level}",
                         (f"{names[0]}.{on_gusset}", gusset, f"{names[1]}.{on_gusset}"),
                         [(far - i * c.gusset.pitch, a) for i in range(c.gusset.rows)],
                         c.gusset.bolt, **end.plane()))
