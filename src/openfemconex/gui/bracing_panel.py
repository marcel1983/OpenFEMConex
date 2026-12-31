# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the braces at a beam-column joint: data forms, loads, checks and traces.

Built on the widgets of the through-bolt connection, like the other types; the pages of
data (shapes, each brace and its gusset, the connections to the column), the load columns
and the help sections of each field (F1, help topic 16) are its own.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from functools import cache
from typing import Any

from openconex.core.materials import STEELS
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QCompleter, QDoubleSpinBox, QSpinBox, QWidget

from openfemconex import bracing_hss as bh
from openfemconex import bracing_project as bp
from openfemconex import bracing_w as bw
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
from openfemconex.own_sections import kind_of

__all__ = ["PAGES", "ARFemWorker", "ARField", "BracingEditor", "enabled", "pages_used"]

THICKNESS = {"thickness", "lap_thickness", "weld", "beam_weld", "column_weld",
             "plate_thickness", "plate_weld", "w_weld", "w_plate_thickness"}


@dataclass(frozen=True)
class ARField(TBField):
    maximum: int = 12
    """``int`` fields: largest value."""
    minimum: int = 1

    def quantity_kind(self) -> Kind:
        return Kind.THICKNESS if self.key in THICKNESS else Kind.LENGTH


F = ARField
H_UI, H_CONFIG, H_SHAPES = "Cargas y reporte", "Configuraciones", "Perfiles y materiales"
H_BRACE, H_GUSSET, H_FORCES = "Arriostre", "Cartela", "Reparto de fuerzas en la cartela"
H_LINK, H_BEAM, H_WEB = "Unión de la cartela a la columna", "Unión de la viga a la columna", \
    "Unión al alma de la columna"
H_LAP, H_FLANGE = "HSS empernado con una placa", "Cartela empernada a la viga"
H_W = "Arriostre de perfil W"
H_TUBE = "Columna HSS"
H_CURVES, H_SEISMIC = "Curvas de la unión", "Diseño sísmico"
"""Sections of help topic 16 (Spanish headings) that F1 opens for the fields."""
CONFIG = tuple((key, f"{short}: {title}") for key, (short, title)
               in bp.CONFIGURATIONS.items())
JOINTS = tuple(bp.BEAM_JOINTS.items())
SUPPORT = (("flange", "Ala de la columna"), ("web", "Alma de la columna"),
           ("hss", "Cara de una columna HSS"))
KIND = (*bp.SECTION_KINDS.items(), *bp.W_KINDS.items())
W_PARTS, W_JOINTS = tuple(bw.PARTS.items()), tuple(bw.JOINTS.items())
TO_BEAM = tuple(bp.TO_BEAM.items())
GRADES = (("", "Del perfil (A500 Gr. C en HSS, A572 Gr. 50 en ángulos, A992 en W)"),
          *((g, g) for g in STEELS))
COLUMN_GRADES = (("", "Del perfil (A992 en W, A500 Gr. C en HSS)"), *((g, g) for g in STEELS))
PART_GRADES = (("", "A992 en las T; en los ángulos, el de las placas"),
               *((g, g) for g in STEELS))
ELECTRODES = (("E70XX", "E70XX"), ("E80XX", "E80XX"))
SYSTEMS = (("", "Sin diseño sísmico"), ("OCBF", "Ordinario, OCBF (AISC 341-22 §F1)"),
           ("SCBF", "Especial, SCBF (AISC 341-22 §F2)"))
CLEARANCES = tuple(bp.CLEARANCES.items())
THREADS = (("N", "Incluida en el plano de corte (N)"), ("X", "Excluida (X)"))
HOLES = (("STD", "Estándar (STD)"), ("SSL", "Ranura corta (SSL)"))
GL, BL, BO, SE = ("gusset_link",), ("beam_link",), ("bolts",), ("seismic",)
BA = ("beam_angles",)
REINFORCEMENT = ("plate_thickness", "plate_width", "plate_before", "plate_beyond",
                 "plate_weld")


def _brace_fields(role: str) -> list[TBField]:
    where = "superior, sobre la viga" if role == "upper" else "inferior, bajo la viga"
    return [F((role, "use"), f"Hay arriostre {where}", "bool", help=H_BRACE),
            *brace_fields(role)]


