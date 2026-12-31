# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Braces at a beam-to-column joint and at the middle of a beam as free joints."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np
from openconex.connections.bracing.brace import gusset_polygon
from openconex.connections.bracing.chevron import placed_braces, plate_outline
from openconex.connections.bracing.corner import GussetShear, GussetWeld, placed_brace
from openconex.connections.moment.fr_moment import MomentConnection
from openconex.connections.shear.check import ShearConnection, ShearType
from openconex.core.shapes import aisc_shapes
from openconex.units import UnitSystem

from openfemconex import bracing_hss
from openfemconex.free_joint import Cut, FreeJoint, Member, Plate, Slot, Weld
from openfemconex.free_joint_catalog.common import (
    INCH,
    Conversion,
    NotYet,
    bolts,
    continuity,
    fitting,
    rect,
)
from openfemconex.free_joint_catalog.gussets import brace_end
from openfemconex.free_joint_catalog.moment import connection_plates
from openfemconex.i18n import tr

__all__ = ["convert_bracing", "convert_chevron"]

X, Y, Z = np.eye(3)


def _grade(data: Mapping[str, Any]) -> str:
    return str(data.get("plate_grade") or "ASTM A572 Gr. 50")


def _outline(points, at) -> tuple[tuple[float, float], ...]:
    """The outline of a gusset in (x, z), counterclockwise."""
    out = [(float(x), float(z)) for x, z in (at(u, w) for u, w in points)]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(out, out[1:] + out[:1], strict=True))
    return tuple(out if area > 0 else out[::-1])


# ------------------------------------------------------------------------- plates and angles
def _angle(done: Conversion, t: float, on_web: float, out: float) -> tuple[str, bool]:
    """The angle of the catalogue with these legs and thickness, and whether its long leg is
    the one on the web. The connection only gives sizes; the closest section takes them."""
    want = sorted((on_web, out), reverse=True)
    found = min((max(abs(s["t"] - t) * 10, *(abs(a - b) for a, b in zip(
        want, sorted((s["d"], s["b"]), reverse=True), strict=True))), s.label)
        for s in _angles_of_catalogue())
    if found[0] > 13.0:
        raise NotYet(tr("los ángulos de la conexión no se parecen a ninguno del catálogo de AISC"))
    if found[0] > 1.0:
        note = tr("las medidas exactas de los ángulos: aquí son {what}", what=found[1])
        if note not in done.notes:
            done.notes.append(note)
    return found[1], on_web >= out - 1e-6


def _angles_of_catalogue():
    shapes = aisc_shapes()
    return [shapes.get(n) for n in shapes.labels("L")]


def _double_angle(done: Conversion, link: ShearConnection, name: str, web: str, support: str,
                  tw: float, start, along, out, grade: str, *, near: float) -> None:
    """Two angles bolted to ``web``, of thickness ``tw``, and to ``support``. ``start``: the end
    of their heels in the plane y = 0; ``along`` and ``out``: the direction of their length and
    that away from the support. ``near``: from that end to the first bolt."""
    el: Any = link.element
    ops = done.joint.operations
    line = link.beam_bolt_line
    label, long_on_web = _angle(done, el.thickness, line + el.leh_beam, link.outstanding_leg)
    ss = [near + i * el.spacing for i in range(el.rows)]
    middle = np.asarray(start, dtype=float) + el.length / 2 * np.asarray(along, dtype=float)
    wall, back = ("leg_z", "leg_y") if long_on_web else ("leg_y", "leg_z")
    names = []
    for n, s in ((1, 1.0), (2, -1.0)):
        key = f"{name} {n}"
        names.append(key)
        long, other = (out, s * Y) if long_on_web else (s * Y, out)
        ops += [fitting(key, label, el.length, middle + s * tw / 2 * Y, np.cross(other, long),
                        long, grade),
                bolts(f"pernos {key}", (f"{key}.{back}", support),
                      [(q, s * link.gage / 2) for q in ss], el.bolt,
                      origin=tuple(map(float, start)), u=tuple(map(float, along)),
                      v=(0.0, 1.0, 0.0))]
    ops.append(bolts(f"pernos {name}", (f"{names[0]}.{wall}", web, f"{names[1]}.{wall}"),
                     [(q, line) for q in ss], el.bolt, origin=tuple(map(float, start)),
                     u=tuple(map(float, along)), v=tuple(map(float, out))))


