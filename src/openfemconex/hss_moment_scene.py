# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a moment connection to an HSS column (PyVista meshes, no solver).

Same axes as :mod:`openfemconex.ep_scene`: x along the beam (the face of the column at x = 0,
the beam towards +x), y across it and z up, from the axis of the beam. Corner radii of the
tube are not drawn. Units: mm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from openconex.connections.moment.fr_moment import FlangePlate
from openconex.connections.moment.hss_column import (
    FLANGES_ON_THE_FACE,
    BeamJoint,
    HSSDetail,
    HSSMomentConnection,
)

from openfemconex.ep_scene import COLUMN, isometric
from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _beam, _box
from openfemconex.wm_scene import WELD, _cyl

__all__ = ["Layout", "draw", "draw_results", "isometric", "parts", "plate_reach",
           "render_figures"]


@dataclass(frozen=True)
class Layout:
    """Distances from the face of the column that the engine does not need."""

    gap: float
    """To the end of the beam."""
    web_bolts: float
    """To the bolts of the web plate."""


def _fillet(a, b, u, v, w: float):
    """Triangular bead of leg ``w`` from ``a`` to ``b``, with its legs along ``u`` and ``v``."""
    import numpy as np
    import pyvista as pv

    a, b, u, v = (np.array(p, float) for p in (a, b, u, v))
    points = np.array([a, a + w * u, a + w * v, b, b + w * u, b + w * v])
    return pv.PolyData(points, faces=[3, 0, 2, 1, 3, 3, 4, 5, 4, 0, 1, 4, 3, 4, 1, 2, 5, 4,
                                      4, 2, 0, 3, 5])


def plate_reach(mc: HSSMomentConnection, at: Layout, plate: FlangePlate) -> float:
    """From the face of the column to the far end of a diaphragm or a through plate."""
    if mc.joint is BeamJoint.BOLTED:
        return at.gap + mc.beam_lev + (mc.rows - 1) * mc.spacing + mc.plate_lev
    if mc.joint is BeamJoint.FILLET:
        return at.gap + plate.weld_length
    return at.gap


def _heights(mc: HSSMomentConnection, plate: FlangePlate, top: bool) -> tuple[float, float]:
    """Bottom and top of a plate: over the flange, or in its plane when it is butt-welded."""
    d, t = mc.beam.d, plate.thickness
    if mc.joint is BeamJoint.BUTT:
        z = (d - mc.beam.tf) / 2 * (1 if top else -1)
        return z - t / 2, z + t / 2
    return (d / 2, d / 2 + t) if top else (-d / 2 - t, -d / 2)


def _taper(mc: HSSMomentConnection, wide: float, narrow: float, reach: float) -> float:
    """Length over which the plate goes from the width of the diaphragm to that at the beam."""
    angle = math.radians(mc.diaphragm_angle or 45.0)
    return min(abs(wide - narrow) / 2 / math.tan(angle), reach)


def _ring(mc: HSSMomentConnection, plate: FlangePlate, reach: float, z: tuple[float, float]):
    """One external diaphragm, in one piece around the column."""
    import pyvista as pv

    b, out, y = mc.B / 2, mc.B / 2 + mc.strip, plate.width / 2
    a = _taper(mc, 2 * out, 2 * y, reach)
    front = [(0.0, -out), (reach, -y), (reach, y), (0.0, out), (0.0, b), (0.0, -b)]
    if reach - a > 1e-6 and a > 1e-6:
        front[1:3] = [(a, -y), (reach, -y), (reach, y), (a, y)]

    def other(points):  # the side of the opposite beam
        return [(-mc.H - x, w) for x, w in reversed(points)]

    back = other(front) if mc.two_sided else other(
        [(0.0, -out), (mc.strip, -out), (mc.strip, out), (0.0, out), (0.0, b), (0.0, -b)])
    faces = [front, back, *([(-mc.H, s * b), (0.0, s * b), (0.0, s * out), (-mc.H, s * out)]
                            for s in (1, -1))]
    flat = pv.merge([pv.PolyData([(x, w, z[0]) for x, w in f], faces=[len(f), *range(len(f))])
                     for f in faces]).extract_surface(algorithm=None).triangulate().clean()
    return flat.extrude((0.0, 0.0, z[1] - z[0]), capping=True)


