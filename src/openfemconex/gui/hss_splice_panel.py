# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the splice of round, rectangular and square HSS: data forms, loads, checks
and traces.

Built on the widgets of the through-bolt connection, like the other splices; the pages
of data (tubes, bolts, flanges, welds, butt plate and through plate), the load columns
(N, V_y, V_z, T, M_y, M_z at the joint) and the help sections of each field (F1, help
topic 13) are its own.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from openconex.core.materials import STEELS
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter, QSpinBox, QWidget

from openfemconex import hss_splice_project as hp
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

__all__ = ["PAGES", "HSField", "HSSFemWorker", "HSSSpliceEditor", "enabled", "pages_used"]

THICKNESS = {"thickness", "thickness_a", "thickness_b", "size_a", "size_b", "throat",
             "weld_size", "plate_weld", "member_weld", "thickness_z", "thickness_y"}
FORCE = {"blind_shear"}


@dataclass(frozen=True)
class HSField(TBField):
    maximum: int = 24
    """``int`` fields: largest value."""
    minimum: int = 1

    def quantity_kind(self) -> Kind:
        if self.key in FORCE:
            return Kind.FORCE
        return Kind.THICKNESS if self.key in THICKNESS else Kind.LENGTH


F = HSField
H_UI, H_CONFIG, H_TUBES = "Cargas y reporte", "Configuraciones", "Tubos"
H_BOLTS, H_FLANGE, H_WELDS = "Pernos", "Bridas", "Soldaduras"
H_BUTT, H_THROUGH, H_STIFF = "Placa de tope", "Placa pasante", "Atiezadores"
H_FEM, H_SEISMIC = "Modelo CalculiX", "Diseño sísmico"
H_SIDE = "Cubreplacas laterales"
"""Sections of help topic 13 (Spanish headings) that F1 opens for the fields."""
SE = ("seismic",)
SYSTEMS = (("", "Sin diseño sísmico"),
           ("SFRS", "Columna del sistema sismorresistente (§D2.5)"),
           ("SMF", "Columna de pórtico especial a momento, SMF (§D2.5 y §E3.6g)"))
CONFIG = tuple((key, f"{short}: {title}") for key, (short, title)
               in hp.CONFIGURATIONS.items())
MEMBER = (("column", "Columna"), ("beam", "Viga"))
GRADES = (("", "ASTM A500 Gr. C del perfil (redondo o rectangular)"),
          *((g, g) for g in STEELS if any(s in g for s in ("A500", "A1085", "A53"))))
SIDES = (("y", "En las caras de ancho B (líneas a lo largo de y)"),
         ("z", "En las caras de alto H (líneas a lo largo de z)"))
ELECTRODES = (("E70XX", "E70XX"), ("E80XX", "E80XX"))
GROOVE = (("cjp", "CJP (penetración completa)"), ("pjp", "PJP (penetración parcial)"))
THREADS = (("N", "Incluida en el plano de corte (N)"), ("X", "Excluida (X)"))
HOLES = (("STD", "Estándar (STD)"), ("OVS", "Agrandado (OVS)"),
         ("SSL", "Ranura corta (SSL)"))
SLIP = (("A", "Clase A (μ = 0.30)"), ("B", "Clase B (μ = 0.50)"))
BO, FL, WE, GR, BU, TH = ("bolts",), ("flange",), ("weld",), ("groove",), ("butt",), \
    ("through",)
ST = ("stiffeners",)
SD = ("side",)
FACES = (("both", "En las cuatro caras"), ("z", "Solo en las caras de ancho B (±z)"),
         ("y", "Solo en las caras de alto H (±y)"))
BOLT_TYPES = (("through", "Pasantes (cruzan el tubo, AISC 360 §J3)"),
              ("blind", "Ciegos (datos del fabricante)"))


