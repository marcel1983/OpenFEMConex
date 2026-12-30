# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Drawings of the welded HSS joints, of the beams over a column and of the connections to
concrete with through-bolts or an embedded plate. Units: mm."""

from __future__ import annotations

import dataclasses
import math
from typing import Any

import numpy as np

from openfemconex.drawing.common import (
    Draft,
    X,
    Y,
    Z,
    bounds,
    fillet,
    middle_of,
    minus,
    section,
)
from openfemconex.drawing.detail import (
    FRONT,
    PLAN,
    SIDE,
    Angle,
    Bolts,
    Detail,
    Dim,
    Item,
    Line,
    View,
    Weld,
)
from openfemconex.i18n import tr

__all__ = ["beam_on_column", "embedded_plate", "hss_joint", "hss_moment", "through_bolt"]

BARS = "S-FNDN-RBAR"


# ------------------------------------------------------------------ beam to an HSS column
def hss_moment(data: dict[str, Any], mc) -> Detail:
    from openconex.connections.moment.hss_column import FLANGES_ON_THE_FACE, HSSDetail

    from openfemconex import hss_moment_project as project
    from openfemconex.hss_moment_scene import parts
    from openfemconex.units import display_units

    at = project.layout(data, display_units("SI"))
    draft = Draft([p for p in parts(mc, at) if p.name != "soldaduras"])
    beam, h, w = mc.beam, mc.beam.d / 2, mc.web
    sides = 2 if mc.two_sided else 1
    plates = data.get("plates") or {}
    steel = plates.get("grade") or ""
    draft.items = {
        "columna": Item("Columna", mc.column.grade, section(mc.column.name), True,
                        layer="S-COLS"),
        "viga": Item("Viga", data.get("beam_grade", ""), section(beam.name), True,
                     quantity=sides, layer="S-BEAM"),
        "diafragmas": Item("Diafragma externo", steel),
        "placas pasantes": Item("Placa pasante", steel),
        "WT": Item("WT", (data.get("tee") or {}).get("grade", ""),
                   section((data.get("tee") or {}).get("shape", "")), True,
                   quantity=2 * sides, layer="S-BEAM"),
        "placa del alma": Item("Placa del alma", (data.get("web_plate") or {}).get("grade", ""))}
    x_end = float(bounds(draft.parts, "viga")[1][0])
    draft.dims.append(Dim([(x_end, 0, -h), (x_end, 0, h)], True))
    if at.gap > 0:
        draft.dims.append(Dim([(0, 0, -h), (at.gap, 0, -h)]))
    if mc.detail in FLANGES_ON_THE_FACE:
        draft.welds.append(fillet("Alas de la viga a la columna", (0, 0, h - beam.tf),
                                  mc.flange_weld, quantity=2 * sides))
        if mc.detail is HSSDetail.INTERNAL_DIAPHRAGM:
            draft.items["diafragmas"] = Item("Diafragma interno", steel)
            for p, sign in zip(mc.plates, (1.0, -1.0), strict=True):
                draft.welds.append(fillet(
                    "Diafragma interno a la columna", (-mc.H / 2, 0, sign * (h - beam.tf / 2)),
                    p.weld_to_column, sides="arrow" if mc.diaphragm_weld_sides == 1 else "both",
                    tail=tr("POR DENTRO, LAS CUATRO PAREDES")))
    elif mc.tee is not None:
        draft.welds.append(Weld("WT a las esquinas de la columna",
                                (0, mc.B / 2, h + mc.tee.tw / 2), 0.0, PLAN, "bevel", "both",
                                tail=tr("RANURA ACAMPANADA"), quantity=2 * sides))
    else:
        around = mc.detail is HSSDetail.EXTERNAL_DIAPHRAGM
        name = "Diafragma a la columna" if around else "Placa pasante a la columna"
        both = "arrow" if around and mc.diaphragm_weld_sides == 1 else "both"
        for p, sign in zip(mc.plates, (1.0, -1.0), strict=True):
            butt = mc.joint.value == "butt"
            z = sign * (h - beam.tf / 2 if butt else h + p.thickness / 2)
            draft.welds.append(fillet(name, (0, 0, z), p.weld_to_column, sides=both,
                                      tail=tr("TODO EL CONTORNO")))
            if p.weld_length > 0:
                draft.welds.append(fillet(
                    "Placa de ala a la viga",
                    (at.gap + 0.6 * p.weld_length, min(p.width, beam.bf) / 2, sign * h),
                    p.weld_to_beam, sides="arrow", length=p.weld_length, quantity=2 * sides,
                    tail=tr("Y EN EL EXTREMO") if p.transverse_weld else ""))
            elif butt:
                draft.welds.append(fillet("Diafragma al ala de la viga", (at.gap, 0, z), 0.0,
                                          quantity=sides))
        if around:
            y = mc.B / 2
            draft.dims.append(Dim([(-mc.H / 2, v, 0) for v in
                                   (-y - mc.strip, -y, y, y + mc.strip)], True, PLAN))
    if mc.bolt is not None and mc.rows:
        draft.add_bolts(mc.bolt, slot_axis=X, label="Pernos de las alas", axis=Z)
        xs = [at.gap + mc.beam_lev + i * mc.spacing for i in range(mc.rows)]
        y0 = -max(beam.bf, mc.tee.length if mc.tee else max(p.width for p in mc.plates)) / 2
        draft.dims.append(Dim([(0, y0, 0), *((x, y0, 0) for x in xs)], view=PLAN))
        draft.dims.append(Dim([(xs[-1], y, 0) for y in (-mc.gage / 2, mc.gage / 2)], True, PLAN))
    if w is not None:
        draft.welds.append(fillet("Placa del alma a la columna", (0, beam.tw / 2, -0.35 * h),
                                  w.weld, quantity=sides))
        draft.add_bolts(w.bolt, slot_axis=X, label="Pernos del alma", axis=Y)
        draft.dims.append(Dim([(0, 0, -w.length / 2), (at.web_bolts, 0, -w.length / 2)], row=1))
    title = {"external_diaphragm": "Conexión a momento con diafragma externo a columna HSS",
             "welded_directly": "Conexión a momento con alas soldadas a columna HSS",
             "through_plate": "Conexión a momento con placas pasantes en columna HSS",
             "wt": "Conexión a momento con WT a columna HSS",
             "internal_diaphragm": "Conexión a momento con diafragma interno en columna HSS"
             }[mc.detail.value]
    views = [View(FRONT, "ELEVACIÓN", minus(Y)), View(SIDE, "VISTA DESDE LA VIGA", X),
             View(PLAN, "PLANTA", Z, Y)]
    return draft.detail(data, title, views, data.get("electrode") or "E70XX")


# ------------------------------------------------------------------ welded HSS joints
def hss_joint(data: dict[str, Any], joint) -> Detail:
    from openfemconex.hss_joint_scene import branch_length, foot, parts

    # the fillets are beads in the 3D view: here they are symbols
    draft = Draft([p for p in parts(joint) if p.name != "soldaduras"])
    n = len(joint.branches)
    names = {"K": ["Diagonal izquierda", "Diagonal derecha"],
             "X": ["Barra superior", "Barra inferior"]}.get(joint.kind, ["Barra"])
    # the pieces of the 3D view are in the order of the branches
    order = iter(range(n))
    draft.rename(lambda p: f"barra {next(order)}" if p.name == "diagonales" else p.name)
    draft.items["cordón"] = Item(
        "Cordón", (data.get("chord") or {}).get("grade") or joint.chord.grade,
        section(joint.chord.name), True, layer="S-BEAM")
    e, half = joint.eccentricity, joint.H / 2
    lo, hi = bounds(draft.parts, "cordón")
    draft.axes.append(Line(FRONT, (float(lo[0]), 0, 0), (float(hi[0]), 0, 0)))
    toes = []
    for i, b in enumerate(joint.branches):
        draft.items[f"barra {i}"] = Item(names[i], b.shape.grade, section(b.shape.name), True,
                                         layer="S-BRAC")
        way = (joint.leans[i] * math.cos(b.theta), 0.0, joint.face(i) * b.sin)
        far = 1.1 * branch_length(joint, i)
        start = (0.0, 0.0, -e)
        draft.axes.append(Line(FRONT, start, (far * way[0], 0.0, far * way[2] - e)))
        if b.angle < 89.9:
            draft.angles.append(Angle(start, X if joint.leans[i] > 0 else minus(X), way))
        line = np.array(foot(joint, i))
        toes.append((float(line[:, 0].min()), float(line[:, 0].max())))
        # the symbol points at the toe that is away from the other branch
        tip = line[np.argmax(joint.leans[i] * line[:, 0])]
        w = b.weld
        if w.method == "cjp":
            draft.welds.append(fillet(f"{names[i]} al cordón", tip, 0.0, around=True))
        elif w.throat is not None:
            draft.welds.append(Weld(f"{names[i]} al cordón", tuple(float(v) for v in tip),
                                    w.throat, kind="bevel", sides="arrow", around=True,
                                    effective=True))
        else:
            draft.welds.append(fillet(f"{names[i]} al cordón", tip, w.size, sides="arrow",
                                      around=True))
    bottom = float(lo[2])
    if joint.kind == "K":
        draft.dims.append(Dim([(x, 0, bottom) for x in sorted({*toes[0], *toes[1]})]))
        draft.dims.append(Dim([(x, 0, bottom) for x in (toes[0][0], 0.0, toes[1][1])],
                              row=1 if joint.overlapped else 2))
        if joint.overlapped:
            draft.notes.append(lambda fmt: tr(
                "Barras con traslape de {o} %: la {b} va sobre la otra. Completar la soldadura "
                "de la barra que queda debajo antes de colocarla.", o=f"{joint.overlap:.0f}",
                b=tr(names[joint.overlapping]).lower()))
        else:
            draft.notes.append(lambda fmt: tr("Separación entre las barras en la cara del "
                                              "cordón: {g}.", g=fmt.length(joint.gap)))
        if abs(e) > 0.5:
            draft.dims.append(Dim([(float(lo[0]), 0, 0.0), (float(lo[0]), 0, -e)], True))
            draft.notes.append(lambda fmt: tr(
                "Los ejes de las barras se cruzan a {e} del eje del cordón.",
                e=fmt.length(abs(e))))
    else:
        for i, (a, b) in enumerate(toes):
            draft.dims.append(Dim([(x, 0, bottom) for x in sorted({a, 0.0, b})], row=i))
    draft.dims.append(Dim([(float(lo[0]), 0, -half), (float(lo[0]), 0, half)], True,
                          row=1 if abs(e) > 0.5 else 0))
    if joint.end_distance is not None:
        edge = max(b for _, b in toes)
        draft.dims.append(Dim([(edge, 0, bottom), (float(hi[0]), 0, bottom)], row=1))
    draft.notes.append(tr("Extremos de las barras cortados a la forma del cordón."))
    views = [View(FRONT, "ELEVACIÓN", minus(Y)), View(SIDE, "VISTA DESDE EL EXTREMO", X),
             View(PLAN, "PLANTA", Z, Y)]
    return draft.detail(data, tr("Nudo de armadura HSS"), views,
                        data.get("electrode") or "E70XX")


# ------------------------------------------------------------------ beam over a column
def beam_on_column(data: dict[str, Any], conn) -> Detail:
    from openfemconex import bc_scene

    # the brace of the bottom flange is only a symbol in the 3D view
    draft = Draft([p for p in bc_scene.parts(conn) if p.name != "riostra del ala inferior"])
    s, column, tp = conn.beam.shape, conn.column, conn.tp
    d, e, profile = s.d, conn.eccentricity, conn.beam.profile
    turn = np.eye(3)
    if conn.slope:
        a = math.radians(conn.slope)
        turn = np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0],
                         [math.sin(a), 0, math.cos(a)]])

    def at(x: float, y: float, z: float) -> tuple[float, float, float]:
        return tuple(float(v) for v in turn @ np.array([x, y, z]))  # type: ignore

    plate = data.get("plate_grade") or "ASTM A572 Gr. 50"
    draft.items = {
        "viga": Item("Viga", s.grade, section(s.name), True, layer="S-BEAM"),
        "columna": Item("Columna", column.shape.grade, section(column.shape.name), True,
                        layer="S-COLS"),
        "placa superior": Item("Placa superior de la columna", plate),
        "atiezadores": Item("Atiezador del alma", plate),
        "atiezadores del quiebre": Item("Atiezador en el quiebre", s.grade)}
    if profile is not None:
        _profile(draft, conn, at)
    draft.welds.append(fillet(
        "Columna a la placa superior" if conn.plate is not None else "Columna a la viga",
        at(conn.footprint.length / 2, e, -tp),
        conn.weld.size if conn.weld.kind == "fillet" else 0.0, sides="arrow", around=True))
    p = conn.plate
    if p is not None:
        w, half = p.width / 2, p.length / 2
        grid = conn.bolts
        if grid is not None:
            draft.add_bolts(grid.bolt, joint="deslizamiento crítico" if grid.slip_critical
                            else "", axis=at(0, 0, 1) if conn.slope else None)
            xs, ys = ([-v / 2, v / 2] for v in (grid.spacing, grid.gage))
            draft.dims += [
                Dim([at(x, -w, 0) for x in sorted({-half, *xs, half})], view=PLAN),
                Dim([at(-half, y, 0) for y in sorted({-w, *ys, w})], True, PLAN)]
        else:
            # along the edges of the narrower of the two
            draft.welds.append(fillet(
                "Placa superior al ala de la viga", at(-0.6 * half, -min(w, s.bf / 2), 0),
                conn.plate_weld, sides="arrow", length=p.length, quantity=2))
            draft.dims += [Dim([at(-half, -w, 0), at(half, -w, 0)], view=PLAN),
                           Dim([at(-half, -w, 0), at(-half, w, 0)], True, PLAN)]
    st = conn.stiffeners
    if st is not None:
        xs = bc_scene.stiffener_xs(conn)
        side = xs[-1] + st.thickness / 2
        draft.welds.append(fillet("Atiezador al alma de la viga", at(side, -s.tw / 2, 0.45 * d),
                                  st.weld_size, zero="", quantity=2 * st.pairs))
        if conn.stiffener_flange_weld > 0:
            draft.welds.append(fillet("Atiezador al ala inferior",
                                      at(side, -s.tw / 2 - st.width / 2, s.tf),
                                      conn.stiffener_flange_weld, quantity=2 * st.pairs))
        else:
            draft.notes.append(tr("Atiezadores ajustados al ala inferior para trabajar por "
                                  "contacto."))
        if len(xs) > 1:
            draft.dims.append(Dim([at(x, 0, 0) for x in xs], view=PLAN, row=1))
    clips = {v.clip for v in (st, profile and profile.stiffeners) if v and v.clip > 0}
    for c in sorted(clips):
        draft.notes.append(lambda fmt, c=c: tr("Atiezadores con esquinas recortadas {c} junto "
                                               "al alma.", c=fmt.length(c)))
    x0, x1 = bc_scene.beam_ends(conn)
    if conn.slope:
        # above the beam, where there is nothing else
        start = at(0.6 * d, 0, d)
        draft.angles.append(Angle(start, minus(X), minus(tuple(turn @ np.array(X))), radius=35))
        draft.notes.append(tr("Viga con pendiente de {a}°; la columna queda vertical y se corta "
                              "a la pendiente de la viga. La planta mira en ángulo recto a la "
                              "viga.", a=f"{conn.slope:g}"))
    else:
        draft.dims.append(Dim([(x0, 0, z) for z in ([-tp, 0.0] if tp else [0.0])]
                              + [(x0, 0, _top(conn, x0))], True))
        if d - _top(conn, x0) > 1.0:
            draft.dims.append(Dim([(0, 0, 0), (0, 0, d)], True, row=1))
    if conn.beam.end_distance is not None:
        draft.dims.append(Dim([at(0, 0, 0), at(x1, 0, 0)]))
    if e:
        draft.dims.append(Dim([(0, 0, -tp), (0, e, -tp)], False, SIDE))
    if conn.brace is not None:
        draft.notes.append(tr("Riostra del ala inferior de la viga sobre la columna: no está en "
                              "el dibujo; debe tener la resistencia y la rigidez del diseño."))
    if conn.milled:
        draft.notes.append(tr("Extremo de la columna cepillado para trabajar por contacto."))
    down = -tp - bc_scene.COLUMN_LENGTH * d
    draft.axes.append(Line(FRONT, (0, 0, down), (0, 0, 1.15 * d)))
    normal = tuple(float(v) for v in turn @ np.array(Z))
    whole = profile is not None and profile.haunch is not None

    def plan(b) -> bool:  # what the top flange, or the beam over its haunch, hides
        return b.name != "viga" or not (whole or float((b.points @ normal).min()) > d / 2)

    views = [View(FRONT, "ELEVACIÓN", minus(Y)), View(SIDE, "VISTA LATERAL", X),
             View(PLAN, "PLANTA BAJO LA VIGA" if whole else "PLANTA BAJO EL ALA SUPERIOR",
                  normal, Y, show=plan)]
    return draft.detail(data, tr("Viga continua sobre columna"), views,
                        (data.get("weld") or {}).get("electrode") or "E70XX")


def _top(conn, x: float) -> float:
    """Height of the top of the beam at ``x``."""
    from openfemconex.bc_varying import varying_of

    v = varying_of(conn)
    return conn.beam.shape.d - (float(v.rises(x)[1]) if v is not None else 0.0)


def _profile(draft: Draft, conn, at) -> None:
    """What is particular of a tapered beam or of one with a haunch."""
    from openfemconex.bc_varying import varying_of

    s, p, v = conn.beam.shape, conn.beam.profile, varying_of(conn)
    assert v is not None
    st, half = p.stiffeners, p.flat / 2
    if st is not None:
        def rule(q) -> str:
            x = float((np.array(q.mesh.bounds)[0] + np.array(q.mesh.bounds)[1]) / 2)
            if q.name == "atiezadores" and min(abs(x - half), abs(x + half)) < 1.0 + abs(
                    s.d * math.sin(math.radians(conn.slope))):
                return "atiezadores del quiebre"
            return q.name

        draft.rename(rule)
        draft.welds.append(fillet("Atiezador del quiebre al alma",
                                  at(half + st.thickness / 2, -s.tw / 2, 0.3 * s.d),
                                  st.weld_size, zero="", quantity=4))
    reach = 1.35 * half
    haunch = p.haunch
    if haunch is None:
        draft.items["viga"] = dataclasses.replace(draft.items["viga"], label="Viga armada",
                                                  section=tr("VIGA ARMADA"))
        draft.notes.append(lambda fmt: tr(
            "Viga de altura variable de placas: {d} de altura sobre la columna, alas de {b} x "
            "{tf} y alma de {tw}. El ala inferior sube {l}° a la izquierda y {r}° a la derecha."
            "{top}", d=fmt.length(s.d), b=fmt.length(s.bf),
            tf=fmt.length(s.tf), tw=fmt.length(s.tw), l=f"{p.left:g}", r=f"{p.right:g}",
            top=tr(" La superior baja {l}° y {r}°.", l=f"{p.top_left:g}", r=f"{p.top_right:g}")
            if p.top_left or p.top_right else ""))
    else:
        beam = haunch.beam
        draft.items["viga"] = dataclasses.replace(draft.items["viga"], grade=beam.grade,
                                                  section=section(beam.name))
        draft.items["cartela de la viga"] = Item(
            "Cartela de la viga", s.grade, tr("CARTELA DE LA VIGA"), True, layer="S-METL")
        base = v.base
        draft.rename(lambda q: "cartela de la viga" if q.name == "viga" and (
            turned_middle(q, at) < base) else q.name)
        draft.notes.append(lambda fmt: tr(
            "Cartela de la viga: {h} de altura, ala de {b} x {tf} y alma de {tw}. Termina a {l} "
            "del eje de la columna a la izquierda y a {r} a la derecha.", h=fmt.length(base),
            b=fmt.length(s.bf), tf=fmt.length(s.tf), tw=fmt.length(s.tw),
            l=fmt.length(haunch.left), r=fmt.length(haunch.right)))
        reach = 1.2 * half
        draft.dims.append(Dim([at(-haunch.left, 0, base), at(0, 0, base),
                               at(haunch.right, 0, base)], row=1))
        if p.web_weld > 0:
            draft.welds.append(fillet("Alma de la cartela a la viga",
                                      at(-1.5 * half, -s.tw / 2, base), p.web_weld,
                                      quantity=1))
    if p.web_weld > 0:
        low = float(v.rises(reach)[0]) + s.tf
        draft.welds.append(fillet("Alma de la cartela a su ala" if haunch else
                                  "Alma a las alas de la viga", at(reach, -s.tw / 2, low),
                                  p.web_weld, quantity=1 if haunch else 2))
    draft.dims.append(Dim([at(-half, 0, 0), at(0, 0, 0), at(half, 0, 0)]))


def turned_middle(piece, at) -> float:
    """Height of the middle of a piece in the axes of the beam."""
    return float(middle_of(piece) @ np.array(at(0, 0, 1)))


# ------------------------------------------------------------------ through-bolts
def through_bolt(data: dict[str, Any], conn) -> Detail:
    from openfemconex import tb_scene
    from openfemconex.through_bolt import ShearTransfer, bolt_rows

    draft = Draft([p for p in tb_scene.parts(conn) if p.name not in ("grout", "refuerzo")])
    beam, ep, m = conn.beam, conn.end_plate, conn.member
    h, tp, block = m.thickness, ep.thickness, data.get("end_plate") or {}
    back = data.get("back_plate") or {}
    draft.items = {
        "viga": Item("Viga", beam.grade, section(beam.name), True, layer="S-BEAM"),
        "placa de extremo": Item("Placa de extremo", block.get("grade", ""))}
    lo, hi = bounds(draft.parts, "concreto")
    column = m.kind.value == "column"
    what = "COLUMNA DE CONCRETO, f'c = {fc}" if column else "MURO DE CONCRETO, f'c = {fc}"
    draft.items["concreto"] = Item(
        "Concreto", member=True, layer="S-FNDN", clear=True, along=Z,
        note=(tr(what, fc=(data.get("member") or {}).get("fc")), (-0.4 * h, 0.0, 0.0)))
    depth = beam.d / 2
    top = float(bounds(draft.parts, "placa de extremo")[1][2])
    end = float(bounds(draft.parts, "viga")[1][0])

    def welds(b, plate, face: float, sign: float, place: str) -> None:
        x = face + sign * plate.thickness
        draft.welds.append(fillet(f"Alas de la viga {place}a la placa de extremo",
                                  (x, 0, b.d / 2 - b.tf), plate.flange_weld, quantity=2))
        draft.welds.append(fillet(f"Alma de la viga {place}a la placa de extremo",
                                  (x, 0, -0.2 * b.d), plate.web_weld))

    welds(beam, ep, 0.0, 1.0, "")
    if conn.opposite is not None:
        o = conn.opposite
        tb = o.end_plate.thickness
        draft.items["viga opuesta"] = Item("Viga opuesta", o.beam.grade, section(o.beam.name),
                                           True, layer="S-BEAM")
        draft.items["placa de la viga opuesta"] = Item("Placa de la viga opuesta",
                                                       block.get("grade", ""))
        welds(o.beam, o.end_plate, -h, -1.0, "opuesta ")
    else:
        tb = conn.back_plate.thickness
        draft.items["placa posterior"] = Item("Placa posterior", conn.back_plate.grade)
        if back.get("washer"):
            draft.notes.append(tr("Arandelas de {w} en la placa posterior.", w=back["washer"]))
    joint = ("ajuste apretado (snug-tight)" if ep.snug_tight else "pretensados")
    draft.add_bolts(ep.bolt, label="Pernos pasantes", joint=joint)
    grip = tp + h + tb
    draft.bolts[-1].row = lambda fmt: tr("agarre con el concreto {g}", g=fmt.length(grip))
    draft.pending.append(tr("diámetro de los conductos de los pernos en el concreto"))
    rows = [z for r in bolt_rows(beam, ep) for z in (r, -r)]
    draft.dims += [
        Dim([(end, 0, z) for z in sorted({-top, -depth, depth, top})], True),
        Dim([(x, 0, float(lo[2])) for x in (-h - tb, -h, 0.0, tp)]),
        Dim([(0, 0, z) for z in sorted(rows)], True, SIDE),
        Dim([(0, y, -top) for y in (-ep.gage / 2, ep.gage / 2)], False, SIDE)]
    if column and math.isfinite(m.width):
        draft.dims.append(Dim([(0, -m.width / 2, float(lo[2])), (0, m.width / 2, float(lo[2]))],
                              False, SIDE))
    _member_bars(draft, m, float(lo[2]), float(hi[2]))
    if conn.shear is ShearTransfer.GROUT:
        length = conn.grout_length or 4 * ep.bolt.diameter
        draft.notes.append(lambda fmt: tr(
            "Conductos rellenos de mortero en {l} junto a cada cara cargada{f}.",
            l=fmt.length(length), f=tr(", f'c = {fc}", fc=(data.get("shear") or {})["grout_fc"])
            if (data.get("shear") or {}).get("grout_fc") else ""))
    else:
        draft.notes.append(tr("El corte pasa por fricción entre la placa y el concreto, con μ = "
                              "{mu}: superficies limpias y pernos apretados.", mu=conn.mu))
    draft.notes.append(tr("Colocar los conductos con plantilla antes de vaciar el concreto."))
    views = [View(FRONT, "ELEVACIÓN", minus(Y)), View(SIDE, "VISTA DESDE LA VIGA", X),
             View(PLAN, "PLANTA", Z, Y, show=lambda b: b.name != "concreto")]
    return draft.detail(data, tr("Conexión con pernos pasantes en concreto"), views,
                        data.get("electrode") or "E70XX")


def _member_bars(draft: Draft, m, z0: float, z1: float) -> None:
    """The bars at both faces that the design counts on."""
    v, t = m.vertical, m.horizontal
    if v.diameter <= 0 or t.diameter <= 0:
        return
    for x in (-m.bar_line, -m.thickness + m.bar_line):
        draft.axes.append(Line(FRONT, (x, 0, z0), (x, 0, z1), BARS))
    draft.notes.append(lambda fmt: tr(
        "Refuerzo que supone el diseño, en cada cara: vertical Ø{v} cada {sv} y horizontal Ø{h} "
        "cada {sh}, con recubrimiento de {c}. El armado completo va en los planos de concreto.",
        v=fmt.length(v.diameter), sv=fmt.length(v.spacing), h=fmt.length(t.diameter),
        sh=fmt.length(t.spacing), c=fmt.length(m.cover)))
    if m.cross_ties:
        draft.notes.append(tr("Con ganchos a través del espesor en la zona de la conexión."))


# ------------------------------------------------------------------ embedded plate
def embedded_plate(data: dict[str, Any], model) -> Detail:
    import pyvista as pv

    from openfemconex import embedded_plate_scene as scene
    from openfemconex.drawing.types import shear

    st, conn = model.tab, model.conn
    p, m = conn.plate, conn.member
    y, z = scene.plate_centre(model)
    t, w, h = p.thickness, p.width / 2, p.height / 2
    # the plate, the bolts and the beam are those of a shear plate
    out = shear(data, st)
    parts = [q for q in scene.parts(model) if not q.name.startswith("refuerzo")]
    for i, q in enumerate(parts):
        if q.name == "placa embebida":  # without what makes it show in the 3D view
            parts[i] = dataclasses.replace(q, mesh=pv.Box(
                bounds=(-t, 0.0, y - w, y + w, z - h, z + h)))
    out.parts = parts
    out.title = tr("Viga en placa embebida en concreto")
    del out.items["apoyo"]
    out.welds = [dataclasses.replace(v, label="Placa simple a la placa embebida")
                 if v.label == "Placa al apoyo" else v for v in out.welds]
    lo, hi = bounds(parts, "concreto")
    column = m.kind.value == "column"
    fc = (data.get("member") or {}).get("fc")
    what = "COLUMNA DE CONCRETO, f'c = {fc}" if column else "MURO DE CONCRETO, f'c = {fc}"
    out.items["concreto"] = Item("Concreto", member=True, layer="S-FNDN", clear=True, along=Z,
                                 note=(tr(what, fc=fc), (-0.95 * m.thickness, 0.0, z - 0.8 * h)))
    out.items["placa embebida"] = Item("Placa embebida",
                                       (data.get("embedded") or {}).get("grade", ""))
    s, block = p.stud, data.get("studs") or {}
    out.bolts.append(Bolts(
        "Pernos de cabeza", tr("Fu = {fu}", fu=block["Fu"]) if block.get("Fu") else "",
        s.diameter, "pernos de cabeza", stud=True,
        row=lambda fmt: tr("largo {l} después de soldar", l=fmt.length(s.length))))
    # where the plate is: from the top of the beam and from the edges of the concrete
    out.dims += [
        Dim([(-m.thickness, y, v) for v in (0.0, z + h, z - h)], True, row=1),
        Dim([(x, y, float(lo[2])) for x in (-m.thickness, -t - s.length, -t, 0.0)], row=2),
        Dim([(0, y + a, z - h) for a in (w, -w)], False, SIDE),
        Dim([(0, y, z - h), (0, y, z + h)], True, SIDE)]
    e = m.edges
    sides = [y + v if k == "left" else y - v for k in ("left", "right")
             if (v := getattr(e, k)) is not None]
    if sides:
        out.dims.append(Dim([(0, v, float(lo[2])) for v in sorted([*sides, y])], False, SIDE,
                            row=1))
    ends = [z + v if k == "top" else z - v for k in ("top", "bottom")
            if (v := getattr(e, k)) is not None]
    for v in ends:
        if lo[2] - 1 <= v <= hi[2] + 1:
            out.dims.append(Dim([(0, y, q) for q in sorted((v, z))], True, SIDE, row=1))
    _embedded_bars(out, model, y, z, float(lo[2]), float(hi[2]))
    out.notes += [
        lambda fmt: tr("Cara de la placa embebida al ras del concreto. Tolerancia de colocación "
                       "que cubre el diseño: {x} a los lados y {z} en altura.",
                       x=fmt.length(conn.tolerance_x), z=fmt.length(conn.tolerance_y)),
        tr("Soldar la placa simple después de colocar la embebida, a la posición real de la "
           "viga.")]

    def plate_view(b) -> bool:
        return b.name in ("concreto", "placa embebida", "placa")

    out.views[1] = View(SIDE, "VISTA DE LA PLACA EMBEBIDA", X, show=plate_view)
    return out


def _embedded_bars(out: Detail, model, y: float, z: float, z0: float, z1: float) -> None:
    """The bars of the member and the anchor reinforcement of the design."""
    from openfemconex.embedded_plate_scene import anchor_lines

    conn = model.conn
    m, b = conn.member, conn.member.bars
    if b is not None:
        for x in (-b.axis, -m.thickness + b.axis):
            out.axes.append(Line(FRONT, (x, 0, z0), (x, 0, z1), BARS))
        out.notes.append(lambda fmt: tr(
            "Refuerzo vertical que supone el diseño, en cada cara: Ø{d} cada {s}, con el eje a "
            "{a} de la cara. El armado completo va en los planos de concreto.",
            d=fmt.length(b.diameter), s=fmt.length(b.spacing), a=fmt.length(b.axis)))
    for _, points in anchor_lines(model, y, z):
        for view in (FRONT, SIDE):
            for p, q in zip(points, points[1:], strict=False):
                if np.linalg.norm((np.array(q) - p)[[0, 2] if view == FRONT else [1, 2]]) > 1.0:
                    out.axes.append(Line(view, p, q, BARS))
    if (t := conn.tension_bars) is not None:
        out.notes.append(lambda fmt: tr(
            "Refuerzo de anclaje a tracción: {n} ramas Ø{d} por perno de cabeza, a no más de {s} "
            "del perno, con {l} rectos más allá del cono de concreto.", n=t.legs,
            d=fmt.length(t.diameter), s=fmt.length(t.distance), l=fmt.length(t.straight)))
    if (h := conn.hairpins) is not None:
        out.notes.append(lambda fmt: tr(
            "Refuerzo de anclaje a corte: {n} ramas de horquillas Ø{d} alrededor de los pernos de "
            "cabeza, con {l} rectos más allá del cono de concreto.", n=h.legs,
            d=fmt.length(h.diameter), l=fmt.length(h.straight)))
