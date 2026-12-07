# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Help figure of the column butt plate with stiffeners (help topic 10): the 3D scene of
the template splice, the same picture for both languages (no text in it).

Run with a display or ``xvfb-run``: ``python tools/render_butt_plate_help.py``."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "src" / "openfemconex" / "help" / "img"


def main() -> None:
    import pyvista as pv
    from openconex.units import UnitSystem

    from openfemconex import sp_scene
    from openfemconex.splice_project import STIFFENERS, build, new_connection

    data = new_connection(member="column", configuration="butt_plate")
    data["stiffeners"] = dict(STIFFENERS, count=3)
    splice = build(data, UnitSystem())
    p = pv.Plotter(off_screen=True, window_size=(900, 640))
    p.set_background("white")
    for part in sp_scene.parts(splice):
        p.add_mesh(part.mesh, color=part.color, smooth_shading=False, show_edges=True,
                   edge_color="#333333", line_width=0.5)
    p.camera_position = "iso"
    p.camera.azimuth = 25
    p.camera.elevation = 12
    p.reset_camera()
    p.camera.zoom(2.2)
    for lang in ("es", "en"):
        p.screenshot(str(IMG / lang / "empalme_placa_tope.png"))
    p.close()


if __name__ == "__main__":
    main()