def brace_fields(block: str) -> list[TBField]:
    """Fields of the brace of ``block``, also used by the chevron braces."""
    b = (block,)
    return [
        F(b + ("name",), "Nombre", "name", help=H_BRACE, tip="Por ejemplo: D-3, eje B"),
        F(b + ("kind",), "Tipo", "choice", KIND, help=H_BRACE),
        F(b + ("section",), "Perfil", "section", help=H_BRACE,
          tip="HSS rectangular, cuadrado o redondo, o PIPE; un ángulo L del catálogo AISC "
              "(se conecta por su ala mayor); o un W, con el alma en el plano de la cartela"),
        F(b + ("grade",), "Acero", "choice", GRADES, help=H_BRACE),
        F(b + ("angle",), "Ángulo con la horizontal", "degrees", help=H_BRACE,
          tip="Entre 15° y 75°"),
        F(b + ("tip",), "Del punto de trabajo a la punta del arriostre", help=H_BRACE,
          tip="Sobre el eje del arriostre, desde el cruce de los ejes de la viga y la columna"),
        F(b + ("weld",), "HSS: filete en la ranura", help=H_BRACE,
          tip="Cuatro filetes: a la cartela o, si es empernado, a su placa"),
        F(b + ("weld_length",), "HSS: largo de cada filete", help=H_BRACE),
        F(b + ("slot_gap",), "HSS: holgura de la ranura", help=H_BRACE,
          tip="Ancho de la ranura menos el espesor de la cartela o de la placa"),
        F(b + ("lap_thickness",), "HSS empernado: espesor de la placa", help=H_LAP,
          tip="Va soldada en la ranura del tubo y empernada a un lado de la cartela"),
        F(b + ("lap_width",), "HSS empernado: ancho de la placa", help=H_LAP,
          tip="Más que la altura del tubo, para que quepan los filetes"),
        F(b + ("lap_free",), "HSS empernado: del último perno al tubo", help=H_LAP),
        F(b + ("bolt_diameter",), "Pernos: diámetro de los pernos", help=H_BRACE),
        F(b + ("bolt_grade",), "Pernos: grado de los pernos", "bolt", help=H_BRACE),
        F(b + ("bolt_threads",), "Pernos: rosca", "choice", THREADS, help=H_BRACE),
        F(b + ("rows",), "Pernos: cantidad por línea", "int", minimum=2, help=H_BRACE),
        F(b + ("lines",), "Pernos: líneas", "int", maximum=2, help=H_BRACE),
        F(b + ("pitch",), "Pernos: paso", help=H_BRACE),
        F(b + ("gage",), "Pernos: entre líneas", help=H_BRACE),
        F(b + ("gage_heel",), "Ángulos: del talón a la primera línea", help=H_BRACE,
          tip="Vacío: la mitad del ala"),
        F(b + ("end",), "Pernos: del primero al extremo del arriostre", help=H_BRACE),
        F(b + ("plate_thickness",), "Refuerzo: espesor de cada placa", help=H_SEISMIC,
          tip="Vacío: sin placas. En HSS rectangulares, una en cada cara paralela a la "
              "cartela; en HSS redondos, una barra a cada lado, a 90° de la ranura; en ángulos, "
              "una sobre cada ala saliente; en un W unido por las alas con ángulos empernados y "
              "placas en el alma, una en la cara exterior de cada ala"),
        F(b + ("plate_width",), "Refuerzo: ancho de cada placa", help=H_SEISMIC),
        F(b + ("plate_before",), "Refuerzo: largo hacia la cartela", help=H_SEISMIC,
          tip="Desde la sección reducida (fin de la soldadura o último perno)"),
        F(b + ("plate_beyond",), "Refuerzo: largo hacia el arriostre", help=H_SEISMIC,
          tip="Desde el fin de la ranura o el último perno"),
        F(b + ("plate_weld",), "Refuerzo: filete de las placas", help=H_SEISMIC),
        F(b + ("length",), "Sismo: largo del arriostre", help=H_SEISMIC,
          tip="De extremo a extremo. Vacío: la compresión esperada se toma igual a la "
              "fluencia"),
        F(b + ("k_brace",), "Sismo: K del arriostre", "float", help=H_SEISMIC),
    ]


