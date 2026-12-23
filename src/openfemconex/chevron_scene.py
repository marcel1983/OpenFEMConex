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

from openfemconex.ar_scene import (
    GUSSET,
    PART_COLORS,
    RESULT_SCALE,
    _prism,
    beam_angles,
    beam_parts,
    brace_end,
    draw_parts,
)
from openfemconex.tb_scene import PLATE, Part, _box

__all__ = ["draw", "draw_results", "isometric", "parts", "render_figures"]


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


# ------------------------------------------------------------------------- CalculiX results
GUSSET_CODE = 3


def draw_results(plotter, vtu, field: str = "von Mises", scale: float = RESULT_SCALE,
                 reset: bool = True, edges: bool = False, whole: bool = False) -> None:
    """One field of a solved chevron connection (``ch_fem``) on its deformed shape."""
    from openfemconex import ar_scene, cb_scene

    if field == "Presión de contacto":
        ar_scene.draw_results(plotter, vtu, field, scale, reset, edges, whole)
        return
    cb_scene.draw_results(plotter, vtu, field, scale, reset, edges, whole, colors=PART_COLORS,
                          view=lambda p: isometric(p, _hangs(vtu)))


def _hangs(vtu) -> bool:
    """Whether every gusset of a .vtu is below the beam."""
    import numpy as np
    import pyvista as pv

    grid = pv.read(str(vtu))
    cells = grid.extract_cells(np.nonzero(grid.cell_data["part"] == GUSSET_CODE)[0])
    return bool(cells.points[:, 2].max() < 0.0)


def _plastic(r) -> str:
    """Caption of the plastic strain."""
    from openfemconex.i18n import tr

    def worst(*ends: str) -> str:
        return f"{100 * max((v for k, v in r.peeq.items() if k.endswith(ends)), default=0.0):.2f}"

    return tr("Deformación plástica equivalente: máx. {v} % en la viga, {g} % en las cartelas, "
              "{p} % en ángulos y atiezadores, {b} % en los arriostres", v=worst("beam"),
              g=worst("gusset"), p=worst("link", "stiffener"), b=worst("brace", "lap"))


def render_figures(out, sides: list, *, scale: float = RESULT_SCALE,
                   size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``ar_fem.ARFemSide``)."""
    from openfemconex import cb_scene

    contact = any(s.model.contacts for s in sides)
    return cb_scene.render_figures(out, sides, scale=scale, size=size, errors=errors,
                                   draw=draw_results, plastic=_plastic, contact=contact)