def _link(done: Conversion, link: ShearConnection, name: str, web: str, face: str, tw: float,
          f: float, z0: float, grade: str, electrode: str) -> None:
    """The plate or the angles between the face of the column at x = ``f`` and a web, from
    ``z0`` up."""
    el: Any = link.element
    if link.type is ShearType.DOUBLE_ANGLE:
        _double_angle(done, link, f"ángulo {name}", web, face, tw, (f, 0.0, z0), Z, X, grade,
                      near=el.lev)
        return
    xs = [f + el.a + i * getattr(el, "gage", 0.0) for i in range(getattr(el, "lines", 1))]
    key, y = f"placa {name}", -(tw + el.thickness) / 2
    through = getattr(el, "through", False)
    back = -f - _overhang(el.weld) if through else f
    done.joint.operations += [
        Plate(key, el.thickness, rect(back, xs[-1] + el.leh, z0, z0 + el.length),
              origin=(0.0, y, 0.0), grade=grade),
        *([Slot("columna", key), Weld(f"filetes {key}", "columna", key, el.weld,
                                      electrode=electrode)] if through else
          [Weld(f"filetes {key}", key, face, el.weld, electrode=electrode)]),
        bolts(f"pernos {name}", (key, web),
              [(x, z0 + el.lev + i * el.spacing) for x in xs for i in range(el.rows)], el.bolt)]


def _overhang(weld: float) -> float:
    """How far a through plate goes past the back face of the tube, for its fillets."""
    return weld + 0.25 * INCH


def _on_flange(done: Conversion, angles, name: str, gusset: str, flange: str, tw: float,
               x0: float, z: float, sign: float, grade: str) -> None:
    """The angles of a gusset on the flange of the beam."""
    _double_angle(done, angles.connection, name, gusset, flange, tw, (x0, 0.0, z), X, sign * Z,
                  grade, near=angles.connection.element.lev)


# ------------------------------------------------------------------------- at a column
ROLES = {"upper": ("P1", "arriostre superior", "cartela superior", "viga.top"),
         "lower": ("P2", "arriostre inferior", "cartela inferior", "viga.bottom")}


def _stepped(poly, rise: float, end: float) -> list[tuple[float, float]]:
    """The outline of a gusset whose edge at the beam is at ``rise`` until ``end``, where there is
    a connection plate thicker or thinner than the flange of the beam."""
    foot = [u for u, w in poly if abs(w) < 1e-6]
    clip, out = min(foot), []
    if clip >= end:
        return list(poly)
    for u, w in poly:
        if abs(w) > 1e-6:
            if u > 1e-6 or w > rise:
                out.append((u, w))
        elif abs(u - clip) < 1e-6:
            out += [(max(clip - rise, 0.0) if clip else 0.0, rise), (end, rise), (end, 0.0)]
        else:
            out.append((u, w))
    return out


