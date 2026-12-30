# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the moment connections to HSS columns: data forms, loads, checks and traces.

Built on the widgets of the other connections; the pages of data, the load columns and the
help sections of each field (F1, help topic 23) are its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from typing import Any

from openconex.core.materials import STEELS
from openconex.units import Kind
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter, QDoubleSpinBox, QLabel, QWidget

from openfemconex import hss_moment_project as mh
from openfemconex.gui.bracing_panel import ELECTRODES
from openfemconex.gui.hss_splice_panel import GRADES, THREADS, _tube_labels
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
from openfemconex.i18n import tr

__all__ = ["PAGES", "HCFemWorker", "HSSMomentEditor", "MHForm", "enabled", "pages_used"]

THICKNESS = {"thickness", "weld", "flange_weld_size", "top_thickness", "bottom_thickness",
             "top_weld_to_column", "bottom_weld_to_column", "top_weld_to_beam",
             "bottom_weld_to_beam"}


@dataclass(frozen=True)
class MHField(TBField):
    def quantity_kind(self) -> Kind:
        if self.key == "rows":
            return Kind.DIMENSIONLESS
        if self.key == "V_gravity":
            return Kind.FORCE
        return Kind.THICKNESS if self.key in THICKNESS else Kind.LENGTH


F = MHField
WP, PL, TE, BO = ("web_plate",), ("plates",), ("tee",), ("bolts",)
H_UI, H_DETAILS, H_COLUMN, H_WEB, H_DIRECT, H_DIAPHRAGM, H_THROUGH, H_TEE, H_BOLTS, H_LOADS, \
    H_CURVE, H_INTERNAL, H_SEISMIC = \
    "Cargas y reporte", "Los cinco detalles", "La columna HSS", "Placa del alma", \
    "Alas soldadas a la cara", "Diafragma externo", "Placas pasantes", "WT en cada ala", \
    "Pernos del ala", "Signos de las cargas", "Curva momento-giro", \
    "Diafragma interno", "Marcos ordinarios (OMF)"
"""Sections of help topic 23 (Spanish headings) that F1 opens for the fields."""
BEAM, COLUMN, WEB, FLANGES, PLATES, TEE, BOLTS, SEISMIC = \
    "Viga", "Columna HSS", "Placa del alma", "Soldadura de las alas", \
    "Diafragmas o placas pasantes", "WT", "Pernos del ala", "Diseño sísmico"
STEEL = tuple((g, g) for g in STEELS)
BOTTOM_TIP = "Vacío: igual a la superior"


def _plate_fields(position: str) -> list[TBField]:
    name = "superior" if position == "top" else "inferior"
    tip = BOTTOM_TIP if position == "bottom" else ""

    def f(key: str, label: str, kind: str = "text", text: str = "") -> TBField:
        return F(PL + (f"{position}_{key}",), f"{label} {name}", kind, tip=tip or text)

    return [
        f("width", "Ancho de la placa", text="En la viga. Vacío en un diafragma: la columna más "
                                            "las dos franjas"),
        f("thickness", "Espesor de la placa"),
        f("weld_to_column", "Filete a la columna, placa",
          text="Diafragma: en cada cara soldada. Placa pasante: por encima y por debajo de ella. "
               "Diafragma interno, vacío: penetración completa (CJP)"),
        f("weld_to_beam", "Filete a la viga, placa"),
        f("weld_length", "Largo del filete a la viga, placa", text="A cada lado"),
        F(PL + (f"{position}_transverse_weld",), f"Filete también en el extremo, placa {name}",
          "bool"),
    ]


PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", help=H_UI, tip="Por ejemplo: MT-1, eje B-3"),
        F(("detail",), "Detalle de las alas", "choice", tuple(mh.DETAILS.items()),
          help=H_DETAILS),
    ],
    BEAM: [
        F(("beam",), "Perfil", "beam", help=H_DETAILS,
          tip="Perfiles W, M, S y HP del catálogo AISC"),
        F(("beam_grade",), "Acero", "steel", help=H_DETAILS),
        F(("two_sided",), "Vigas en las dos caras opuestas", "bool", help=H_COLUMN,
          tip="La misma viga y el mismo detalle. Agrega V2 y M2 a los casos de carga"),
        F(("gap",), "Holgura de la viga a la columna", help=H_DETAILS,
          tip="De la cara de la columna al extremo de la viga. Con WT, mayor que el espesor de su "
              "ala; con diafragma a tope, hasta donde llega él"),
        F(("span",), "Luz libre entre caras de columna", help=H_CURVE,
          tip="Para clasificar la conexión con la curva momento-giro: K_s·L/EI"),
        F(("electrode",), "Electrodo", "choice", ELECTRODES, help=H_DETAILS),
    ],
    COLUMN: [
        F(("column",), "Columna", "tube", help=H_COLUMN,
          tip="HSS cuadrado o rectangular del catálogo AISC"),
        F(("column_grade",), "Acero", "choice", GRADES, help=H_COLUMN),
        F(("column_turned",), "La viga llega a la cara más ancha", "bool", help=H_COLUMN,
          tip="Solo rectangulares. Sin marcar, la viga llega a la cara angosta"),
        F(("column_end_distance",), "Del ala de la viga al extremo libre", help=H_COLUMN,
          tip="Vacío: la columna continúa. Cerca del extremo las paredes resisten la mitad "
              "(AISC 360-22 §K1.4)"),
    ],
    WEB: [
        F(WP + ("thickness",), "Espesor", help=H_WEB),
        F(WP + ("length",), "Largo (vertical)", help=H_WEB),
        F(WP + ("grade",), "Acero", "steel", help=H_WEB),
        F(WP + ("rows",), "Número de pernos", "name", help=H_WEB),
        F(WP + ("bolt_diameter",), "Diámetro de los pernos", help=H_WEB),
        F(WP + ("bolt_grade",), "Grado de los pernos", "bolt", help=H_WEB),
        F(WP + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_WEB),
        F(WP + ("spacing",), "Separación de los pernos", help=H_WEB),
        F(WP + ("lev",), "Borde vertical l_ev", help=H_WEB),
        F(WP + ("leh",), "Borde horizontal l_eh", help=H_WEB),
        F(WP + ("bolt_distance",), "De la columna a los pernos", help=H_WEB,
          tip="De la cara de la columna a la línea de pernos"),
        F(WP + ("weld",), "Filete a la columna, a cada lado", help=H_WEB),
        F(WP + ("wall_moment",), "La pared toma el momento del cortante", "bool", help=H_WEB,
          tip="Revisa el punzonado de la pared (Manual Ec. 10-10). Sin marcar, las alas "
              "toman ese momento"),
    ],
    FLANGES: [
        F(("flange_weld",), "Soldadura de cada ala", "choice",
          (("cjp", "Penetración completa (CJP)"), ("fillet", "Filete en las dos caras del ala")),
          help=H_DIRECT),
        F(("flange_weld_size",), "Tamaño del filete", help=H_DIRECT),
    ],
    PLATES: [
        F(PL + ("joint",), "Unión a la viga", "choice", tuple(mh.JOINTS.items()),
          help=H_DIAPHRAGM, tip="Una placa pasante se une con pernos o con filetes"),
        F(PL + ("grade",), "Acero de las placas", "steel", help=H_DIAPHRAGM),
        F(PL + ("strip",), "Ancho de la franja w_s", help=H_DIAPHRAGM,
          tip="Lo que sobresale el diafragma a cada lado de la columna"),
        F(PL + ("method",), "Resistencia del diafragma", "choice",
          tuple(mh.DIAPHRAGM_METHODS.items()), help=H_DIAPHRAGM),
        F(PL + ("angle",), "Ángulo de la transición", "degrees", help=H_DIAPHRAGM,
          tip="Entre la franja y el ala de la viga. CIDECT pide 30° o menos"),
        F(PL + ("weld_sides",), "Caras del diafragma soldadas a la columna", "choice",
          (("2", "Las dos: por encima y por debajo"), ("1", "Una")), help=H_DIAPHRAGM),
        *(F(f.path, f.label, f.kind, f.options, f.tip, H_THROUGH)
          for position in mh.POSITIONS for f in _plate_fields(position)),
    ],
    TEE: [
        F(TE + ("shape",), "Perfil WT", "tee", help=H_TEE, tip="WT del catálogo AISC"),
        F(TE + ("grade",), "Acero", "steel", help=H_TEE),
        F(TE + ("length",), "Largo de la WT", help=H_TEE,
          tip="A lo ancho de la columna: debe llegar a sus dos esquinas"),
        F(("process",), "Proceso de soldadura", "choice", tuple((p, p) for p in mh.PROCESSES),
          help=H_TEE, tip="Fija la garganta de las soldaduras de las esquinas (Tabla J2.2)"),
    ],
    BOLTS: [
        F(BO + ("bolt_diameter",), "Diámetro", help=H_BOLTS),
        F(BO + ("bolt_grade",), "Grado", "bolt", help=H_BOLTS),
        F(BO + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_BOLTS),
        F(BO + ("rows",), "Filas en cada una de las dos líneas", "name", help=H_BOLTS),
        F(BO + ("spacing",), "Separación entre filas", help=H_BOLTS),
        F(BO + ("gage",), "Gramil", help=H_BOLTS, tip="Entre las dos líneas de pernos"),
        F(BO + ("plate_lev",), "Al extremo de la placa o de la WT", help=H_BOLTS),
        F(BO + ("beam_lev",), "Al extremo de la viga", help=H_BOLTS,
          tip="Con WT sale de su peralte y de la holgura"),
    ],
    SEISMIC: [
        F(("seismic", "system"), "Sistema", "choice", tuple(mh.SYSTEMS.items()), help=H_SEISMIC,
          tip="AISC 358-22 no precalifica estas conexiones: solo marcos ordinarios"),
        F(("seismic", "restraint"), "Clase de la conexión", "choice",
          tuple(mh.RESTRAINTS.items()), help=H_SEISMIC,
          tip="La curva momento-giro comprueba que la conexión sea de esta clase"),
        F(("seismic", "V_gravity"), "Cortante de gravedad", help=H_SEISMIC,
          tip="El de la combinación sísmica, en la cara de la columna. Se suma al de la Ec. E1-1"),
    ],
}
NOTES = {
    "Identificación": "Con el detalle cambian las páginas de datos. Los límites de aplicación y "
                      "las distancias mínimas aparecen como verificaciones.",
    PLATES: "Los campos vacíos de la placa inferior repiten los de la superior.",
}