def w_fields(role: str) -> list[TBField]:
    """The parts that join a W-shape brace to its gusset."""
    b = (role,)
    return [
        F(b + ("w_part",), "Alma: piezas", "choice", W_PARTS, help=H_W),
        F(b + ("w_section",), "Perfil de las piezas", "part", help=H_W,
          tip="Una T (WT, MT o ST) o un ángulo L; en las alas, siempre ángulos"),
        F(b + ("w_grade",), "Acero de las piezas", "choice", PART_GRADES, help=H_W),
        F(b + ("w_long",), "Ángulos: ala larga en la cartela", "bool", help=H_W,
          tip="Con ángulos de alas desiguales; en las piezas del alma, la que toca el alma"),
        F(b + ("w_gage",), "Alma: entre las dos líneas de pernos", help=H_W),
        F(b + ("w_gusset_gage",), "Alas: del talón a los pernos en la cartela", help=H_W),
        F(b + ("w_flange_gage",), "Alas: del talón a los pernos en el ala", help=H_W),
        F(b + ("w_rows",), "En la cartela: pernos por línea", "int", minimum=2, help=H_W,
          tip="Los pernos son los del arriostre: diámetro, grado y rosca"),
        F(b + ("w_pitch",), "En la cartela: paso", help=H_W),
        F(b + ("w_end",), "Del último perno al extremo de las piezas", help=H_W),
        F(b + ("w_free",), "De los pernos de la cartela al arriostre", help=H_W,
          tip="Hasta el extremo del perfil W, que no debe tocar la cartela"),
        F(b + ("w_joint",), "Unión de las piezas al arriostre", "choice", W_JOINTS, help=H_W),
        F(b + ("w_brace_rows",), "En el arriostre: pernos por línea", "int", minimum=2, help=H_W),
        F(b + ("w_brace_pitch",), "En el arriostre: paso", help=H_W),
        F(b + ("w_edge",), "En el arriostre: del primer perno a su extremo", help=H_W),
        F(b + ("w_weld",), "Soldadas: filete", help=H_W,
          tip="El espesor del relleno entre la pieza y el alma se descuenta del filete"),
        F(b + ("w_weld_length",), "Soldadas: largo de cada filete", help=H_W),
        F(b + ("w_weld_end",), "Soldadas: filete transversal en el extremo", "bool", help=H_W,
          tip="Evita que los filetes solo a lo largo reduzcan el área efectiva del arriostre; "
              "su resistencia no se cuenta"),
        F(b + ("w_plates",), "Agregar placas en el alma", "bool", help=H_W,
          tip="Con ángulos en las alas: una placa a cada lado del alma toma su parte de la "
              "fuerza"),
        F(b + ("w_plate_thickness",), "Placas del alma: espesor", help=H_W),
        F(b + ("w_plate_width",), "Placas del alma: ancho", help=H_W),
        F(b + ("w_plate_rows",), "Placas del alma: pernos por línea", "int", minimum=2, help=H_W,
          tip="Los mismos en la cartela y en el arriostre"),
        F(b + ("w_plate_lines",), "Placas del alma: líneas", "int", minimum=2, maximum=4,
          help=H_W),
        F(b + ("w_plate_gage",), "Placas del alma: entre líneas", help=H_W),
        F(b + ("w_plate_weld_length",), "Placas del alma soldadas: largo de cada filete",
          help=H_W),
    ]


def _gusset_fields(role: str) -> list[TBField]:
    g = (f"{role}_gusset",)
    return [
        F(g + ("thickness",), "Espesor", help=H_GUSSET),
        F(g + ("length",), "Largo en la viga", help=H_GUSSET,
          tip="El contorno se cierra solo alrededor de la unión del arriostre"),
        F(g + ("height",), "Alto en la columna", help=H_GUSSET),
        F(g + ("edge",), "Más allá de la unión, a lo largo del arriostre", help=H_GUSSET),
        F(g + ("side",), "Más allá de la unión, a cada lado", help=H_GUSSET),
        F(g + ("clip",), "Recorte de la esquina", help=H_GUSSET,
          tip="Los filetes empiezan en el recorte"),
        F(g + ("k",), "K de la cartela a compresión", "float", help=H_GUSSET,
          tip="Factor de longitud efectiva de la franja de Whitmore"),
        F(g + ("to_beam",), "Unión a la viga", "choice", TO_BEAM, help=H_FLANGE),
        F(g + ("beam_weld",), "Filete a la viga (dos caras)", help=H_GUSSET),
        F(g + ("beam_rows",), "Ángulos a la viga: pernos por línea", "int", minimum=2,
          help=H_FLANGE),
        F(g + ("beam_start",), "Ángulos a la viga: desde la cara de la columna", help=H_FLANGE),
        F(g + ("beam_gap",), "Ángulos a la viga: holgura bajo la cartela", help=H_FLANGE,
          tip="Entre el borde de la cartela y el ala de la viga"),
        F(g + ("to_column",), "Unida a la columna", "bool", help=H_FORCES,
          tip="Si no, la cartela solo se une a la viga (caso especial 3)"),
        F(g + ("column_weld",), "Filete a la columna (dos caras)", help=H_LINK,
          tip="Solo con cartelas soldadas a la columna"),
        F(g + ("through",), "Cartela pasante", "bool", help=H_TUBE,
          tip="Atraviesa la columna HSS y se suelda a sus dos caras, que comparten la fuerza "
              "normal"),
        F(g + ("setback",), "Separación a la cara de la columna", help=H_LINK),
        F(g + ("rows",), "Filas de pernos a la columna", "int", minimum=2, help=H_LINK),
        F(g + ("bottom",), "De la viga a la placa o ángulos", help=H_LINK),
        F(g + ("transfer",), "Fracción de V_b que pasa a la columna", "float", help=H_FORCES,
          tip="Caso especial 2: de 0 a 1; descarga la unión de la viga"),
        F(g + ("work_x",), "Punto de trabajo: x desde la esquina", help=H_FORCES,
          tip="Caso especial 1: de la cara de la columna hacia su eje. Vacío: en los ejes"),
        F(g + ("work_y",), "Punto de trabajo: y desde la esquina", help=H_FORCES,
          tip="Caso especial 1: del ala de la viga hacia su eje. Vacío: en los ejes"),
    ]


