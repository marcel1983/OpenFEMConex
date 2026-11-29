# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D picture of a single-plate shear connection (PyVista meshes, no solver).

Axes: x along the beam (the face of the support at x = 0, the beam towards +x), y
across the beam, z up with z = 0 at the top of the beam. The plate lies against one
side of the beam web (y > 0). Units: mm.
"""

from __future__ import annotations

from openfemconex.shear_tab_project import ShearTab
from openfemconex.tb_scene import BOLT, PLATE, STEEL, Part, _box

__all__ = ["draw", "isometric", "parts", "plate_width"]

SUPPORT = "#a9b7c8"


def plate_width(st: ShearTab) -> float:
    """Horizontal size of the plate: a, the gage between lines and l_eh."""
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
    if st.support_kind == "column_flange":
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
    out = [Part(_box(0.0, plate_width(st), tw / 2, tw / 2 + tp, -st.plate_bottom,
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


def parts(st: ShearTab) -> list[Part]:
    """Meshes of the support, the beam, the plate and the bolts."""
    b = st.beam
    length = max(2.2 * b.d, plate_width(st) + 2 * b.d / 2)
    return _support(st, max(3.0 * b.d, st.support.d)) + _beam(st, length) + \
        _plate_and_bolts(st)


def draw(plotter, st: ShearTab) -> None:
    for p in parts(st):
        plotter.add_mesh(p.mesh, color=p.color, opacity=p.opacity, smooth_shading=False,
                         show_edges=False)


def isometric(plotter) -> None:
    # from the side of the plate (+y), a little above the beam
    plotter.view_vector((0.9, 1.0, 0.45), viewup=(0.0, 0.0, 1.0))
    plotter.reset_camera()
