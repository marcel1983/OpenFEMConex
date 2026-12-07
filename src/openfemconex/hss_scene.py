# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of the splice of round, rectangular or square HSS (PyVista meshes, no
solver).

Axes of the joint (those of :class:`openconex.connections.splice.hss.HSSForces`): x
along the member (the joint at x = 0, tube A at x < 0 and tube B at x > 0), y along the
width B and z along the depth H. Corner radii are not drawn. Units: mm.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.splice.hss import (
    HSSSplice,
    HSSSpliceKind,
    Rib,
    bolt_positions,
    side_bolt_positions,
    side_filler,
    stiffener_layout,
)
from openconex.core.model import HSSKind, HSSShape

from openfemconex.i18n import tr as _tr
from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _box

__all__ = ["TUBE_LENGTH", "bolt_points", "draw", "isometric", "parts", "scene_data"]

TUBE_LENGTH = 2.0
"""Length of each tube drawn, in tube depths."""
WELD = "#c0603a"


def bolt_points(conn: HSSSplice) -> list[tuple[float, float]]:
    """(y, z) of the bolts (flanges only)."""
    return bolt_positions(conn) if conn.kind.flange else []


def _tube(t: HSSShape, x0: float, x1: float, name: str) -> list[Part]:
    import pyvista as pv

    if t.kind is HSSKind.ROUND:
        r = t.d / 2
        mesh = pv.CylinderStructured(radius=[r - t.t, r], height=abs(x1 - x0),
                                     center=((x0 + x1) / 2, 0.0, 0.0),
                                     direction=(1.0, 0.0, 0.0), theta_resolution=48,
                                     z_resolution=2)
        return [Part(mesh, STEEL, 1.0, name)]
    B, H, w = t.bf, t.d, t.t
    return [Part(_box(x0, x1, -B / 2, B / 2, H / 2 - w, H / 2), STEEL, 1.0, name),
            Part(_box(x0, x1, -B / 2, B / 2, -H / 2, -H / 2 + w), STEEL, 1.0, name),
            Part(_box(x0, x1, B / 2 - w, B / 2, -H / 2 + w, H / 2 - w), STEEL, 1.0, name),
            Part(_box(x0, x1, -B / 2, -B / 2 + w, -H / 2 + w, H / 2 - w), STEEL, 1.0, name)]


def _bigger(t: HSSShape, w: float) -> HSSShape:
    """The outline of the weld cap: the tube grown by ``w`` outside."""
    width = None if t.width is None else t.width + 2 * w
    return t.model_copy(update={"d": t.d + 2 * w, "width": width, "t": t.t + w})


def _plate(x0: float, x1: float, width: float, depth: float, rnd: bool, name: str) -> Part:
    import pyvista as pv

    if rnd:
        mesh = pv.Cylinder(center=((x0 + x1) / 2, 0.0, 0.0), direction=(1.0, 0.0, 0.0),
                           radius=width / 2, height=abs(x1 - x0), resolution=64)
        return Part(mesh, PLATE, 1.0, name)
    return Part(_box(x0, x1, -width / 2, width / 2, -depth / 2, depth / 2), PLATE, 1.0, name)


def _rib(rib: Rib, face: float, sign: float, ts: float) -> Part:
    """A triangular stiffener: its root on the tube face at (y, z), its base on the plate
    face x = ``face`` and its tip along the tube (``sign`` the side of the tube)."""
    import numpy as np
    import pyvista as pv

    ny, nz = -rib.uz, rib.uy
    y0, z0 = rib.y - ny * ts / 2, rib.z - nz * ts / 2
    pts = np.array([[face, y0, z0],
                    [face, y0 + rib.uy * rib.height, z0 + rib.uz * rib.height],
                    [face + sign * rib.length, y0, z0]])
    tri = pv.PolyData(pts, faces=[3, 0, 1, 2])
    return Part(tri.extrude((0.0, ny * ts, nz * ts), capping=True), PLATE, 1.0,
                "atiezadores")


def _ribs(conn: HSSSplice, face_a: float, face_b: float) -> list[Part]:
    joint = conn.flange if conn.kind.flange else conn.butt
    st = getattr(joint, "stiffeners", None)
    if st is None:
        return []
    return [_rib(r, face_a if r.side == "a" else face_b, -1.0 if r.side == "a" else 1.0,
                 st.thickness) for r in stiffener_layout(conn)]


