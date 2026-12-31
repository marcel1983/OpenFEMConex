# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Moment connections to a rectangular HSS column (:mod:`openfemconex.hss_moment_project`) as free
joints.

The column is pinned at the ends of the model, as in the model of the catalogue, and its axial
force goes through it. With an open end near the beams, the node is at that end and the column is
fixed at the other one.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np
from openconex.connections.moment.hss_column import (
    FLANGES_ON_THE_FACE,
    BeamJoint,
    HSSDetail,
    HSSMomentConnection,
)
from openconex.units import UnitSystem

from openfemconex.free_joint import Cross, Cut, FreeJoint, Member, Plate, Weld
from openfemconex.free_joint.shapes import own_label
from openfemconex.free_joint_catalog.common import (
    Conversion,
    NotYet,
    bolts,
    edge,
    fitting,
    pieces_of,
    rect,
)
from openfemconex.hc_mesh import has_fem
from openfemconex.hss_moment_scene import Layout, _heights, _taper, plate_reach
from openfemconex.i18n import tr
from openfemconex.wm_fem import WEB_GAP

__all__ = ["convert"]

FLAT = {"u": (1.0, 0.0, 0.0), "v": (0.0, 1.0, 0.0)}
POSITIONS = ((1.0, "superior", "top"), (-1.0, "inferior", "bottom"))


def convert(data: Mapping[str, Any], units: UnitSystem) -> Conversion:
    from openfemconex import hss_moment_project as project

    mc, at = project.build(dict(data), units), project.layout(data, units)
    if mc.detail not in FLANGES_ON_THE_FACE and not has_fem(mc):
        raise NotYet(tr("las placas o las WT son más angostas que la columna: no llegan a soldarse "
                        "a sus esquinas"))
    b, f = mc.beam, mc.H / 2
    notes: list[str] = []
    name = mc.column.name
    if data.get("column_turned"):  # the wall in front of the beam is one of the two whole ones
        name = own_label("RHS", (mc.H, mc.B, mc.column.t), False)
        notes.append(tr("el nombre de catálogo de la columna girada: aquí es un tubo con sus "
                        "medidas y su espesor de diseño"))
    over = max([0.0, *(_heights(mc, p, True)[1] - b.d / 2 for p in mc.plates)]) \
        if mc.detail in (HSSDetail.EXTERNAL_DIAPHRAGM, HSSDetail.THROUGH_PLATE) else \
        (mc.tee.tw + mc.tee.bf) / 2 if mc.tee is not None else 0.0
    far = b.d / 2 + over + max(b.d, 1.5 * max(mc.B, mc.H))
    end = mc.end_distance
    open_end = end is not None and b.d / 2 + end < far
    grade = mc.column.material.name
    if open_end:
        assert end is not None
        top = b.d / 2 + end
        column = Member("columna", name, slope=-90.0, length=top + far, supported=True,
                        grade=grade)
    else:
        top = 0.0
        column = Member("columna", name, slope=90.0, continuous=True, length=far,
                        back_length=far, supported=True, ends="pinned", grade=grade)
    joint = FreeJoint(str(data.get("name") or ""), [column])
    beams = (("viga", 1.0), ("viga 2", -1.0)) if mc.two_sided else (("viga", 1.0),)
    for beam, s in beams:
        joint.members.append(Member(beam, b.name, azimuth=0.0 if s > 0 else 180.0,
                                    offset=(0.0, -top), carries=("N", "Vz", "My"),
                                    grade=b.grade))
    make = _Maker(mc, at, data, joint, f, -top, beams)
    reach = make.all(open_end)
    for m in joint.members[1:]:
        m.length = f + reach + 1.5 * b.d
    loads = {"V": [("viga", "Vz", -1.0)], "M": [("viga", "My", 1.0)], "P": [("viga", "N", -1.0)]}
    if mc.two_sided:
        loads |= {"V2": [("viga 2", "Vz", -1.0)], "M2": [("viga 2", "My", 1.0)]}
    if not open_end and any(str(c.get("Pc") or "").strip() for c in data.get("cases") or ()):
        # that of the data is under the beams; the column brings the rest from above
        loads["Pc"] = [("columna", "N", -1.0)]
        for key in ("V", "V2") if mc.two_sided else ("V",):
            loads[key].append(("columna", "N", 1.0))
    if mc.detail in (HSSDetail.EXTERNAL_DIAPHRAGM, HSSDetail.THROUGH_PLATE):
        notes.append(tr("la holgura entre las placas y la columna: la compresión pasa por "
                        "contacto, como en el catálogo; si no van a tocarse, desmarque el borde "
                        "cepillado en sus soldaduras"))
    if any(str(c.get(k) or "").strip() for c in data.get("cases") or () for k in ("Mc", "Vc")):
        notes.append(tr("el momento y el cortante de la columna, Mc y Vc: aquí, como en el modelo "
                        "del catálogo, solo lleva su fuerza axial"))
    if str((data.get("seismic") or {}).get("system") or "none") != "none":
        notes.append(tr("los requisitos de AISC 341 para el marco ordinario"))
    return Conversion(joint, {k: tuple(v) for k, v in loads.items()},
                      {beam: f for beam, _ in beams}, notes)


