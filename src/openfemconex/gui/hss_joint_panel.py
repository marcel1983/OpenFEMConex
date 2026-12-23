# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the HSS truss joints: data forms, loads, checks and traces.

Built on the widgets of the other connections; the pages of data (chord, each branch, noding
of a K), the load columns and the help sections of each field (F1, help topic 19) are its
own. The pages show the geometry that comes out of the data.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from html import escape
from typing import Any

from openconex.units import Kind
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter, QDoubleSpinBox, QLabel, QWidget

from openfemconex import hss_joint_project as hj
from openfemconex.gui.bracing_panel import ELECTRODES
from openfemconex.gui.hss_splice_panel import GRADES, _tube_labels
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

__all__ = ["NOTES", "PAGES", "HJFemWorker", "HJForm", "HSSJointEditor", "enabled", "pages_used"]


@dataclass(frozen=True)
class HJField(TBField):
    def quantity_kind(self) -> Kind:
        return Kind.THICKNESS if self.key in ("size", "throat") else Kind.LENGTH


F = HJField
H_UI, H_CONFIG, H_TUBES = "Cargas y reporte", "Configuraciones", "Tubos y materiales"
H_CURVES = "Curvas del nudo"
H_GEOMETRY, H_WELD, H_LIMITS = "Separación, traslape y excentricidad", "Soldadura", \
    "Límites de aplicación"
"""Sections of help topic 19 (Spanish headings) that F1 opens for the fields."""
CH, ND = ("chord",), ("noding",)
CHORD, NODING = "Nudo y cordón", "Separación o traslape"
BRANCH_PAGES = {"branch_1": "Diagonal 1", "branch_2": "Diagonal 2"}
TURNED_TIP = "Solo rectangulares. Sin marcar, el lado mayor va en el plano de la armadura"


def _branch_fields(block: str) -> list[TBField]:
    b = (block,)
    same = [F(b + ("same",), "Igual a la diagonal 1, salvo el ángulo", "bool", help=H_TUBES)] \
        if block == "branch_2" else []
    return [
        *same,
        F(b + ("section",), "Tubo", "tube", help=H_TUBES, tip="HSS o PIPE del catálogo AISC"),
        F(b + ("grade",), "Acero", "choice", GRADES, help=H_TUBES),
        F(b + ("turned",), "Lado mayor fuera del plano", "bool", help=H_TUBES, tip=TURNED_TIP),
        F(b + ("angle",), "Ángulo θ con el cordón", "degrees", help=H_CONFIG,
          tip="Entre los ejes, de 15° a 90°. Por debajo de 30° la soldadura del talón es difícil"),
        F(b + ("weld",), "Soldadura", "choice", tuple(hj.WELDS.items()), help=H_WELD),
        F(b + ("size",), "Tamaño del filete", help=H_WELD,
          tip="La garganta se toma como 0.707 del tamaño: vale para caras a 90°"),
        F(b + ("throat",), "Garganta efectiva", help=H_WELD,
          tip="Vacío: la del filete. Con las caras a otro ángulo o con bisel, dé la real"),
    ]


PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", help=H_UI, tip="Por ejemplo: NA-1, nudo 4"),
        F(("curves",), "Curvas del nudo con CalculiX", "bool", help=H_CURVES,
          tip="Todos los nudos menos los traslapados: fuerza-indentación y, si la norma "
              "da resistencia a momento, "
              "momento-giro en el plano y fuera de él. Un modelo más por cada curva"),
    ],
    CHORD: [
        F(("configuration",), "Tipo de nudo", "choice", tuple(hj.CONFIGURATIONS.items()),
          help=H_CONFIG),
        F(CH + ("section",), "Cordón", "tube", help=H_TUBES, tip="HSS o PIPE del catálogo AISC"),
        F(CH + ("grade",), "Acero del cordón", "choice", GRADES, help=H_TUBES),
        F(CH + ("turned",), "Lado mayor fuera del plano", "bool", help=H_TUBES, tip=TURNED_TIP),
        F(CH + ("end_distance",), "De las diagonales al extremo libre", help=H_LIMITS,
          tip="Vacío: el cordón continúa a los dos lados"),
        F(("lean",), "La diagonal 1 se inclina hacia", "choice",
          (("right", "La derecha"), ("left", "La izquierda")), help=H_CONFIG,
          tip="Solo T, Y y X: al alejarse del cordón"),
        F(("electrode",), "Electrodo", "choice", ELECTRODES, help=H_WELD),
    ],
    **{page: _branch_fields(block) for block, page in BRANCH_PAGES.items()},
    NODING: [
        F(ND + ("by",), "Posición de las diagonales", "choice",
          (("size", "Por la separación o el traslape"), ("eccentricity", "Por la excentricidad")),
          help=H_GEOMETRY, tip="El programa calcula el dato que no se da"),
        F(ND + ("gap",), "Separación g", help=H_GEOMETRY,
          tip="Entre las puntas de las diagonales, sobre la cara del cordón"),
        F(ND + ("overlap",), "Traslape O_v", "percent", help=H_GEOMETRY,
          tip="Parte de la huella de la diagonal de encima que cae sobre la otra"),
        F(ND + ("overlapping",), "Diagonal que va encima", "choice",
          (("1", "Diagonal 1"), ("2", "Diagonal 2")), help=H_GEOMETRY,
          tip="La que se suelda sobre la otra: la más angosta y de pared más delgada"),
        F(ND + ("eccentricity",), "Excentricidad e", help=H_GEOMETRY,
          tip="Del eje del cordón al cruce de los ejes de las diagonales; positiva si se cruzan "
              "más lejos de ellas"),
        F(ND + ("included",), "El momento por e ya está en M0", "bool", help=H_GEOMETRY,
          tip="Márquelo si el modelo de la armadura tiene la excentricidad"),
    ],
}
NOTES = {
    CHORD: "El cordón pasa continuo por el nudo. Un cordón redondo solo recibe diagonales "
           "redondas.",
    "Diagonal 1": "En un nudo K es la de la izquierda; en un nudo X, la de arriba.",
    "Diagonal 2": "En un nudo K es la de la derecha; en un nudo X, la de abajo.",
    NODING: "Solo para nudos K y N.",
}


class HJForm(TBForm):
    TOGGLES: dict = {}
    NOTES = NOTES
    HELP_TOPIC = "19"
    SECTIONS = {"Identificación": H_UI, CHORD: H_CONFIG, NODING: H_GEOMETRY,
                **dict.fromkeys(BRANCH_PAGES.values(), H_TUBES)}

    def __init__(self, editor: HSSJointEditor, title: str, fields: list[TBField]) -> None:
        super().__init__(editor, title, fields)
        self.info = QLabel()
        """Geometry that comes out of the data, and warnings."""
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.RichText)
        self.info.setVisible(title != "Identificación")
        layout = self.layout()
        layout.insertWidget(layout.count() - 1, self.info)  # type: ignore[attr-defined]

    def _make(self, f: TBField) -> QWidget:
        if f.kind in ("degrees", "percent"):
            spin = QDoubleSpinBox()
            spin.setRange(*((15.0, 90.0) if f.kind == "degrees" else (1.0, 100.0)))
            spin.setDecimals(1)
            spin.setSuffix(" °" if f.kind == "degrees" else " %")
            spin.setKeyboardTracking(False)  # "4" on the way to "45" is not a value
            spin.valueChanged.connect(lambda v, f=f: self._commit(f, round(v, 2)))
            return spin
        if f.kind == "tube":
            box = QComboBox()
            box.setEditable(True)
            box.addItems(_tube_labels())
            box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            completer = box.completer()
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            box.textActivated.connect(lambda text, f=f: self._commit(f, text))
            box.lineEdit().editingFinished.connect(
                lambda f=f, b=box: self._commit(f, b.currentText().strip()))
            return box
        return super()._make(f)

    def _commit(self, f: TBField, value: Any) -> None:
        data = self.editor.data
        if self._loading or _get(data, f.path) == value:
            return
        if f.key == "same" and not value:
            # the second branch starts from the data it was repeating
            if _get(data, f.path):
                self.editor.update(("branch_2",), {
                    **copy.deepcopy(dict(hj.branch_block(data, "branch_2"))), "same": False})
            return
        super()._commit(f, value)

    def refresh(self, data: dict[str, Any]) -> None:
        """A second branch that repeats the first one shows its data."""
        if self.fields[0].key == "same" and _get(data, self.fields[0].path):
            data = {**data, "branch_2": {**hj.branch_block(data, "branch_2"), "same": True}}
        super().refresh(data)
        self.info.setText(self._info())

    def _info(self) -> str:
        data = self.editor.data
        units = self.editor.state.units
        try:
            joint = hj.build(data, units)
        except Exception as exc:  # the data are being edited
            text = str(exc).strip()
            return f"<span style='color:#d03040'>{escape(tr(text))}</span>" if text else ""
        lines = "<br>".join(f"{escape(tr(name))} = <b>{escape(value)}</b>"
                            for name, value in hj.geometry(joint, units))
        return f"<b>{escape(tr('Geometría que resulta'))}</b><br>{lines}" + "".join(
            f"<p style='color:#d08020'>{escape(text)}</p>" for text in hj.warnings(joint, data))

    def _enable(self, data: dict[str, Any]) -> None:
        for path, on in enabled(data).items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)