def parts(conn: HSSSplice) -> list[Part]:
    """Tubes, plates, stiffeners and bolts."""
    import pyvista as pv

    a, b = conn.tube_a, conn.tube_b
    rnd = a.kind is HSSKind.ROUND
    L = TUBE_LENGTH * max(a.d, b.d)
    out: list[Part] = []
    k = conn.kind
    if k.flange:
        f = conn.flange
        assert f is not None
        ta, tb = f.plate_a.thickness, f.plate_b.thickness
        out += _tube(a, -ta - L, -ta, "tubo A") + _tube(b, tb, tb + L, "tubo B")
        out.append(_plate(-ta, 0.0, f.width, f.depth, rnd, "brida A"))
        out.append(_plate(0.0, tb, f.width, f.depth, rnd, "brida B"))
        out += _ribs(conn, -ta, tb)
        d = f.bolt.diameter
        length = ta + tb + 2 * d
        for y, z in bolt_points(conn):
            out.append(Part(pv.Cylinder(center=((tb - ta) / 2, y, z), direction=(1, 0, 0),
                                        radius=d / 2, height=length, resolution=16), BOLT,
                            1.0, "pernos"))
    elif k is HSSSpliceKind.GROOVE:
        out += _tube(a, -L, 0.0, "tubo A") + _tube(b, 0.0, L, "tubo B")
        w = 0.8 * max(a.t, b.t)
        out += [Part(p.mesh, WELD, 1.0, "soldadura")
                for p in _tube(_bigger(a, w), -w, w, "soldadura")]
    elif k is HSSSpliceKind.BUTT_PLATE:
        p = conn.butt
        assert p is not None
        tp = p.plate.thickness
        out += _tube(a, -tp / 2 - L, -tp / 2, "tubo A") + _tube(b, tp / 2, tp / 2 + L,
                                                                 "tubo B")
        out.append(_plate(-tp / 2, tp / 2, p.width, p.depth, rnd, "placa de tope"))
        out += _ribs(conn, -tp / 2, tp / 2)
    elif k is HSSSpliceKind.SIDE_PLATES:
        out += _side_parts(conn, L)
    else:
        tp = conn.through
        assert tp is not None
        g = tp.gap / 2
        out += _tube(a, -g - L, -g, "tubo A") + _tube(b, g, g + L, "tubo B")
        x0, x1 = -g - tp.weld_length, g + tp.weld_length
        t = tp.plate.thickness
        out.append(Part(_box(x0, x1, -tp.width / 2, tp.width / 2, -t / 2, t / 2), PLATE, 1.0,
                        "placa pasante"))
        if tp.cross_width > 0:
            out.append(Part(_box(x0, x1, -t / 2, t / 2, -tp.cross_width / 2,
                                 tp.cross_width / 2), PLATE, 1.0, "placa pasante"))
    return out


def _side_parts(conn: HSSSplice, L: float) -> list[Part]:
    """Tubes, side plates, fillers and bolts of S-1 (through bolts across the tube, blind
    bolts as short studs through one wall)."""
    import pyvista as pv

    sp = conn.side
    assert sp is not None
    a, b = conn.tube_a, conn.tube_b
    g = sp.gap / 2
    out = _tube(a, -g - L, -g, "tubo A") + _tube(b, g, g + L, "tubo B")
    B, H = max(a.bf, b.bf), max(a.d, b.d)
    d = sp.bolt.diameter
    for p, pl in (("z", sp.plates_z), ("y", sp.plates_y)):
        if pl is None:
            continue
        t, w, half = pl.plate.thickness, pl.width, g + pl.length / 2
        face = (H if p == "z" else B) / 2
        for sg in (1, -1):
            lo, hi = sorted((sg * face, sg * (face + t)))
            box = (_box(-half, half, -w / 2, w / 2, lo, hi) if p == "z"
                   else _box(-half, half, lo, hi, -w / 2, w / 2))
            out.append(Part(box, PLATE, 1.0, "cubreplacas"))
            for side, x0, x1, tube in (("a", -half, -g, a), ("b", g, half, b)):
                tf = side_filler(conn, p, side)
                if tf <= 0:
                    continue
                own = (tube.d if p == "z" else tube.bf) / 2
                lo, hi = sorted((sg * own, sg * face))
                box = (_box(x0, x1, -w / 2, w / 2, lo, hi) if p == "z"
                       else _box(x0, x1, lo, hi, -w / 2, w / 2))
                out.append(Part(box, PLATE, 1.0, "rellenos"))
        through = sp.blind is None
        for x, u in side_bolt_positions(conn, p):
            for xs in (x, -x):
                if through:
                    length = 2 * (face + t) + 2 * d
                    centers = [(xs, u, 0.0) if p == "z" else (xs, 0.0, u)]
                else:
                    length = t + 3 * max(a.t, b.t) + d
                    centers = [(xs, u, sg * (face + t / 2)) if p == "z" else
                               (xs, sg * (face + t / 2), u) for sg in (1, -1)]
                for c in centers:
                    out.append(Part(pv.Cylinder(center=c, direction=(0, 0, 1) if p == "z"
                                                else (0, 1, 0), radius=d / 2, height=length,
                                                resolution=16), BOLT, 1.0, "pernos"))
    return out