def _link_fields(block: tuple[str, ...], h: str) -> list[TBField]:
    return [
        F(block + ("thickness",), "Espesor", help=h),
        F(block + ("a",), "De la columna a la primera línea de pernos (a)", help=h,
          tip="Con a mayor que 3 1/2 in o dos líneas, la placa simple es extendida"),
        F(block + ("leh",), "De los pernos al borde (l_eh)", help=h),
        F(block + ("lines",), "Placa: líneas de pernos", "int", maximum=3, help=h),
        F(block + ("line_gage",), "Placa: entre líneas", help=h),
        F(block + ("weld",), "Placa: filete a la columna", help=h),
        F(block + ("gage",), "Ángulos: gramil en la columna", help=h),
        F(block + ("outstanding_leg",), "Ángulos: ala a la columna", help=h),
    ]


UPPER, LOWER = "Arriostre superior", "Arriostre inferior"
UPPER_G, LOWER_G = "Cartela superior", "Cartela inferior"
UPPER_W, LOWER_W = "Piezas del W superior", "Piezas del W inferior"
LINK, BEAM, SEISMIC = "Cartela a la columna", "Viga a la columna", "Sismo"
FLANGE = "Cartela a la viga"
PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", help=H_UI,
          tip="Por ejemplo: AR-1, eje B-3, nivel 2"),
        F(("curves",), "Curvas de la unión con CalculiX", "bool", help=H_CURVES,
          tip="Fuerza-desplazamiento de cada arriostre en tracción y en compresión, y "
              "momento-giro de la unión: dos modelos más por arriostre y otro del giro"),
    ],
    "Perfiles": [
        F(("configuration",), "Cartelas a la columna", "choice", CONFIG, help=H_CONFIG),
        F(("beam_joint",), "Viga a la columna", "choice", JOINTS, help=H_CONFIG),
        F(("support",), "La unión llega a", "choice", SUPPORT, help=H_WEB),
        F(("column",), "Columna", "column", help=H_SHAPES,
          tip="Un perfil W o, si la unión llega a una columna HSS, un tubo cuadrado o "
              "rectangular del catálogo AISC"),
        F(("column_grade",), "Acero de la columna", "choice", COLUMN_GRADES, help=H_SHAPES),
        F(("column_turned",), "HSS: la unión llega a la cara más ancha", "bool", help=H_TUBE,
          tip="Solo rectangulares. Sin marcar, llega a la cara angosta"),
        F(("column_end_distance",), "HSS: del ala superior de la viga al extremo", help=H_TUBE,
          tip="Vacío: la columna continúa. Cerca del extremo la pared resiste menos "
              "(AISC 360-22, Ec. K1-7)"),
        F(("beam",), "Viga", "beam", help=H_SHAPES),
        F(("beam_grade",), "Acero de la viga", "steel", help=H_SHAPES),
        F(("plate_grade",), "Acero de cartelas, placas y ángulos", "steel", help=H_SHAPES),
        F(("electrode",), "Electrodo", "choice", ELECTRODES, help=H_SHAPES),
        F(("column_near_end",), "La columna termina en la unión", "bool", help=H_SHAPES,
          tip="Resistencias menores del alma de la columna (Ec. J10-3 y J10-5)"),
        F(("web_backed",), "Alma: unión igual del otro lado", "bool", help=H_WEB,
          tip="El alma de la columna no se dobla si otra unión igual equilibra la fuerza"),
        F(("eta",), "η: parte del momento excéntrico en la viga", "name", help=H_FORCES,
          tip="Caso especial 1, de 0 a 1. Vacío: según los módulos plásticos de la viga y la "
              "columna"),
    ],
    SEISMIC: [
        F(SE + ("system",), "Pórtico arriostrado", "choice", SYSTEMS, help=H_SEISMIC,
          tip="Agrega las fuerzas de capacidad de los arriostres y los requisitos de la unión"),
        F(SE + ("clearance",), "Zona libre de la cartela", "choice", CLEARANCES,
          help=H_SEISMIC, tip="Para que el extremo del arriostre gire fuera del plano (SCBF)"),
        F(SE + ("clear_length",), "Luz libre de la viga", help=H_SEISMIC,
          tip="SCBF con alas CJP al ala de la columna: corte de las rótulas de la viga"),
    ],
    UPPER: _brace_fields("upper"),
    UPPER_W: w_fields("upper"),
    UPPER_G: _gusset_fields("upper"),
    LOWER: _brace_fields("lower"),
    LOWER_W: w_fields("lower"),
    LOWER_G: _gusset_fields("lower"),
    LINK: [
        F(BO + ("bolt_diameter",), "Diámetro de los pernos", help=H_LINK,
          tip="Los mismos pernos en las cartelas y en la viga"),
        F(BO + ("bolt_grade",), "Grado", "bolt", help=H_LINK),
        F(BO + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_LINK),
        F(BO + ("hole",), "Agujero", "choice", HOLES, help=H_LINK),
        F(BO + ("spacing",), "Separación vertical", help=H_LINK),
        F(BO + ("lev",), "Distancia vertical al borde (l_ev)", help=H_LINK),
        *_link_fields(GL, H_LINK),
    ],
    FLANGE: [
        F(BA + ("thickness",), "Espesor de los ángulos", help=H_FLANGE),
        F(BA + ("a",), "Del ala de la viga a los pernos de la cartela (a)", help=H_FLANGE),
        F(BA + ("leh",), "De los pernos de la cartela al borde (l_eh)", help=H_FLANGE,
          tip="Del ángulo; el borde de la cartela queda a la distancia a menos la holgura"),
        F(BA + ("gage",), "Gramil en el ala de la viga", help=H_FLANGE,
          tip="Entre las dos líneas de pernos del ala, a cada lado del alma"),
        F(BA + ("outstanding_leg",), "Ala del ángulo sobre la viga", help=H_FLANGE),
    ],
    BEAM: [
        F(BL + ("rows",), "Filas de pernos", "int", minimum=2, help=H_BEAM),
        F(BL + ("setback",), "Separación de la viga a la columna", help=H_BEAM),
        *_link_fields(BL, H_BEAM),
        F(BL + ("through",), "Placa pasante", "bool", help=H_TUBE,
          tip="Atraviesa la columna HSS y se suelda a sus dos caras"),
        F(BL + ("plate_thickness",), "Alma y alas CJP: espesor de las placas de conexión",
          help=H_WEB, tip="Entre las alas de la columna, a nivel de las alas de la viga"),
        F(BL + ("plate_weld",), "Alma y alas CJP: filete de las placas de conexión",
          help=H_WEB),
    ],
}
NOTES = {
    "Perfiles": "La viga y los arriostres llegan por el mismo lado de la columna, en un "
                "mismo plano.",
    UPPER: "El ángulo y la punta se miden desde el punto de trabajo, donde se cruzan los ejes "
           "de la viga y la columna.",
    UPPER_G: "El largo y el alto son mínimos: la cartela crece para envolver la unión del "
             "arriostre.",
    UPPER_W: "El arriostre termina antes de la cartela y estas piezas pasan su fuerza. La punta "
             "del arriostre es aquí el extremo de las piezas.",
    LINK: "Pernos comunes a las cartelas y a la viga; placas o ángulos de las cartelas.",
    FLANGE: "Ángulos dobles sobre el ala de la viga. Usa los pernos de «Cartela a la columna»; "
            "la cantidad y el inicio se dan en cada cartela.",
    BEAM: "Usa los pernos de «Cartela a la columna».",
    SEISMIC: "Necesita un caso de carga de tipo E y, en OCBF, combinaciones con "
             "sobrerresistencia (Ω0). El largo y el refuerzo se dan en cada arriostre.",
}


