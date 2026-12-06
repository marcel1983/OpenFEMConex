# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the bolted splice of single and double angles: data forms, loads, checks
and traces.

Built on the widgets of the through-bolt connection, like the other splices; the pages
of data (angles, bolts, one page per leg and the splice material), the load columns
(N, V_y, V_z, M_y, M_z of the member at the joint) and the help sections of each field
(F1, help topic 12) are its own.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from openconex.units import Kind
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QSpinBox, QWidget

from openfemconex import angle_splice_project as asp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.loads import CaseColumn
from openfemconex.gui.through_bolt_panel import (
    FemWorker,
    TBField,
    TBForm,
    TBLoadsPanel,
    ThroughBoltEditor,
    ThroughBoltLoads,
    _get,
)

__all__ = ["PAGES", "ASField", "AngleFemWorker", "AngleSpliceEditor"]

THICKNESS = {"thickness"}


@dataclass(frozen=True)
class ASField(TBField):
    maximum: int = 20
    """``int`` fields: largest value."""

    def quantity_kind(self) -> Kind:
        return Kind.THICKNESS if self.key in THICKNESS else Kind.LENGTH


F = ASField
H_UI, H_CONFIG, H_ANGLES = "Cargas y reporte", "Configuraciones", "Angulares"
H_BOLTS, H_LEGS, H_SPLICE = "Pernos", "Pernos de cada ala", "Cubreplacas y ángulo de empalme"
H_FEM = "Modelo CalculiX"
"""Sections of help topic 12 (Spanish headings) that F1 opens for the fields."""
CONFIG = tuple((key, f"{short}: {title}") for key, (short, title)
               in asp.CONFIGURATIONS.items())
LONG_LEG = (("v", "Vertical (la de espalda en 2L)"), ("h", "Horizontal"))
ONE_LEG = (("h", "Ala horizontal"), ("v", "Ala vertical"))
THREADS = (("N", "Incluida en el plano de corte (N)"), ("X", "Excluida (X)"))
HOLES = (("STD", "Estándar (STD)"), ("OVS", "Agrandado (OVS)"),
         ("SSL", "Ranura corta (SSL)"))
SLIP = (("A", "Clase A (μ = 0.30)"), ("B", "Clase B (μ = 0.50)"))
BO = ("bolts",)
LEG_PAGES = {"v": "Ala vertical", "h": "Ala horizontal"}


def _leg_page(key: str) -> list[TBField]:
    b = (key,)
    return [
        F(b + ("rows",), "Filas por lado de la junta", "int", help=H_LEGS,
          tip="Pernos a lo largo del ángulo en cada tramo"),
        F(b + ("lines",), "Líneas de gramil", "int", maximum=3, help=H_LEGS,
          tip="1 o 2 líneas a lo largo del ala (Tabla 1-7A del Manual)"),
        F(b + ("spacing",), "Paso entre filas", help=H_LEGS),
        F(b + ("gage",), "Gramil desde el talón (primera línea)", help=H_LEGS,
          tip="Desde la espalda del ala opuesta"),
        F(b + ("gage2",), "Separación entre líneas", help=H_LEGS),
        F(b + ("lev_member",), "Del perno extremo al extremo del tramo", help=H_LEGS,
          tip="Distancia longitudinal al borde del ángulo, del lado de la junta"),
        F(b + ("lev_plate",), "Del último perno al extremo de la placa", help=H_LEGS),
        F(b + ("width",), "Ancho de la cubreplaca", help=H_SPLICE),
        F(b + ("thickness",), "Espesor de la cubreplaca", help=H_SPLICE),
        F(b + ("edge",), "Del borde de la placa a la primera línea", help=H_SPLICE,
          tip="Vacío: la placa centrada en las líneas de pernos"),
    ]


PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", tip="Por ejemplo: EA-1, cuerda "
                                                          "inferior eje 3", help=H_UI),
        F(("curve",), "Curva fuerza-alargamiento del empalme (un modelo CalculiX más)",
          "bool", help=H_FEM, tip="Da el resorte axial del empalme para el modelo de la "
                                  "estructura"),
    ],
    "Angulares": [
        F(("configuration",), "Configuración", "choice", CONFIG, help=H_CONFIG),
        F(("angle_a",), "Ángulo del tramo A", "angle", help=H_ANGLES,
          tip="Un ángulo del catálogo AISC; en 2L, cada uno de los dos"),
        F(("angle_b",), "Ángulo del tramo B", "angle", help=H_ANGLES,
          tip="Vacío: el mismo del tramo A. Con otro espesor se ponen rellenos (§J5.2)"),
        F(("grade",), "Acero de los ángulos", "steel", help=H_ANGLES),
        F(("long_leg",), "Ala larga (ángulos desiguales)", "choice", LONG_LEG,
          help=H_ANGLES),
        F(("back_gap",), "Separación entre espaldas (2L)", help=H_ANGLES,
          tip="La de la placa de nudo de la armadura"),
        F(("joint_gap",), "Separación entre los extremos de los tramos", help=H_ANGLES),
    ],
    "Pernos": [
        F(BO + ("bolt_diameter",), "Diámetro", help=H_BOLTS),
        F(BO + ("bolt_grade",), "Grado", "bolt", help=H_BOLTS),
        F(BO + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_BOLTS),
        F(BO + ("hole",), "Agujero", "choice", HOLES, help=H_BOLTS),
        F(BO + ("slip_critical",), "De deslizamiento crítico", "bool", help=H_BOLTS,
          tip="Pretensados; agrega la verificación de deslizamiento (§J3.9)"),
        F(BO + ("slip_class",), "Superficie", "choice", SLIP, help=H_BOLTS),
        F(BO + ("filler_developed",), "Rellenos desarrollados", "bool", help=H_BOLTS,
          tip="Rellenos de más de 1/4 in prolongados y con pernos propios: sin la "
              "reducción de §J5.2"),
    ],
    LEG_PAGES["v"]: _leg_page("v"),
    LEG_PAGES["h"]: _leg_page("h"),
    "Empalme": [
        F(("plate_grade",), "Acero de las cubreplacas", "steel", help=H_SPLICE),
        F(("one_leg",), "Ala empalmada (L-1)", "choice", ONE_LEG, help=H_CONFIG),
        F(("h_plates",), "Cubreplacas en las alas horizontales (2L-2)", "bool",
          help=H_CONFIG, tip="Sin ellas, la placa central lleva toda la fuerza"),
        F(("splice_angle",), "Ángulo de empalme (L-3, 2L-3)", "angle", help=H_SPLICE,
          tip="Anidado dentro del ángulo principal; sus alas deben caber dentro"),
        F(("splice_angle_grade",), "Acero del ángulo de empalme", "steel", help=H_SPLICE),
    ],
}
NOTES = {
    "Angulares": "Tramo A y tramo B a cada lado de la junta. Las alas se llaman vertical "
                 "(la de espalda con espalda en un 2L) y horizontal.",
    "Pernos": "Los mismos pernos en todo el empalme; en las configuraciones de placas a "
              "los dos lados (2L-2) trabajan a doble corte.",
    LEG_PAGES["v"]: "Disposición en cada tramo, igual a los dos lados de la junta. En 2L-2 "
                    "la placa de esta ala es la placa central entre los dos ángulos.",
    LEG_PAGES["h"]: "Disposición en cada tramo, igual a los dos lados de la junta.",
    "Empalme": "Cubreplacas (L-1, L-2, 2L-1, 2L-2) o ángulo de empalme anidado (L-3, "
               "2L-3), según la configuración.",
}


class ASForm(TBForm):
    TOGGLES: dict = {}
    NOTES = NOTES
    HELP_TOPIC = "12"
    SECTIONS = {"Identificación": H_UI, "Angulares": H_ANGLES, "Pernos": H_BOLTS,
                LEG_PAGES["v"]: H_LEGS, LEG_PAGES["h"]: H_LEGS, "Empalme": H_SPLICE}

    def _make(self, f: TBField) -> QWidget:
        if f.kind == "int":
            spin = QSpinBox()
            spin.setRange(1, getattr(f, "maximum", 20))
            spin.valueChanged.connect(lambda v, f=f: self._commit(f, int(v)))
            return spin
        return super()._make(f)

    def refresh(self, data: dict[str, Any]) -> None:
        super().refresh(data)
        self._loading = True
        try:
            for f in self.fields:
                w = self.widgets[f.path]
                if isinstance(w, QSpinBox):
                    value = _get(data, f.path)
                    w.setValue(int(value) if str(value).strip() else 1)
        finally:
            self._loading = False

    def _enable(self, data: dict[str, Any]) -> None:
        for path, on in enabled(data).items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)


