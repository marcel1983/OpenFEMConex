# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of a single-plate shear connection: data forms, loads, checks and traces.

Built on the widgets of the through-bolt connection (same forms, loads editor,
checks table and trace), like the end plate; the pages of data, the load columns,
the calculation and the help sections of each field (F1) are its own.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from openconex.core.materials import ELECTRODES
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter, QSpinBox, QWidget

from openfemconex import shear_tab_project as stp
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
from openfemconex.i18n import tr
from openfemconex.report import check_title, combo_text
from openfemconex.shear_tab_fem import CURVE

__all__ = ["PAGES", "STField", "ShearTabEditor"]

THICKNESS = {"thickness", "weld", "seat_plate_thickness", "seat_plate_weld"}


@dataclass(frozen=True)
class STField(TBField):
    help: str = ""
    """Section of help topic 08 (its Spanish heading) that F1 opens for this field."""
    maximum: int = 12
    """``int`` fields: largest value."""

    def quantity_kind(self) -> Kind:
        return Kind.THICKNESS if self.key in THICKNESS else Kind.LENGTH


PL = ("plate",)
AN = ("angles",)
SE = ("seat",)
SF = ("stiffener",)
SA = ("stiffener_angles",)
TA = ("top_angle",)
BP = ("bent_plate",)
H_SEAT, H_STIFF = "Asiento no rigidizado", "Asiento rigidizado"
H_BOLTED_STIFF = "Asiento rigidizado apernado"
H_BENT = "Placa doblada esviada"
H_TUBE = "Placas y ángulos en columnas HSS"
BO = ("bolts",)
BE = ("beam_end",)
CO = ("beam_end", "cope")
RO = ("rotation",)
F = STField
H_SHAPES, H_PLATE, H_BOLTS = "Configuración y perfiles", "Placa", "Pernos"
H_END, H_ROT = "Extremo de la viga", "Giro"
PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", tip="Por ejemplo: CS-1, eje B-3",
          help="Reporte"),
    ],
    "Configuración y perfiles": [
        F(("configuration",), "Configuración", "choice",
          tuple(stp.CONFIGURATIONS.items()), help="Configuraciones",
          tip="Convencional: una línea de pernos cerca del apoyo (a ≤ 3½ in). Extendida: "
              "una o dos líneas lejos del apoyo, típica al alma de una columna. Placa "
              "pasante y un ángulo: solo en una columna HSS"),
        F(("beam",), "Viga", "beam", tip="Perfiles W, M, S y HP del catálogo AISC",
          help=H_SHAPES),
        F(("beam_grade",), "Acero de la viga", "steel", help=H_SHAPES),
        F(("support_kind",), "Tipo de apoyo", "choice", tuple(stp.SUPPORTS.items()),
          help="Apoyos", tip="Define qué espesor del apoyo recibe la soldadura"),
        F(("support",), "Apoyo (columna o viga principal)", "support", help=H_SHAPES,
          tip="Perfil I; en la cara de una columna HSS, una HSS rectangular o cuadrada"),
        F(("hss_face",), "Cara de la columna HSS", "choice", tuple(stp.HSS_FACES.items()),
          help=H_TUBE, tip="La cara que recibe la conexión: la de ancho B o la de ancho H "
          "del perfil del catálogo"),
        F(("support_grade",), "Acero del apoyo", "steel", help=H_SHAPES),
        F(("rigid_support",), "Apoyo rígido en el modelo CalculiX", "bool",
          help="Apoyo real en el modelo", tip="Sin marcar (recomendado): el modelo incluye "
          "un tramo de la columna o de la viga principal, que se deforma como en los "
          "ensayos. Marcado: apoyo indeformable, que exagera la palanca y el momento"),
    ],
    "Placa": [
        F(PL + ("thickness",), "Espesor tp", help="Regla de la tabla 10-9",
          tip="La placa o el alma de la viga deben cumplir el espesor máximo de la tabla "
              "10-9 (convencional) o t_max (extendida)"),
        F(PL + ("length",), "Largo de la placa", help=H_PLATE),
        F(PL + ("width",), "Ancho de la placa bp", help="Placa de extremo a corte",
          tip="Solo placa de extremo: l_eh = (bp − g)/2 a cada borde lateral"),
        F(PL + ("grade",), "Acero", "steel", help=H_PLATE),
        F(PL + ("a",), "a (cara del apoyo a la primera línea de pernos)", help=H_PLATE,
          tip="Convencional: a ≤ 3½ in"),
        F(PL + ("lev",), "lev (perno extremo al borde superior e inferior)", help=H_PLATE),
        F(PL + ("leh",), "leh (última línea de pernos al extremo de la placa)", help=H_PLATE,
          tip="Convencional: al menos 2d"),
        F(PL + ("lines",), "Líneas de pernos", "choice", ((1, "Una"), (2, "Dos")),
          help=H_PLATE, tip="Solo placa extendida"),
        F(PL + ("gage",), "Gramil entre líneas", help=H_PLATE,
          tip="Placa extendida con dos líneas; placa de extremo: 3½ a 5½ in"),
        F(PL + ("weld",), "Filete a ambos lados de la placa", help=H_PLATE,
          tip="Al menos 5tp/8 para que la placa fluya antes que la soldadura"),
        F(("electrode",), "Electrodo", "choice", tuple((k, k) for k in ELECTRODES),
          help=H_PLATE),
    ],
    "Ángulos": [
        F(AN + ("size",), "Ángulo", "angle", help="Ángulo doble",
          tip="Perfil L del catálogo AISC; si son dos, son iguales"),
        F(AN + ("grade",), "Acero", "steel", help="Ángulo doble"),
        F(AN + ("osl",), "Ala en el apoyo", "choice",
          (("short", "Ala corta"), ("long", "Ala larga")), help="Ángulo doble",
          tip="La otra ala va empernada al alma de la viga"),
        F(AN + ("length",), "Largo l de los ángulos", help="Ángulo doble",
          tip="Al menos T/2 de la viga"),
        F(AN + ("lev",), "lev (perno extremo al borde superior e inferior)",
          help="Ángulo doble"),
        F(AN + ("leh_beam",), "leh en el ala de la viga (perno al borde del ala)",
          help="Ángulo doble"),
        F(AN + ("leh_support",), "leh en el ala del apoyo (perno al borde del ala)",
          help="Ángulo doble", tip="Solo con el ala apernada al apoyo"),
        F(AN + ("corner",), "Soldadura a la columna HSS", "choice",
          tuple(stp.CORNER_WELDS.items()), help=H_TUBE,
          tip="Filete si los ángulos caben en la cara plana; ranura acampanada si las alas "
              "llegan a las esquinas de un tubo angosto"),
        F(AN + ("weld",), "Filete a la columna HSS", help=H_TUBE,
          tip="En la punta de cada ángulo; con un solo ángulo, también en su borde "
              "inferior"),
    ],
    "Asiento": [
        F(SE + ("size",), "Ángulo de asiento", "angle", help=H_SEAT,
          tip="Perfil L del catálogo AISC; la viga apoya en su ala horizontal"),
        F(SE + ("grade",), "Acero", "steel", help=H_SEAT),
        F(SE + ("osl",), "Ala horizontal (de apoyo de la viga)", "choice",
          (("short", "Ala corta"), ("long", "Ala larga")), help=H_SEAT,
          tip="La otra ala va contra el apoyo"),
        F(SE + ("length",), "Largo del ángulo", help=H_SEAT,
          tip="A lo ancho del ala inferior de la viga"),
        F(SE + ("gage",), "Gramil de los pernos del ala vertical", help=H_SEAT,
          tip="Dos pernos por fila, centrados en el ángulo"),
        F(SE + ("weld",), "Filete al apoyo (vacío: apernado)", help=H_SEAT,
          tip="Soldado en cada extremo del ala vertical en vez de pernos"),
    ],
    "Asiento rigidizado": [
        F(SF + ("width",), "Ancho W del rigidizador", help=H_STIFF,
          tip="Desde la cara del apoyo; da el largo de apoyo de la viga"),
        F(SF + ("length",), "Largo l del rigidizador", help=H_STIFF,
          tip="Vertical; da el largo de la soldadura al apoyo"),
        F(SF + ("thickness",), "Espesor del rigidizador", help=H_STIFF),
        F(SF + ("grade",), "Acero", "steel", help=H_STIFF),
        F(SF + ("weld",), "Filete del rigidizador al apoyo", help=H_STIFF,
          tip="A ambos lados del rigidizador"),
        F(SF + ("two_sided",), "Asientos a ambos lados del alma del apoyo", "bool",
          help=H_STIFF, tip="Exige más espesor del alma (Manual ec. 9-7)"),
        F(SF + ("seat_plate_thickness",), "Espesor de la placa de asiento", help=H_STIFF,
          tip="Detalle estándar: 3/8 in"),
        F(SF + ("seat_plate_width",), "Ancho de la placa de asiento", help=H_STIFF,
          tip="Vacío: W + 1 in"),
        F(SF + ("seat_plate_weld",), "Filete de la placa de asiento", help=H_STIFF,
          tip="Detalle estándar: 5/16 in"),
        F(SF + ("beam_bolts",), "Pernos de la viga a la cara del alma (B)", help=H_STIFF,
          tip="Solo al alma de la columna; vacío: W/2. Criterio de punzonado del Manual"),
    ],
    "Asiento rigidizado apernado": [
        F(SA + ("size",), "Ángulos rigidizadores", "angle", help=H_BOLTED_STIFF,
          tip="Dos ángulos espalda con espalda, apernados al apoyo por su ala vertical"),
        F(SA + ("osl",), "Ala saliente (W)", "choice",
          (("long", "Ala larga"), ("short", "Ala corta")), help=H_BOLTED_STIFF,
          tip="El ala perpendicular al apoyo, sobre la que apoya la placa de asiento"),
        F(SA + ("length",), "Largo de los ángulos", help=H_BOLTED_STIFF,
          tip="Vertical, bajo la placa de asiento"),
        F(SA + ("grade",), "Acero", "steel", help=H_BOLTED_STIFF),
        F(SA + ("gage",), "Gramil: talón a la fila de pernos", help=H_BOLTED_STIFF,
          tip="En el ala vertical; la tabla 10-7 deja 1 3/8 in al borde"),
        F(SA + ("seat_plate_thickness",), "Espesor de la placa de asiento",
          help=H_BOLTED_STIFF, tip="Al menos 3/8 in"),
        F(SA + ("seat_plate_width",), "Ancho de la placa de asiento", help=H_BOLTED_STIFF,
          tip="Vacío: las dos alas verticales"),
        F(SA + ("beam_bolts",), "Pernos de la viga a la cara del alma (B)",
          help=H_BOLTED_STIFF,
          tip="Solo al alma de la columna; vacío: W/2. Criterio de punzonado del Manual"),
    ],
    "Placas dobladas": [
        F(BP + ("skew",), "Esviaje", "name", help=H_BENT,
          tip="Pendiente (6:12) o ángulo (26.6deg) entre la viga y la normal al apoyo"),
        F(BP + ("thickness",), "Espesor de las placas", help=H_BENT),
        F(BP + ("grade",), "Acero", "steel", help=H_BENT),
        F(BP + ("length",), "Largo de las placas", help=H_BENT),
        F(BP + ("lev",), "lev (perno extremo al borde superior e inferior)", help=H_BENT),
        F(BP + ("leh",), "leh (fila de pernos al borde de la placa en el apoyo)",
          help=H_BENT),
        F(BP + ("row_distance",), "Distancia g entre las filas A y B", help=H_BENT),
        F(BP + ("load_offset",), "Línea de carga a la fila B (e_B)", help=H_BENT,
          tip="La placa A toma R·e_B/g y la B el resto"),
        F(BP + ("plate_a_width",), "Ancho de la placa A en el apoyo", help=H_BENT),
        F(BP + ("plate_a_leg",), "Ala de la placa A en la viga", help=H_BENT),
        F(BP + ("plate_b_width",), "Ancho de la placa B en el apoyo", help=H_BENT),
        F(BP + ("plate_b_leg",), "Ala de la placa B en la viga", help=H_BENT),
        F(BP + ("bend_radius",), "Radio interior de doblado", help=H_BENT),
        F(BP + ("weld",), "Filete al alma de la viga", help=H_BENT,
          tip="En C: la línea vertical y los dos retornos"),
        F(BP + ("weld_return",), "Largo de cada retorno kl", help=H_BENT),
        F(BP + ("weld_offset",), "Soldadura vertical a la línea de carga", help=H_BENT),
    ],
    "Ángulo superior": [
        F(TA + ("size",), "Ángulo de estabilidad", "angle", help=H_SEAT,
          tip="Detalle estándar del Manual: L4X4X1/4; no toma la reacción"),
        F(TA + ("length",), "Largo", help=H_SEAT, tip="Al menos 4 in"),
        F(TA + ("bolts",), "Pernos por ala", "int", help=H_SEAT, maximum=4,
          tip="Asiento apernado: al menos 2"),
        F(TA + ("weld",), "Filete (asiento soldado)", help=H_SEAT,
          tip="Vacío: 3/16 in"),
    ],
    "Pernos": [
        F(BO + ("diameter",), "Diámetro", help=H_BOLTS),
        F(BO + ("grade",), "Grado", "bolt", help=H_BOLTS),
        F(BO + ("threads",), "Rosca", "choice",
          (("N", "Incluida en el plano de corte (N)"), ("X", "Excluida (X)")), help=H_BOLTS),
        F(BO + ("hole",), "Agujero en la placa o los ángulos", "choice",
          (("STD", "Estándar (STD)"), ("SSL", "Ranura corta horizontal (SSL)")),
          help="Regla de la tabla 10-9",
          tip="Los dos tipos que admite el Manual para la placa simple; la ranura da "
              "giro y tolerancia, y cambia la excentricidad y el espesor máximo"),
        F(BO + ("rows",), "Número de pernos por línea", "int", help=H_BOLTS,
          tip="Convencional: 2 a 12; asiento: filas de dos pernos (1 o 2); asiento "
              "rigidizado apernado: pernos de cada ángulo",
          maximum=24),
        F(BO + ("spacing",), "Separación s", help=H_BOLTS,
          tip="Convencional: 3 in; mínimo 2⅔d"),
        F(BO + ("top",), "Primer perno desde el tope de la viga", help=H_BOLTS,
          tip="Ubica la placa en el alto de la viga; asiento: desde el tope del asiento; "
              "asiento rigidizado apernado: desde el tope de los ángulos"),
        F(("deformation_considered",), "Deformación en el agujero considerada", "bool",
          help="Estados límite y cómo se calculan",
          tip="Aplastamiento 2.4dtFu (marcado) o 3.0dtFu (§J3.11)"),
    ],
    "Extremo de la viga": [
        F(BE + ("setback",), "Separación de la viga al apoyo (setback)", help=H_END,
          tip="Deja espacio para el giro; l_eh de la viga = a − separación"),
        F(BE + ("top_offset",), "Desnivel bajo el tope de la viga principal", help=H_END,
          tip="Solo apoyo en viga principal; 0: topes al mismo nivel"),
    ],
    "Destaje": [
        F(CO + ("length",), "Largo del destaje c", help=H_END),
        F(CO + ("top",), "Profundidad arriba dc", help=H_END),
        F(CO + ("bottom",), "Profundidad abajo", help=H_END, tip="Vacío: sin destaje abajo"),
    ],
    "Giro": [
        F(RO + ("span",), "Luz de la viga L", help="Giro requerido",
          tip="Para el giro de su extremo con la reacción mayor"),
        F(RO + ("target",), "Giro objetivo", "name", help="Giro requerido",
          tip="En rad (0.03) o en porcentaje (3 %)"),
        F(RO + ("drift_check",), "Revisar deriva de piso", "bool", help="Revisión de deriva"),
        F(RO + ("drift",), "Deriva de diseño Δ/h", "name", help="Revisión de deriva",
          tip="En rad (0.02) o en porcentaje (2 %)"),
    ],
}
NOTES = {
    "Placa": "a, lev y leh se miden como en el esquema de cotas de la ayuda (F1).",
    "Destaje": "Con el apoyo en una viga principal y los topes al mismo nivel, el destaje "
               "debe librar el ala y el radio de la principal.",
    "Giro": "El giro requerido es el mayor entre el objetivo y el de la viga con su luz y "
            "la reacción mayor, más la deriva si se revisa.",
}


