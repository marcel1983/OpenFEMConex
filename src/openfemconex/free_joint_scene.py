# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a free joint (PyVista meshes, no solver): the pieces as far as its operations
can be done, in the axes of the joint. The selected bar or operation is drawn in another colour,
and each bar carries its name at its far end. Units: mm."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np

from openfemconex.ar_scene import _cylinder, _prism, draw_parts
from openfemconex.free_joint.concrete import Block
from openfemconex.free_joint.model import FreeJoint
from openfemconex.free_joint.pieces import Partial, Piece, centroid, lengths
from openfemconex.i18n import tr
from openfemconex.sp_scene import WELD
from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part

__all__ = ["draw", "draw_results", "isometric", "parts", "render_figures",
           "selected_names"]

SELECTED = "#e0563b"
SUPPORT = "#7489a3"
CONCRETE = "#b9b4a7"
CLEAR = 0.35
"""Opacity of the concrete, to see its anchors."""


def selected_names(data: Mapping[str, Any], kind: str, index: int) -> set[str]:
    """Pieces and groups that belong to a row of the data: ``kind`` is ``members`` or
    ``operations``."""
    rows = data.get(kind) or ()
    if not 0 <= index < len(rows):
        return set()
    row = rows[index]
    from openfemconex.free_joint_project import walls

    if kind == "members" or row.get("op") == "Shape":
        return set(walls(row))
    return {str(row["name"])} if row.get("name") else set()


def parts(joint: FreeJoint, found: Partial, selected: set[str] | frozenset = frozenset()
          ) -> list[Part]:
    out = []
    for p in found.pieces.values():
        color = PLATE if not p.member else SUPPORT if joint.member(p.member).supported else STEEL
        out.append(Part(_solid(p),
                        SELECTED if p.name in selected else color, 1.0, p.name))
    for b in found.bolts:
        first, last = found.pieces[b.pieces[0]], found.pieces[b.pieces[-1]]
        a = b.point - (first.thickness / 2) * b.axis
        c = b.point + (float((last.origin - first.origin) @ b.axis) + last.thickness / 2) * b.axis
        color, d = SELECTED if b.group in selected else BOLT, b.diameter
        out.append(Part(_cylinder(a - 0.9 * d * b.axis, c + 1.2 * d * b.axis, d), color, 1.0,
                        b.group))
        for q, way in ((a, -1.0), (c, 1.0)):
            out.append(Part(_cylinder(q, q + way * 0.6 * d * b.axis, 1.7 * d), color, 1.0,
                            b.group))
    for e in found.edges:
        if not e.size or np.linalg.norm(e.end - e.start) < 1.0:
            continue
        p, to = found.pieces[e.piece], found.pieces[e.to]
        color = SELECTED if e.group in selected else WELD
        if e.lap:  # the fillet runs beside the plate, on the face of the other piece
            way = -e.faces[0] * p.normal
            offsets = [-(p.thickness / 2) * way]
        else:
            offsets = [face * p.thickness / 2 * p.normal for face in e.faces]
        for o in offsets:
            out.append(Part(_cylinder(e.start + o, e.end + o, max(1.4 * e.size, 4.0)), color, 1.0,
                            to.name + "/" + e.group))
    for b in found.blocks:
        out += _concrete(b, selected)
    return out


def _slab(b: Block, u: tuple[float, float], v: tuple[float, float], w: tuple[float, float]):
    """A box in the axes of a block."""
    return _prism([b.world(p, q, w[0]) for p, q in ((u[0], v[0]), (u[1], v[0]), (u[1], v[1]),
                                                     (u[0], v[1]))], (w[1] - w[0]) * b.axes[2])


