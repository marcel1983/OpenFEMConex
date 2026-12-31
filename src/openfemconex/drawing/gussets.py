# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Drawings of the connections with a gusset: braces at a beam and a column, chevron braces,
joints of a truss with its splices and supports, and the end of any brace. Units: mm."""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np

from openfemconex.drawing.common import (
    Draft,
    X,
    Y,
    Z,
    angle_mass,
    angle_name,
    bent_mass,
    bounds,
    fillet,
    middle_of,
    minus,
    section,
    whole_legs,
)
from openfemconex.drawing.detail import (
    DENSITY,
    FRONT,
    PLAN,
    SIDE,
    Angle,
    Detail,
    Dim,
    Item,
    Line,
    Slant,
    View,
    Weld,
)
from openfemconex.i18n import tr

__all__ = ["End", "brace_ends", "bracing", "chevron", "gusset_joint"]

BODY = ("arriostre", "arriostre superior", "arriostre inferior", "barras")
"""Names of the braces and members in the 3D views."""
EXTRA = ("placas de refuerzo", "placa del HSS", "pernos del arriostre", "piezas del alma",
         "rellenos", "ángulos de las alas")
"""Names of what joins them to their gusset."""


@dataclass
class End:
    """The end of a brace or of a member of a truss at its gusset."""

    label: str
    brace: Any
    ec: float
    at: Callable[..., Any]
    """Point of the model at a point of the frame of the gusset and at a distance from the
    middle of its thickness."""
    level: tuple[float, float, float]
    """Direction from which its angle is given."""
    view: str = FRONT
    member: str = "Arriostre"
    """What it is, for the bill."""

    def __post_init__(self) -> None:
        from openconex.connections.bracing.brace import frame_of

        self.frame = frame_of(self.brace, self.ec)

    def point(self, s: float, across: float = 0.0, out: float = 0.0) -> np.ndarray:
        """Point at ``s`` along the brace from its work point."""
        return np.asarray(self.at(self.frame.at(s, across), out), dtype=float)

    @property
    def way(self) -> np.ndarray:
        return self.point(1.0) - self.point(0.0)

    @property
    def across(self) -> np.ndarray:
        return self.point(0.0, 1.0) - self.point(0.0)

    @property
    def out(self) -> np.ndarray:
        return self.point(0.0, 0.0, 1.0) - self.point(0.0)

    @property
    def turn(self) -> np.ndarray:
        """Rows with the directions across the brace, out of the gusset and along it."""
        a, b, c = self.across, self.out, self.way
        return np.array([a if np.cross(b, c) @ a > 0 else -a, b, c])

    def distance(self, p: np.ndarray) -> float:
        """From its axis; far for what is behind the work point."""
        d = p - self.point(0.0)
        return math.hypot(d @ self.across, d @ self.out) if d @ self.way > 0 else math.inf

    @property
    def same(self) -> tuple:
        """What makes two ends the same pieces."""
        b = self.brace
        return (b.section, b.grade, b.weld, b.weld_length, b.slot_gap, b.bolts, b.lap,
                b.reinforcement, b.w_end, b.fillets, b.gusset.thickness)


def _reach(parts, name: str, way: np.ndarray) -> float:
    """Length of a piece along a direction."""
    return max((float(np.ptp(np.asarray(p.mesh.points) @ way)) for p in parts if p.name == name),
               default=0.0)


def brace_ends(draft: Draft, ends: list[End]) -> None:
    """The braces with the pieces, bolts and welds of their ends, whose names in the 3D
    view are those of :data:`BODY` and :data:`EXTRA`. The equal ones share their names."""
    groups: list[list[End]] = []
    for e in ends:
        for g in groups:
            if g[0].same == e.same and g[0].member == e.member:
                g.append(e)
                break
        else:
            groups.append([e])
    number = {id(e): i for i, g in enumerate(groups) for e in g}

    def owner(p) -> End:
        middle = middle_of(p)
        return min(ends, key=lambda e: e.distance(middle))

    claws: list[list[int]] = [[] for _ in ends]

    def rule(p) -> str:
        if p.name in BODY:
            return f"barra {number[id(owner(p))]}"
        if p.name in EXTRA:
            return f"{p.name} {number[id(owner(p))]}"
        return p.name

    for i, p in enumerate(draft.parts):
        if p.name == "ángulos de las alas":
            e = owner(p)
            claws[next(k for k, x in enumerate(ends) if x is e)].append(i)
    draft.rename(rule)
    for e, mine in zip(ends, claws, strict=True):
        if mine:
            legs = whole_legs([draft.parts[i] for i in mine], draft.parts[mine[0]].name,
                              turn=e.turn)
            for i, p in zip(mine, legs, strict=True):
                draft.parts[i] = p
    for i, g in enumerate(groups):
        _group(draft, g, i)
    seen: dict[tuple, list[End]] = {}
    for e in ends:
        key = round(e.brace.angle, 3), round(e.brace.section_end, 1), e.level[2] != 0
        seen.setdefault(key, []).append(e)
        far = e.brace.section_end + 10 * max(e.brace.section.height, e.brace.section.leg, 100)
        draft.axes.append(Line(e.view, tuple(e.point(0.0)), tuple(e.point(far))))
        if e.brace.section.round and (e.brace.slotted or e.brace.lap is not None):
            # its outline is inside the plate of its slot: the line where it comes out
            edge = math.sqrt(e.brace.section.height ** 2 - e.brace.slot_plate ** 2) / 2
            stop = e.brace.section_end + e.brace.weld_length + e.brace.gusset.edge
            draft.axes += [Line(e.view, tuple(e.point(e.brace.section_end, k * edge)),
                                tuple(e.point(stop, k * edge)), "S-BRAC") for k in (-1, 1)]
        if e.brace.angle < 89.9:
            draft.angles.append(Angle(tuple(e.point(0.0)), e.level, tuple(e.way), e.view))
    for (angle, start, upright), some in seen.items():
        names = tr(" y ").join(dict.fromkeys(e.label for e in some))
        text = ("{names}: eje a {a}° de la vertical; el extremo de la pieza queda a {d} del "
                "punto de trabajo, sobre su eje." if upright else
                "{names}: eje a {a}° de la horizontal; el extremo de la pieza queda a {d} del "
                "punto de trabajo, sobre su eje.")
        draft.notes.append(lambda fmt, text=text, names=names, start=start, angle=angle: tr(
            text, names=names, a=f"{angle:.4g}", d=fmt.length(start)))


def _group(draft: Draft, group: list[End], i: int) -> None:
    """The items, bolts, welds and notes of the ends that are the same."""
    from openconex.connections.bracing.brace import BraceKind

    from openfemconex.ar_mesh import bolt_lines, plate_span

    e, n = group[0], len(group)
    b = e.brace
    sec, half = b.section, b.gusset.thickness / 2
    double = sec.kind is BraceKind.DOUBLE_ANGLE
    draft.items[f"barra {i}"] = Item(e.member, b.grade, section(sec.label), True,
                                     quantity=n * (2 if double else 1), layer="S-BRAC")
    bolt_name = f"pernos del arriostre {i}"
    start = b.section_end
    many = {"view": e.view}

    def weld(label: str, s: float, a: float, out: float, size: float, count: int,
             **more) -> None:
        draft.welds.append(fillet(label, e.point(s, a, out), size, quantity=n * count, zero="",
                                  **{**many, **more}))

    if b.bolts is not None:
        draft.add_bolts(b.bolts.bolt, bolt_name, label="Pernos de la barra"
                        if e.member == "Barra" else "Pernos del arriostre")
        for x in group:
            ss, across = bolt_lines(x.brace)
            draft.slants.append(Slant([tuple(x.point(s, a)) for s in ss for a in across],
                                      tuple(x.way)))
    if b.lap is not None:
        draft.items[f"placa del HSS {i}"] = Item("Placa en la ranura", b.lap.grade)
        weld("Tubo a su placa", start + 0.6 * b.weld_length, sec.height / 2, 0.0, b.weld, 4,
             sides="both", length=b.weld_length)
    elif b.slotted:
        weld("Tubo a la cartela", start + 0.6 * b.weld_length, sec.height / 2, half, b.weld, 4,
             length=b.weld_length)
    if sec.kind is BraceKind.HSS:
        wide = b.slot_plate + b.slot_gap
        long = b.weld_length + (b.gusset.edge if b.slotted else 0.0)
        draft.notes.append(lambda fmt: tr(
            "Ranura de {s}: {w} de ancho y {l} de largo como mínimo.", s=section(sec.label),
            w=fmt.length(wide), l=fmt.length(long)))
    if b.fillets is not None:
        w = b.fillets
        heel = -b.axis_heel
        tail = {"tail": tr("Y EN EL EXTREMO")} if w.end else {}
        count = 2 if double else 1
        sides = "both" if double else "arrow"
        weld("Talón del ángulo a la cartela", b.tip + 0.6 * w.heel, heel, half, b.weld, count,
             sides=sides, length=w.heel, **tail)
        weld("Punta del ángulo a la cartela", b.tip + 0.6 * w.toe, heel + sec.leg, half, b.weld,
             count, sides=sides, length=w.toe)
    if b.reinforcement is not None:
        r = b.plates
        draft.items[f"placas de refuerzo {i}"] = Item("Placa de refuerzo del arriostre", r.grade)
        s0, s1 = plate_span(b)
        if r.weld > 0:
            weld("Placa de refuerzo al arriostre", s0 + 0.8 * (s1 - s0),
                 r.width / 2 if sec.kind is BraceKind.HSS else sec.height / 2, half, r.weld, 4,
                 sides="arrow", length=s1 - s0)
    if b.w_end is not None:
        _w_end(draft, group, i, weld)


def _w_end(draft: Draft, group: list[End], i: int, weld: Callable[..., None]) -> None:
    """What joins a W-shape brace to its gusset."""
    from openconex.connections.bracing.brace import BraceBolts, joint_of
    from openconex.connections.bracing.wbrace import PartKind, claw_angle, flange_face
    from openconex.core.shapes import aisc_shapes

    e, n = group[0], len(group)
    b, end, name = e.brace, e.brace.w_end, f"pernos del arriostre {i}"
    start, far = b.section_end, joint_of(b).s_start

    def lines(bolts, offsets) -> None:
        for x in group:
            s1 = joint_of(x.brace).s_start
            points = [tuple(x.point(s1 - k * bolts.pitch, a)) for k in range(bolts.rows)
                      for a in offsets]
            draft.slants.append(Slant(points, tuple(x.way)))

    if end.web is not None:
        w, part = end.web, end.web.section
        what = f"piezas del alma {i}"
        long = _reach(draft.parts, what, e.way)
        if part.kind is PartKind.PLATE:
            draft.items[what] = Item("Cubreplaca del alma", w.grade)
        elif part.kind is PartKind.TEE:
            mass = float(aisc_shapes().get(part.label)["A"]) * long * DENSITY
            draft.items[what] = Item("Te del alma", w.grade, section(part.label),
                                     quantity=2 * n, length=long, mass=mass)
        else:
            draft.items[what] = Item("Ángulo del alma", w.grade, section(part.label),
                                     quantity=4 * n, length=long,
                                     mass=angle_mass(part.label, long))
            draft.notes.append(tr("Los dos ángulos de cada lado del alma se dibujan como una "
                                  "sola pieza."))
        draft.items[f"rellenos {i}"] = Item("Placa de relleno", w.grade)
        draft.add_bolts(w.gusset.bolt, name, label="Pernos del arriostre a la cartela",
                        axis=tuple(e.out))
        g = w.gusset
        lines(g, [(k - (g.lines - 1) / 2) * g.gage for k in range(g.lines)])
        if not isinstance(w.brace, BraceBolts):
            weld("Pieza del alma al arriostre", start + 0.6 * w.brace.length, part.width / 2,
                 b.gusset.thickness / 2, w.brace.size, 4, sides="arrow", length=w.brace.length,
                 tail=tr("Y EN EL EXTREMO") if w.brace.end else "")
    if end.flanges is not None:
        c = end.flanges
        a = claw_angle(c)
        what = f"ángulos de las alas {i}"
        long = _reach(draft.parts, what, e.way)
        draft.items[what] = Item("Ángulo de ala", c.grade, section(c.label), quantity=4 * n,
                                 length=long, mass=angle_mass(c.label, long))
        draft.add_bolts(c.gusset.bolt, name, label="Pernos del arriostre a la cartela",
                        axis=tuple(e.out))
        y = flange_face(b) + c.gusset.gage_heel
        lines(c.gusset, [-y])
        lines(c.gusset, [y])
        if isinstance(c.brace, BraceBolts):
            for x in group:
                way = x.across if x.across[2] >= 0 else -x.across
                draft.add_bolts(c.brace.bolt, name, label="Pernos de los ángulos a las alas",
                                axis=tuple(np.round(way, 6)))
        else:
            weld("Ángulo al ala del arriostre", start + 0.6 * c.brace.length, flange_face(b),
                 b.gusset.thickness / 2 + a.t, c.brace.size, 8 if c.brace.heel else 4,
                 sides="arrow", length=c.brace.length,
                 tail=tr("Y EN EL EXTREMO") if c.brace.end else "")
    assert far > 0


# ------------------------------------------------------------------ shear plates and angles
def _angles(draft: Draft, rule: Callable[[Any], str], groups: dict[str, tuple[str, Any, int]],
            grade: str) -> None:
    """Name the double angles of the 3D view with ``rule``; ``groups`` gives, by that name,
    their label, their shear connection and how many angles there are."""
    draft.rename(lambda p: rule(p) if p.name == "ángulos" else p.name)
    first: dict[tuple, str] = {}  # those with the same angles share the name of the first
    same: dict[str, str] = {}
    for name, (label, link, count) in groups.items():
        el: Any = link.element
        a, b, t = link.beam_bolt_line + el.leh_beam, link.outstanding_leg, el.thickness
        draft.parts = whole_legs(draft.parts, name)
        same[name] = kept = first.setdefault((label, repr(link.element)), name)
        if kept != name:
            draft.items[kept].quantity += count
            continue
        draft.items[name] = Item(label, grade, angle_name(a, b, t), quantity=count,
                                 length=el.length, mass=bent_mass(a, b, t, el.length))
    draft.rename(lambda p: same.get(p.name, p.name))


def _same_gussets(draft: Draft) -> None:
    """One name for the gussets of the same steel, so the equal ones are one piece."""
    names = ("cartela superior", "cartela inferior")
    if len({draft.items[n].grade for n in names if n in draft.items}) == 1:
        draft.items["cartela"] = next(draft.items[n] for n in names if n in draft.items)
        draft.rename(lambda p: "cartela" if p.name in names else p.name)


def _is_angles(link) -> bool:
    return link.type.value == "double_angle"


# ------------------------------------------------------------------ braces at a column
def bracing(data: dict[str, Any], conn) -> Detail:
    from openconex.connections.bracing.brace import gusset_polygon, welded_edges
    from openconex.connections.bracing.corner import GussetShear, GussetWeld, placed_brace
    from openconex.connections.moment.fr_moment import MomentConnection

    from openfemconex import ar_scene
    from openfemconex.ar_mesh import beam_start
    from openfemconex.bracing_hss import any_through

    draft = Draft(ar_scene.parts(conn))
    plate = data.get("plate_grade", "")
    eb, ec, beam, column = conn.eb, conn.ec, conn.beam, conn.column
    draft.items = {
        "columna": Item("Columna", data.get("column_grade") or column.grade,
                        section(column.name), True, layer="S-COLS"),
        "viga": Item("Viga", data.get("beam_grade", ""), section(beam.name), True,
                     layer="S-BEAM"),
        "placa": Item("Placa simple", plate),
        "placas de conexión": Item("Placa de conexión", plate),
        "placa del alma": Item("Placa del alma", plate)}
    ends: list[End] = []
    links: dict[str, tuple[str, Any, int]] = {}
    left = -ec if not conn.on_web else -column.bf / 2
    levels = [-eb, eb]
    joined: list[float] = []
    across: list[float] = [ec]
    for role, side in conn.sides():
        brace, wp = placed_brace(conn, role)
        sign = 1.0 if role == "upper" else -1.0
        x0, tg = ec + side.setback, brace.gusset.thickness

        def at(p, y: float = 0.0, x0=x0, sign=sign, gap=side.gap) -> np.ndarray:
            return np.array([x0 + p[0], y, sign * (eb + gap + p[1])])

        name = brace.name or tr("Arriostre superior" if sign > 0 else "Arriostre inferior")
        ends.append(End(name, brace, wp, at, X))
        what = "cartela superior" if sign > 0 else "cartela inferior"
        draft.items[what] = Item("Cartela", brace.gusset.grade)
        lb, lc = welded_edges(gusset_polygon(brace, wp))
        levels.append(sign * (eb + side.gap + lc))
        if len(across) == 1:
            across += [x0, x0 + lb]
        if side.beam_angles is None:
            draft.welds.append(fillet("Cartela a la viga", (x0 + 0.75 * lb, -tg / 2, sign * eb),
                                      side.beam_weld, quantity=2))
        else:
            link = side.beam_angles.connection
            links[f"ángulos a la viga {role}"] = ("Ángulo de la cartela a la viga", link, 2)
            draft.add_bolts(link.element.bolt)
            draft.add_bolts(link.element.bolt, "pernos a la viga", label="Pernos a la viga")
        if isinstance(side.column, GussetWeld):
            draft.welds.append(fillet("Cartela a la columna",
                                      (ec, -tg / 2, sign * (eb + 0.6 * lc)), side.column.size,
                                      quantity=2))
            if side.column.through:
                draft.welds.append(fillet("Cartela a la cara posterior",
                                          (-ec, -tg / 2, sign * (eb + 0.4 * lc)),
                                          side.column.size, quantity=2))
        elif isinstance(side.column, GussetShear):
            link = side.column.connection
            z = sign * (eb + side.column.bottom), sign * (eb + side.column.bottom
                                                          + link.element.length)
            joined += z
            links |= _to_column(draft, link, ec, tg, sum(z) / 2, f"ángulos a la columna {role}",
                                "Ángulo de la cartela a la columna")
    bc = conn.beam_column
    if isinstance(bc, MomentConnection):
        edge = beam_start(conn)
        h = beam.d / 2
        draft.welds.append(fillet("Alas de la viga a la columna", (edge, 0, h - beam.tf), 0.0,
                                  quantity=2))
        draft.welds.append(fillet("Placa del alma a la columna",
                                  (ec, -beam.tw / 2 - bc.web.thickness, -0.35 * h), bc.web.weld))
        if "placas de conexión" in draft.present and bc.top is not None:
            draft.welds.append(fillet("Placa de conexión a la columna", (ec, 0, h - beam.tf / 2),
                                      bc.top.weld_to_column, quantity=2))
        draft.add_bolts(bc.web.bolt)
        draft.notes.append(tr("Agujeros de acceso para soldar las alas en el alma de la viga, "
                              "según el procedimiento de soldadura."))
    else:
        el: Any = bc.element
        joined += [-el.length / 2, el.length / 2]
        if getattr(el, "through", False):
            draft.welds.append(fillet("Placa a la cara posterior",
                                      (-ec, -beam.tw / 2 - el.thickness, 0.0), el.weld))
        links |= _to_column(draft, bc, ec, beam.tw, 0.0, "ángulos de la viga",
                            "Ángulo de la viga a la columna")

    def rule(p) -> str:
        middle = middle_of(p)
        role = "upper" if middle[2] > 0 else "lower"
        if p.mesh.bounds[0] > ec + 1.0 and f"ángulos a la viga {role}" in links and (
                abs(middle[2]) > eb):
            return f"ángulos a la viga {role}"
        if abs(middle[2]) < eb:
            return "ángulos de la viga"
        return f"ángulos a la columna {role}"

    _angles(draft, rule, links, plate)
    draft.dims += [Dim([(left, 0, z) for z in sorted({round(z, 1) for z in levels})], True),
                   Dim([(x, 0, -eb) for x in across])]
    _same_gussets(draft)
    if joined:
        edges = {v for v in (-eb, eb) if not min(joined) < v < max(joined)}
        draft.dims.append(Dim([(left, 0, z) for z in sorted(edges | set(joined))], True, row=1))
    draft.axes += [Line(FRONT, (-1.3 * abs(left), 0, 0), (across[-1], 0, 0)),
                   Line(FRONT, (0, 0, min(levels) - 2 * eb), (0, 0, max(levels) + 2 * eb))]
    brace_ends(draft, ends)
    if conn.on_hss and any_through(conn):
        draft.notes.append(tr("Columna HSS con ranuras en las dos caras para las placas "
                              "pasantes."))
    if conn.on_web:
        draft.notes.append(tr("La elevación no muestra el ala de la columna que queda delante."))
    if (seismic := (data.get("seismic") or {}).get("system")) and str(
            seismic).upper() in ("OCBF", "SCBF"):
        draft.notes.append(tr("Conexión sismorresistente ({s}): respetar la zona protegida y "
                              "las soldaduras de demanda crítica del diseño.",
                              s=str(seismic).upper()))
    near = -column.d / 2 + conn.w_column.tf + 1.0 if conn.on_web else 0.0

    def front(b) -> bool:
        return not (conn.on_web and b.name == "columna" and b.points[:, 1].max() < near)

    views = [View(FRONT, "ELEVACIÓN", minus(Y), show=front),
             View(SIDE, "VISTA DESDE LA VIGA", X, show=_fixed),
             View(PLAN, "PLANTA", Z, Y, show=_fixed)]
    return draft.detail(data, tr("Arriostres en la unión viga-columna"), views,
                        data.get("electrode") or "E70XX")


def _fixed(b) -> bool:
    """What shows in the views where the braces would hide the rest."""
    return not b.name.startswith(("barra ", *EXTRA))


def _to_column(draft: Draft, link, x0: float, web: float, z: float, name: str, label: str
               ) -> dict[str, tuple[str, Any, int]]:
    """The bolts and welds of a plate or angles from the column to a web or gusset, and the
    angles that it has."""
    el: Any = link.element
    draft.add_bolts(el.bolt, slot_axis=X, slotted=("placa", "placa simple"))
    if _is_angles(link):
        draft.add_bolts(el.bolt, "pernos a la columna", label="Pernos a la columna")
        return {name: (label, link, 2)}
    draft.welds.append(fillet("Placa simple a la columna",
                              (x0, -web / 2 - el.thickness, z), el.weld))
    return {}


# ------------------------------------------------------------------ chevron braces
def chevron(data: dict[str, Any], joint) -> Detail:
    from openconex.connections.bracing.chevron import placed_braces, plate_outline

    from openfemconex import chevron_scene

    draft = Draft(chevron_scene.parts(joint))
    beam, half = joint.beam, joint.beam.d / 2
    plate = data.get("plate_grade", "")
    draft.items = {
        "viga": Item("Viga", data.get("beam_grade", ""), section(beam.name), True,
                     layer="S-BEAM")}
    draft.rename(lambda p: p.name if p.name != "cartela" else
                 "cartela superior" if middle_of(p)[2] > 0 else "cartela inferior")
    ends: list[End] = []
    links: dict[str, tuple[str, Any, int]] = {}
    levels = [-half, half]
    for role, g in joint.gussets():
        sign = 1.0 if role == "upper" else -1.0
        up = sign > 0
        draft.items["cartela superior" if up else "cartela inferior"] = Item(
            "Cartela", g.right.gusset.grade)
        outline = plate_outline(joint, role)
        levels.append(sign * (half + g.gap + max(w for _, w in outline)))
        for side, brace in placed_braces(joint, role).items():
            way = 1.0 if side == "right" else -1.0

            def at(p, y: float = 0.0, way=way, sign=sign, gap=g.gap) -> np.ndarray:
                return np.array([way * p[0], y, sign * (half + gap + p[1])])

            name = brace.name or tr({
                (True, "right"): "Arriostre superior derecho",
                (True, "left"): "Arriostre superior izquierdo",
                (False, "right"): "Arriostre inferior derecho",
                (False, "left"): "Arriostre inferior izquierdo"}[up, side])
            ends.append(End(name, brace, 0.0, at, X if way > 0 else minus(X)))
        t = g.thickness
        if g.angles is None:
            draft.welds.append(fillet("Cartela a la viga", (0.6 * g.right_edge, -t / 2,
                                                            sign * half), g.weld))
        else:
            link = g.angles.connection
            links[f"ángulos a la viga {role}"] = ("Ángulo de la cartela a la viga", link, 2)
            draft.add_bolts(link.element.bolt)
            draft.add_bolts(link.element.bolt, "pernos a la viga", label="Pernos a la viga")
        xs = sorted({-g.left_edge, 0.0, g.right_edge})
        draft.dims.append(Dim([(x, 0, sign * half) for x in xs], row=0 if len(ends) < 3 else 1))
        st = g.stiffeners
        if st is not None:
            draft.items["atiezadores"] = Item("Atiezador", st.grade)
            draft.welds.append(fillet("Atiezador al alma y al ala de la viga",
                                      (g.right_edge - st.inset, -beam.tw / 2, 0.0),
                                      st.weld_size, quantity=4))
            draft.notes.append(lambda fmt, c=st.clip: tr(
                "Atiezadores con esquinas recortadas {c} junto al alma.", c=fmt.length(c)))
    _same_gussets(draft)
    _angles(draft, lambda p: "ángulos a la viga "
            + ("upper" if middle_of(p)[2] > 0 else "lower"), links, plate)
    x0 = float(bounds(draft.parts, "viga")[0][0])
    draft.dims.append(Dim([(x0, 0, z) for z in sorted(levels)], True))
    reach = -x0
    draft.axes.append(Line(FRONT, (-reach, 0, 0), (reach, 0, 0)))
    brace_ends(draft, ends)
    if (seismic := (data.get("seismic") or {}).get("system")) and str(
            seismic).upper() in ("OCBF", "SCBF"):
        draft.notes.append(tr("Conexión sismorresistente ({s}): respetar la zona protegida y "
                              "las soldaduras de demanda crítica del diseño.",
                              s=str(seismic).upper()))
    views = [View(FRONT, "ELEVACIÓN", minus(Y)),
             View(SIDE, "VISTA LATERAL", X, show=_fixed),
             View(PLAN, "PLANTA", Z, Y, show=_fixed)]
    return draft.detail(data, tr("Arriostres en chevrón"), views,
                        data.get("electrode") or "E70XX")


# ------------------------------------------------------------------ joints of a truss
_SIDES = {"left": "Barra izquierda", "middle": "Montante", "right": "Barra derecha"}
_AT_COLUMN = {"left": "Diagonal inferior", "middle": "Cordón", "right": "Diagonal superior"}


def _member_ends(base, place: Callable[[float, float, float], Any], labels: dict[str, str],
                 along: tuple[float, float, float]) -> list[End]:
    """The members of a joint; ``place(u, w, y)`` gives the points of the model and
    ``along`` the direction of the chord."""
    from openconex.connections.truss.gusset_joint import placed_members

    out = []
    for side, m in placed_members(base).items():
        way = -1.0 if side == "left" else 1.0

        def at(p, y: float = 0.0, way=way) -> np.ndarray:
            return np.asarray(place(way * p[0], p[1], y), dtype=float)

        out.append(End(m.name or tr(labels[side]), m, -m.offset, at,
                       along if way > 0 else minus(along), member="Barra"))
    return out


def gusset_joint(data: dict[str, Any], joint) -> Detail:
    """A joint of a truss with a gusset, with its chord continuous or spliced, on its seat or
    against a column."""
    from openconex.connections.truss.chord_splice import SplicedChordJoint
    from openconex.connections.truss.gusset_joint import GussetJoint

    from openfemconex import gusset_joint_scene

    # the fillets are beads in the 3D view: here they are symbols
    draft = Draft([p for p in gusset_joint_scene.parts(joint) if p.name != "soldaduras"])
    base = (joint if isinstance(joint, GussetJoint) else
            joint.base if isinstance(joint, SplicedChordJoint) else joint.joint)
    draft.items["cartela"] = Item("Cartela", base.grade)
    if hasattr(joint, "connection"):
        title, side = _on_column(draft, data, joint, base), "VISTA DESDE LA ARMADURA"
    else:
        title, side = _on_chord(draft, data, joint, base), "VISTA LATERAL"
    views = [View(FRONT, "ELEVACIÓN", minus(Y)), View(SIDE, side, X, show=_fixed),
             View(PLAN, "PLANTA", Z, Y, show=_fixed)]
    return draft.detail(data, tr(title), views, data.get("electrode") or "E70XX")


def _chord_item(draft: Draft, chord, data: dict[str, Any], quantity: int = 1) -> None:
    from openconex.connections.truss.gusset_joint import AngleChord, HSSChord

    block = data.get("chord") or {}
    label = chord.shape.name if isinstance(chord, HSSChord) else chord.label
    grade = block.get("grade") or getattr(chord, "grade", "")
    if not grade and isinstance(chord, HSSChord):
        grade = chord.shape.material.name
    draft.items["cordón"] = Item(
        "Cordón", grade, section(label or block.get("section", "")), True,
        quantity=quantity * (2 if isinstance(chord, AngleChord) else 1), layer="S-BEAM")


def _on_chord(draft: Draft, data: dict[str, Any], joint, base) -> str:
    from openconex.connections.truss.chord_splice import SplicedChordJoint
    from openconex.connections.truss.gusset_joint import AngleChord, GussetJoint, HSSChord

    from openfemconex.gusset_joint_project import plate_outline

    spliced = isinstance(joint, SplicedChordJoint)
    chord = base.chord
    node, t = chord.e, base.thickness
    turned = getattr(joint, "gusset_side", False)  # the members hang from a top chord
    k = -1.0 if turned else 1.0

    def place(u: float, w: float, y: float = 0.0) -> np.ndarray:
        return np.array([u, k * y, k * (node + w)])

    _chord_item(draft, chord, data, 1)
    if spliced:
        a, b = joint.chord_left.chord, joint.chord_right.chord
        if (a.label, a.grade) == (b.label, b.grade):
            draft.items["cordón"].quantity *= 2
        else:
            draft.items["cordón izquierdo"] = dataclasses.replace(
                draft.items["cordón"], label="Cordón, tramo izquierdo", section=section(a.label))
            draft.items["cordón derecho"] = dataclasses.replace(
                draft.items["cordón"], label="Cordón, tramo derecho", grade=b.grade,
                section=section(b.label))
            draft.rename(lambda p: p.name if p.name != "cordón" else "cordón izquierdo"
                         if middle_of(p)[0] < joint.cut else "cordón derecho")
    um = base.middle_edge
    if spliced:
        _splice(draft, joint, node)
    elif isinstance(chord, HSSChord):
        draft.welds.append(fillet("Cartela al cordón", place(um + 0.3 * base.length, 0.0, -t / 2),
                                  chord.weld, quantity=2 if chord.through else 1))
        if chord.through:
            draft.notes.append(tr("La cartela pasa por una ranura del cordón y se suelda a sus "
                                  "dos caras."))
    elif isinstance(chord, AngleChord):
        if chord.bolts is None:
            _chord_fillets(draft, chord, base, place, um)
        else:
            draft.add_bolts(chord.bolts.bolt, "pernos del cordón", label="Pernos del cordón")
    else:
        full = chord.throat <= 0
        draft.welds.append(Weld("Cartela al alma del cordón", tuple(place(
            um + 0.3 * base.length, 0.0, -t / 2)), chord.throat, kind="bevel", sides="arrow",
            effective=not full, tail="CJP" if full else tr("PJP, SUMA DE LOS DOS LADOS")))
    # the ends of the gusset and its height, from the axis of the chord
    outline = np.array(plate_outline(base) if isinstance(base, GussetJoint) and not spliced
                       else base.outline)
    lo, hi = bounds(draft.parts, "cartela")
    draft.dims += [Dim([(x, 0, lo[2]) for x in sorted({float(lo[0]), 0.0, float(hi[0])})]),
                   Dim([(lo[0], 0, z) for z in sorted({float(lo[2]), 0.0, float(hi[2])})], True)]
    assert len(outline)
    x0 = min(p.mesh.bounds[0] for p in draft.parts)
    x1 = max(p.mesh.bounds[1] for p in draft.parts)
    if not spliced or not (joint.chord_left.slope or joint.chord_right.slope):
        draft.axes.append(Line(FRONT, (x0, 0, 0), (x1, 0, 0)))
    brace_ends(draft, _member_ends(base, place, _SIDES, X))
    draft.notes.append(tr("Las cotas de la elevación salen del nudo: el cruce de los ejes de "
                          "las barras con el eje del cordón."))
    if spliced:
        return "Nudo de armadura con el cordón empalmado"
    if hasattr(joint, "support"):
        _seat(draft, data, joint, node, k)
        return "Apoyo de armadura"
    return "Nudo de armadura con cartela"


def _chord_fillets(draft: Draft, chord, base, place, um: float) -> None:
    t = base.thickness / 2
    toe = chord.toe_length or base.length
    draft.welds.append(fillet("Puntas del cordón a la cartela", place(um + 0.3 * toe, 0.0, -t),
                              chord.weld, length=chord.toe_length, quantity=1))
    if chord.heel_length > 0:
        draft.welds.append(fillet("Talones del cordón a la cartela",
                                  place(um + 0.3 * chord.heel_length, -chord.leg, -t),
                                  chord.weld, length=chord.heel_length))


def _splice(draft: Draft, joint, node: float) -> None:
    """The two pieces of a chord and the plate that joins their flanges."""
    from openconex.connections.truss.chord_splice import _axes
    from openconex.connections.truss.gusset_joint import AngleChord

    t = joint.base.thickness / 2
    before = len(draft.welds)
    for side, p in joint.pieces.items():
        ax, c = _axes(joint, side), p.chord
        d = np.array([ax.d[0], ax.d[1]])
        up = np.array([-d[1], d[0]]) if d[0] > 0 else np.array([d[1], -d[0]])

        def at(s: float, w: float, y: float = 0.0, d=d, up=up, ax=ax) -> np.ndarray:
            """At ``s`` along the piece from the cut and ``w`` over its heels."""
            u = np.array(ax.o) + s * d + w * up
            return np.array([u[0], y, node + u[1]])

        length = p.reach - p.setback
        if isinstance(c, AngleChord) and c.bolts is None:
            toe = c.toe_length or length
            draft.welds.append(fillet("Puntas del cordón a la cartela",
                                      at(p.setback + 0.6 * toe, c.leg, -t), c.weld,
                                      length=toe))
            if c.heel_length > 0:
                draft.welds.append(fillet("Talones del cordón a la cartela",
                                          at(p.setback + 0.6 * c.heel_length, 0.0, -t), c.weld,
                                          length=c.heel_length))
        elif isinstance(c, AngleChord):
            draft.add_bolts(c.bolts.bolt, "pernos del cordón", label="Pernos del cordón")
            b = c.bolts
            draft.slants.append(Slant(
                [tuple(at(p.setback + b.end + i * b.pitch, c.heel + n * b.gage))
                 for i in range(b.rows) for n in range(b.lines)], tuple(at(1, 0) - at(0, 0))))
        else:
            full = c.throat <= 0
            draft.welds.append(Weld(
                "Cartela al alma del cordón", tuple(at(p.setback + 0.6 * length, c.d, -t)),
                c.throat, kind="bevel", sides="arrow", effective=not full,
                tail="CJP" if full else tr("PJP, SUMA DE LOS DOS LADOS")))
        if joint.plate is None:
            continue
        s, fill = getattr(joint.plate, side), joint.filler[0 if side == "left" else 1]
        if s.bolts is not None:
            draft.add_bolts(s.bolts.bolt, "pernos de la placa", label="Pernos de la placa",
                            axis=tuple(np.round(at(0, 1) - at(0, 0), 6)))
        else:
            draft.welds.append(fillet("Placa de las alas al cordón",
                                      at(p.setback + 0.6 * s.length, -fill,
                                         -joint.plate.width / 2), s.weld, sides="arrow",
                                      length=s.length, quantity=2))
    for w in draft.welds[before:]:  # those of the right piece also stand for the left one
        same = [v for v in draft.welds[before:] if v is not w and dataclasses.replace(
            v, point=w.point) == w]
        if same and w.point[0] < same[0].point[0]:
            draft.welds.remove(w)
            same[0].quantity *= 2
    if joint.plate is not None:
        draft.items["placa de las alas"] = Item("Placa de las alas", joint.plate.grade)
        draft.items["relleno"] = Item("Placa de relleno", joint.plate.grade)
        if joint.kink:
            draft.items["placa de las alas"].bent = True
            draft.notes.append(tr("Placa de las alas doblada en el quiebre del cordón: el dibujo "
                                  "muestra cada tramo por separado; radio de doblez según el "
                                  "taller."))
        else:
            _one_plate(draft, "placa de las alas")
    a, b = joint.chord_left, joint.chord_right
    if a.slope or b.slope:
        draft.notes.append(tr("Cordón en quiebre: {a}° el tramo izquierdo y {b}° el derecho "
                              "(negativo si baja al alejarse del nudo).",
                              a=f"{a.slope:g}", b=f"{b.slope:g}"))
    draft.notes.append(lambda fmt: tr("Separación entre los dos tramos del cordón: {g}.",
                                      g=fmt.length(a.setback + b.setback)))


def _one_plate(draft: Draft, name: str) -> None:
    """The two halves of a straight plate as one piece."""
    import pyvista as pv

    mine = [p for p in draft.parts if p.name == name]
    if len(mine) < 2:
        return
    lo, hi = bounds(mine, name)
    whole = dataclasses.replace(mine[0], mesh=pv.Box(bounds=np.ravel(np.column_stack(
        [lo, hi]))))
    draft.parts = [p for p in draft.parts if p.name != name] + [whole]


def _seat(draft: Draft, data: dict[str, Any], seat, node: float, k: float) -> None:
    """What is under the chord: its plate, stiffeners, bolts and the support."""
    from openconex.connections.truss.gusset_joint import HSSChord
    from openconex.connections.truss.seat import SeatBeam, SeatColumn

    from openfemconex.truss_end_scene import _half_width

    block = data.get("seat") or {}
    up = -1.0 if seat.gusset_side else 1.0
    level = node + seat.level
    a, b = seat.offset - seat.length / 2, seat.offset + seat.length / 2
    sup = seat.support
    if seat.plate is not None:
        draft.items["placa de apoyo"] = Item("Placa de apoyo", seat.plate.grade)
        draft.welds.append(fillet("Placa de apoyo al cordón",
                                  (a + 0.3 * seat.length, -_half_width(seat),
                                   k * (level + up * seat.plate_t)), seat.plate.weld,
                                  sides="arrow", length=seat.length, quantity=2))
    if seat.stiffeners is not None:
        s = seat.stiffeners
        draft.items["rigidizadores"] = Item("Rigidizador", s.grade)
        draft.welds.append(fillet("Rigidizador a la cartela",
                                  (seat.offset + s.thickness / 2, -seat.joint.thickness / 2,
                                   k * (node + 0.5 * s.length)), s.weld, quantity=2))
    face = level - up * (sup.cap.thickness if isinstance(sup, SeatColumn) else 0.0)
    if isinstance(sup, SeatColumn):
        shape = sup.column.shape
        draft.items["columna"] = Item("Columna", block.get("grade") or shape.material.name
                                      if not hasattr(shape, "grade") else
                                      block.get("grade") or shape.grade,
                                      section(block.get("section") or shape.name), True,
                                      layer="S-COLS")
        draft.items["placa superior"] = Item("Placa superior de la columna",
                                             block.get("cap_grade", ""))
        draft.welds.append(fillet("Columna a su placa superior",
                                  (seat.offset + sup.column.length / 2, 0.0, k * face),
                                  sup.weld.size if sup.weld.kind == "fillet" else 0.0,
                                  sides="arrow", around=True))
    elif isinstance(sup, SeatBeam):
        draft.items["viga de apoyo"] = Item("Viga de apoyo", block.get("grade") or getattr(
            sup.beam, "grade", ""), section(sup.beam.name), True, layer="S-BEAM")
    else:
        fc = block.get("fc")
        lo, hi = bounds(draft.parts, "concreto")
        draft.items["concreto"] = Item(
            "Concreto", member=True, layer="S-FNDN", clear=True, along=Z,
            note=(tr("CONCRETO f'c = {fc}", fc=fc),
                  (hi[0] - 0.1 * (hi[0] - lo[0]), 0.0, 0.6 * lo[2] + 0.4 * hi[2])))
        if sup.grout:
            draft.notes.append(tr("Mortero de nivelación entre la placa y el concreto; espesor "
                                  "por definir."))
            draft.pending.append(tr("espesor del mortero de nivelación"))
    if seat.bolts is not None:
        concrete = not isinstance(sup, SeatColumn | SeatBeam)
        more: dict[str, Any] = {"label": "Anclas" if concrete else "Pernos del asiento"}
        draft.add_bolts(seat.bolts.bolt, "pernos del asiento", **more)
        spec = draft.bolts[-1]
        if concrete:
            hef = sup.hef
            spec.row = lambda fmt: tr("embebido {h}", h=fmt.length(hef))
            draft.pending.append(tr("proyección y longitud de rosca de las anclas"))
        if seat.slide is not None:
            spec.slot, spec.slot_axis = seat.slide.slot, X
            spec.slotted = ("placa de apoyo",) if seat.plate is not None else ("cordón",)
            draft.notes.append(lambda fmt, s=seat.slide: tr(
                "Apoyo deslizante: agujeros alargados de {s} a lo largo del cordón, para un "
                "movimiento de {m} a cada lado. Pernos sin apretar.", s=fmt.length(s.slot),
                m=fmt.length(s.movement)))
        g = seat.bolts
        first = seat.offset - g.run / 2
        draft.dims.append(Dim([(0.0, 0, k * level), *(
            (first + i * g.spacing, 0, k * level) for i in range(g.rows))], row=1))
    draft.dims.append(Dim([(x, 0, k * level) for x in sorted({-seat.end, a, 0.0, b})],
                          row=2))
    if isinstance(seat.joint.chord, HSSChord) and seat.through_plate:
        draft.notes.append(tr("Los pernos del asiento van por fuera del cordón."))


def _on_column(draft: Draft, data: dict[str, Any], joint, base) -> str:
    from openconex.connections.bracing.corner import GussetWeld
    from openconex.connections.truss.column_gusset import GussetEndPlate

    block = data.get("column") or {}
    col, side, t = joint.column, joint.connection, base.thickness
    draft.items["columna"] = Item("Columna", block.get("grade") or getattr(col, "grade", ""),
                                  section(col.name), True, layer="S-COLS")
    plate = block.get("plate_grade", "")
    draft.items["placa simple"] = Item("Placa simple", plate)
    draft.items["placa de extremo"] = Item("Placa de extremo", getattr(side, "grade", plate))
    # the thinnest face at x = 0 is that of the flange or of the web
    left = float(bounds(draft.parts, "columna")[0][0])
    low, high = -joint.bottom_edge, joint.top_edge
    spots = [low, 0.0, high]
    if isinstance(side, GussetWeld):
        draft.welds.append(fillet("Cartela a la columna", (0.0, -t / 2, low + 0.3 * (high - low)),
                                  side.size))
    elif isinstance(side, GussetEndPlate):
        draft.welds.append(fillet("Cartela a la placa de extremo",
                                  (side.thickness, -t / 2, low + 0.3 * (high - low)), side.weld))
        draft.add_bolts(side.bolt, "pernos a la columna", label="Pernos a la columna")
        middle = (low + high) / 2
        draft.dims.append(Dim([(left, 0, middle + z) for z in (
            -side.length / 2, side.length / 2)] + [(left, 0, 0.0)], True, row=1))
    else:
        link = side.connection
        el: Any = link.element
        draft.add_bolts(el.bolt, "pernos de la cartela", label="Pernos de la cartela",
                        slot_axis=X, slotted=("placa simple",))
        z0 = low + side.bottom
        draft.dims.append(Dim([(left, 0, z) for z in (z0, 0.0, z0 + el.length)], True, row=1))
        if _is_angles(link):
            draft.add_bolts(el.bolt, "pernos a la columna", label="Pernos a la columna")
            _angles(draft, lambda p: "ángulos a la columna", {
                "ángulos a la columna": ("Ángulo de la cartela a la columna", link, 2)}, plate)
        else:
            draft.welds.append(fillet("Placa simple a la columna",
                                      (0.0, t / 2 + el.thickness, z0 + 0.3 * el.length), el.weld))
    lo, hi = bounds(draft.parts, "cartela")
    draft.dims += [Dim([(left, 0, z) for z in spots], True),
                   Dim([(x, 0, lo[2]) for x in sorted({0.0, float(lo[0]), float(hi[0])})])]
    draft.axes.append(Line(FRONT, (left / 2 if not joint.on_web else -col.tw / 2, 0, -2 * col.d),
                           (left / 2 if not joint.on_web else -col.tw / 2, 0, 2 * col.d)))

    def place(u: float, w: float, y: float = 0.0) -> np.ndarray:
        return np.array([joint.setback + w, y, u])

    brace_ends(draft, _member_ends(base, place, _AT_COLUMN, Z))
    return "Apoyo de armadura en columna con cartela"