def _support_labels() -> list[str]:
    """I-shapes and rectangular or square HSS of the AISC catalogue (an HSS only for the
    face of an HSS column)."""
    db = aisc_shapes()
    out: list[str] = []
    for t in ("W", "M", "S", "HP"):
        out += db.labels(t)
    return out + [label for label in db.labels("HSS") if label.count("X") == 2]


class STForm(TBForm):
    TOGGLES = {"Destaje": (CO, "La viga tiene destaje", stp.COPE)}
    NOTES = NOTES
    HELP_TOPIC = "08"
    SECTIONS = {"Identificación": "Reporte", "Configuración y perfiles": H_SHAPES,
                "Asiento": H_SEAT, "Asiento rigidizado": H_STIFF,
                "Asiento rigidizado apernado": H_BOLTED_STIFF, "Ángulo superior": H_SEAT,
                "Placas dobladas": H_BENT,
                "Placa": H_PLATE, "Pernos": H_BOLTS, "Extremo de la viga": H_END,
                "Destaje": H_END, "Giro": H_ROT}

    def _commit(self, f: TBField, value: Any) -> None:
        if f.kind == "support" and _get(self.editor.data, f.path) == value:
            return
        super()._commit(f, value)

    def _make(self, f: TBField) -> QWidget:
        if f.kind == "support":
            box = QComboBox()
            box.setEditable(True)
            box.addItems(_support_labels())
            box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            completer = box.completer()
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            box.textActivated.connect(lambda text, f=f: self._commit(f, text))
            box.lineEdit().editingFinished.connect(
                lambda f=f, b=box: self._commit(f, b.currentText().strip()))
            offer(box, lambda: self.editor.state.units)
            return box
        if f.kind == "int":
            spin = QSpinBox()
            spin.setRange(1, getattr(f, "maximum", 12))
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
                elif isinstance(w, QComboBox) and f.kind == "choice" and f.path[-1] == "lines":
                    w.setCurrentIndex(max(0, w.findData(int(_get(data, f.path) or 1))))
        finally:
            self._loading = False

    def _enable(self, data: dict[str, Any]) -> None:
        extended = data.get("configuration") == "extended"
        conf = data.get("configuration")
        angles = conf in ("double_angle", "single_angle")
        ep = conf == "end_plate"
        seated, stiffened = conf == "seated", conf == "stiffened_seat"
        bolted_stiff = conf == "bolted_stiffened_seat"
        web = data.get("support_kind") == "column_web"
        hss = data.get("support_kind") == "hss_column"
        bent = conf == "bent_plate"
        welded = seated and bool(str(_get(data, SE + ("weld",)) or "").strip())
        bolts = not stiffened and not welded
        two = extended and int(_get(data, PL + ("lines",)) or 1) == 2
        plate = conf in (None, "", "conventional", "extended", "through_plate")
        corner = bool(_get(data, AN + ("corner",))) and conf == "double_angle"
        rules = {
            **{f.path: not (angles or seated or stiffened or bolted_stiff or bent)
               for f in PAGES["Placa"]},
            **{f.path: bent for f in PAGES["Placas dobladas"]},
            ("electrode",): not angles or hss,
            ("rigid_support",): (stp.fem_available(conf, data.get("support_kind"))
                                 and data.get("support_kind") != "hss_column"),
            ("hss_face",): hss,
            **{f.path: angles for f in PAGES["Ángulos"]},
            AN + ("leh_support",): angles and not hss,
            AN + ("corner",): conf == "double_angle" and hss,
            AN + ("weld",): angles and hss and not corner,
            **{f.path: seated for f in PAGES["Asiento"]},
            SE + ("gage",): seated and not welded,
            **{f.path: stiffened for f in PAGES["Asiento rigidizado"]},
            SF + ("two_sided",): stiffened and not hss,
            SF + ("beam_bolts",): stiffened and web,
            **{f.path: bolted_stiff for f in PAGES["Asiento rigidizado apernado"]},
            SA + ("beam_bolts",): bolted_stiff and web,
            **{f.path: seated or stiffened or bolted_stiff for f in PAGES["Ángulo superior"]},
            TA + ("bolts",): (seated and not welded) or bolted_stiff,
            TA + ("weld",): stiffened or welded,
            **{f.path: bolts for f in PAGES["Pernos"]},
            PL + ("lines",): extended, PL + ("gage",): two or ep, PL + ("width",): ep,
            PL + ("a",): plate, PL + ("leh",): plate,
            BE + ("setback",): not ep,
            BE + ("top_offset",): data.get("support_kind") == "girder",
            RO + ("drift",): bool(_get(data, RO + ("drift_check",))),
        }
        for path, on in rules.items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)


