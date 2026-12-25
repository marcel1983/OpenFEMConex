# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""What each type of connection puts on its drawing: names, grades and bolts of the pieces of
its 3D view, the welds with their symbols and the main dimensions. Units: mm."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from typing import Any

import numpy as np

from openfemconex.drawing.detail import (
    DENSITY,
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

__all__ = ["DESCRIBERS", "describe"]

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def minus(v) -> tuple[float, float, float]:
    return tuple(-c for c in v)  # type: ignore[return-value]


def section(name: str) -> str:
    """Designation as in the AISC Manual: W14x90, HSS6x6x3/8, L4x3-1/2x3/8."""
    return str(name).replace("X", "x")


def bounds(parts, name: str) -> tuple[np.ndarray, np.ndarray]:
    """Lowest and highest coordinates of the pieces of one name."""
    b = np.array([p.mesh.bounds for p in parts if p.name == name])
    return b[:, 0::2].min(axis=0), b[:, 1::2].max(axis=0)


def bolts(spec, name: str = "pernos", slot_axis=None, slotted: tuple[str, ...] = (),
          joint: str = "", label: str = "Pernos", axis=None) -> Bolts:
    """The bolts of a ``BoltSpec`` with the size of their holes."""
    width, length = spec.hole_dimensions
    return Bolts(label, spec.grade, spec.diameter, name, width, length, slot_axis, slotted,
                 spec.hole.value, axis, joint)


def fillet(label: str, point, size: float, view: str = FRONT, sides: str = "both",
           zero: str = "CJP", **more) -> Weld:
    """A fillet; without a size, the complete penetration weld that the design takes, or a
    weld to be defined when ``zero`` is empty."""
    point = tuple(float(v) for v in point)
    if size > 0 or not zero:
        return Weld(label, point, size, view, sides=sides, **more)
    return Weld(label, point, 0.0, view, "bevel", "arrow", tail=zero, **more)


def angle_mass(label: str, length: float) -> float:
    """Mass of a piece of a rolled angle [kg]."""
    from openconex.core.shapes import aisc_shapes

    try:
        return float(aisc_shapes().get(label)["A"]) * length * DENSITY
    except (KeyError, ValueError):
        return 0.0


def _layer(kind: str) -> str:
    return "S-BEAM" if kind == "girder" else "S-COLS"


def whole_legs(pieces, *names: str) -> list:
    """The angles, whose second leg starts at the face of the first in the 3D view, with
    both legs from the heel."""
    import pyvista as pv

    out = list(pieces)
    for name in names:
        mine = [i for i, p in enumerate(out) if p.name == name]
        boxes = {i: np.array(out[i].mesh.bounds).reshape(3, 2) for i in mine}
        legs = {i: _thin(out[i]) for i in mine}
        for i in mine:
            for j in mine:
                a, b = boxes[i], boxes[j]
                if legs[i] == legs[j] or not all(
                        a[k, 0] <= b[k, 1] + 1e-3 and b[k, 0] <= a[k, 1] + 1e-3
                        for k in range(3)):
                    continue
                # back to back angles touch too: the leg of the same angle reaches the heel
                if (b[legs[i]] > a[legs[i]].min() - 1e-3).all() or (
                        b[legs[i]] < a[legs[i]].max() + 1e-3).all():
                    whole = np.stack([np.minimum(a, b)[:, 0], np.maximum(a, b)[:, 1]], axis=1)
                    whole[legs[i]] = a[legs[i]]
                    out[i] = dataclasses.replace(out[i], mesh=pv.Box(bounds=whole.ravel()))
                    break
    return out


# ------------------------------------------------------------------ simple shear
_SUPPORTS = {"girder": "Viga de apoyo"}


def shear(data: dict[str, Any], st) -> Detail:
    from openfemconex.st_scene import parts as scene

    items_ = scene(st)
    p = st.plate
    support = _SUPPORTS.get(st.support_kind, "Columna")
    items = {
        "apoyo": Item(support, data.get("support_grade", ""), section(st.support.name), True,
                      layer=_layer(st.support_kind)),
        "viga": Item("Viga", data.get("beam_grade", ""), section(st.beam.name), True,
                     layer="S-BEAM")}
    welds: list[Weld] = []
    dims: list[Dim] = []
    specs: list[Bolts] = []
    notes: list = []
    top, bottom = -st.plate_top, -st.plate_bottom
    tw = st.beam.tw / 2
    title = {"conventional": "Conexión a corte con placa simple",
             "extended": "Conexión a corte con placa simple extendida",
             "double_angle": "Conexión a corte con ángulo doble",
             "end_plate": "Conexión a corte con placa de extremo",
             "seated": "Conexión a corte con ángulo de asiento",
             "stiffened_seat": "Conexión a corte con asiento rigidizado",
             "bolted_stiffened_seat": "Conexión a corte con asiento rigidizado apernado",
             "bent_plate": "Conexión a corte con placas dobladas"}[st.configuration]

    def grade(block: str) -> str:
        return (data.get(block) or {}).get("grade", "")

    if st.double_angle:
        length = p.length
        items["ángulos"] = Item("Ángulo", grade("angles"), section(st.angle), quantity=2,
                                length=length, mass=angle_mass(st.angle, length))
        specs.append(bolts(p.bolt))
        if p.beam_weld > 0:
            welds.append(fillet("Ángulos al alma de la viga", (st.legs[0], tw, top - 20),
                                p.beam_weld, sides="arrow", quantity=2))
        if p.support_weld > 0:
            welds.append(fillet("Ángulos al apoyo", (0, st.legs[1], (top + bottom) / 2),
                                p.support_weld, SIDE, "arrow", quantity=2))
    elif st.end_plate:
        items["placa"] = Item("Placa de extremo", grade("plate"))
        specs.append(bolts(p.bolt))
        welds.append(fillet("Placa de extremo al alma de la viga",
                            (p.thickness, tw, (top + bottom) / 2), p.weld, sides="both"))
    elif st.seat:
        half = p.top_angle_length / 2
        items["ángulo superior"] = Item(
            "Ángulo de estabilidad", grade("top_angle"),
            section(st.top_angle) or "L", quantity=1, length=p.top_angle_length,
            mass=angle_mass(st.top_angle, p.top_angle_length) if st.top_angle else 0.0)
        if p.top_angle_weld > 0:
            welds.append(fillet("Ángulo de estabilidad al apoyo",
                                (0, half * 0.7, p.top_angle_leg), p.top_angle_weld, SIDE,
                                "arrow"))
            welds.append(fillet("Ángulo de estabilidad a la viga", (p.top_angle_leg, 0, 0),
                                p.top_angle_weld, sides="arrow"))
        else:
            notes.append(tr("Ángulo de estabilidad apernado: {n} pernos en cada ala.",
                            n=p.top_angle_bolts or 2))
        if st.configuration == "seated":
            items["asiento"] = Item("Ángulo de asiento", grade("seat"), section(st.angle),
                                    quantity=1, length=p.length,
                                    mass=angle_mass(st.angle, p.length))
            if st.bolted_seat:
                specs.append(bolts(p.bolt))
            else:
                welds.append(fillet("Ángulo de asiento al apoyo",
                                    (0, p.length / 2, -st.beam.d - st.legs[1] / 2),
                                    p.support_weld, SIDE, "arrow", quantity=2))
        elif st.angle_stiffener:
            items["asiento"] = Item("Placa de asiento", grade("stiffener_angles"))
            items["rigidizador"] = Item("Ángulo rigidizador", grade("stiffener_angles"),
                                        section(st.angle), quantity=2, length=p.length,
                                        mass=angle_mass(st.angle, p.length))
            specs.append(bolts(p.bolt))
        else:
            items["asiento"] = Item("Placa de asiento", grade("stiffener"))
            items["rigidizador"] = Item("Rigidizador del asiento", grade("stiffener"))
            under = -st.beam.d - p.seat_plate_thickness
            welds.append(fillet("Rigidizador al apoyo", (0, p.thickness / 2,
                                                         under - 0.6 * p.length), p.weld))
            welds.append(fillet("Placa de asiento al rigidizador", (0.6 * p.width, 0, under),
                                p.seat_plate_weld))
    elif st.bent_plate:
        for i, letter in enumerate("AB"):  # a leg on the support and a leg on the web each
            legs = [k for k, q in enumerate(items_) if q.name == "placas dobladas"][:2]
            for k in legs:
                items_[k] = dataclasses.replace(items_[k], name=f"placa doblada {letter}")
            if legs:
                items[f"placa doblada {letter}"] = Item(
                    ("Placa doblada A", "Placa doblada B")[i], grade("bent_plate"), bent=True)
        specs.append(bolts(st.bolt))
        u, v = 0.6 * p.plate_a.leg_beam, tw + p.plate_a.thickness / 2
        s, c = np.sin(st.skew), np.cos(st.skew)
        welds.append(fillet("Placas dobladas al alma de la viga",
                            (u * c - v * s, u * s + v * c, (top + bottom) / 2),
                            p.plate_a.weld, PLAN, "both"))
        notes.append(tr("Placas dobladas: el dibujo muestra cada ala por separado y el doblez "
                        "como una esquina; radio de doblez según el taller."))
    else:
        items["placa"] = Item("Placa de corte", grade("plate"))
        specs.append(bolts(p.bolt, slot_axis=X, slotted=("placa",)))
        welds.append(fillet("Placa al apoyo", (0, tw + p.thickness, (top + bottom) / 2),
                            p.weld))
    # where the connection is: from the top of the beam, and the end of the beam
    d = st.beam.d
    edge = st.setback + max(2.2 * d, 1.0)
    if not st.skew:
        y = tw
        dims.append(Dim([(edge, y, 0.0), (0.0, y, top), (0.0, y, bottom), (edge, y, -d)] if
                        not st.seat else [(edge, y, 0.0), (edge, y, -d)], True, row=0))
        xs = [(0.0, y, -d), (st.setback, y, -d)]
        points = st.bolt_points()
        dims.append(Dim(xs, row=0))
        if points:
            dims.append(Dim([(0.0, y, bottom), *((x, y, -z) for x, z in points[-1:]
                                                 if st.lines == 1)]
                            if st.lines == 1 else
                            [(0.0, y, bottom), *sorted({(x, y, bottom) for x, _ in points})],
                            row=1))
    seen = st.support_bolt_points()
    if seen:
        zs = sorted({-z for _, z in seen})
        dims.append(Dim([(0, 0, 0.0), *((0, 0, z) for z in zs)], True, SIDE, 0))
        dims.append(Dim([(0, y, zs[0]) for y in sorted({y for y, _ in seen})], False, SIDE, 0))
    if st.cope:
        c = st.cope
        dims.append(Dim([(st.setback, 0, -d), (st.setback + c.length, 0, -d)], row=2))
        notes.append(tr("Destaje de la viga: {c} de largo, {t} arriba y {b} abajo; esquinas "
                        "con radio.", c=data["beam_end"]["cope"].get("length"),
                        t=data["beam_end"]["cope"].get("top") or 0,
                        b=data["beam_end"]["cope"].get("bottom") or 0))
    pieces = whole_legs(items_, *(n for n, i in items.items() if i.section and not i.member))
    hidden = -st.beam.tf - 1.0
    plan_cut = not st.seat

    def plan(b) -> bool:  # under the top flange of the beam
        return not plan_cut or b.points[:, 2].min() < hidden

    def front(b) -> bool:  # the near flange of a column hides a beam on its web
        return not (st.support_kind == "column_web" and b.name == "apoyo"
                    and b.points[:, 1].min() > st.support.d / 2 - st.support.tf - 1.0)

    views = [View(FRONT, "ELEVACIÓN", Y, show=front),
             View(SIDE, "VISTA DESDE LA VIGA", X),
             View(PLAN, "PLANTA BAJO EL ALA SUPERIOR" if plan_cut else "PLANTA", Z,
                  minus(Y), show=plan)]
    return Detail(data.get("name", ""), tr(title), pieces, items, views, specs, welds, dims,
                  notes, electrode=st.electrode)


# ------------------------------------------------------------------ moment
def moment(data: dict[str, Any], mc) -> Detail:
    from openconex.connections.moment.fr_moment import ColumnFace, FlangeDetail

    from openfemconex import end_plate_project, ep_scene, wm_scene

    plate = end_plate_project.is_end_plate(data)
    scene = ep_scene if plate else wm_scene
    pieces = [dataclasses.replace(p, name="viga") if p.name == "sección reducida" else p
              for p in scene.parts(mc)]
    beam, column = mc.beam, mc.column
    sides = 2 if mc.two_sided else 1
    weak = mc.support is ColumnFace.WEB
    steel = data.get("plate_grade", "")

    def grade(block: str) -> str:
        return (data.get(block) or {}).get("grade") or steel

    flanges, end = grade("flange_plates"), grade("end_plate")
    stiff = (data.get("column_side") or {}).get("grade") or end or flanges or grade("web_plate")
    items = {
        "columna": Item("Columna", data.get("column_grade", ""), section(column.name), True,
                        layer="S-COLS"),
        "viga": Item("Viga", data.get("beam_grade", ""), section(beam.name), True,
                     quantity=sides, layer="S-BEAM"),
        "placa de extremo": Item("Placa de extremo", end),
        "rigidizador de la extensión": Item("Rigidizador de la extensión", end),
        "rigidizador": Item("Rigidizador del alma", end),
        "placas de ala": Item("Placa de ala", flanges),
        "placas de conexión": Item("Placa de conexión", flanges),
        "placa del alma": Item("Placa del alma", grade("web_plate")),
        "placas de continuidad": Item("Placa de continuidad", stiff),
        "placa doble": Item("Placa de refuerzo del alma", stiff)}
    present = {p.name for p in pieces}
    items = {k: v for k, v in items.items() if k in present}
    h, tf = beam.d / 2, beam.tf
    welds: list[Weld] = []
    dims: list[Dim] = []
    specs: list[Bolts] = []
    notes: list = []
    pending: list[str] = []
    many = {"quantity": 2 * sides}
    x_end = float(bounds(pieces, "viga")[1][0])
    if plate:
        ep = mc.end_plate
        title = "Conexión a momento con placa de extremo"
        joint = "ajuste apretado (snug-tight)" if ep.snug_tight else "pretensados"
        specs.append(bolts(ep.bolt, joint=joint))
        tp = ep.thickness
        top, bottom = ep_scene.plate_height(beam, ep)
        welds.append(fillet("Alas de la viga a la placa de extremo", (tp, 0, h - tf),
                            ep.flange_weld, **many))
        if ep.flange_weld <= 0 and ep.weld_reinforcement > 0:
            notes.append(tr("Alas de la viga: penetración completa con filete de refuerzo de "
                            "{w}.", w=(data.get("end_plate") or {}).get("weld_reinforcement")))
        welds.append(fillet("Alma de la viga a la placa de extremo", (tp, 0, -0.3 * h),
                            ep.web_weld, quantity=sides))
        if "rigidizador de la extensión" in present:
            welds.append(fillet("Rigidizador a la placa de extremo", (tp, 0, h + 0.5 * (top - h)),
                                ep.stiffener_plate_weld, **many))
            welds.append(fillet("Rigidizador al ala de la viga", (tp + 0.7 * (top - h), 0, h),
                                ep.stiffener_flange_weld, **many))
        dims.append(Dim([(x_end, 0, -h), (x_end, 0, h), (x_end, 0, top)], True))
        dims.append(Dim([(0, 0, bottom), (tp, 0, bottom)]))
    else:
        title = {FlangeDetail.BOLTED_FLANGE_PLATE:
                 "Conexión a momento con placas de ala apernadas",
                 FlangeDetail.WELDED_FLANGE_PLATE:
                 "Conexión a momento con placas de ala soldadas"}.get(
                     mc.detail, "Conexión a momento con alas soldadas")
        start = wm_scene.beam_start(mc)
        if mc.detail is FlangeDetail.WELDED_FLANGE:
            spot = float(bounds(pieces, "placas de conexión")[1][0]) if weak and (
                "placas de conexión" in present) else 0.0
            welds.append(fillet("Alas de la viga a la columna", (spot, 0, h - tf), 0.0, **many))
        for p, sign in ((mc.top, 1.0), (mc.bottom or mc.top, -1.0)):
            if p is None or "placas de ala" not in present:
                continue
            z = sign * (h + p.thickness / 2)
            welds.append(fillet("Placa de ala a la columna", (0, 0, z), p.weld_to_column))
            if p.weld_length > 0:
                welds.append(fillet("Placa de ala a la viga",
                                    (start + 0.6 * p.weld_length, p.width / 2, sign * h),
                                    p.weld_to_beam, sides="arrow", length=p.weld_length,
                                    quantity=2,
                                    tail="" if not p.transverse_weld or sign < 0 else
                                    tr("Y EN EL EXTREMO")))
        if weak and "placas de conexión" in present and mc.top is not None:
            welds.append(fillet("Placa de conexión a la columna", (0, 0, h - tf / 2),
                                mc.top.weld_to_column, **many))
        if mc.web is not None:
            w = mc.web
            welds.append(fillet("Placa del alma a la columna", (0, beam.tw / 2, -0.35 * h),
                                w.weld, quantity=sides))
            specs.append(bolts(w.bolt, slot_axis=X, slotted=("placa del alma",),
                               label="Pernos del alma", axis=Y))
            line = wm_scene.web_bolt_line(mc)
            dims.append(Dim([(0, 0, -w.length / 2), (line, 0, -w.length / 2)], row=1))
        if mc.bolt is not None and mc.rows:
            specs.append(bolts(mc.bolt, slot_axis=X, slotted=("placas de ala",),
                               label="Pernos de las alas", axis=Z))
            sb = wm_scene.setback(mc)
            xs = [sb + mc.beam_lev + i * mc.spacing for i in range(mc.rows)]
            y0 = -float(max(p.width for p in (mc.top, mc.bottom or mc.top) if p)) / 2
            dims.append(Dim([(0, y0, 0), *((x, y0, 0) for x in xs)], view=PLAN))
            dims.append(Dim([(xs[-1], y, 0) for y in (-mc.gage / 2, mc.gage / 2)], True, PLAN))
        s = mc.seismic
        if s is not None and s.connection.value == "rbs" and s.rbs_b > 0:
            dims.append(Dim([(start, -beam.bf / 2, h), (start + s.rbs_a, -beam.bf / 2, h),
                             (start + s.rbs_a + s.rbs_b, -beam.bf / 2, h)], view=PLAN, row=1))
            rbs = data.get("seismic") or {}
            notes.append(tr("Sección reducida (RBS): a = {a}, b = {b}, c = {c}, con corte "
                            "circular; el dibujo la muestra con lados rectos.",
                            a=rbs.get("rbs_a"), b=rbs.get("rbs_b"), c=rbs.get("rbs_c")))
        dims.append(Dim([(x_end, 0, -h), (x_end, 0, h)], True))
        if start > 0:
            dims.append(Dim([(0, 0, -h), (start, 0, -h)]))
        if mc.access_hole is not None:
            notes.append(tr("Agujeros de acceso para soldar en el alma de la viga, con la "
                            "geometría del proyecto."))
    if mc.continuity_plate > 0 and "placas de continuidad" in present:
        where = (-column.tf, 0, h - tf / 2)
        welds.append(fillet("Placa de continuidad a las alas de la columna", where,
                            mc.continuity_plate_weld, quantity=4))
        web = mc.continuity_plate_web_weld
        welds.append(fillet("Placa de continuidad al alma de la columna",
                            (-column.d / 2, 0, h - tf / 2), web, zero="", quantity=4))
        if web <= 0:
            pending.append(tr("soldadura de las placas de continuidad al alma de la columna"))
        clip = (data.get("column_side") or {}).get("continuity_plate_clip") or "3/4 in"
        notes.append(tr("Placas de continuidad con esquinas recortadas {c} junto al alma.",
                        c=clip))
    if mc.doubler_plate > 0 and "placa doble" in present:
        welds.append(fillet("Placa de refuerzo del alma a las alas de la columna",
                            (-column.tf, column.tw / 2, -0.55 * h), mc.doubler_weld,
                            sides="arrow", quantity=2))
    if mc.seismic is not None:
        notes.append(tr("Conexión sismorresistente ({s}): respetar la zona protegida y las "
                        "soldaduras de demanda crítica del diseño.",
                        s=mc.seismic.system.value.upper()))
    near = column.d / 2 - column.tf - 1.0

    def front(b) -> bool:
        return not (weak and b.name == "columna" and b.points[:, 1].max() < -near)

    toward = minus(Y)
    if "placa del alma" in present or "placa doble" in present:
        toward = Y  # they are on this side of the web

        def front(b) -> bool:  # noqa: F811
            return not (weak and b.name == "columna" and b.points[:, 1].min() > near)

    if toward == Y and mc.two_sided:  # the notes, on the beam at the right
        for w in welds:
            if w.view == FRONT:
                w.point = (-column.d - w.point[0], *w.point[1:])
    up = minus(toward)
    views = [View(FRONT, "ELEVACIÓN", toward, show=front),
             View(SIDE, "VISTA DESDE LA VIGA", X), View(PLAN, "PLANTA", Z, up)]
    return Detail(data.get("name", ""), tr(title), pieces, items, views, specs, welds, dims,
                  notes, pending, electrode=data.get("electrode") or "E70XX")


# ------------------------------------------------------------------ splices of W shapes
def _renamed(pieces, rule: Callable[[Any], str]) -> list:
    """The parts with the names that ``rule`` gives; those without a name are left out."""
    out = []
    for p in pieces:
        if name := rule(p):
            out.append(dataclasses.replace(p, name=name))
    return out


def _thin(p) -> int:
    """Axis along which a box is thinnest."""
    b = p.mesh.bounds
    return int(np.argmin([b[1] - b[0], b[3] - b[2], b[5] - b[4]]))


def _middle(p) -> np.ndarray:
    b = np.array(p.mesh.bounds)
    return (b[0::2] + b[1::2]) / 2


def _along(pieces, names, axis: int) -> list[float]:
    """Different coordinates of the centres of the pieces along an axis."""
    values = sorted(float(_middle(p)[axis]) for p in pieces if p.name in names)
    return [v for i, v in enumerate(values) if not i or v - values[i - 1] > 1.0]


def splice(data: dict[str, Any], sp) -> Detail:
    from openfemconex import sp_scene
    from openfemconex.ep_scene import plate_height

    column = sp_scene._column(sp)
    low, high = sp_scene._shapes(sp)
    k = 2 if column else 0  # axis of the member
    n = 0 if column else 2  # axis across the flanges
    half = max(low.d, high.d) / 2
    inside = half - max(low.tf, high.tf) / 2

    def rule(p) -> str:
        middle = _middle(p)
        if p.name == "miembro":
            return "tramo inferior" if middle[k] < 0 else "tramo superior"
        if p.name == "cubreplacas":
            if _thin(p) == 1:
                return "placas del alma"
            return "placas de ala" if abs(middle[n]) > inside else "placas interiores"
        if p.name == "placas de extremo" and _thin(p) == 1:
            return "atiezadores"
        return "" if p.name == "soldaduras" else p.name

    pieces = _renamed(sp_scene.parts(sp), rule)
    grade = data.get("column_grade" if column else "beam_grade", "")
    plate = data.get("plate_grade", "")
    layer = "S-COLS" if column else "S-BEAM"
    names = ("Columna inferior", "Columna superior") if column else (
        "Viga, tramo izquierdo", "Viga, tramo derecho")
    end = (data.get("end_plate") or {}).get("grade") or plate
    items = {
        "tramo inferior": Item(names[0], grade, section(low.name), True, layer=layer),
        "tramo superior": Item(names[1], grade, section(high.name), True, layer=layer),
        "placas de ala": Item("Cubreplaca de ala", plate),
        "placas interiores": Item("Cubreplaca interior de ala", plate),
        "placas del alma": Item("Cubreplaca del alma", plate),
        "rellenos": Item("Placa de relleno", plate),
        "placa de tope": Item("Placa de tope", plate),
        "placas de extremo": Item("Placa de extremo", end),
        "atiezadores": Item("Atiezador", end)}
    present = {p.name for p in pieces}
    items = {name: item for name, item in items.items() if name in present}
    welds: list[Weld] = []
    dims: list[Dim] = []
    specs: list[Bolts] = []
    notes: list = []
    pending: list[str] = []

    def at(along: float, y: float, across: float) -> tuple[float, float, float]:
        """Point given along the member, across the web and across the flanges."""
        return (-across, y, along) if column else (along, y, across)

    joint = getattr(sp, "joint", "")
    flange, web = getattr(sp, "flange", None), getattr(sp, "web", None)
    end_plate = getattr(sp, "end_plate", None)
    title = "Empalme de columna" if column else "Empalme de viga"
    if end_plate is not None:
        title = "Empalme de viga con placas de extremo"
        t = end_plate.thickness
        top, bottom = plate_height(low, end_plate)
        specs.append(bolts(end_plate.bolt, joint="ajuste apretado (snug-tight)"
                           if end_plate.snug_tight else "pretensados"))
        welds.append(fillet("Alas a la placa de extremo", (t, 0, half - low.tf),
                            end_plate.flange_weld, quantity=4))
        if end_plate.flange_weld <= 0 and end_plate.weld_reinforcement > 0:
            notes.append(tr("Alas de la viga: penetración completa con filete de refuerzo de "
                            "{w}.", w=(data.get("end_plate") or {}).get("weld_reinforcement")))
        welds.append(fillet("Alma a la placa de extremo", (t, 0, -0.3 * half),
                            end_plate.web_weld, quantity=2))
        if "atiezadores" in present:
            welds.append(fillet("Atiezador a la placa de extremo", (t, 0, half + 0.6 *
                                                                    (top - half)),
                                end_plate.stiffener_plate_weld, quantity=4))
            welds.append(fillet("Atiezador al ala", (t + 0.8 * (top - half), 0, half),
                                end_plate.stiffener_flange_weld, quantity=4))
        reach = float(bounds(pieces, "tramo inferior")[0][0])
        dims.append(Dim([(reach, 0, bottom), (reach, 0, -half), (reach, 0, half),
                         (reach, 0, top)], True))
        dims.append(Dim([(-t, 0, bottom), (0, 0, bottom), (t, 0, bottom)]))
    if flange is not None:
        specs.append(bolts(flange.bolt, label="Pernos de las alas", axis=X if column else Z))
        e0, e1 = (c[k] for c in bounds(pieces, "placas de ala"))
        g = sp.gap / 2
        view = SIDE if column else PLAN
        dims.append(Dim([at(v, 0, 0) for v in sorted({e0, -g, g, e1})], column, view))
        dims.append(Dim([at(g, 0, 0), at(g + flange.lev_member, 0, 0)], column, view, 1))
    if web is not None:
        specs.append(bolts(web.bolt, label="Pernos del alma", axis=Y))
        e0, e1 = (c[k] for c in bounds(pieces, "placas del alma"))
        g = sp_scene._gap(sp) / 2
        side = half + (flange.thickness if flange is not None else 0.0)
        edge = side if column else -side
        dims.append(Dim([at(v, 0, edge) for v in sorted({e0, -g, g, e1})], column))
        dims.append(Dim([at(g, 0, edge), at(g + web.lev_member, 0, edge)], column, row=1))
        zs = (-half, -web.height / 2, web.height / 2, half)
        dims.append(Dim([at(e0, 0, z) for z in zs], not column))
    weld = getattr(sp, "weld", None) or getattr(getattr(sp, "plate", None), "weld", None)
    if weld is not None:
        if column:
            title = "Empalme de columna con placas soldadas en taller y apernadas en obra"
            where = (half + flange.thickness / 2, flange.width / 2,
                     -(weld.setback + 0.6 * weld.length))
            view = SIDE
        else:
            title = "Empalme de viga con placas de ala soldadas"
            where = (sp.gap / 2 + weld.setback + 0.6 * weld.length, -sp.plate.width / 2,
                     half + sp.plate.thickness / 2)
            view = PLAN
            e0, e1 = (float(c[0]) for c in bounds(pieces, "placas de ala"))
            dims.append(Dim([(v, -sp.plate.width / 2, half) for v in
                             (e0, -sp.gap / 2, sp.gap / 2, e1)], view=PLAN))
            dims.append(Dim([(e0, -sp.plate.width / 2, half), (e0, sp.plate.width / 2, half)],
                            True, PLAN))
        welds.append(fillet("Cubreplaca al ala", where, weld.size, view, "arrow",
                            length=weld.length, quantity=4,
                            tail=tr("Y EN EL EXTREMO") if weld.transverse else ""))
    elif joint in ("cjp", "pjp"):
        full = joint == "cjp"
        title = {(True, True): "Empalme de columna con penetración completa",
                 (True, False): "Empalme de columna con penetración parcial",
                 (False, True): "Empalme de viga con penetración completa"}[(column, full)]
        for label, where, throat in (
                ("Alas", at(0, 0, min(low.d, high.d) / 2), getattr(sp, "flange_throat", 0.0)),
                ("Alma", at(0, 0, -0.3 * half), getattr(sp, "web_throat", 0.0))):
            if full:
                welds.append(Weld(label, where, 0.0, kind="bevel", sides="arrow", tail="CJP",
                                  quantity=2 if label == "Alas" else 1))
            elif throat > 0:
                welds.append(Weld(label, where, throat, kind="bevel", sides="arrow",
                                  tail="PJP", effective=True,
                                  quantity=2 if label == "Alas" else 1))
        if getattr(sp, "access_hole", None) is not None:
            hole = data.get("weld") or {}
            notes.append(tr("Agujeros de acceso en el alma: {l} de largo y {h} de alto.",
                            l=hole.get("access_length"), h=hole.get("access_height")))
        if column:
            pending.append(tr("placas o ángulos de montaje"))
    butt = getattr(sp, "butt", None)
    if butt is not None:
        title = "Empalme de columna con placa de tope"
        t = butt.thickness / 2
        welds.append(fillet("Columna superior a la placa", at(t, 0, high.d / 2),
                            butt.weld_upper, around=True, sides="arrow"))
        welds.append(fillet("Columna inferior a la placa", at(-t, 0, low.d / 2),
                            butt.weld_lower, around=True, sides="arrow"))
        if butt.stiffeners is not None and "atiezadores" in present:
            lo, hi = bounds(pieces, "atiezadores")
            welds.append(fillet("Atiezador a la placa de tope",
                                (-abs(lo[0]), 0, t if hi[2] > t + 1 else -t),
                                butt.stiffeners.plate_weld, quantity=2))
        dims.append(Dim([at(-t, 0, butt.depth / 2), at(t, 0, butt.depth / 2)], True))
        dims.append(Dim([at(0, 0, z) for z in (-butt.depth / 2, -high.d / 2, high.d / 2,
                                               butt.depth / 2)]))
    if column and getattr(sp, "finished_ends", False):
        notes.append(tr("Extremos de las columnas cepillados para trabajar por contacto."))
    if column:
        views = [View(FRONT, "ELEVACIÓN DEL ALMA", minus(Y)),
                 View(SIDE, "ELEVACIÓN DEL ALA", X), View(PLAN, "PLANTA", Z, Y)]
    else:
        views = [View(FRONT, "ELEVACIÓN", minus(Y)), View(SIDE, "VISTA DESDE EL EXTREMO", X),
                 View(PLAN, "PLANTA", Z, Y)]
    return Detail(data.get("name", ""), tr(title), pieces, items, views, specs, welds, dims,
                  notes, pending, electrode=(data.get("weld") or {}).get("electrode") or (
                      data.get("electrode") or "E70XX") if welds else "")


# ------------------------------------------------------------------ splices of angles
def angle_splice(data: dict[str, Any], sp) -> Detail:
    from openfemconex import angle_scene

    def rule(p) -> str:
        if p.name == "cubreplacas":
            return "placas del ala vertical" if _thin(p) == 1 else "placas del ala horizontal"
        return p.name

    pieces = _renamed(angle_scene.parts(sp), rule)
    grade, plate = data.get("grade", ""), data.get("plate_grade", "")
    number = 2 if sp.kind.double else 1
    half = angle_scene.plate_length(sp)
    label = "2 ángulos" if sp.kind.double else "Ángulo"
    long = 2 * float(bounds(pieces, "ángulo de empalme")[1][0]) if any(
        p.name == "ángulo de empalme" for p in pieces) else 0.0
    items = {
        "tramo A": Item(f"{label}, tramo A", grade, section(sp.member_a.name), True,
                        quantity=number, layer="S-BRAC"),
        "tramo B": Item(f"{label}, tramo B", grade, section(sp.member_b.name), True,
                        quantity=number, layer="S-BRAC"),
        "placas del ala vertical": Item("Cubreplaca del ala vertical", plate),
        "placas del ala horizontal": Item("Cubreplaca del ala horizontal", plate),
        "placa central": Item("Placa central", plate),
        "rellenos": Item("Placa de relleno", plate),
        "ángulo de empalme": Item(
            "Ángulo de empalme", data.get("splice_angle_grade", ""),
            section(data.get("splice_angle") or ""), quantity=number, length=long,
            mass=angle_mass(data.get("splice_angle") or "", long))}
    pieces = whole_legs(pieces, "ángulo de empalme")
    present = {p.name for p in pieces}
    items = {k: v for k, v in items.items() if k in present}
    specs: list[Bolts] = []
    dims: list[Dim] = []
    joint = "deslizamiento crítico" if sp.slip_critical else ""
    points = angle_scene.bolt_points(sp)
    for leg, leg_splice in sp.legs():
        axis = Y if leg == "v" else Z
        specs.append(bolts(leg_splice.bolt, joint=joint, axis=axis,
                           label="Pernos del ala vertical" if leg == "v" else
                           "Pernos del ala horizontal"))
        view = FRONT if leg == "v" else PLAN
        mine = [p[1:] for p in points if p[0] == leg]
        end = sp.joint_gap / 2 + leg_splice.lev_member + leg_splice.length
        g = sp.joint_gap / 2
        y = min(p[1] for p in mine)
        dims.append(Dim([(x, y, 0.0) for x in (-end, -g, g, end)], view=view))
        dims.append(Dim([(g, y, 0.0), (g + leg_splice.lev_member, y, 0.0)], view=view, row=1))
        if leg == "v":
            zs = sorted({p[2] for p in mine} | {0.0, sp.member_a.leg_v})
            dims.append(Dim([(-half, 0, z) for z in zs], True))
        else:
            heel = angle_scene._y0(sp)
            ys = sorted({p[1] for p in mine if p[1] > 0} | {heel, heel + sp.member_a.leg_h})
            dims.append(Dim([(-half, v, 0) for v in ys], True, PLAN))
    notes = []
    if sp.kind.double and sp.back_gap > 0:
        notes.append(tr("Separación entre las espaldas de los dos ángulos: {g}.",
                        g=data.get("back_gap")))
    views = [View(FRONT, "ELEVACIÓN", minus(Y)), View(SIDE, "VISTA DESDE EL EXTREMO", X),
             View(PLAN, "PLANTA", Z, Y)]
    return Detail(data.get("name", ""), tr("Empalme de ángulos"), pieces, items, views, specs,
                  [], dims, notes)


# ------------------------------------------------------------------ splices of tubes
def hss_splice(data: dict[str, Any], sp) -> Detail:
    from openfemconex import hss_scene

    def rule(p) -> str:
        return "" if p.name == "soldadura" else p.name

    pieces = _renamed(hss_scene.parts(sp), rule)
    grade, plate = data.get("grade") or sp.tube_a.grade, data.get("plate_grade", "")
    a, b = sp.tube_a, sp.tube_b
    items = {
        "tubo A": Item("Tubo A", grade, section(a.name), True, layer="S-COLS"),
        "tubo B": Item("Tubo B", grade, section(b.name), True, layer="S-COLS"),
        "brida A": Item("Brida del tubo A", plate), "brida B": Item("Brida del tubo B", plate),
        "placa de tope": Item("Placa de tope", plate),
        "placa pasante": Item("Placa pasante", plate),
        "cubreplacas": Item("Cubreplaca", plate), "rellenos": Item("Placa de relleno", plate),
        "atiezadores": Item("Atiezador", plate)}
    present = {p.name for p in pieces}
    items = {k: v for k, v in items.items() if k in present}
    welds: list[Weld] = []
    dims: list[Dim] = []
    specs: list[Bolts] = []
    notes: list = []
    ra, rb = a.d / 2, b.d / 2
    title = "Empalme de tubos HSS"
    stiffeners = None
    face = 0.0
    if sp.flange is not None:
        f = sp.flange
        title = "Empalme de tubos HSS con bridas"
        ta, tb = f.plate_a.thickness, f.plate_b.thickness
        specs.append(bolts(f.bolt, joint="deslizamiento crítico" if f.slip_critical else
                           "pretensados"))
        if ta == tb and "brida B" in items:  # the same piece on both sides
            pieces = _renamed(pieces, lambda p: "brida A" if p.name == "brida B" else p.name)
            items.pop("brida B")
            items["brida A"].label = "Brida"
        welds.append(fillet("Tubo A a su brida", (-ta, 0, ra), f.weld_a.size, around=True,
                            sides="arrow"))
        welds.append(fillet("Tubo B a su brida", (tb, 0, rb), f.weld_b.size, around=True,
                            sides="arrow"))
        deep = f.depth or f.width
        dims.append(Dim([(-ta, 0, -deep / 2), (0, 0, -deep / 2), (tb, 0, -deep / 2)]))
        dims.append(Dim([(-ta, 0, z) for z in (-deep / 2, -ra, ra, deep / 2)], True))
        stiffeners, face = f.stiffeners, tb
        if a.kind.value == "round":
            points = hss_scene.bolt_points(sp)
            circle = 2 * float(np.hypot(*points[0]))
            notes.append(lambda fmt: tr(
                "Pernos de la brida: {n} a igual separación en un círculo de {d} de diámetro.",
                n=len(points), d=fmt.length(circle)))
    elif sp.groove is not None:
        g = sp.groove
        full = g.weld == "cjp"
        title = ("Empalme de tubos HSS con penetración completa" if full else
                 "Empalme de tubos HSS con penetración parcial")
        welds.append(Weld("Tubo con tubo", (0.0, 0.0, min(ra, rb)), 0.0 if full else g.throat,
                          kind="bevel", sides="arrow", around=True, effective=not full,
                          tail="CJP" if full else "PJP"))
        if full:
            notes.append(tr("Respaldo de la soldadura de penetración completa según el "
                            "procedimiento de soldadura."))
        reach = float(bounds(pieces, "tubo A")[0][0])
        dims.append(Dim([(reach, 0, -ra), (reach, 0, ra)], True))
    elif sp.butt is not None:
        p = sp.butt
        title = "Empalme de tubos HSS con placa de tope"
        t, deep = p.plate.thickness / 2, p.depth or p.width
        welds.append(fillet("Tubo A a la placa", (-t, 0, ra), p.weld_a.size, around=True,
                            sides="arrow"))
        welds.append(fillet("Tubo B a la placa", (t, 0, rb), p.weld_b.size, around=True,
                            sides="arrow"))
        dims.append(Dim([(-t, 0, -deep / 2), (t, 0, -deep / 2)]))
        dims.append(Dim([(-t, 0, z) for z in (-deep / 2, -ra, ra, deep / 2)], True))
        stiffeners, face = p.stiffeners, t
    elif sp.side is not None:
        s = sp.side
        title = "Empalme de tubos HSS con cubreplacas"
        specs.append(bolts(s.bolt))
        if s.blind is not None:
            specs[-1].label = "Pernos ciegos"
            specs[-1].hole = specs[-1].slot = s.blind.hole
            specs[-1].kind = s.blind.name
        from openconex.connections.splice.hss import side_bolt_positions

        for key, side in (("z", s.plates_z), ("y", s.plates_y)):
            if side is None:
                continue
            xs = [x for x, _ in side_bolt_positions(sp, key)]
            g = s.gap / 2
            (e0, *_), (e1, *_) = bounds(pieces, "cubreplacas")
            first = min(x for x in xs if x > 0)
            for row, line in enumerate(((e0, -g, g, e1), (g, first))):
                dims.append(Dim([(x, -side.width / 2, 0) if key == "z" else
                                 (x, 0, -side.width / 2) for x in line],
                                view=PLAN if key == "z" else FRONT, row=row))
    elif sp.through is not None:
        t = sp.through
        title = "Empalme de tubos HSS con placa pasante"
        g = t.gap / 2
        y = t.plate.thickness / 2
        welds.append(fillet("Tubo a la placa pasante", (g + 0.6 * t.weld_length, ra, y),
                            t.weld_size, PLAN, "both", length=t.weld_length,
                            quantity=4))
        dims.append(Dim([(x, -t.width / 2, 0) for x in (-g - t.weld_length, -g, g,
                                                        g + t.weld_length)], view=PLAN))
        dims.append(Dim([(-g, u, 0) for u in (-t.width / 2, -a.bf / 2, a.bf / 2,
                                              t.width / 2)], True, PLAN))
        notes.append(tr("Ranura de los tubos: espesor de la placa más {c} de holgura.",
                        c=(data.get("through") or {}).get("slot_clearance") or "1/16 in"))
    if stiffeners is not None and "atiezadores" in present:
        hi = bounds(pieces, "atiezadores")[1]
        welds.append(fillet("Atiezador a la placa", (face, 0, 0.5 * (hi[2] + rb)),
                            stiffeners.plate_weld, quantity=2))
        welds.append(fillet("Atiezador al tubo", (face + 0.5 * (hi[0] - face), 0, rb),
                            stiffeners.member_weld, quantity=2))
    if sp.finished_ends and data.get("member") == "column" and sp.side is None:
        notes.append(tr("Extremos de los tubos cepillados para trabajar por contacto."))
    views = [View(FRONT, "ELEVACIÓN", minus(Y)),
             View(SIDE, "VISTA DESDE EL EXTREMO", X), View(PLAN, "PLANTA", Z, Y)]
    electrode = (data.get("weld") or {}).get("electrode") or "E70XX"
    return Detail(data.get("name", ""), tr(title), pieces, items, views, specs, welds, dims,
                  notes, electrode=electrode if welds else "")


# ------------------------------------------------------------------ truss on a column
def truss(data: dict[str, Any], ts) -> Detail:
    from openfemconex import tr_scene
    from openfemconex.truss_project import ROLES, member_geometry
    from openfemconex.units import display_units

    geometry = member_geometry(data, display_units(data.get("units", "SI_kN_m")))
    pieces = tr_scene.parts(ts, geometry)
    bars = [p for p in pieces if p.name == "barras"]
    pieces = [p for p in pieces if p.name != "barras"]
    plate = data.get("plate_grade", "")
    shape = ts.column.shape if ts.is_w else None
    items = {
        "columna": Item("Columna", data.get("column_grade", ""), section(data.get("column", "")),
                        True, layer="S-COLS"),
        "placa de columna": Item("Placa de columna", plate),
        "placa de armadura": Item("Placa de armadura", plate),
        "atiezadores": Item("Atiezador", plate)}
    welds: list[Weld] = []
    cp, tp = ts.column_plate, ts.truss_plate
    for bar, g in zip(bars, geometry, strict=True):
        name = f"barra {g.role}"
        pieces.append(dataclasses.replace(bar, name=name))
        block = data["members"][g.role]
        items[name] = Item(ROLES[g.role][1], block.get("grade", ""), section(g.section), True,
                           layer="S-BRAC")
        end = ts.member(g.role)
        corners = np.asarray(bar.mesh.points, dtype=float)  # the end at the plate
        corners = corners[corners[:, 0] < corners[:, 0].min() + 1.0]
        welds.append(fillet(f"{ROLES[g.role][1]} a la placa",
                            (corners[0, 0], 0, corners[:, 2].max()),
                            end.weld_size, sides="arrow", length=end.weld_length))
    present = {p.name for p in pieces}
    items = {k: v for k, v in items.items() if k in present}
    b = ts.bolts
    specs = [bolts(b.bolt, joint="deslizamiento crítico" if b.slip_critical else "")]
    rows = b.row_z()
    y = max(tp.width, cp.width) / 2
    dims = [Dim([(0, -y, z) for z in sorted({-tp.bottom, *rows, tp.top})], True, SIDE),
            Dim([(0, v, -tp.bottom) for v in sorted({-tp.width / 2, *b.column_y(),
                                                     tp.width / 2})], False, SIDE),
            Dim([(-cp.thickness, 0, -tp.bottom), (0, 0, -tp.bottom),
                 (tp.thickness, 0, -tp.bottom)]),
            Dim([(-ts.column.H if not ts.is_w else -shape.d, 0, z) for z in
                 (-tp.bottom, 0.0, *sorted(g.z for g in geometry), tp.top)], True)]
    notes = [tr("Las barras se dibujan como cajas con el alto y el ancho de su sección; las "
                "alturas van al punto de trabajo de cada barra.")]
    if not ts.is_w:
        welds.append(Weld("Placa de columna a las esquinas del tubo",
                          (-cp.thickness, 0.0, -0.8 * cp.bottom), 0.0, kind="flare",
                          sides="arrow", quantity=2, length=ts.column.corner_weld_length))
        if ts.column.stiffener is not None:
            level = tr_scene.stiffener_levels(ts)[1]
            welds.append(fillet("Atiezador a la placa y a la columna",
                                (-cp.thickness, 0, level), ts.column.stiffener.weld_size,
                                quantity=2))
    views = [View(FRONT, "ELEVACIÓN", minus(Y)), View(SIDE, "VISTA DE LA PLACA", X,
                                                      show=lambda p: not p.name.startswith(
                                                          "barra ")),
             View(PLAN, "PLANTA", Z, Y)]
    return Detail(data.get("name", ""), tr("Apoyo de armadura en columna"), pieces, items,
                  views, specs, welds, dims, notes, electrode=data.get("electrode") or "E70XX")


# ------------------------------------------------------------------ column on a beam
def column_on_beam(data: dict[str, Any], cb) -> Detail:
    from openfemconex import cb_scene

    pieces = cb_scene.parts(cb)
    column, beam = cb.column, cb.beam.shape
    real = getattr(cb, "true_column", None) or column
    plate = data.get("plate_grade", "")
    items = {
        "viga": Item("Viga", data.get("beam_grade") or beam.grade, section(beam.name), True,
                     layer="S-BEAM"),
        "columna": Item("Columna", data.get("column_grade") or real.shape.grade,
                        section(real.shape.name), True, layer="S-COLS"),
        "columna inferior": Item("Columna inferior", data.get("column_grade") or
                                 real.shape.grade,
                                 section((cb.lower_column or column).shape.name) if getattr(
                                     cb, "through", False) else "", True, layer="S-COLS"),
        "placa base": Item("Placa base de la columna", plate),
        "placa de apoyo": Item("Placa de apoyo", plate),
        "atiezadores": Item("Atiezador del alma", plate)}
    present = {p.name for p in pieces}
    items = {k: v for k, v in items.items() if k in present}
    tp, e, d = cb.plate_thickness, cb.eccentricity, beam.d
    welds = [fillet("Columna a la placa o a la viga", (column.length / 2, e, tp),
                    cb.weld.size if cb.weld.kind == "fillet" else 0.0, sides="arrow",
                    around=True, quantity=2 if getattr(cb, "through", False) else 1)]
    dims: list[Dim] = []
    specs: list[Bolts] = []
    notes: list = []
    x0 = float(bounds(pieces, "viga")[0][0])
    dims.append(Dim([(x0, 0, -d), (x0, 0, 0), (x0, 0, tp)] if tp else
                    [(x0, 0, -d), (x0, 0, 0)], True))
    p = cb.plate
    grid = cb.bolts
    if p is not None:
        w = p.width / 2
        if grid is not None:
            specs.append(bolts(grid.bolt, joint="deslizamiento crítico" if grid.slip_critical
                               else "pretensados" if grid.pretension else ""))
            dims.append(Dim([(x, e - w, 0) for x in sorted({-p.length / 2, *grid.xs(),
                                                            p.length / 2})], view=PLAN))
            dims.append(Dim([(-p.length / 2, e + y, 0) for y in sorted({-w, *grid.ys(), w})],
                            True, PLAN))
        else:
            dims.append(Dim([(-p.length / 2, -w, 0), (p.length / 2, -w, 0)], view=PLAN))
            dims.append(Dim([(-p.length / 2, -w, 0), (-p.length / 2, w, 0)], True, PLAN))
            welds.append(fillet("Placa de apoyo a la viga", (-p.length / 2, 0, 0),
                                p.weld_size, sides="arrow", around=True))
    if p is None and not (data.get("tilt_x") or data.get("tilt_y")):
        (x0, y0, z0), (x1, y1, _) = bounds(pieces, "columna")
        dims.append(Dim([(x0, y0, z0), (x1, y0, z0)], view=PLAN))
        dims.append(Dim([(x0, y0, z0), (x0, y1, z0)], True, PLAN))
    st = cb.stiffeners
    if st is not None and "atiezadores" in present:
        lo, hi = bounds(pieces, "atiezadores")
        x = float(hi[0])
        welds.append(fillet("Atiezador al alma de la viga", (x, -beam.tw / 2, -0.4 * d),
                            st.weld_size, zero="", quantity=2 * st.pairs))
        xs = _along(pieces, {"atiezadores"}, 0)
        if len(xs) > 1:
            dims.append(Dim([(v, 0, -d) for v in xs]))
        if st.clip > 0:
            notes.append(tr("Atiezadores con esquinas recortadas {c} junto al alma.",
                            c=(data.get("stiffeners") or {}).get("clip")))
    if e:
        dims.append(Dim([(0, 0, -d), (0, e, -d)], False, SIDE))
    if cb.beam.end_distance is not None:
        dims.append(Dim([(0, 0, -d), (cb.beam.end_distance, 0, -d)], row=1))
    if data.get("tilt_x") or data.get("tilt_y"):
        notes.append(tr("Columna inclinada: {x}° a lo largo de la viga y {y}° a través.",
                        x=data.get("tilt_x") or 0, y=data.get("tilt_y") or 0))
    if cb.milled:
        notes.append(tr("Extremo de la columna cepillado para trabajar por contacto."))
    views = [View(FRONT, "ELEVACIÓN", minus(Y)), View(SIDE, "VISTA DESDE EL EXTREMO", X),
             View(PLAN, "PLANTA", Z, Y)]
    return Detail(data.get("name", ""), tr("Columna sobre viga"), pieces, items, views, specs,
                  welds, dims, notes,
                  electrode=(data.get("weld") or {}).get("electrode") or "E70XX",
                  axes=[Line(FRONT, (0, 0, -1.2 * d), (0, 0, 500))])


MODULES = {"shear_tab": "shear_tab_project", "moment_end_plate": "end_plate_project",
           "splice": "splice_project", "angle_splice": "angle_splice_project",
           "hss_splice": "hss_splice_project", "truss_support": "truss_project",
           "column_on_beam": "column_on_beam_project"}
"""Module that builds each type."""

DESCRIBERS: dict[str, Callable[[dict[str, Any], Any], Detail]] = {
    "shear_tab": shear, "moment_end_plate": moment, "splice": splice,
    "angle_splice": angle_splice, "hss_splice": hss_splice, "truss_support": truss,
    "column_on_beam": column_on_beam,
}
"""By the type of the block in the project file."""


def describe(data: dict[str, Any], units) -> Detail:
    """The drawing data of a block of ``connections``."""
    import importlib

    kind = data["type"]
    module = importlib.import_module(f"openfemconex.{MODULES[kind]}")
    return DESCRIBERS[kind](data, module.build(data, units))