@cache
def _section_labels() -> tuple[str, ...]:
    """HSS, PIPE, L and W shapes of the AISC catalogue."""
    db = aisc_shapes()
    out: list[str] = []
    for t in ("HSS", "PIPE", "L", "W"):
        out += db.labels(t)
    return tuple(out)


@cache
def _part_labels() -> tuple[str, ...]:
    """Tees and angles of the AISC catalogue."""
    db = aisc_shapes()
    return tuple(label for t in ("WT", "L", "MT", "ST") for label in db.labels(t))


@cache
def _column_labels() -> tuple[str, ...]:
    """W and rectangular HSS shapes of the AISC catalogue."""
    from openfemconex.gui.hss_moment_panel import _tubes

    return (*aisc_shapes().labels("W"), *_tubes())


SECTION_LABELS = {"section": _section_labels, "part": _part_labels, "column": _column_labels}
"""Shapes offered by each kind of field."""


class ARForm(TBForm):
    TOGGLES: dict = {}
    NOTES = NOTES
    HELP_TOPIC = "16"
    SECTIONS = {"Identificación": H_UI, "Perfiles": H_SHAPES, UPPER: H_BRACE, LOWER: H_BRACE,
                UPPER_W: H_W, LOWER_W: H_W,
                UPPER_G: H_GUSSET, LOWER_G: H_GUSSET, LINK: H_LINK, BEAM: H_BEAM,
                FLANGE: H_FLANGE,
                SEISMIC: H_SEISMIC}

    def _make(self, f: TBField) -> QWidget:
        if f.kind == "degrees":
            angle = QDoubleSpinBox()
            angle.setRange(15.0, 75.0)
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
        if f.kind in SECTION_LABELS:
            box = QComboBox()
            box.setEditable(True)
            box.addItems(list(SECTION_LABELS[f.kind]()))
            box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            completer = box.completer()
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            box.textActivated.connect(lambda text, f=f: self._commit(f, text))
            box.lineEdit().editingFinished.connect(
                lambda f=f, b=box: self._commit(f, b.currentText().strip()))
            offer(box, lambda: self.editor.state.units, same=True)
            return box
        return super()._make(f)

    def _commit(self, f: TBField, value: Any) -> None:
        if _get(self.editor.data, f.path) == value:
            return
        if f.key == "kind" and not self._loading:
            self.editor.set_brace_kind(f.path[0], value)
            return
        if f.key == "w_part" and not self._loading:
            self.editor.set_w_part(f.path[0], value)
            return
        if f.path == ("support",) and not self._loading:
            self.editor.set_support(value)
            return
        if f.key == "to_beam" and value == "angles" and not self.editor.data.get("beam_angles"):
            self.editor.update(("beam_angles",), copy.deepcopy(bp.BASE["beam_angles"]))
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


