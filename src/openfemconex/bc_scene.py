# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a beam continuous over a column (PyVista meshes, no solver).

Axes of :mod:`openconex.connections.beam_on_column.support`: x along the beam, y across
it, z up; the origin on the bottom face of the beam, on the web plane. The column axis is
at y = eccentricity and side 2 of the beam (its end in VC-4) at +x. The brace of the
bottom flange is drawn as a symbolic bar. A sloped beam is built in its own axes, with the
column leaning, and everything is then turned by the slope. Fillets and corner radii are not drawn.
Units: mm.
"""

from __future__ import annotations

import math

from openconex.connections.beam_on_column.support import BeamOnColumn

from openfemconex.bc_varying import Varying, varying_of
from openfemconex.cb_scene import BEAM, STIFFENER, _column, _lean
from openfemconex.tb_scene import BOLT, PLATE, Part, _box

__all__ = ["BEAM_LENGTH", "COLUMN_LENGTH", "bolt_points", "draw", "isometric", "parts",
           "stiffener_xs"]

BEAM_LENGTH = 2.8
"""Length of the beam drawn, in beam depths."""
COLUMN_LENGTH = 1.1
"""Height of the column drawn, in beam depths."""
BRACE = "#c98f3a"


def bolt_points(conn: BeamOnColumn) -> list[tuple[float, float]]:
    """(x, y) of the four bolts, symmetric about the beam web."""
    b = conn.bolts
    if b is None:
        return []
    return [(sx * b.spacing / 2, sy * b.gage / 2) for sx in (-1, 1) for sy in (-1, 1)]


def stiffener_xs(conn: BeamOnColumn) -> list[float]:
    """x of each pair of stiffeners: the column axis, or its two faces."""
    st = conn.stiffeners
    if st is None:
        return []
    if st.pairs == 1:
        return [0.0]
    arm = (conn.footprint.length - conn.column.face_thickness) / 2
    return [-arm, arm]


def beam_ends(conn: BeamOnColumn) -> tuple[float, float]:
    """x of the two ends of the beam drawn."""
    L = BEAM_LENGTH * conn.beam.shape.d
    end = conn.beam.end_distance
    left = right = L / 2
    varying = varying_of(conn)
    if varying is not None:
        haunch = varying.profile.haunch
        if haunch is None:
            left, right = varying.reach(0, left), varying.reach(1, right)
        else:  # past the end of the haunch
            left, right = max(left, 1.2 * haunch.left), max(right, 1.2 * haunch.right)
    return -left, right if end is None else min(end, right)


def _strip(xs: list[float], low, high, y: float) -> list[Part]:
    """Plate of half width ``y`` between the heights ``low(x)`` and ``high(x)``, straight
    between the points ``xs``."""
    out = []
    for a, b in zip(xs, xs[1:]):
        mesh = _box(a, b, -y, y, 0.0, 1.0)
        mesh.points = [(px, py, high(px) if pz > 0.5 else low(px))
                       for px, py, pz in mesh.points]
        out.append(Part(mesh, BEAM, 1.0, "viga"))
    return out


def _varying_beam(conn: BeamOnColumn, v: Varying, x0: float, x1: float) -> list[Part]:
    """Tapered beam, or beam with its haunch, and the stiffeners at the breaks."""
    s, half = conn.beam.shape, v.profile.flat / 2
    bf, tf, tw = v.upper

    def rise(x: float) -> float:
        return float(v.rises(x)[0])

    def top(x: float) -> float:
        return s.d - float(v.rises(x)[1])

    def points(a: float, b: float) -> list[float]:
        return [a, *(x for x in (-half, 0.0, half) if a < x < b), b]

    xs = points(x0, x1)
    out = _strip(xs, lambda x: top(x) - tf, top, bf / 2)
    if v.base:
        out += _strip(xs, lambda x: v.base, lambda x: v.base + tf, bf / 2)
        out += _strip(xs, lambda x: v.base + tf, lambda x: top(x) - tf, tw / 2)
        # the flange of the haunch ends where it meets the beam
        ends = [half + (v.base - s.tf) / math.tan(math.radians(a)) if a else math.inf
                for a in v.bottom]
        xs = points(max(x0, -ends[0]), min(x1, ends[1]))
        web_top = lambda x: v.base  # noqa: E731
    else:
        web_top = lambda x: top(x) - tf  # noqa: E731
    out += _strip(xs, rise, lambda x: rise(x) + s.tf, s.bf / 2)
    out += _strip(xs, lambda x: rise(x) + s.tf, web_top, s.tw / 2)
    st = v.profile.stiffeners
    if st is not None:
        for x, angle in zip((-half, half), v.bottom):
            if angle and x0 < x < x1:
                out += _stiffener_pair(s.tw, st, x, s.tf,
                                       top(x) - tf if st.full_depth else s.d / 2)
    return out


def _stiffener_pair(tw: float, st, x: float, z0: float, z1: float) -> list[Part]:
    return [Part(_box(x - st.thickness / 2, x + st.thickness / 2, side * tw / 2,
                      side * (tw / 2 + st.width), z0, z1), STIFFENER, 1.0, "atiezadores")
            for side in (1, -1)]


def parts(conn: BeamOnColumn) -> list[Part]:
    """Beam, column, cap plate, bolts, stiffeners and brace."""
    import pyvista as pv

    s = conn.beam.shape
    x0, x1 = beam_ends(conn)
    tp = conn.tp
    varying = varying_of(conn)
    if varying is not None:
        out = _varying_beam(conn, varying, x0, x1)
    else:
        out = [Part(_box(x0, x1, -s.bf / 2, s.bf / 2, 0.0, s.tf), BEAM, 1.0, "viga"),
               Part(_box(x0, x1, -s.bf / 2, s.bf / 2, s.d - s.tf, s.d), BEAM, 1.0, "viga"),
               Part(_box(x0, x1, -s.tw / 2, s.tw / 2, s.tf, s.d - s.tf), BEAM, 1.0, "viga")]
    # the column of a sloped beam: its cut by the plate, sheared along the vertical
    out += _lean(_column(conn.footprint, conn.eccentricity, -tp - COLUMN_LENGTH * s.d, -tp,
                         "columna"),
                 -tp, (math.tan(math.radians(conn.slope)), 0.0))
    p = conn.plate
    if p is not None:
        out.append(Part(_box(-p.length / 2, p.length / 2, -p.width / 2, p.width / 2, -tp,
                             0.0), PLATE, 1.0, "placa superior"))
    if conn.bolts is not None:
        d = conn.bolts.bolt.diameter
        top, bottom = s.tf + 0.8 * d, -tp - 0.8 * d
        for x, y in bolt_points(conn):
            out.append(Part(pv.Cylinder(center=(x, y, (top + bottom) / 2),
                                        direction=(0, 0, 1), radius=d / 2,
                                        height=top - bottom, resolution=16), BOLT, 1.0,
                            "pernos"))
    st = conn.stiffeners
    if st is not None:
        for x in stiffener_xs(conn):
            z1 = s.d - s.tf
            if varying is not None:
                z1 = s.d - varying.upper[1] - float(varying.rises(x)[1])
            out += _stiffener_pair(s.tw, st, x, s.tf, z1 if st.full_depth else s.d / 2)
    if conn.brace is not None:
        # from the edge of the bottom flange up to the level of the top flange
        y0, y1 = -s.bf / 2, -s.bf / 2 - 0.9 * s.d
        out.append(Part(pv.Line((0.0, y0, s.tf / 2), (0.0, y1, s.d)).tube(
            radius=0.03 * s.d, n_sides=12), BRACE, 1.0, "riostra del ala inferior"))
    if conn.slope:
        for part in out:
            part.mesh.rotate_y(-conn.slope, point=(0.0, 0.0, 0.0), inplace=True)
    return out


def draw(plotter, conn: BeamOnColumn) -> None:
    for p in parts(conn):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)


def isometric(plotter) -> None:
    """From the side, above the bottom flange, so the bolts and the cap plate show."""
    plotter.view_vector((1.0, -1.3, 0.5), viewup=(0.0, 0.0, 1.0))
    plotter.reset_camera()
    plotter.camera.zoom(1.1)


def draw_results(plotter, vtu, field: str = "von Mises", scale: float | None = None,
                 reset: bool = True, edges: bool = False) -> None:
    """One field of a solved beam on a column (``bc_fem``) on its deformed shape."""
    from openfemconex import cb_scene

    cb_scene.draw_results(plotter, vtu, field,
                          cb_scene.RESULT_SCALE if scale is None else scale, reset, edges,
                          view=isometric)


def render_figures(out, sides: list, *, errors: list[str] | None = None) -> dict:
    """Report figures of the CalculiX models (as in :mod:`cb_scene`)."""
    from openfemconex import cb_scene

    return cb_scene.render_figures(out, sides, errors=errors, draw=draw_results)
