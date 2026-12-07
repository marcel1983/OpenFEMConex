# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a column supported on a beam (PyVista meshes, no solver).

Axes of :mod:`openconex.connections.column_on_beam.support`: x along the beam, y across
it, z up; the origin on the top face of the beam flange, on the web plane. The column
axis is at y = eccentricity. In A-4 the column below hangs from the bottom flange with
the same plate and bolts. Fillets and corner radii are not drawn. Units: mm.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.column_on_beam.support import ColumnOnBeam, ColumnSection

from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _box

__all__ = ["BEAM_LENGTH", "COLUMN_LENGTH", "bolt_points", "draw", "isometric", "parts",
           "scene_data"]

BEAM_LENGTH = 4.0
"""Length of the beam drawn, in beam depths."""
COLUMN_LENGTH = 1.5
"""Height of the column drawn, in beam depths."""
BEAM = "#a9b8cc"
STIFFENER = "#6f8fb8"


def bolt_points(conn: ColumnOnBeam) -> list[tuple[float, float]]:
    """(x, y) of the bolts in beam axes."""
    b = conn.bolts
    if b is None:
        return []
    return [(x, conn.eccentricity + y) for x in b.xs() for y in b.ys()]


def _column(col: ColumnSection, e: float, z0: float, z1: float, name: str) -> list[Part]:
    import pyvista as pv

    if col.is_round:
        s = col.shape
        r = s.d / 2
        mesh = pv.CylinderStructured(radius=[r - s.t, r], height=abs(z1 - z0),
                                     center=(0.0, e, (z0 + z1) / 2),
                                     direction=(0.0, 0.0, 1.0), theta_resolution=48,
                                     z_resolution=2)
        return [Part(mesh, STEEL, 1.0, name)]
    out = []
    for x0, x1, y0, y1 in col._rects():
        if not col.web_along_beam:
            x0, x1, y0, y1 = y0, y1, x0, x1
        out.append(Part(_box(x0, x1, e + y0, e + y1, z0, z1), STEEL, 1.0, name))
    return out


def _beam(conn: ColumnOnBeam, L: float) -> list[Part]:
    s = conn.beam.shape
    x0 = -L / 2
    x1 = L / 2
    end = conn.beam.end_distance
    if end is not None:
        x1 = end
        x0 = end - L
    return [Part(_box(x0, x1, -s.bf / 2, s.bf / 2, -s.tf, 0.0), BEAM, 1.0, "viga"),
            Part(_box(x0, x1, -s.bf / 2, s.bf / 2, -s.d, -s.d + s.tf), BEAM, 1.0, "viga"),
            Part(_box(x0, x1, -s.tw / 2, s.tw / 2, -s.d + s.tf, -s.tf), BEAM, 1.0, "viga")]


def parts(conn: ColumnOnBeam) -> list[Part]:
    """Beam, column(s), plates, bolts and stiffeners."""
    import pyvista as pv

    s = conn.beam.shape
    e = conn.eccentricity
    out = _beam(conn, BEAM_LENGTH * s.d)
    H = COLUMN_LENGTH * s.d
    tp = conn.plate_thickness
    out += _column(conn.column, e, tp, tp + H, "columna")
    if conn.through:
        low = conn.lower_column or conn.column
        out += _column(low, e, -s.d - tp - H, -s.d - tp, "columna inferior")
    p, b = conn.plate, conn.bolts
    if p is not None and b is not None:
        faces = [(0.0, tp)] + ([(-s.d - tp, -s.d)] if conn.through else [])
        d = b.bolt.diameter
        for z0, z1 in faces:
            out.append(Part(_box(-p.length / 2, p.length / 2, e - p.width / 2,
                                 e + p.width / 2, z0, z1), PLATE, 1.0, "placa base"))
        for x, y in bolt_points(conn):
            top = tp + 0.8 * d
            bottom = -s.tf - 0.8 * d
            out.append(Part(pv.Cylinder(center=(x, y, (top + bottom) / 2),
                                        direction=(0, 0, 1), radius=d / 2,
                                        height=top - bottom, resolution=16), BOLT, 1.0,
                            "pernos"))
            if conn.through:
                top, bottom = -s.d + s.tf + 0.8 * d, -s.d - tp - 0.8 * d
                out.append(Part(pv.Cylinder(center=(x, y, (top + bottom) / 2),
                                            direction=(0, 0, 1), radius=d / 2,
                                            height=top - bottom, resolution=16), BOLT, 1.0,
                                "pernos"))
    st = conn.stiffeners
    if st is not None:
        col = conn.column
        xs = [0.0] if st.pairs == 1 else [-(col.length / 2 - col.face_thickness / 2),
                                          col.length / 2 - col.face_thickness / 2]
        z1 = -s.tf
        z0 = -s.d + s.tf if st.full_depth else -s.d / 2
        for x in xs:
            for side in (1, -1):
                y0 = side * s.tw / 2
                y1 = side * (s.tw / 2 + st.width)
                out.append(Part(_box(x - st.thickness / 2, x + st.thickness / 2, y0, y1, z0,
                                     z1), STIFFENER, 1.0, "atiezadores"))
    return out


def draw(plotter, conn: ColumnOnBeam) -> None:
    for p in parts(conn):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)


def isometric(plotter) -> None:
    """From the side, above the beam, so the plate, the bolts and a stiffener show."""
    plotter.view_vector((1.0, -1.3, 0.8), viewup=(0.0, 0.0, 1.0))
    plotter.reset_camera()
    plotter.camera.zoom(1.2)


def scene_data(data: dict[str, Any], units) -> ColumnOnBeam:
    """The model of a project entry."""
    from openfemconex import column_on_beam_project as cp

    return cp.build(data, units)
