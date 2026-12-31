# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of the braces at a beam-column joint (PyVista meshes, no solver).

Axes: x along the beam away from the column, y across the beam and z up, with the origin
where the axes of the beam and the column cross. The gussets lie in the plane y = 0,
and the plate of a bolted tube against their side y < 0.
Fillet welds and corner radii are not drawn. Units: mm.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from openconex.connections.bracing.brace import (
    Brace,
    BraceBolts,
    BraceKind,
    frame_of,
    gusset_polygon,
    joint_of,
)
from openconex.connections.bracing.corner import (
    BeamColumnBrace,
    GussetAngles,
    GussetShear,
    placed_brace,
)
from openconex.connections.bracing.wbrace import PartKind, PartWeld, claw_angle, flange_face
from openconex.connections.moment.fr_moment import MomentConnection
from openconex.connections.shear.check import ShearConnection, ShearType
from openconex.core.model import IShape

from openfemconex import bracing_hss
from openfemconex.ar_mesh import _clipped, beam_start, bolt_lines, plate_span, web_plate_bolts
from openfemconex.ar_w_mesh import tee_stem
from openfemconex.tb_scene import BOLT, CONCRETE, PLATE, STEEL, Part, _box

__all__ = ["draw", "draw_results", "isometric", "parts", "render_figures", "scene_data"]

BEAM = "#a9b8cc"
BRACE = "#8aa36b"
GUSSET = "#c9883a"


def _prism(points, along):
    import numpy as np
    import pyvista as pv

    pts = np.asarray(points, dtype=float)
    face = pv.PolyData(pts, faces=np.array([len(pts), *range(len(pts))]))
    return face.extrude(np.asarray(along, dtype=float), capping=True)


def _cylinder(p, q, d: float):
    import numpy as np
    import pyvista as pv

    a, b = np.asarray(p, dtype=float), np.asarray(q, dtype=float)
    return pv.Cylinder(center=(a + b) / 2, direction=b - a, radius=d / 2,
                       height=float(np.linalg.norm(b - a)), resolution=16)


def _column(conn: BeamColumnBrace, z0: float, z1: float) -> list[Part]:
    if conn.on_hss:
        return _tube(conn, z0, z1)
    s = conn.w_column
    rects = [(-s.d / 2, -s.d / 2 + s.tf, -s.bf / 2, s.bf / 2),
             (s.d / 2 - s.tf, s.d / 2, -s.bf / 2, s.bf / 2),
             (-s.d / 2 + s.tf, s.d / 2 - s.tf, -s.tw / 2, s.tw / 2)]
    if conn.on_web:
        rects = [(y0, y1, x0, x1) for x0, x1, y0, y1 in rects]
    return [Part(_box(*r, z0, z1), STEEL, 1.0, "columna") for r in rects]


def _tube(conn: BeamColumnBrace, z0: float, z1: float) -> list[Part]:
    """HSS column, see-through when a plate crosses it."""
    s: Any = conn.column
    d, b, t = s.d / 2, s.bf / 2, s.t
    opacity = 0.45 if bracing_hss.any_through(conn) else 1.0
    return [Part(_box(*r, z0, z1), STEEL, opacity, "columna") for r in (
        (d - t, d, -b, b), (-d, -d + t, -b, b), (-d + t, d - t, b - t, b),
        (-d + t, d - t, -b, -b + t))]


def beam_parts(s: IShape, x0: float, x1: float) -> list[Part]:
    return [Part(_box(x0, x1, -s.bf / 2, s.bf / 2, s.d / 2 - s.tf, s.d / 2), BEAM, 1.0, "viga"),
            Part(_box(x0, x1, -s.bf / 2, s.bf / 2, -s.d / 2, -s.d / 2 + s.tf), BEAM, 1.0,
                 "viga"),
            Part(_box(x0, x1, -s.tw / 2, s.tw / 2, -s.d / 2 + s.tf, s.d / 2 - s.tf), BEAM, 1.0,
                 "viga")]