def convert_bracing(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import bracing_project as project
    from openfemconex.ar_mesh import _clipped, beam_start, web_plate_bolts

    c, frame = project.build(dict(data), units), project.seismic_frame(data, units)
    b, s, f, bc = c.beam, c.column, c.ec, c.beam_column
    electrode, grade = str(data.get("electrode") or "E70XX"), _grade(data)
    face, turned = "columna.web" if c.on_web else "columna.top", c.on_web
    if c.on_hss:  # the free joint has the larger side of a tube along its own z axis
        turned = s.d < s.bf
        face = "columna.face_yp" if turned else "columna.face_zp"
    placed = {}
    for role, side in c.sides():
        brace, ec = placed_brace(c, role)
        placed[role] = (side, brace, ec, _clipped(gusset_polygon(brace, ec), brace.gusset.clip))
    tall = {r: c.eb + p[0].gap + max(w for _, w in p[3]) for r, p in placed.items()}
    far = max(c.ec + p[0].setback + max(u for u, _ in p[3]) for p in placed.values())
    free = 1.2 * max(s.d, b.d)
    joint = FreeJoint(str(data.get("name") or ""), [
        Member("columna", s.name, slope=90.0, roll=90.0 if turned else 0.0, continuous=True,
               length=tall.get("upper", b.d / 2) + free, supported=True, grade=s.grade,
               back_length=tall.get("lower", b.d / 2) + free),
        Member("viga", b.name, length=far + 1.2 * b.d, carries=("N", "Vz", "My"),
               grade=b.grade)])
    done = Conversion(joint, {"V": (("viga", "Vz", -1.0),), "N": (("viga", "N", 1.0),),
                              "M": (("viga", "My", 1.0),), "Nc": (("columna", "N", -1.0),)},
                      {"viga": f})
    ops = joint.operations
    ops.append(Cut("viga", face, beam_start(c) - f))
    if isinstance(bc, MomentConnection):
        w: Any = bc.web
        x, zs = web_plate_bolts(c)
        ops += [Plate("placa viga", w.thickness,
                      rect(f, x + w.leh, -w.length / 2, w.length / 2),
                      origin=(0.0, -(b.tw + w.thickness) / 2, 0.0), grade=grade),
                Weld("filetes placa viga", "placa viga", face, w.weld, electrode=electrode),
                bolts("pernos viga", ("placa viga", "viga.web"), [(x, z) for z in zs], w.bolt)]
        if c.on_web:
            ops += connection_plates(bc, joint, f, beam_start(c) - f, electrode, grade)
        else:
            ops += [Weld("ala superior", "viga.top", face, electrode=electrode),
                    Weld("ala inferior", "viga.bottom", face, electrode=electrode)]
    else:
        _link(done, bc, "viga", "viga.web", face, b.tw, f, -bc.element.length / 2, grade,
              electrode)
    for role, (side, brace, ec, poly) in placed.items():
        key, name, gusset, flange = ROLES[role]
        sign, x0, t = 1.0 if role == "upper" else -1.0, f + side.setback, brace.gusset.thickness

        def at(u: float, w: float, side=side, sign=sign, x0=x0) -> tuple[float, float]:
            return x0 + u, sign * (c.eb + side.gap + w)

        plate = ""
        if isinstance(bc, MomentConnection) and c.on_web:  # part of it is on the plate
            over = c.eb - c.beam.tf / 2 + (bc.top if sign > 0 else bc.bottom or bc.top
                                           ).thickness / 2
            rise = over - c.eb - side.gap
            if side.beam_angles is None or rise > 0:
                poly = _stepped(poly, rise, beam_start(c) - x0)
            if side.beam_angles is None:
                plate = "placa de conexión " + ("superior" if sign > 0 else "inferior")
        through = getattr(side.column, "through", False)
        if through:
            poly = bracing_hss.across(poly, 2 * f + _overhang(side.column.size))
        ops.append(Plate(gusset, t, _outline(poly, at), grade=brace.gusset.grade))
        if plate:
            ops.append(Weld(f"filetes {gusset} placa", gusset, plate, side.beam_weld,
                            electrode=electrode))
        if side.beam_angles is None:
            ops.append(Weld(f"filetes {gusset} viga", gusset, flange, side.beam_weld,
                            electrode=electrode))
        else:
            _on_flange(done, side.beam_angles, f"ángulo viga {role_text(role)}", gusset, flange,
                       t, f + side.beam_angles.start, sign * c.eb, sign, grade)
        if through:
            ops += [Slot("columna", gusset),
                    Weld(f"filetes {gusset} columna", "columna", gusset, side.column.size,
                         electrode=electrode)]
        elif isinstance(side.column, GussetWeld):
            ops.append(Weld(f"filetes {gusset} columna", gusset, face, side.column.size,
                            electrode=electrode))
        elif isinstance(side.column, GussetShear):
            link = side.column.connection
            z = c.eb + side.column.bottom
            z0 = z if sign > 0 else -z - link.element.length
            _link(done, link, gusset, gusset, face, t, f, z0, grade, electrode)
        brace_end(done, name, brace, ec, at, gusset)
        if frame is not None:
            done.seismic[name] = brace_role(frame.system, brace, gusset, frame.clearance)
        done.loads[key] = ((name, "N", 1.0),)  # type: ignore[index]
    if frame is not None:
        done.seismic["viga"] = {"seismic": "collector"}
        done.notes.append(tr("la rotación de la unión viga-columna de AISC 341 F2.6b"))
    if c.on_hss:
        done.notes.append(tr("el momento de la columna, que aquí es la barra que sostiene el "
                             "nudo"))
    if c.column_near_end or c.column_end is not None:
        done.notes.append(tr("el final de la columna sobre la viga: aquí la columna sigue"))
    return done


def brace_role(system, brace, gusset: str, clearance: str = "linear") -> dict[str, Any]:
    """A brace in its concentrically braced frame."""
    return {"seismic": str(getattr(system, "value", system)), "brace_length": float(brace.length),
            "brace_k": float(brace.k), "gusset": gusset,
            "clearance": "linear" if str(clearance) == "linear" else "curved"}


def role_text(role: str) -> str:
    return "superior" if role == "upper" else "inferior"


# ------------------------------------------------------------------------- at the beam
KEYS = {("lower", "right"): "Plr", ("lower", "left"): "Pll", ("upper", "right"): "Pur",
        ("upper", "left"): "Pul"}


def convert_chevron(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import chevron_project as project
    from openfemconex.ch_mesh import stiffener_pairs
    from openfemconex.chevron_seismic import frame_of

    j, frame = project.build(dict(data), units), frame_of(data, units)
    b = j.beam
    electrode, grade = str(data.get("electrode") or "E70XX"), _grade(data)
    reach = max(abs(u) for role, _ in j.gussets() for u, _ in plate_outline(j, role)) + 1.5 * b.d
    # its far end is the left one, where the catalogue gives its axial force
    joint = FreeJoint(str(data.get("name") or ""), [
        Member("viga", b.name, azimuth=180.0, continuous=True, length=reach, back_length=reach,
               supported=True, grade=b.grade)])
    given = project.axial_given(data)
    done = Conversion(joint, {"N": (("viga", "N", 1.0),)} if given else {})
    for role, g in j.gussets():
        sign, text = 1.0 if role == "upper" else -1.0, role_text(role)
        gusset, flange = f"cartela {text}", "viga.top" if role == "upper" else "viga.bottom"

        def at(u: float, w: float, sign=sign, g=g) -> tuple[float, float]:
            return u, sign * (b.d / 2 + g.gap + w)

        joint.operations.append(Plate(gusset, g.thickness, _outline(plate_outline(j, role), at),
                                      grade=g.right.gusset.grade))
        if g.angles is None:
            joint.operations.append(Weld(f"filetes {gusset}", gusset, flange, g.weld,
                                         electrode=electrode))
        else:
            _on_flange(done, g.angles, f"ángulo {text}", gusset, flange, g.thickness,
                       g.angles.start - g.left_edge, sign * b.d / 2, sign, grade)
        for side, brace in placed_braces(j, role).items():
            way = 1.0 if side == "right" else -1.0
            name = f"{text} {'derecho' if way > 0 else 'izquierdo'}"
            brace_end(done, name, brace, 0.0,
                      lambda u, w, way=way, at=at: at(way * u, w), gusset)
            if frame is not None:
                done.seismic[name] = brace_role(frame.system, brace, gusset, frame.clearance)
            parts = [(name, "N", 1.0)]
            if not given:  # half of what the braces push along the beam goes to each side
                parts.append(("viga", "N", way * math.cos(math.radians(brace.angle)) / 2))
            done.loads[KEYS[role, side]] = tuple(parts)  # type: ignore[index]
    for n, pair in enumerate(stiffener_pairs(j), start=1):
        st, up = pair.spec, pair.roles[0] == "upper"
        joint.operations += continuity(
            "viga", b, {str(n): -pair.x}, st.thickness, width=st.width, clip=st.clip,
            length=0.0 if st.full_depth else b.d / 2 - b.tf, weld=st.weld_size,
            web_weld=st.weld_size, way=1.0 if up else -1.0, grade=st.grade,
            electrode=st.electrode, name="atiezador")
    if frame is not None:
        done.seismic["viga"] = {"seismic": "collector"}
        done.notes.append(tr("los requisitos de AISC 341 para la viga: su esbeltez y su "
                             "arriostramiento lateral"))
    if project.concentrated(data):
        done.notes.append(tr("el método de los esfuerzos concentrados: el modelo reparte la "
                             "fuerza de la cartela por sí mismo"))
    return done