class ShearTabLoads(ThroughBoltLoads):
    """Cases and combinations of the shear connection being edited (LRFD or ASD)."""

    columns = (CaseColumn("V", "V"), CaseColumn("P", "P"),
               CaseColumn("Nc", "N columna"), CaseColumn("Mc", "M columna", Kind.MOMENT))
    methods = stp.METHODS
    result_heads = ("V", "P", "Nc", "Mc")

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        return [(combos[c.name], [(c.V, Kind.FORCE), (c.P, Kind.FORCE), (c.Nc, Kind.FORCE),
                                  (c.Mc, Kind.MOMENT)])
                for c in stp.combinations(data, self.units)]

    def hidden(self) -> set[str]:
        """The column forces only on an HSS column."""
        return set() if self.editor.data.get("support_kind") == "hss_column" else {"Nc", "Mc"}


class STLoadsPanel(TBLoadsPanel):
    """The Loads tab of a shear connection."""

    def __init__(self, editor: ShearTabEditor) -> None:
        super(TBLoadsPanel, self).__init__(ShearTabLoads(editor), intro=(
            "Casos de carga de servicio en el extremo de la viga: las combinaciones ASCE 7 "
            "(LRFD o ASD) se generan de sus tipos y se pueden editar o agregar propias. V es "
            "la reacción vertical y P la carga axial, positiva en compresión. En una "
            "columna HSS, N columna es la compresión de la columna y M columna su "
            "momento que comprime la cara de la conexión (parámetro Q_f). Un número sin "
            "unidad se toma en las unidades del proyecto."))
        self.result_heads_hidden()

    def result_heads_hidden(self) -> None:
        """V and P always; the column forces only on an HSS column."""
        hss = self.source.editor.data.get("support_kind") == "hss_column"
        for col in (5, 6):
            self.combos.setColumnHidden(col, not hss)