def _profile(brace: Brace) -> list[list[tuple[float, float]]]:
    """Solid pieces of the cross section in (across the axis in the gusset plane, out of
    the plane); empty for a round section."""
    sec = brace.section

    def rect(a0: float, a1: float, b0: float, b1: float) -> list[tuple[float, float]]:
        return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]

    if sec.kind is BraceKind.HSS:
        if sec.round:
            return []
        h, w, t = sec.height / 2, sec.width / 2, sec.t
        return [rect(-h, -h + t, -w, w), rect(h - t, h, -w, w),
                rect(-h + t, h - t, -w, -w + t), rect(-h + t, h - t, w - t, w)]
    if sec.kind is BraceKind.W:
        h, w = sec.height / 2, sec.width / 2
        return [rect(-h, -h + sec.t, -w, w), rect(h - sec.t, h, -w, w),
                rect(-h + sec.t, h - sec.t, -sec.tw / 2, sec.tw / 2)]
    down = brace.axis_heel
    c, t = brace.gusset.thickness / 2, sec.t
    out = [rect(-down, sec.leg - down, -c - t, -c),
           rect(-down, -down + t, -c - sec.width, -c - t)]
    if sec.kind is BraceKind.DOUBLE_ANGLE:
        out += [[(a, -b) for a, b in reversed(p)] for p in out[:2]]
    return out


def _plates(brace: Brace) -> list[list[tuple[float, float]]]:
    """Reinforcing plates of the brace in the coordinates of ``_profile``."""
    sec, r = brace.section, brace.plates
    half = r.width / 2
    if sec.kind is BraceKind.W:
        a, b = sec.height / 2, flange_face(brace)
        return [[(k * a, -half), (k * b, -half), (k * b, half), (k * a, half)]
                for k in (1.0, -1.0)]
    if sec.kind is BraceKind.HSS:
        w = sec.width / 2
        return [[(-half, b), (half, b), (half, b + r.thickness), (-half, b + r.thickness)]
                for b in (w, -w - r.thickness)]
    down = brace.axis_heel
    middle = brace.gusset.thickness / 2 + sec.width / 2
    sides = (-1.0, 1.0) if sec.kind is BraceKind.DOUBLE_ANGLE else (-1.0,)
    return [[(-down - r.thickness, k * middle - half), (-down, k * middle - half),
             (-down, k * middle + half), (-down - r.thickness, k * middle + half)]
            for k in sides]


def brace_end(brace: Brace, ec: float, at: Callable[..., Any], label: str) -> list[Part]:
    """The end of a brace with its plates and bolts. ``at(p, y)`` gives the point of the
    model at ``p``, in the frame of its gusset, and ``y`` from the middle of the gusset."""
    import numpy as np
    import pyvista as pv

    g, sec = brace.gusset, brace.section
    f, j = frame_of(brace, ec), joint_of(brace)
    off = 0.0 if brace.lap is None else -(g.thickness + brace.lap.thickness) / 2
    start = brace.section_end
    out: list[Part] = []
    end = max(j.s_start, start) + 2.2 * max(sec.height, sec.leg, 120.0)
    span = plate_span(brace)
    if span:
        end = max(end, span[1] + max(sec.height, sec.leg))
    along = at(f.at(end)) - at(f.at(start))
    for piece in _profile(brace):
        out.append(Part(_prism([at(f.at(start, a), b + off) for a, b in piece], along), BRACE,
                        1.0, label))
    if span:
        s0, s1 = span
        for piece in _plates(brace):
            out.append(Part(_prism([at(f.at(s0, a), b + off) for a, b in piece],
                                   at(f.at(s1)) - at(f.at(s0))), PLATE, 1.0,
                            "placas de refuerzo"))
    if sec.kind is BraceKind.HSS and sec.round:
        a, b = at(f.at(start), off), at(f.at(end), off)
        r = sec.height / 2
        out.append(Part(pv.CylinderStructured(
            radius=[r - sec.t, r], center=(a + b) / 2, direction=b - a,
            height=float(np.linalg.norm(b - a)), theta_resolution=40, z_resolution=2), BRACE,
            1.0, label))
    if brace.lap is not None:
        w, t = brace.lap.width / 2, brace.lap.thickness
        s1 = start + brace.weld_length
        corners = [at(f.at(s, a), off - t / 2) for s, a in
                   ((brace.tip, -w), (s1, -w), (s1, w), (brace.tip, w))]
        out.append(Part(_prism(corners, (0.0, t, 0.0)), PLATE, 1.0, "placa del HSS"))
    if brace.w_end is not None:
        out += w_parts(brace, lambda s, a, b: at(f.at(s, a), b))
    if brace.bolts is not None:
        d = brace.bolt_group.bolt.diameter
        grip = g.thickness / 2 + (sec.t if brace.lap is None else brace.lap.thickness) + 0.7 * d
        ss, across = bolt_lines(brace)
        for p in (f.at(s, a) for s in ss for a in across):
            out.append(Part(_cylinder(at(p, -grip), at(p, grip), d), BOLT, 1.0,
                            "pernos del arriostre"))
    return out