def draw(plotter, conn: HSSSplice) -> None:
    for p in parts(conn):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)


def isometric(plotter) -> None:
    """From the side and above, so the joint and the bolts show."""
    plotter.view_xz()
    plotter.camera.azimuth = -35
    plotter.camera.elevation = 25
    plotter.reset_camera()
    plotter.camera.zoom(1.2)


def scene_data(data: dict[str, Any], units) -> HSSSplice:
    """The model of a project entry."""
    from openfemconex import hss_splice_project as hp

    return hp.build(data, units)


# ------------------------------------------------------------------------- results
RESULT_SCALE = 20.0
"""Default magnification of the displacements in the result pictures."""
PART_COLORS = {1: STEEL, 2: STEEL, 3: PLATE, 4: PLATE, 5: PLATE}
"""Colours of the parts of the .vtu (``hss_fem``: tubes A and B, plates A and B)."""


def draw_results(plotter, vtu, field: str = "von Mises", scale: float = RESULT_SCALE,
                 reset: bool = True, edges: bool = False, whole: bool = False) -> None:
    """One field of a solved HSS splice (``hss_fem``) on its deformed shape
    (displacements × ``scale``). ``field`` is a key of ``scenes.FIELDS``; ``"Modelo"``
    draws the parts in colour (with ``edges``, the mesh). Only the joint zone (the tubes
    are elastic past it), unless ``whole``."""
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


def render_figures(out, sides: list, *, scale: float = RESULT_SCALE,
                   size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``hss_fem.FemSide`` with a .vtu): under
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
            draw_results(plotter, vtu, field, scale, edges=edges)
            _save_trimmed(plotter.screenshot(None, return_img=True), out / name)
        finally:
            plotter.close()
        return name

    solved = [s for s in sides if s.vtu is not None and Path(s.vtu).exists()]
    try:
        if solved:
            first = solved[0].vtu
            figures[""] = [
                (tr("Modelo de elementos finitos"), shot("fem_modelo.png", "Modelo", first)),
                (tr("Malla de elementos finitos"), shot("fem_malla.png", "Modelo", first,
                                                        True))]
        for side in solved:
            vtu, r = Path(side.vtu), side.results
            stem = "fem_" + "".join(ch if ch.isalnum() else "_" for ch in vtu.stem)
            plastic = tr("Deformación plástica equivalente: máx. {m} % en los tubos, {e} % "
                         "en las placas", m=f"{100 * r.peeq['tubes']:.2f}",
                         e=f"{100 * r.peeq['plates']:.2f}")
            entries = [
                ("von Mises", tr("Esfuerzo de von Mises (deformada × {s})", s=f"{scale:g}")),
                ("Deformación plástica", plastic),
                ("Desplazamiento", tr("Desplazamiento total (deformada × {s})",
                                      s=f"{scale:g}"))]
            figures[vtu.name] = [
                (caption, shot(f"{stem}_{FIELDS[field][0]}.png", field, vtu))
                for field, caption in entries]
    except Exception as exc:  # no OpenGL context: the report goes without (some) figures
        if errors is not None:
            errors.append(f"{type(exc).__name__}: {exc}")
    return figures