def brace_rules(data: dict[str, Any], block: str, on: bool,
                seismic: bool = False) -> dict[tuple[str, ...], bool]:
    """Which fields of :func:`brace_fields` apply, for a brace that is ``on``."""
    kind = str(_get(data, (block, "kind")) or "hss")
    w = kind in bp.W_KINDS
    hss, bolts = kind in bp.HSS_KINDS, kind != "hss" and not w
    two = int(_get(data, (block, "lines")) or 1) > 1
    plates = not w or bw.reinforced(data.get(block) or {})
    out: dict[tuple[str, ...], bool] = {}
    for f in brace_fields(block):
        key, ok = f.key, on
        if key in ("weld", "weld_length", "slot_gap"):
            ok = on and hss
        elif key in ("bolt_diameter", "bolt_grade", "bolt_threads"):
            ok = on and (bolts or w)
        elif key in ("rows", "lines", "pitch", "end"):
            ok = on and bolts
        elif key == "gage_heel":
            ok = on and bolts and not hss
        elif key == "gage":
            ok = on and bolts and two
        elif key in ("lap_thickness", "lap_width", "lap_free"):
            ok = on and hss and bolts
        elif key in ("length", "k_brace"):
            ok = on and seismic
        elif key == REINFORCEMENT[0]:
            ok = on and plates
        elif key in REINFORCEMENT[1:]:
            ok = on and plates and bool(str(_get(data, (block, "plate_thickness")) or "").strip())
            if key == "plate_before":  # those of a W start at its end
                ok = ok and not w
        out[f.path] = ok
    return out


def w_rules(data: dict[str, Any], role: str, on: bool) -> dict[tuple[str, ...], bool]:
    """Which fields of :func:`w_fields` apply, for a brace that is ``on``."""
    b = data.get(role) or {}
    on = on and b.get("kind") in bp.W_KINDS
    web, weld = b.get("kind") == "w_web", b.get("w_joint") == "weld"
    plates = not web and bool(b.get("w_plates"))
    rules = {"w_part": web, "w_gage": web, "w_long": not web or b.get("w_part") == "angles",
             "w_gusset_gage": not web, "w_flange_gage": not web and not weld,
             "w_brace_rows": not weld, "w_brace_pitch": not weld, "w_edge": not weld,
             "w_weld": weld, "w_weld_length": weld, "w_weld_end": weld, "w_plates": not web,
             "w_plate_weld_length": plates and weld}
    return {f.path: on and rules.get(f.key, plates if f.key.startswith("w_plate_") else True)
            for f in w_fields(role)}


