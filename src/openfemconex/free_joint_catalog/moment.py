# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Moment connections to a column (:mod:`openfemconex.end_plate_project` and
:mod:`openfemconex.welded_moment`) as free joints, with the plates of the column."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from openconex.connections.moment.end_plate import STIFFENED_EXTENSION, EndPlateLayout
from openconex.connections.moment.fr_moment import ColumnFace, FlangeDetail
from openconex.units import UnitSystem

from openfemconex.free_joint import Cope, Cut, EndPlate, FreeJoint, Member, Plate, Reduce, Weld
from openfemconex.free_joint_catalog.common import (
    INCH,
    Conversion,
    NotYet,
    bolts,
    continuity,
    edge,
    rect,
    rib,
)
from openfemconex.i18n import tr

__all__ = ["connection_plates", "convert", "end_plate_ribs"]

ACROSS = {"u": (0.0, 1.0, 0.0), "v": (0.0, 0.0, 1.0)}
FLAT = {"u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0)}


def convert(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import end_plate_project as project

    mc = project.build(dict(data), units)
    b, c, s = mc.beam, mc.column, mc.seismic
    weak = mc.support is ColumnFace.WEB
    end_plate = mc.detail is FlangeDetail.END_PLATE
    if weak and (end_plate or mc.top is None):
        raise NotYet(tr("una placa de extremo contra el alma de la columna todavía no se "
                        "convierte"))
    f = (c.tw if weak else c.d) / 2
    half = max(1.5 * b.d, b.d / 2 + 1.5 * c.d)
    joint = FreeJoint(str(data.get("name") or ""), [
        Member("columna", c.name, slope=90.0, roll=90.0 if weak else 0.0, continuous=True,
               length=half, back_length=half, supported=True, ends="fixed", grade=c.grade),
        Member("viga", b.name, length=5000.0, carries=("N", "Vz", "My"), grade=b.grade)])
    make = _end_plate if end_plate else _flanges
    reach = make(mc, data, joint, f)
    joint.members[1].length = f + reach + 2.0 * b.d
    if s is not None and s.rbs_b > 0:
        at = next(i for i, op in enumerate(joint.operations) if not isinstance(op, Cut | Cope))
        joint.operations.insert(at, Reduce("viga", s.rbs_a, s.rbs_b, s.rbs_c))
    joint.operations += _column_plates(mc, data)
    notes = []
    if mc.two_sided:
        notes.append(tr("la viga del otro lado de la columna"))
    if project.column_top(mc) is not None:
        notes.append(tr("el final de la columna sobre la viga: aquí la columna sigue"))
    if s is not None:
        notes.append(tr("los límites de medidas y las verificaciones propias de la conexión "
                        "precalificada de AISC 358"))
    done = Conversion(joint, {"V": (("viga", "Vz", -1.0),), "M": (("viga", "My", 1.0),),
                              "P": (("viga", "N", -1.0),)}, {"viga": f}, notes)
    if s is not None:
        done.seismic["viga"] = _role(mc, f)
    return done


def _role(mc, f: float) -> dict[str, Any]:
    """The beam in its moment frame, with the plastic hinge of its prequalified connection."""
    from openconex.connections.moment.seismic import COMBO, Prequalified, _hinge
    from openconex.core.loads import Method
    from openconex.kernel.design import Calc

    s = mc.seismic
    h = _hinge(mc, s, Calc(Method.LRFD, COMBO))
    span = float(s.span - 2 * h.sh)
    return {"seismic": s.system.value.upper(), "hinge": float(f + h.sh), "hinge_span": span,
            "gravity_shear": float(s.gravity_load * span / 2 + s.gravity_shear),
            "cpr": 1.4 if s.connection is Prequalified.WUF_W else 0.0,
            "column_axial": float(s.column_axial), "prequalified": True}


def _column_plates(mc, data) -> list[Plate | Weld]:
    """Web plate and continuity plates of the column."""
    b, c = mc.beam, mc.column
    out: list[Plate | Weld] = []
    grade = str((data.get("end_plate") or data.get("flange_plates") or {}).get("grade")
                or "ASTM A572 Gr. 50")
    electrode = str(data.get("electrode") or "E70XX")
    t = mc.doubler_plate
    if t > 0:
        h = b.d / 2 + 2 * INCH
        out.append(Plate("columna refuerzo", t,
                         rect(-h, h, -(c.d / 2 - c.tf), c.d / 2 - c.tf),
                         origin=(0.0, (c.tw + t) / 2, 0.0), member="columna", grade=grade))
        for part, text in (("top", "ala"), ("bottom", "ala 2")):
            # a fillet only fits on the face away from the web, against its normal
            out.append(Weld(f"refuerzo {text}", "columna refuerzo", f"columna.{part}",
                            mc.doubler_weld, sides=-1, electrode=electrode))
    if mc.continuity_plate > 0:
        z = (b.d - b.tf) / 2
        length = 0.0 if mc.continuity_plate_full_depth else mc.continuity_plate_length
        out += continuity("columna", c, {"superior": z, "inferior": -z}, mc.continuity_plate,
                          width=mc.continuity_plate_width, length=length,
                          clip=mc.continuity_plate_clip,
                          weld=mc.continuity_plate_weld,
                          web_weld=mc.continuity_plate_web_weld or mc.continuity_plate_weld,
                          grade=grade, doubler=t, electrode=electrode)
    return out


def _end_plate(mc, data, joint: FreeJoint, f: float) -> float:
    from openfemconex.ep_scene import bolt_rows, plate_height

    b, ep = mc.beam, mc.end_plate
    electrode = str(data.get("electrode") or "E70XX")
    grade = str((data.get("end_plate") or {}).get("grade") or "ASTM A572 Gr. 50")
    top, bottom = plate_height(b, ep)
    g = ep.gage / 2
    joint.operations += [
        EndPlate("placa", "viga", "columna.top", ep.thickness, ep.width, top, bottom, grade),
        bolts("pernos", ("placa", "columna.top"),
              [(y, z) for z in bolt_rows(b, ep) for y in (-g, g)], ep.bolt, **ACROSS),
        Weld("alas viga superior", "viga.top", "placa", ep.flange_weld, electrode=electrode),
        Weld("alas viga inferior", "viga.bottom", "placa", ep.flange_weld, electrode=electrode),
        Weld("alma viga", "viga.web", "placa", ep.web_weld, electrode=electrode)]
    joint.operations += end_plate_ribs(b, ep, data.get("end_plate") or {}, f + ep.thickness, 1.0,
                                       "viga", "placa", electrode)
    return ep.thickness


def end_plate_ribs(b, ep, data, face: float, way: float, beam: str, plate: str,
                   electrode: str, ends=(1.0, -1.0), side: str = "") -> list[Plate | Weld]:
    """Stiffeners of an end plate whose face towards the beam is at x = ``face``; ``way``: the
    direction of the beam along x."""
    from openfemconex.ep_scene import bolt_rows, plate_height

    grade = str(data.get("stiffener_grade") or data.get("grade") or "ASTM A572 Gr. 50")
    top, bottom = plate_height(b, ep)
    out: list[Plate | Weld] = []
    if ep.layout in STIFFENED_EXTENSION:
        for sign, high in ((1.0, top), (-1.0, -bottom)):
            h = high - b.d / 2
            if sign not in ends or h <= 13.0:
                continue
            name = f"rigidizador {'superior' if sign > 0 else 'inferior'}{side}"
            flange = f"{beam}.{'top' if sign > 0 else 'bottom'}"
            out += [rib(name, ep.stiffener_thickness or b.tw, (face, 0.0, sign * b.d / 2),
                        (0.0, 0.0, sign), (way, 0.0, 0.0), h,
                        ep.stiffener_length or h / math.tan(math.radians(30)), grade),
                    Weld(f"{name} placa", name, plate, ep.stiffener_plate_weld,
                         electrode=electrode),
                    Weld(f"{name} ala", name, flange, ep.stiffener_flange_weld,
                         electrode=electrode)]
    between = ep.layout is EndPlateLayout.FLUSH_4_STIFFENED_BETWEEN
    if between or ep.layout is EndPlateLayout.FLUSH_4_STIFFENED_INSIDE:
        ts, rows = max(ep.stiffener_thickness, b.tw, 10.0), bolt_rows(b, ep)
        z = (rows[0] - ep.ps_o if between else rows[1] - ep.ps) - ts / 2
        for level, sign in (("superior", 1.0), ("inferior", -1.0)):
            for s in (1.0, -1.0):
                name = f"rigidizador {level}{'+' if s > 0 else '−'}{side}"
                x0, x1 = face, face + way * 4 * INCH
                out += [Plate(name, ts, rect(x0, x1, s * b.tw / 2, s * b.bf / 2),
                              origin=(0.0, 0.0, sign * z), grade=grade, **FLAT),
                        Weld(f"{name} placa", name, plate, ep.web_weld, electrode=electrode),
                        Weld(f"{name} alma", name, f"{beam}.web", ep.web_weld,
                             electrode=electrode)]
            if not ep.symmetric:
                break
    return out


def _flanges(mc, data, joint: FreeJoint, f: float) -> float:
    """Flanges welded to the column, or flange plates; the web on a single plate."""
    from openfemconex.wm_fem import web_bolts, welded_web
    from openfemconex.wm_scene import beam_start, web_bolt_line

    b, w = mc.beam, mc.web
    weak = mc.support is ColumnFace.WEB
    face = "columna.web" if weak else "columna.top"
    electrode = str(data.get("electrode") or "E70XX")
    gap, reach = beam_start(mc), 0.0
    ops = joint.operations
    ops.append(Cut("viga", face, gap))
    welded = mc.detail is FlangeDetail.WELDED_FLANGE
    if welded and mc.access_hole is not None:
        ops.append(Cope("viga", 0, mc.access_hole.length, mc.access_hole.height, False))
    if w is not None:
        reach = web_bolt_line(mc) + w.leh
        ops += [Plate("placa alma", w.thickness, rect(f, f + reach, -w.length / 2, w.length / 2),
                      origin=(0.0, (b.tw + w.thickness) / 2, 0.0),
                      grade=str((data.get("web_plate") or {}).get("grade")
                                or "ASTM A572 Gr. 50")),
                Weld("filetes alma", "placa alma", face, w.weld, electrode=electrode)]
        if welded_web(mc):  # the bolts only hold the beam while it is welded
            ops += [Weld("alma viga", "viga.web", face, electrode=electrode),
                    Weld("filetes placa alma", "placa alma", "viga.web", w.weld, edges=tuple(
                        edge(joint, "placa alma", way) for way in ((1, 0, 0), (0, 0, 1),
                                                                   (0, 0, -1))),
                         electrode=electrode)]
        else:
            ops.append(bolts("pernos alma", ("viga.web", "placa alma"),
                             [(f + x, z) for x, z in web_bolts(mc)], w.bolt))
    if welded and weak:
        ops += connection_plates(mc, joint, f, gap, electrode, str(
            (data.get("flange_plates") or {}).get("grade") or "ASTM A572 Gr. 50"))
        return max(reach, gap)
    if welded:
        ops += [Weld("ala superior", "viga.top", "columna.top", electrode=electrode),
                Weld("ala inferior", "viga.bottom", "columna.top", electrode=electrode)]
        return reach
    return max(reach, _flange_plates(mc, data, joint, f, gap, electrode))


def connection_plates(mc, joint: FreeJoint, f: float, gap: float, electrode: str, grade: str
                      ) -> list[Plate | Weld]:
    """Plates between the flanges of a column, at the flanges of a beam that arrives to its web
    and ends ``gap`` away from it: they are welded edge to edge with complete penetration."""
    b, out = mc.beam, []
    clear = mc.column.d / 2 - mc.column.tf
    for plate, sign, text, part in ((mc.top, 1.0, "superior", "top"),
                                    (mc.bottom or mc.top, -1.0, "inferior", "bottom")):
        name = f"placa de conexión {text}"
        out += [Plate(name, plate.thickness, rect(f, f + gap, -clear, clear),
                      origin=(0.0, 0.0, sign * (b.d - b.tf) / 2), grade=grade, **FLAT),
                *_between_flanges(name, plate.weld_to_column, electrode),
                Weld(f"ala {text}", f"viga.{part}", name, electrode=electrode)]
    return out


def _between_flanges(name: str, size: float, electrode: str) -> list[Weld]:
    return [Weld(f"{name} columna {k}", name, f"columna.{part}", size, electrode=electrode)
            for k, part in ((1, "top"), (2, "bottom"))]


def _flange_plates(mc, data, joint: FreeJoint, f: float, gap: float, electrode: str) -> float:
    b, ops, reach = mc.beam, joint.operations, 0.0
    grade = str((data.get("flange_plates") or {}).get("grade") or "ASTM A572 Gr. 50")
    bolted = mc.detail is FlangeDetail.BOLTED_FLANGE_PLATE
    for plate, sign, text, part in ((mc.top, 1.0, "superior", "top"),
                                    (mc.bottom or mc.top, -1.0, "inferior", "bottom")):
        if plate is None:
            continue
        name, flange = f"placa {text}", f"viga.{part}"
        long = gap + (mc.beam_lev + (mc.rows - 1) * mc.spacing + mc.plate_lev if bolted
                      else plate.weld_length)
        reach, w = max(reach, long), plate.width / 2
        outline = rect(f, f + long, -w, w)
        welds = [Weld(f"{name} columna", name, "columna.top", plate.weld_to_column,
                      electrode=electrode)]
        if mc.support is ColumnFace.WEB:  # it fills the room between the flanges of the column
            clear, tip = mc.column.d / 2 - mc.column.tf, mc.column.bf / 2
            welds = _between_flanges(name, plate.weld_to_column, electrode)
            if w < clear - 1.0:
                outline = ((f, -clear), (tip, -clear), (tip, -w), (f + long, -w), (f + long, w),
                           (tip, w), (tip, clear), (f, clear))
        ops += [Plate(name, plate.thickness, outline,
                      origin=(0.0, 0.0, sign * (b.d + plate.thickness) / 2), grade=grade, **FLAT),
                *welds]
        if bolted:
            assert mc.bolt is not None
            ops.append(bolts(f"pernos {text}", (name, flange),
                             [(f + gap + mc.beam_lev + i * mc.spacing, y)
                              for i in range(mc.rows) for y in (-mc.gage / 2, mc.gage / 2)],
                             mc.bolt, **FLAT))
        else:
            ops += _plate_welds(joint, b, plate, name, flange, electrode)
    return reach


def _plate_welds(joint: FreeJoint, b, plate, name: str, flange: str, electrode: str
                 ) -> list[Weld]:
    """Fillets of a flange plate to its flange: along the edges of the narrower one."""
    if plate.width < b.bf:
        edges = [edge(joint, name, (0, s, 0)) for s in (1, -1)]
        if plate.transverse_weld:
            edges.append(edge(joint, name, (1, 0, 0)))
        return [Weld(f"{name} viga", name, flange, plate.weld_to_beam, edges=tuple(edges),
                     electrode=electrode)]
    edges = [edge(joint, flange, (0, s, 0)) for s in (1, -1)]
    out = [Weld(f"{name} viga", flange, name, plate.weld_to_beam, edges=tuple(edges),
                electrode=electrode)]
    if plate.transverse_weld:
        out.append(Weld(f"{name} viga extremo", name, flange, plate.weld_to_beam,
                        edges=(edge(joint, name, (1, 0, 0)),), electrode=electrode))
    return out
