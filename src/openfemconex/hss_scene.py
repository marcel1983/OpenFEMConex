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

from openconex.connections.splice.hss import HSSSplice, HSSSpliceKind, bolt_positions
from openconex.core.model import HSSKind, HSSShape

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


def parts(conn: HSSSplice) -> list[Part]:
    """Tubes, plates and bolts."""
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

