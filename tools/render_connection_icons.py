# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the isometric icons of the connection types (Agregar conexión dialog).

    .venv/bin/python tools/render_connection_icons.py [type ...]

Writes ``src/openfemconex/gui/img/connections/<type>.png``. The pictures are drawn
here from simple boxes and cylinders; they are not taken from any other program.
"""

from __future__ import annotations

from pathlib import Path

import pyvista as pv

from openfemconex import tb_scene
from openfemconex.through_bolt_project import OPPOSITE, build, new_connection
from openfemconex.units import display_units

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "gui" / "img" / "connections"
STEEL, PLATE, BOLT, CONCRETE = tb_scene.STEEL, tb_scene.PLATE, tb_scene.BOLT, tb_scene.CONCRETE
SIZE = (360, 270)


def box(p, bounds, color, opacity=1.0):
    p.add_mesh(pv.Box(bounds=bounds), color=color, opacity=opacity)


def rod(p, center, direction, length, radius, color=BOLT):
    p.add_mesh(pv.Cylinder(center=center, direction=direction, radius=radius, height=length,
                           resolution=20), color=color)


def column_w(p, x0, x1, axis="z", d=320.0, bf=300.0, tf=24.0, tw=15.0):
    """W shape along ``axis`` from x0 to x1, its web along x."""
    if axis == "z":
        box(p, (-d / 2, -d / 2 + tf, -bf / 2, bf / 2, x0, x1), STEEL)
        box(p, (d / 2 - tf, d / 2, -bf / 2, bf / 2, x0, x1), STEEL)
        box(p, (-d / 2 + tf, d / 2 - tf, -tw / 2, tw / 2, x0, x1), STEEL)
    else:  # along x, web vertical
        box(p, (x0, x1, -bf / 2, bf / 2, d / 2 - tf, d / 2), STEEL)
        box(p, (x0, x1, -bf / 2, bf / 2, -d / 2, -d / 2 + tf), STEEL)
        box(p, (x0, x1, -tw / 2, tw / 2, -d / 2 + tf, d / 2 - tf), STEEL)


def base_plate(p):
    box(p, (-450, 450, -450, 450, -700, 0), CONCRETE, 0.45)
    box(p, (-280, 280, -280, 280, 0, 50), PLATE)
    column_w(p, 50, 1000)
    for x in (-220, 220):
        for y in (-150, 150):
            rod(p, (x, y, -200), (0, 0, 1), 400, 19)
            rod(p, (x, y, 70), (0, 0, 1), 40, 34)


def through_bolt(p, opposite=False):
    d = new_connection()
    if opposite:
        d["opposite"] = dict(OPPOSITE)
    tb_scene.draw(p, build(d, display_units("SI_kN_m")))


def shear_tab(p):
    column_w(p, -700, 700, "z", d=320, bf=300)
    box(p, (160, 330, -5, 5, -150, 150), PLATE)
    column_w(p, 180, 1100, "x", d=450, bf=190, tf=14, tw=9)
    for z in (-100, 0, 100):
        rod(p, (290, 0, z), (0, 1, 0), 50, 10)


def shear_double_angle(p):
    column_w(p, -700, 700, "z", d=320, bf=300)
    for y in (-1, 1):  # the two angles: one leg on the beam web, one on the flange
        y0, y1 = sorted((y * 5, y * 13))
        box(p, (160, 260, y0, y1, -150, 150), PLATE)
        y0, y1 = sorted((y * 5, y * 70))
        box(p, (160, 168, y0, y1, -150, 150), PLATE)
    column_w(p, 180, 1100, "x", d=450, bf=190, tf=14, tw=9)
    for z in (-100, 0, 100):
        rod(p, (225, 0, z), (0, 1, 0), 60, 10)
        for y in (-45, 45):
            rod(p, (160, y, z), (1, 0, 0), 40, 10)


def shear_end_plate(p):
    column_w(p, -700, 700, "z", d=320, bf=300)
    box(p, (160, 185, -120, 120, -180, 180), PLATE)  # the end plate, welded to the beam
    column_w(p, 185, 1100, "x", d=450, bf=140, tf=14, tw=9)
    for z in (-120, 0, 120):
        for y in (-90, 90):
            rod(p, (180, y, z), (1, 0, 0), 50, 12)


def shear_seat(p):
    column_w(p, -700, 700, "z", d=320, bf=300)
    column_w(p, 170, 1100, "x", d=450, bf=190, tf=14, tw=9)
    box(p, (160, 260, -100, 100, -241, -225), PLATE)  # seat angle under the beam
    box(p, (160, 176, -100, 100, -400, -241), PLATE)
    box(p, (160, 260, -50, 50, 225, 237), PLATE)  # stability angle on the top flange
    box(p, (160, 172, -50, 50, 237, 330), PLATE)
    for z in (-290, -360):
        for y in (-60, 60):
            rod(p, (170, y, z), (1, 0, 0), 40, 10)


def shear_stiffened_seat(p):
    column_w(p, -700, 700, "z", d=320, bf=300)
    column_w(p, 170, 1100, "x", d=450, bf=190, tf=14, tw=9)
    box(p, (160, 340, -110, 110, -243, -225), PLATE)  # seat plate
    box(p, (160, 340, -9, 9, -560, -243), PLATE)  # stiffener
    box(p, (160, 260, -50, 50, 225, 237), PLATE)
    box(p, (160, 172, -50, 50, 237, 330), PLATE)


def shear_stiffened_seat_bolted(p):
    column_w(p, -700, 700, "z", d=320, bf=300)
    column_w(p, 170, 1100, "x", d=450, bf=190, tf=14, tw=9)
    box(p, (160, 300, -110, 110, -243, -225), PLATE)  # seat plate
    for y in (-1, 1):  # two angles back to back: outstanding legs and legs on the flange
        y0, y1 = sorted((0, y * 10))
        box(p, (160, 290, y0, y1, -480, -243), PLATE)
        y0, y1 = sorted((0, y * 90))
        box(p, (160, 170, y0, y1, -480, -243), PLATE)
        for z in (-290, -360, -430):
            rod(p, (175, y * 50, z), (1, 0, 0), 40, 10)
    box(p, (160, 260, -50, 50, 225, 237), PLATE)
    box(p, (160, 172, -50, 50, 237, 330), PLATE)


def column_hss(p, x0, x1, b=300.0, t=14.0):
    """Square HSS along z, its loaded face on x = 160 (as the W flange of the others)."""
    box(p, (160 - t, 160, -b / 2, b / 2, x0, x1), STEEL)
    box(p, (160 - b, 160 - b + t, -b / 2, b / 2, x0, x1), STEEL)
    for y in (-1, 1):
        y0, y1 = sorted((y * b / 2, y * (b / 2 - t)))
        box(p, (160 - b + t, 160 - t, y0, y1, x0, x1), STEEL)


def _hanging_beam(p):
    column_w(p, 180, 1100, "x", d=450, bf=190, tf=14, tw=9)


def shear_tab_hss(p):
    column_hss(p, -700, 700)
    box(p, (160, 330, -17, -5, -150, 150), PLATE)
    _hanging_beam(p)
    for z in (-100, 0, 100):
        rod(p, (290, 0, z), (0, 1, 0), 50, 10)


def shear_through_plate(p):
    column_hss(p, -700, 700)
    box(p, (-215, 330, -17, -5, -150, 150), PLATE)  # it comes out of the back of the tube
    _hanging_beam(p)
    for z in (-100, 0, 100):
        rod(p, (290, 0, z), (0, 1, 0), 50, 10)


def shear_double_angle_hss(p, sides=(-1, 1)):
    column_hss(p, -700, 700)
    for y in sides:
        y0, y1 = sorted((y * 5, y * 15))
        box(p, (160, 265, y0, y1, -150, 150), PLATE)
        y0, y1 = sorted((y * 5, y * 105))
        box(p, (160, 170, y0, y1, -150, 150), PLATE)
    _hanging_beam(p)
    for z in (-100, 0, 100):
        rod(p, (225, 0, z), (0, 1, 0), 60, 10)


def shear_single_angle_hss(p):
    shear_double_angle_hss(p, (-1,))


def shear_seat_hss(p):
    column_hss(p, -700, 700)
    column_w(p, 170, 1100, "x", d=450, bf=190, tf=14, tw=9)
    box(p, (160, 260, -75, 75, -241, -225), PLATE)  # welded seat angle
    box(p, (160, 176, -75, 75, -430, -241), PLATE)
    box(p, (160, 260, -50, 50, 225, 237), PLATE)
    box(p, (160, 172, -50, 50, 237, 330), PLATE)


def shear_stiffened_seat_hss(p):
    column_hss(p, -700, 700)
    column_w(p, 170, 1100, "x", d=450, bf=190, tf=14, tw=9)
    box(p, (160, 320, -90, 90, -243, -225), PLATE)  # seat plate
    box(p, (160, 320, -8, 8, -540, -243), PLATE)  # stiffener
    box(p, (160, 260, -50, 50, 225, 237), PLATE)
    box(p, (160, 172, -50, 50, 237, 330), PLATE)


def shear_bent_plate(p):
    import math

    box(p, (-10, 0, -600, 600, -196, 196), STEEL)  # girder along y: web and flanges
    box(p, (-105, 95, -600, 600, 196, 210), STEEL)
    box(p, (-105, 95, -600, 600, -210, -196), STEEL)
    beam = pv.MultiBlock()
    for bounds in ((30, 900, -95, 95, 186, 200), (30, 900, -95, 95, -200, -186),
                   (30, 900, -5, 5, -186, 186)):
        beam.append(pv.Box(bounds=bounds))
    angle = math.degrees(math.atan2(6, 12))
    for block in beam:
        p.add_mesh(block.rotate_z(angle, point=(0, 0, 0)), color=STEEL)
    box(p, (5, 15, -110, -10, -110, 110), PLATE)  # plate B on the girder web
    box(p, (5, 15, 10, 120, -110, 110), PLATE)  # plate A
    for y in (-70, 80):
        for z in (-70, 0, 70):
            rod(p, (10, y, z), (1, 0, 0), 40, 10)


def moment_end_plate(p):
    column_w(p, -800, 800, "z", d=320, bf=300)
    box(p, (160, 185, -110, 110, -290, 290), PLATE)
    column_w(p, 185, 1100, "x", d=460, bf=190, tf=16, tw=9)
    for z in (-265, -195, 195, 265):
        for y in (-70, 70):
            rod(p, (175, y, z), (1, 0, 0), 90, 11)


def _splice(p, member, configuration="bolted"):
    from openfemconex import sp_scene
    from openfemconex.splice_project import build, new_connection

    data = new_connection(member=member, configuration=configuration)
    for part in sp_scene.parts(build(data, display_units("US"))):
        p.add_mesh(part.mesh, color=part.color)


def splice_beam(p):
    _splice(p, "beam")


def splice_column(p):
    _splice(p, "column")


def splice_beam_cjp(p):
    _splice(p, "beam", "cjp")


def splice_beam_welded(p):
    _splice(p, "beam", "welded_plates")


def splice_beam_end_plate(p):
    _splice(p, "beam", "end_plate")


def splice_column_groove(p):
    _splice(p, "column", "groove")


def splice_column_shop(p):
    _splice(p, "column", "shop_welded")


def splice_column_butt(p):
    from openfemconex import sp_scene
    from openfemconex.splice_project import STIFFENERS, build, new_connection

    data = new_connection(member="column", configuration="butt_plate")
    data["stiffeners"] = dict(STIFFENERS, count=3)
    for part in sp_scene.parts(build(data, display_units("US"))):
        p.add_mesh(part.mesh, color=part.color)


def truss_support_hss(p):
    from openfemconex import tr_scene
    from openfemconex.truss_project import new_connection

    conn, geometry = tr_scene.scene_data(new_connection(), display_units("SI"))
    for part in tr_scene.parts(conn, geometry):
        p.add_mesh(part.mesh, color=part.color)


def truss_support_w(p):
    from openfemconex import tr_scene
    from openfemconex.truss_project import KIND_W, new_connection

    conn, geometry = tr_scene.scene_data(new_connection("", KIND_W), display_units("SI"))
    for part in tr_scene.parts(conn, geometry):
        p.add_mesh(part.mesh, color=part.color)


def _angle_splice(p, kind):
    from openfemconex import angle_scene
    from openfemconex.angle_splice_project import new_connection

    conn = angle_scene.scene_data(new_connection("", kind), display_units("SI"))
    for part in angle_scene.parts(conn):
        p.add_mesh(part.mesh, color=part.color)


def splice_angle(p):
    _angle_splice(p, "splice_angle")


def splice_double_angle(p):
    _angle_splice(p, "splice_double_angle")


def _hss_splice(p, kind):
    from openfemconex import hss_scene
    from openfemconex.hss_splice_project import new_connection

    conn = hss_scene.scene_data(new_connection("", kind), display_units("SI"))
    for part in hss_scene.parts(conn):
        p.add_mesh(part.mesh, color=part.color)


def _column_on_beam(p, kind):
    from openfemconex import cb_scene
    from openfemconex.column_on_beam_project import new_connection

    conn = cb_scene.scene_data(new_connection("", kind), display_units("SI"))
    for part in cb_scene.parts(conn):
        p.add_mesh(part.mesh, color=part.color, opacity=part.opacity)


def _beam_on_column(p, kind):
    from openfemconex import bc_scene
    from openfemconex.beam_on_column_project import build, new_connection

    for part in bc_scene.parts(build(new_connection("", kind), display_units("SI"))):
        p.add_mesh(part.mesh, color=part.color, opacity=part.opacity)


def _bracing(p, kind):
    from openfemconex import ar_scene
    from openfemconex.bracing_project import new_connection

    conn = ar_scene.scene_data(new_connection("", kind), display_units("SI"))
    for part in ar_scene.parts(conn):
        p.add_mesh(part.mesh, color=part.color, opacity=part.opacity)


def _chevron(p, kind):
    from openfemconex import chevron_scene
    from openfemconex.chevron_project import build, new_connection

    for part in chevron_scene.parts(build(new_connection("", kind), display_units("SI"))):
        p.add_mesh(part.mesh, color=part.color, opacity=part.opacity)


def _embedded(p, kind):
    from openfemconex import embedded_plate_scene
    from openfemconex.embedded_plate_project import build, new_connection

    for part in embedded_plate_scene.parts(build(new_connection("", kind), display_units("SI"))):
        p.add_mesh(part.mesh, color=part.color, opacity=part.opacity)


def _hss_joint(p, kind):
    from openfemconex import hss_joint_scene
    from openfemconex.hss_joint_project import build, new_connection

    data = new_connection("", kind)
    data["branch_1"]["size"] = "1/2 in"  # visible at the size of the icon
    for part in hss_joint_scene.parts(build(data, display_units("SI"))):
        p.add_mesh(part.mesh, color=part.color, opacity=part.opacity)


def _hss_moment(p, kind):
    from openfemconex import hss_moment_scene
    from openfemconex.hss_moment_project import build, layout, new_connection

    data, units = new_connection("", kind), display_units("SI")
    data["two_sided"] = False
    if kind == "moment_hss_diaphragm":  # welded, to tell it from the through plates
        data["plates"].update(joint="fillet", top_width="5 in", bottom_width="8 in")
    for part in hss_moment_scene.parts(build(data, units), layout(data, units)):
        p.add_mesh(part.mesh, color=part.color, opacity=part.opacity)


def _gusset_joint(p, kind):
    from openfemconex import gusset_joint_scene
    from openfemconex.gusset_joint_project import build, new_connection

    data = new_connection("", kind, "kt" if kind == "plate_joint_tee" else "k")
    if kind == "plate_joint_angles":  # bolts tell it from the tee
        data["chord"].update(joint="bolts", bolt_diameter="1 in")
        data["left"].update(kind="double_angle", bolt_diameter="1 in")
    if kind == "plate_joint_column":
        data["configuration"] = "both"
    for part in gusset_joint_scene.parts(build(data, display_units("SI"))):
        p.add_mesh(part.mesh, color=part.color, opacity=part.opacity)


def _welded_moment(p, kind):
    from openconex.units import UnitSystem

    from openfemconex import welded_moment, wm_scene

    data = welded_moment.new_connection("", kind)
    data["column_side"]["two_sided"] = False
    for part in wm_scene.parts(welded_moment.build(data, UnitSystem())):
        p.add_mesh(part.mesh, color=part.color, opacity=part.opacity)


WELDED_MOMENT = ("moment_welded_flange", "moment_wuf_w", "moment_rbs",
                 "moment_welded_flange_plate", "moment_bfp")
BRACING = ("bracing_plates", "bracing_angles", "bracing_welded", "bracing_web", "bracing_hss",
           "bracing_hss_through")
EMBEDDED = ("embedded_wall", "embedded_column")
CHEVRON = ("chevron_inverted", "chevron_v", "chevron_x")
HSS_MOMENTS = ("moment_hss_diaphragm", "moment_hss_direct", "moment_hss_through",
               "moment_hss_wt", "moment_hss_internal")
HSS_JOINTS = ("tube_joint_ty", "tube_joint_x", "tube_joint_k_gap", "tube_joint_k_overlap")
GUSSET_JOINTS = ("plate_joint_angles", "plate_joint_tee", "plate_joint_hss",
                 "plate_joint_seat", "plate_joint_column")
COLUMNS_ON_BEAM = ("column_on_beam_bolted", "column_on_beam_stiffened",
                   "column_on_beam_welded", "column_on_beam_through", "column_on_beam_hss")
BEAMS_ON_COLUMN = ("beam_on_column_bolted", "beam_on_column_stiffened",
                   "beam_on_column_welded", "beam_on_column_end")
HSS_SPLICES = ("splice_hss_round_flange", "splice_hss_flange_two_sides",
               "splice_hss_flange_four_sides", "splice_hss_groove", "splice_hss_butt_plate",
               "splice_hss_through_plate", "splice_hss_side_plates")


def free_joint(p):
    """A column with three bars in three planes."""
    from openfemconex import free_joint_project, free_joint_scene

    data = free_joint_project.new_connection()
    data["members"][0]["length"] = "450 mm"
    data["members"] += [
        free_joint_project.new_member("d", section="W8X21", azimuth=180.0, slope=40.0),
        free_joint_project.new_member("e", section="W8X21", azimuth=-90.0, roll=12.0)]
    data["operations"] += [
        free_joint_project.new_operation("Cut", member="d", to="columna.bottom"),
        free_joint_project.new_operation("Cut", member="e", to="columna.web")]
    joint, found = free_joint_project.draft(data, display_units("SI_kN_m"))
    for part in free_joint_scene.parts(joint, found):
        p.add_mesh(part.mesh.compute_normals(auto_orient_normals=True, split_vertices=True),
                   color=part.color, ambient=0.45)


TYPES = {
    "free_joint": free_joint,
    "base_plate": base_plate,
    "through_bolt": through_bolt,
    "shear_tab": shear_tab,
    "shear_double_angle": shear_double_angle,
    "shear_end_plate": shear_end_plate,
    "shear_bent_plate": shear_bent_plate,
    "shear_seat": shear_seat,
    "shear_stiffened_seat": shear_stiffened_seat,
    "shear_stiffened_seat_bolted": shear_stiffened_seat_bolted,
    "shear_tab_hss": shear_tab_hss,
    "shear_through_plate": shear_through_plate,
    "shear_double_angle_hss": shear_double_angle_hss,
    "shear_single_angle_hss": shear_single_angle_hss,
    "shear_seat_hss": shear_seat_hss,
    "shear_stiffened_seat_hss": shear_stiffened_seat_hss,
    "moment_end_plate": moment_end_plate,
    "splice_beam": splice_beam,
    "splice_column": splice_column,
    "splice_beam_cjp": splice_beam_cjp,
    "splice_beam_welded": splice_beam_welded,
    "splice_beam_end_plate": splice_beam_end_plate,
    "splice_column_groove": splice_column_groove,
    "splice_column_shop": splice_column_shop,
    "splice_column_butt": splice_column_butt,
    "splice_angle": splice_angle,
    "splice_double_angle": splice_double_angle,
    **{k: (lambda p, k=k: _hss_splice(p, k)) for k in HSS_SPLICES},
    **{k: (lambda p, k=k: _column_on_beam(p, k)) for k in COLUMNS_ON_BEAM},
    **{k: (lambda p, k=k: _beam_on_column(p, k)) for k in BEAMS_ON_COLUMN},
    **{k: (lambda p, k=k: _welded_moment(p, k)) for k in WELDED_MOMENT},
    **{k: (lambda p, k=k: _bracing(p, k)) for k in BRACING},
    **{k: (lambda p, k=k: _chevron(p, k)) for k in CHEVRON},
    **{k: (lambda p, k=k: _embedded(p, k)) for k in EMBEDDED},
    **{k: (lambda p, k=k: _hss_joint(p, k)) for k in HSS_JOINTS},
    **{k: (lambda p, k=k: _hss_moment(p, k)) for k in HSS_MOMENTS},
    **{k: (lambda p, k=k: _gusset_joint(p, k)) for k in GUSSET_JOINTS},
    "truss_support_hss": truss_support_hss,
    "truss_support_w": truss_support_w,
}


ZOOM = {"through_bolt": 1.0, "splice_beam": 1.3, "splice_column": 1.2, "splice_beam_cjp": 1.3,
        "splice_beam_welded": 1.3, "splice_column_groove": 1.2, "splice_column_shop": 1.2,
        "splice_column_butt": 1.2,
        "shear_bent_plate": 0.9, "truss_support_hss": 0.95,
        "truss_support_w": 0.95, "splice_angle": 1.1, "splice_double_angle": 1.05,
        **dict.fromkeys(HSS_SPLICES, 0.95), **dict.fromkeys(COLUMNS_ON_BEAM, 1.0),
        **dict.fromkeys(BEAMS_ON_COLUMN, 1.12),
        **dict.fromkeys(WELDED_MOMENT, 1.15), **dict.fromkeys(BRACING, 1.25),
        **dict.fromkeys(CHEVRON, 1.3),
        **dict.fromkeys(EMBEDDED, 1.25),
        **dict.fromkeys(HSS_JOINTS, 1.15), **dict.fromkeys(GUSSET_JOINTS, 1.2)}
BELOW = ("shear_seat", "shear_stiffened_seat", "shear_stiffened_seat_bolted",
         "shear_seat_hss", "shear_stiffened_seat_hss")


def main(names: list[str] | None = None) -> None:
    """Render every icon, or only ``names`` (types given on the command line)."""
    OUT.mkdir(parents=True, exist_ok=True)
    for name, draw in TYPES.items():
        if names and name not in names:
            continue
        p = pv.Plotter(off_screen=True, window_size=SIZE)
        p.set_background("white")
        draw(p)
        if name.startswith("truss_support"):
            from openfemconex import tr_scene

            tr_scene.isometric(p)
        elif name in COLUMNS_ON_BEAM:
            from openfemconex import cb_scene

            cb_scene.isometric(p)
        elif name in BEAMS_ON_COLUMN:
            from openfemconex import bc_scene

            bc_scene.isometric(p)
        elif name == "free_joint":
            from openfemconex import free_joint_scene

            free_joint_scene.isometric(p)
        elif name in BRACING:
            from openfemconex import ar_scene

            ar_scene.isometric(p, web=name == "bracing_web")
        elif name in CHEVRON:
            from openfemconex import chevron_scene

            chevron_scene.isometric(p, below=name == "chevron_inverted")
        elif name in EMBEDDED:
            from openfemconex import embedded_plate_scene

            embedded_plate_scene.isometric(p)
        elif name in HSS_JOINTS:
            from openfemconex import hss_joint_scene

            hss_joint_scene.isometric(p)
        elif name in GUSSET_JOINTS:
            from openfemconex import gusset_joint_scene

            gusset_joint_scene.isometric(p)
        elif name in HSS_SPLICES:
            from openfemconex import hss_scene

            hss_scene.isometric(p)
        elif name in ("splice_angle", "splice_double_angle"):
            from openfemconex import angle_scene

            angle_scene.isometric(p)
        else:
            tb_scene.isometric(p)
        if name in BELOW:  # the seat is under the beam: look at it from below
            p.view_vector((0.9, 1.0, -0.3), viewup=(0.0, 0.0, 1.0))
            p.reset_camera()
        p.camera.zoom(ZOOM.get(name, 1.25))
        p.screenshot(str(OUT / f"{name}.png"), transparent_background=True)
        p.close()
        print(name)


if __name__ == "__main__":
    import sys

    main(sys.argv[1:])
