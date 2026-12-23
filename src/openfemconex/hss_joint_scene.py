# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a welded HSS truss joint (PyVista meshes, no solver).

Axes: x along the chord to the right, y across the truss and z from the axis of the chord to
the first branch. The end of each branch is cut to the surface of the chord (and of the other
branch when they overlap) by following the lines of its wall. Corner radii are not drawn.
Units: mm.
"""

from __future__ import annotations

import math

from openconex.connections.truss.hss_joint import HSSBranch, HSSJoint
from openconex.core.model import HSSKind, HSSShape

from openfemconex.ar_scene import BRACE
from openfemconex.cb_scene import RESULT_SCALE
from openfemconex.hss_scene import _tube
from openfemconex.sp_scene import WELD
from openfemconex.tb_scene import STEEL, Part

__all__ = ["branch_length", "draw", "foot", "draw_results", "isometric", "parts",
           "render_figures"]

SIDE = 24
"""Lines along each wall of a rectangular branch."""


def _half(shape: HSSShape, y: float) -> float:
    """Half depth of the outside of a tube at the distance ``y`` from its middle plane;
    negative outside of it."""
    if abs(y) > shape.bf / 2 + 1e-9:
        return -1.0
    if shape.kind is HSSKind.ROUND:
        return math.sqrt(max((shape.d / 2) ** 2 - y ** 2, 0.0))
    return shape.d / 2


def _section(shape: HSSShape, inset: float) -> list[tuple[float, float]]:
    """Closed outline (a, y) of the wall at ``inset`` from the outside: a in the plane of the
    truss, across the branch."""
    if shape.kind is HSSKind.ROUND:
        r, n = shape.d / 2 - inset, 4 * SIDE
        return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n))
                for i in range(n)]
    a, b = shape.d / 2 - inset, shape.bf / 2 - inset
    corners = ((a, -b), (a, b), (-a, b), (-a, -b))
    return [(p[0] + (q[0] - p[0]) * i / SIDE, p[1] + (q[1] - p[1]) * i / SIDE)
            for p, q in zip(corners, corners[1:] + corners[:1], strict=True)
            for i in range(SIDE)]


def branch_length(joint: HSSJoint, i: int) -> float:
    """Length drawn, from the point where the axis of the branch meets the other axes."""
    b = joint.branches[i]
    return (joint.H / 2 + joint.eccentricity) / b.sin + b.footprint / 2 \
        + 1.8 * max(joint.B, joint.H)


def _axis(joint: HSSJoint, i: int) -> tuple[float, float, float]:
    """(z of the work point, x and z of the unit vector along the branch)."""
    b = joint.branches[i]
    return -joint.eccentricity, joint.leans[i] * math.cos(b.theta), joint.face(i) * b.sin


def _start(joint: HSSJoint, i: int, a: float, y: float) -> float:
    """Distance along the branch at which the line (a, y) of its wall meets the chord, or the
    branch it overlaps."""
    z0, dx, dz = _axis(joint, i)
    # normal to the branch in the plane of the truss: (-dz, dx)
    surface = joint.face(i) * max(_half(joint.chord, y), 0.0)
    s = (surface - z0 - a * dx) / dz
    if not joint.overlapped or i != joint.overlapping:
        return s
    other = joint.branches[1 - i]
    half = _half(other.shape, y)
    if half < 0:
        return s
    _, ox, oz = _axis(joint, 1 - i)
    # distance to the axis of the other branch: linear in s
    at0 = a * (dz * oz + dx * ox)
    slope = -dx * oz + dz * ox
    side = 1.0 if slope > 0 else -1.0
    return max(s, (side * half - at0) / slope)


def _line(joint: HSSJoint, i: int, a: float, y: float, s: float) -> tuple[float, float, float]:
    z0, dx, dz = _axis(joint, i)
    return -a * dz + s * dx, y, z0 + a * dx + s * dz


def foot(joint: HSSJoint, i: int) -> list[tuple[float, float, float]]:
    """Outer edge of the end of a branch, on the chord and on the other branch."""
    b: HSSBranch = joint.branches[i]
    return [_line(joint, i, a, y, _start(joint, i, a, y)) for a, y in _section(b.shape, 0.0)]


def _branch(joint: HSSJoint, i: int) -> Part:
    import numpy as np
    import pyvista as pv

    shape, end = joint.branches[i].shape, branch_length(joint, i)
    rings = []
    for inset, far in ((0.0, False), (0.0, True), (shape.t, True), (shape.t, False)):
        rings.append([_line(joint, i, a, y, end if far else _start(joint, i, a, y))
                      for a, y in _section(shape, inset)])
    n = len(rings[0])
    points = np.array([p for ring in rings for p in ring])
    faces = []
    for k in range(4):  # outside, far end, inside and near end
        for m in range(n):
            j = (m + 1) % n
            q = (k + 1) % 4
            faces += [4, k * n + m, k * n + j, q * n + j, q * n + m]
    return Part(pv.PolyData(points, faces=np.array(faces)), BRACE, 1.0, "diagonales")


def _weld(joint: HSSJoint, i: int) -> Part | None:
    """The fillet as a bead along the foot of the branch."""
    import numpy as np
    import pyvista as pv

    throat = joint.branches[i].weld.effective_throat
    if throat <= 0:
        return None
    line = foot(joint, i)
    mesh = pv.lines_from_points(np.array([*line, line[0]])).tube(radius=0.7 * throat, n_sides=8)
    return Part(mesh, WELD, 1.0, "soldaduras")


def _chord(joint: HSSJoint) -> list[Part]:
    reach = max(abs(p[0]) for i in range(len(joint.branches)) for p in foot(joint, i))
    free = 1.3 * max(joint.B, joint.H)
    x1 = reach + free if joint.end_distance is None else min(
        max(p[0] for i in range(len(joint.branches)) for p in foot(joint, i))
        + joint.end_distance, reach + 3 * free)
    return [Part(p.mesh, STEEL, p.opacity, "cordón")
            for p in _tube(joint.chord, -reach - free, x1, "cordón")]


def parts(joint: HSSJoint) -> list[Part]:
    """Chord, branches and welds."""
    out = _chord(joint)
    for i in range(len(joint.branches)):
        out.append(_branch(joint, i))
        weld = _weld(joint, i)
        if weld is not None:
            out.append(weld)
    return out


def draw(plotter, joint: HSSJoint) -> None:
    for p in parts(joint):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)
        if p.name != "soldaduras":
            plotter.add_mesh(p.mesh.extract_feature_edges(feature_angle=40), color="#33404f",
                             line_width=1.0)


def isometric(plotter) -> None:
    """From the front, a little to the right and above."""
    plotter.view_vector((0.6, -1.3, 0.55), viewup=(0.0, 0.0, 1.0))
    plotter.reset_camera()
    plotter.camera.zoom(1.1)


# ------------------------------------------------------------------------- CalculiX results
PART_COLORS = {1: STEEL, 2: BRACE, 3: BRACE, 4: WELD}
"""Colours of the parts of ``hj_fem`` (chord, branches, fillets)."""


def draw_results(plotter, vtu, field: str = "von Mises", scale: float = RESULT_SCALE,
                 reset: bool = True, edges: bool = False, whole: bool = True) -> None:
    """One field of a solved joint (``hj_fem``) on its deformed shape."""
    from openfemconex import cb_scene

    cb_scene.draw_results(plotter, vtu, field, scale, reset, edges, whole, colors=PART_COLORS,
                          view=isometric)


def _plastic(r) -> str:
    """Caption of the plastic strain."""
    from openfemconex.i18n import tr

    branches = max((v for k, v in r.peeq.items() if k != "chord"), default=0.0)
    return tr("Deformación plástica equivalente: máx. {c} % en el cordón y {d} % en las "
              "diagonales", c=f"{100 * r.peeq['chord']:.2f}", d=f"{100 * branches:.2f}")


def render_figures(out, sides: list, *, scale: float = RESULT_SCALE,
                   size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``hj_fem.HJFemSide``)."""
    from openfemconex import cb_scene

    return cb_scene.render_figures(out, sides, scale=scale, size=size, errors=errors,
                                   draw=draw_results, plastic=_plastic)
