# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Simple shear connections (:mod:`openfemconex.shear_tab_project`) as free joints.

The reaction acts where the model of the catalogue finds no moment: at the bolts of the beam in a
conventional single plate and in a pair of angles, and on the seat in a seated beam. In an extended
plate and in an end plate it acts where the design has none: at the face of the support. The
rotation of the beam end, which the catalogue imposes, is not part of a free joint.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np
from openconex.connections.shear.stiffened_seat import seat_plate_width
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind, UnitSystem, from_internal

from openfemconex.free_joint import Cope, Cut, EndPlate, FreeJoint, Member, Plate, Slot, Weld
from openfemconex.free_joint_catalog.common import (
    INCH,
    Conversion,
    bolts,
    edge,
    fitting,
    rect,
    ring,
)
from openfemconex.i18n import tr

__all__ = ["convert"]

ACROSS = {"u": (0.0, 1.0, 0.0), "v": (0.0, 0.0, 1.0)}
FLAT = {"u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0)}


def convert(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import shear_tab_project as project

    st = project.build(dict(data), units)
    b, s = st.beam, st.support
    half = max(1.2 * b.d, 500.0)
    girder = st.support_kind == "girder"
    kw: dict[str, Any] = {"continuous": True, "length": half, "back_length": half,
                          "supported": True, "ends": "fixed", "grade": s.grade}
    if girder:
        support = Member("viga principal", s.name, azimuth=90.0,
                         offset=(0.0, b.d / 2 + st.top_offset - s.d / 2), **kw)
        face, f = "viga principal.web", s.tw / 2
    elif st.support_kind == "column_web":
        support, face, f = Member("columna", s.name, slope=90.0, roll=90.0, **kw), \
            "columna.web", s.tw / 2
    elif st.hss:
        wide = s.d if st.hss_face == "B" else s.bf  # depth along the beam
        tall = max(s.d, s.bf) == wide or s.d == s.bf
        support = Member("columna", s.name, slope=90.0, roll=0.0 if tall else 90.0, **kw)
        face, f = "columna.face_zp" if tall else "columna.face_yp", wide / 2
    else:
        support, face, f = Member("columna", s.name, slope=90.0, **kw), "columna.top", s.d / 2
    reach = st.legs[0] if st.seat or st.double_angle else \
        st.a + (st.lines - 1) * st.gage + getattr(st.plate, "leh", 0.0)
    beam = Member("viga", b.name, length=f + reach + max(1.5 * b.d, 300.0),
                  carries=("N", "Vz", "My"), grade=b.grade)
    if st.bent_plate:  # its axis meets the face of the support at the load line
        beam.length += st.plate.plate_a.leg_beam + b.bf * math.tan(st.skew)
        beam.azimuth = math.degrees(st.skew)
        beam.offset = (-f * math.sin(st.skew), 0.0)
    joint = FreeJoint(str(data.get("name") or ""), [support, beam])
    notes: list[str] = []
    make = _seat if st.seat else _angles if st.double_angle else \
        _end_plate if st.end_plate else _bent if st.bent_plate else _tab
    at = make(st, data, joint, face, f)
    if st.cope is not None:
        cut = next(i for i, o in enumerate(joint.operations) if isinstance(o, (Cut, EndPlate)))
        copes = [Cope("viga", side, st.cope.length, depth)
                 for side, depth in ((1, st.cope.top), (-1, st.cope.bottom)) if depth > 0]
        joint.operations[cut + 1:cut + 1] = copes
    if st.hss:
        notes.append(tr("las fuerzas de la columna, que aquí es la barra que sostiene el nudo"))
    if st.bent_plate and any(p.bend_radius for p in (st.plate.plate_a, st.plate.plate_b)):
        notes.append(tr("el radio de las placas dobladas: el doblez queda con esquina viva"))
    if not st.seat and not st.end_plate and str(st.bolt.hole.value) == "SSL":
        notes.append(tr("las ranuras cortas: los agujeros quedan estándar"))
    zero = f"{from_internal(f + at, Kind.LENGTH, units.length):.4g} {units.length}"
    notes.append(tr("el giro del extremo de la viga: aquí su momento es cero a {what} del nudo, y "
                    "puede cambiarlo en la sección de las cargas de la viga", what=zero))
    return Conversion(joint, {"V": (("viga", "Vz", -1.0),), "P": (("viga", "N", -1.0),)},
                      {"viga": f + at}, notes)


def _grade(data: Mapping[str, Any], block: str, usual: str = "ASTM A572 Gr. 50") -> str:
    return str((data.get(block) or {}).get("grade") or usual)


def _long(angle: str) -> float:
    """Long leg of an angle: the one along the z axis of a fitting."""
    row = aisc_shapes().get(angle)
    return max(float(row["d"]), float(row["b"]))


def _bolt_line(st) -> float:
    """From the support to the bolts of the beam, where the model of the catalogue finds no moment:
    they slip in their holes before they hold the turn of the beam."""
    return float(np.mean([x for x, _ in st.bolt_points()]))


def _tab(st, data, joint: FreeJoint, face: str, f: float) -> float:
    p, b = st.plate, st.beam
    y, top = (b.tw + p.thickness) / 2, b.d / 2
    back = f
    if st.through:  # past the back face of the tube, with its slots
        from openfemconex.shear_tab_fem import through_overhang

        back = -f - through_overhang(st)
    joint.operations += [
        Cut("viga", face, st.setback),
        Plate("placa", p.thickness, rect(back, f + p.a + (st.lines - 1) * st.gage + p.leh,
                                         top - st.plate_bottom, top - st.plate_top),
              origin=(0.0, y, 0.0), grade=_grade(data, "plate")),
        bolts("pernos", ("placa", "viga.web"), [(f + x, top - z) for x, z in st.bolt_points()],
              st.bolt)]
    joint.operations += [
        Slot("columna", "placa"),
        Weld("filetes", "columna", "placa", p.weld, electrode=st.electrode)] if st.through else [
        Weld("filetes", "placa", face, p.weld, electrode=st.electrode)]
    return 0.0 if st.extended else _bolt_line(st)


def _bent(st, data, joint: FreeJoint, face: str, f: float) -> float:
    """Two plates that turn with the skew: a leg bolted to the support and one welded to the beam.
    The two legs meet edge to edge at the bend, and the beam is cut parallel to the support."""
    b, top = st.beam, st.beam.d / 2
    s, c = math.sin(st.skew), math.cos(st.skew)
    ops, z0, z1 = joint.operations, top - st.plate_bottom, top - st.plate_top
    ops.append(Cut("viga", face, st.setback))
    grade = _grade(data, "bent_plate", "ASTM A36")
    kw = {"electrode": st.electrode}
    points = st.support_bolt_points()
    for name, p, y_row, side in (("A", st.plate.plate_a, st.bent_rows()[0], 1.0),
                                 ("B", st.plate.plate_b, st.bent_rows()[1], -1.0)):
        t, off = p.thickness, side * (b.tw + p.thickness) / 2
        along = (t / 2 + off * s) / c  # of the bend, from the load line along the beam
        bend = along * s + off * c  # its y
        far = y_row + math.copysign(p.leh, y_row - bend)
        ops += [
            Plate(f"placa {name} apoyo", t, rect(min(bend, far), max(bend, far), z0, z1),
                  origin=(f + t / 2, 0.0, 0.0), grade=grade, **ACROSS),
            Plate(f"placa {name} viga", t, rect(0.0, p.leg_beam, z0, z1),
                  origin=(f + along * c - off * s, bend, 0.0), u=(c, s, 0.0), v=(0.0, 0.0, 1.0),
                  grade=grade),
            Weld(f"doblez {name}", f"placa {name} viga", f"placa {name} apoyo", **kw),
            bolts(f"pernos {name}", (f"placa {name} apoyo", face),
                  [(y, top - z) for y, z in points if abs(y - y_row) < 1e-6], p.bolt, **ACROSS)]
        leg = f"placa {name} viga"
        ops.append(Weld(f"filete {name}", leg, "viga.web", p.weld,
                        edges=(edge(joint, leg, (c, s, 0.0)),), **kw))
        if p.weld_return > 0:
            on_web = p.leg_beam - max(st.setback / c - along, 0.0)
            ops.append(Weld(f"retornos {name}", leg, "viga.web", p.weld,
                            edges=tuple(edge(joint, leg, (0, 0, k)) for k in (1, -1)),
                            start=max(on_web - p.weld_return, 0.0), length=p.weld_return,
                            **kw))
    return f * c - f


def _angles(st, data, joint: FreeJoint, face: str, f: float) -> float:
    b, top = st.beam, st.beam.d / 2
    long = _long(st.angle)
    middle = top - (st.plate_top + st.plate_bottom) / 2
    ops = joint.operations
    ops.append(Cut("viga", face, st.setback))
    webs, points = [], [(y, top - z) for y, z in st.support_bolt_points()]
    for n, s in ((1, 1.0),) if st.single_angle else ((1, 1.0), (2, -1.0)):
        name = f"ángulo {n}"
        # the long leg goes along the z axis of the fitting: on the beam web or on the support
        on_web = abs(st.legs[0] - long) < 1e-6
        u, v = ((0.0, 0.0, -s), (1.0, 0.0, 0.0)) if on_web else ((0.0, 0.0, s), (0.0, s, 0.0))
        ops.append(fitting(name, st.angle, st.plate.length, (f, s * b.tw / 2, middle), u, v,
                           _grade(data, "angles")))
        web, back = ("leg_z", "leg_y") if on_web else ("leg_y", "leg_z")
        webs.append(f"{name}.{web}")
        if st.corner_weld:  # it goes from the corner of the tube to the leg
            ops.append(Weld(f"ranura apoyo {n}", face, f"{name}.{back}",
                            flare=st.plate.flare_process, electrode=st.electrode))
            continue
        if st.welded_angles:
            piece, ways = f"{name}.{back}", [(0, s, 0)] + [(0, 0, -1)] * st.single_angle
            ops.append(Weld(f"filetes apoyo {n}", piece, face, st.plate.support_weld,
                            edges=tuple(edge(joint, piece, way) for way in ways),
                            electrode=st.electrode))
            continue
        ops.append(bolts(f"pernos apoyo {n}", (f"{name}.{back}", face),
                         [(y, z) for y, z in points if y * s > 0], st.bolt, **ACROSS))
    ops.append(bolts("pernos viga", (webs[0], "viga.web", *webs[1:]),
                     [(f + x, top - z) for x, z in st.bolt_points()], st.bolt))
    return _bolt_line(st)


def _end_plate(st, data, joint: FreeJoint, face: str, f: float) -> float:
    p, top = st.plate, st.beam.d / 2
    joint.operations += [
        EndPlate("placa", "viga", face, p.thickness, st.width, top - st.plate_top,
                 top - st.plate_bottom, _grade(data, "plate")),
        bolts("pernos", ("placa", face), [(y, top - z) for y, z in st.support_bolt_points()],
              st.bolt, **ACROSS),
        Weld("filetes", "viga.web", "placa", p.weld, electrode=st.electrode)]
    return 0.0


def _seat(st, data, joint: FreeJoint, face: str, f: float) -> float:
    from openfemconex.shear_seat_fem import _flange_gage, workable_gage

    p, b, bolt = st.plate, st.beam, st.bolt
    low, W, db = -b.d / 2, st.legs[0], bolt.diameter
    ops = joint.operations
    ops.append(Cut("viga", face, st.setback))
    kw = {"electrode": st.electrode}
    if st.configuration == "seated":
        long = _long(st.angle)
        down = abs(st.legs[1] - long) < 1e-6
        u, v = ((0.0, 1.0, 0.0), (0.0, 0.0, -1.0)) if down else ((0.0, -1.0, 0.0),
                                                                 (1.0, 0.0, 0.0))
        ops.append(fitting("asiento", st.angle, p.length, (f, 0.0, low), u, v,
                           _grade(data, "seat", "ASTM A36")))
        under, back = ("leg_y", "leg_z") if down else ("leg_z", "leg_y")
        seat, half = f"asiento.{under}", p.length
        x = min(max(workable_gage(W), st.setback + 1.5 * db), W - 1.25 * db)
        if st.bolted_seat:
            ops.append(bolts("pernos asiento", (f"asiento.{back}", face),
                             [(y, b.d / 2 - z) for y, z in st.support_bolt_points()], bolt,
                             **ACROSS))
        else:
            ends = tuple(edge(joint, f"asiento.{back}", (0, s, 0)) for s in (1, -1))
            ops.append(Weld("filetes asiento", f"asiento.{back}", face, p.support_weld,
                            edges=ends, **kw))
    else:
        t, half = p.seat_plate_thickness, seat_plate_width(p)
        seat, x = "asiento", p.beam_bolts or W / 2
        ops.append(Plate("asiento", t, rect(f, f + W, -half / 2, half / 2),
                         origin=(0.0, 0.0, low - t / 2), grade=_stiffener(st, data), **FLAT))
        if st.angle_stiffener:
            _stiffener_angles(st, data, joint, face, f, low - t)
        else:
            weld = getattr(p, "seat_plate_weld", 0.0) or p.weld
            ops += [Plate("rigidizador", p.thickness, rect(f, f + W, low - p.length, low - t),
                          grade=_stiffener(st, data)),
                    Weld("filetes rigidizador", "rigidizador", face, p.weld, **kw),
                    Weld("filetes asiento", "rigidizador", "asiento", weld, **kw),
                    Weld("filetes asiento apoyo", "asiento", face, weld, **kw)]
    gage = _flange_gage(st, half)
    ops.append(bolts("pernos ala", (seat, "viga.bottom"), [(f + x, y) for y in
                                                           (-gage / 2, gage / 2)], bolt, **FLAT))
    _top_angle(st, joint, face, f, db)
    return (st.setback + W) / 2


def _stiffener(st, data) -> str:
    return _grade(data, "stiffener_angles" if st.angle_stiffener else "stiffener")


def _stiffener_angles(st, data, joint: FreeJoint, face: str, f: float, top: float) -> None:
    """Two angles back to back under the seat plate, bolted to the support."""
    p, name = st.plate, st.angle
    on_z = abs(p.width - _long(name)) < 1e-6
    points = [(y, st.beam.d / 2 - z) for y, z in st.support_bolt_points()]
    for n, s in ((1, 1.0), (2, -1.0)):
        u, v = ((0.0, 0.0, -s), (1.0, 0.0, 0.0)) if on_z else ((0.0, 0.0, s), (0.0, s, 0.0))
        joint.operations.append(fitting(f"rigidizador {n}", name, p.length,
                                        (f, 0.0, top - p.length / 2), u, v,
                                        _stiffener(st, data)))
        out, back = ("leg_z", "leg_y") if on_z else ("leg_y", "leg_z")
        joint.operations += [
            bolts(f"pernos apoyo {n}", (f"rigidizador {n}.{back}", face),
                  [q for q in points if q[0] * s > 0], st.bolt, **ACROSS),
            Weld(f"filetes asiento {n}", f"rigidizador {n}.{out}", "asiento", 5 / 16 * INCH,
                 sides=1 if on_z else -1, electrode=st.electrode)]


def _top_angle(st, joint: FreeJoint, face: str, f: float, db: float) -> None:
    from openfemconex.shear_seat_fem import workable_gage

    p, b = st.plate, st.beam
    name = st.top_angle or "L4X4X1/4"
    leg, high = p.top_angle_leg, b.d / 2
    joint.operations.append(fitting("ángulo superior", name, p.top_angle_length,
                                    (f, 0.0, high), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0),
                                    "ASTM A36"))
    welded = st.configuration == "stiffened_seat" or p.top_angle_weld > 0 and not st.bolted_seat
    if welded or (st.configuration == "seated" and not st.bolted_seat):
        size = p.top_angle_weld or 3 / 16 * INCH
        for wall, to, way, text in (("leg_z", face, (0, 0, 1), "apoyo"),
                                    ("leg_y", "viga.top", (1, 0, 0), "viga")):
            piece = f"ángulo superior.{wall}"
            joint.operations.append(Weld(f"filete superior {text}", piece, to, size,
                                         edges=(edge(joint, piece, way),),
                                         electrode=st.electrode))
        return
    n = max(int(p.top_angle_bolts), 1)
    ys, g = ring(p.top_angle_length / n, n), workable_gage(leg)
    joint.operations += [
        bolts("pernos superiores apoyo", ("ángulo superior.leg_z", face),
              [(y, high + g) for y in ys], st.bolt, **ACROSS),
        bolts("pernos superiores viga", ("ángulo superior.leg_y", "viga.top"),
              [(f + g, y) for y in ys], st.bolt, **FLAT)]
