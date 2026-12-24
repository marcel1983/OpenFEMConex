# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the truss joints with a gusset plate: data forms, loads, checks and traces.

Built on the widgets of the other connections; the pages of data (chord, its joint to the
gusset, each member and the gusset), the load columns and the help sections of each field
(F1, help topic 20) are its own. The pages show the geometry that comes out of the data.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from functools import cache
from html import escape
from typing import Any

from openconex.core.materials import BOLTS, STEELS
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter, QDoubleSpinBox, QLabel, QWidget

from openfemconex import gusset_joint_project as gj
from openfemconex import truss_end_project as te
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui import truss_end_panel as ends
from openfemconex.gui.bracing_panel import ELECTRODES, HOLES, THREADS, ARField, ARForm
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

__all__ = ["NOTES", "PAGES", "GJFemWorker", "GJForm", "GussetJointEditor", "enabled", "pages_used"]


class GJField(ARField):
    def quantity_kind(self) -> Kind:
        return Kind.THICKNESS if self.key in ("thickness", "weld", "throat", "lap_thickness") \
            else Kind.LENGTH


F = GJField
H_UI, H_CONFIG, H_CHORD = "Cargas y reporte", "Configuraciones", "Cordón"
H_JOINT, H_MEMBER, H_GUSSET = "Unión de la cartela al cordón", "Barras", \
    "Tamaño y posición de la cartela"
H_FORCES, H_CURVES = "Cómo viaja la fuerza", "Curvas fuerza-desplazamiento"
"""Sections of help topic 20 (Spanish headings) that F1 opens for the fields."""
CONFIG, CHORD_JOINT, GUSSET = "Nudo y cordón", "Cartela al cordón", "Cartela"
MEMBER_PAGES = dict(gj.MEMBER_TITLES)
COLUMN_MEMBERS = dict(te.MEMBER_TITLES)
"""Pages of the members, by side; against a column they have other names."""
CH, GU = ("chord",), ("gusset",)
MEMBER_GRADES = (("", "Del perfil (A500 Gr. C en HSS, A572 Gr. 50 en ángulos)"),
                 *((g, g) for g in STEELS))
CHORD_GRADES = (("", "Del perfil (A500 Gr. C en HSS, A572 Gr. 50 en ángulos, A992 en T)"),
                *((g, g) for g in STEELS))


def _bolt_fields(b: tuple[str, ...], h: str, most: int) -> list[TBField]:
    return [
        F(b + ("bolt_diameter",), "Pernos: diámetro de los pernos", help=h),
        F(b + ("bolt_grade",), "Pernos: grado de los pernos", "bolt", help=h),
        F(b + ("bolt_threads",), "Pernos: rosca", "choice", THREADS, help=h),
        F(b + ("rows",), "Pernos: cantidad por línea", "int", maximum=most, help=h),
        F(b + ("lines",), "Pernos: líneas", "int", maximum=2, help=h),
        F(b + ("pitch",), "Pernos: paso", help=h),
        F(b + ("gage",), "Pernos: entre líneas", help=h),
        F(b + ("gage_heel",), "Ángulos: del talón a la primera línea", help=h,
          tip="Vacío: las líneas centradas en el ala"),
    ]


