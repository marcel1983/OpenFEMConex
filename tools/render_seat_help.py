# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Render the 3D pictures of the bolted stiffened seat and of the stiffened seat on an HSS
column for help topic 08.

    xvfb-run -a .venv/bin/python tools/render_seat_help.py

Writes ``src/openfemconex/help/img/<lang>/corte_simple_asiento_rigidizado_apernado.png``
and ``corte_simple_asiento_hss.png`` (the same picture in Spanish and English: they have
no text) from the scene of the program with the template of each configuration.
"""

from __future__ import annotations

from pathlib import Path

import pyvista as pv
from openconex.units import UnitSystem

from openfemconex import shear_tab_project as stp
from openfemconex import st_scene

OUT = Path(__file__).resolve().parents[1] / "src" / "openfemconex" / "help" / "img"


PICTURES = {"bolted_stiffened_seat": "corte_simple_asiento_rigidizado_apernado.png",
            "stiffened_seat_hss": "corte_simple_asiento_hss.png"}


def main() -> None:
    for template, name in PICTURES.items():
        render(template, name)


def render(template: str, name: str) -> None:
    st = stp.build(stp.new_connection(configuration=template), UnitSystem())
    p = pv.Plotter(off_screen=True, window_size=(900, 650))
    p.set_background("white")
    st_scene.draw(p, st)
    p.view_vector((0.9, 1.0, -0.35), viewup=(0, 0, 1))
    p.reset_camera()
    focal = (0.0, 0.0, -st.beam.d - 0.35 * st.legs[1])  # look at the seat
    pos, old = p.camera.position, p.camera.focal_point
    p.camera.focal_point = focal
    p.camera.position = tuple(pos[i] - old[i] + focal[i] for i in range(3))
    p.camera.zoom(2.0)
    for lang in ("es", "en"):
        path = OUT / lang / name
        p.screenshot(str(path))
        print(path)
    p.close()


if __name__ == "__main__":
    main()
