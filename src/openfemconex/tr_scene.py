# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of the truss support on an HSS or W column (PyVista meshes, no solver).

Axes of the joint: the faying surface of the two plates is the plane x = 0, the column
behind it (x < 0) and the truss in front (x > 0); z up from the bolt-group centroid
and y across the plates. Each member is drawn as a bar of its depth and width from
its work point along its angle, so the picture shows the layout, not the exact shape
of the sections. Units: mm.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.truss.support import TrussSupport

from openfemconex.i18n import tr as _tr
from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _box

__all__ = ["MEMBER_LENGTH", "bolt_points", "draw", "draw_results", "isometric", "parts",
           "render_figures", "results_view", "stiffener_levels"]

WELD = "#e8a33a"
MEMBER_LENGTH = 1500.0
"""Length of each member drawn from its work point."""
MEMBER_COLORS = {"top_chord": "#6f8fb3", "bottom_chord": "#6f8fb3", "diagonal": "#8fae6f",
                 "vertical": "#b39a6f"}


def bolt_points(conn: TrussSupport) -> list[tuple[float, float]]:
    """(y, z) of every bolt."""
    lay = conn.bolts
    return [(y, z) for z in lay.row_z() for y in (lay.column_y() if lay.columns > 1
                                                    else [0.0])]


def stiffener_levels(conn: TrussSupport) -> list[float]:
    """z of the stiffeners: between the bolt rows and half a pitch beyond the end rows,
    so every bolt has a stiffener above and below (an end stiffener that would fall off
    the column plate goes at its edge)."""
    rows = conn.bolts.row_z()
    if len(rows) < 2:
        levels = [rows[0] - conn.bolts.pitch / 2, rows[0] + conn.bolts.pitch / 2]
    else:
        half = conn.bolts.pitch / 2
        levels = [rows[0] - half] + [z + half for z in rows]
    # the end stiffeners stay on the column plate (at its edge when half a pitch is more)
    cp, st = conn.column_plate, getattr(conn.column, "stiffener", None)
    t = st.thickness / 2 if st is not None else 0.0
    return [min(max(z, -cp.bottom + t), cp.top - t) for z in levels]


def _triangle_prism(points, thickness: float):
    import numpy as np
    import pyvista as pv

    face = pv.PolyData(np.array(points, dtype=float), faces=[3, 0, 1, 2])
    return face.extrude((0.0, 0.0, thickness), capping=True)


def _column(conn: TrussSupport) -> list[Part]:
    col, cp = conn.column, conn.column_plate
    if conn.is_w:  # the near flange is the plate the bolts go through (face at x = 0)
        s = col.shape
        z0, z1 = -conn.truss_plate.bottom - 600.0, conn.truss_plate.top + 600.0
        return [Part(_box(-s.tf, 0.0, -s.bf / 2, s.bf / 2, z0, z1), STEEL, 1.0, "columna"),
                Part(_box(-s.d + s.tf, -s.tf, -s.tw / 2, s.tw / 2, z0, z1), STEEL, 1.0,
                     "columna"),
                Part(_box(-s.d, -s.d + s.tf, -s.bf / 2, s.bf / 2, z0, z1), STEEL, 1.0,
                     "columna")]
    x1 = -cp.thickness
    x0 = x1 - col.H
    z0, z1 = -cp.bottom - 600.0, cp.top + 600.0
    B, t = col.B, col.t
    return [Part(_box(x0, x1, -B / 2, -B / 2 + t, z0, z1), STEEL, 1.0, "columna"),
            Part(_box(x0, x1, B / 2 - t, B / 2, z0, z1), STEEL, 1.0, "columna"),
            Part(_box(x1 - t, x1, -B / 2, B / 2, z0, z1), STEEL, 1.0, "columna"),
            Part(_box(x0, x0 + t, -B / 2, B / 2, z0, z1), STEEL, 1.0, "columna")]


def _member(geometry, x0: float) -> Part:
    import pyvista as pv

    d, w = geometry.depth, geometry.width
    bar = pv.Box(bounds=(0.0, MEMBER_LENGTH, -w / 2, w / 2, -d / 2, d / 2))
    bar = bar.rotate_y(-geometry.angle, point=(0.0, 0.0, 0.0), inplace=False)
    bar = bar.translate((x0 + geometry.x, 0.0, geometry.z), inplace=False)
    return Part(bar, MEMBER_COLORS.get(geometry.role, STEEL), 1.0, "barras")


