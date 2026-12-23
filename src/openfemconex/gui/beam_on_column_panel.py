# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the beam continuous over a column: data forms, loads, checks and traces.

Built on the form of the column on a beam (shape combos, choices, integers); the pages of
data (shapes, lateral restraint, plate and bolts, weld, stiffeners), the load columns
(forces of each side of the beam) and the help sections of each field (F1, help topic 21)
are its own.
"""

from __future__ import annotations

import copy
from typing import Any

from openconex.connections.beam_on_column.support import MAX_SLOPE
from openconex.connections.beam_on_column.variable_depth import MAX_ANGLE
from openconex.units import Kind
from PySide6.QtCore import Signal

from openfemconex import beam_on_column_project as bp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.column_on_beam_panel import (
    BEAM_GRADES,
    ELECTRODES,
    GRADES,
    HOLES,
    ORIENT,
    THREADS,
    WELDS,
    CBField,
    CBForm,
)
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
from openfemconex.i18n import tr
from openfemconex.report import check_title, combo_text

__all__ = ["PAGES", "BCFemWorker", "BeamOnColumnEditor", "enabled", "pages_used"]


class BCField(CBField):
    def quantity_kind(self) -> Kind:
        return {"strength": Kind.FORCE, "stiffness": Kind.FORCE_PER_LENGTH,
                "flange_weld": Kind.THICKNESS, "flange_thickness": Kind.THICKNESS,
                "web_thickness": Kind.THICKNESS, "stiffener_thickness": Kind.THICKNESS,
                "web_weld": Kind.THICKNESS, "stiffener_weld": Kind.THICKNESS,
                }.get(self.key) or super().quantity_kind()


F = BCField
H_UI, H_CONFIG, H_SHAPES = "Cargas y reporte", "Configuraciones", "Perfiles"
H_BRACE, H_PLATE, H_WELD = "Sujeción lateral", "Placa y pernos", "Soldadura"
H_STIFF, H_CURVES = "Atiezadores", "Curvas del apoyo"
H_SLOPE = "Viga con pendiente"
H_PROFILE = "Viga variable o acartelada"
"""Sections of help topic 21 (Spanish headings) that F1 opens for the fields."""
CONFIG = tuple((key, f"{short}: {title}") for key, (short, title)
               in bp.CONFIGURATIONS.items())
PAIRS = (("2", "Dos pares, sobre las caras de la columna"),
         ("1", "Un par, sobre el eje de la columna"))
BS, PL, BO, WE = ("beam_side",), ("plate",), ("bolts",), ("weld",)
ST, BR, PR = ("stiffeners",), ("brace",), ("profile",)
PROFILES = tuple((key, title[:1].upper() + title[1:]) for key, title in bp.PROFILES.items())

PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", help=H_UI,
          tip="Por ejemplo: VSC-1, viga V-3 sobre columna eje B-2"),
        F(("curve",), "Curva momento-giro (un modelo CalculiX más)", "bool", help=H_CURVES,
          tip="Giro de la cabeza de la columna en el plano de la viga: el resorte del apoyo "
              "para el modelo de la estructura"),
        F(("lateral_curve",), "Curva fuerza-desplazamiento lateral (un modelo CalculiX más)",
          "bool", help=H_CURVES,
          tip="Rigidez de la junta a lo ancho de la viga; con ella se verifica la que pide "
              "el Apéndice 6 cuando sujetan los atiezadores"),
    ],
    "Perfiles": [
        F(("configuration",), "Configuración", "choice", CONFIG, help=H_CONFIG),
        F(("beam",), "Viga", "beam", help=H_SHAPES, tip="W, M, S o HP del catálogo AISC"),
        F(("beam_grade",), "Acero de la viga", "choice", BEAM_GRADES, help=H_SHAPES),
        F(BS + ("end_distance",), "Distancia del eje de la columna al extremo de la viga",
          help=H_SHAPES, tip="Vacío: la viga sigue a los dos lados. En VC-4 es obligatoria; "
                             "el extremo queda del lado 2 (+x)"),
        F(("slope",), "Pendiente de la viga (°)", "tilt", help=H_SLOPE,
          tip="Hasta 15°; positiva si la viga sube hacia el lado 2 (+x). La placa sigue a "
              "la viga y la columna, vertical, se corta en bisel"),
        F(("vertical_loads",), "Cargas verticales y horizontales (viga con pendiente)",
          "bool", help=H_SLOPE,
          tip="V1, V2 y P verticales y Hx horizontal. Si no, van en los ejes de la viga: "
              "perpendiculares a ella y a lo largo"),
        F(("column",), "Columna", "column", help=H_SHAPES,
          tip="W, HSS rectangular, cuadrado o redondo, o PIPE, del catálogo AISC"),
        F(("orientation",), "Orientación de la columna", "choice", ORIENT, help=H_SHAPES),
        F(("column_grade",), "Acero de la columna", "choice", GRADES, help=H_SHAPES),
        F(("eccentricity",), "Excentricidad del eje de la columna al alma", help=H_SHAPES,
          tip="A lo ancho de la viga (y); 0 con la columna centrada bajo el alma"),
        F(("milled",), "Extremo de la columna cepillado (compresión por contacto)", "bool",
          help=H_SHAPES, tip="§J1.4 y §M2.6: la soldadura solo toma tracción y corte"),
    ],
    "Altura de la viga": [
        F(PR + ("kind",), "Viga", "choice", PROFILES, help=H_PROFILE,
          tip="La acartelada es la viga W de Perfiles con una cartela debajo; la variable, "
              "una viga armada con las placas de esta página"),
        F(PR + ("depth",), "Altura de la viga variable sobre la columna", help=H_PROFILE,
          tip="Altura total, donde es mayor"),
        F(PR + ("haunch_depth",), "Altura de la cartela bajo la viga", help=H_PROFILE,
          tip="Sobre la columna, con el espesor de su ala"),
        F(PR + ("flange_width",), "Ancho del ala de placa", help=H_PROFILE,
          tip="Las dos alas de la viga variable, o el ala de la cartela"),
        F(PR + ("flange_thickness",), "Espesor del ala de placa", help=H_PROFILE),
        F(PR + ("web_thickness",), "Espesor del alma de placa", help=H_PROFILE),
        F(PR + ("grade",), "Acero de las placas de la viga", "steel", help=H_PROFILE),
        F(PR + ("flat",), "Largo del ala inferior plana sobre la columna", help=H_PROFILE,
          tip="Paralela a la placa superior y centrada en la columna; debe cubrir la placa"),
        F(PR + ("bottom_left",), "Ángulo del ala inferior, lado 1 (°)", "tilt",
          help=H_PROFILE, tip="Lo que sube al alejarse de la columna, hasta 30°"),
        F(PR + ("bottom_right",), "Ángulo del ala inferior, lado 2 (°)", "tilt",
          help=H_PROFILE, tip="Lo que sube al alejarse de la columna, hasta 30°"),
        F(PR + ("top_left",), "Ángulo del ala superior, lado 1 (°)", "tilt",
          help=H_PROFILE, tip="Positivo si baja al alejarse de la columna. Un ala recta con "
                              "pendiente lleva ángulos opuestos en los dos lados"),
        F(PR + ("top_right",), "Ángulo del ala superior, lado 2 (°)", "tilt",
          help=H_PROFILE, tip="Positivo si baja al alejarse de la columna"),
        F(PR + ("haunch_left",), "Del eje de la columna al final de la cartela, lado 1",
          help=H_PROFILE),
        F(PR + ("haunch_right",), "Del eje de la columna al final de la cartela, lado 2",
          help=H_PROFILE, tip="0 solo si la viga termina sobre el ala inferior plana"),
        F(PR + ("web_weld",), "Filete del alma a las alas (en las dos caras)",
          help=H_PROFILE, tip="También el de la cartela a la viga W"),
        F(PR + ("stiffeners",), "Con atiezadores en los quiebres del ala inferior", "bool",
          help=H_PROFILE, tip="Toman la fuerza que la compresión o la tracción del ala deja "
                              "a lo alto del alma donde cambia de dirección"),
        F(PR + ("stiffener_width",), "Ancho de cada atiezador del quiebre", help=H_PROFILE),
        F(PR + ("stiffener_thickness",), "Espesor de los atiezadores del quiebre",
          help=H_PROFILE),
        F(PR + ("stiffener_clip",), "Recorte de la esquina de los atiezadores del quiebre",
          help=H_PROFILE),
        F(PR + ("stiffener_weld",), "Filete de los atiezadores del quiebre al alma",
          help=H_PROFILE),
    ],
    "Sujeción lateral": [
        F(BS + ("top_flange_braced",), "Ala superior sujeta en la columna", "bool",
          help=H_BRACE, tip="Por la cubierta, una correa o un puntal. Sin esta sujeción el "
                            "apoyo no cumple"),
        F(BS + ("flange_brace_spacing",), "Del apoyo al próximo arriostre del ala inferior",
          help=H_BRACE, tip="L_br de la viga (Apéndice 6, §6.3.1b): el mayor de los dos "
                            "lados"),
        F(("column_length",), "Largo no arriostrado de la columna, a lo ancho de la viga",
          help=H_BRACE, tip="L_br de la columna (Apéndice 6, §6.2.2)"),
        F(BS + ("Cd",), "C_d (doble curvatura)", "name", help=H_BRACE,
          tip="1.0, o 2.0 en el arriostre más cercano al punto de inflexión (§6.3.1b)"),
        F(BR + ("use",), "Con riostra al ala inferior en la columna", "bool", help=H_BRACE,
          tip="Un tornapunta o la cuerda inferior de una correa. Si no hay, la sujeción la "
              "hacen los atiezadores de altura completa"),
        F(BR + ("strength",), "Resistencia disponible de la riostra", help=H_BRACE,
          tip="A lo ancho de la viga y con el método de las combinaciones: φR_n en LRFD, "
              "R_n/Ω en ASD"),
        F(BR + ("stiffness",), "Rigidez de la riostra", help=H_BRACE,
          tip="Fuerza por unidad de desplazamiento lateral, por ejemplo 5 kN/mm o 30 "
              "kip/in"),
    ],
    "Placa y pernos": [
        F(("cap_plate",), "Con placa superior (VC-3)", "bool", help=H_PLATE,
          tip="Si no, la columna se suelda directamente al ala de la viga"),
        F(PL + ("length",), "Largo de la placa (a lo largo de la viga)", help=H_PLATE),
        F(PL + ("width",), "Ancho de la placa (a lo ancho de la viga)", help=H_PLATE),
        F(PL + ("thickness",), "Espesor de la placa", help=H_PLATE),
        F(("plate_grade",), "Acero de las placas y atiezadores", "steel", help=H_PLATE),
        F(PL + ("weld_size",), "Filete de la placa al ala de la viga (VC-3)", help=H_PLATE,
          tip="En los dos bordes del ala, en todo el largo de la placa"),
        F(BO + ("bolt_diameter",), "Diámetro de los pernos", help=H_PLATE),
        F(BO + ("bolt_grade",), "Grado", "bolt", help=H_PLATE),
        F(BO + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_PLATE),
        F(BO + ("hole",), "Agujero", "choice", HOLES, help=H_PLATE),
        F(BO + ("spacing",), "Separación a lo largo de la viga", help=H_PLATE,
          tip="Entre las dos filas, una a cada lado de la columna"),
        F(BO + ("gage",), "Gramil a lo ancho", help=H_PLATE,
          tip="Los agujeros deben quedar fuera del filete del ala con el alma"),
        F(BO + ("slip_critical",), "De deslizamiento crítico", "bool", help=H_PLATE,
          tip="Agrega la verificación de deslizamiento (§J3.9), superficie clase A"),
    ],
    "Soldadura": [
        F(WE + ("kind",), "Soldadura de la columna", "choice", WELDS, help=H_WELD),
        F(WE + ("size",), "Filete", help=H_WELD,
          tip="Alrededor de toda la columna (alas y alma de una W)"),
        F(WE + ("electrode",), "Electrodo", "choice", ELECTRODES, help=H_WELD),
    ],
    "Atiezadores": [
        F(ST + ("use",), "Con atiezadores en la viga (VC-3, VC-4)", "bool", help=H_STIFF,
          tip="Siempre en VC-2; nunca en VC-1"),
        F(ST + ("pairs",), "Pares", "choice", PAIRS, help=H_STIFF),
        F(ST + ("width",), "Ancho de cada atiezador (desde el alma)", help=H_STIFF),
        F(ST + ("thickness",), "Espesor", help=H_STIFF),
        F(ST + ("clip",), "Recorte de la esquina", help=H_STIFF),
        F(ST + ("weld_size",), "Filete al alma (en las dos caras)", help=H_STIFF,
          tip="Vacío o 0: no se verifica"),
        F(ST + ("flange_weld",), "Filete al ala inferior (en las dos caras)", help=H_STIFF,
          tip="Por él pasa el momento de la sujeción lateral a la placa y la columna. Sin "
              "él, la verificación no cumple cuando hay momento"),
        F(ST + ("full_depth",), "Altura completa", "bool", help=H_STIFF,
          tip="Solo los de altura completa sujetan la cabeza de la columna"),
    ],
}
NOTES = {
    "Altura de la viga": "La viga es más alta sobre la columna y su ala inferior sube a cada "
                         "lado desde el final de la parte plana. El pandeo lateral de la viga "
                         "variable como miembro va en el análisis global.",
    "Perfiles": "Ejes: x a lo largo de la viga (lado 1 en −x, lado 2 en +x), y a lo ancho, z "
                "hacia arriba; origen en la cara inferior de la viga, bajo el alma.",
    "Sujeción lateral": "La cabeza de la columna y el ala inferior comprimida necesitan una "
                        "sujeción a lo ancho de la viga: una riostra al ala inferior, o "
                        "atiezadores de altura completa con el ala superior sujeta. Un apoyo "
                        "sin ella no cumple.",
    "Placa y pernos": "Placa soldada a la columna y unida al ala inferior con cuatro pernos, "
                      "dos a cada lado de la columna, o soldada al ala (VC-3).",
    "Atiezadores": "A los dos lados del alma. Dos pares sobre las caras de una columna HSS (o "
                   "las alas de una W) descargan el alma y reparten la carga en la pared; un "
                   "par en el eje solo sujeta la junta.",
}


class BCForm(CBForm):
    NOTES = NOTES
    HELP_TOPIC = "21"
    SECTIONS = {"Identificación": H_UI, "Perfiles": H_SHAPES,
                "Altura de la viga": H_PROFILE, "Sujeción lateral": H_BRACE,
                "Placa y pernos": H_PLATE, "Soldadura": H_WELD, "Atiezadores": H_STIFF}

    def _make(self, f: TBField):
        widget = super()._make(f)
        if f.path == ("slope",):
            widget.setRange(-MAX_SLOPE, MAX_SLOPE)
        elif f.path[0] == "profile" and f.kind == "tilt":
            widget.setRange(0.0 if f.key.startswith("bottom") else -MAX_ANGLE, MAX_ANGLE)
        return widget

    def _enable(self, data: dict[str, Any]) -> None:
        for path, on in enabled(data).items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields apply to the configuration of ``data``."""
    config = str(data.get("configuration") or "")
    bolted = bp.is_bolted(data)
    plate = bp.has_plate(data)
    stiff = bp.stiffened(data)
    out: dict[tuple[str, ...], bool] = {
        ("orientation",): not bp.is_round(data),
        ("vertical_loads",): bool(data.get("slope")),
        ("cap_plate",): not bolted,
        PL + ("weld_size",): plate and not bolted,
        WE + ("size",): str(_get(data, WE + ("kind",)) or "fillet") == "fillet",
        ST + ("use",): config in ("welded", "end"),
        BR + ("strength",): bp.braced(data), BR + ("stiffness",): bp.braced(data),
    }
    kind = bp.profile_kind(data)
    out["beam",] = out["beam_grade",] = kind != "tapered"
    for f in PAGES["Altura de la viga"][1:]:
        if f.key == "depth" or f.key.startswith(("bottom_", "top_")):
            out[f.path] = kind == "tapered"
        elif f.key.startswith("haunch_"):
            out[f.path] = kind == "haunched"
        elif f.key.startswith("stiffener_"):
            out[f.path] = kind != "constant" and bool(_get(data, PR + ("stiffeners",)))
        else:
            out[f.path] = kind != "constant"
    for f in PAGES["Placa y pernos"]:
        if f.path[0] == "bolts":
            out[f.path] = bolted
        elif f.path[0] == "plate" and f.path not in out:
            out[f.path] = plate
    for f in PAGES["Atiezadores"]:
        if f.path != ST + ("use",):
            out[f.path] = stiff
    return out