def w_parts(brace: Brace, point: Callable[[float, float, float], Any]) -> list[Part]:
    """The parts that join a W-shape brace to its gusset, their fillers and bolts.
    ``point(s, a, b)``: the point at ``s`` along the brace, ``a`` across it in the plane of
    the gusset and ``b`` out of that plane."""
    end, sec, tg = brace.w_end, brace.section, brace.gusset.thickness
    assert end is not None
    s0, start = brace.tip, brace.section_end
    far = joint_of(brace).s_start
    out: list[Part] = []

    def block(s: tuple[float, float], a: tuple[float, float], b: tuple[float, float],
              name: str) -> None:
        corners = [point(s[0], u, v) for u, v in ((a[0], b[0]), (a[1], b[0]), (a[1], b[1]),
                                                  (a[0], b[1]))]
        out.append(Part(_prism(corners, point(s[1], a[0], b[0]) - corners[0]), PLATE, 1.0, name))

    def bolt(s: float, p: tuple[float, float], q: tuple[float, float], d: float) -> None:
        out.append(Part(_cylinder(point(s, *p), point(s, *q), d), BOLT, 1.0,
                        "pernos del arriostre"))

    def reach(joint: BraceBolts | PartWeld, edge: float) -> tuple[float, list[float]]:
        """End of a part on the brace and the positions of its bolts there."""
        if isinstance(joint, PartWeld):
            return start + joint.length, []
        ss = [start + joint.end + i * joint.pitch for i in range(joint.rows)]
        return ss[-1] + edge, ss

    if end.web is not None:
        w, part = end.web, end.web.section
        face, d = max(tg, sec.tw) / 2, w.gusset.bolt.diameter
        s1, on_brace = reach(w.brace, w.gusset.end)
        first = far - (w.gusset.rows - 1) * w.gusset.pitch - w.gusset.end
        half = part.width / 2
        for k in (1.0, -1.0):
            block((first, s1), (-half, half), (k * face, k * (face + part.t)), "piezas del alma")
            if part.kind is PartKind.TEE:
                stem = tee_stem(part.label) / 2
                block((first, s1), (-stem, stem), (k * (face + part.t), k * (face + part.depth)),
                      "piezas del alma")
            elif part.kind is PartKind.ANGLES:
                block((first, s1), (-part.t, part.t),
                      (k * (face + part.t), k * (face + part.depth)), "piezas del alma")
            for t, s in ((tg, (first, far + d)), (sec.tw, (start, s1))):
                if face - t / 2 > 0.5:
                    block(s, (-half, half), (k * t / 2, k * face), "rellenos")
        grip = face + part.t + 0.7 * d
        lines = [(i - (w.gusset.lines - 1) / 2) * w.gusset.gage for i in range(w.gusset.lines)]
        for s in [far - i * w.gusset.pitch for i in range(w.gusset.rows)] + on_brace:
            for a in lines:
                bolt(s, (a, -grip), (a, grip), d)
    if end.flanges is not None:
        c, angle = end.flanges, claw_angle(end.flanges)
        h, d, t = flange_face(brace), c.gusset.bolt.diameter, angle.t
        inner = sec.height / 2 - sec.t - 0.7 * d
        s1, on_brace = reach(c.brace, c.gusset.end)
        grip = tg / 2 + t + 0.7 * d
        for k in (1.0, -1.0):
            for m in (1.0, -1.0):
                block((s0, s1), (k * h, k * (h + angle.leg_gusset)),
                      (m * tg / 2, m * (tg / 2 + t)), "ángulos de las alas")
                block((s0, s1), (k * h, k * (h + t)),
                      (m * (tg / 2 + t), m * (tg / 2 + angle.leg_flange)), "ángulos de las alas")
                b = m * (tg / 2 + getattr(c.brace, "gage_heel", 0.0))
                for s in on_brace:
                    bolt(s, (k * inner, b), (k * (h + t + 0.7 * d), b), d)
            a = k * (h + c.gusset.gage_heel)
            for i in range(c.gusset.rows):
                bolt(far - i * c.gusset.pitch, (a, -grip), (a, grip), d)
    return out