def _member_fields(side: str, column: bool = False) -> list[TBField]:
    b, h = (side,), H_MEMBER
    same = [F(b + ("same",), "Igual a la diagonal inferior, salvo el ángulo" if column else
              "Igual a la diagonal izquierda, salvo el ángulo", "bool", help=h)] \
        if side == "right" else []
    angle = [] if side == "middle" else [
        F(b + ("angle",), "Ángulo con el cordón", "degrees", help=H_CONFIG,
          tip="Entre los ejes, de 15° a 90°")]
    return [
        *same,
        F(b + ("kind",), "Tipo", "choice", tuple(gj.MEMBERS.items()), help=h),
        F(b + ("section",), "Perfil", "member", help=h,
          tip="HSS o PIPE, o un ángulo L del catálogo AISC (se conecta por su ala mayor)"),
        F(b + ("grade",), "Acero", "choice", MEMBER_GRADES, help=h),
        *angle,
        F(b + ("tip",), "Del nudo a la punta de la barra", help=H_GUSSET,
          tip="Sobre el eje de la barra. Vacío: lo más cerca que deja la holgura con el cordón y "
              "las otras barras"),
        F(b + ("offset",), "Excentricidad: del nudo al cruce de los ejes", help=H_FORCES,
          tip="A lo largo del cordón, positiva hacia el lado al que se inclina la barra"),
        F(b + ("weld",), "Soldadura: filete", help=h,
          tip="A la cartela o, en un HSS empernado, a su placa"),
        F(b + ("weld_heel",), "Ángulos: largo del filete en el talón", help=h),
        F(b + ("weld_toe",), "Ángulos: largo del filete en la punta del ala", help=h),
        F(b + ("weld_end",), "Ángulos: filete transversal en el extremo", "bool", help=h),
        F(b + ("weld_length",), "HSS: largo de cada filete", help=h),
        F(b + ("slot_gap",), "HSS: holgura de la ranura", help=h,
          tip="Ancho de la ranura menos el espesor de la cartela o de la placa"),
        F(b + ("lap_thickness",), "HSS empernado: espesor de la placa", help=h,
          tip="Va soldada en la ranura del tubo y empernada a un lado de la cartela"),
        F(b + ("lap_width",), "HSS empernado: ancho de la placa", help=h),
        F(b + ("lap_free",), "HSS empernado: del último perno al tubo", help=h),
        *_bolt_fields(b, h, 12),
        F(b + ("end",), "Pernos: del primero al extremo de la barra", help=h),
        F(b + ("length",), "Largo de la barra", help=h,
          tip="Entre nudos. Solo para revisar los conectores de un ángulo doble"),
        F(b + ("connector_spacing",), "Ángulo doble: separación de los conectores", help=h,
          tip="Vacío: no se verifica"),
    ]


PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", help=H_UI, tip="Por ejemplo: NC-1, nudo 4"),
        F(("curves",), "Curvas de la unión con CalculiX", "bool", help=H_CURVES,
          tip="Fuerza-desplazamiento de las barras, una tirada y la otra empujada: un modelo más, "
              "o dos si las barras son distintas. Solo con cordón 2L o T"),
    ],
    CONFIG: [
        F(("configuration",), "Tipo de nudo", "choice", tuple(gj.CONFIGURATIONS.items()),
          help=H_CONFIG),
        F(("lean",), "La diagonal se inclina hacia", "choice",
          (("right", "La derecha"), ("left", "La izquierda")), help=H_CONFIG,
          tip="Solo nudos N: al alejarse del cordón"),
        F(CH + ("kind",), "Tipo de cordón", "choice", tuple(gj.CHORDS.items()), help=H_CHORD),
        F(CH + ("section",), "Perfil del cordón", "chord", help=H_CHORD,
          tip="Un ángulo L, un perfil WT o un HSS rectangular del catálogo AISC"),
        F(CH + ("grade",), "Acero del cordón", "choice", CHORD_GRADES, help=H_CHORD),
        F(CH + ("short_leg",), "2L: alas menores contra la cartela", "bool", help=H_CHORD),
        F(CH + ("turned",), "HSS: lado mayor fuera del plano", "bool", help=H_CHORD,
          tip="Sin marcar, el lado mayor va en el plano de la armadura"),
        F(CH + ("end_distance",), "HSS: de la cartela al extremo abierto", help=H_CHORD,
          tip="Vacío: el cordón continúa a los dos lados"),
        F(("electrode",), "Electrodo", "choice", ELECTRODES, help=H_JOINT),
    ],
    CHORD_JOINT: [
        F(CH + ("joint",), "2L: unión a la cartela", "choice",
          (("weld", "Soldada con filetes"), ("bolts", "Empernada")), help=H_JOINT),
        F(CH + ("weld",), "Filete de la cartela al cordón", help=H_JOINT,
          tip="Por los dos lados de la cartela"),
        F(CH + ("toe_length",), "2L: largo del filete en las puntas", help=H_JOINT,
          tip="Vacío: todo el borde de la cartela"),
        F(CH + ("heel_length",), "2L: largo del filete en los talones", help=H_JOINT,
          tip="Vacío: sin soldadura en los talones"),
        F(CH + ("recess",), "2L: cartela hundida desde los talones", help=H_JOINT,
          tip="Negativa: la cartela sobresale"),
        F(CH + ("throat",), "T: garganta de la soldadura al alma", help=H_JOINT,
          tip="Vacío: penetración completa (CJP)"),
        F(CH + ("through",), "HSS: la cartela atraviesa el tubo", "bool", help=H_JOINT),
        *_bolt_fields(CH, H_JOINT, 20),
        F(CH + ("hole",), "Pernos: agujero", "choice", HOLES, help=H_JOINT),
    ],
    **{MEMBER_PAGES[side]: _member_fields(side) for side in gj.SIDES},
    GUSSET: [
        F(GU + ("thickness",), "Espesor", help=H_GUSSET),
        F(GU + ("grade",), "Acero", "steel", help=H_GUSSET),
        F(GU + ("left_edge",), "Borde en el cordón, a la izquierda del nudo", help=H_GUSSET,
          tip="Vacío: hasta debajo de las uniones de las barras"),
        F(GU + ("right_edge",), "Borde en el cordón, a la derecha del nudo", help=H_GUSSET,
          tip="Vacío: hasta debajo de las uniones de las barras"),
        F(GU + ("edge",), "Más allá de la unión, a lo largo de la barra", help=H_GUSSET),
        F(GU + ("side",), "Más allá de la unión, a cada lado", help=H_GUSSET),
        F(GU + ("clearance",), "Holgura de las barras que coloca el programa", help=H_GUSSET,
          tip="Al cordón y entre barras vecinas; al menos 10 mm"),
        F(GU + ("k",), "K de la cartela a compresión", "float", help=H_GUSSET,
          tip="Factor de longitud efectiva de la franja de Whitmore"),
        F(GU + ("work_point",), "Del borde de la cartela al nudo", help=H_FORCES,
          tip="Hacia dentro del cordón. Vacío: en su eje"),
    ],
}
_EDGES = {"left_edge": "Borde en la columna, bajo el nudo",
          "right_edge": "Borde en la columna, sobre el nudo"}
