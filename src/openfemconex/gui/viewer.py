# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""3D view of the model, the mesh and the FEM results (PyVista)."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from openfemconex.i18n import tr
from openfemconex.mesh import Mesh
from openfemconex.model import BasePlateModel
from openfemconex.results import Results
from openfemconex.scenes import FIELDS, STYLE, draw_model, draw_results, grid_from_mesh

__all__ = ["FIELDS", "Viewer", "grid_from_mesh"]


class Viewer(QWidget):
    """The 3D widget; without OpenGL (tests, OPENFEMCONEX_NO_3D) it is a placeholder."""

    options_changed = Signal()
    """The dimensions or anchor numbers were switched on or off."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.plotter = None
        self.description = ""
        layout.addWidget(self._toolbar())
        if os.environ.get("OPENFEMCONEX_NO_3D"):
            self._label = QLabel(tr("Visor 3D desactivado"))
            self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(self._label, 1)
            return
        from pyvistaqt import QtInteractor

        self.plotter = QtInteractor(self)
        self.set_dark(False)
        layout.addWidget(self.plotter.interactor, 1)

    def _toolbar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("viewerBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(6, 2, 6, 2)
        row.setSpacing(2)
        self.buttons: dict[str, QToolButton] = {}
        for key, text, tip, slot in (
                ("zoom_in", "＋", "Acercar", lambda: self.zoom(1.25)),
                ("zoom_out", "－", "Alejar", lambda: self.zoom(0.8)),
                ("fit", tr("Centrar"), "Centrar el modelo y ajustarlo a la vista", self.fit),
                ("iso", tr("Isométrica"), "Vista isométrica", lambda: self.view("iso")),
                ("top", tr("Planta"), "Vista en planta (desde arriba)", lambda: self.view("xy")),
                ("front", tr("Frente"), "Vista de frente (plano x-z)", lambda: self.view("xz")),
                ("side", tr("Lateral"), "Vista lateral (plano y-z)", lambda: self.view("yz"))):
            b = QToolButton()
            b.setText(text)
            b.setToolTip(tr(tip))
            b.setAutoRaise(True)
            b.clicked.connect(lambda _=False, f=slot: f())
            if key.startswith("zoom"):
                font = b.font()
                font.setPointSizeF(font.pointSizeF() * 1.3)
                font.setBold(True)
                b.setFont(font)
            self.buttons[key] = b
            row.addWidget(b)
        row.addSpacing(12)
        self.dims = QCheckBox(tr("Cotas"))
        self.dims.setChecked(True)
        self.dims.setToolTip(tr("Dimensiones de la placa y del arreglo de anclajes"))
        self.numbers = QCheckBox(tr("Números de anclaje"))
        self.numbers.setChecked(True)
        self.numbers.setToolTip(tr("Número de cada anclaje en posiciones libres (por "
                                   "coordenadas), como en la tabla de anclajes y en la de "
                                   "fuerzas"))
        for box in (self.dims, self.numbers):
            box.toggled.connect(lambda _=False: self.options_changed.emit())
            row.addWidget(box)
        row.addStretch(1)
        return bar

    # ------------------------------------------------------------------ camera
    def zoom(self, factor: float) -> None:
        if self.plotter is not None:
            self.plotter.camera.zoom(factor)
            self.plotter.reset_camera_clipping_range()
            self.plotter.render()

    def fit(self) -> None:
        """Bring the whole model back into the view, keeping the direction of sight."""
        if self.plotter is not None:
            self.plotter.reset_camera()
            self.plotter.render()

    def view(self, name: str) -> None:
        if self.plotter is None:
            return
        {"iso": self.plotter.view_isometric, "xy": self.plotter.view_xy,
         "xz": self.plotter.view_xz, "yz": self.plotter.view_yz}[name]()
        self.plotter.reset_camera()
        self.plotter.render()

    def set_dark(self, dark: bool) -> None:
        """Background and text colours of the 3D scene for the light or dark theme."""
        STYLE["text"] = "white" if dark else "black"
        STYLE["dims"] = "#7fb3ff" if dark else "#1f5fa8"
        if self.plotter is not None:
            if dark:
                self.plotter.set_background("#1e2228", top="#2c333d")
            else:
                self.plotter.set_background("#f4f6f8", top="#dfe6ee")

    def close_plotter(self) -> None:
        if self.plotter is not None:
            self.plotter.close()
            self.plotter = None

    # ------------------------------------------------------------------ helpers
    def _begin(self, description: str) -> bool:
        self.description = description
        if self.plotter is None:
            self._label.setText(description)
            return False
        self.plotter.clear()
        return True

    # ------------------------------------------------------------------ views
    def show_model(self, model: BasePlateModel, mesh: Mesh, edges: bool = False,
                   reset: bool = True, length=None, numbers: bool = True) -> None:
        """``length`` formats the dimensions; ``numbers`` allows the anchor numbers."""
        if not self._begin(tr("Modelo: {nodes} nodos, {elements} hexaedros",
                              nodes=len(mesh.nodes), elements=mesh.element_count)):
            return
        draw_model(self.plotter, model, mesh, edges, reset,
                   dimensions=(length or (lambda v: f"{v:.0f} mm")) if self.dims.isChecked()
                   else None, numbers=numbers and self.numbers.isChecked())
        self.plotter.render()

    def show_results(self, vtu: str | Path, model: BasePlateModel, results: Results,
                     field: str = "von Mises", scale: float = 20.0, unit_force: float = 1e-3,
                     force_label: str = "kN", reset: bool = False, face: str = "front") -> None:
        if not self._begin(tr("Resultados {combo}: {field}", combo=results.load, field=tr(field))):
            return
        draw_results(self.plotter, vtu, model, results, field, scale, unit_force, force_label,
                     reset, face=face)
        self.plotter.render()

    def show_through_bolt(self, conn, reset: bool = True) -> None:
        """Through-bolt connection: wall or column, beams, plates and bolts."""
        from openfemconex import tb_scene

        if not self._begin(tr("Pernos pasantes: {n} pernos", n=conn.bolts)):
            return
        camera = None if reset else self.plotter.camera_position
        tb_scene.draw(self.plotter, conn)
        if camera is None:
            tb_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_end_plate(self, mc, reset: bool = True) -> None:
        """Moment end-plate connection: column, stiffening, beams, plates and bolts."""
        from openfemconex import ep_scene, wm_scene
        from openfemconex.welded_moment import DETAILS

        def wm_detail(mc) -> str:
            return DETAILS.get(mc.detail.value, mc.detail.value)

        ep = mc.end_plate
        if ep is None:
            if not self._begin(tr("Conexión de momento: {detail}",
                                  detail=tr(wm_detail(mc)))):
                return
        elif not self._begin(tr("Placa de extremo: {n} pernos",
                                n=2 * len(ep_scene.bolt_rows(mc.beam, ep)))):
            return
        camera = None if reset else self.plotter.camera_position
        (ep_scene if ep is not None else wm_scene).draw(self.plotter, mc)
        if camera is None:
            ep_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_splice(self, splice, reset: bool = True) -> None:
        """Beam or column splice: members, fillers, splice plates and bolts."""
        from openfemconex import sp_scene

        n = 2 * len(sp_scene.flange_bolts(splice)) + len(sp_scene.web_bolts(splice))
        if not self._begin(tr("Empalme: {n} pernos", n=n)):
            return
        camera = None if reset else self.plotter.camera_position
        sp_scene.draw(self.plotter, splice)
        if camera is None:
            sp_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_truss(self, conn, geometry, reset: bool = True) -> None:
        """Truss support on an HSS column: column, plates, stiffeners, bolts and members."""
        from openfemconex import tr_scene

        n = len(tr_scene.bolt_points(conn))
        if not self._begin(tr("Apoyo de armadura: {n} pernos", n=n)):
            return
        camera = None if reset else self.plotter.camera_position
        tr_scene.draw(self.plotter, conn, geometry)
        if camera is None:
            tr_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_angle_splice(self, conn, reset: bool = True) -> None:
        """Bolted splice of single or double angles: members, plates and bolts."""
        from openfemconex import angle_scene

        n = len(angle_scene.bolt_points(conn))
        if not self._begin(tr("Empalme de angulares: {n} pernos", n=n)):
            return
        camera = None if reset else self.plotter.camera_position
        angle_scene.draw(self.plotter, conn)
        if camera is None:
            angle_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_hss_splice_results(self, vtu: str | Path, field: str, label: str,
                                reset: bool = True) -> None:
        """One field of a solved HSS splice on its deformed shape."""
        from openfemconex import hss_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        hss_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_angle_splice_results(self, vtu: str | Path, field: str, label: str,
                                  reset: bool = True) -> None:
        """One field of a solved angle splice on its deformed shape."""
        from openfemconex import angle_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        angle_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_column_on_beam_results(self, vtu: str | Path, field: str, label: str,
                                    reset: bool = True) -> None:
        """One field of a solved column on a beam on its deformed shape."""
        from openfemconex import cb_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        cb_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_beam_on_column_results(self, vtu: str | Path, field: str, label: str,
                                    reset: bool = True) -> None:
        """One field of a solved beam on a column on its deformed shape."""
        from openfemconex import bc_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        bc_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_bracing_results(self, vtu: str | Path, field: str, label: str,
                             reset: bool = True) -> None:
        """One field of a solved bracing connection on its deformed shape."""
        from openfemconex import ar_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        ar_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_brace_results(self, vtu: str | Path, field: str, label: str, scale: float,
                           reset: bool = True) -> None:
        """One field of the solved end of a W-shape brace at the base plate."""
        from openfemconex import brace_w_fem

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        brace_w_fem.draw_results(self.plotter, vtu, field, scale, reset)
        self.plotter.render()

    def show_chevron_results(self, vtu: str | Path, field: str, label: str,
                             reset: bool = True) -> None:
        """One field of a solved chevron connection on its deformed shape."""
        from openfemconex import chevron_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        chevron_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_gusset_joint_results(self, vtu: str | Path, field: str, label: str,
                                  reset: bool = True) -> None:
        """One field of a solved truss joint with a gusset on its deformed shape."""
        from openfemconex import gusset_joint_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        gusset_joint_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_hss_joint_results(self, vtu: str | Path, field: str, label: str,
                               reset: bool = True) -> None:
        """One field of a solved HSS truss joint on its deformed shape."""
        from openfemconex import hss_joint_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        hss_joint_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_welded_moment_results(self, vtu: str | Path, field: str, label: str,
                                   reset: bool = True) -> None:
        """One field of a solved welded moment connection on its deformed shape."""
        from openfemconex import wm_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        wm_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_bracing(self, conn, reset: bool = True) -> None:
        """Braces at a beam-column joint: members, gussets, plates or angles and bolts."""
        from openfemconex import ar_scene

        if not self._begin(tr("Arriostres en la unión viga-columna")):
            return
        camera = None if reset else self.plotter.camera_position
        ar_scene.draw(self.plotter, conn)
        if camera is None:
            ar_scene.isometric(self.plotter, web=conn.on_web)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_chevron(self, joint, reset: bool = True) -> None:
        """Chevron braces: beam, gussets, braces, angles or stiffeners and bolts."""
        from openfemconex import chevron_scene

        if not self._begin(tr("Arriostres en chevrón")):
            return
        camera = None if reset else self.plotter.camera_position
        chevron_scene.draw(self.plotter, joint)
        if camera is None:
            chevron_scene.isometric(self.plotter, below=joint.upper is None)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_embedded_plate(self, model, reset: bool = True) -> None:
        """Embedded plate: concrete, plate with its studs, shear tab, bolts and beam."""
        from openfemconex import embedded_plate_scene

        if not self._begin(tr("Placa embebida")):
            return
        camera = None if reset else self.plotter.camera_position
        embedded_plate_scene.draw(self.plotter, model)
        if camera is None:
            embedded_plate_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_hss_joint(self, joint, reset: bool = True) -> None:
        """HSS truss joint: chord, branches and welds."""
        from openfemconex import hss_joint_scene

        if not self._begin(tr("Nudo de armadura HSS")):
            return
        camera = None if reset else self.plotter.camera_position
        hss_joint_scene.draw(self.plotter, joint)
        if camera is None:
            hss_joint_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_hss_moment(self, conn, layout, reset: bool = True) -> None:
        """Beam to an HSS column: tube, beams, plates or tees, bolts and welds."""
        from openfemconex import hss_moment_scene

        if not self._begin(tr("Momento a columna HSS")):
            return
        camera = None if reset else self.plotter.camera_position
        hss_moment_scene.draw(self.plotter, conn, layout)
        if camera is None:
            hss_moment_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_hss_moment_results(self, vtu: str | Path, field: str, label: str,
                                reset: bool = True) -> None:
        """One field of a solved beam to an HSS column on its deformed shape."""
        from openfemconex import hss_moment_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        hss_moment_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_gusset_joint(self, joint, reset: bool = True) -> None:
        """Truss joint with a gusset: chord, gusset, members, bolts and welds."""
        from openfemconex import gusset_joint_scene

        if not self._begin(tr("Nudo con cartela")):
            return
        camera = None if reset else self.plotter.camera_position
        gusset_joint_scene.draw(self.plotter, joint)
        if camera is None:
            gusset_joint_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_free_joint(self, joint, found, selected=frozenset(), reset: bool = True) -> None:
        """Free joint: its pieces as far as its operations can be done, with the selected bar
        or operation in another colour."""
        from openfemconex import free_joint_scene

        if not self._begin(tr("Nudo libre: {n} piezas", n=len(found.pieces))):
            return
        camera = None if reset else self.plotter.camera_position
        free_joint_scene.draw(self.plotter, joint, found, selected)
        if camera is None:
            free_joint_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_free_joint_results(self, vtu: str | Path, field: str, label: str,
                                reset: bool = True) -> None:
        """One field of a solved free joint on its deformed shape."""
        from openfemconex import free_joint_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        free_joint_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_beam_on_column(self, conn, reset: bool = True) -> None:
        """Beam continuous over a column: beam, column, cap plate, bolts, stiffeners."""
        from openfemconex import bc_scene

        n = len(bc_scene.bolt_points(conn))
        text = (tr("Viga sobre columna: {n} pernos", n=n) if n else
                tr("Viga sobre columna"))
        if not self._begin(text):
            return
        camera = None if reset else self.plotter.camera_position
        bc_scene.draw(self.plotter, conn)
        if camera is None:
            bc_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_column_on_beam(self, conn, reset: bool = True) -> None:
        """Column supported on a beam: beam, column(s), plate, bolts and stiffeners."""
        from openfemconex import cb_scene

        n = len(cb_scene.bolt_points(conn))
        text = (tr("Columna sobre viga: {n} pernos", n=n) if n else
                tr("Columna sobre viga"))
        if not self._begin(text):
            return
        camera = None if reset else self.plotter.camera_position
        cb_scene.draw(self.plotter, conn)
        if camera is None:
            cb_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_hss_splice(self, conn, reset: bool = True) -> None:
        """Splice of round, rectangular or square HSS: tubes, plates, welds and bolts."""
        from openfemconex import hss_scene

        n = len(hss_scene.bolt_points(conn))
        text = (tr("Empalme de HSS: {n} pernos", n=n) if n else tr("Empalme de HSS"))
        if not self._begin(text):
            return
        camera = None if reset else self.plotter.camera_position
        hss_scene.draw(self.plotter, conn)
        if camera is None:
            hss_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_truss_results(self, vtu: str | Path, field: str, label: str,
                           reset: bool = True) -> None:
        """One field of a solved truss support on its deformed shape."""
        from openfemconex import tr_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        tr_scene.draw_results(self.plotter, vtu, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_splice_results(self, vtu: str | Path, splice, field: str, label: str,
                            reset: bool = True) -> None:
        """One field of a solved splice on its deformed shape."""
        from openfemconex import sp_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        sp_scene.draw_results(self.plotter, vtu, splice, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_shear_tab(self, st, reset: bool = True) -> None:
        """Single-plate shear connection: support, beam, plate and bolts."""
        from openfemconex import st_scene

        n = len(st.bolt_points()) + len(st.support_bolt_points())
        if not self._begin(tr("Corte simple: {n} pernos", n=n)):
            return
        camera = None if reset else self.plotter.camera_position
        st_scene.draw(self.plotter, st)
        if camera is None:
            st_scene.isometric(self.plotter)
        else:
            self.plotter.camera_position = camera
        self.plotter.render()

    def show_shear_tab_results(self, vtu: str | Path, st, field: str, label: str,
                               reset: bool = True) -> None:
        """One field of a solved shear connection on its deformed shape."""
        from openfemconex import st_scene

        if not self._begin(tr("Resultados {combo}: {field}", combo=label, field=tr(field))):
            return
        camera = None if reset else self.plotter.camera_position
        st_scene.draw_results(self.plotter, vtu, st, field, reset=camera is None)
        if camera is not None:
            self.plotter.camera_position = camera
        self.plotter.render()

    def screenshot(self, path: str | Path) -> Path | None:
        if self.plotter is None:
            return None
        self.plotter.screenshot(str(path))
        return Path(path)
