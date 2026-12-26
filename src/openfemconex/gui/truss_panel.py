# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the truss support on an HSS or W column: data forms, loads, checks and traces.

Built on the widgets of the through-bolt connection, like the splices; the pages of
data (one per member, each switched on or off), the load columns (six end forces per
member and the column forces), the calculation and the help sections of each field
(F1, help topic 11) are its own.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from openconex.core.shapes import aisc_shapes
from openconex.units import Kind
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter, QSpinBox, QWidget

from openfemconex import truss_project as trp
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

__all__ = ["PAGES", "TRField", "TrussEditor", "TrussFemWorker"]

THICKNESS = {"thickness", "size", "weld_size"}


@dataclass(frozen=True)
class TRField(TBField):
    maximum: int = 20
    """``int`` fields: largest value."""

    def quantity_kind(self) -> Kind:
        if self.key == "weld_modulus":
            return Kind.AREA
        return Kind.THICKNESS if self.key in THICKNESS else Kind.LENGTH


F = TRField
H_UI, H_PATH = "Cargas y reporte", "Cómo viaja la fuerza"
H_COLUMN, H_PLATES, H_BOLTS = "Columna", "Placas", "Pernos"
H_STIFF, H_MEMBERS = "Atiezadores", "Barras de la armadura"
H_FEM = "Modelo CalculiX"
"""Sections of help topic 11 (Spanish headings) that F1 opens for the fields."""
THREADS = (("N", "Incluida en el plano de corte (N)"), ("X", "Excluida (X)"))
ELECTRODES = (("E70XX", "E70XX"), ("E80XX", "E80XX"))
PROCESSES = (("SMAW", "SMAW (electrodo revestido)"), ("GMAW", "GMAW o FCAW (alambre)"))
CP, TP, BO, ST = ("column_plate",), ("truss_plate",), ("bolts",), ("stiffener",)


def _member_page(role: str) -> list[TBField]:
    m = ("members", role)
    return [
        F(m + ("section",), "Perfil", "section", help=H_MEMBERS,
          tip="Cualquier perfil del catálogo AISC: ángulo doble 2L, HSS, W, T..."),
        F(m + ("grade",), "Acero", "steel", help=H_MEMBERS),
        F(m + ("angle",), "Ángulo sobre la horizontal [°]", "name", help=H_MEMBERS,
          tip="Positivo hacia arriba, medido desde la columna hacia la armadura"),
        F(m + ("z",), "Altura del punto de trabajo", help=H_MEMBERS,
          tip="Sobre el centro de los pernos (negativo: debajo)"),
        F(m + ("x",), "Distancia del punto de trabajo a la placa", help=H_MEMBERS,
          tip="Vacío = 0: en la cara de la placa de armadura"),
        F(m + ("weld_size",), "Filete del extremo", help=H_MEMBERS),
        F(m + ("weld_length",), "Longitud total de soldadura", help=H_MEMBERS),
        F(m + ("weld_modulus",), "Módulo de las soldaduras para M_y", help=H_MEMBERS,
          tip="Vacío: dos líneas de la mitad de la longitud separadas por el peralte "
              "del perfil"),
        F(m + ("U",), "Factor de rezago U (Tabla D3.1)", "name", help=H_MEMBERS,
          tip="1 con todos los elementos soldados"),
    ]


PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", tip="Por ejemplo: AA-1, eje 3",
          help=H_UI),
        F(("curve",), "Curva momento-giro del apoyo (un modelo CalculiX más)", "bool",
          help=H_FEM, tip="Da el resorte de giro del apoyo para el modelo de la armadura"),
        F(("curve_combination",), "Combinación de la curva", "name", help=H_FEM,
          tip="Vacío: la de mayor momento en el centro de los pernos"),
    ],
    "Columna": [
        F(("column",), "Columna (HSS rectangular o W)", "hss", help=H_COLUMN,
          tip="HSS: la placa de columna va sobre la cara de ancho B. W: la placa de "
              "armadura va pernada al ala"),
        F(("column_grade",), "Acero de la columna", "steel", help=H_COLUMN),
        F(("column_near_end",), "La columna W termina en el nudo", "bool", help=H_COLUMN,
          tip="Extremo de la columna a menos de su peralte de los pernos (Ec. J10-3 y "
              "J10-5)"),
        F(("plate_grade",), "Acero de placas y atiezadores", "steel", help=H_PLATES),
        F(("electrode",), "Electrodo", "choice", ELECTRODES, help=H_PLATES),
        F(("process",), "Proceso de la ranura acampanada", "choice", PROCESSES,
          help=H_PLATES, tip="La garganta efectiva depende del proceso (Tabla J2.2)"),
    ],
    "Placa de columna": [
        F(CP + ("width",), "Ancho", help=H_PLATES),
        F(CP + ("thickness",), "Espesor", help=H_PLATES),
        F(CP + ("top",), "Del centro de los pernos al borde superior", help=H_PLATES),
        F(CP + ("bottom",), "Del centro de los pernos al borde inferior", help=H_PLATES),
        F(CP + ("corner_weld",), "Longitud de la ranura en cada esquina", help=H_PLATES,
          tip="Vacío: toda la altura de la placa"),
    ],
    "Placa de armadura": [
        F(TP + ("width",), "Ancho", help=H_PLATES),
        F(TP + ("thickness",), "Espesor", help=H_PLATES),
        F(TP + ("top",), "Del centro de los pernos al borde superior", help=H_PLATES),
        F(TP + ("bottom",), "Del centro de los pernos al borde inferior", help=H_PLATES),
        F(TP + ("c",), "De los pernos a la soldadura de las barras", help=H_PLATES,
          tip="Brazo del T de la Parte 9 en la placa de armadura"),
    ],
    "Pernos": [
        F(BO + ("bolt_diameter",), "Diámetro", help=H_BOLTS),
        F(BO + ("bolt_grade",), "Grado", "bolt", help=H_BOLTS),
        F(BO + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_BOLTS),
        F(BO + ("rows",), "Filas", "int", help=H_BOLTS),
        F(BO + ("columns",), "Columnas", "int", maximum=4, help=H_BOLTS,
          tip="Normalmente 2, una a cada lado de la columna"),
        F(BO + ("pitch",), "Paso entre filas", help=H_BOLTS),
        F(BO + ("gage",), "Gramil (entre columnas)", help=H_BOLTS),
        F(BO + ("slip_critical",), "De deslizamiento crítico", "bool", help=H_BOLTS,
          tip="Pretensados, clase A; agrega la verificación de deslizamiento"),
    ],
    "Atiezadores": [
        F(ST + ("thickness",), "Espesor", help=H_STIFF),
        F(ST + ("plate_leg",), "Lado sobre la placa de columna", help=H_STIFF,
          tip="Vacío: del borde de la placa a la pared de la HSS"),
        F(ST + ("wall_leg",), "Lado sobre la pared de la HSS", help=H_STIFF),
        F(ST + ("size",), "Filete (a los dos lados)", help=H_STIFF),
    ],
    **{trp.ROLES[r][1]: _member_page(r) for r in trp.ROLES},
}
NOTES = {
    "Columna": "HSS rectangular: placa de columna soldada a sus esquinas y atiezadores. "
               "W (también HP, M o S): la placa de armadura se perna directamente al ala; "
               "la placa de columna y los atiezadores no se usan.",
    "Placa de columna": "Soldada a las dos esquinas de la HSS con ranura acampanada; las "
                        "distancias se miden desde el centro del grupo de pernos.",
    "Pernos": "Filas a paso constante, centradas en el grupo; el gramil separa las "
              "columnas, que deben quedar fuera de la HSS (en una W, dentro del ala y a "
              "distancia del alma).",
    "Atiezadores": "Triangulares, uno sobre y otro bajo cada fila de pernos, a los dos "
                   "lados de la columna: llevan la tracción del perno a la pared lateral "
                   "de la HSS.",
    **{trp.ROLES[r][1]: "Fuerzas de la barra en Cargas, columnas "
                        f"{trp.ROLES[r][0]} N … {trp.ROLES[r][0]} Mz."
       for r in trp.ROLES},
}


