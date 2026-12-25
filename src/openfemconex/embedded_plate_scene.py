# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of the beam on an embedded plate (PyVista meshes, no solver).

Axes of the shear connection: x along the beam (the face of the concrete at x = 0, the beam
towards +x), y across it and z up from the top of the beam. Seen from the beam, the right
side of the plate is -y. Units: mm.
"""

from __future__ import annotations

from openfemconex.embedded_plate_project import Embedded
from openfemconex.st_scene import _beam, _plate_and_bolts
from openfemconex.tb_scene import BOLT, CONCRETE, PLATE, REBAR, Part, _box, _positions

__all__ = ["anchor_lines", "draw", "isometric", "parts", "plate_centre"]


def plate_centre(model: Embedded) -> tuple[float, float]:
    """(y, z) of the centre of the embedded plate."""
    st, conn = model.tab, model.conn
    y = st.beam.tw / 2 + st.plate.thickness / 2 + conn.tab_x
    return y, -(st.plate_top + st.plate_bottom) / 2 - conn.tab_y


def _concrete(model: Embedded, y: float, z: float) -> tuple[float, float, float, float]:
    """y0, y1, z0, z1 of the concrete that is drawn."""
    p, m, b = model.conn.plate, model.conn.member, model.tab.beam
    far_y = max(1.5 * p.width, 1.5 * b.bf, 3 * p.hef)
    far_z = max(1.2 * p.height, 1.2 * b.d, 3 * p.hef)
    e = m.edges
    return (y - (far_y if e.right is None else e.right), y + (far_y if e.left is None else e.left),
            z - (far_z if e.bottom is None else min(e.bottom, far_z)),
            z + (far_z if e.top is None else min(e.top, far_z)))


def _studs(model: Embedded, y: float, z: float) -> list[Part]:
    import pyvista as pv

    p = model.conn.plate
    s, t = p.stud, p.thickness
    out = []
    for sx, sy in p.studs:
        for d, x0, x1 in ((s.diameter, -t - s.length, -t),
                          (s.head_diameter, -t - s.length, -t - s.length + s.head_thickness)):
            out.append(Part(pv.Cylinder(center=((x0 + x1) / 2, y - sx, z + sy),
                                        direction=(1, 0, 0), radius=d / 2, height=x1 - x0,
                                        resolution=24), BOLT, 1.0, "pernos de cabeza"))
    return out


def _bars(model: Embedded, box: tuple[float, float, float, float]) -> list[Part]:
    """The vertical bars of the wall or column, when they are given."""
    import pyvista as pv

    m = model.conn.member
    if m.bars is None:
        return []
    y0, y1, z0, z1 = box
    b = m.bars
    ys = _positions(y1 - y0, b.axis, b.spacing)
    return [Part(pv.Cylinder(center=(x, (y0 + y1) / 2 + y, (z0 + z1) / 2), direction=(0, 0, 1),
                             radius=b.diameter / 2, height=z1 - z0, resolution=12), REBAR, 1.0,
                 "refuerzo")
            for x in (-b.axis, -m.thickness + b.axis) for y in ys]


def anchor_lines(model: Embedded, y: float, z: float
                 ) -> list[tuple[float, list[tuple[float, float, float]]]]:
    """Anchor reinforcement: diameter and centre line of the legs beside the studs and of the
    hairpins around the farthest ones."""
    conn = model.conn
    p, m = conn.plate, conn.member
    lines: list[tuple[float, list[tuple[float, float, float]]]] = []
    t = conn.tension_bars
    if t is not None:
        x1 = -(t.cover + t.diameter / 2)
        x0 = max(-(p.hef - t.distance / 1.5 + t.straight), -m.thickness + m.cover)
        for sx, sy in p.studs:
            for k in range(t.legs):
                side = (1 if k % 2 else -1) * (t.distance + 1.5 * t.diameter * (k // 2))
                lines.append((t.diameter, [(x0, y - sx + side, z + sy),
                                           (x1, y - sx + side, z + sy)]))
    h = conn.hairpins
    if h is not None:
        down = m.edges.bottom is not None or m.edges.top is None
        sign = -1 if down else 1
        edge = m.edges.bottom if down else m.edges.top
        far = max(-sign * sy for _, sy in p.studs)
        row = [sx for sx, sy in p.studs if abs(-sign * sy - far) < 1.0]
        near = (p.stud.diameter + h.diameter) / 2
        start = -sign * far
        end = sign * ((edge if edge is not None else 1.5 * p.height) - m.cover)
        for k in range(max(h.legs // 2, 1)):
            sx, x = row[k % len(row)], -p.thickness - h.axis - 2 * h.diameter * (k // len(row))
            lines.append((h.diameter, [(x, y - sx - near, z + end), (x, y - sx - near, z + start),
                                       (x, y - sx, z + start - sign * near),
                                       (x, y - sx + near, z + start), (x, y - sx + near, z + end)]))
    return lines


def _anchor_bars(model: Embedded, y: float, z: float) -> list[Part]:
    import pyvista as pv

    return [Part(pv.lines_from_points(points).tube(radius=d / 2, n_sides=12), REBAR, 1.0,
                 "refuerzo de anclaje") for d, points in anchor_lines(model, y, z)]


def parts(model: Embedded) -> list[Part]:
    """Concrete, embedded plate, studs, reinforcement, shear tab, bolts and beam."""
    st, p = model.tab, model.conn.plate
    y, z = plate_centre(model)
    box = _concrete(model, y, z)
    out = [Part(_box(-model.conn.member.thickness, 0.0, *box), CONCRETE, 0.35, "concreto"),
           Part(_box(-p.thickness, 0.5, y - p.width / 2, y + p.width / 2, z - p.height / 2,
                     z + p.height / 2), PLATE, 1.0, "placa embebida")]
    out += _studs(model, y, z) + _bars(model, box) + _anchor_bars(model, y, z)
    return out + _plate_and_bolts(st) + _beam(st, 1.8 * st.beam.d)


def draw(plotter, model: Embedded) -> None:
    for p in parts(model):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)


def isometric(plotter) -> None:
    """From the side of the shear tab, a little above."""
    plotter.view_vector((0.75, 1.2, 0.5), viewup=(0.0, 0.0, 1.0))
    plotter.reset_camera()
