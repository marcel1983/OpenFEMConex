# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a beam or column splice (PyVista meshes, no solver).

The splice is built with the member along x (the gap centred at x = 0), the web in
the plane y = 0 and the flanges at ±z; a column splice is then turned so that its
axis is vertical, the upper column (x > 0 before turning) on top. Units: mm.
"""

from __future__ import annotations

from openconex.connections.splice.splice import BeamSplice, ColumnSplice
from openconex.connections.splice.welded import WeldedBeamSplice, WeldedColumnSplice

from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _box

__all__ = ["draw", "flange_bolts", "isometric", "parts", "web_bolts"]

FILLER = "#c9a86a"
WELD = "#e8a33a"


def _member(shape, x0: float, x1: float) -> list[Part]:
    d, bf, tf, tw = shape.d, shape.bf, shape.tf, shape.tw
    return [Part(_box(x0, x1, -bf / 2, bf / 2, d / 2 - tf, d / 2), STEEL, 1.0, "miembro"),
            Part(_box(x0, x1, -bf / 2, bf / 2, -d / 2, -d / 2 + tf), STEEL, 1.0, "miembro"),
            Part(_box(x0, x1, -tw / 2, tw / 2, -d / 2 + tf, d / 2 - tf), STEEL, 1.0,
                 "miembro")]


def _shapes(splice):
    """(shape at x < 0, shape at x > 0)."""
    if isinstance(splice, (BeamSplice, WeldedBeamSplice)):
        return splice.beam, splice.beam
    return splice.lower, splice.upper


def _gap(splice) -> float:
    if isinstance(splice, WeldedBeamSplice):
        return splice.gap if splice.joint == "plates" else 0.0
    return splice.gap


def _column(splice) -> bool:
    return isinstance(splice, (ColumnSplice, WeldedColumnSplice))


def flange_bolts(splice) -> list[tuple[float, float]]:
    """(x, y) of the bolts of one flange, both sides of the gap (only the upper column of
    a splice welded to the lower one; none in a welded beam or a groove-welded column)."""
    fl = getattr(splice, "flange", None)
    if fl is None:
        return []
    g = splice.gap
    sides = (1.0,) if isinstance(splice, WeldedColumnSplice) else (-1.0, 1.0)
    xs = [g / 2 + fl.lev_member + i * fl.spacing for i in range(fl.rows)]
    return [(s * x, y) for s in sides for x in xs for y in (-fl.gage / 2, fl.gage / 2)]


def web_bolts(splice) -> list[tuple[float, float]]:
    """(x, z) of the web bolts, both sides of the gap."""
    w = getattr(splice, "web", None)
    if w is None:
        return []
    g = _gap(splice)
    xs = [g / 2 + w.lev_member + j * w.column_spacing for j in range(w.columns)]
    z0 = (w.rows - 1) * w.spacing / 2
    zs = [z0 - i * w.spacing for i in range(w.rows)]
    return [(s * x, z) for s in (-1.0, 1.0) for x in xs for z in zs]


def _rod(center, direction, length, radius, resolution=20):
    import pyvista as pv

    return pv.Cylinder(center=center, direction=direction, radius=radius, height=length,
                       resolution=resolution)


def _groove(splice) -> list[Part]:
    """Two members butt-welded: the weld as a thin band at x = 0."""
    left, right = _shapes(splice)
    reach = 1.5 * max(left.d, right.d)
    out = _member(left, -reach, 0.0) + _member(right, 0.0, reach)
    d, bf = min(left.d, right.d), min(left.bf, right.bf)
    tf, tw = min(left.tf, right.tf), min(left.tw, right.tw)
    band, out_of = max(12.0, tf), 4.0
    for zs in (1.0, -1.0):
        out.append(Part(_box(-band / 2, band / 2, -bf / 2 - out_of, bf / 2 + out_of,
                             zs * (d / 2 - tf - out_of), zs * (d / 2 + out_of)), WELD, 1.0,
                        "soldaduras"))
    web_weld = not isinstance(splice, WeldedColumnSplice) or splice.joint == "cjp" or \
        splice.web_throat > 0
    if web_weld:
        hole = splice.access_hole.height if isinstance(splice, WeldedBeamSplice) else 0.0
        z = d / 2 - tf - hole
        out.append(Part(_box(-band / 2, band / 2, -tw / 2 - out_of, tw / 2 + out_of, -z, z),
                        WELD, 1.0, "soldaduras"))
    if isinstance(splice, WeldedColumnSplice) and splice.web is not None:
        out += _web_parts(splice, left, right)
    return out


def _fillets(x0: float, x1: float, y_edges, z0: float, z1: float, size: float) -> list[Part]:
    """Fillet weld beads along x at the plate edges ``y_edges`` (sign gives the side)."""
    out = []
    for y, sign in y_edges:
        out.append(Part(_box(x0, x1, y, y + sign * size, z0, z1), WELD, 1.0, "soldaduras"))
    return out


def _web_parts(splice, left, right) -> list[Part]:
    w, g = splice.web, _gap(splice)
    out = []
    tw = min(left.tw, right.tw)
    for ys in (1.0, -1.0):
        out.append(Part(_box(-g / 2 - w.length, g / 2 + w.length, ys * tw / 2,
                             ys * (tw / 2 + w.thickness), -w.height / 2, w.height / 2),
                        PLATE, 1.0, "cubreplacas"))
    wb = w.bolt.diameter
    span = tw / 2 + w.thickness + 0.6 * wb
    for x, z in web_bolts(splice):
        out.append(Part(_rod((x, 0, z), (0, 1, 0), 2 * span, wb / 2), BOLT, 1.0, "pernos"))
        for yn in (span, -span):
            out.append(Part(_rod((x, yn, z), (0, 1, 0), 0.9 * wb, 0.85 * wb, 6), BOLT, 1.0,
                            "pernos"))
    return out


def _welded_plates(splice: WeldedBeamSplice) -> list[Part]:
    """Beam with flange plates fillet-welded on both sides and bolted web plates."""
    beam, g, p = splice.beam, splice.gap, splice.plate
    wd = p.weld
    L = wd.setback + wd.length
    reach = max(beam.d, g / 2 + L + beam.d)
    out = _member(beam, -reach, -g / 2) + _member(beam, g / 2, reach)
    half, t = beam.d / 2, p.thickness
    for zs in (1.0, -1.0):
        z0, z1 = zs * half, zs * (half + t)
        out.append(Part(_box(-g / 2 - L, g / 2 + L, -p.width / 2, p.width / 2, z0, z1), PLATE,
                        1.0, "cubreplacas"))
        for sign in (-1.0, 1.0):
            x0, x1 = sorted((sign * (g / 2 + wd.setback), sign * (g / 2 + L)))
            out += _fillets(x0, x1, ((p.width / 2, 1.0), (-p.width / 2, -1.0)), z0, z1,
                            wd.size)
            if wd.transverse:
                xe = sign * (g / 2 + L)
                out.append(Part(_box(min(xe, xe + sign * wd.size), max(xe, xe + sign * wd.size),
                                     -p.width / 2, p.width / 2, z0, z1), WELD, 1.0,
                                "soldaduras"))
    return out + _web_parts(splice, beam, beam)


def parts(splice) -> list[Part]:
    """Meshes of the two members, the fillers, the splice plates, the welds and the
    bolts."""
    if isinstance(splice, WeldedBeamSplice):
        out = _groove(splice) if splice.joint == "cjp" else _welded_plates(splice)
    elif isinstance(splice, WeldedColumnSplice) and splice.joint != "shop_welded":
        out = _groove(splice)
    else:
        out = _bolted(splice)
    if _column(splice):
        for p in out:
            p.mesh.rotate_y(-90, inplace=True)
    return out


def _bolted(splice) -> list[Part]:
    """Bolted flange plates (or welded to the lower column, ``shop_welded``)."""
    left, right = _shapes(splice)
    fl, g = splice.flange, splice.gap
    L = fl.length
    reach = max(left.d, right.d, g / 2 + L + 1.0 * max(left.d, right.d))
    out = _member(left, -reach, -g / 2) + _member(right, g / 2, reach)
    half = max(left.d, right.d) / 2
    t = fl.thickness
    db = fl.bolt.diameter
    shop = isinstance(splice, WeldedColumnSplice)
    L_low = max(L, splice.weld.setback + splice.weld.length) if shop else L
    # fillers on the shallower member: from its flange to the plate
    for shape, sign in ((left, -1.0), (right, 1.0)):
        filler = half - shape.d / 2
        if filler > 0.5:
            x0, x1 = sign * g / 2, sign * (g / 2 + L)
            for zs in (1.0, -1.0):
                out.append(Part(_box(x0, x1, -fl.width / 2, fl.width / 2, zs * shape.d / 2,
                                     zs * half), FILLER, 1.0, "rellenos"))
    for zs in (1.0, -1.0):
        out.append(Part(_box(-g / 2 - L_low, g / 2 + L, -fl.width / 2, fl.width / 2,
                             zs * half, zs * (half + t)), PLATE, 1.0, "cubreplacas"))
        if fl.inner:
            for shape, sign in ((left, -1.0), (right, 1.0)):
                z_in = shape.d / 2 - shape.tf
                for ys in (1.0, -1.0):
                    yc = ys * fl.gage / 2
                    out.append(Part(_box(sign * g / 2, sign * (g / 2 + L),
                                         yc - fl.inner_width / 2, yc + fl.inner_width / 2,
                                         zs * z_in, zs * (z_in - fl.inner_thickness)),
                                    PLATE, 1.0, "cubreplacas"))
    if shop:
        wd = splice.weld
        x0, x1 = -g / 2 - wd.setback - wd.length, -g / 2 - wd.setback
        for zs in (1.0, -1.0):
            z0, z1 = zs * half, zs * (half + t)
            out += _fillets(x0, x1, ((fl.width / 2, 1.0), (-fl.width / 2, -1.0)), z0, z1,
                            wd.size)
            if wd.transverse:
                out.append(Part(_box(-g / 2 - L_low - wd.size, -g / 2 - L_low, -fl.width / 2,
                                     fl.width / 2, z0, z1), WELD, 1.0, "soldaduras"))
    # flange bolts: through the plate, the filler, the flange and the inner plate
    for x, y in flange_bolts(splice):
        shape = left if x < 0 else right
        inner = fl.inner_thickness if fl.inner else 0.0
        for zs in (1.0, -1.0):
            z_out = zs * (half + t + 0.6 * db)
            z_in = zs * (shape.d / 2 - shape.tf - inner - 0.6 * db)
            out.append(Part(_rod((x, y, (z_out + z_in) / 2), (0, 0, 1), abs(z_out - z_in),
                                 db / 2), BOLT, 1.0, "pernos"))
            for zn in (z_out, z_in):
                out.append(Part(_rod((x, y, zn), (0, 0, 1), 0.9 * db, 0.85 * db, 6), BOLT,
                                1.0, "pernos"))
    if splice.web is not None:
        out += _web_parts(splice, left, right)
    return out


def draw(plotter, splice) -> None:
    for p in parts(splice):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)


def isometric(plotter) -> None:
    plotter.camera_position = "iso"
    plotter.camera.azimuth = 30
    plotter.camera.elevation = 15
    plotter.reset_camera()
