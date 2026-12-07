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

from openfemconex.i18n import tr as _tr
from openfemconex.splice_end_plate import EndPlateSplice
from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _box

__all__ = ["RESULT_SCALE", "draw", "draw_results", "flange_bolts", "isometric", "parts",
           "render_figures", "web_bolts"]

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
    if isinstance(splice, (BeamSplice, WeldedBeamSplice, EndPlateSplice)):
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


def _butt_plate(splice) -> list[Part]:
    """Two columns of different depth fillet-welded to a butt plate between them, with
    the stiffeners on the shallower one."""
    from openconex.connections.splice.welded import butt_ribs

    from openfemconex.ep_scene import _prism

    bp = splice.butt
    left, right = _shapes(splice)
    t = bp.thickness
    reach = 1.5 * max(left.d, right.d)
    out = _member(left, -reach, -t / 2) + _member(right, t / 2, reach)
    out.append(Part(_box(-t / 2, t / 2, -bp.width / 2, bp.width / 2, -bp.depth / 2,
                         bp.depth / 2), PLATE, 1.0, "placa de tope"))
    for shape, sign, w in ((left, -1.0, bp.weld_lower), (right, 1.0, bp.weld_upper)):
        x0, x1 = sign * t / 2, sign * (t / 2 + w)
        d, bf = shape.d, shape.bf
        for zs in (1.0, -1.0):  # around the outer face and the tips of each flange
            out.append(Part(_box(x0, x1, -bf / 2 - w, bf / 2 + w, zs * d / 2,
                                 zs * (d / 2 + w)), WELD, 1.0, "soldaduras"))
            for ys in (1.0, -1.0):
                out.append(Part(_box(x0, x1, ys * bf / 2, ys * (bf / 2 + w),
                                     zs * (d / 2 - shape.tf), zs * d / 2), WELD, 1.0,
                                "soldaduras"))
    for rib in butt_ribs(splice):
        sign = 1.0 if rib.upper else -1.0
        ts = bp.stiffeners.thickness
        x0, z0 = sign * t / 2, rib.z
        pts = [(x0, z0), (x0, z0 + rib.sign * rib.height), (x0 + sign * rib.length, z0)]
        out.append(Part(_prism(pts, rib.y - ts / 2, rib.y + ts / 2), PLATE, 1.0,
                        "atiezadores"))
    if splice.web is not None:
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


def _end_plates(splice: EndPlateSplice) -> list[Part]:
    """Two end plates bolted to each other at x = 0, each welded to its beam."""
    import math

    from openconex.connections.moment.end_plate import STIFFENED_EXTENSION

    from openfemconex.ep_scene import _prism, bolt_rows, plate_height

    beam, ep = splice.beam, splice.end_plate
    t, db = ep.thickness, ep.bolt.diameter
    reach = 1.5 * beam.d
    top, bottom = plate_height(beam, ep)
    out = _member(beam, -reach, -t) + _member(beam, t, reach)
    for x0, x1 in ((-t, 0.0), (0.0, t)):
        out.append(Part(_box(x0, x1, -ep.width / 2, ep.width / 2, bottom, top), PLATE, 1.0,
                        "placas de extremo"))
    if ep.layout in STIFFENED_EXTENSION:
        ts = ep.stiffener_thickness or beam.tw
        for sign in (-1.0, 1.0):
            for zs, edge in ((1.0, top), (-1.0, -bottom)):
                h = edge - beam.d / 2
                if h <= 13.0:  # the 1/2 in of a plate that is not extended on this side
                    continue
                length = h / math.tan(math.radians(30))
                xs = sign * t
                pts = [(xs, zs * beam.d / 2), (xs, zs * abs(edge)),
                       (xs + sign * length, zs * beam.d / 2)]
                out.append(Part(_prism(pts, -ts / 2, ts / 2), PLATE, 1.0,
                                "placas de extremo"))
    for z in bolt_rows(beam, ep):
        for y in (-ep.gage / 2, ep.gage / 2):
            out.append(Part(_rod((0.0, y, z), (1, 0, 0), 2 * t + 1.2 * db, db / 2), BOLT, 1.0,
                            "pernos"))
            for xn in (-t - 0.45 * db, t + 0.45 * db):
                out.append(Part(_rod((xn, y, z), (1, 0, 0), 0.9 * db, 0.85 * db, 6), BOLT,
                                1.0, "pernos"))
    return out


def parts(splice) -> list[Part]:
    """Meshes of the two members, the fillers, the splice plates, the welds and the
    bolts."""
    if isinstance(splice, EndPlateSplice):
        return _end_plates(splice)
    if isinstance(splice, WeldedBeamSplice):
        out = _groove(splice) if splice.joint == "cjp" else _welded_plates(splice)
    elif isinstance(splice, WeldedColumnSplice) and splice.joint == "butt_plate":
        out = _butt_plate(splice)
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


