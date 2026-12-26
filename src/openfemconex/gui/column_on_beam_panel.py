# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the column supported on a beam: data forms, loads, checks and traces.

Built on the widgets of the through-bolt connection, like the other types; the pages of
data (shapes, beam restraints, plate and bolts, weld and stiffeners), the load columns
(column forces at the plate in beam axes, beam moment and, in A-4, the forces of the
column below) and the help sections of each field (F1, help topic 14) are its own.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from openconex.core.materials import STEELS
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter, QDoubleSpinBox, QSpinBox, QWidget

from openfemconex import column_on_beam_project as cp
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.loads import CaseColumn
from openfemconex.gui.own_section import offer
from openfemconex.gui.through_bolt_panel import (
    FemWorker,
    TBField,
    TBForm,
    TBLoadsPanel,
    ThroughBoltEditor,
    ThroughBoltLoads,
    _get,
)

__all__ = ["PAGES", "CBFemWorker", "CBField", "ColumnOnBeamEditor", "enabled", "pages_used"]

THICKNESS = {"thickness", "size", "weld_size"}


@dataclass(frozen=True)
class CBField(TBField):
    maximum: int = 12
    """``int`` fields: largest value."""
    minimum: int = 1

    def quantity_kind(self) -> Kind:
        return Kind.THICKNESS if self.key in THICKNESS else Kind.LENGTH


F = CBField
H_UI, H_CONFIG, H_SHAPES = "Cargas y reporte", "Configuraciones", "Perfiles"
H_BEAM, H_PLATE, H_WELD, H_STIFF = "Viga", "Placa y pernos", "Soldadura", "Atiezadores"
H_CURVE = "Curva momento-giro"
H_TILT = "Columna inclinada"
H_HSS = "Viga HSS"
"""Sections of help topic 14 (Spanish headings) that F1 opens for the fields."""
AXES = (("y", "y (M_y, en el plano de la viga)"), ("x", "x (M_x, alrededor del eje de la viga)"),
        ("xy", "Los dos"))
CONFIG = tuple((key, f"{short}: {title}") for key, (short, title)
               in cp.CONFIGURATIONS.items())
ORIENT = (("along", "Alma (d) a lo largo de la viga"),
          ("across", "Girada 90° (alas a lo largo de la viga)"))
GRADES = (("", "Del perfil (A992 en W, A500 Gr. C en HSS)"),
          *((g, g) for g in STEELS))
BEAM_GRADES = (("", "ASTM A992"), *((g, g) for g in STEELS if g != "ASTM A992"))
ELECTRODES = (("E70XX", "E70XX"), ("E80XX", "E80XX"))
WELDS = (("fillet", "Filete alrededor de la columna"), ("cjp", "CJP (penetración completa)"))
THREADS = (("N", "Incluida en el plano de corte (N)"), ("X", "Excluida (X)"))
HOLES = (("STD", "Estándar (STD)"), ("OVS", "Agrandado (OVS)"),
         ("SSL", "Ranura corta (SSL)"))
PAIRS = (("2", "Dos pares, bajo las caras de la columna"), ("1", "Un par, bajo el eje"))
BS, PL, BO, WE, ST = ("beam_side",), ("plate",), ("bolts",), ("weld",), ("stiffeners",)

PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", help=H_UI,
          tip="Por ejemplo: CV-1, columna eje C-4 sobre viga V-12"),
        F(("curve",), "Curva momento-giro (un modelo CalculiX más por eje)", "bool",
          help=H_CURVE, tip="Gira la cabeza de la columna bajo momento puro: da el resorte "
                            "de giro del apoyo para el modelo de la estructura"),
        F(("curve_axes",), "Ejes de la curva", "choice", AXES, help=H_CURVE),
    ],
    "Perfiles": [
        F(("configuration",), "Configuración", "choice", CONFIG, help=H_CONFIG),
        F(("column",), "Columna", "column", help=H_SHAPES,
          tip="W, HSS rectangular, cuadrado o redondo, o PIPE, del catálogo AISC"),
        F(("orientation",), "Orientación de la columna", "choice", ORIENT, help=H_SHAPES),
        F(("column_grade",), "Acero de la columna", "choice", GRADES, help=H_SHAPES),
        F(("lower_column",), "Columna inferior (A-4)", "column", help=H_SHAPES,
          tip="Vacío: la misma de arriba"),
        F(("lower_forces",), "Columna inferior con fuerzas propias (A-4)", "bool",
          help=H_SHAPES, tip="Agrega las columnas Ni a Ti en Cargas; si no, la columna "
                             "inferior toma las mismas fuerzas que la superior"),
        F(("beam",), "Viga", "cb_beam", help=H_SHAPES,
          tip="W, M, S o HP del catálogo AISC; en B-1, HSS rectangular o cuadrado"),
        F(("beam_grade",), "Acero de la viga", "choice", BEAM_GRADES, help=H_SHAPES),
        F(("eccentricity",), "Excentricidad del eje de la columna al alma", help=H_SHAPES,
          tip="A lo ancho de la viga (y); 0 con la columna centrada sobre el alma"),
        F(("milled",), "Extremo de la columna cepillado (compresión por contacto)", "bool",
          help=H_SHAPES, tip="§J1.4 y §M2.6: la soldadura solo toma tracción y corte"),
        F(("tilt_x",), "Inclinación de la columna en x-z (°)", "tilt", help=H_TILT,
          tip="Ángulo con la vertical visto en la elevación a lo largo de la viga; "
              "positivo hacia +x. Máximo 30°"),
        F(("tilt_y",), "Inclinación de la columna en y-z (°)", "tilt", help=H_TILT,
          tip="Ángulo con la vertical visto en la elevación a lo ancho; positivo hacia "
              "+y. Máximo 30°"),
    ],
    "Viga": [
        F(BS + ("end_distance",), "Distancia del eje de la columna al extremo de la viga",
          help=H_BEAM, tip="Vacío: la columna está en el vano (lejos del extremo)"),
        F(BS + ("flanges_braced",), "Alas arriostradas lateralmente en la columna", "bool",
          help=H_BEAM, tip="Con las alas arriostradas no aplica el pandeo lateral del "
                           "alma (§J10.4)"),
        F(BS + ("unbraced_length",), "Largo no arriostrado de las alas (l)", help=H_BEAM,
          tip="Mayor largo sin arriostrar de cualquiera de las alas en la columna (§J10.4)"),
        F(BS + ("loaded_flange_restrained",), "Ala cargada restringida al giro", "bool",
          help=H_BEAM, tip="Ec. J10-6; si no, Ec. J10-7"),
        F(BS + ("torsion_span",), "Distancia entre restricciones a torsión", help=H_BEAM,
          tip="Vigas transversales o puntales a cada lado de la columna. Vacío: ninguna "
              "(con torsión, la verificación no cumple)"),
        F(BS + ("torsion_position",), "De una restricción a la columna", help=H_BEAM,
          tip="Vacío: la columna en el centro"),
    ],
    "Placa y pernos": [
        F(PL + ("length",), "Largo de la placa (a lo largo de la viga)", help=H_PLATE),
        F(PL + ("width",), "Ancho de la placa (a lo ancho de la viga)", help=H_PLATE),
        F(PL + ("thickness",), "Espesor de la placa", help=H_PLATE),
        F(("plate_grade",), "Acero de las placas y atiezadores", "steel", help=H_PLATE),
        F(BO + ("bolt_diameter",), "Diámetro de los pernos", help=H_PLATE),
        F(BO + ("bolt_grade",), "Grado", "bolt", help=H_PLATE),
        F(BO + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_PLATE),
        F(BO + ("hole",), "Agujero", "choice", HOLES, help=H_PLATE),
        F(BO + ("rows",), "Filas a lo largo de la viga", "int", minimum=2, help=H_PLATE,
          tip="Las filas quedan fuera de la columna, a cada lado"),
        F(BO + ("pitch",), "Paso a lo largo de la viga", help=H_PLATE),
        F(BO + ("columns",), "Pernos por fila (a lo ancho)", "int", minimum=2,
          help=H_PLATE),
        F(BO + ("gage",), "Gramil a lo ancho", help=H_PLATE,
          tip="Entre los pernos de una fila; los agujeros deben quedar fuera del filete "
              "del ala con el alma"),
        F(BO + ("slip_critical",), "De deslizamiento crítico", "bool", help=H_PLATE,
          tip="Agrega la verificación de deslizamiento (§J3.9), superficie clase A"),
    ],
    "Placa de apoyo": [
        F(("hss_plate",), "Columna sobre una placa soldada al tubo (B-1)", "bool",
          help=H_HSS, tip="Si no, la columna se suelda directamente a la cara del tubo"),
        F(PL + ("length",), "Largo de la placa (a lo largo de la viga)", help=H_HSS),
        F(PL + ("width",), "Ancho de la placa (a lo ancho de la viga)", help=H_HSS,
          tip="Si llega a las esquinas del tubo, se suelda a ellas con biseles abocinados"),
        F(PL + ("thickness",), "Espesor de la placa", help=H_HSS),
        F(("plate_grade",), "Acero de la placa", "steel", help=H_HSS),
        F(PL + ("weld_size",), "Filete de la placa al tubo", help=H_HSS),
    ],
    "Soldadura": [
        F(WE + ("kind",), "Soldadura de la columna", "choice", WELDS, help=H_WELD),
        F(WE + ("size",), "Filete", help=H_WELD,
          tip="Alrededor de toda la columna (alas y alma de una W)"),
        F(WE + ("electrode",), "Electrodo", "choice", ELECTRODES, help=H_WELD),
    ],
    "Atiezadores": [
        F(ST + ("use",), "Con atiezadores de apoyo (A-3, A-4)", "bool", help=H_STIFF,
          tip="Siempre en A-2; nunca en A-1"),
        F(ST + ("pairs",), "Pares", "choice", PAIRS, help=H_STIFF),
        F(ST + ("width",), "Ancho de cada atiezador (desde el alma)", help=H_STIFF),
        F(ST + ("thickness",), "Espesor", help=H_STIFF),
        F(ST + ("clip",), "Recorte de la esquina", help=H_STIFF),
        F(ST + ("weld_size",), "Filete al alma (en las dos caras)", help=H_STIFF,
          tip="Vacío o 0: no se verifica"),
        F(ST + ("full_depth",), "Altura completa", "bool", help=H_STIFF),
    ],
}
NOTES = {
    "Perfiles": "Ejes de la viga: x a lo largo, y a lo ancho, z hacia arriba; origen en la "
                "cara superior del ala, sobre el alma.",
    "Viga": "Datos de la viga en la columna: cercanía al extremo (§J10), arriostramiento "
            "de las alas (§J10.4) y restricciones a la torsión (Guía de Diseño 9).",
    "Placa y pernos": "Configuraciones A-1, A-2 y A-4: placa soldada a la columna y "
                      "apernada al ala. Las filas de pernos quedan a lo largo de la viga, "
                      "centradas en el eje de la columna.",
    "Placa de apoyo": "Configuración B-1 (viga HSS): placa entre la columna y la cara "
                      "superior del tubo, soldada al tubo en todo su contorno. Reparte la "
                      "carga sobre la cara y puede llegar a las paredes laterales.",
    "Atiezadores": "Atiezadores de apoyo a los dos lados del alma bajo la columna (§J10.8): "
                   "toman toda la compresión.",
}