def _around(mc: HSSMomentConnection, at: Layout) -> tuple[list[Part], list[Part]]:
    """External diaphragms or through plates: (common pieces, those of the side of a beam)."""
    B, H = mc.B, mc.H
    fixed, side = [], []
    for plate, top in zip(mc.plates, (True, False), strict=True):
        z = _heights(mc, plate, top)
        reach, y, w = plate_reach(mc, at, plate), plate.width / 2, plate.weld_to_column
        if mc.detail is HSSDetail.THROUGH_PLATE:
            back = reach if mc.two_sided else 2 * w
            fixed.append(Part(_box(-H - back, reach, -y, y, *z), PLATE, 1.0, "placas pasantes"))
        else:
            fixed.append(Part(_ring(mc, plate, reach, z), PLATE, 1.0, "diafragmas"))
        for zf, up in ((z[1], 1.0), (z[0], -1.0)):  # fillets of the tube on both faces
            if mc.detail is HSSDetail.EXTERNAL_DIAPHRAGM and mc.diaphragm_weld_sides == 1 \
                    and (up > 0) != top:
                continue
            for s in (1.0, -1.0):
                fixed.append(Part(_fillet((-H, s * B / 2, zf), (0.0, s * B / 2, zf), (0, s, 0),
                                          (0, 0, up), w), WELD, 1.0, "soldaduras"))
                x = 0.0 if s > 0 else -H
                fixed.append(Part(_fillet((x, -B / 2, zf), (x, B / 2, zf), (s, 0, 0),
                                          (0, 0, up), w), WELD, 1.0, "soldaduras"))
        if mc.joint is BeamJoint.FILLET:
            side += _lap_welds(mc, at, plate, top, reach)
    return fixed, side


def _lap_welds(mc: HSSMomentConnection, at: Layout, plate: FlangePlate, top: bool,
               reach: float) -> list[Part]:
    """Fillets of a plate lapped over the beam flange: at the edges of the narrower one."""
    w, half = plate.weld_to_beam, mc.beam.bf / 2
    inside = plate.width / 2 <= half  # the plate rests on the flange, or the other way round
    up = 1.0 if top else -1.0
    y, way = min(plate.width / 2, half), (up if inside else -up)
    face = up * mc.beam.d / 2
    out = [_fillet((at.gap, s * y, face), (reach, s * y, face), (0, s, 0), (0, 0, way), w)
           for s in (1.0, -1.0)]
    if plate.transverse_weld:
        out.append(_fillet((reach, -y, face), (reach, y, face), (1, 0, 0), (0, 0, up), w))
    return [Part(m, WELD, 1.0, "soldaduras") for m in out]


def _internal(mc: HSSMomentConnection) -> list[Part]:
    """Plates inside the tube, in the plane of the beam flanges, and the fillets seen from
    outside the cut of the column."""
    t, B, H = mc.column.t, mc.B, mc.H
    out = []
    for plate, s in zip(mc.plates, (1.0, -1.0), strict=True):
        z, half, w = s * (mc.beam.d - mc.beam.tf) / 2, plate.thickness / 2, plate.weld_to_column
        out.append(Part(_box(-H + t, -t, -B / 2 + t, B / 2 - t, z - half, z + half), PLATE, 1.0,
                        "diafragmas"))
        for up in (1.0, -1.0) if w > 0 and mc.diaphragm_weld_sides == 2 else \
                (1.0,) if w > 0 else ():
            zf = z + up * half
            for e in (1.0, -1.0):
                y, x = e * (B / 2 - t), -t if e > 0 else -H + t
                out += [Part(_fillet((-H + t, y, zf), (-t, y, zf), (0, -e, 0), (0, 0, up), w),
                             WELD, 1.0, "soldaduras"),
                        Part(_fillet((x, -B / 2 + t, zf), (x, B / 2 - t, zf), (-e, 0, 0),
                                     (0, 0, up), w), WELD, 1.0, "soldaduras")]
    return out