def is_w(data: dict[str, Any], role: str) -> bool:
    """Whether the entry has a W-shape brace at ``role``."""
    return bp.used(data, role) and _get(data, (role, "kind")) in bp.W_KINDS


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields apply to ``data``."""
    config = str(data.get("configuration") or "")
    joint = str(data.get("beam_joint") or "")
    web = bp.on_web(data)
    hss = bp.on_hss(data)
    system = bp.system(data)
    out: dict[tuple[str, ...], bool] = {
        ("web_backed",): web, ("column_near_end",): not hss,
        ("configuration",): not hss, ("beam_joint",): not hss,
        ("column_turned",): hss, ("column_end_distance",): hss,
        BL + ("through",): hss, SE + ("clearance",): system == "SCBF",
        SE + ("clear_length",): system == "SCBF" and joint == "cjp" and not web}
    bolted = config != "welded"
    linked = eccentric = flange = False
    for role in bp.ROLES:
        on = bp.used(data, role)
        out.update(brace_rules(data, role, on, bool(system)))
        out.update(w_rules(data, role, bp.used(data, role)))
        gusset = (f"{role}_gusset",)
        angles = str(_get(data, gusset + ("to_beam",)) or "weld") == "angles"
        flange = flange or (on and angles)
        joined = on and bool(_get(data, gusset + ("to_column",)))
        linked = linked or (joined and bolted)
        eccentric = eccentric or (on and any(str(_get(data, gusset + (k,)) or "").strip()
                                             for k in ("work_x", "work_y")))
        for f in _gusset_fields(role):
            key = f.key
            ok = on
            if key == "beam_weld":
                ok = on and not angles
            elif key in ("beam_rows", "beam_start", "beam_gap"):
                ok = on and angles
            elif key == "column_weld":
                ok = joined and not bolted
            elif key == "through":
                ok = joined and hss
            elif key == "to_column":
                ok = on and not hss
            elif key == "setback":
                ok = on and not (joined and not bolted)
            elif key in ("rows", "bottom"):
                ok = joined and bolted
            elif key == "transfer":
                ok = joined
            out[f.path] = ok
    out[("eta",)] = eccentric
    out.update({f.path: flange for f in PAGES[FLANGE]})

    def link(block: tuple[str, ...], plate: bool, angles: bool, web_plate: bool) -> None:
        lines = int(_get(data, block + ("lines",)) or 1)
        out.update({
            block + ("thickness",): plate or angles or web_plate,
            block + ("a",): plate or angles, block + ("leh",): plate or angles or web_plate,
            block + ("lines",): plate, block + ("line_gage",): plate and lines > 1,
            block + ("weld",): plate or web_plate, block + ("gage",): angles,
            block + ("outstanding_leg",): angles})

    link(GL, linked and config == "plates", linked and config == "angles", False)
    link(BL, joint == "plate", joint == "angles", joint == "cjp")
    out[BL + ("setback",)] = joint != "cjp"
    for key in ("plate_thickness", "plate_weld"):
        out[BL + (key,)] = joint == "cjp" and web
    return out


def pages_used(data: dict[str, Any]) -> list[str]:
    """Geometry pages that apply to ``data``, in ribbon order."""
    out = ["Perfiles"]
    for role, brace, parts, gusset in (("upper", UPPER, UPPER_W, UPPER_G),
                                       ("lower", LOWER, LOWER_W, LOWER_G)):
        out += [brace, *([parts] if is_w(data, role) else []),
                *([gusset] if bp.used(data, role) else [])]
    angles = any(bp.used(data, role) and _get(data, (f"{role}_gusset", "to_beam")) == "angles"
                 for role in bp.ROLES)
    return [*out, LINK, *([FLANGE] if angles else []), BEAM, SEISMIC]


class BracingLoads(ThroughBoltLoads):
    """Cases and combinations of the bracing connection being edited (LRFD or ASD)."""

    columns = tuple(CaseColumn(k, k, bp._kind(k))
                    for k in bp.CASE_KEYS)
    methods = bp.METHODS
    result_heads = bp.CASE_KEYS

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        return [(combos[c.base or c.name].model_copy(update={"name": c.name,
                                                             "source": c.source}),
                 [(c.values.get(col.key, 0.0), col.kind) for col in self.columns])
                for c in bp.combinations(data, self.units)]

    def hidden(self) -> set[str]:
        return set(bp.CASE_KEYS) - set(bp.used_keys(self.editor.data))


class ARLoadsPanel(TBLoadsPanel):
    """The Loads tab of a bracing connection."""

    def __init__(self, editor: BracingEditor) -> None:
        super(TBLoadsPanel, self).__init__(BracingLoads(editor), intro=(
            "Casos de carga de servicio. P1 y P2: fuerza de los arriostres superior e inferior "
            "(tracción positiva, compresión negativa). En el extremo de la viga: V reacción "
            "(hacia arriba sobre la viga), N fuerza axial de la viga más allá de las cartelas "
            "(tracción positiva) y M momento (solo con alas CJP; positivo con el ala superior en "
            "tracción). Vc y Nc: cortante y fuerza axial de la columna en la unión, con Nc "
            "positiva en compresión. Mc: momento de una columna HSS que comprime la cara de la "
            "unión. Las "
            "combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos, con el viento y el sismo "
            "en los dos sentidos. Un número sin unidad se toma en las unidades del proyecto."))
        self.result_heads_hidden()

    def result_heads_hidden(self) -> None:
        hidden = self.source.hidden()
        for i, key in enumerate(bp.CASE_KEYS):
            self.combos.setColumnHidden(3 + i, key in hidden)


class BracingEditor(ThroughBoltEditor):
    """The widgets of the bracing connection selected in the project tree."""

    PAGES = PAGES
    FORM = ARForm
    LOADS = ARLoadsPanel
    BRACE = bp.BASE["upper"]
    """Data of a new brace."""

    def __init__(self, state) -> None:
        super().__init__(state)
        self.detailing: list = []
        self.requirements: list = []
        """AISC 341-22 requirements that do not depend on the loads."""
        self.curves: list = []
        """Curves (``ar_curves.ARCurve``) of the last solution."""

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def set_brace_kind(self, role: str, kind: str) -> None:
        """Change the kind of a brace; a section of the other family is replaced by the
        usual one, so the data stay valid."""
        old = kind_of(_get(self.data, (role, "section")))
        old = old if old in ("w", "angle") else "hss"
        new = "w" if kind in bp.W_KINDS else "hss" if kind in bp.HSS_KINDS else "angle"
        if new == "w":  # the parts of the web and of the flanges are not the same shapes
            block = {**self.BRACE, **(self.data.get(role) or {})}
            block = {**bw.DEFAULTS[kind], **block, "kind": kind,
                     "w_section": bw.DEFAULTS[kind]["w_section"], "w_grade": ""}
            if kind == "w_web":
                block["w_part"] = "tee"
            if old != "w":
                block.update(section=bw.DEFAULTS[kind]["section"], grade="")
            self.update((role,), block)
        elif old != new:
            block = {**self.BRACE, **(self.data.get(role) or {})}
            block.update(kind=kind, grade="",
                         section="HSS5X5X3/8" if new == "hss" else "L6X4X1/2")
            self.update((role,), block)
        else:  # a project of an earlier version may lack the data of the new kind
            self.update((role,), {**self.BRACE, **(self.data.get(role) or {}),
                                  "kind": kind})

    def set_support(self, support: str) -> None:
        """Change what takes the joint; between a W and an HSS column, with a usual column
        and the parts that the new one admits."""
        old, new = bp.on_hss(self.data), support == "hss"
        changes: dict[str, Any] = {"support": support}
        if new and not old:
            changes = dict(bh.DEFAULTS)
            for role in bp.ROLES:
                changes[f"{role}_gusset"] = {**bp.BASE["upper_gusset"],
                                             **(self.data.get(f"{role}_gusset") or {}),
                                             "to_column": True, "setback": "0 in"}
        elif old and not new:
            changes.update(column=bp.BASE["column"], column_grade=bp.BASE["column_grade"])
        changes.pop("support", None)
        self.data.update(copy.deepcopy(changes))
        self.update(("support",), support)  # one change of the project for all of them

    def set_w_part(self, role: str, part: str) -> None:
        """Tees or angles on the web of a W-shape brace, with their usual shape."""
        block = dict(self.data.get(role) or {})
        block.update(w_part=part, w_grade="",
                     w_section=bw.DEFAULTS["w_web"]["w_section"] if part == "tee"
                     else "L3X3X1/2")
        self.update((role,), block)

    def connection(self):
        return bp.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return bp.combinations(self.data, self.state.units)

    def curve_keys(self) -> list[str]:
        """Curves that "Resolver" adds (none without a CalculiX model)."""
        return bp.curve_keys(self.data, self.connection())

    def add_curve(self, curve) -> None:
        self.curves = [c for c in self.curves if c.key != curve.key] + [curve]
        order = bp.curve_keys({**self.data, "curves": True}, self.connection())
        self.curves.sort(key=lambda c: order.index(c.key) if c.key in order else len(order))
        for r in self.results:
            if r.combo.name == bp.SEISMIC_COMBO:  # with the rotation of the curve
                r.checks = self.bracing_results().seismic
        self.results_changed.emit()

    def run(self) -> list:
        self.curves = []
        res = bp.run(self.data, self.state.units)
        self.detailing, self.requirements = res.detailing, res.requirements
        out = [bp.ComboResult(bp.Combination(DETAIL_COMBO), res.detailing), *res.combos]
        if res.requirements:
            out.insert(1, bp.ComboResult(bp.Combination(bp.SEISMIC_COMBO), res.seismic))
        return out

    def bracing_results(self) -> bp.BracingResults:
        combos = [r for r in self.results
                  if r.combo.name not in (DETAIL_COMBO, bp.SEISMIC_COMBO)]
        return bp.BracingResults(combos, self.detailing, list(self.curves), self.requirements,
                                 bp.must_rotate(self.data))

    def _report_args(self) -> tuple:
        return (self.data, self.bracing_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return bp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                              picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return bp.report_docx(path, figure_dir, *self._report_args(), figures=self.help_dir(),
                              picture=picture, fem_figures=fem_figures)

    def summary(self) -> str:
        return bp.summary(self.data)

    @staticmethod
    def new(name: str) -> dict[str, Any]:
        return copy.deepcopy(bp.new_connection(name))


class ARFemWorker(FemWorker):
    """The CalculiX runs of a bracing connection: the ticked combinations and the curves
    alongside them."""

    curve_done = Signal(object)
    curve_failed = Signal(str, str)

    def __init__(self, conn, combos: list, out, edition, *, curves: list[str] | tuple = (),
                 seismic: bool = False, **kwargs) -> None:
        from openfemconex import ar_fem

        super().__init__(conn, combos, out, edition, solver=ar_fem.solve_combination,
                         extra_runs=len(curves), **kwargs)
        self.curves = list(curves)
        """Keys of the curves to solve (``ar_curves.curve_keys``)."""
        self.seismic = seismic
        """The moment curves check the rotation of AISC 341-22."""

    def extra_tasks(self) -> list:
        return [lambda k=key: self._curve(k) for key in self.curves]

    def _curve(self, key: str) -> None:
        from openfemconex import ar_curves
        from openfemconex.runner import CcxCancelled

        title = tr(ar_curves.curve_title(key))
        try:
            curve = ar_curves.solve_curve(
                self.conn, key, self.out, ccx=self.ccx, threads=self.threads,
                cancel=self.cancel, fast=self.fast, settings=self.settings, seismic=self.seismic,
                started=lambda name, sta: self.started_combo.emit(tr(name), str(sta)),
                progress=lambda text: self.stage.emit(f"{title}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curve_failed.emit(key, f"{type(exc).__name__}: {exc}")
            return
        self.curve_done.emit(curve)
