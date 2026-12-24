# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a truss joint with a gusset plate (PyVista meshes, no solver).

Axes: x along the chord to the right from the node, y across the truss and z from the axis
of the chord towards the members. The gusset lies in the plane y = 0. Fillets are drawn as
beads along their lines; corner radii are not drawn. Units: mm.
"""

from __future__ import annotations

from openconex.connections.bracing.brace import frame_of
from openconex.connections.truss.gusset_joint import (
    AngleChord,
    GussetJoint,
    HSSChord,
    JointMember,
    TeeChord,
    placed_members,
)

from openfemconex.ar_scene import (
    GUSSET,
    PART_COLORS,
    RESULT_SCALE,
    _cylinder,
    _prism,
    brace_end,
    draw_parts,
)
from openfemconex.gusset_joint_project import plate_outline
from openfemconex.hss_scene import _tube
from openfemconex.sp_scene import WELD
from openfemconex.tb_scene import BOLT, STEEL, Part, _box

__all__ = ["draw", "draw_results", "isometric", "parts", "render_figures"]


def _bead(p, q, size: float, name: str = "soldaduras") -> Part:
    return Part(_cylinder(p, q, 0.9 * size), WELD, 1.0, name)


def _chord(joint: GussetJoint, x0: float, x1: float) -> list[Part]:
    chord, tg = joint.chord, joint.thickness
    e = chord.e
    if isinstance(chord, HSSChord):
        return [Part(p.mesh, STEEL, p.opacity, "cordón")
                for p in _tube(chord.shape, x0, x1, "cordón")]
    if isinstance(chord, TeeChord):
        z0 = e - chord.d
        return [Part(_box(x0, x1, -chord.tw / 2, chord.tw / 2, z0 + chord.tf, e), STEEL, 1.0,
                     "cordón"),
                Part(_box(x0, x1, -chord.bf / 2, chord.bf / 2, z0, z0 + chord.tf), STEEL, 1.0,
                     "cordón")]
    shape = chord._shape
    other, z0 = shape["d"] + shape["b"] - chord.leg, e - chord.leg
    out = []
    for s in (1.0, -1.0):
        for a, b, top in ((tg / 2, tg / 2 + chord.t, e),
                          (tg / 2 + chord.t, tg / 2 + other, z0 + chord.t)):
            out.append(Part(_box(x0, x1, *sorted((s * a, s * b)), z0, top), STEEL, 1.0,
                            "cordón"))
    return out


def _chord_joint(joint: GussetJoint) -> list[Part]:
    """Welds or bolts between the gusset and the chord."""
    chord, half = joint.chord, joint.thickness / 2
    e, um = chord.e, joint.middle_edge
    if isinstance(chord, TeeChord):
        return []

    def line(length: float, z: float, size: float) -> list[Part]:
        return [_bead((um - length / 2, s * half, z), (um + length / 2, s * half, z), size)
                for s in (1.0, -1.0)]

    if isinstance(chord, HSSChord):
        levels = (e, e - chord.shape.d) if chord.through else (e,)
        return [p for z in levels for p in line(joint.length, z, chord.weld)]
    if chord.bolts is None:
        out = line(chord.toe_length or joint.length, e, chord.weld)
        if chord.heel_length > 0:
            out += line(chord.heel_length, e - chord.leg, chord.weld)
        return out
    b = chord.bolts
    d, grip = b.bolt.diameter, half + chord.t + 0.7 * b.bolt.diameter
    first = um - (b.rows - 1) * b.pitch / 2
    return [Part(_cylinder((x, -grip, z), (x, grip, z), d), BOLT, 1.0, "pernos del cordón")
            for x in (first + i * b.pitch for i in range(b.rows))
            for z in (e - chord.leg + chord.heel + k * b.gage for k in range(b.lines))]


def _member_welds(m: JointMember, at) -> list[Part]:
    f, half = frame_of(m, -m.offset), m.gusset.thickness / 2
    lines: list[tuple[tuple[float, float], tuple[float, float]]] = []
    if m.fillets is not None:
        heel, toe = -m.axis_heel, m.section.leg - m.axis_heel
        lines = [((m.tip, heel), (m.tip + m.fillets.heel, heel)),
                 ((m.tip, toe), (m.tip + m.fillets.toe, toe))]
        if m.fillets.end:
            lines.append(((m.tip, heel), (m.tip, toe)))
    elif m.slotted:
        h = m.section.height / 2
        lines = [((m.tip, a), (m.tip + m.weld_length, a)) for a in (h, -h)]
    both = (1.0, -1.0) if m.section.kind.value != "angle" else (-1.0,)
    return [_bead(at(f.at(*p), s * half), at(f.at(*q), s * half), m.weld)
            for p, q in lines for s in both]


def parts(joint) -> list[Part]:
    """Chord, gusset, members, bolts and welds, and the splice or the support of the truss
    (:mod:`openfemconex.truss_end_scene`)."""
    import numpy as np

    if not isinstance(joint, GussetJoint):
        from openfemconex import truss_end_scene

        return truss_end_scene.parts(joint)

    node, t = joint.chord.e, joint.thickness
    outline = plate_outline(joint)
    depth = {AngleChord: "leg", TeeChord: "d"}.get(type(joint.chord))
    h = getattr(joint.chord, depth) if depth else joint.chord.shape.d  # type: ignore[union-attr]
    us = [u for u, _ in outline]
    out = _chord(joint, min(us) - 1.5 * h, max(us) + 1.5 * h)
    plate = [np.array([u, -t / 2, node + w]) for u, w in outline]
    out.append(Part(_prism(plate, (0.0, t, 0.0)), GUSSET, 1.0, "cartela"))
    for side, m in placed_members(joint).items():
        way = -1.0 if side == "left" else 1.0

        def at(p, y: float = 0.0, way: float = way):
            return np.array([way * p[0], y, node + p[1]])

        out += brace_end(m, -m.offset, at, "barras") + _member_welds(m, at)
    return out + _chord_joint(joint)


def draw(plotter, joint) -> None:
    items = parts(joint)
    draw_parts(plotter, [p for p in items if p.name != "soldaduras"])
    for p in items:
        if p.name == "soldaduras":
            plotter.add_mesh(p.mesh, color=p.color, smooth_shading=False)


def isometric(plotter) -> None:
    """From the front, a little to the right and above."""
    plotter.view_vector((0.55, -1.3, 0.5), viewup=(0.0, 0.0, 1.0))
    plotter.reset_camera()
    plotter.camera.zoom(1.1)


# ------------------------------------------------------------------------- results
def draw_results(plotter, vtu, field: str = "von Mises", scale: float = RESULT_SCALE,
                 reset: bool = True, edges: bool = False, whole: bool = False) -> None:
    """One field of a solved joint (``gj_fem``) on its deformed shape."""
    from openfemconex import ar_scene, cb_scene

    if field == "Presión de contacto":
        ar_scene.draw_results(plotter, vtu, field, scale, reset, edges, whole)
        return
    cb_scene.draw_results(plotter, vtu, field, scale, reset, edges, whole, colors=PART_COLORS,
                          view=isometric)


def _plastic(r) -> str:
    """Caption of the plastic strain."""
    from openfemconex.i18n import tr

    def worst(*ends: str) -> str:
        return f"{100 * max((v for k, v in r.peeq.items() if k.endswith(ends)), default=0.0):.2f}"

    if "beam" not in r.peeq:  # against a column
        text = tr("Deformación plástica equivalente: máx. {c} % en la columna, {g} % en la "
                  "cartela, {b} % en las barras", c=worst("column"), g=worst("gusset"),
                  b=worst("brace", "lap"))
        if "column.link" in r.peeq:
            text += tr(", {p} % en la placa o los ángulos que la unen a la columna",
                       p=worst("column.link"))
        return text
    text = tr("Deformación plástica equivalente: máx. {c} % en el cordón, {g} % en la cartela, "
              "{b} % en las barras", c=worst("beam"), g=worst("gusset"), b=worst("brace", "lap"))
    if "chord_plate.link" in r.peeq:
        text += tr(", {p} % en la placa de las alas", p=worst("chord_plate.link"))
    if below := set(r.peeq) & {"seat.link", "seat.stiffener", "cap.link", "column"}:
        text += tr(", {p} % en el asiento y su apoyo", p=worst(*below))
    return text


def render_figures(out, sides: list, *, scale: float = RESULT_SCALE,
                   size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``ar_fem.ARFemSide``)."""
    from openfemconex import cb_scene

    contact = any(s.model.contacts for s in sides)
    return cb_scene.render_figures(out, sides, scale=scale, size=size, errors=errors,
                                   draw=draw_results, plastic=_plastic, contact=contact)