def _brace_parts(conn: BeamColumnBrace, role: str) -> list[Part]:
    import numpy as np

    side = dict(conn.sides())[role]
    brace, ec = placed_brace(conn, role)
    g = brace.gusset
    x0, sign = conn.ec + side.setback, 1.0 if role == "upper" else -1.0

    def at(p, y: float = 0.0):
        return np.array([x0 + p[0], y, sign * (conn.eb + side.gap + p[1])])

    name = "cartela superior" if role == "upper" else "cartela inferior"
    poly = gusset_polygon(brace, ec)
    if getattr(side.column, "through", False):
        poly = bracing_hss.across(_clipped(poly, g.clip), 2 * conn.ec + bracing_hss.THROUGH_END)
    outline = [at(p, -g.thickness / 2) for p in poly]
    out = [Part(_prism(outline, (0.0, g.thickness, 0.0)), GUSSET, 1.0, name)]
    out += brace_end(brace, ec, at,
                     "arriostre superior" if role == "upper" else "arriostre inferior")
    if side.beam_angles is not None:
        out += beam_angles(conn.beam, side.beam_angles, conn.ec + side.beam_angles.start, sign,
                           g.thickness)
    if isinstance(side.column, GussetShear):
        el: Any = side.column.connection.element
        z = conn.eb + side.column.bottom
        z0, z1 = sorted((sign * z, sign * (z + el.length)))
        out += _link(conn, side.column.connection, z0, z1, g.thickness)
    return out


def beam_angles(beam: IShape, angles: GussetAngles, x0: float, sign: float,
                web: float) -> list[Part]:
    """Double angles from ``x0`` of a gusset of thickness ``web`` on the flange of a beam."""
    link = angles.connection
    el: Any = link.element
    t, d, tf, half = el.thickness, el.bolt.diameter, beam.tf, web / 2
    x1 = x0 + el.length
    xs = [x0 + el.lev + i * el.spacing for i in range(el.rows)]
    line = link.beam_bolt_line
    grip = half + t + 0.7 * d

    def z(h: float) -> float:
        return sign * (beam.d / 2 + h)

    out = []
    for s in (1.0, -1.0):
        for y0, y1, top in ((half, half + t, line + el.leh_beam),
                            (half + t, half + link.outstanding_leg, t)):
            ya, yb = sorted((s * y0, s * y1))
            out.append(Part(_box(x0, x1, ya, yb, *sorted((z(0.0), z(top)))), PLATE, 1.0,
                            "ángulos"))
        y = s * link.gage / 2
        out += [Part(_cylinder((x, y, z(-tf - 0.7 * d)), (x, y, z(t + 0.7 * d)), d), BOLT, 1.0,
                     "pernos a la viga") for x in xs]
    return out + [Part(_cylinder((x, -grip, z(line)), (x, grip, z(line)), d), BOLT, 1.0,
                       "pernos") for x in xs]