def pages_used(data: dict[str, Any]) -> list[str]:
    """Geometry pages that apply to the configuration of ``data``, in ribbon order."""
    out = ["Perfiles", "Altura de la viga", "Sujeción lateral", "Placa y pernos", "Soldadura"]
    if str(data.get("configuration") or "") != "bolted":
        out.append("Atiezadores")
    return out


class BeamOnColumnLoads(ThroughBoltLoads):
    """Cases and combinations of the beam on a column being edited (LRFD or ASD)."""

    columns = tuple(CaseColumn(k, k, bp._kind(k)) for k in bp.CASE_KEYS)
    methods = bp.METHODS
    result_heads = bp.CASE_KEYS

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        return [(combos[c.name], [(c.values.get(col.key, 0.0), col.kind)
                                  for col in self.columns])
                for c in bp.combinations(data, self.units)]


class BCLoadsPanel(TBLoadsPanel):
    """The Loads tab of a beam on a column."""

    def __init__(self, editor: BeamOnColumnEditor) -> None:
        super(TBLoadsPanel, self).__init__(BeamOnColumnLoads(editor), intro=(
            "Casos de carga de servicio: fuerzas que la viga trae a la columna. V1 y V2 son "
            "los cortes del lado 1 (−x) y del lado 2 (+x), positivos si empujan la columna "
            "hacia abajo; M1 y M2, los momentos de la viga a cada lado, positivos si "
            "traccionan el ala inferior (sobre un apoyo interior, negativos). P es la carga "
            "sobre el ala superior justo en la columna; Hx, la fuerza a lo largo de la viga; "
            "Hy, la fuerza a lo ancho en el ala superior. Las combinaciones ASCE 7 (LRFD o "
            "ASD) se generan de los tipos. Un número sin unidad se toma en las unidades del "
            "proyecto."))