class MHForm(TBForm):
    TOGGLES: dict = {}
    NOTES = NOTES
    HELP_TOPIC = "23"
    SECTIONS = {"Identificación": H_UI, BEAM: H_DETAILS, COLUMN: H_COLUMN, WEB: H_WEB,
                FLANGES: H_DIRECT, PLATES: H_DIAPHRAGM, TEE: H_TEE, BOLTS: H_BOLTS,
                SEISMIC: H_SEISMIC}

    def __init__(self, editor: HSSMomentEditor, title: str, fields: list[TBField]) -> None:
        super().__init__(editor, title, fields)
        self.info = QLabel()
        """Geometry that comes out of the data, and warnings."""
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.RichText)
        layout = self.layout()
        layout.insertWidget(layout.count() - 1, self.info)  # type: ignore[attr-defined]

    def _make(self, f: TBField) -> QWidget:
        if f.kind == "degrees":
            spin = QDoubleSpinBox()
            spin.setRange(0.0, 60.0)
            spin.setDecimals(1)
            spin.setSuffix(" °")
            spin.setKeyboardTracking(False)
            spin.valueChanged.connect(lambda v, f=f: self._commit(f, round(v, 2)))
            return spin
        if f.kind in ("tube", "tee"):
            box = QComboBox()
            box.setEditable(True)
            box.addItems(_tubes() if f.kind == "tube" else _tees())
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
        if self._loading or _get(self.editor.data, f.path) == value:
            return
        super()._commit(f, value)

    def refresh(self, data: dict[str, Any]) -> None:
        super().refresh(data)
        self.info.setText(self._info())

    def _info(self) -> str:
        data, units = self.editor.data, self.editor.state.units
        try:
            mc = mh.build(data, units)
        except Exception as exc:  # the data are being edited
            text = str(exc).strip()
            return f"<span style='color:#d03040'>{escape(tr(text))}</span>" if text else ""
        lines = "<br>".join(f"{escape(tr(name))} = <b>{escape(value)}</b>"
                            for name, value in mh.geometry(mc, units))
        return f"<b>{escape(tr('Geometría que resulta'))}</b><br>{lines}" + "".join(
            f"<p style='color:#d08020'>{escape(tr(text))}</p>" for text in mh.warnings(mc, data))

    def _enable(self, data: dict[str, Any]) -> None:
        for path, on in enabled(data).items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)


