# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a welded or flange-plated moment connection (PyVista, no solver).

Same axes as :mod:`openfemconex.ep_scene`: x along the beam (the column face at x = 0,
the beam towards +x), y across the beam, z up. A beam framing to the column web sees
the web face at x = 0 and the column flanges at y = ±d/2. Units: mm.
"""

from __future__ import annotations

from openconex.connections.moment.fr_moment import ColumnFace, FlangeDetail, MomentConnection

from openfemconex.ep_scene import COLUMN, INCH, STIFFENER, _column, _column_plates, isometric
from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _box

__all__ = ["beam_start", "draw", "isometric", "parts", "setback", "web_bolt_line"]

WELD = "#c7903a"


def setback(mc: MomentConnection) -> float:
    """Gap between the column face and the beam end: none for CJP flanges, 1/2 in. for
    flange plates."""
    return 0.0 if mc.detail is FlangeDetail.WELDED_FLANGE else 0.5 * INCH


def beam_start(mc: MomentConnection) -> float:
    """Distance from the column face (the web face for the weak axis) to the beam end: past
    the connection plates when the CJP flanges frame to the column web."""
    if mc.support is ColumnFace.WEB and mc.detail is FlangeDetail.WELDED_FLANGE:
        return mc.column.bf / 2 - mc.column.tw / 2 + mc.plate_extension
    return setback(mc)


def web_bolt_line(mc: MomentConnection) -> float:
    """Distance from the column face to the bolt line of the web plate (3 in. past the
    beam end)."""
    return beam_start(mc) + 3 * INCH


def _cyl(center, direction, radius, height):
    import pyvista as pv

    return pv.Cylinder(center=center, direction=direction, radius=radius, height=height,
                       resolution=20)


def _beam(mc: MomentConnection, x0: float, length: float) -> list[Part]:
    beam = mc.beam
    d, bf, tf, tw = beam.d, beam.bf, beam.tf, beam.tw
    x1 = x0 + length
    out = [Part(_box(x0, x1, -tw / 2, tw / 2, -d / 2 + tf, d / 2 - tf), STEEL, 1.0, "viga")]
    s = mc.seismic
    rbs = s is not None and s.connection.value == "rbs" and s.rbs_b > 0
    for z0, z1 in ((d / 2 - tf, d / 2), (-d / 2, -d / 2 + tf)):
        if not rbs:
            out.append(Part(_box(x0, x1, -bf / 2, bf / 2, z0, z1), STEEL, 1.0, "viga"))
            continue
        a, b, c = s.rbs_a, s.rbs_b, s.rbs_c
        out += [Part(_box(x0, x0 + a, -bf / 2, bf / 2, z0, z1), STEEL, 1.0, "viga"),
                Part(_box(x0 + a, x0 + a + b, -bf / 2 + c, bf / 2 - c, z0, z1), STEEL, 1.0,
                     "sección reducida"),
                Part(_box(x0 + a + b, x1, -bf / 2, bf / 2, z0, z1), STEEL, 1.0, "viga")]
    return out


def _web_plate(mc: MomentConnection) -> list[Part]:
    w, beam = mc.web, mc.beam
    if w is None:
        return []
    xb = web_bolt_line(mc)
    y0 = beam.tw / 2
    out = [Part(_box(0.0, xb + w.leh, y0, y0 + w.thickness, -w.length / 2, w.length / 2),
                PLATE, 1.0, "placa del alma")]
    z_top = w.length / 2 - (w.length - w.lev - (w.rows - 1) * w.spacing)
    db = w.bolt.diameter
    for i in range(w.rows):
        z = z_top - i * w.spacing
        out.append(Part(_cyl((xb, 0.0, z), (0, 1, 0), db / 2, beam.tw + w.thickness + 2.4 * db),
                        BOLT, 1.0, "pernos"))
    return out


def _flange_plates(mc: MomentConnection) -> list[Part]:
    beam = mc.beam
    out: list[Part] = []
    if mc.detail is FlangeDetail.WELDED_FLANGE:
        # CJP welds: a thin band at the column face
        for z0, z1 in ((beam.d / 2 - beam.tf, beam.d / 2), (-beam.d / 2, -beam.d / 2 + beam.tf)):
            out.append(Part(_box(0.0, 4.0, -beam.bf / 2, beam.bf / 2, z0, z1), WELD, 1.0,
                            "soldadura CJP"))
        return out
    sb = setback(mc)
    bolted = mc.detail is FlangeDetail.BOLTED_FLANGE_PLATE
    for plate, sign in ((mc.top, 1.0), (mc.bottom or mc.top, -1.0)):
        if plate is None:
            continue
        if bolted:
            length = sb + mc.beam_lev + (mc.rows - 1) * mc.spacing + mc.plate_lev
        else:
            length = sb + plate.weld_length
        z0 = sign * beam.d / 2
        out.append(Part(_box(0.0, length, -plate.width / 2, plate.width / 2, z0,
                             z0 + sign * plate.thickness), PLATE, 1.0, "placas de ala"))
    if bolted and mc.bolt is not None:
        db = mc.bolt.diameter
        t = max(p.thickness for p in (mc.top, mc.bottom or mc.top) if p is not None)
        for i in range(mc.rows):
            x = sb + mc.beam_lev + i * mc.spacing
            for y in (-mc.gage / 2, mc.gage / 2):
                for sign in (1.0, -1.0):
                    zc = sign * (beam.d / 2 - beam.tf / 2 + t / 2)
                    out.append(Part(_cyl((x, y, zc), (0, 0, 1), db / 2, beam.tf + t + 2 * db),
                                    BOLT, 1.0, "pernos"))
    return out


def _column_web(mc: MomentConnection, height: float) -> list[Part]:
    """Column seen from its web (beam framing to the web), with the connection plates."""
    c, beam = mc.column, mc.beam
    d, bf, tf, tw = c.d, c.bf, c.tf, c.tw
    out = [Part(_box(-tw, 0.0, -d / 2 + tf, d / 2 - tf, -height / 2, height / 2), COLUMN, 1.0,
                "columna"),
           Part(_box(-tw / 2 - bf / 2, -tw / 2 + bf / 2, d / 2 - tf, d / 2, -height / 2,
                     height / 2), COLUMN, 1.0, "columna"),
           Part(_box(-tw / 2 - bf / 2, -tw / 2 + bf / 2, -d / 2, -d / 2 + tf, -height / 2,
                     height / 2), COLUMN, 1.0, "columna")]
    reach = bf / 2 - tw / 2 + mc.plate_extension
    for plate, z in ((mc.top, beam.d / 2 - beam.tf / 2), (mc.bottom or mc.top,
                                                          -beam.d / 2 + beam.tf / 2)):
        if plate is None or mc.detail is not FlangeDetail.WELDED_FLANGE:
            continue
        t = plate.thickness
        out.append(Part(_box(0.0, reach, -d / 2 + tf, d / 2 - tf, z - t / 2, z + t / 2),
                        STIFFENER, 1.0, "placas de conexión"))
    return out


def parts(mc: MomentConnection) -> list[Part]:
    """Column, its stiffening, the beam (two with ``two_sided``), flange and web plates,
    welds and bolts."""
    beam = mc.beam
    height = max(3.0 * beam.d, beam.d + 2 * mc.column.d)
    length = 2.4 * beam.d
    if mc.seismic is not None and mc.seismic.rbs_b > 0:
        length = max(length, mc.seismic.rbs_a + mc.seismic.rbs_b + beam.d)
    if mc.support is ColumnFace.WEB:
        x0 = beam_start(mc)
        out = _column_web(mc, height)
        side = _beam(mc, x0, length) + _web_plate(mc)
        if mc.detail is not FlangeDetail.WELDED_FLANGE:
            side += _flange_plates(mc)
        return out + side
    distance = getattr(mc, "column_top_distance", None)  # end_plate_project.column_top
    out = _column(mc, height, None if distance is None else beam.d / 2 + distance)
    out += _column_plates(mc)
    side = _beam(mc, setback(mc), length) + _web_plate(mc) + _flange_plates(mc)
    out += side
    if mc.two_sided:
        xc = -mc.column.d / 2
        for p in side:
            out.append(Part(p.mesh.reflect((1, 0, 0), point=(xc, 0, 0)), p.color, p.opacity,
                            p.name))
    return out


def draw(plotter, mc: MomentConnection) -> None:
    for p in parts(mc):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)


# ------------------------------------------------------------------ CalculiX results
RESULT_SCALE = 20.0
PART_COLORS = {1: STEEL, 2: COLUMN, 3: PLATE, 4: STIFFENER, 5: STIFFENER, 6: PLATE}
"""Colours of the parts of ``wm_fem`` (beam, column, web plate, continuity, doubler and flange
plates)."""


def draw_results(plotter, vtu, field: str = "von Mises", scale: float = RESULT_SCALE,
                 reset: bool = True, edges: bool = False, whole: bool = False) -> None:
    """One field of a solved welded moment connection (``wm_fem``) on its deformed
    shape; the layout of the .vtu is that of ``cb_fem``."""
    from openfemconex import cb_scene

    if field == "Presión de contacto":  # no contact in this model
        field = "von Mises"
    cb_scene.draw_results(plotter, vtu, field, scale, reset, edges, whole,
                          colors=PART_COLORS, view=isometric)


def _plastic(r) -> str:
    from openfemconex.i18n import tr

    column = max(r.peeq.get(k, 0.0) for k in ("flange", "web", "continuity", "doubler"))
    return tr("Deformación plástica equivalente: máx. {m} % en la viga, {c} % en la "
              "columna, {p} % en la placa del alma", m=f"{100 * r.peeq.get('beam', 0.0):.2f}",
              c=f"{100 * column:.2f}", p=f"{100 * r.peeq.get('plate', 0.0):.2f}")


def render_figures(out, sides: list, *, scale: float = RESULT_SCALE,
                   size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``wm_fem.FemSide``), as those of
    ``cb_scene.render_figures``."""
    from openfemconex import cb_scene

    return cb_scene.render_figures(out, sides, scale=scale, size=size, errors=errors,
                                   draw=draw_results, plastic=_plastic)