def _concrete(b: Block, selected: set[str] | frozenset) -> list[Part]:
    """A block with its grout, its anchors and its shear lug."""
    u0, u1, v0, v1 = b.extent
    pick = b.name in selected
    out = [Part(_slab(b, (u0, u1), (v0, v1), (-b.total, -b.grout or b.front)),
                SELECTED if pick else CONCRETE, CLEAR, b.name)]
    if b.grout:
        u, v = b.size[0] / 2, b.size[1] / 2
        out.append(Part(_slab(b, (-u, u), (-v, v), (-b.grout, 0.0)), CONCRETE, 0.7,
                        b.name + "/" + tr("mortero")))
    for a in b.anchors:
        color, d = SELECTED if a.group in selected else BOLT, a.diameter
        foot, name = b.head_level(a), f"{b.name}/{a.group}"
        top = 0.0 if a.kind == "stud" else b.plate_thickness
        end = top if a.kind == "stud" else top + 1.6 * d
        out.append(Part(_cylinder(b.world(*a.at, foot), b.world(*a.at, end), d), color, 1.0, name))
        heads = [(foot, foot - 0.6 * d)]
        if a.kind == "through":
            foot -= b.far_thickness
            heads = [(foot, foot - 0.9 * d)]
            out.append(Part(_cylinder(b.world(*a.at, foot - 1.4 * d), b.world(*a.at, 0.0), d),
                            color, 1.0, name))
        if a.kind != "stud":
            heads.append((top, top + 0.9 * d))
        for p, q in heads:
            out.append(Part(_cylinder(b.world(*a.at, p), b.world(*a.at, q), 1.7 * d), color, 1.0,
                            name))
    if b.lug is not None:
        lug, half = b.lug, (b.lug.thickness / 2, b.lug.width / 2)
        for way, sides in (("u", half), ("v", half[::-1])):
            if lug.direction in (way, "both"):
                u, v = lug.at
                out.append(Part(_slab(b, (u - sides[0], u + sides[0]), (v - sides[1],
                                                                        v + sides[1]),
                                      (-b.grout - lug.embedment, 0.0)),
                                SELECTED if lug.name in selected else PLATE, 1.0,
                                f"{b.name}/{lug.name}"))
    return out


def _solid(p: Piece):
    """The piece with its thickness and with its openings, without its bolt holes."""
    if not p.openings:
        return _prism([p.world(q, -p.thickness / 2) for q in p.outline], p.thickness * p.normal)
    import pyvista as pv

    points, faces = [], []
    for ring in (p.outline, *p.openings):
        first = len(points)
        points += [(float(x), float(y), 0.0) for x, y in ring]
        faces += [len(ring), *range(first, len(points))]
    # the openings turn the other way, so the triangles stay out of them
    face = pv.PolyData(np.array(points)).delaunay_2d(
        edge_source=pv.PolyData(np.array(points), faces=np.array(faces)))
    face.points = np.array([p.world(q[:2], -p.thickness / 2) for q in points])
    return face.extrude(p.thickness * p.normal, capping=True)


def draw(plotter, joint: FreeJoint, found: Partial,
         selected: set[str] | frozenset = frozenset()) -> None:
    from openfemconex.scenes import STYLE

    draw_parts(plotter, parts(joint, found, selected))
    if joint.members and found.pieces:
        ends = [centroid(m)[0] * m.axes()[1] + centroid(m)[1] * m.axes()[2]
                + 1.06 * lengths(m)[1] * m.axes()[0] for m in joint.members]
        plotter.add_point_labels(np.array(ends), [m.name for m in joint.members], font_size=14,
                                 text_color=STYLE["text"], shape=None, show_points=False,
                                 always_visible=True)


def isometric(plotter) -> None:
    """From the front, a little to the right and above."""
    plotter.view_vector((0.8, -1.25, 0.6), viewup=(0.0, 0.0, 1.0))
    plotter.reset_camera()
    plotter.camera.zoom(0.95)


def draw_results(plotter, vtu, field: str = "von Mises", scale: float = 5.0, reset: bool = True,
                 edges: bool = False, whole: bool = True) -> None:
    """One field of a solved joint on its deformed shape."""
    from openfemconex import cb_scene

    cb_scene.draw_results(plotter, vtu, field, scale, reset, edges, whole,
                          colors={1: SUPPORT, 2: STEEL, 4: PLATE, 5: CONCRETE}, view=isometric)


def _plastic(r) -> str:
    """Caption of the plastic strain."""
    from openfemconex.free_joint_project import piece_label

    name, value = max(r.strain.items(), key=lambda v: v[1], default=("", 0.0))
    return tr("Deformación plástica equivalente: máx. {e} % en {piece}", e=f"{100 * value:.2f}",
              piece=piece_label(name))


def render_figures(out, sides: list, *, scale: float = 5.0, size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``free_joint_project.FemSide``)."""
    from openfemconex import cb_scene

    return cb_scene.render_figures(out, sides, scale=scale, size=size, errors=errors,
                                   draw=draw_results, plastic=_plastic,
                                   contact=any(s.model.contacts for s in sides))