class ShearTabEditor(ThroughBoltEditor):
    """The widgets of the shear connection selected in the project tree."""

    PAGES = PAGES
    FORM = STForm
    LOADS = STLoadsPanel

    def __init__(self, state) -> None:
        super().__init__(state)
        self.geometry: list = []
        self.detailing: list = []
        self.rotation: stp.Rotation | None = None
        self.blocked = ""
        self.curve = None
        """The moment-rotation curve (``shear_tab_fem.ShearTabCurve``) once solved."""

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def update(self, path: tuple[str, ...], value: Any) -> None:
        if path == ("configuration",):  # the blocks the new configuration needs
            stp.fill_configuration(self.data, value)
        if path == ("support_kind",):  # an HSS column needs an HSS, the others an I-shape
            stp.fill_support(self.data, value)
        super().update(path, value)

    def connection(self) -> stp.ShearTab:
        return stp.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return stp.combinations(self.data, self.state.units)

    def run(self) -> list:
        self.curve = None
        res = stp.run(self.data, self.state.units)
        self.geometry, self.detailing = res.geometry, res.detailing
        self.rotation, self.blocked = res.rotation, res.blocked
        out = list(res.combos)
        out.insert(0, stp.ComboResult(stp.Combination(DETAIL_COMBO), res.detailing))
        out.insert(0, stp.ComboResult(stp.Combination(stp.GEOMETRY_COMBO), res.geometry))
        return out

    def shear_tab_results(self) -> stp.ShearTabResults:
        combos = [r for r in self.results
                  if r.combo.name not in (stp.GEOMETRY_COMBO, DETAIL_COMBO, CURVE)]
        return stp.ShearTabResults(combos, self.geometry, self.detailing, self.rotation,
                                   self.blocked, self.curve)

    def set_curve(self, curve) -> None:
        """Keep the curve and put its checks (rotation capacity, stiffness) in the table
        as the block ``Curva momento-giro``."""
        from openfemconex import shear_tab_fem as sf

        self.curve = curve
        self.results = [r for r in self.results if r.combo.name != CURVE]
        if curve is not None:
            self.results.append(stp.ComboResult(stp.Combination(CURVE),
                                                sf.curve_checks(curve)))
        self._fill_checks()
        self.results_changed.emit()

    def verdict(self):
        ok, worst = super().verdict()
        # the dimensional limits sit at their value by design: a strength governs
        strength = [c for r in self.results
                    if r.combo.name not in (stp.GEOMETRY_COMBO, DETAIL_COMBO)
                    for c in r.all_checks
                    if c.applicable and c.kind not in (Kind.LENGTH, Kind.THICKNESS)]
        return ok and not self.blocked, max(strength, key=lambda c: c.ratio, default=worst)

    def status(self) -> tuple[str, str]:
        text, color = super().status()
        if not self.results or self.stale or self.error:
            return text, color
        if self.blocked:
            return tr("Disposición de pernos no construible: {error}",
                      error=self.blocked), "#d03040"
        bad = next((c for r in self.results for c in r.all_checks if c.status.value == "ng"),
                   None)
        if bad is not None and color == "#d03040":
            text += ". " + tr("No cumple: {check} ({combo})", check=check_title(bad),
                              combo=combo_text(bad.combo))
        return text, color

    def _report_args(self) -> tuple:
        return (self.data, self.shear_tab_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return stp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                               picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return stp.report_docx(path, figure_dir, *self._report_args(),
                               figures=self.help_dir(), picture=picture,
                               fem_figures=fem_figures)

    def summary(self) -> str:
        return stp.summary(self.data)

    @staticmethod
    def new(name: str) -> dict[str, Any]:
        return copy.deepcopy(stp.new_connection(name))


class ShearTabFemWorker(FemWorker):
    """The CalculiX runs of a shear connection: the ticked combinations and,
    always, the moment-rotation curve, alongside them."""

    curve_done = Signal(object)
    curve_failed = Signal(str)

    def __init__(self, conn, combos: list, out, edition, *, all_combos: list,
                 required: float, **kwargs) -> None:
        from openfemconex import shear_tab_fem as sf

        super().__init__(conn, combos, out, edition, solver=sf.solve_combination,
                         extra_runs=1, **kwargs)
        self.all_combos, self.required = all_combos, required

    def extra_tasks(self) -> list:
        return [self._curve]

    def _curve(self) -> None:
        from openfemconex import shear_tab_fem as sf
        from openfemconex.runner import CcxCancelled

        try:
            curve = sf.moment_rotation(
                self.conn, self.all_combos, self.out, required=self.required, ccx=self.ccx,
                threads=self.threads, cancel=self.cancel, fast=self.fast,
                settings=self.settings,
                started=lambda name, sta: self.started_combo.emit(name, str(sta)),
                progress=lambda text: self.stage.emit(f"{sf.CURVE}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curve_failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.curve_done.emit(curve)