def _link(conn: BeamColumnBrace, link: ShearConnection, z0: float, z1: float,
          web: float) -> list[Part]:
    """Plate or angles between the column face and a web of thickness ``web``."""
    el: Any = link.element
    t, d, x0 = el.thickness, el.bolt.diameter, conn.ec
    zs = [z0 + el.lev + i * el.spacing for i in range(el.rows)]
    out = []
    if link.type is ShearType.DOUBLE_ANGLE:
        xs = [x0 + link.beam_bolt_line]
        x1, half = xs[0] + el.leh_beam, web / 2
        ts = conn.w_column.tw if conn.on_web else conn.w_column.tf
        for s in (1.0, -1.0):
            for y0, y1, x_end in ((half, half + t, x1),
                                  (half + t, half + link.outstanding_leg, x0 + t)):
                a, b = sorted((s * y0, s * y1))
                out.append(Part(_box(x0, x_end, a, b, z0, z1), PLATE, 1.0, "ángulos"))
            for z in zs:
                y = s * link.gage / 2
                out.append(Part(_cylinder((x0 - ts - 0.7 * d, y, z), (x0 + t + 0.7 * d, y, z),
                                          d), BOLT, 1.0, "pernos a la columna"))
        grip = (half + t + 0.7 * d, -half - t - 0.7 * d)
    else:
        lines = getattr(el, "lines", 1)
        gage = getattr(el, "gage", 0.0)
        a = x0 + getattr(el, "a", 0.0)
        xs = [a + i * gage for i in range(lines)]
        back = -x0 - bracing_hss.THROUGH_END if getattr(el, "through", False) else x0
        out.append(Part(_box(back, xs[-1] + el.leh, -web / 2 - t, -web / 2, z0, z1), PLATE, 1.0,
                        "placa"))
        grip = (web / 2 + 0.7 * d, -web / 2 - t - 0.7 * d)
    out += [Part(_cylinder((x, grip[0], z), (x, grip[1], z), d), BOLT, 1.0, "pernos")
            for x in xs for z in zs]
    return out


def _moment_parts(conn: BeamColumnBrace, mc: MomentConnection) -> list[Part]:
    """Web plate of a beam with CJP flanges and, on a column web, its connection plates."""
    beam, col = conn.beam, conn.w_column
    w: Any = mc.web
    x0, edge = conn.ec, beam_start(conn)
    out = []
    if conn.on_web and mc.top is not None:
        y = col.d / 2 - col.tf
        for z in (beam.d / 2 - beam.tf / 2, -beam.d / 2 + beam.tf / 2):
            out.append(Part(_box(x0, edge, -y, y, z - mc.top.thickness / 2,
                                 z + mc.top.thickness / 2), PLATE, 1.0, "placas de conexión"))
    d = w.bolt.diameter
    x, zs = web_plate_bolts(conn)
    z0 = -w.length / 2
    out.append(Part(_box(x0, x + w.leh, -beam.tw / 2 - w.thickness, -beam.tw / 2, z0, -z0), PLATE,
                    1.0, "placa del alma"))
    y0, y1 = beam.tw / 2 + 0.7 * d, -beam.tw / 2 - w.thickness - 0.7 * d
    return out + [Part(_cylinder((x, y0, z), (x, y1, z), d), BOLT, 1.0, "pernos") for z in zs]


def parts(conn: BeamColumnBrace) -> list[Part]:
    """Column, beam, gussets, braces, plates or angles and bolts."""
    reach = [(placed_brace(conn, role)[0].gusset, role) for role, _ in conn.sides()]
    outline = {role: gusset_polygon(*placed_brace(conn, role)) for role, _ in conn.sides()}
    d = conn.beam.d
    top = max((max(w for _, w in outline[r]) for _, r in reach if r == "upper"), default=0.0)
    low = max((max(w for _, w in outline[r]) for _, r in reach if r == "lower"), default=0.0)
    far = max(max(u for u, _ in p) for p in outline.values())
    out = _column(conn, -d / 2 - low - 0.6 * d, d / 2 + top + 0.6 * d)
    out += beam_parts(conn.beam, beam_start(conn), conn.ec + far + 1.2 * d)
    for role, _ in conn.sides():
        out += _brace_parts(conn, role)
    bc = conn.beam_column
    if isinstance(bc, MomentConnection):
        return out + _moment_parts(conn, bc)
    el: Any = bc.element
    return out + _link(conn, bc, -el.length / 2, el.length / 2, conn.beam.tw)


def draw(plotter, conn: BeamColumnBrace) -> None:
    draw_parts(plotter, parts(conn))


def draw_parts(plotter, items: list[Part]) -> None:
    """Parts with their edges."""
    for p in items:
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)
        plotter.add_mesh(p.mesh.extract_feature_edges(feature_angle=40), color="#33404f",
                         line_width=1.0)


def isometric(plotter, web: bool = False) -> None:
    """From the side of the plates, away from the column; closer to the axis of the beam
    when the joint is between the flanges of the column (``web``)."""
    plotter.view_vector((1.3, -0.95, 0.55) if web else (0.75, -1.3, 0.55), viewup=(0.0, 0.0, 1.0))
    plotter.reset_camera()
    plotter.camera.zoom(1.05)