def _beam_labels() -> list[str]:
    """W, M, S and HP shapes and rectangular or square HSS of the AISC catalogue."""
    db = aisc_shapes()
    out: list[str] = []
    for t in ("W", "M", "S", "HP", "HSS"):
        try:
            labels = db.labels(t)
        except Exception:
            continue
        out += [x for x in labels if t != "HSS" or x.upper().count("X") == 2]
    return out


def _column_labels() -> list[str]:
    """W, HSS and PIPE shapes of the AISC catalogue."""
    db = aisc_shapes()
    out: list[str] = []
    for t in ("W", "HSS", "PIPE"):
        try:
            out += db.labels(t)
        except Exception:
            continue
    return out


class CBForm(TBForm):
    TOGGLES: dict = {}
    NOTES = NOTES
    HELP_TOPIC = "14"
    SECTIONS = {"Identificación": H_UI, "Perfiles": H_SHAPES, "Viga": H_BEAM,
                "Placa y pernos": H_PLATE, "Placa de apoyo": H_HSS, "Soldadura": H_WELD,
                "Atiezadores": H_STIFF}

    def _make(self, f: TBField) -> QWidget:
        if f.kind == "tilt":
            angle = QDoubleSpinBox()
            angle.setRange(-30.0, 30.0)
            angle.setDecimals(1)
            angle.setSingleStep(1.0)
            angle.setSuffix(" °")
            angle.valueChanged.connect(lambda v, f=f: self._commit(f, round(v, 2)))
            return angle
        if f.kind == "int":
            spin = QSpinBox()
            spin.setRange(getattr(f, "minimum", 1), getattr(f, "maximum", 12))
            spin.valueChanged.connect(lambda v, f=f: self._commit(f, int(v)))
            return spin
        if f.kind in ("column", "cb_beam"):
            box = QComboBox()
            box.setEditable(True)
            box.addItems(_column_labels() if f.kind == "column" else _beam_labels())
            box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            completer = box.completer()
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            box.textActivated.connect(lambda text, f=f: self._commit(f, text))
            box.lineEdit().editingFinished.connect(
                lambda f=f, b=box: self._commit(f, b.currentText().strip()))
            offer(box, lambda: self.editor.state.units)
            return box
        return super()._make(f)

    def _commit(self, f: TBField, value: Any) -> None:
        if f.kind in ("column", "beam", "cb_beam") and _get(self.editor.data, f.path) == value:
            return
        if f.path == ST + ("pairs",):
            value = int(value)
        super()._commit(f, value)

    def refresh(self, data: dict[str, Any]) -> None:
        super().refresh(data)
        self._loading = True
        try:
            for f in self.fields:
                w = self.widgets[f.path]
                value = _get(data, f.path)
                if isinstance(w, QSpinBox):
                    w.setValue(int(value) if str(value).strip() else w.minimum())
                elif f.path == ST + ("pairs",):
                    w.setCurrentIndex(max(0, w.findData(str(value or 2))))
        finally:
            self._loading = False

    def _enable(self, data: dict[str, Any]) -> None:
        for path, on in enabled(data).items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields apply to the configuration of ``data``."""
    config = str(data.get("configuration") or "")
    plated = config in cp.PLATED
    through = config == "through"
    hss = config == "hss"
    braced = bool(_get(data, BS + ("flanges_braced",)))
    stiff = cp.stiffened(data)
    fillet = str(_get(data, WE + ("kind",)) or "fillet") == "fillet"
    out: dict[tuple[str, ...], bool] = {
        ("orientation",): not cp.is_round(data),
        ("lower_column",): through, ("lower_forces",): through,
        ("eccentricity",): not hss,
        BS + ("flanges_braced",): not hss,
        BS + ("unbraced_length",): not braced and not through and not hss,
        BS + ("loaded_flange_restrained",): not braced and not through and not hss,
        BS + ("torsion_span",): not hss,
        BS + ("torsion_position",): not hss and bool(
            str(_get(data, BS + ("torsion_span",)) or "").strip()),
        WE + ("size",): fillet,
        ST + ("use",): config in ("welded", "through"),
        ("tilt_x",): not through, ("tilt_y",): not through,
        ("curve_axes",): cp.wants_curve(data),
    }
    for f in PAGES["Placa y pernos"]:
        if f.path != ("plate_grade",):
            out[f.path] = plated
    for f in PAGES["Atiezadores"]:
        if f.path != ST + ("use",):
            out[f.path] = stiff
    for f in PAGES["Placa de apoyo"]:
        out[f.path] = hss and (f.path == ("hss_plate",) or cp.hss_plate(data))
    return out


def pages_used(data: dict[str, Any]) -> list[str]:
    """Geometry pages that apply to the configuration of ``data``, in ribbon order."""
    config = str(data.get("configuration") or "")
    if config == "hss":
        return ["Perfiles", "Viga", "Placa de apoyo", "Soldadura"]
    out = ["Perfiles", "Viga"] + (["Placa y pernos"] if config in cp.PLATED else []) + \
        ["Soldadura"]
    if config != "bolted":
        out.append("Atiezadores")
    return out


class ColumnOnBeamLoads(ThroughBoltLoads):
    """Cases and combinations of the column on a beam being edited (LRFD or ASD)."""

    columns = tuple(CaseColumn(k, k, Kind.MOMENT if k[0] in "MT" else Kind.FORCE)
                    for k in cp.CASE_KEYS)
    methods = cp.METHODS
    result_heads = cp.CASE_KEYS

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        out = []
        for c in cp.combinations(data, self.units):
            values = [(c.values.get(col.key, 0.0), col.kind) for col in self.columns]
            out.append((combos[c.name], values))
        return out

    def hidden(self) -> set[str]:
        data = self.editor.data
        out = set() if cp.lower_forces(data) else set(cp.LOWER_KEYS)
        return out if cp.is_hss(data) else out | {"Nb"}


class CBLoadsPanel(TBLoadsPanel):
    """The Loads tab of a column on a beam."""

    def __init__(self, editor: ColumnOnBeamEditor) -> None:
        super(TBLoadsPanel, self).__init__(ColumnOnBeamLoads(editor), intro=(
            "Casos de carga de servicio: fuerzas de la columna en la cara superior de la "
            "placa, en ejes de la viga (x a lo largo, y a lo ancho, z hacia arriba). N "
            "axial (tracción positiva, compresión negativa), Vx y Vy cortantes, Mx momento "
            "alrededor del eje de la viga, My momento en el plano de la viga, T torsión de "
            "la columna; Mb momento de la viga en la columna (§J10.4); sobre una viga HSS, Nb "
            "fuerza axial de la viga (Q_f de §K1.3). En A-4 con fuerzas "
            "propias, Ni a Ti son las de la columna inferior. Con la columna inclinada, N, "
            "V y M van en ejes de la columna (N a lo largo de su eje). Las combinaciones ASCE 7 "
            "(LRFD o ASD) se generan de los tipos. Un número sin unidad se toma en las "
            "unidades del proyecto."))


class ColumnOnBeamEditor(ThroughBoltEditor):
    """The widgets of the column on a beam selected in the project tree."""

    PAGES = PAGES
    FORM = CBForm
    LOADS = CBLoadsPanel

    def __init__(self, state) -> None:
        super().__init__(state)
        self.detailing: list = []
        self.curves: list = []
        """Moment-rotation curves (cb_fem.CBCurve) of the last solution."""

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def connection(self):
        return cp.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return cp.combinations(self.data, self.state.units)

    def wants_curve(self) -> bool:
        return cp.wants_curve(self.data)

    def curve_axes(self) -> tuple[str, ...]:
        return cp.curve_axes(self.data) if self.wants_curve() else ()

    def add_curve(self, curve) -> None:
        self.curves = [c for c in self.curves if c.axis != curve.axis] + [curve]
        self.curves.sort(key=lambda c: c.axis != "y")
        self.results_changed.emit()

    def run(self) -> list:
        self.curves = []
        res = cp.run(self.data, self.state.units)
        self.detailing = res.detailing
        out = list(res.combos)
        out.insert(0, cp.ComboResult(cp.Combination(DETAIL_COMBO), res.detailing))
        return out

    def cb_results(self) -> cp.ColumnOnBeamResults:
        combos = [r for r in self.results if r.combo.name != DETAIL_COMBO]
        return cp.ColumnOnBeamResults(combos, self.detailing, list(self.curves))

    def _report_args(self) -> tuple:
        return (self.data, self.cb_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return cp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                              picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return cp.report_docx(path, figure_dir, *self._report_args(),
                              figures=self.help_dir(), picture=picture,
                              fem_figures=fem_figures)

    def summary(self) -> str:
        return cp.summary(self.data)

    @staticmethod
    def new(name: str) -> dict[str, Any]:
        return copy.deepcopy(cp.new_connection(name))


class CBFemWorker(FemWorker):
    """The CalculiX runs of a column on a beam: the ticked combinations and, when asked
    for, the moment-rotation curves alongside them (one per axis)."""

    curve_done = Signal(object)
    curve_failed = Signal(str, str)

    def __init__(self, conn, combos: list, out, edition, *, axes: tuple[str, ...] = (),
                 **kwargs) -> None:
        from openfemconex import cb_fem

        super().__init__(conn, combos, out, edition, solver=cb_fem.solve_combination,
                         extra_runs=len(axes), **kwargs)
        self.axes = axes
        """Axes of the curves to solve."""

    def extra_tasks(self) -> list:
        return [lambda a=axis: self._curve(a) for axis in self.axes]

    def _curve(self, axis: str) -> None:
        from openfemconex import cb_fem
        from openfemconex.runner import CcxCancelled

        try:
            curve = cb_fem.moment_rotation(
                self.conn, self.out, axis=axis, ccx=self.ccx, threads=self.threads,
                cancel=self.cancel, fast=self.fast, settings=self.settings,
                started=lambda name, sta: self.started_combo.emit(name, str(sta)),
                progress=lambda text: self.stage.emit(f"{cb_fem.CURVE} {axis}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curve_failed.emit(axis, f"{type(exc).__name__}: {exc}")
            return
        self.curve_done.emit(curve)