def _hss_labels() -> list[str]:
    """Rectangular HSS and W (HP, M, S) shapes of the AISC catalogue."""
    db = aisc_shapes()
    out = [n for n in db.labels("HSS") if n.count("X") == 2]
    for t in trp.W_TYPES:
        try:
            out += db.labels(t)
        except Exception:
            continue
    return out


def _section_labels() -> list[str]:
    db = aisc_shapes()
    out: list[str] = []
    for t in ("2L", "L", "HSS", "WT", "W", "C", "MC", "PIPE"):
        try:
            out += db.labels(t)
        except Exception:
            continue
    return out


class TRForm(TBForm):
    TOGGLES = {
        "Atiezadores": ("stiffener", "Lleva atiezadores entre las filas de pernos",
                        trp.STIFFENER_DEFAULT),
        **{trp.ROLES[r][1]: (("members", r), f"La armadura tiene {trp.ROLES[r][1].lower()} "
                                             "en este nudo", trp.MEMBER_DEFAULTS[r])
           for r in trp.ROLES},
    }
    NOTES = NOTES
    HELP_TOPIC = "11"
    SECTIONS = {"Identificación": H_UI, "Columna": H_COLUMN, "Placa de columna": H_PLATES,
                "Placa de armadura": H_PLATES, "Pernos": H_BOLTS, "Atiezadores": H_STIFF,
                **{trp.ROLES[r][1]: H_MEMBERS for r in trp.ROLES}}

    def _make(self, f: TBField) -> QWidget:
        if f.kind == "int":
            spin = QSpinBox()
            spin.setRange(1, getattr(f, "maximum", 20))
            spin.valueChanged.connect(lambda v, f=f: self._commit(f, int(v)))
            return spin
        if f.kind in ("hss", "section"):
            box = QComboBox()
            box.setEditable(True)
            box.addItems(_hss_labels() if f.kind == "hss" else _section_labels())
            box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            completer = box.completer()
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            box.textActivated.connect(lambda text, f=f: self._commit(f, text))
            offer(box, lambda: self.editor.state.units)
            return box
        return super()._make(f)

    def _commit(self, f: TBField, value: Any) -> None:
        if f.kind == "name" and f.key in ("angle", "U") and isinstance(value, str):
            value = value.replace(",", ".").replace("°", "").strip()
        super()._commit(f, value)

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
        columns = int(_get(data, BO + ("columns",)) or 1)
        if BO + ("gage",) in self.widgets:
            self.widgets[BO + ("gage",)].setEnabled(columns > 1)
        if ("curve_combination",) in self.widgets:
            self.widgets[("curve_combination",)].setEnabled(trp.wants_curve(data))
        w = trp.is_w(data)
        for path, widget in self.widgets.items():
            if path[:1] == CP or path == ("process",):
                widget.setEnabled(not w)
            elif path[:1] == ST and w:
                widget.setEnabled(False)
            elif path == ("column_near_end",):
                widget.setEnabled(w)
        if self.toggle is not None and self.block == "stiffener":
            self.toggle.setEnabled(not w)


def _columns() -> tuple[CaseColumn, ...]:
    out = []
    for key in trp.CASE_KEYS:
        kind = Kind.MOMENT if key.split("_")[-1].startswith("M") else Kind.FORCE
        out.append(CaseColumn(key, key.replace("_", " "), kind))
    return tuple(out)


class TrussLoads(ThroughBoltLoads):
    """Cases and combinations of the truss support being edited (LRFD or ASD)."""

    columns = _columns()
    methods = trp.METHODS
    result_heads = tuple(c.label for c in columns)

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        out = []
        for c in trp.combinations(data, self.units):
            values = [(c.values.get(col.key, 0.0), col.kind) for col in self.columns]
            out.append((combos[c.name], values))
        return out

    def hidden(self) -> set[str]:
        members = self.editor.data.get("members") or {}
        off = {short for role, (short, _) in trp.ROLES.items() if not members.get(role)}
        return {k for k in trp.CASE_KEYS if k.split("_")[0] in off}