class _Maker:
    """The operations of one connection. ``f``: from the node to the face of the column; ``z0``:
    height of the axis of the beams."""

    def __init__(self, mc: HSSMomentConnection, at: Layout, data: Mapping[str, Any],
                 joint: FreeJoint, f: float, z0: float, beams) -> None:
        self.mc, self.at, self.joint, self.f, self.z0, self.beams = mc, at, joint, f, z0, beams
        self.ops = joint.operations
        self.electrode = str(data.get("electrode") or "E70XX")
        self.steel = str((data.get("plates") or {}).get("grade") or "ASTM A572 Gr. 50")
        self.web_steel = str((data.get("web_plate") or {}).get("grade") or "ASTM A572 Gr. 50")
        self.tee = data.get("tee") or {}

    def weld(self, name: str, piece: str, to: str, size: float = 0.0, **kw: Any) -> None:
        self.ops.append(Weld(name, piece, to, size, electrode=self.electrode, **kw))

    def nearest(self, piece: str, x: float, y: float) -> int:
        """The edge of a plate whose middle is closest to a point of its plane."""
        p = pieces_of(self.joint)[piece]
        return min(p.sides, key=lambda i: float(
            np.linalg.norm(np.mean([p.world(q)[:2] for q in p.edge(i)], axis=0) - (x, y))))

    def all(self, open_end: bool) -> float:
        """Add them; how far what joins the beams goes from the face of the column."""
        mc, middle = self.mc, ""
        reach = 0.0
        on_face = mc.detail in FLANGES_ON_THE_FACE
        for beam, s in self.beams:
            self.ops.append(Cut(beam, "columna.face_zp" if s > 0 else "columna.face_zn",
                                0.0 if on_face else self.at.gap,
                                web=WEB_GAP if on_face and mc.web is not None else 0.0))
        if mc.detail in (HSSDetail.EXTERNAL_DIAPHRAGM, HSSDetail.THROUGH_PLATE):
            reach = self.plates()
            if mc.detail is HSSDetail.THROUGH_PLATE and open_end:
                middle = "_2"  # the node is over the two plates
        elif mc.detail is HSSDetail.INTERNAL_DIAPHRAGM:
            self.inside()
        for beam, s in self.beams:
            end = "" if s > 0 else " 2"
            face = f"columna.face_z{'p' if s > 0 else 'n'}{middle}"
            if on_face:
                self.flanges(beam, face, end)
            elif mc.detail is HSSDetail.WT:
                reach = self.tees(beam, face, s, end)
            if mc.web is not None:
                reach = max(reach, self.web(beam, face, s, end))
        return reach

    def flanges(self, beam: str, face: str, end: str) -> None:
        for _, text, part in POSITIONS:
            self.weld(f"ala {text}{end}", f"{beam}.{part}", face, self.mc.flange_weld)
        if self.mc.web is None:
            self.weld(f"alma{end}", f"{beam}.web", face, self.mc.flange_weld)

    def web(self, beam: str, face: str, s: float, end: str) -> float:
        mc, w, f = self.mc, self.mc.web, self.f
        assert w is not None
        reach, half = self.at.web_bolts + w.leh, w.length / 2
        name, z0 = f"placa alma{end}", self.z0
        self.ops.append(Plate(name, w.thickness, rect(s * f, s * (f + reach), z0 - half, z0 + half),
                              origin=(0.0, (mc.beam.tw + w.thickness) / 2, 0.0),
                              grade=self.web_steel))
        self.weld(f"filetes alma{end}", name, face, w.weld)
        self.ops.append(bolts(f"pernos alma{end}", (f"{beam}.web", name),
                              [(s * (f + self.at.web_bolts), z0 + half - w.lev - i * w.spacing)
                               for i in range(w.rows)], w.bolt))
        return reach

    # ------------------------------------------------------------- plates around or through
    def plates(self) -> float:
        mc, f, reach = self.mc, self.f, 0.0
        ring = mc.detail is HSSDetail.EXTERNAL_DIAPHRAGM
        for plate, (up, text, part) in zip(mc.plates, POSITIONS, strict=True):
            name = f"{'diafragma' if ring else 'placa'} {text}"
            low, high = _heights(mc, plate, up > 0)
            long = plate_reach(mc, self.at, plate)
            reach = max(reach, long)
            if ring:
                outline, side = self.ring(plate, long)
            else:
                back = long if mc.two_sided else 2 * plate.weld_to_column
                outline = rect(-f - back, f + long, -plate.width / 2, plate.width / 2)
                side = 0.0
            self.ops += [Plate(name, plate.thickness, outline,
                               origin=(0.0, 0.0, self.z0 + (low + high) / 2), grade=self.steel,
                               **FLAT),
                         Cross("columna", name, "member" if ring else "plate")]
            if ring:
                self.weld(f"{name} columna", name, "columna", plate.weld_to_column,
                          sides=2 if mc.diaphragm_weld_sides == 2 else int(up), bearing=True)
            else:
                self.weld(f"{name} columna", "columna", name, plate.weld_to_column, bearing=True)
            for beam, s in self.beams:
                self.to_beam(plate, name, f"{beam}.{part}", s, long, side,
                             f"{name} {beam}")
        return reach

    def ring(self, plate, reach: float) -> tuple[tuple[tuple[float, float], ...], float]:
        """(outline of an external diaphragm, where its taper ends from the face)."""
        mc, f = self.mc, self.f
        out, y = mc.B / 2 + mc.strip, plate.width / 2
        a = _taper(mc, 2 * out, 2 * y, reach)
        half = [(f, out), (f + a, y), (f + reach, y)]
        back = [(-x, v) for x, v in half] if mc.two_sided else [(-f - mc.strip, out)]
        upper = [*half[::-1], *back]  # from the end of the first beam to the other side
        points: list[tuple[float, float]] = []
        for p in [*upper, *((x, -v) for x, v in upper[::-1])]:
            if not points or np.hypot(*np.subtract(p, points[-1])) > 1e-6:
                points.append(p)

        def turns(i: int) -> bool:
            (x0, y0), (x1, y1), (x2, y2) = points[i - 1], points[i], points[(i + 1) % len(points)]
            return abs((x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)) > 1e-6

        kept = [p for i, p in enumerate(points) if turns(i)]
        if len(kept) == 4:  # with the corners in the order of a rectangle given by its sides
            xs, ys = zip(*kept, strict=True)
            kept = list(rect(min(xs), max(xs), min(ys), max(ys)))
        return tuple(kept), a

    def to_beam(self, plate, name: str, flange: str, s: float, long: float, taper: float,
                group: str) -> None:
        """The joint of a plate to a flange."""
        mc, f, gap = self.mc, self.f, self.at.gap
        if mc.joint is BeamJoint.BOLTED:
            assert mc.bolt is not None
            self.ops.append(bolts(f"pernos {group}", (name, flange),
                                  self.flange_bolts(s), mc.bolt, **FLAT))
            return
        if mc.joint is BeamJoint.BUTT:
            self.weld(group, flange, name)
            return
        y, size = plate.width / 2, plate.weld_to_beam
        end = self.nearest(name, s * (f + long), 0.0)
        sides = tuple(edge(self.joint, flange, (0, k, 0)) for k in (1, -1))
        if plate.width < mc.beam.bf:
            straight = [self.nearest(name, s * (f + (taper + long) / 2), k * y) for k in (1, -1)]
            if taper >= long - 1e-6:
                straight = []
            slanted = []
            if taper > 0:  # until it is as narrow as the flange, it is welded at the flange edges
                out = mc.B / 2 + mc.strip
                slanted = [self.nearest(name, s * (f + taper / 2), k * (out + y) / 2)
                           for k in (1, -1)]
                even = taper * (out - mc.beam.bf / 2) / (out - y)
                if even - gap > 1.0:
                    self.weld(f"{group} ala", flange, name, size, edges=sides, length=even - gap)
            self.weld(group, name, flange, size, edges=(
                *straight, *slanted, *((end,) if plate.transverse_weld else ())))
            return
        self.weld(group, flange, name, size, edges=sides, length=long - gap)
        if plate.transverse_weld:
            self.weld(f"{group} extremo", name, flange, size, edges=(end,))

    def flange_bolts(self, s: float) -> list[tuple[float, float]]:
        mc = self.mc
        return [(s * (self.f + self.at.gap + mc.beam_lev + i * mc.spacing), y)
                for i in range(mc.rows) for y in (-mc.gage / 2, mc.gage / 2)]

    # ------------------------------------------------------------- the other details
    def inside(self) -> None:
        mc, t = self.mc, self.mc.column.t
        a, c = self.f - t, mc.B / 2 - t
        z = (mc.beam.d - mc.beam.tf) / 2
        for plate, (up, text, _) in zip(mc.plates, POSITIONS, strict=True):
            name = f"diafragma {text}"
            self.ops.append(Plate(name, plate.thickness, rect(-a, a, -c, c),
                                  origin=(0.0, 0.0, self.z0 + up * z), grade=self.steel, **FLAT))
            sides = 2 if mc.diaphragm_weld_sides == 2 else int(up)
            for where, long, points in (("caras", 2 * c, ((a, 0.0), (-a, 0.0))),
                                        ("lados", 2 * a, ((0.0, c), (0.0, -c)))):
                # the welds stop at the round of the corners
                self.weld(f"{name} {where}", name, "columna", plate.weld_to_column, sides=sides,
                          edges=tuple(self.nearest(name, *p) for p in points),
                          start=t / 2, length=long - t)

    def tees(self, beam: str, face: str, s: float, end: str) -> float:
        mc, tee = self.mc, self.mc.tee
        assert tee is not None and mc.bolt is not None
        for up, text, part in POSITIONS:
            name = f"WT {text}{end}"
            self.ops.append(fitting(name, str(self.tee.get("shape")).upper().replace(" ", ""),
                                    tee.length,
                                    (s * self.f, 0.0, self.z0 + up * (mc.beam.d + tee.tw) / 2),
                                    (0.0, 1.0, 0.0), (s, 0.0, 0.0),
                                    str(self.tee.get("grade") or "ASTM A992")))
            self.weld(f"ranura {name}", face, f"{name}.flange", flare=mc.weld_process)
            self.ops.append(bolts(f"pernos {name}", (f"{name}.stem", f"{beam}.{part}"),
                                  self.flange_bolts(s), mc.bolt, **FLAT))
        return tee.d