class BeamOnColumnEditor(ThroughBoltEditor):
    """The widgets of the beam on a column selected in the project tree."""

    PAGES = PAGES
    FORM: type[TBForm] = BCForm
    LOADS = BCLoadsPanel

    def __init__(self, state) -> None:
        super().__init__(state)
        self.detailing: list = []
        self.curves: dict[str, Any] = {}
        """Curves of the last solution (``BeamOnColumnResults.curves``)."""

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def connection(self):
        return bp.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return bp.combinations(self.data, self.state.units)

    def curve_runs(self) -> tuple[str, ...]:
        """Keys of the curves that "Resolver" adds."""
        from openfemconex.bc_fem import wanted_curves

        return wanted_curves(self.data)

    def add_curve(self, key: str, curve) -> None:
        """Keep a curve and put its check (the lateral stiffness) in the table."""
        from openfemconex.bc_fem import LATERAL_CURVE

        self.curves[key] = curve
        self.results = [r for r in self.results if r.combo.name != LATERAL_CURVE]
        checks = self.bc_results().curve_checks()
        if checks:
            self.results.append(bp.ComboResult(bp.Combination(LATERAL_CURVE), checks))
        self._fill_checks()
        self.results_changed.emit()

    def run(self) -> list:
        self.curves = {}
        res = bp.run(self.data, self.state.units)
        self.detailing = res.detailing
        out = list(res.combos)
        out.insert(0, bp.ComboResult(bp.Combination(DETAIL_COMBO), res.detailing))
        return out

    def bc_results(self) -> bp.BeamOnColumnResults:
        from openfemconex.bc_fem import LATERAL_CURVE

        combos = [r for r in self.results
                  if r.combo.name not in (DETAIL_COMBO, LATERAL_CURVE)]
        return bp.BeamOnColumnResults(combos, self.detailing, dict(self.curves))

    def status(self) -> tuple[str, str]:
        text, color = super().status()
        if not self.results or self.stale or self.error:
            return text, color
        results = self.bc_results()
        worst = bp.governing(results.all_checks())
        if worst is not None and color in ("#2e9e4f", "#d03040"):
            text = tr("Cumple" if results.ok else "No cumple") + ". " + tr(
                "Gobierna: {check}, ratio {ratio} ({combo})", check=check_title(worst),
                ratio=f"{worst.ratio:.2f}", combo=combo_text(worst.combo))
        return text, color

    def _report_args(self) -> tuple:
        return (self.data, self.bc_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return bp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                              picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return bp.report_docx(path, figure_dir, *self._report_args(),
                              figures=self.help_dir(), picture=picture,
                              fem_figures=fem_figures)

    def summary(self) -> str:
        return bp.summary(self.data)

    @staticmethod
    def new(name: str) -> dict[str, Any]:
        return copy.deepcopy(bp.new_connection(name))


class BCFemWorker(FemWorker):
    """The CalculiX runs of a beam on a column: the ticked combinations and, alongside
    them, the curves asked for."""

    curve_done = Signal(str, object)
    curve_failed = Signal(str, str)

    def __init__(self, conn, combos: list, out, edition, *, curves: tuple[str, ...] = (),
                 **kwargs) -> None:
        from openfemconex import bc_fem

        super().__init__(conn, combos, out, edition, solver=bc_fem.solve_combination,
                         extra_runs=len(curves), **kwargs)
        self.curves = curves
        """Keys of the curves to solve (``bc_fem.wanted_curves``)."""

    def extra_tasks(self) -> list:
        return [lambda k=key: self._curve(k) for key in self.curves]

    def _curve(self, key: str) -> None:
        from openfemconex import bc_fem
        from openfemconex.runner import CcxCancelled

        solve, title = ((bc_fem.lateral_curve, bc_fem.LATERAL_CURVE) if key == "lateral"
                        else (bc_fem.moment_rotation, bc_fem.CURVE))
        try:
            curve = solve(
                self.conn, self.out, ccx=self.ccx, threads=self.threads,
                cancel=self.cancel, fast=self.fast, settings=self.settings,
                started=lambda name, sta: self.started_combo.emit(name, str(sta)),
                progress=lambda text: self.stage.emit(f"{tr(title)}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curve_failed.emit(key, f"{type(exc).__name__}: {exc}")
            return
        self.curve_done.emit(key, curve)