PAGES.update(
    **ends.PAGES,
    **{COLUMN_MEMBERS[side]: _member_fields(side, column=True) for side in gj.SIDES},
    **{ends.END_GUSSET: [replace(f, label=_EDGES.get(f.key, f.label), tip=(
        "Vacío: hasta donde cubre las barras y la unión" if f.key in _EDGES else f.tip))
        for f in PAGES[GUSSET] if f.key != "work_point"]})
NOTES = {
    CONFIG: "El cordón pasa continuo por el nudo. El nudo es el punto donde se cruzan los ejes.",
    CHORD_JOINT: "Los datos que no aplican al tipo de cordón quedan desactivados.",
    **dict.fromkeys(MEMBER_PAGES.values(),
                    "La punta de la barra se mide desde el nudo, sobre su eje. Los ángulos llevan "
                    "la punta del ala del lado del cordón."),
    GUSSET: "El contorno se cierra solo alrededor de las barras. Con los bordes vacíos el programa "
            "da el tamaño; escríbalos para fijarlo.",
    **ends.NOTES,
    **dict.fromkeys(COLUMN_MEMBERS.values(),
                    "La punta de la barra se mide desde el nudo, sobre su eje."),
}


@cache
def _labels(*families: str) -> tuple[str, ...]:
    db = aisc_shapes()
    return tuple(label for t in families for label in db.labels(t))


FAMILIES = {"angles": ("L",), "tee": ("WT", "MT", "ST"), "hss": ("HSS",)}
OFFERED = ("member", "chord", "section_right", "support", "column", "fastener")
"""Kinds of field whose list depends on other data."""
SPINS = {"degrees": (15.0, 90.0, 1, " °"), "slope": (-30.0, 30.0, 1, " °"),
         "percent": (0.0, 100.0, 0, " %"), "ratio": (1.0, 4.0, 2, "")}