def _pair(p: str, where: str) -> list[TBField]:
    return [
        F(SD + (f"thickness_{p}",), f"Espesor de las cubreplacas {where}", help=H_SIDE),
        F(SD + (f"width_{p}",), f"Ancho de las cubreplacas {where}", help=H_SIDE,
          tip="A través de la cara; con cuatro caras, no más que la cara del tubo"),
        F(SD + (f"rows_{p}",), f"Filas de pernos en cada tubo {where}", "int", minimum=2,
          help=H_SIDE, tip="A lo largo del miembro, en cada tubo"),
        F(SD + (f"spacing_{p}",), f"Paso entre filas {where}", help=H_SIDE),
        F(SD + (f"lines_{p}",), f"Líneas de pernos {where}", "int", help=H_SIDE,
          tip="A través de la cara; deben caber en la parte plana B − 3t"),
        F(SD + (f"gage_{p}",), f"Gramil entre líneas {where}", help=H_SIDE),
        F(SD + (f"lev_member_{p}",), f"Del extremo del tubo a la primera fila {where}",
          help=H_SIDE, tip="Con pernos pasantes en las cuatro caras, distinta en ±z y ±y "
                           "para que los pernos no se crucen dentro del tubo"),
        F(SD + (f"lev_plate_{p}",), f"De la última fila al borde de la cubreplaca {where}",
          help=H_SIDE),
    ]
RIB_GRADES = (("", "El de las placas"), *((g, g) for g in STEELS))

PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", tip="Por ejemplo: ET-1, columna eje "
                                                          "B-3, nivel 2", help=H_UI),
        F(("member",), "Miembro", "choice", MEMBER, help=H_UI,
          tip="Las verificaciones son las mismas; una viga tiene siempre la curva "
              "momento-giro y una columna puede tener diseño sísmico (AISC 341)"),
        F(("curve",), "Curva momento-giro de un empalme de columna (un modelo CalculiX más)",
          "bool", help=H_FEM, tip="Las vigas siempre la tienen. Da el resorte de giro del "
                                  "empalme para el modelo de la estructura"),
    ],
    "Tubos": [
        F(("configuration",), "Configuración", "choice", CONFIG, help=H_CONFIG),
        F(("tube_a",), "Tubo A (inferior o izquierdo)", "tube", help=H_TUBES,
          tip="HSS redondo, rectangular o cuadrado, o PIPE, del catálogo AISC"),
        F(("tube_b",), "Tubo B", "tube", help=H_TUBES,
          tip="Vacío: el mismo del tubo A. Puede cambiar de tamaño o de espesor"),
        F(("grade",), "Acero de los tubos", "choice", GRADES, help=H_TUBES),
        F(("plate_grade",), "Acero de las placas", "steel", help=H_TUBES),
        F(("finished_ends",), "Extremos cepillados (compresión por contacto)", "bool",
          help=H_TUBES, tip="Sin contacto, la compresión pasa por las soldaduras"),
    ],
    "Pernos": [
        F(BO + ("bolt_diameter",), "Diámetro", help=H_BOLTS),
        F(BO + ("bolt_grade",), "Grado", "bolt", help=H_BOLTS),
        F(BO + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_BOLTS),
        F(BO + ("hole",), "Agujero", "choice", HOLES, help=H_BOLTS),
        F(BO + ("slip_critical",), "De deslizamiento crítico", "bool", help=H_BOLTS,
          tip="Agrega la verificación de deslizamiento (§J3.9) por el corte y la torsión"),
        F(BO + ("slip_class",), "Superficie", "choice", SLIP, help=H_BOLTS),
    ],
    "Bridas": [
        F(FL + ("b",), "Del tubo A a la línea de pernos (b)", help=H_FLANGE,
          tip="Desde la cara exterior del tubo A al centro de los pernos"),
        F(FL + ("width",), "Ancho de la brida (diámetro en R-1)", help=H_FLANGE),
        F(FL + ("depth",), "Alto de la brida", help=H_FLANGE),
        F(FL + ("thickness_a",), "Espesor de la brida del tubo A", help=H_FLANGE),
        F(FL + ("thickness_b",), "Espesor de la brida del tubo B", help=H_FLANGE,
          tip="Vacío: el mismo de la brida A"),
        F(FL + ("count",), "Pernos en el círculo (R-1)", "int", minimum=3, help=H_FLANGE),
        F(FL + ("sides",), "Caras con pernos (C-1)", "choice", SIDES, help=H_FLANGE),
        F(FL + ("rows_y",), "Pernos por línea a lo ancho", "int", help=H_FLANGE,
          tip="En cada una de las dos líneas paralelas al ancho B"),
        F(FL + ("pitch_y",), "Paso a lo ancho", help=H_FLANGE),
        F(FL + ("rows_z",), "Pernos por línea a lo alto", "int", help=H_FLANGE,
          tip="En cada una de las dos líneas paralelas al alto H"),
        F(FL + ("pitch_z",), "Paso a lo alto", help=H_FLANGE),
    ],
    "Soldaduras": [
        F(WE + ("electrode",), "Electrodo", "choice", ELECTRODES, help=H_WELDS),
        F(WE + ("size_a",), "Filete del tubo A a la placa", help=H_WELDS,
          tip="Alrededor de todo el tubo"),
        F(WE + ("size_b",), "Filete del tubo B a la placa", help=H_WELDS,
          tip="Vacío: el mismo del tubo A"),
        F(GR + ("weld",), "Soldadura directa (W-1)", "choice", GROOVE, help=H_WELDS),
        F(GR + ("throat",), "Garganta efectiva de la PJP", help=H_WELDS),
        F(GR + ("transition",), "Transición biselada si cambia el espesor", "bool",
          help=H_WELDS, tip="Pendiente 1:2.5 en el tubo más grueso (AWS D1.1)"),
    ],
    "Placa de tope": [
        F(BU + ("thickness",), "Espesor", help=H_BUTT),
        F(BU + ("width",), "Ancho (diámetro en tubos redondos)", help=H_BUTT),
        F(BU + ("depth",), "Alto", help=H_BUTT),
    ],
    "Placa pasante": [
        F(TH + ("thickness",), "Espesor", help=H_THROUGH),
        F(TH + ("width",), "Ancho", help=H_THROUGH,
          tip="Más ancha que el tubo para soldar por fuera"),
        F(TH + ("cross_width",), "Ancho de la segunda placa (cruz)", help=H_THROUGH,
          tip="Vacío: una sola placa"),
        F(TH + ("weld_size",), "Filete de la placa al tubo", help=H_THROUGH),
        F(TH + ("weld_length",), "Largo de cada filete", help=H_THROUGH),
        F(TH + ("gap",), "Separación entre los extremos de los tubos", help=H_THROUGH),
        F(TH + ("slot_clearance",), "Holgura de la ranura", help=H_THROUGH),
    ],
    "Cubreplacas": [
        F(SD + ("faces",), "Caras con cubreplacas", "choice", FACES, help=H_SIDE,
          tip="Sin cubreplacas en ±y no hay camino para Vz; sin ellas en ±z, para Vy"),
        F(SD + ("gap",), "Separación entre los extremos de los tubos", help=H_SIDE,
          tip="0 con extremos cepillados: la compresión pasa por contacto"),
        F(SD + ("bolt_type",), "Tipo de perno", "choice", BOLT_TYPES, help=H_SIDE),
        *_pair("z", "(±z)"),
        *_pair("y", "(±y)"),
        F(SD + ("blind_name",), "Perno ciego (fabricante y modelo)", "name", help=H_SIDE,
          tip="Por ejemplo: Hollo-Bolt HB20, Huck BOM, Ajax ONESIDE"),
        F(SD + ("blind_shear",), "Resistencia nominal al corte por perno", help=H_SIDE,
          tip="R_n del fabricante en un plano de corte (sin φ ni Ω)"),
        F(SD + ("blind_phi",), "φ del fabricante", "float", help=H_SIDE),
        F(SD + ("blind_omega",), "Ω del fabricante", "float", help=H_SIDE),
        F(SD + ("blind_hole",), "Agujero del perno ciego", help=H_SIDE,
          tip="Diámetro del agujero en la cubreplaca y en la pared"),
        F(SD + ("blind_min_spacing",), "Separación mínima del fabricante", help=H_SIDE,
          tip="Vacío: la de §J3.4 para el diámetro del perno"),
        F(SD + ("blind_min_edge",), "Distancia mínima al borde del fabricante",
          help=H_SIDE, tip="Vacío: la de §J3.5 para el diámetro del perno"),
    ],
    "Atiezadores": [
        F(ST + ("thickness",), "Espesor t_s", help=H_STIFF,
          tip="Guía de Diseño 39: al menos el espesor de la pared por F_y del tubo / F_ys"),
        F(ST + ("grade",), "Acero", "choice", RIB_GRADES, help=H_STIFF),
        F(ST + ("height",), "Alto h_st desde la cara del tubo", help=H_STIFF,
          tip="Vacío: hasta el borde de la placa"),
        F(ST + ("length",), "Largo L_st a lo largo del tubo", help=H_STIFF,
          tip="Vacío: h_st/tan 30° (Guía de Diseño 39, Ec. 4-4)"),
        F(ST + ("plate_weld",), "Filete a la placa (a cada lado)", help=H_STIFF,
          tip="Vacío: CJP. Debe desarrollar la fluencia en tracción del atiezador"),
        F(ST + ("member_weld",), "Filete al tubo (a cada lado)", help=H_STIFF,
          tip="Vacío: CJP. Debe desarrollar la fluencia en corte del atiezador"),
        F(ST + ("between",), "Entre pernos consecutivos (bridas)", "bool", help=H_STIFF),
        F(ST + ("every",), "Uno cada n espacios entre pernos", "int", help=H_STIFF,
          tip="1: entre todos los pernos consecutivos de la línea o del círculo"),
        F(ST + ("walls",), "En línea con las paredes del tubo (C-1, C-2)", "bool",
          help=H_STIFF, tip="En los extremos de cada cara con pernos"),
        F(ST + ("count",), "Atiezadores por cara (P-1; en total si es redondo)", "int",
          help=H_STIFF, tip="En el tubo menor, sobre el desfase de las paredes"),
    ],
    "Diseño sísmico": [
        F(SE + ("system",), "Diseño sísmico de la columna (AISC 341-22)", "choice", SYSTEMS,
          help=H_SEISMIC, tip="Agrega las combinaciones de capacidad y los requisitos de "
                              "AISC 341 (solo columnas)"),
        F(SE + ("Ry",), "R_y del acero del tubo", "float", help=H_SEISMIC,
          tip="0: el de la Tabla A3.2 de AISC 341 para el acero elegido"),
        F(SE + ("splice_height",), "Empalme sobre la conexión viga-columna inferior",
          help=H_SEISMIC, tip="§D2.5a: 4 ft (1.2 m) o más; vacío: no se verifica"),
        F(SE + ("clear_height",), "Altura libre de la columna entre conexiones",
          help=H_SEISMIC, tip="Si es menor que 8 ft, el empalme va a la mitad de ella"),
        F(SE + ("story_height",), "Altura del piso H", help=H_SEISMIC,
          tip="Cortante requerido Mpc/H (§D2.5c) y ΣMpc/H (§E3.6g)"),
    ],
}
NOTES = {
    "Tubos": "Tubo A (inferior en una columna, izquierdo en una viga) y tubo B a cada lado "
             "de la junta. Ejes: x a lo largo del miembro, y a lo ancho (B), z a lo alto "
             "(H).",
    "Bridas": "Configuraciones R-1, C-1 y C-2: una brida soldada a cada tubo y pernada a la "
              "otra.",
    "Soldaduras": "Filetes de los tubos a las bridas (R-1, C-1, C-2) o a la placa de tope "
                  "(P-1); soldadura directa en W-1. El electrodo vale también para la "
                  "placa pasante.",
    "Placa de tope": "Configuración P-1: una placa entre los dos tubos, cada uno soldado a "
                     "ella.",
    "Placa pasante": "Configuración K-1: placa ranurada en los dos tubos y soldada a sus "
                     "paredes.",
    "Cubreplacas": "Configuración S-1 (tubos rectangulares o cuadrados): una cubreplaca en "
                   "cada cara, empernada a los dos tubos. Pernos pasantes (apriete "
                   "ajustado, un plano de corte por cara) o ciegos con los datos del "
                   "fabricante. El diámetro y el grado del perno están en la página Pernos.",
    "Atiezadores": "Cartelas soldadas al tubo y a la placa (R-1, C-1, C-2 en los dos tubos; "
                   "P-1 en el tubo menor). Espesor, esbeltez, largo y soldaduras según la "
                   "Guía de Diseño 39; la brida entre atiezadores se calcula con líneas de "
                   "fluencia (interpretación del programa) y el modelo CalculiX la confirma.",
}