def legs_used(data: dict[str, Any]) -> set[str]:
    """Legs (``v``, ``h``) that carry bolts in the configuration of ``data``."""
    config = str(data.get("configuration") or "")
    if config == "one_leg":
        return {str(data.get("one_leg") or "h")}
    if config == "double_central" and not data.get("h_plates", True):
        return {"v"}
    return {"v", "h"}


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields apply to the configuration of ``data``."""
    config = str(data.get("configuration") or "")
    double = config in asp.DOUBLE
    nested = config in ("nested", "double_nested")
    used = legs_used(data)
    out: dict[tuple[str, ...], bool] = {
        ("back_gap",): double,
        ("one_leg",): config == "one_leg",
        ("h_plates",): config == "double_central",
        ("splice_angle",): nested, ("splice_angle_grade",): nested,
        ("plate_grade",): not nested,
        BO + ("slip_class",): bool(_get(data, BO + ("slip_critical",))),
    }
    for key in ("v", "h"):
        on = key in used
        lines = int(_get(data, (key, "lines")) or 1)
        for f in _leg_page(key):
            plate = f.key in ("width", "thickness", "edge")
            out[f.path] = on and (not plate or not nested) and (f.key != "gage2" or lines > 1)
    return out


class AngleSpliceLoads(ThroughBoltLoads):
    """Cases and combinations of the angle splice being edited (LRFD or ASD)."""

    columns = tuple(CaseColumn(k, k, Kind.MOMENT if k.startswith("M") else Kind.FORCE)
                    for k in asp.CASE_KEYS)
    methods = asp.METHODS
    result_heads = asp.CASE_KEYS

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        out = []
        for c in asp.combinations(data, self.units):
            values = [(c.values.get(col.key, 0.0), col.kind) for col in self.columns]
            out.append((combos[c.name], values))
        return out

    def hidden(self) -> set[str]:
        return set()


class ASLoadsPanel(TBLoadsPanel):
    """The Loads tab of an angle splice."""

    def __init__(self, editor: AngleSpliceEditor) -> None:
        super(TBLoadsPanel, self).__init__(AngleSpliceLoads(editor), intro=(
            "Casos de carga de servicio: fuerzas del miembro completo (el L o los dos "
            "ángulos del 2L) en la junta. N axial (tracción positiva), Vy a lo largo de las "
            "alas horizontales, Vz a lo largo de las verticales, My en el plano de las alas "
            "verticales y Mz en el de las horizontales. Las combinaciones ASCE 7 (LRFD o "
            "ASD) se generan de los tipos. Un número sin unidad se toma en las unidades del "
            "proyecto."))


class AngleSpliceEditor(ThroughBoltEditor):
    """The widgets of the angle splice selected in the project tree."""

    PAGES = PAGES
    FORM = ASForm
    LOADS = ASLoadsPanel

    def __init__(self, state) -> None:
        super().__init__(state)
        self.detailing: list = []
        self.curve = None
        """Force-elongation curve (angle_fem.AngleCurve) of the last solution."""

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def wants_curve(self) -> bool:
        return asp.wants_curve(self.data)

    def set_curve(self, curve) -> None:
        self.curve = curve
        self.results_changed.emit()

    def connection(self):
        return asp.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return asp.combinations(self.data, self.state.units)

    def run(self) -> list:
        self.curve = None
        res = asp.run(self.data, self.state.units)
        self.detailing = res.detailing
        out = list(res.combos)
        out.insert(0, asp.ComboResult(asp.Combination(DETAIL_COMBO), res.detailing))
        return out

    def angle_results(self) -> asp.AngleResults:
        combos = [r for r in self.results if r.combo.name != DETAIL_COMBO]
        return asp.AngleResults(combos, self.detailing, self.curve)

    def _report_args(self) -> tuple:
        return (self.data, self.angle_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return asp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                               picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return asp.report_docx(path, figure_dir, *self._report_args(),
                               figures=self.help_dir(), picture=picture,
                               fem_figures=fem_figures)

    def summary(self) -> str:
        return asp.summary(self.data)

    @staticmethod
    def new(name: str) -> dict[str, Any]:
        return copy.deepcopy(asp.new_connection(name))


class AngleFemWorker(FemWorker):
    """The CalculiX runs of an angle splice: the ticked combinations and, when asked
    for, the force-elongation curve alongside them."""

    curve_done = Signal(object)
    curve_failed = Signal(str)

    def __init__(self, conn, combos: list, out, edition, *, curve: bool = False,
                 **kwargs) -> None:
        from openfemconex import angle_fem

        super().__init__(conn, combos, out, edition, solver=angle_fem.solve_combination,
                         extra_runs=1 if curve else 0, **kwargs)
        self.curve = curve
        """Whether to solve the curve too."""

    def extra_tasks(self) -> list:
        return [self._curve] if self.curve else []

    def _curve(self) -> None:
        from openfemconex import angle_fem
        from openfemconex.runner import CcxCancelled

        try:
            curve = angle_fem.force_elongation(
                self.conn, self.out, ccx=self.ccx, threads=self.threads,
                cancel=self.cancel, fast=self.fast, settings=self.settings,
                started=lambda name, sta: self.started_combo.emit(name, str(sta)),
                progress=lambda text: self.stage.emit(f"{angle_fem.CURVE}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curve_failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.curve_done.emit(curve)