def _tees(mc: HSSMomentConnection) -> list[Part]:
    t, half = mc.tee, mc.beam.d / 2
    out = []
    for s in (1.0, -1.0):
        y, center = t.length / 2, s * (half + t.tw / 2)
        out += [Part(_box(0.0, t.tf, -y, y, center - t.bf / 2, center + t.bf / 2), PLATE, 1.0,
                     "WT"),
                Part(_box(t.tf, t.d, -y, y, center - t.tw / 2, center + t.tw / 2), PLATE, 1.0,
                     "WT")]
        r = 2 * mc.column.t  # the flare-bevel welds sit in the corner of the tube
        for side in (1.0, -1.0):
            edge = side * mc.B / 2
            out.append(Part(_fillet((0.0, edge, center - t.bf / 2), (0.0, edge, center + t.bf / 2),
                                    (-1, 0, 0), (0, side, 0), min(r, 12.0)), WELD, 1.0,
                            "soldaduras"))
    return out


def _flange_bolts(mc: HSSMomentConnection, at: Layout) -> list[Part]:
    if mc.bolt is None or mc.rows < 1:
        return []
    r, d, tf = mc.bolt.diameter / 2, mc.beam.d, mc.beam.tf
    top, bottom = (mc.tee.tw,) * 2 if mc.tee is not None else (p.thickness for p in mc.plates)
    out = []
    for i in range(mc.rows):
        x = at.gap + mc.beam_lev + i * mc.spacing
        for y in (-mc.gage / 2, mc.gage / 2):
            for s, t in ((1.0, top), (-1.0, bottom)):
                z0, z1 = s * (d / 2 - tf), s * (d / 2 + t)
                out.append(_cyl((x, y, (z0 + z1) / 2), (0, 0, 1), r, abs(z1 - z0) + 2.4 * r))
                out += [_cyl((x, y, z + e * 0.6 * r), (0, 0, 1), 1.7 * r, 1.2 * r)
                        for z, e in ((z0, -s), (z1, s))]
    return [Part(m, BOLT, 1.0, "pernos") for m in out]


def _web(mc: HSSMomentConnection, at: Layout) -> list[Part]:
    w = mc.web
    if w is None:
        return []
    y0 = mc.beam.tw / 2
    y1 = y0 + w.thickness
    out = [Part(_box(0.0, at.web_bolts + w.leh, y0, y1, -w.length / 2, w.length / 2), PLATE, 1.0,
                "placa del alma")]
    for y, s in ((y0, -1.0), (y1, 1.0)):
        if s < 0 and at.gap < w.weld:  # the beam web is there
            continue
        out.append(Part(_fillet((0.0, y, -w.length / 2), (0.0, y, w.length / 2), (1, 0, 0),
                                (0, s, 0), w.weld), WELD, 1.0, "soldaduras"))
    r = w.bolt.diameter / 2
    for i in range(w.rows):
        z = w.length / 2 - w.lev - i * w.spacing
        out.append(Part(_cyl((at.web_bolts, (y1 - y0) / 2, z), (0, 1, 0), r,
                             w.thickness + mc.beam.tw + 2.4 * r), BOLT, 1.0, "pernos"))
        out += [Part(_cyl((at.web_bolts, y, z), (0, 1, 0), 1.7 * r, 1.2 * r), BOLT, 1.0, "pernos")
                for y in (y1 + 0.6 * r, -y0 - 0.6 * r)]
    return out


