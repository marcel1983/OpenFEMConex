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

from openfemconex.i18n import tr as _tr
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


def _lean(parts: list[Part], z0: float, lean: tuple[float, float]) -> list[Part]:
    """Shear the meshes of an inclined column about its foot at height ``z0``."""
    if not any(lean):
        return parts
    for p in parts:
        pts = p.mesh.points.copy()
        rise = pts[:, 2] - z0
        pts[:, 0] += lean[0] * rise
        pts[:, 1] += lean[1] * rise
        p.mesh.points = pts
    return parts


def leaning(conn: ColumnOnBeam) -> tuple[float, float]:
    """(tan tilt_x, tan tilt_y) of the upper column."""
    import math

    return (math.tan(math.radians(getattr(conn, "tilt_x", 0.0))),
            math.tan(math.radians(getattr(conn, "tilt_y", 0.0))))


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


def beam_depth(conn) -> float:
    return float(conn.beam.shape.d)


def _beam(conn, L: float) -> list[Part]:
    s = conn.beam.shape
    x0 = -L / 2
    x1 = L / 2
    end = conn.beam.end_distance
    if end is not None:
        x1 = end
        x0 = end - L
    if is_hss_beam(conn):
        B, H, t = s.bf, s.d, s.t
        return [Part(_box(x0, x1, -B / 2, B / 2, -t, 0.0), BEAM, 1.0, "viga"),
                Part(_box(x0, x1, -B / 2, B / 2, -H, -H + t), BEAM, 1.0, "viga"),
                Part(_box(x0, x1, -B / 2, -B / 2 + t, -H + t, -t), BEAM, 1.0, "viga"),
                Part(_box(x0, x1, B / 2 - t, B / 2, -H + t, -t), BEAM, 1.0, "viga")]
    return [Part(_box(x0, x1, -s.bf / 2, s.bf / 2, -s.tf, 0.0), BEAM, 1.0, "viga"),
            Part(_box(x0, x1, -s.bf / 2, s.bf / 2, -s.d, -s.d + s.tf), BEAM, 1.0, "viga"),
            Part(_box(x0, x1, -s.tw / 2, s.tw / 2, -s.d + s.tf, -s.tf), BEAM, 1.0, "viga")]


def is_hss_beam(conn) -> bool:
    """B-1: a rectangular HSS beam."""
    from openconex.connections.column_on_beam.hss_beam import ColumnOnHSSBeam

    return isinstance(conn, ColumnOnHSSBeam)


def parts(conn) -> list[Part]:
    """Beam, column(s), plates, bolts and stiffeners."""
    import pyvista as pv

    s = conn.beam.shape
    e = conn.eccentricity
    out = _beam(conn, BEAM_LENGTH * s.d)
    H = COLUMN_LENGTH * s.d
    tp = conn.plate_thickness
    # an inclined column: its footprint (conn.column) sheared along the axis
    out += _lean(_column(conn.column, e, tp, tp + H, "columna"), tp, leaning(conn))
    if conn.through:
        low = conn.lower_column or conn.column
        out += _column(low, e, -s.d - tp - H, -s.d - tp, "columna inferior")
    p, b = conn.plate, conn.bolts
    if p is not None and b is None:
        out.append(Part(_box(-p.length / 2, p.length / 2, -p.width / 2, p.width / 2, 0.0,
                             tp), PLATE, 1.0, "placa de apoyo"))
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


# ---------------------------------------------------------------- CalculiX results
RESULT_SCALE = 20.0
"""Displacement magnification of the deformed shape."""
PART_COLORS = {1: BEAM, 2: STEEL, 3: PLATE, 4: STIFFENER}
"""Colours of the parts of ``cb_fem`` (beam, column, plate, stiffeners)."""


def draw_results(plotter, vtu, field: str = "von Mises", scale: float = RESULT_SCALE,
                 reset: bool = True, edges: bool = False, whole: bool = False,
                 colors: dict | None = None, view=None) -> None:
    """One field of a solved column on a beam (``cb_fem``) on its deformed shape
    (displacements × ``scale``). ``field`` is a key of ``scenes.FIELDS``; ``"Modelo"``
    draws the parts in colour (with ``edges``, the mesh). Only the joint zone (the beam
    and the column are elastic past it), unless ``whole``. ``colors`` (part -> colour)
    and ``view`` (a function of the plotter) serve other models with the same .vtu
    layout."""
    import numpy as np
    import pyvista as pv

    from openfemconex.scenes import FIELDS

    grid = pv.read(str(vtu))
    if not whole and "near" in grid.cell_data:
        grid = grid.extract_cells(np.nonzero(grid.cell_data["near"])[0])
    if field == "Modelo":
        for part, colour in (colors or PART_COLORS).items():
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
        (view or isometric)(plotter)


def render_figures(out, sides: list, *, scale: float = RESULT_SCALE,
                   size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None, draw=None,
                   plastic=None, contact: bool = False) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``cb_fem.FemSide`` with a .vtu): under
    ``""`` the model and its mesh, under each .vtu file name the von Mises stress, the
    plastic strain and the displacements. Without PyVista or OpenGL it returns what it
    could draw. ``draw`` (like draw_results) and ``plastic`` (the caption of the plastic
    strain from the results) serve other models; ``contact`` adds the contact pressure."""
    from pathlib import Path

    from openfemconex.i18n import tr
    from openfemconex.scenes import FIELDS, _save_trimmed

    draw = draw or draw_results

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
            draw(plotter, vtu, field, scale, edges=edges)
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
            caption = plastic(r) if plastic is not None else tr(
                "Deformación plástica equivalente: máx. {m} % en la viga, {c} % en la "
                "columna", m=f"{100 * r.peeq.get('beam', 0.0):.2f}",
                c=f"{100 * r.peeq.get('column', 0.0):.2f}")
            entries = [
                ("von Mises", tr("Esfuerzo de von Mises (deformada × {s})", s=f"{scale:g}")),
                ("Deformación plástica", caption),
                ("Desplazamiento", tr("Desplazamiento total (deformada × {s})",
                                      s=f"{scale:g}"))]
            if contact:
                entries.append(("Presión de contacto", tr("Presión de contacto: máx. {p} MPa",
                                                          p=f"{r.pressure:.0f}")))
            figures[vtu.name] = [
                (caption, shot(f"{stem}_{FIELDS[field][0]}.png", field, vtu))
                for field, caption in entries]
    except Exception as exc:  # no OpenGL context: the report goes without (some) figures
        if errors is not None:
            errors.append(f"{type(exc).__name__}: {exc}")
    return figures