# ------------------------------------------------------------------ CalculiX results
RESULT_SCALE = 10.0
"""Default magnification of the displacements in the result pictures (the slip of the
bolts is a fraction of a millimetre)."""
PART_COLORS = {1: STEEL, 2: STEEL, 3: PLATE, 4: PLATE, 5: PLATE}
"""Colours of the parts of the .vtu (``splice_fem``: members, flange and web plates)."""


def draw_results(plotter, vtu, splice=None, field: str = "von Mises",
                 scale: float = RESULT_SCALE, reset: bool = True,
                 edges: bool = False, whole: bool = False) -> None:
    """One field of a solved splice (``splice_fem``) on its deformed shape
    (displacements × ``scale``). ``field`` is a key of ``scenes.FIELDS``; ``"Modelo"``
    draws the parts in colour (with ``edges``, the mesh). Only the splice zone (the
    members are elastic past it), unless ``whole``."""
    import numpy as np
    import pyvista as pv

    from openfemconex.scenes import FIELDS

    grid = pv.read(str(vtu))
    if not whole and "near" in grid.cell_data:
        grid = grid.extract_cells(np.nonzero(grid.cell_data["near"])[0])
    if field == "Modelo":
        for part, colour in PART_COLORS.items():
            piece = grid.threshold((part - 0.5, part + 0.5), scalars="part")
            if piece.n_cells:
                plotter.add_mesh(piece, color=colour, show_edges=edges,
                                 edge_color="#404040", line_width=0.5)
    else:
        name, title, cmap = FIELDS[field]
        if "U" in grid.point_data and scale:
            grid = grid.warp_by_vector("U", factor=scale)
        if name == "U":
            grid.point_data["|U|"] = np.linalg.norm(grid.point_data["U"], axis=1)
            name = "|U|"
        plotter.add_mesh(grid, scalars=name, cmap=cmap, show_edges=False,
                         scalar_bar_args={"title": _tr(title), "color": "black", "vertical": True,
                                          "position_x": 0.86, "position_y": 0.15})
    if reset:
        isometric(plotter)


def render_figures(out, sides: list, splice=None, *, scale: float = RESULT_SCALE,
                   size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``splice_fem.FemSide`` with a .vtu): under
    ``""`` the model and its mesh, under each .vtu file name the von Mises stress, the
    plastic strain and the displacements. Without PyVista or OpenGL it returns what it
    could draw."""
    from pathlib import Path

    from openfemconex.i18n import tr
    from openfemconex.scenes import FIELDS, _save_trimmed

    try:
        import pyvista as pv
    except ImportError as exc:
        if errors is not None:
            errors.append(f"PyVista: {exc}")
        return {}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    figures: dict[str, list[tuple[str, str]]] = {}

    def shot(name: str, field: str, vtu, edges: bool = False) -> str:
        plotter = pv.Plotter(off_screen=True, window_size=list(size))
        try:
            plotter.set_background("white")
            draw_results(plotter, vtu, splice, field, scale, edges=edges)
            _save_trimmed(plotter.screenshot(None, return_img=True), out / name)
        finally:
            plotter.close()
        return name

    solved = [s for s in sides if s.vtu is not None and Path(s.vtu).exists()]
    try:
        if solved:
            first = solved[0].vtu
            figures[""] = [
                (tr("Modelo de elementos finitos (vista isométrica)"),
                 shot("fem_modelo.png", "Modelo", first)),
                (tr("Malla de elementos finitos (vista isométrica)"),
                 shot("fem_malla.png", "Modelo", first, True))]
        for side in solved:
            vtu, r = Path(side.vtu), side.results
            stem = "fem_" + "".join(ch if ch.isalnum() else "_" for ch in vtu.stem)
            entries = [
                ("von Mises", tr("Esfuerzo de von Mises (deformada × {s})", s=f"{scale:g}")),
                ("Deformación plástica", tr(
                    "Deformación plástica equivalente: máx. {p} % en las cubreplacas, {b} % "
                    "en los miembros", p=f"{100 * r.plate_peeq:.2f}",
                    b=f"{100 * r.member_peeq:.2f}")),
                ("Desplazamiento", tr("Desplazamiento total (deformada × {s})",
                                      s=f"{scale:g}"))]
            figures[vtu.name] = [
                (caption, shot(f"{stem}_{FIELDS[field][0]}.png", field, vtu))
                for field, caption in entries]
    except Exception as exc:  # no OpenGL context: the report goes without (some) figures
        if errors is not None:
            errors.append(f"{type(exc).__name__}: {exc}")
    return figures
