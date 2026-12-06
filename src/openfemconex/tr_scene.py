# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of the truss support on an HSS column (PyVista meshes, no solver).

Axes of the joint: the faying surface of the two plates is the plane x = 0, the column
behind it (x < 0) and the truss in front (x > 0); z up from the bolt-group centroid
and y across the plates. Each member is drawn as a bar of its depth and width from
its work point along its angle, so the picture shows the layout, not the exact shape
of the sections. Units: mm.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.truss.support import TrussSupport

from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _box

__all__ = ["MEMBER_LENGTH", "bolt_points", "draw", "isometric", "parts"]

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
    so every bolt has a stiffener above and below."""
    rows = conn.bolts.row_z()
    if len(rows) < 2:
        return [rows[0] - conn.bolts.pitch / 2, rows[0] + conn.bolts.pitch / 2]
    half = conn.bolts.pitch / 2
    return [rows[0] - half] + [z + half for z in rows]


def _triangle_prism(points, thickness: float):
    import numpy as np
    import pyvista as pv

    face = pv.PolyData(np.array(points, dtype=float), faces=[3, 0, 1, 2])
    return face.extrude((0.0, 0.0, thickness), capping=True)


def _column(conn: TrussSupport) -> list[Part]:
    col, cp = conn.column, conn.column_plate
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
    out.append(Part(_box(-cp.thickness, 0.0, -cp.width / 2, cp.width / 2, -cp.bottom, cp.top),
                    PLATE, 1.0, "placa de columna"))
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
    st = conn.column.stiffener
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