"""Range, decimals and suffix of the numbers without a unit."""


def _offered(f: TBField, data: dict[str, Any]) -> tuple[str, ...]:
    if f.kind in ("chord", "section_right"):
        labels = _labels(*FAMILIES.get(gj.chord_kind(data), ("L",)))
        return labels if f.kind == "chord" else ("", *labels)
    if f.kind == "member":
        kind = str(_get(data, (f.path[0], "kind")))
        return _labels(*(("HSS", "PIPE") if kind.startswith("hss") else ("L",)))
    support = te.block(data, "seat")["support"]
    if f.kind == "fastener":
        return tuple(n for n in BOLTS if ("F1554" if support == "concrete" else "F3125") in n)
    return _labels(*(("HSS", "W") if f.kind == "support" and support == "column" else ("W",)))


class GJForm(ARForm):
    NOTES = NOTES
    HELP_TOPIC = "20"
    SECTIONS = {"Identificación": H_UI, CONFIG: H_CONFIG, CHORD_JOINT: H_JOINT, GUSSET: H_GUSSET,
                **dict.fromkeys((*MEMBER_PAGES.values(), *COLUMN_MEMBERS.values()), H_MEMBER),
                ends.SPLICE: ends.H_SPLICE, ends.END_GUSSET: H_GUSSET,
                **dict.fromkeys((ends.SEAT_CONFIG, ends.SEAT, ends.SUPPORT), ends.H_SEAT),
                **dict.fromkeys((ends.COLUMN, ends.COLUMN_LINK), ends.H_COLUMN)}

    def __init__(self, editor: GussetJointEditor, title: str, fields: list[TBField]) -> None:
        super().__init__(editor, title, fields)
        self.info = QLabel()
        """Geometry that comes out of the data, and warnings."""
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.RichText)
        self.info.setVisible(title != "Identificación")
        layout = self.layout()
        layout.insertWidget(layout.count() - 1, self.info)  # type: ignore[attr-defined]

    def _make(self, f: TBField) -> QWidget:
        if f.kind in SPINS:
            spin = QDoubleSpinBox()
            low, high, decimals, suffix = SPINS[f.kind]
            spin.setRange(low, high)
            spin.setDecimals(decimals)
            spin.setSuffix(suffix)
            spin.setKeyboardTracking(False)  # "4" on the way to "45" is not a value
            spin.valueChanged.connect(lambda v, f=f: self._commit(f, round(v, 2)))
            return spin
        if f.kind in OFFERED:
            box = QComboBox()
            box.setEditable(f.kind != "fastener")
            box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            box.textActivated.connect(lambda text, f=f: self._commit(f, text))
            if box.isEditable():
                box.lineEdit().editingFinished.connect(
                    lambda f=f, b=box: self._commit(f, b.currentText().strip()))
            return box
        return super()._make(f)

    def _offer(self, data: dict[str, Any]) -> None:
        """The section lists follow the kind of chord, of member and of support."""
        for f in self.fields:
            if f.kind not in OFFERED:
                continue
            labels = _offered(f, data)
            box = self.widgets[f.path]
            if box.property("labels") == labels[:2]:  # type: ignore[comparison-overlap]
                continue
            box.setProperty("labels", labels[:2])
            box.clear()  # type: ignore[attr-defined]
            box.addItems(list(labels))  # type: ignore[attr-defined]
            if f.kind == "fastener":
                continue
            completer = box.completer()  # type: ignore[attr-defined]
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)

    def _commit(self, f: TBField, value: Any) -> None:
        data, editor = self.editor.data, self.editor
        if self._loading or _get(ends.full(data), f.path) == value:
            return
        if f.path == ("chord", "kind"):
            editor.set_chord_kind(value)
        elif f.key == "kind":
            editor.set_member_kind(f.path[0], value)
        elif f.path in (("configuration",), ("lean",)):
            editor.set_configuration(f.key, value)
        elif f.key == "same" and not value:
            editor.release_right()
        elif f.path == ("seat", "support"):
            editor.set_support(value)
        elif f.path == ("seat", "side"):
            editor.set_seat_side(value)
        else:
            TBForm._commit(self, f, value)

    def refresh(self, data: dict[str, Any]) -> None:
        """A right member that repeats the left one shows its data."""
        if self.fields[0].key == "same" and _get(data, ("right", "same")):
            data = {**data, "right": {**gj.member_block(data, "right"), "same": True}}
        data = ends.full(data)
        self._loading = True
        self._offer(data)
        super().refresh(data)
        self.info.setText(self._info())

    def _info(self) -> str:
        data, units = self.editor.data, self.editor.state.units
        try:
            joint = gj.build(data, units)
        except Exception as exc:  # the data are being edited
            text = str(exc).strip()
            return f"<span style='color:#d03040'>{escape(tr(text))}</span>" if text else ""
        lines = "<br>".join(f"{escape(name)} = <b>{escape(value)}</b>"
                            for name, value in gj.geometry(joint, units))
        return f"<b>{escape(tr('Geometría que resulta'))}</b><br>{lines}" + "".join(
            f"<p style='color:#d08020'>{escape(text)}</p>" for text in gj.warnings(joint, data))

    def _enable(self, data: dict[str, Any]) -> None:
        for path, on in enabled(data).items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)


