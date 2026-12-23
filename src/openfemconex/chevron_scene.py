# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of the chevron braces at a beam (PyVista meshes, no solver).

Axes: x along the beam to the right from the work point, y across the beam and z up from
its axis. The gussets lie in the plane y = 0. Fillet welds and corner radii are not drawn.
Units: mm.
"""

from __future__ import annotations

from openconex.connections.bracing.chevron import (
    ChevronGusset,
    ChevronJoint,
    placed_braces,
    plate_outline,
)

from openfemconex.ar_scene import GUSSET, _prism, beam_angles, beam_parts, brace_end, draw_parts
from openfemconex.tb_scene import PLATE, Part, _box

__all__ = ["draw", "isometric", "parts"]


def _gusset_parts(joint: ChevronJoint, role: str, g: ChevronGusset) -> list[Part]:
    import numpy as np

    sign, t = 1.0 if role == "upper" else -1.0, g.thickness
    half = joint.beam.d / 2

    def point(u: float, w: float, y: float):
        return np.array([u, y, sign * (half + g.gap + w)])

    outline = [point(u, w, -t / 2) for u, w in plate_outline(joint, role)]
    out = [Part(_prism(outline, (0.0, t, 0.0)), GUSSET, 1.0, "cartela")]
    for side, brace in placed_braces(joint, role).items():
        way = 1.0 if side == "right" else -1.0
        out += brace_end(brace, 0.0, lambda p, y=0.0, way=way: point(way * p[0], p[1], y),
                         "arriostre")
    if g.angles is not None:
        out += beam_angles(joint.beam, g.angles, g.angles.start - g.left_edge, sign, t)
    return out


def _stiffeners(joint: ChevronJoint, role: str, g: ChevronGusset) -> list[Part]:
    st = g.stiffeners
    if st is None:
        return []
    b, sign = joint.beam, 1.0 if role == "upper" else -1.0
    z0 = b.d / 2 - b.tf
    z = sorted((sign * z0, -sign * z0 if st.full_depth else 0.0))
    out = []
    for x in (g.right_edge - st.inset, st.inset - g.left_edge):
        for s in (1.0, -1.0):
            y = sorted((s * b.tw / 2, s * (b.tw / 2 + st.width)))
            out.append(Part(_box(x - st.thickness / 2, x + st.thickness / 2, *y, *z), PLATE, 1.0,
                            "atiezadores"))
    return out


def parts(joint: ChevronJoint) -> list[Part]:
    """Beam, gussets, braces, angles, bolts and stiffeners."""
    reach = max(abs(u) for role, _ in joint.gussets() for u, _ in plate_outline(joint, role))
    x = reach + 1.0 * joint.beam.d
    out = beam_parts(joint.beam, -x, x)
    for role, g in joint.gussets():
        out += _gusset_parts(joint, role, g) + _stiffeners(joint, role, g)
    return out


def draw(plotter, joint: ChevronJoint) -> None:
    draw_parts(plotter, parts(joint))


def isometric(plotter, below: bool = False) -> None:
    """From the front and above, or from ``below`` when the gusset hangs from the beam."""
    plotter.view_vector((0.55, -1.3, -0.3 if below else 0.45), viewup=(0.0, 0.0, 1.0))
    plotter.reset_camera()
    plotter.camera.zoom(1.1)
