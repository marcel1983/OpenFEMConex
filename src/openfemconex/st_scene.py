# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a single-plate shear connection (PyVista meshes) and the pictures of
its CalculiX results.

Axes: x along the beam (the face of the support at x = 0, the beam towards +x), y
across the beam, z up with z = 0 at the top of the beam. The plate lies against one
side of the beam web (y > 0). Units: mm.
"""

from __future__ import annotations

import numpy as np

from openfemconex.i18n import tr as _tr
from openfemconex.shear_tab_project import ShearTab
from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _box

__all__ = ["draw", "draw_results", "isometric", "parts", "plate_width", "render_figures"]

SUPPORT = "#a9b7c8"


def plate_width(st: ShearTab) -> float:
    """Horizontal size of the plate (a, the gage between lines and l_eh) or of the leg
    of the angles on the beam web."""
    if st.double_angle:
        return st.legs[0]
    if st.end_plate:
        return st.plate.thickness
    if st.seat:
        return st.legs[0]
    if st.bent_plate:
        return max(st.plate.plate_a.leg_beam, st.plate.plate_b.leg_beam)
    p = st.plate
    return p.a + (st.lines - 1) * st.gage + p.leh


def _beam(st: ShearTab, length: float) -> list[Part]:
    """The supported beam from its end (x = setback), with the cope cut out."""
    b = st.beam
    d, bf, tf, tw = b.d, b.bf, b.tf, b.tw
    x0, x1 = st.setback, st.setback + length
    cope = st.cope
    c = cope.length if cope else 0.0
    top = cope.top if cope else 0.0
    bottom = cope.bottom if cope else 0.0
    out: list[Part] = []
    # flanges begin after the cope
    out.append(Part(_box(x0 + (c if top > 0 else 0.0), x1, -bf / 2, bf / 2, -tf, 0.0), STEEL,
                    1.0, "viga"))
    out.append(Part(_box(x0 + (c if bottom > 0 else 0.0), x1, -bf / 2, bf / 2, -d, -d + tf),
                    STEEL, 1.0, "viga"))
    # the web: the coped part from the end, then the full web
    if c > 0 and (top > 0 or bottom > 0):
        out.append(Part(_box(x0, x0 + c, -tw / 2, tw / 2, -d + max(bottom, tf),
                             -max(top, tf)), STEEL, 1.0, "viga"))
        x0 += c
    out.append(Part(_box(x0, x1, -tw / 2, tw / 2, -d + tf, -tf), STEEL, 1.0, "viga"))
    return out


def _support(st: ShearTab, height: float) -> list[Part]:
    s, b = st.support, st.beam
    d, bf, tf, tw = s.d, s.bf, s.tf, s.tw
    zc = -b.d / 2
    lo, hi = zc - height / 2, zc + height / 2
    if st.support_kind == "hss_column":  # the tube, its loaded face on x = 0
        B, H = (s.bf, s.d) if st.hss_face == "B" else (s.d, s.bf)
        t = s.t
        boxes = [_box(-t, 0, -B / 2, B / 2, lo, hi), _box(-H, -H + t, -B / 2, B / 2, lo, hi),
                 _box(-H + t, -t, B / 2 - t, B / 2, lo, hi),
                 _box(-H + t, -t, -B / 2, -B / 2 + t, lo, hi)]
    elif st.support_kind == "column_flange":
        boxes = [_box(-tf, 0, -bf / 2, bf / 2, lo, hi), _box(-d, -d + tf, -bf / 2, bf / 2, lo, hi),
                 _box(-d + tf, -tf, -tw / 2, tw / 2, lo, hi)]
    elif st.support_kind == "column_web":
        xc = -tw / 2
        boxes = [_box(-tw, 0, -d / 2 + tf, d / 2 - tf, lo, hi),
                 _box(xc - bf / 2, xc + bf / 2, d / 2 - tf, d / 2, lo, hi),
                 _box(xc - bf / 2, xc + bf / 2, -d / 2, -d / 2 + tf, lo, hi)]
    else:  # girder web, the girder runs along y
        xc = -tw / 2
        z1 = st.top_offset
        z0 = z1 - d
        half = max(1.5 * b.d, 2 * b.bf)
        boxes = [_box(xc - bf / 2, xc + bf / 2, -half, half, z1 - tf, z1),
                 _box(xc - bf / 2, xc + bf / 2, -half, half, z0, z0 + tf),
                 _box(-tw, 0, -half, half, z0 + tf, z1 - tf)]
    return [Part(m, SUPPORT, 1.0, "apoyo") for m in boxes]


def _plate_and_bolts(st: ShearTab) -> list[Part]:
    import pyvista as pv

    p, tw = st.plate, st.beam.tw
    tp = p.thickness
    back = 0.0
    if st.through:  # the plate comes out of the back face of the tube
        from openfemconex.shear_tab_fem import through_overhang

        back = -st.tube[1] - through_overhang(st)
    out = [Part(_box(back, plate_width(st), tw / 2, tw / 2 + tp, -st.plate_bottom,
                     -st.plate_top), PLATE, 1.0, "placa")]
    db = p.bolt.diameter
    y0, y1 = -tw / 2 - 0.9 * db, tw / 2 + tp + 0.9 * db
    for x, z in st.bolt_points():
        out.append(Part(pv.Cylinder(center=(x, (y0 + y1) / 2, -z), direction=(0, 1, 0),
                                    radius=db / 2, height=y1 - y0, resolution=24),
                        BOLT, 1.0, "pernos"))
        for yn in (y0 + 0.45 * db, y1 - 0.45 * db):
            out.append(Part(pv.Cylinder(center=(x, yn, -z), direction=(0, 1, 0),
                                        radius=0.85 * db, height=0.9 * db, resolution=6),
                            BOLT, 1.0, "pernos"))
    return out


def _angles_and_bolts(st: ShearTab) -> list[Part]:
    """The angles (heel on the support face), the bolts through the beam web and the
    bolts through the support legs (none when they are welded to the tube)."""
    import pyvista as pv

    p, tw = st.plate, st.beam.tw
    t = p.thickness
    leg_beam, leg_support = st.legs
    z0, z1 = -st.plate_bottom, -st.plate_top
    out = []
    for side in (1,) if st.single_angle else (-1, 1):
        y_in, y_out = sorted((side * tw / 2, side * (tw / 2 + t)))
        out.append(Part(_box(0.0, leg_beam, y_in, y_out, z0, z1), PLATE, 1.0, "ángulos"))
        y_in, y_out = sorted((side * tw / 2, side * (tw / 2 + leg_support)))
        out.append(Part(_box(0.0, t, y_in, y_out, z0, z1), PLATE, 1.0, "ángulos"))
    db = p.bolt.diameter
    y1 = tw / 2 + t + 0.9 * db
    y0 = -tw / 2 - 0.9 * db if st.single_angle else -y1
    for x, z in st.bolt_points():
        out.append(Part(pv.Cylinder(center=(x, (y0 + y1) / 2, -z), direction=(0, 1, 0),
                                    radius=db / 2, height=y1 - y0, resolution=24), BOLT, 1.0,
                        "pernos"))
        for yn in (y0 + 0.45 * db, y1 - 0.45 * db):
            out.append(Part(pv.Cylinder(center=(x, yn, -z), direction=(0, 1, 0),
                                        radius=0.85 * db, height=0.9 * db, resolution=6),
                            BOLT, 1.0, "pernos"))
    return out + _support_bolts(st, t)


def _end_plate_and_bolts(st: ShearTab) -> list[Part]:
    """The end plate on the support face (the beam welded to it) and its two bolt
    lines through the support."""
    p = st.plate
    out = [Part(_box(0.0, p.thickness, -st.width / 2, st.width / 2, -st.plate_bottom,
                     -st.plate_top), PLATE, 1.0, "placa")]
    return out + _support_bolts(st, p.thickness)


def _seat_and_angles(st: ShearTab) -> list[Part]:
    """The seat under the bottom flange (angle, or seat plate on its stiffener), its
    bolts, and the stability angle on the top flange."""
    p, d = st.plate, st.beam.d
    out: list[Part] = []
    if st.configuration == "seated":
        t, half = p.thickness, p.length / 2
        out += [Part(_box(0.0, st.legs[0], -half, half, -d - t, -d), PLATE, 1.0, "asiento"),
                Part(_box(0.0, t, -half, half, -d - st.legs[1], -d - t), PLATE, 1.0,
                     "asiento")]
        if st.bolted_seat:
            out += _support_bolts(st, t)
    elif st.angle_stiffener:
        from openconex.connections.shear.stiffened_seat import seat_plate_width

        tsp, half = p.seat_plate_thickness, seat_plate_width(p) / 2
        t, top, bottom = p.thickness, -d - tsp, -d - tsp - p.length
        out.append(Part(_box(0.0, p.width, -half, half, top, -d), PLATE, 1.0, "asiento"))
        for sign in (-1, 1):  # outstanding legs back to back, legs on the support face
            y0, y1 = sorted((0.0, sign * t))
            out.append(Part(_box(0.0, p.width, y0, y1, bottom, top), PLATE, 1.0,
                            "rigidizador"))
            y0, y1 = sorted((0.0, sign * p.angle_leg))
            out.append(Part(_box(0.0, t, y0, y1, bottom, top), PLATE, 1.0, "rigidizador"))
        out += _support_bolts(st, t)
    else:
        from openconex.connections.shear.stiffened_seat import seat_plate_width

        tsp, half = p.seat_plate_thickness, seat_plate_width(p) / 2
        out += [Part(_box(0.0, p.width, -half, half, -d - tsp, -d), PLATE, 1.0, "asiento"),
                Part(_box(0.0, p.width, -p.thickness / 2, p.thickness / 2, -d - p.length,
                          -d - tsp), PLATE, 1.0, "rigidizador")]
    # stability angle: one leg on the top flange, the other against the support
    leg, ta, half = p.top_angle_leg, p.top_angle_thickness, p.top_angle_length / 2
    out += [Part(_box(0.0, leg, -half, half, 0.0, ta), PLATE, 1.0, "ángulo superior"),
            Part(_box(0.0, ta, -half, half, ta, leg), PLATE, 1.0, "ángulo superior")]
    return out


def _bent_plates(st: ShearTab) -> list[Part]:
    """The two bent plates: a leg on the support face through each bolt row and a leg
    along the skewed beam web, welded to it (the bend drawn as a sharp corner)."""
    sbp, tw = st.plate, st.beam.tw
    s, c = np.sin(st.skew), np.cos(st.skew)
    z0, z1 = -st.plate_bottom, -st.plate_top
    out: list[Part] = []
    for bp, y_row, side in ((sbp.plate_a, st.bent_rows()[0], 1),
                            (sbp.plate_b, st.bent_rows()[1], -1)):
        t = bp.thickness
        offset = side * (tw / 2 + t / 2)  # plate mid-plane from the web centreline
        # where the leg on the web meets the leg on the support (x = t on the face)
        x0 = (t + offset * s) / c
        corner = (x0 * c - offset * s, x0 * s + offset * c)
        edge = y_row + np.sign(y_row - corner[1]) * bp.leh
        lo, hi = sorted((corner[1], edge))
        out.append(Part(_box(0.0, t, lo, hi, z0, z1), PLATE, 1.0, "placas dobladas"))
        leg = _box(x0, x0 + bp.leg_beam, offset - t / 2, offset + t / 2, z0, z1)
        out.append(Part(leg.rotate_z(np.degrees(st.skew), point=(0.0, 0.0, 0.0)), PLATE, 1.0,
                        "placas dobladas"))
    return out + _support_bolts(st, sbp.plate_b.thickness)


def _support_bolts(st: ShearTab, t: float) -> list[Part]:
    """Bolts along x through the support and a part of thickness ``t`` on its face."""
    import pyvista as pv

    db = st.bolt.diameter
    out = []
    if st.support_kind == "column_flange":
        back = st.support.tf
    else:
        back = st.support.tw
    for y, z in st.support_bolt_points():
        x0, x1 = -back - 0.9 * db, t + 0.9 * db
        out.append(Part(pv.Cylinder(center=((x0 + x1) / 2, y, -z), direction=(1, 0, 0),
                                    radius=db / 2, height=x1 - x0, resolution=24),
                        BOLT, 1.0, "pernos"))
        for xn in (x0 + 0.45 * db, x1 - 0.45 * db):
            out.append(Part(pv.Cylinder(center=(xn, y, -z), direction=(1, 0, 0),
                                        radius=0.85 * db, height=0.9 * db, resolution=6),
                            BOLT, 1.0, "pernos"))
    return out


def parts(st: ShearTab) -> list[Part]:
    """Meshes of the support, the beam, the plate and the bolts."""
    b = st.beam
    length = max(2.2 * b.d, plate_width(st) + 2 * b.d / 2)
    if st.double_angle:
        connection = _angles_and_bolts(st)
    elif st.end_plate:
        connection = _end_plate_and_bolts(st)
    elif st.seat:
        connection = _seat_and_angles(st)
    elif st.bent_plate:
        connection = _bent_plates(st)
    else:
        connection = _plate_and_bolts(st)
    return _support(st, max(3.0 * b.d, st.support.d)) + _skewed_beam(st, length) + connection


def _skewed_beam(st: ShearTab, length: float) -> list[Part]:
    """The beam, turned about z by the skew (square cut, its end corner at the setback)."""
    if not st.skew:
        return _beam(st, length)
    import dataclasses

    s, c = np.sin(st.skew), np.cos(st.skew)
    start = (st.setback + st.beam.bf / 2 * s) / c
    beam = _beam(dataclasses.replace(st, setback=start), length)
    return [Part(p.mesh.rotate_z(np.degrees(st.skew), point=(0.0, 0.0, 0.0)), p.color,
                 p.opacity, p.name) for p in beam]


def draw(plotter, st: ShearTab) -> None:
    for p in parts(st):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)


def isometric(plotter) -> None:
    # from the side of the plate (+y), a little above the beam
    plotter.view_vector((0.9, 1.0, 0.45), viewup=(0.0, 0.0, 1.0))
    plotter.reset_camera()


# ------------------------------------------------------------------ CalculiX results
RESULT_SCALE = 5.0
"""Default magnification of the displacements in the result pictures (the deflection
of the beam is large next to the slip of the bolts)."""


def draw_results(plotter, vtu, st: ShearTab, field: str = "von Mises",
                 scale: float = RESULT_SCALE, reset: bool = True, edges: bool = False,
                 whole: bool = False) -> None:
    """One field of a solved model on its deformed shape (displacements × ``scale``),
    with the support drawn as solved (fixed). ``field`` is a key of
    ``scenes.FIELDS``; ``"Modelo"`` draws the parts in colour (with ``edges``, the
    mesh). Only the connection and the beam next to it, unless ``whole``."""
    import pyvista as pv

    from openfemconex.scenes import FIELDS

    grid = pv.read(str(vtu))
    if not whole:
        # the concrete of an embedded plate hides the studs: half of it is drawn
        reach = plate_width(st) + 1.5 * st.beam.d
        grid = grid.extract_cells(np.nonzero(grid.cell_centers().points[:, 0] < reach)[0])
        if "part" in grid.cell_data and (grid.cell_data["part"] == 4).any():
            side = grid.cell_centers().points[:, 1] > -st.beam.tw / 2
            near = np.abs(grid.cell_centers().points[:, 2] + st.beam.d / 2) < 1.2 * st.beam.d
            grid = grid.extract_cells(np.nonzero((grid.cell_data["part"] != 4)
                                                 | (side & near))[0])
    real = "part" in grid.cell_data and bool((grid.cell_data["part"] == 3).any())
    if not real:  # a rigid support: drawn as it is, it does not move
        for p in _support(st, 1.6 * st.beam.d):
            plotter.add_mesh(p.mesh, color=p.color, opacity=0.35, show_edges=False)
    if field == "Modelo":
        colours = {1: PLATE, 2: STEEL, 3: SUPPORT, 4: "#b5b5ad"}
        for part, colour in colours.items():
            if not (grid.cell_data["part"] == part).any():
                continue
            piece = grid.threshold((part - 0.5, part + 0.5), scalars="part")
            plotter.add_mesh(piece, color=colour, show_edges=edges, edge_color="#404040",
                             line_width=0.5)
    else:
        name, title, cmap = FIELDS[field]
        if "U" in grid.point_data and scale:
            grid = grid.warp_by_vector("U", factor=scale)
        if name == "U":
            grid.point_data["|U|"] = np.linalg.norm(grid.point_data["U"], axis=1)
            name = "|U|"
        plotter.add_mesh(grid, scalars=name, cmap=cmap, show_edges=False,
                         scalar_bar_args={"title": _tr(title), "color": "black", "vertical": True,
                                          "position_x": 0.86, "position_y": 0.15})
    if reset:
        isometric(plotter)


def render_figures(out, sides: list, st: ShearTab, *, scale: float = RESULT_SCALE,
                   size: tuple[int, int] = (1100, 800),
                   errors: list[str] | None = None) -> dict[str, list[tuple[str, str]]]:
    """Report figures of the CalculiX models (``shear_tab_fem.FemSide`` with a .vtu):
    under ``""`` the model and its mesh, under each .vtu file name the von Mises
    stress, the plastic strain and the displacements. Without PyVista or OpenGL it
    returns what it could draw."""
    from pathlib import Path

    from openfemconex.i18n import tr
    from openfemconex.scenes import FIELDS, _save_trimmed

    try:
        import pyvista as pv
    except ImportError as exc:
        if errors is not None:
            errors.append(f"PyVista: {exc}")
        return {}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    figures: dict[str, list[tuple[str, str]]] = {}

    def shot(name: str, field: str, vtu, edges: bool = False) -> str:
        plotter = pv.Plotter(off_screen=True, window_size=list(size))
        try:
            plotter.set_background("white")
            draw_results(plotter, vtu, st, field, scale, edges=edges)
            _save_trimmed(plotter.screenshot(None, return_img=True), out / name)
        finally:
            plotter.close()
        return name

    solved = [s for s in sides if s.vtu is not None and Path(s.vtu).exists()]
    try:
        if solved:
            first = solved[0].vtu
            figures[""] = [
                (tr("Modelo de elementos finitos (vista isométrica)"),
                 shot("fem_modelo.png", "Modelo", first)),
                (tr("Malla de elementos finitos (vista isométrica)"),
                 shot("fem_malla.png", "Modelo", first, True))]
        for side in solved:
            vtu, r = Path(side.vtu), side.results
            stem = "fem_" + "".join(ch if ch.isalnum() else "_" for ch in vtu.stem)
            entries = [
                ("von Mises", tr("Esfuerzo de von Mises (deformada × {s})", s=f"{scale:g}")),
                ("Deformación plástica", tr(
                    "Deformación plástica equivalente: máx. {p} % en la placa, {b} % en la "
                    "viga", p=f"{100 * r.plate_peeq:.2f}", b=f"{100 * r.beam_peeq:.2f}")),
                ("Desplazamiento", tr("Desplazamiento total (deformada × {s})",
                                      s=f"{scale:g}"))]
            figures[vtu.name] = [
                (caption, shot(f"{stem}_{FIELDS[field][0]}.png", field, vtu))
                for field, caption in entries]
    except Exception as exc:  # no OpenGL context: the report goes without (some) figures
        if errors is not None:
            errors.append(f"{type(exc).__name__}: {exc}")
    return figures