def scene_data(data: Mapping[str, Any], units) -> BeamColumnBrace:
    """The model of a project entry."""
    from openfemconex.bracing_project import build

    return build(data, units)


RESULT_SCALE = 20.0
"""Displacement magnification of the deformed shape."""
PART_COLORS = {1: BEAM, 2: STEEL, 3: GUSSET, 4: PLATE, 5: BRACE, 6: CONCRETE}
"""Colours of the parts of ``ar_fem`` (beam, column, gussets, plates or angles, braces)."""
COLUMN_CODE, LINK_CODE, BRACE_CODE = 2, 4, 5


def draw_results(plotter, vtu, field: str = "von Mises", scale: float = RESULT_SCALE,
                 reset: bool = True, edges: bool = False, whole: bool = False) -> None:
    """One field of a solved bracing connection (``ar_fem``) on its deformed shape; the
    layout of the .vtu is that of ``cb_fem``. The contact pressure has its own drawing."""
    from openfemconex import cb_scene

    if field == "Presión de contacto":
        _draw_contact(plotter, vtu, scale, reset, whole)
        return
    cb_scene.draw_results(plotter, vtu, field, scale, reset, edges, whole, colors=PART_COLORS,
                          view=lambda p: isometric(p, _at_web(vtu)))


def _at_web(vtu) -> bool:
    """Whether the joint of a .vtu is at the column web: no part of the column is on the
    axis of the beam away from the web."""
    import numpy as np
    import pyvista as pv

    grid = pv.read(str(vtu))
    column = grid.extract_cells(np.nonzero(grid.cell_data["part"] == COLUMN_CODE)[0])
    x, y = np.abs(column.cell_centers().points[:, :2]).T
    return not ((y < 30.0) & (x > 40.0)).any()


def _draw_contact(plotter, vtu, scale: float, reset: bool, whole: bool) -> None:
    """The contact pressure on the plates, angles and angle braces, which carry it on their
    hidden faces: seen from the column, with the other parts transparent."""
    import numpy as np
    import pyvista as pv

    from openfemconex.i18n import tr
    from openfemconex.scenes import FIELDS

    grid = pv.read(str(vtu))
    if not whole:
        grid = grid.extract_cells(np.nonzero(grid.cell_data["near"])[0])
    if "U" in grid.point_data and scale:
        grid = grid.warp_by_vector("U", factor=scale)
    name, title, _ = FIELDS["Presión de contacto"]
    shown = grid.cell_data["part"] == LINK_CODE
    brace = grid.cell_data["part"] == BRACE_CODE
    if brace.any() and grid.extract_cells(np.nonzero(brace)[0]).point_data[name].max() > 0:
        shown = shown | brace
    plotter.add_mesh(grid.extract_cells(np.nonzero(~shown)[0]).extract_surface(),
                     color="#9aa4b0", opacity=0.15)
    plotter.add_mesh(grid.extract_cells(np.nonzero(shown)[0]), scalars=name, cmap="YlOrRd",
                     scalar_bar_args={"title": tr(title), "color": "black", "vertical": True,
                                      "position_x": 0.86, "position_y": 0.15})
    if reset:
        plotter.view_vector((-1.3, -1.0, 0.5), viewup=(0.0, 0.0, 1.0))
        plotter.reset_camera()


def _plastic(r) -> str:
    from openfemconex.i18n import tr

    def worst(key: str) -> str:
        return f"{100 * max((v for k, v in r.peeq.items() if k.endswith(key)), default=0.0):.2f}"

    return tr("Deformación plástica equivalente: máx. {g} % en las cartelas, {p} % en las "
              "placas o ángulos, {a} % en los arriostres", g=worst("gusset"), p=worst("link"),
              a=worst("brace"))


def render_figures(out, sides: list, *, scale: float = RESULT_SCALE,
                   size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``ar_fem.ARFemSide``), as those of
    ``cb_scene.render_figures`` plus the contact pressure."""
    from openfemconex import cb_scene

    return cb_scene.render_figures(out, sides, scale=scale, size=size, errors=errors,
                                   draw=draw_results, plastic=_plastic, contact=True)