BOLT_KEYS = ("bolt_diameter", "bolt_grade", "bolt_threads", "rows", "lines", "pitch", "gage",
             "gage_heel", "hole", "end")


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields apply to ``data``."""
    kind, bolted = gj.chord_kind(data), gj.bolted_chord(data)
    c = data.get("chord") or {}
    angles = kind == "angles"
    out: dict[tuple[str, ...], bool] = {
        **ends.enabled(data), ("curves",): not te.is_end(data),
        GU + ("work_point",): te.role(data) != "column",
        ("lean",): te.role(data) == "joint" and gj.configuration(data) == "n",
        CH + ("short_leg",): angles, CH + ("joint",): angles, CH + ("recess",): angles,
        CH + ("toe_length",): angles and not bolted, CH + ("heel_length",): angles and not bolted,
        CH + ("weld",): kind == "hss" or (angles and not bolted), CH + ("throat",): kind == "tee",
        **{CH + (key,): kind == "hss" for key in ("turned", "end_distance", "through")},
        **{CH + (key,): bolted for key in BOLT_KEYS}}
    out[CH + ("gage",)] = bolted and _two_lines(c)
    out[CH + ("pitch",)] = bolted and _more(c, "rows")
    for side in gj.SIDES:
        b, on = gj.member_block(data, side), side in gj.sides(data)
        own = on and not (side == "right" and _get(data, ("right", "same")))
        m = str(b.get("kind") or "")
        hss, welded = m.startswith("hss"), m in gj.WELDED_ANGLES
        bolts = m in ("hss_bolted", "angle", "double_angle")
        rules = {"same": on, "angle": on, "weld": own and (hss or welded),
                 **dict.fromkeys(("weld_heel", "weld_toe", "weld_end"), own and welded),
                 **dict.fromkeys(("weld_length", "slot_gap"), own and hss),
                 **dict.fromkeys(("lap_thickness", "lap_width", "lap_free"),
                                 own and m == "hss_bolted"),
                 **dict.fromkeys(BOLT_KEYS, own and bolts),
                 "gage_heel": own and bolts and not hss, "gage": own and bolts and _two_lines(b),
                 "pitch": own and bolts and _more(b, "rows"),
                 **dict.fromkeys(("length", "connector_spacing"),
                                 own and m.startswith("double"))}
        out.update({f.path: rules.get(f.key, own) for f in _member_fields(side)})
    return out


def _more(block: Any, key: str) -> bool:
    try:
        return int(block.get(key) or 1) > 1
    except ValueError:
        return True


def _two_lines(block: Any) -> bool:
    return _more(block, "lines")


def pages_used(data: dict[str, Any]) -> list[str]:
    """Geometry pages that apply to the data, in ribbon order."""
    role, used = te.role(data), gj.sides(data)
    if role == "column":
        return [*ends.pages_of(role), *(COLUMN_MEMBERS[s] for s in used), ends.END_GUSSET]
    members = [*(MEMBER_PAGES[s] for s in used), GUSSET]
    if role == "seat":
        return [*ends.pages_of(role), CHORD_JOINT, *members]
    splice = [ends.SPLICE] if te.can_splice(data) else []
    return [CONFIG, CHORD_JOINT, *splice, *members]


class GussetJointLoads(ThroughBoltLoads):
    """Cases and combinations of the joint being edited (LRFD or ASD)."""

    columns = tuple(CaseColumn(k, gj.CASE_LABELS[k], gj.key_kind(k)) for k in gj.CASE_KEYS)
    methods = gj.METHODS
    result_heads = tuple(gj.CASE_LABELS[k] for k in gj.CASE_KEYS)

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        return [(combos[c.name], [(c.values.get(col.key, 0.0), col.kind) for col in self.columns])
                for c in gj.combinations(data, self.units)]

    def hidden(self) -> set[str]:
        return set(gj.CASE_KEYS) - set(gj.used_keys(self.editor.data))


INTRO_END = ("Las combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos. Un número sin unidad "
             "se toma en las unidades del proyecto.")
INTROS = {
    "joint": "Casos de carga de servicio, del análisis de la armadura. P: fuerza de cada barra "
             "(tracción positiva, compresión negativa). Del cordón, a la izquierda del nudo: N0 "
             "(tracción positiva), M0 (positivo si comprime el lado de la cartela) y V0 (positivo "
             "hacia la cartela); el lado derecho sale del equilibrio. Sin V0, la fuerza "
             "perpendicular se reparte por mitades. Carga aplicada en el nudo: F0 perpendicular "
             "al cordón, positiva hacia la cartela, y H0 a lo largo de él, positiva a la derecha.",
    "seat": "Casos de carga de servicio, del análisis de la armadura. P: fuerza de cada barra "
            "(tracción positiva, compresión negativa). Del cordón, al lado del vano: N0 (tracción "
            "positiva) y V0 (positivo hacia la cartela). La reacción y la fuerza horizontal del "
            "asiento salen del equilibrio.",
    "column": "Casos de carga de servicio, del análisis de la armadura. P: fuerza del cordón y de "
              "cada diagonal (tracción positiva, compresión negativa). Las fuerzas en la columna "
              "salen del equilibrio."}
"""Text over the load cases, by role of the joint."""


class GJLoadsPanel(TBLoadsPanel):
    """The Loads tab of a truss joint with a gusset."""

    def __init__(self, editor: GussetJointEditor) -> None:
        super(TBLoadsPanel, self).__init__(GussetJointLoads(editor), intro=INTROS["joint"])
        self.result_heads_hidden()

    def result_heads_hidden(self) -> None:
        """Columns of the members present, with the names they have in this joint."""
        hidden, data = self.source.hidden(), self.source.editor.data
        self.intro.setText(tr(INTROS[te.role(data)]) + " " + tr(INTRO_END))
        for i, key in enumerate(gj.CASE_KEYS):
            self.combos.setColumnHidden(3 + i, key in hidden)
            for table, column in ((self.cases, 2 + i), (self.combos, 3 + i)):
                table.horizontalHeaderItem(column).setText(tr(gj.case_label(data, key)))


class GussetJointEditor(ThroughBoltEditor):
    """The widgets of the truss joint with a gusset selected in the project tree."""

    PAGES = PAGES
    FORM = GJForm
    LOADS = GJLoadsPanel

    def __init__(self, state) -> None:
        super().__init__(state)
        self.detailing: list = []
        self.curves: list = []
        """Curves (``ar_curves.ARCurve``) of the last solution."""

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    # ------------------------------------------------------------------ changes of kind
    def set_chord_kind(self, kind: str) -> None:
        """Another kind of chord takes its usual shape, so the data stay valid."""
        block = {**gj.CHORD, **(self.data.get("chord") or {})}
        block.update(kind=kind, section=gj.CHORD_SECTIONS[kind], grade="")
        if te.role(self.data) == "seat" and kind == "hss":  # bolts only fit beside the tube
            self.data["seat"] = {**te.block(self.data, "seat"), **te.TUBE_SEAT}
        self.update(("chord",), block)

    def set_support(self, kind: str) -> None:
        """Another support takes its usual shape and bolts, so the data stay valid."""
        seat = {**te.block(self.data, "seat"), **te.support_data(kind)}
        if gj.chord_kind(self.data) == "hss":
            seat.update(te.TUBE_SEAT)
        self.update(("seat",), seat)

    def set_seat_side(self, side: str) -> None:
        """A seat on the side of the gusset always has a plate."""
        seat = {**te.block(self.data, "seat"), "side": side}
        self.update(("seat",), {**seat, "plate": True} if side == "gusset" else seat)

    def set_member_kind(self, side: str, kind: str) -> None:
        """A section of the other family is replaced by the usual one."""
        block = {**gj.MEMBER, **(self.data.get(side) or {})}
        family = "hss" if kind.startswith("hss") else "angle"
        old = "hss" if str(block.get("kind")).startswith("hss") else "angle"
        block["kind"] = kind
        if family != old:
            block.update(section=gj.MEMBER_SECTIONS[family], grade="")
        self.update((side,), block)

    def release_right(self) -> None:
        """The right member starts from the data it was repeating."""
        if _get(self.data, ("right", "same")):
            self.update(("right",), {
                **copy.deepcopy(dict(gj.member_block(self.data, "right"))), "same": False})

    def set_configuration(self, key: str, value: str) -> None:
        """Without a left member there is nothing for the right one to repeat."""
        if "left" not in gj.sides({**self.data, key: value}):
            self.release_right()
        self.update((key,), value)

    # ------------------------------------------------------------------ calculation
    def connection(self):
        return gj.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return gj.combinations(self.data, self.state.units)

    def curve_runs(self) -> list[str]:
        """Runs of the curves that "Resolver" adds."""
        return gj.curve_runs(self.data, self.connection())

    def add_curves(self, curves: list) -> None:
        new = {c.key for c in curves}
        self.curves = sorted([c for c in self.curves if c.key not in new] + curves,
                             key=lambda c: (gj.SIDES.index(c.key.split(".")[0]),
                                            c.key.endswith("compression")))
        self.results_changed.emit()

    def run(self) -> list:
        self.curves = []
        res = gj.run(self.data, self.state.units)
        self.detailing = res.detailing
        return [gj.ComboResult(gj.Combination(DETAIL_COMBO), res.detailing), *res.combos]

    def joint_results(self) -> gj.JointResults:
        return gj.JointResults([r for r in self.results if r.combo.name != DETAIL_COMBO],
                               self.detailing, list(self.curves))

    def status(self) -> tuple[str, str]:
        text, color = super().status()
        if not self.results or self.stale or self.error or color not in ("#2e9e4f", "#d03040"):
            return text, color
        results = self.joint_results()
        worst = gj.governing(results.all_checks())
        if worst is not None:
            text = tr("Cumple" if results.ok else "No cumple") + ". " + tr(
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
        return gj.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                              picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return gj.report_docx(path, figure_dir, *self._report_args(), figures=self.help_dir(),
                              picture=picture, fem_figures=fem_figures)

    def summary(self) -> str:
        return gj.summary(self.data)


class GJFemWorker(FemWorker):
    """The CalculiX runs of a truss joint with a gusset: the ticked combinations and the curves
    alongside them."""

    curves_done = Signal(str, list)
    """Key of a run and its curves."""
    curves_failed = Signal(str, str)

    def __init__(self, joint, combos: list, out, edition, *, curves: list[str] | tuple = (),
                 **kwargs) -> None:
        from openfemconex import gj_fem

        super().__init__(joint, combos, out, edition, solver=gj_fem.solve_combination,
                         extra_runs=len(curves), **kwargs)
        self.curves = list(curves)
        """Keys of the runs to solve (``gj_curves.runs``)."""

    def extra_tasks(self) -> list:
        return [lambda k=key: self._curves(k) for key in self.curves]

    def _curves(self, key: str) -> None:
        from openfemconex import gj_curves
        from openfemconex.runner import CcxCancelled

        title = tr(gj_curves.run_title(key))
        try:
            curves = gj_curves.solve_run(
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