def parts(conn: TrussSupport, geometry: list | None = None) -> list[Part]:
    """Column, the two plates, bolts, stiffeners and the members (``geometry``:
    ``truss_project.member_geometry``)."""
    import pyvista as pv

    cp, tp = conn.column_plate, conn.truss_plate
    out = _column(conn)
    if not conn.is_w:
        out.append(Part(_box(-cp.thickness, 0.0, -cp.width / 2, cp.width / 2, -cp.bottom,
                             cp.top), PLATE, 1.0, "placa de columna"))
    out.append(Part(_box(0.0, tp.thickness, -tp.width / 2, tp.width / 2, -tp.bottom, tp.top),
                    PLATE, 1.0, "placa de armadura"))
    d = conn.bolts.bolt.diameter
    length = cp.thickness + tp.thickness + 2 * d
    for y, z in bolt_points(conn):
        out.append(Part(pv.Cylinder(center=((tp.thickness - cp.thickness) / 2, y, z),
                                    direction=(1, 0, 0), radius=d / 2, height=length,
                                    resolution=16), BOLT, 1.0, "pernos"))
        for x in (-cp.thickness - d / 3, tp.thickness + d / 3):
            out.append(Part(pv.Cylinder(center=(x, y, z), direction=(1, 0, 0),
                                        radius=0.85 * d, height=2 * d / 3, resolution=6),
                            BOLT, 1.0, "pernos"))
    st = getattr(conn.column, "stiffener", None)
    if st is not None:
        x = -cp.thickness
        B = conn.column.B
        for z in stiffener_levels(conn):
            for s in (1.0, -1.0):
                tri = [(x, s * B / 2, z - st.thickness / 2),
                       (x, s * (B / 2 + st.plate_leg), z - st.thickness / 2),
                       (x - st.wall_leg, s * B / 2, z - st.thickness / 2)]
                out.append(Part(_triangle_prism(tri, st.thickness), PLATE, 1.0,
                                "atiezadores"))
    for g in geometry or []:
        out.append(_member(g, tp.thickness))
    return out


def draw(plotter, conn: TrussSupport, geometry: list | None = None) -> None:
    for p in parts(conn, geometry):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)


def isometric(plotter) -> None:
    """From the front left of the truss, so the column, the plates and the members show."""
    plotter.view_xz()
    plotter.camera.azimuth = -35
    plotter.camera.elevation = 15
    plotter.reset_camera()


def scene_data(data: dict[str, Any], units) -> tuple[TrussSupport, list]:
    """The model and the member geometry of a project entry."""
    from openfemconex import truss_project as tp

    return tp.build(data, units), tp.member_geometry(data, units)



# ------------------------------------------------------------------------- results
RESULT_SCALE = 20.0
"""Default magnification of the displacements in the result pictures."""
PART_COLORS = {1: STEEL, 2: PLATE, 3: PLATE, 4: PLATE}
"""Colours of the parts of the .vtu (``truss_fem``: column, the two plates and the
stiffeners)."""


def draw_results(plotter, vtu, field: str = "von Mises", scale: float = RESULT_SCALE,
                 reset: bool = True, edges: bool = False, whole: bool = False) -> None:
    """One field of a solved truss support (``truss_fem``) on its deformed shape
    (displacements × ``scale``). ``field`` is a key of ``scenes.FIELDS``; ``"Modelo"``
    draws the parts in colour (with ``edges``, the mesh). Only the joint (the column is
    elastic past it), unless ``whole``."""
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
        results_view(plotter)


def results_view(plotter) -> None:
    """From behind the column plate, on the side of a stiffener: the HSS wall, the
    stiffeners and the back of the column plate show."""
    plotter.view_xz()
    plotter.camera.azimuth = -125
    plotter.camera.elevation = 25
    plotter.reset_camera()


def render_figures(out, sides: list, *, scale: float = RESULT_SCALE,
                   size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``truss_fem.FemSide`` with a .vtu): under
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
                (tr("Modelo de elementos finitos (vista desde la columna)"),
                 shot("fem_modelo.png", "Modelo", first)),
                (tr("Malla de elementos finitos (vista desde la columna)"),
                 shot("fem_malla.png", "Modelo", first, True))]
        for side in solved:
            vtu, r = Path(side.vtu), side.results
            stem = "fem_" + "".join(ch if ch.isalnum() else "_" for ch in vtu.stem)
            p = r.peeq
            if len(side.model.stiffeners) or len(side.model.column_plate):
                plastic = tr(
                    "Deformación plástica equivalente: máx. {c} % en la pared de la HSS, {s} "
                    "% en los atiezadores, {p} % en las placas",
                    c=f"{100 * p['column']:.2f}", s=f"{100 * p['stiffeners']:.2f}",
                    p=f"{100 * max(p['column_plate'], p['truss_plate']):.2f}")
            else:
                plastic = tr(
                    "Deformación plástica equivalente: máx. {c} % en la columna W, {p} % en "
                    "la placa de armadura", c=f"{100 * p['column']:.2f}",
                    p=f"{100 * p['truss_plate']:.2f}")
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