def _tubes() -> list[str]:
    """Square and rectangular HSS of the catalogue (three sizes in the label)."""
    return [name for name in _tube_labels() if name.startswith("HSS") and name.count("X") == 2]


def _tees() -> list[str]:
    from openconex.core.shapes import aisc_shapes

    return list(aisc_shapes().labels("WT"))


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields apply to ``data``."""
    detail, joint = mh.detail_of(data), mh.joint_of(data)
    around = detail == "external_diaphragm"
    inside = detail == "internal_diaphragm"
    omf = (data.get("seismic") or {}).get("system") == "omf"
    out = {("gap",): not mh.on_face(data),
           ("seismic", "restraint"): omf, ("seismic", "V_gravity"): omf,
           PL + ("joint",): not inside,
           ("flange_weld_size",): data.get("flange_weld") == "fillet",
           BO + ("beam_lev",): detail != "wt",
           PL + ("weld_sides",): around or inside,
           **{PL + (key,): around for key in ("strip", "method", "angle")}}
    for position in mh.POSITIONS:
        out[PL + (f"{position}_width",)] = not inside
        out.update({PL + (f"{position}_{key}",): joint == "fillet" and not inside
                    for key in ("weld_to_beam", "weld_length", "transverse_weld")})
    return out


def pages_used(data: dict[str, Any]) -> list[str]:
    """Geometry pages that apply to the data, in ribbon order."""
    detail = mh.detail_of(data)
    return [BEAM, COLUMN, WEB, *([FLANGES] if mh.on_face(data) else []),
            *([PLATES] if mh.has_plates(data) or detail == "internal_diaphragm" else []),
            *([TEE] if detail == "wt" else []),
            *([BOLTS] if mh.has_flange_bolts(data) else []), SEISMIC]


class HSSMomentLoads(ThroughBoltLoads):
    """Cases and combinations of the connection being edited (LRFD or ASD)."""

    columns = tuple(CaseColumn(k, mh.CASE_LABELS[k], mh.key_kind(k)) for k in mh.CASE_KEYS)
    methods = mh.METHODS
    result_heads = tuple(mh.CASE_LABELS[k] for k in mh.CASE_KEYS)

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        return [(combos[c.name], [(c.values.get(col.key, 0.0), col.kind) for col in self.columns])
                for c in mh.combinations(data, self.units)]

    def hidden(self) -> set[str]:
        return set(mh.CASE_KEYS) - set(mh.used_keys(self.editor.data))


class MHLoadsPanel(TBLoadsPanel):
    """The Loads tab of a moment connection to an HSS column."""

    def __init__(self, editor: HSSMomentEditor) -> None:
        super(TBLoadsPanel, self).__init__(HSSMomentLoads(editor), intro=(
            "Casos de carga de servicio, en la cara de la columna. V, M y P: cortante, momento y "
            "fuerza axial de la viga. V2 y M2: los de la viga opuesta; con el mismo signo que M "
            "los momentos se equilibran (gravedad) y con signo contrario se suman en la columna "
            "(viento o sismo). Pc: carga axial de la columna, positiva en compresión. Mc: su "
            "momento en el plano de la viga. Vc: su cortante, positivo si alivia la zona de panel. "
            "Las combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos. Un número sin unidad "
            "se toma en las unidades del proyecto."))
        self.result_heads_hidden()

    def result_heads_hidden(self) -> None:
        hidden = self.source.hidden()
        for i, key in enumerate(mh.CASE_KEYS):
            self.combos.setColumnHidden(3 + i, key in hidden)


class HSSMomentEditor(ThroughBoltEditor):
    """The widgets of the moment connection to an HSS column selected in the project tree."""

    PAGES = PAGES
    FORM = MHForm
    LOADS = MHLoadsPanel

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def connection(self):
        return mh.build(self.data, self.state.units)

    def layout(self):
        return mh.layout(self.data, self.state.units)

    def combination_list(self) -> list:
        return mh.combinations(self.data, self.state.units)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.curve: Any = None
        """Moment-rotation curve of the last solution."""

    def modelled(self) -> bool:
        """Whether this detail has a CalculiX model."""
        from openfemconex.hc_mesh import has_fem

        return has_fem(self.connection())

    def run(self) -> list:
        self.curve = None
        res = mh.run(self.data, self.state.units)
        return [*res.combos, *res.seismic]

    def set_curve(self, curve) -> None:
        """Keep the curve, which also decides the class of the connection of an OMF."""
        self.curve = curve
        loads = [r for r in self.results if not mh.is_seismic(r.combo.name)]
        self.results = [*loads, *mh.seismic_results(self.data, self.state.units, curve)]
        self._fill_checks()
        self.results_changed.emit()

    def moment_results(self) -> mh.MomentResults:
        def pick(seismic: bool) -> list:
            return [r for r in self.results if mh.is_seismic(r.combo.name) is seismic]

        return mh.MomentResults(pick(False), self.curve, pick(True))

    def verdict(self):
        results = self.moment_results()
        return results.ok, mh.governing(results.all_checks())

    def _report_args(self) -> tuple:
        return (self.data, self.moment_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    picture: bool = True, fem_figures: dict | None = None) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return mh.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                              picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, picture: bool = True,
                    fem_figures: dict | None = None):
        return mh.report_docx(path, figure_dir, *self._report_args(), figures=self.help_dir(),
                              picture=picture, fem_figures=fem_figures)

    def summary(self) -> str:
        return mh.summary(self.data)


class HCFemWorker(FemWorker):
    """The CalculiX runs of a connection: the ticked combinations and, alongside them, the
    moment-rotation curve."""

    curve_done = Signal(object)
    curve_failed = Signal(str)

    def __init__(self, conn, combos: list, out, edition, *, layout, span: float,
                 all_combos: list, **kwargs) -> None:
        from openfemconex import hc_fem

        def solver(conn, combo, out, **options):
            return hc_fem.solve_combination(conn, layout, combo, out, **options)

        super().__init__(conn, combos, out, edition, solver=solver, extra_runs=1, **kwargs)
        self.layout, self.span, self.all_combos = layout, span, all_combos

    def extra_tasks(self) -> list:
        return [self._curve]

    def _curve(self) -> None:
        from openfemconex import hc_fem
        from openfemconex.runner import CcxCancelled

        title = tr("Curva momento-rotación")
        try:
            curve = hc_fem.moment_rotation(
                self.conn, self.layout, self.span, self.all_combos, self.out, ccx=self.ccx,
                threads=self.threads, cancel=self.cancel, fast=self.fast,
                settings=self.settings,
                started=lambda name, sta: self.started_combo.emit(name, str(sta)),
                progress=lambda text: self.stage.emit(f"{title}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curve_failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.curve_done.emit(curve)
