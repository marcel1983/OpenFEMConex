# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Splices of W shapes, angles and rectangular tubes as free joints. The node is the middle of
the splice; one member holds it and the other one brings the forces there."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import numpy as np
from openconex.connections.splice.splice import BeamSplice
from openconex.connections.splice.welded import WeldedBeamSplice, WeldedColumnSplice, butt_ribs
from openconex.units import UnitSystem

from openfemconex.free_joint import Cope, Cut, FreeJoint, Member, Plate, Slot, Weld
from openfemconex.free_joint_catalog.common import (
    Conversion,
    NotYet,
    bolts,
    disc,
    edge,
    fitting,
    pieces_of,
    rect,
    rib,
)
from openfemconex.free_joint_catalog.common import double as double_label
from openfemconex.i18n import tr

__all__ = ["convert_angle_splice", "convert_hss_splice", "convert_splice"]

ALL = ("N", "Vy", "Vz", "Mx", "My", "Mz")
FLAT = {"u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0)}
THIN = 0.5
"""A filler thinner than this is left out [mm]."""


# ------------------------------------------------------------------------- W shapes
class _Splice:
    """Two W along the x axis (a beam) or the z axis (a column); positions are given along the
    second member, and across it along y and along the depth of the shapes."""

    def __init__(self, data: Mapping[str, Any], splice) -> None:
        self.data, self.splice = data, splice
        self.column = not hasattr(splice, "beam")
        first, second = (splice.lower, splice.upper) if self.column else (splice.beam,) * 2
        self.shapes = {"a": first, "b": second}
        self.names = {"a": "columna inferior", "b": "columna superior"} if self.column else \
            {"a": "viga izquierda", "b": "viga derecha"}
        self.electrode = str((data.get("weld") or {}).get("electrode") or "E70XX")
        self.grade = str(data.get("plate_grade") or "ASTM A572 Gr. 50")
        self.joint = FreeJoint(str(data.get("name") or ""))
        place = {"a": {"slope": -90.0}, "b": {"slope": 90.0}} if self.column else \
            {"a": {"azimuth": 180.0}, "b": {}}
        carries = ALL if self.column else ("N", "Vz", "My")
        for k in "ab":
            s = self.shapes[k]
            self.joint.members.append(Member(self.names[k], s.name, supported=k == "a",
                                             length=3 * s.d, grade=s.grade, carries=carries,
                                             **place[k]))
        self.x, self.z = ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0)) if self.column else \
            ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
        self.y = (0.0, 1.0, 0.0)

    def at(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        return (z, y, x) if self.column else (x, y, z)

    def cut(self, gap: float) -> None:
        for k, s in (("a", -1.0), ("b", 1.0)):
            self.joint.operations.append(Cut(self.names[k], point=self.at(s * gap / 2, 0.0, 0.0),
                                             normal=tuple(s * c for c in self.x)))

    def plate(self, name: str, t: float, outline, at, flat: bool = True, grade: str = "") -> None:
        """A plate on a flange (its outline in x and y) or on the web (in x and z)."""
        self.joint.operations.append(Plate(name, t, outline, self.at(*at), self.x,
                                           self.y if flat else self.z,
                                           grade=grade or self.grade))

    def bolts(self, name: str, pieces, points, bolt, flat: bool = True) -> None:
        self.joint.operations.append(bolts(name, pieces, points, bolt, u=self.x,
                                           v=self.y if flat else self.z))

    def weld(self, name: str, piece: str, to: str, size: float, **kw: Any) -> None:
        self.joint.operations.append(Weld(name, piece, to, size, electrode=self.electrode, **kw))

    def reach(self, reach: float) -> None:
        """The members go on 1.5 times their depth past the splice."""
        for k, m in zip("ab", self.joint.members, strict=True):
            m.length = reach + 1.5 * self.shapes[k].d

    def web(self, web, gap: float) -> float:
        if web is None:
            return 0.0
        long = gap / 2 + web.length
        tw = max(s.tw for s in self.shapes.values())
        for s, n in ((1.0, 1), (-1.0, 2)):
            self.plate(f"placa alma {n}", web.thickness,
                       rect(-long, long, -web.height / 2, web.height / 2),
                       (0.0, s * (tw + web.thickness) / 2, 0.0), flat=False)
        rows = [(i - (web.rows - 1) / 2) * web.spacing for i in range(web.rows)]
        cols = [gap / 2 + web.lev_member + i * web.column_spacing for i in range(web.columns)]
        for k, s in (("a", -1.0), ("b", 1.0)):
            pack = []
            own = (tw - self.shapes[k].tw) / 2
            if own > THIN:
                for q, n in ((1.0, 1), (-1.0, 2)):
                    name = f"relleno alma {n}"
                    self.plate(name, own, rect(s * gap / 2, s * long, -web.height / 2,
                                               web.height / 2),
                               (0.0, q * (self.shapes[k].tw + own) / 2, 0.0), flat=False)
                    pack.append(name)
            stack = ["placa alma 1", *pack[:1], f"{self.names[k]}.web", *pack[1:],
                     "placa alma 2"]
            self.bolts(f"pernos alma {k}", stack, [(s * x, z) for x in cols for z in rows],
                       web.bolt, flat=False)
        return long


def convert_splice(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import splice_project as project

    splice = project.build(dict(data), units)
    out = _Splice(data, splice)
    notes: list[str] = []
    if getattr(splice, "end_plate", None) is not None:
        reach = _end_plates(out, data)
    elif isinstance(splice, WeldedBeamSplice):
        reach = _groove(out) if splice.joint == "cjp" else _welded_plates(out)
    elif isinstance(splice, WeldedColumnSplice) and splice.joint == "butt_plate":
        reach = _butt(out, data)
    elif isinstance(splice, WeldedColumnSplice) and splice.joint != "shop_welded":
        reach = max(_groove(out), out.web(splice.web, 0.0))
    else:
        reach = _flange_plates(out, notes)
        if out.column and splice.finished_ends:
            notes.append(tr("el apoyo directo de una columna sobre la otra: aquí toda la "
                            "compresión pasa por las cubreplacas"))
    out.reach(reach)
    name, sign = out.names["b"], 1.0 if out.column else -1.0
    # a positive moment of the catalogue bends a beam down: tension at the bottom
    loads = {"V": ((name, "Vz", sign),), "M": ((name, "My", sign),), "P": ((name, "N", -1.0),)}
    if out.column:
        loads |= {"Vw": ((name, "Vy", 1.0),), "Mw": ((name, "Mz", 1.0),)}
    found = project.seismic_data(dict(data), splice, units)
    role = {} if found is None else {name: _role(found)} if out.column else {
        name: {"seismic": "SMF_splice", "protected": float(found.protected),
               "splice_distance": float(found.distance), "splice_expected": found.expected}} \
        if found.system == "SMF" else {}
    return Conversion(out.joint, loads, {}, notes, role)


def _role(s) -> dict[str, Any]:
    """The upper column of a splice in the seismic system."""
    return {"seismic": "SMF_column" if s.system == "SMF" else "SFRS",
            "splice_height": float(s.splice_height), "clear_height": float(s.clear_height),
            "story_height": float(s.story_height)}


def _groove(o: _Splice) -> float:
    """The two members welded edge to edge, with complete or partial penetration."""
    o.cut(0.0)
    partial = o.splice.joint == "pjp"
    a, b = o.names["a"], o.names["b"]
    hole = getattr(o.splice, "access_hole", None)
    if hole is not None:
        o.joint.operations += [Cope(n, 0, hole.length, hole.height, False) for n in (a, b)]
    parts = [("ala superior", "top"), ("ala inferior", "bottom"), ("alma", "web")]
    throats = [o.splice.flange_throat] * 2 + [o.splice.web_throat] if partial else [0.0] * 3
    for (text, part), throat in zip(parts, throats, strict=True):
        if partial and not throat:
            continue
        o.weld(f"penetración {text}", f"{b}.{part}", f"{a}.{part}", 0.0, throat=throat,
               bearing=partial and o.splice.finished_ends)
    return 0.0


def _flange_plates(o: _Splice, notes: list[str]) -> float:
    """Bolted flange plates; those of a shop-welded column are welded to the lower one."""
    s = o.splice
    fl, gap, shop = s.flange, s.gap, isinstance(s, WeldedColumnSplice)
    long = gap / 2 + fl.length
    low = max(long, gap / 2 + s.weld.setback + s.weld.length) if shop else long
    o.cut(gap)
    deep = max(q.d for q in o.shapes.values()) / 2
    levels = {k: q.d / 2 - q.tf for k, q in o.shapes.items()}
    inner = fl.inner and (isinstance(s, BeamSplice) or abs(levels["a"] - levels["b"]) < 1.0)
    if fl.inner and not inner:
        notes.append(tr("las cubreplacas interiores, que no coinciden en las dos columnas"))
    xs = [gap / 2 + fl.lev_member + i * fl.spacing for i in range(fl.rows)]
    for zs, text, part in ((1.0, "superior", "top"), (-1.0, "inferior", "bottom")):
        if o.column:
            text = "+x" if zs > 0 else "−x"
        o.plate(f"placa ala {text}", fl.thickness, rect(-low, long, -fl.width / 2, fl.width / 2),
                (0.0, 0.0, zs * (deep + fl.thickness / 2)))
        if inner:
            t = fl.inner_thickness
            for ys, n in ((1.0, 1), (-1.0, 2)):
                y = ys * fl.gage / 2
                o.plate(f"placa interior {text} {n}", t,
                        rect(-long, long, y - fl.inner_width / 2, y + fl.inner_width / 2),
                        (0.0, 0.0, zs * (min(levels.values()) - t / 2)))
        for k, sign in (("a", -1.0), ("b", 1.0)):
            stack = [f"placa ala {text}"]
            gapz = deep - o.shapes[k].d / 2
            if gapz > THIN:
                stack.append(f"relleno {text} {k}")
                o.plate(stack[-1], gapz, rect(sign * gap / 2, sign * long, -fl.width / 2,
                                              fl.width / 2), (0.0, 0.0, zs * (deep - gapz / 2)))
            flange = f"{o.names[k]}.{part}"
            if shop and k == "a":
                _long_welds(o, f"placa ala {text}", flange, s.weld, gap, "a", fl.width)
                continue
            stack.append(flange)
            for ys, n in ((1.0, 1), (-1.0, 2)):
                o.bolts(f"pernos ala {text} {k}{n}",
                        [*stack, *([f"placa interior {text} {n}"] if inner else [])],
                        [(sign * x, ys * fl.gage / 2) for x in xs], fl.bolt)
    return max(low, o.web(s.web, gap))


def _long_welds(o: _Splice, plate: str, flange: str, weld, gap: float, side: str, width: float
                ) -> None:
    """Fillets of a flange plate on one side of the splice: along the edges of the narrower one,
    from ``setback`` on, and across the end of the plate."""
    way = 1.0 if side == "b" else -1.0
    along = tuple(way * c for c in o.x)
    narrow = width < o.shapes[side].bf
    piece, to = (plate, flange) if narrow else (flange, plate)
    long = tuple(edge(o.joint, piece, tuple(s * c for c in o.y)) for s in (1.0, -1.0))
    name = f"{plate} {side}"
    # the edge that touches starts at the end of the member
    o.weld(f"{name} lados", piece, to, weld.size, edges=long, start=weld.setback,
           length=weld.length)
    if weld.transverse:
        o.weld(f"{name} extremo", plate, flange, weld.size, edges=(edge(o.joint, plate, along),))


def _welded_plates(o: _Splice) -> float:
    s, p = o.splice, o.splice.plate
    o.cut(s.gap)
    long = s.gap / 2 + p.weld.setback + p.weld.length
    for zs, text, part in ((1.0, "superior", "top"), (-1.0, "inferior", "bottom")):
        name = f"placa ala {text}"
        o.plate(name, p.thickness, rect(-long, long, -p.width / 2, p.width / 2),
                (0.0, 0.0, zs * (s.beam.d + p.thickness) / 2))
        for k in "ab":
            _long_welds(o, name, f"{o.names[k]}.{part}", p.weld, s.gap, k, p.width)
    return max(long, o.web(s.web, s.gap))


def _end_plates(o: _Splice, data) -> float:
    from openfemconex.ep_scene import bolt_rows, plate_height
    from openfemconex.free_joint_catalog.moment import end_plate_ribs

    b, ep, block = o.splice.beam, o.splice.end_plate, data.get("end_plate") or {}
    t = ep.thickness
    top, bottom = plate_height(b, ep)
    grade = str(block.get("grade") or "ASTM A572 Gr. 50")
    o.cut(2 * t)
    ops = o.joint.operations
    for k, s in (("a", -1.0), ("b", 1.0)):
        ops.append(Plate(f"placa {k}", t, rect(-ep.width / 2, ep.width / 2, bottom, top),
                         (s * t / 2, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), grade=grade))
    ops.append(bolts("pernos", ("placa a", "placa b"),
                     [(y, z) for z in bolt_rows(b, ep) for y in (-ep.gage / 2, ep.gage / 2)],
                     ep.bolt, u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0)))
    for k, s in (("a", -1.0), ("b", 1.0)):
        beam = o.names[k]
        for part, text, size in (("top", "superior", ep.flange_weld),
                                 ("bottom", "inferior", ep.flange_weld),
                                 ("web", "alma", ep.web_weld)):
            o.weld(f"soldadura {text} {k}", f"{beam}.{part}", f"placa {k}", size)
        ops += end_plate_ribs(b, ep, block, s * t, s, beam, f"placa {k}", o.electrode,
                              side=f" {k}")
    return t


def _butt(o: _Splice, data) -> float:
    s, p = o.splice, o.splice.butt
    grade = str((data.get("butt") or {}).get("grade") or "ASTM A572 Gr. 50")
    o.cut(p.thickness)
    o.joint.operations.append(Plate("placa de tope", p.thickness,
                                    rect(-p.depth / 2, p.depth / 2, -p.width / 2, p.width / 2),
                                    grade=grade, **FLAT))
    for k, size in (("a", p.weld_lower), ("b", p.weld_upper)):
        o.weld(f"soldadura {o.names[k]}", o.names[k], "placa de tope", size)
    reach = p.thickness / 2
    for i, r in enumerate(butt_ribs(s), start=1):
        st, k, way = p.stiffeners, "b" if r.upper else "a", 1.0 if r.upper else -1.0
        name = f"rigidizador {i}"
        o.joint.operations.append(
            rib(name, st.thickness, (r.z, r.y, way * p.thickness / 2), (r.sign, 0.0, 0.0),
                (0.0, 0.0, way), r.height, r.length,
                str((data.get("stiffeners") or {}).get("grade") or grade)))
        o.weld(f"{name} placa", name, "placa de tope", st.plate_weld)
        o.weld(f"{name} ala", name, f"{o.names[k]}.{'top' if r.sign > 0 else 'bottom'}",
               st.member_weld)
        reach = max(reach, p.thickness / 2 + r.length)
    return max(reach, o.web(s.web, 0.0))


# ------------------------------------------------------------------------- angles
def convert_angle_splice(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import angle_splice_project as project
    from openfemconex.angle_scene import plate_length

    s = project.build(dict(data), units)
    grade = str(data.get("grade") or "ASTM A36")
    plate_grade = str(data.get("plate_grade") or "ASTM A572 Gr. 50")
    double, half, g = s.kind.double, plate_length(s), s.joint_gap / 2
    a, b = s.member_a, s.member_b
    tall = a.leg_v >= a.leg_h
    if not double and a.leg_v != a.leg_h:
        raise NotYet(tr("un angular simple de alas desiguales todavía no se convierte"))
    length = half + 2.0 * max(a.leg_v, a.leg_h)
    joint = FreeJoint(str(data.get("name") or ""), [
        Member("tramo A", _angle(data, a, double, tall), azimuth=180.0, length=length,
               reference="back", gap=s.back_gap if double else 0.0, supported=True, grade=grade),
        Member("tramo B", _angle(data, b, double, tall, "angle_b"), length=length,
               reference="back", gap=s.back_gap if double else 0.0, carries=ALL, grade=grade)])
    ys = 1.0 if double else _side(joint)
    if not double:  # the first one looks backwards: turned, its legs change places
        joint.members[0].roll = 90.0 * ys
    ops = joint.operations
    ops += [Cut("tramo A", point=(-g, 0.0, 0.0), normal=(-1.0, 0.0, 0.0)),
            Cut("tramo B", point=(g, 0.0, 0.0), normal=(1.0, 0.0, 0.0))]
    for side in ((1.0, -1.0) if double else (ys,)):
        for leg, sp in s.legs():
            if s.central(leg):
                if side > 0:
                    _central(s, sp, joint, g, plate_grade)
                continue
            _leg(s, leg, sp, joint, side, g, data, plate_grade, double)
    if double:
        loads = {k: (("tramo B", k, 1.0),) for k in ("N", "Vy", "Vz", "My")}
        loads["Mz"] = (("tramo B", "Mz", -1.0),)
    else:
        loads = {k: (("tramo B", k, 1.0),) for k in ("N", "Vz", "My")}
        loads |= {"Vy": (("tramo B", "Vy", ys),), "Mz": (("tramo B", "Mz", -ys),)}
    return Conversion(joint, loads, {}, [])


def _angle(data, angle, double: bool, tall: bool, key: str = "angle_a") -> str:
    name = str(data.get(key) or data.get("angle_a") or angle.name).upper().removeprefix("2")
    if not double:
        return name
    long, short = max(angle.leg_v, angle.leg_h), min(angle.leg_v, angle.leg_h)
    return double_label(name, *((long, short) if tall else (short, long)))


def _side(joint: FreeJoint) -> float:
    """Side of y where the horizontal leg of the second angle goes."""
    wall = pieces_of(joint)[f"{joint.members[1].name}.leg_y"]
    ys = [wall.world(c)[1] for c in wall.outline]
    return 1.0 if max(ys) > -min(ys) else -1.0


def _wall(joint: FreeJoint, member: str, leg: str, side: float, double: bool) -> str:
    """The wall of a member for the leg ``v`` or ``h`` at the ``side`` of y."""
    if not double:
        return f"{member}.{'leg_z' if (leg == 'v') == (member == 'tramo B') else 'leg_y'}"
    wall = "leg_z" if leg == "v" else "leg_y"
    first = side > 0 if member == "tramo B" else side < 0  # the other one looks backwards
    return f"{member}.{wall}{1 if first else 2}"


def _lines(sp) -> list[float]:
    return [sp.gage + i * sp.gage2 for i in range(sp.lines)]


def _rows(sp, g: float) -> list[float]:
    return [g + sp.lev_member + i * sp.spacing for i in range(sp.rows)]


def _leg(s, leg: str, sp, joint: FreeJoint, side: float, g: float, data, grade: str,
         double: bool) -> None:
    ops, long = joint.operations, g + sp.lev_member + sp.length
    y0 = s.back_gap / 2 if double else 0.0
    mark = f"{leg} {'+' if side > 0 else '−'}" if double else leg
    if s.kind.nested:
        t, tall = max(s.member_a.t, s.member_b.t), s.splice_angle.leg_v >= s.splice_angle.leg_h
        name = f"ángulo {'+' if side > 0 else '−'}"
        up, out = (0.0, 0.0, 1.0), (0.0, side, 0.0)
        if leg == "v":
            size = str(data.get("splice_angle") or "")
            ops.append(fitting(name, size, 2 * long, (0.0, side * (y0 + t), t),
                               (side if tall else -side, 0.0, 0.0), up if tall else out,
                               str(data.get("splice_angle_grade") or "ASTM A36")))
            other = dict(s.legs())["h"]
            ops[-1].length = 2 * max(long, g + other.lev_member + other.length)
        element = f"{name}.{'leg_z' if (leg == 'v') == tall else 'leg_y'}"
    else:
        lo = sp.gage - sp.plate_edge
        element = f"placa {mark}"
        if leg == "v":
            ops.append(Plate(element, sp.thickness, rect(-long, long, lo, lo + sp.width),
                             (0.0, side * (y0 - sp.thickness / 2), 0.0), grade=grade))
        else:
            ops.append(Plate(element, sp.thickness,
                             rect(-long, long, side * (y0 + lo), side * (y0 + lo + sp.width)),
                             (0.0, 0.0, -sp.thickness / 2), grade=grade, **FLAT))
    for member, way in (("tramo A", -1.0), ("tramo B", 1.0)):
        points = [(way * x, u if leg == "v" else side * (y0 + u))
                  for x in _rows(sp, g) for u in _lines(sp)]
        pack = []
        own = (s.member_a if member == "tramo A" else s.member_b).t
        if s.kind.nested and (f := t - own) > THIN:  # over the thinner of the two members
            pack.append(f"relleno {mark}")
            high = min(s.member_a.leg_v, s.member_b.leg_v) if leg == "v" else \
                min(s.member_a.leg_h, s.member_b.leg_h)
            low = t if leg == "h" else own
            ops.append(Plate(pack[0], f, rect(way * g, way * long, low, high),
                             (0.0, side * (y0 + own + f / 2), 0.0), grade=grade)
                       if leg == "v" else
                       Plate(pack[0], f, rect(way * g, way * long, side * (y0 + low),
                                              side * (y0 + high)),
                             (0.0, 0.0, own + f / 2), grade=grade, **FLAT))
        ops.append(bolts(f"pernos {mark} {member[-1]}",
                         (element, *pack, _wall(joint, member, leg, side, double)), points, sp.bolt,
                         **({} if leg == "v" else FLAT)))


def _central(s, sp, joint: FreeJoint, g: float, grade: str) -> None:
    """The plate between the two angles, with its fillers."""
    ops, long, t = joint.operations, g + sp.lev_member + sp.length, sp.thickness
    lo, f = sp.gage - sp.plate_edge, s.central_filler
    ops.append(Plate("placa central", t, rect(-long, long, lo, lo + sp.width), grade=grade))
    for member, way in (("tramo A", -1.0), ("tramo B", 1.0)):
        pack = []
        if f > THIN:
            for ys, n in ((1.0, 1), (-1.0, 2)):
                pack.append(f"relleno {member[-1]}{n}")
                ops.append(Plate(pack[-1], f, rect(way * g, way * long, lo, lo + sp.width),
                                 (0.0, ys * (t + f) / 2, 0.0), grade=grade))
        stack = (_wall(joint, member, "v", 1.0, True), *pack[:1], "placa central", *pack[1:],
                 _wall(joint, member, "v", -1.0, True))
        ops.append(bolts(f"pernos v {member[-1]}", stack,
                         [(way * x, u) for x in _rows(sp, g) for u in _lines(sp)], sp.bolt))


# ------------------------------------------------------------------------- tubes
def convert_hss_splice(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import hss_splice_project as project

    s = project.build(dict(data), units)
    kind = s.kind.value
    electrode = str((data.get("weld") or {}).get("electrode") or "E70XX")
    grade = str(data.get("plate_grade") or "ASTM A572 Gr. 50")
    joint = FreeJoint(str(data.get("name") or ""))
    tubes = {"a": s.tube_a, "b": s.tube_b}
    for k, tube in tubes.items():
        joint.members.append(Member(f"tubo {k.upper()}", tube.name, azimuth=180.0 * (k == "a"),
                                    supported=k == "a", length=3 * tube.d, grade=tube.grade,
                                    roll=0.0 if tube.d >= tube.bf else 90.0, carries=ALL))
    from openconex.connections.splice.hss import stiffener_layout

    if kind == "through_plate":
        reach = _through(s, joint, grade, electrode)
    elif kind == "side_plates":
        reach = _side_plates(s, joint, grade)
    elif kind == "groove":
        reach = 0.0
        joint.operations += [
            Cut("tubo A", point=(0.0, 0.0, 0.0), normal=(-1.0, 0.0, 0.0)),
            Cut("tubo B", point=(0.0, 0.0, 0.0), normal=(1.0, 0.0, 0.0)),
            Weld("penetración", "tubo B", "tubo A", electrode=electrode, sides=1,
                 throat=0.0 if s.groove.weld == "cjp" else s.groove.throat)]
    else:
        faces = _flange(s, joint, grade, electrode) if s.kind.flange else \
            _butt_tubes(s, joint, grade, electrode)
        spec = (s.flange if s.kind.flange else s.butt).stiffeners
        reach = max(abs(x) for x, _ in faces.values())
        steel = str((data.get("stiffeners") or {}).get("grade") or grade)
        for i, r in enumerate(stiffener_layout(s), start=1):
            x, plate = faces[r.side]
            way = 1.0 if x > 0 else -1.0
            name, tube = f"rigidizador {i}", f"tubo {r.side.upper()}"
            joint.operations += [
                rib(name, spec.thickness, (x, r.y, r.z), (0.0, r.uy, r.uz), (way, 0.0, 0.0),
                    r.height, r.length, steel),
                Weld(f"{name} placa", name, plate, spec.plate_weld, electrode=electrode),
                Weld(f"{name} tubo", name, tube, spec.member_weld, electrode=electrode)]
            reach = max(reach, abs(x) + r.length)
    for m, tube in zip(joint.members, tubes.values(), strict=True):
        m.length = reach + 1.5 * max(tube.d, tube.bf)
    loads = {k: (("tubo B", c, f),) for k, c, f in (
        ("N", "N", 1.0), ("Vy", "Vy", 1.0), ("Vz", "Vz", 1.0), ("T", "Mx", 1.0),
        ("My", "My", 1.0), ("Mz", "Mz", -1.0))}
    if joint.members[1].roll:  # its axes are turned: y along z, z along −y
        loads |= {"Vy": (("tubo B", "Vz", -1.0),), "Vz": (("tubo B", "Vy", 1.0),),
                  "My": (("tubo B", "Mz", -1.0),), "Mz": (("tubo B", "My", -1.0),)}
    found = project.seismic_data(dict(data), s, units)
    return Conversion(joint, loads, {}, [],
                      {} if found is None else {"tubo B": _role(found)})


def _across(name: str, t: float, width: float, depth: float, x: float, grade: str) -> Plate:
    """A plate across the tubes; without depth it is a disc."""
    return Plate(name, t, rect(-width / 2, width / 2, -depth / 2, depth / 2) if depth
                 else disc(width), (x, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), grade=grade)


def _flange(s, joint: FreeJoint, grade: str, electrode: str) -> dict[str, tuple[float, str]]:
    from openconex.connections.splice.hss import bolt_positions

    fl = s.flange
    ta, tb = fl.plate_a.thickness, fl.plate_b.thickness
    joint.operations += [
        Cut("tubo A", point=(-ta, 0.0, 0.0), normal=(-1.0, 0.0, 0.0)),
        Cut("tubo B", point=(tb, 0.0, 0.0), normal=(1.0, 0.0, 0.0)),
        _across("brida A", ta, fl.width, fl.depth, -ta / 2, grade),
        _across("brida B", tb, fl.width, fl.depth, tb / 2, grade),
        bolts("pernos", ("brida A", "brida B"), bolt_positions(s), fl.bolt, u=(0.0, 1.0, 0.0),
              v=(0.0, 0.0, 1.0)),
        Weld("soldadura A", "tubo A", "brida A", fl.weld_a.size, electrode=electrode),
        Weld("soldadura B", "tubo B", "brida B", fl.weld_b.size, electrode=electrode)]
    return {"a": (-ta, "brida A"), "b": (tb, "brida B")}


def _butt_tubes(s, joint: FreeJoint, grade: str, electrode: str) -> dict[str, tuple[float, str]]:
    p = s.butt
    h = p.plate.thickness / 2
    joint.operations += [
        Cut("tubo A", point=(-h, 0.0, 0.0), normal=(-1.0, 0.0, 0.0)),
        Cut("tubo B", point=(h, 0.0, 0.0), normal=(1.0, 0.0, 0.0)),
        _across("placa de tope", 2 * h, p.width, p.depth, 0.0, grade),
        Weld("soldadura A", "tubo A", "placa de tope", p.weld_a.size, electrode=electrode),
        Weld("soldadura B", "tubo B", "placa de tope", p.weld_b.size, electrode=electrode)]
    return {"a": (-h, "placa de tope"), "b": (h, "placa de tope")}


def _side_plates(s, joint: FreeJoint, grade: str) -> float:
    """Plates on opposite faces of the tubes, with bolts through them or blind ones."""
    from openconex.connections.splice.hss import side_bolt_positions, side_filler

    sp, reach = s.side, 0.0
    g, ends = sp.gap / 2, {"a": -1.0, "b": 1.0}
    for k, way in ends.items():
        joint.operations.append(Cut(f"tubo {k.upper()}", point=(way * g, 0.0, 0.0),
                                    normal=(way, 0.0, 0.0)))
    walls = pieces_of(joint)
    for pair, pl in (("z", sp.plates_z), ("y", sp.plates_y)):
        if pl is None:
            continue
        out = np.array([0.0, 1.0, 0.0] if pair == "y" else [0.0, 0.0, 1.0])
        plane = {"u": (1.0, 0.0, 0.0), "v": (0.0, 0.0, 1.0) if pair == "y" else (0.0, 1.0, 0.0)}
        t, long = pl.plate.thickness, g + pl.length / 2
        reach = max(reach, long)
        face = max((x.d if pair == "z" else x.bf) for x in (s.tube_a, s.tube_b)) / 2
        stacks: dict[str, list[tuple[str, ...]]] = {k: [] for k in ends}
        for side, mark in ((1.0, "+"), (-1.0, "−")):
            plate = f"cubreplaca {mark}{pair}"
            joint.operations.append(Plate(
                plate, t, rect(-long, long, -pl.width / 2, pl.width / 2),
                tuple(side * (face + t / 2) * out), grade=grade, **plane))
            for k, way in ends.items():
                stack = [plate]
                if (tf := side_filler(s, pair, k)) > THIN:
                    stack.append(f"relleno {k.upper()} {mark}{pair}")
                    joint.operations.append(Plate(
                        stack[-1], tf, rect(way * g, way * long, -pl.width / 2, pl.width / 2),
                        tuple(side * (face - tf / 2) * out), grade=grade, **plane))
                stack.append(max((n for n in walls if n.startswith(f"tubo {k.upper()}.")),
                                 key=lambda n: side * float(walls[n].origin @ out)))
                stacks[k].append(tuple(stack))
        for k, way in ends.items():
            points = [(way * x, u) for x, u in side_bolt_positions(s, pair)]
            name, (first, last) = f"pernos {k.upper()} {pair}", stacks[k]
            if sp.blind is None:
                joint.operations.append(bolts(name, (*first, *last[::-1]), points, sp.bolt,
                                              **plane))
                continue
            maker = {"hole": sp.blind.hole, "shear": sp.blind.shear, "phi": sp.blind.phi}
            joint.operations += [replace(bolts(f"{name}{mark}", stack, points, sp.bolt, **plane),
                                         **maker)
                                 for mark, stack in (("+", first), ("−", last))]
    return reach


def _through(s, joint: FreeJoint, grade: str, electrode: str) -> float:
    p = s.through
    g, long = p.gap / 2, p.gap / 2 + p.weld_length
    joint.operations.append(Plate("placa pasante", p.plate.thickness,
                                  rect(-long, long, -p.width / 2, p.width / 2), grade=grade,
                                  **FLAT))
    for k, way in (("A", -1.0), ("B", 1.0)):
        joint.operations += [
            Cut(f"tubo {k}", point=(way * g, 0.0, 0.0), normal=(way, 0.0, 0.0)),
            Slot(f"tubo {k}", "placa pasante", p.weld_length + 5.0),
            Weld(f"soldadura {k}", f"tubo {k}", "placa pasante", p.weld_size,
                 length=p.weld_length, electrode=electrode)]
    if p.cross_width > 0:  # two halves welded to the first plate with complete penetration
        t, halves = p.plate.thickness / 2, []
        for mark, side in (("+", 1.0), ("−", -1.0)):
            halves.append(f"placa en cruz {mark}")
            joint.operations += [
                Plate(halves[-1], p.plate.thickness,
                      rect(-long, long, side * t, side * p.cross_width / 2), grade=grade),
                Weld(f"soldadura {halves[-1]}", halves[-1], "placa pasante",
                     electrode=electrode)]
        for k in "AB":  # one of them opens both walls
            joint.operations.append(Slot(f"tubo {k}", halves[0], p.weld_length + 5.0))
            joint.operations += [
                Weld(f"soldadura {k} en cruz {n}", f"tubo {k}", half, p.weld_size,
                     length=p.weld_length, electrode=electrode) for n, half in enumerate(halves, 1)]
    return long
