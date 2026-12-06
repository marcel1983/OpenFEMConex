# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of the bolted splice of single or double angles (PyVista meshes, no
solver).

Axes of the joint: x along the member (the joint at x = 0, member A at x < 0 and
member B at x > 0), y along the horizontal legs and z along the vertical legs. A
single angle has its heel on the x axis, the vertical leg up (+z) and the horizontal
leg along +y. A 2L has the backs of its vertical legs at y = ±back_gap/2, the
horizontal legs pointing away from each other. Fillets are not drawn. Units: mm.
"""

from __future__ import annotations

from typing import Any

from openconex.connections.splice.angle import Angle, AngleSplice

from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _box

__all__ = ["MEMBER_EXTRA", "bolt_points", "draw", "isometric", "parts", "plate_length",
           "scene_data"]

MEMBER_EXTRA = 250.0
"""Length of each member drawn past the end of the splice."""
FILLER = "#9aa9b8"
SPLICE_ANGLE = "#7c95b8"


def plate_length(conn: AngleSplice) -> float:
    """Half length of the splice (joint to the end of the longest plate)."""
    return conn.joint_gap / 2 + max(sp.lev_member + sp.length for _, sp in conn.legs())


def _row_x(conn: AngleSplice, sp) -> list[float]:
    x0 = conn.joint_gap / 2 + sp.lev_member
    return [s * (x0 + i * sp.spacing) for s in (-1.0, 1.0) for i in range(sp.rows)]


def _sides(conn: AngleSplice) -> list[float]:
    """+1 for the angle on +y (the only one of an L), -1 for its mirror in a 2L."""
    return [1.0, -1.0] if conn.kind.double else [1.0]


def _y0(conn: AngleSplice) -> float:
    return conn.back_gap / 2 if conn.kind.double else 0.0


def bolt_points(conn: AngleSplice) -> list[tuple[str, float, float, float]]:
    """(leg, x, y, z) of every bolt, at the faying surface of the angle; a central
    plate bolt (2L-2) appears once."""
    y0 = _y0(conn)
    out = []
    for leg, sp in conn.legs():
        lines = [sp.gage + i * sp.gage2 for i in range(sp.lines)]
        for x in _row_x(conn, sp):
            for u in lines:
                if leg == "v":
                    sides = [1.0] if conn.central("v") else _sides(conn)
                    out += [("v", x, s * y0, u) for s in sides]
                else:
                    out += [("h", x, s * (y0 + u), 0.0) for s in _sides(conn)]
    return out


def _angle(a: Angle, x0: float, x1: float, y0: float, s: float, color: str, name: str,
           z0: float = 0.0) -> list[Part]:
    """Two legs of an angle between x0 and x1 with its heel at (s·y0, z0)."""
    t = a.t
    return [Part(_box(x0, x1, s * y0, s * (y0 + t), z0, z0 + a.leg_v), color, 1.0, name),
            Part(_box(x0, x1, s * (y0 + t), s * (y0 + a.leg_h), z0, z0 + t), color, 1.0,
                 name)]


def parts(conn: AngleSplice) -> list[Part]:
    """Members, plates or splice angles, fillers and bolts."""
    import pyvista as pv

    half = plate_length(conn)
    g = conn.joint_gap / 2
    y0 = _y0(conn)
    out: list[Part] = []
    for s in _sides(conn):
        out += _angle(conn.member_a, -half - MEMBER_EXTRA, -g, y0, s, STEEL, "tramo A")
        out += _angle(conn.member_b, g, half + MEMBER_EXTRA, y0, s, STEEL, "tramo B")
    through: dict[str, float] = {}
    for leg, sp in conn.legs():
        L = g + sp.lev_member + sp.length
        if conn.kind.nested:
            sa = conn.splice_angle
            assert sa is not None
            for s in _sides(conn):
                t = min(conn.member_a.t, conn.member_b.t) + conn.nested_filler
                if leg == "v":
                    out.append(Part(_box(-L, L, s * (y0 + t), s * (y0 + t + sa.t), t,
                                         sa.leg_v + t), SPLICE_ANGLE, 1.0,
                                    "ángulo de empalme"))
                else:
                    out.append(Part(_box(-L, L, s * (y0 + t + sa.t), s * (y0 + t + sa.leg_h),
                                         t, t + sa.t), SPLICE_ANGLE, 1.0,
                                    "ángulo de empalme"))
            through[leg] = sa.t + max(conn.member_a.t, conn.member_b.t)
            continue
        lo = sp.gage - sp.plate_edge
        hi = lo + sp.width
        tp = sp.thickness
        if conn.central(leg):
            out.append(Part(_box(-L, L, -tp / 2, tp / 2, lo, hi), PLATE, 1.0,
                            "placa central"))
            f = conn.central_filler
            if f > 0:
                for s in (1.0, -1.0):
                    for x0, x1 in ((-L, -g), (g, L)):
                        out.append(Part(_box(x0, x1, s * tp / 2, s * (tp / 2 + f), lo, hi),
                                        FILLER, 1.0, "rellenos"))
            through[leg] = conn.back_gap + 2 * max(conn.member_a.t, conn.member_b.t)
            continue
        for s in _sides(conn):
            if leg == "v":
                out.append(Part(_box(-L, L, s * y0, s * (y0 - tp), lo, hi), PLATE, 1.0,
                                "cubreplacas"))
            else:
                out.append(Part(_box(-L, L, s * (y0 + lo), s * (y0 + hi), -tp, 0.0), PLATE,
                                1.0, "cubreplacas"))
        through[leg] = tp + max(conn.member_a.t, conn.member_b.t)
    d = conn.legs()[0][1].bolt.diameter
    for leg, x, y, z in bolt_points(conn):
        length = through[leg] + 2 * d
        if leg == "v":
            direction = (0.0, 1.0, 0.0)
            if conn.central("v"):
                center = (x, 0.0, z)
            else:
                s = 1.0 if y >= 0 else -1.0
                center = (x, y + s * (through[leg] / 2 - _plate_side(conn, "v")), z)
        else:
            direction = (0.0, 0.0, 1.0)
            center = (x, y, through[leg] / 2 - _plate_side(conn, "h"))
        out.append(Part(pv.Cylinder(center=center, direction=direction, radius=d / 2,
                                    height=length, resolution=16), BOLT, 1.0, "pernos"))
    return out


def _plate_side(conn: AngleSplice, leg: str) -> float:
    """Thickness of the element on the outer face of ``leg`` (0 for a nested angle,
    which is on the inner face)."""
    if conn.kind.nested:
        return 0.0
    sp = conn.v if leg == "v" else conn.h
    return sp.thickness if sp is not None else 0.0


def draw(plotter, conn: AngleSplice) -> None:
    for p in parts(conn):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)


def isometric(plotter) -> None:
    """From below and in front of the joint, so both legs and their plates show."""
    plotter.view_xz()
    plotter.camera.azimuth = -30
    plotter.camera.elevation = -25
    plotter.reset_camera()
    plotter.camera.zoom(1.3)


def scene_data(data: dict[str, Any], units) -> AngleSplice:
    """The model of a project entry."""
    from openfemconex import angle_splice_project as asp

    return asp.build(data, units)