def _column(mc: HSSMomentConnection) -> list[Part]:
    B, H, t = mc.B, mc.H, mc.column.t
    half = max(1.5 * mc.beam.d, mc.beam.d / 2 + max(B, H))
    top = half
    if mc.end_distance is not None:
        top = min(half, mc.beam.d / 2 + mc.end_distance)
    levels = [(-half, top)]
    if mc.detail is HSSDetail.THROUGH_PLATE:  # the plates cut the tube
        lower, upper = _heights(mc, mc.plates[1], False), _heights(mc, mc.plates[0], True)
        levels = [(-half, lower[0]), (lower[1], upper[0]), (upper[1], max(top, upper[1] + t))]
    out = []
    for z in levels:
        out += [_box(-t, 0.0, -B / 2, B / 2, *z), _box(-H, -H + t, -B / 2, B / 2, *z),
                _box(-H + t, -t, B / 2 - t, B / 2, *z), _box(-H + t, -t, -B / 2, -B / 2 + t, *z)]
    if mc.detail is HSSDetail.INTERNAL_DIAPHRAGM:  # the side walls in glass, to see the plates
        return [Part(m, COLUMN, 0.25 if m.bounds[2] * m.bounds[3] > 0 else 1.0, "columna")
                for m in out]
    return [Part(m, COLUMN, 1.0, "columna") for m in out]


def _flange_welds(mc: HSSMomentConnection) -> list[Part]:
    """Beam flanges welded to the face: fillets on both faces, or a small CJP bead."""
    d, tf, y = mc.beam.d, mc.beam.tf, mc.beam.bf / 2
    w = mc.flange_weld or 0.35 * tf
    out = []
    for z0, z1 in ((d / 2 - tf, d / 2), (-d / 2, -d / 2 + tf)):
        faces = ((z1, 1.0), (z0, -1.0)) if mc.flange_weld > 0 else ((z1, 1.0),)
        out += [Part(_fillet((0.0, -y, z), (0.0, y, z), (1, 0, 0), (0, 0, up), w), WELD, 1.0,
                     "soldaduras") for z, up in faces]
    return out


def parts(mc: HSSMomentConnection, at: Layout) -> list[Part]:
    """Column, beam (two with ``two_sided``), plates or tees, welds and bolts."""
    fixed: list[Part] = _column(mc)
    side = [Part(m, STEEL, 1.0, "viga") for m in _beam(mc.beam, at.gap, 2.2 * mc.beam.d, 1.0)]
    if mc.detail in FLANGES_ON_THE_FACE:
        side += _flange_welds(mc)
        if mc.detail is HSSDetail.INTERNAL_DIAPHRAGM:
            fixed += _internal(mc)
    elif mc.detail is HSSDetail.WT:
        side += _tees(mc) + _flange_bolts(mc, at)
    else:
        around, front = _around(mc, at)
        fixed += around
        side += front
        if mc.joint is BeamJoint.BOLTED:
            side += _flange_bolts(mc, at)
    side += _web(mc, at)
    out = fixed + side
    if mc.two_sided:
        out += [Part(p.mesh.reflect((1, 0, 0), point=(-mc.H / 2, 0, 0)), p.color, p.opacity,
                     p.name) for p in side]
    return out


def draw(plotter, mc: HSSMomentConnection, at: Layout) -> None:
    for p in parts(mc, at):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)
        if p.name not in ("soldaduras", "pernos"):
            plotter.add_mesh(p.mesh.extract_feature_edges(feature_angle=40), color="#33404f",
                             line_width=1.0)


RESULT_COLORS = {1: COLUMN, 2: STEEL, 3: PLATE, 4: PLATE, 5: WELD}
"""Colour of each part of the CalculiX model (``hc_fem.PARTS``)."""


def draw_results(plotter, vtu, field: str = "von Mises", scale: float | None = None,
                 reset: bool = True, edges: bool = False) -> None:
    """One field of a solved connection (``hc_fem``) on its deformed shape."""
    from openfemconex import cb_scene

    cb_scene.draw_results(plotter, vtu, field,
                          cb_scene.RESULT_SCALE if scale is None else scale, reset, edges,
                          colors=RESULT_COLORS, view=isometric)


def render_figures(out, sides: list, *, errors: list[str] | None = None) -> dict:
    """Report figures of the CalculiX models (as in :mod:`cb_scene`)."""
    from openfemconex import cb_scene

    return cb_scene.render_figures(out, sides, errors=errors, draw=draw_results)