class TRLoadsPanel(TBLoadsPanel):
    """The Loads tab of a truss support."""

    def __init__(self, editor: TrussEditor) -> None:
        super(TBLoadsPanel, self).__init__(TrussLoads(editor), intro=(
            "Casos de carga de servicio: fuerzas del extremo de cada barra en sus ejes, en "
            "su punto de trabajo, como las da el análisis de la armadura. N axial (tracción "
            "positiva), Vz y My en el plano de la armadura, Vy y Mz fuera de él, Mx torsión. "
            "CS cuerda superior, CI cuerda inferior, D diagonal, MO montante; Pc y Mc son "
            "la axial (tracción positiva) y el momento de la columna en el nudo (solo para "
            "Q_f). Las combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos. Un número "
            "sin unidad se toma en las unidades del proyecto."))
        self.result_heads_hidden()

    def result_heads_hidden(self) -> None:
        hidden = {k.replace("_", " ") for k in self.source.hidden()}
        for i in range(self.combos.columnCount()):
            head = self.combos.horizontalHeaderItem(i)
            if head is not None:
                self.combos.setColumnHidden(i, head.text() in hidden)


class TrussEditor(ThroughBoltEditor):
    """The widgets of the truss support selected in the project tree."""

    PAGES = PAGES
    FORM = TRForm
    LOADS = TRLoadsPanel

    def __init__(self, state) -> None:
        super().__init__(state)
        self.detailing: list = []
        self.curve = None
        """Moment-rotation curve (truss_fem.TrussCurve) of the last solution."""

    def wants_curve(self) -> bool:
        return trp.wants_curve(self.data)

    def set_curve(self, curve) -> None:
        self.curve = curve
        self.results_changed.emit()

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def connection(self):
        return trp.build(self.data, self.state.units)

    def geometry(self) -> list:
        return trp.member_geometry(self.data, self.state.units)

    def combination_list(self) -> list:
        return trp.combinations(self.data, self.state.units)

    def run(self) -> list:
        self.curve = None
        res = trp.run(self.data, self.state.units)
        self.detailing = res.detailing
        out = list(res.combos)
        out.insert(0, trp.ComboResult(trp.Combination(DETAIL_COMBO), res.detailing))
        return out

    def truss_results(self) -> trp.TrussResults:
        combos = [r for r in self.results if r.combo.name != DETAIL_COMBO]
        return trp.TrussResults(combos, self.detailing, self.curve)

    def _report_args(self) -> tuple:
        return (self.data, self.truss_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return trp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                               picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return trp.report_docx(path, figure_dir, *self._report_args(),
                               figures=self.help_dir(), picture=picture,
                               fem_figures=fem_figures)

    def summary(self) -> str:
        return trp.summary(self.data)

    @staticmethod
    def new(name: str) -> dict[str, Any]:
        return copy.deepcopy(trp.new_connection(name))


class TrussFemWorker(FemWorker):
    """The CalculiX runs of a truss support: the ticked combinations and, when asked
    for, the moment-rotation curve alongside them."""

    curve_done = Signal(object)
    curve_failed = Signal(str)

    def __init__(self, conn, combos: list, out, edition, *, curve=None, **kwargs) -> None:
        from openfemconex import truss_fem

        super().__init__(conn, combos, out, edition, solver=truss_fem.solve_combination,
                         extra_runs=1 if curve is not None else 0, **kwargs)
        self.curve = curve
        """The combination of the curve, None for no curve."""

    def extra_tasks(self) -> list:
        return [self._curve] if self.curve is not None else []

    def _curve(self) -> None:
        from openfemconex import truss_fem
        from openfemconex.runner import CcxCancelled

        try:
            curve = truss_fem.moment_rotation(
                self.conn, self.curve, self.out, ccx=self.ccx, threads=self.threads,
                cancel=self.cancel, fast=self.fast, settings=self.settings,
                started=lambda name, sta: self.started_combo.emit(name, str(sta)),
                progress=lambda text: self.stage.emit(f"{truss_fem.CURVE}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curve_failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.curve_done.emit(curve)