def _tube_labels() -> list[str]:
    """HSS and PIPE shapes of the AISC catalogue."""
    db = aisc_shapes()
    out: list[str] = []
    for t in ("HSS", "PIPE"):
        try:
            out += db.labels(t)
        except Exception:
            continue
    return out


class HSForm(TBForm):
    TOGGLES = {"Atiezadores": ("stiffeners", "Lleva atiezadores (cartelas)", hp.STIFFENERS)}
    NOTES = NOTES
    HELP_TOPIC = "13"
    SECTIONS = {"Identificación": H_UI, "Tubos": H_TUBES, "Pernos": H_BOLTS,
                "Bridas": H_FLANGE, "Soldaduras": H_WELDS, "Placa de tope": H_BUTT,
                "Placa pasante": H_THROUGH, "Cubreplacas": H_SIDE, "Atiezadores": H_STIFF,
                "Diseño sísmico": H_SEISMIC}

    def _make(self, f: TBField) -> QWidget:
        if f.kind == "int":
            spin = QSpinBox()
            spin.setRange(getattr(f, "minimum", 1), getattr(f, "maximum", 24))
            spin.valueChanged.connect(lambda v, f=f: self._commit(f, int(v)))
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
            offer(box, lambda: self.editor.state.units)
            return box
        return super()._make(f)

    def _commit(self, f: TBField, value: Any) -> None:
        if f.kind == "tube" and _get(self.editor.data, f.path) == value:
            return
        super()._commit(f, value)

    def refresh(self, data: dict[str, Any]) -> None:
        super().refresh(data)
        self._loading = True
        try:
            for f in self.fields:
                w = self.widgets[f.path]
                if isinstance(w, QSpinBox):
                    value = _get(data, f.path)
                    w.setValue(int(value) if str(value).strip() else w.minimum())
        finally:
            self._loading = False

    def _enable(self, data: dict[str, Any]) -> None:
        for path, on in enabled(data).items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields apply to the configuration of ``data``."""
    config = str(data.get("configuration") or "")
    flange = config in hp.FLANGES
    rnd = hp.is_round(data)
    two = config == "flange_two_sides"
    four = config == "flange_four_sides"
    sides = str(_get(data, FL + ("sides",)) or "y")
    pjp = str(_get(data, GR + ("weld",)) or "cjp") == "pjp"
    fillets = flange or config == "butt_plate"
    column = str(data.get("member", "column")) == "column"
    side = config == "side_plates"
    bolted = flange or side
    faces = str(_get(data, SD + ("faces",)) or "both")
    blind = str(_get(data, SD + ("bolt_type",)) or "through") == "blind"
    out: dict[tuple[str, ...], bool] = {
        ("finished_ends",): config != "through_plate",
        **{SE + (k,): column and bool(_get(data, SE + ("system",)))
           for k in ("Ry", "splice_height", "clear_height", "story_height")},
        SE + ("system",): column,
        ("curve",): column and config in ("round_flange", "flange_two_sides",
                                          "flange_four_sides", "butt_plate"),
        BO + ("slip_critical",): flange,
        BO + ("slip_class",): flange and bool(_get(data, BO + ("slip_critical",))),
        BO + ("hole",): flange or (side and not blind),
        FL + ("depth",): flange and not rnd,
        FL + ("count",): config == "round_flange",
        FL + ("sides",): two,
        FL + ("rows_y",): four or (two and sides == "y"),
        FL + ("pitch_y",): four or (two and sides == "y"),
        FL + ("rows_z",): four or (two and sides == "z"),
        FL + ("pitch_z",): four or (two and sides == "z"),
        WE + ("electrode",): config not in ("groove", "side_plates") or pjp,
        WE + ("size_a",): fillets, WE + ("size_b",): fillets,
        GR + ("weld",): config == "groove", GR + ("throat",): config == "groove" and pjp,
        GR + ("transition",): config == "groove",
        BU + ("depth",): config == "butt_plate" and not rnd,
    }
    ribs = config in hp.STIFFENED and bool(data.get("stiffeners"))
    between = bool(_get(data, ST + ("between",)))
    rules = {("between",): flange, ("every",): flange and between,
             ("walls",): flange and not rnd, ("count",): config == "butt_plate"}
    for f in PAGES["Atiezadores"]:
        out[f.path] = ribs and rules.get(f.path[1:], True)
    for f in PAGES["Cubreplacas"]:
        key = f.path[1]
        on = side
        if key.endswith("_z") and not key.startswith("blind"):
            on = side and faces in ("both", "z")
            if key == "gage_z":
                on = on and int(_get(data, SD + ("lines_z",)) or 1) > 1
        elif key.endswith("_y") and not key.startswith("blind"):
            on = side and faces in ("both", "y")
            if key == "gage_y":
                on = on and int(_get(data, SD + ("lines_y",)) or 1) > 1
        elif key.startswith("blind"):
            on = side and blind
        out[f.path] = on
    for page, on in (("Pernos", bolted), ("Bridas", flange),
                     ("Placa de tope", config == "butt_plate"),
                     ("Placa pasante", config == "through_plate")):
        for f in PAGES[page]:
            out[f.path] = on and out.get(f.path, True)
    return out


def pages_used(data: dict[str, Any]) -> list[str]:
    """Geometry pages that apply to the configuration of ``data``, in ribbon order."""
    config = str(data.get("configuration") or "")
    flange = config in hp.FLANGES
    side = config == "side_plates"
    out = ["Tubos"] + (["Pernos", "Bridas"] if flange else ["Pernos", "Cubreplacas"] if side
                       else []) + ([] if side else ["Soldaduras"])
    if config == "butt_plate":
        out.append("Placa de tope")
    if config == "through_plate":
        out.append("Placa pasante")
    if config in hp.STIFFENED:
        out.append("Atiezadores")
    if data.get("member", "column") == "column":
        out.append("Diseño sísmico")
    return out


class HSSSpliceLoads(ThroughBoltLoads):
    """Cases and combinations of the HSS splice being edited (LRFD or ASD)."""

    columns = tuple(CaseColumn(k, k, Kind.MOMENT if k.startswith("M") or k == "T"
                               else Kind.FORCE) for k in hp.CASE_KEYS)
    methods = hp.METHODS
    result_heads = hp.CASE_KEYS

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        out = []
        for c in hp.combinations(data, self.units):
            values = [(c.values.get(col.key, 0.0), col.kind) for col in self.columns]
            out.append((combos[c.name], values))
        return out

    def hidden(self) -> set[str]:
        return set()


class HSLoadsPanel(TBLoadsPanel):
    """The Loads tab of an HSS splice."""

    def __init__(self, editor: HSSSpliceEditor) -> None:
        super(TBLoadsPanel, self).__init__(HSSSpliceLoads(editor), intro=(
            "Casos de carga de servicio: fuerzas en la junta. N axial (tracción positiva, "
            "compresión negativa), Vy a lo ancho (B), Vz a lo alto (H), T torsión, My con "
            "tracción del lado +z y Mz con tracción del lado +y. Todas las configuraciones "
            "toman las seis fuerzas. Las combinaciones ASCE 7 (LRFD o ASD) se generan de "
            "los tipos. Un número sin unidad se toma en las unidades del proyecto."))


class HSSSpliceEditor(ThroughBoltEditor):
    """The widgets of the HSS splice selected in the project tree."""

    PAGES = PAGES
    FORM = HSForm
    LOADS = HSLoadsPanel

    def __init__(self, state) -> None:
        super().__init__(state)
        self.detailing: list = []
        self.seismic: list = []
        self.curve = None
        """Moment-rotation curve (hss_fem.HSSCurve) of the last solution."""

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def connection(self):
        return hp.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return hp.combinations(self.data, self.state.units)

    def wants_curve(self) -> bool:
        return hp.wants_curve(self.data)

    def set_curve(self, curve) -> None:
        self.curve = curve
        self.results_changed.emit()

    def run(self) -> list:
        self.curve = None
        res = hp.run(self.data, self.state.units)
        self.detailing, self.seismic = res.detailing, res.seismic
        out = list(res.combos)
        if res.seismic:
            out.insert(0, hp.ComboResult(hp.Combination(hp.SEISMIC_COMBO), res.seismic))
        out.insert(0, hp.ComboResult(hp.Combination(DETAIL_COMBO), res.detailing))
        return out

    def hss_results(self) -> hp.HSSResults:
        combos = [r for r in self.results
                  if r.combo.name not in (DETAIL_COMBO, hp.SEISMIC_COMBO)]
        return hp.HSSResults(combos, self.detailing, self.curve, self.seismic)

    def _report_args(self) -> tuple:
        return (self.data, self.hss_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return hp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                              picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return hp.report_docx(path, figure_dir, *self._report_args(),
                              figures=self.help_dir(), picture=picture,
                              fem_figures=fem_figures)

    def summary(self) -> str:
        return hp.summary(self.data)

    @staticmethod
    def new(name: str) -> dict[str, Any]:
        return copy.deepcopy(hp.new_connection(name))


class HSSFemWorker(FemWorker):
    """The CalculiX runs of an HSS splice: the ticked combinations and, when asked for,
    the moment-rotation curve alongside them."""

    curve_done = Signal(object)
    curve_failed = Signal(str)

    def __init__(self, conn, combos: list, out, edition, *, curve: bool = False,
                 **kwargs) -> None:
        from openfemconex import hss_fem

        super().__init__(conn, combos, out, edition, solver=hss_fem.solve_combination,
                         extra_runs=1 if curve else 0, **kwargs)
        self.curve = curve
        """Whether to solve the curve too."""

    def extra_tasks(self) -> list:
        return [self._curve] if self.curve else []

    def _curve(self) -> None:
        from openfemconex import hss_fem
        from openfemconex.runner import CcxCancelled

        try:
            curve = hss_fem.moment_rotation(
                self.conn, self.out, ccx=self.ccx, threads=self.threads,
                cancel=self.cancel, fast=self.fast, settings=self.settings,
                started=lambda name, sta: self.started_combo.emit(name, str(sta)),
                progress=lambda text: self.stage.emit(f"{hss_fem.CURVE}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curve_failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.curve_done.emit(curve)