def _rectangular(block: Any) -> bool:
    return not hj.is_round(block or {})


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields apply to ``data``."""
    k, used = hj.is_k(data), hj.branches(data)
    lap = hj.configuration(data) == "k_overlap"
    by_e = _get(data, ND + ("by",)) == "eccentricity"
    out = {("curves",): hj.has_fem(data), ("lean",): not k,
           CH + ("turned",): _rectangular(data.get("chord")),
           ND + ("by",): k, ND + ("included",): k, ND + ("eccentricity",): k and by_e,
           ND + ("gap",): k and not lap and not by_e, ND + ("overlap",): lap and not by_e,
           ND + ("overlapping",): lap}
    for block in hj.BRANCHES:
        b, on = hj.branch_block(data, block), block in used
        own = on and not (block == "branch_2" and _get(data, (block, "same")))
        weld = own and b.get("weld") != "cjp"
        out.update({(block, "same"): on, (block, "angle"): on,
                    **{(block, key): own for key in ("section", "grade", "weld")},
                    (block, "turned"): own and _rectangular(b),
                    (block, "size"): weld and not str(b.get("throat") or "").strip(),
                    (block, "throat"): weld})
    return out


def pages_used(data: dict[str, Any]) -> list[str]:
    """Geometry pages that apply to the data, in ribbon order."""
    return [CHORD, *(BRANCH_PAGES[b] for b in hj.branches(data)),
            *([NODING] if hj.is_k(data) else [])]


class HSSJointLoads(ThroughBoltLoads):
    """Cases and combinations of the joint being edited (LRFD or ASD)."""

    columns = tuple(CaseColumn(k, hj.CASE_LABELS[k], hj.key_kind(k)) for k in hj.CASE_KEYS)
    methods = hj.METHODS
    result_heads = tuple(hj.CASE_LABELS[k] for k in hj.CASE_KEYS)

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        return [(combos[c.name], [(c.values.get(col.key, 0.0), col.kind) for col in self.columns])
                for c in hj.combinations(data, self.units)]

    def hidden(self) -> set[str]:
        return set(hj.CASE_KEYS) - set(hj.used_keys(self.editor.data))


class HJLoadsPanel(TBLoadsPanel):
    """The Loads tab of an HSS truss joint."""

    def __init__(self, editor: HSSJointEditor) -> None:
        super(TBLoadsPanel, self).__init__(HSSJointLoads(editor), intro=(
            "Casos de carga de servicio, del análisis de la armadura. N1 y N2: fuerza de cada "
            "diagonal (tracción positiva, compresión negativa). M en el plano, positivo en "
            "sentido antihorario sobre el nudo, y M fuera del plano, en la cara del cordón: solo "
            "en nudos T, Y y X. Del cordón, a la izquierda del nudo: N0 (tracción positiva), M0 "
            "(positivo si comprime la cara de la diagonal 1) y V0 (positivo hacia esa cara); el "
            "lado derecho sale del equilibrio. Sin V0, la fuerza perpendicular se reparte por "
            "mitades. F0: correa o colgante en la cara sin diagonales, positiva si tira de ella. "
            "Las combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos. Un número sin unidad "
            "se toma en las unidades del proyecto."))
        self.result_heads_hidden()

    def result_heads_hidden(self) -> None:
        hidden = self.source.hidden()
        for i, key in enumerate(hj.CASE_KEYS):
            self.combos.setColumnHidden(3 + i, key in hidden)


class HSSJointEditor(ThroughBoltEditor):
    """The widgets of the HSS truss joint selected in the project tree."""

    PAGES = PAGES
    FORM = HJForm
    LOADS = HJLoadsPanel

    def __init__(self, state) -> None:
        super().__init__(state)
        self.curves: list = []
        """Curves (``hj_curves.HJCurve``) of the last solution."""

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def connection(self):
        return hj.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return hj.combinations(self.data, self.state.units)

    def run(self) -> list:
        self.curves = []
        return hj.run(self.data, self.state.units).combos

    def curve_runs(self) -> list[str]:
        """Curves that "Resolver" adds."""
        return hj.curve_runs(self.data, self.state.units)

    def add_curves(self, curves: list) -> None:
        from openfemconex.hj_curves import TITLES

        new = {c.key for c in curves}
        self.curves = sorted([c for c in self.curves if c.key not in new] + curves,
                             key=lambda c: list(TITLES).index(c.key))
        self.results_changed.emit()

    def joint_results(self) -> hj.JointResults:
        return hj.JointResults(self.results, list(self.curves))

    def status(self) -> tuple[str, str]:
        text, color = super().status()
        if not self.results or self.stale or self.error or color not in ("#2e9e4f", "#d03040"):
            return text, color
        worst = hj.governing(self.joint_results().all_checks())
        if worst is not None:
            text = tr("Cumple" if self.joint_results().ok else "No cumple") + ". " + tr(
                "Gobierna: {check}, ratio {ratio} ({combo})", check=check_title(worst),
                ratio=f"{worst.ratio:.2f}", combo=combo_text(worst.combo))
        return text, color

    def _report_args(self) -> tuple:
        return (self.data, self.joint_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return hj.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                              picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return hj.report_docx(path, figure_dir, *self._report_args(), figures=self.help_dir(),
                              picture=picture, fem_figures=fem_figures)

    def summary(self) -> str:
        return hj.summary(self.data)


class HJFemWorker(FemWorker):
    """The CalculiX runs of an HSS truss joint: the ticked combinations and the curves
    alongside them."""

    curves_done = Signal(str, list)
    """Key of a run and its curves."""
    curves_failed = Signal(str, str)

    def __init__(self, joint, combos: list, out, edition, *, curves: list[str] | tuple = (),
                 **kwargs) -> None:
        from openfemconex import hj_fem

        super().__init__(joint, combos, out, edition, solver=hj_fem.solve_combination,
                         extra_runs=len(curves), **kwargs)
        self.curves = list(curves)
        """Keys of the runs to solve (``hj_curves.run_keys``)."""

    def extra_tasks(self) -> list:
        return [lambda k=key: self._curves(k) for key in self.curves]

    def _curves(self, key: str) -> None:
        from openfemconex import hj_curves
        from openfemconex.runner import CcxCancelled

        title = tr(hj_curves.curve_title(key))
        try:
            curves = hj_curves.solve_run(
                self.conn, key, self.out, ccx=self.ccx, threads=self.threads,
                cancel=self.cancel, fast=self.fast, settings=self.settings,
                started=lambda name, sta: self.started_combo.emit(tr(name), str(sta)),
                progress=lambda text: self.stage.emit(f"{title}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curves_failed.emit(key, f"{type(exc).__name__}: {exc}")
            return
        self.curves_done.emit(key, curves)
