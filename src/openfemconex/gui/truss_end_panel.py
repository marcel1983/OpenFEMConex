# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Data pages of the spliced chord and of the supports of a truss (help topic 20).

Pages and rules only: the forms and the editor are those of
:mod:`openfemconex.gui.gusset_joint_panel`, which adds these pages to its own.
"""

from __future__ import annotations

from typing import Any

from openconex.core.materials import STEELS
from openconex.units import Kind

from openfemconex import truss_end_project as te
from openfemconex.gui.bracing_panel import ELECTRODES, THREADS, ARField
from openfemconex.gui.through_bolt_panel import TBField

__all__ = ["COLUMN", "COLUMN_LINK", "NOTES", "PAGES", "SEAT", "SEAT_CONFIG", "SPLICE",
           "SUPPORT", "END_GUSSET", "enabled", "full", "pages_of"]

_THICKNESS = ("plate_thickness", "plate_weld", "weld", "stiffener_thickness", "stiffener_weld",
              "cap_thickness", "column_weld", "thickness")


class EndField(ARField):
    def quantity_kind(self) -> Kind:
        if self.key == "fc":
            return Kind.STRESS
        return Kind.THICKNESS if self.key in _THICKNESS else Kind.LENGTH


F = EndField
SPLICE, SEAT_CONFIG = "Empalme del cordón", "Apoyo y cordón"
SEAT, SUPPORT = "Asiento", "Estructura de apoyo"
COLUMN, COLUMN_LINK, END_GUSSET = "Columna", "Unión a la columna", "Cartela contra la columna"
H_CHORD, H_SPLICE = "Cordón", "Cordón empalmado en el nudo"
H_SEAT, H_COLUMN = "Apoyo sobre un asiento", "Apoyo contra una columna"
"""Sections of help topic 20 (Spanish headings) that F1 opens for the fields."""
SP, SE, CO, CH = ("splice",), ("seat",), ("column",), ("chord",)
GRADES = tuple((g, g) for g in STEELS)
SHAPE_GRADES = (("", "Del perfil (A992 en W, A500 Gr. C en HSS)"), *GRADES)


def _bolts(b: tuple[str, ...], h: str, fastener: str = "bolt") -> list[TBField]:
    return [F(b + ("bolt_diameter",), "Pernos: diámetro de los pernos", help=h),
            F(b + ("bolt_grade",), "Pernos: grado de los pernos", fastener, help=h),
            F(b + ("bolt_threads",), "Pernos: rosca", "choice", THREADS, help=h)]


def _configuration(role: str, h: str) -> TBField:
    return F(("configuration",), "Barras del apoyo", "choice",
             tuple(te.CONFIGURATIONS[role].items()), help=h)


PAGES: dict[str, list[TBField]] = {
    SPLICE: [
        F(SP + ("on",), "Cordón empalmado en la cartela", "bool", help=H_SPLICE,
          tip="El cordón se corta en el nudo y la cartela lo une. Sin marcar, pasa continuo"),
        F(SP + ("section_right",), "Perfil del tramo derecho", "section_right", help=H_SPLICE,
          tip="Vacío: el mismo del tramo izquierdo"),
        F(SP + ("slope_left",), "Pendiente del tramo izquierdo", "slope", help=H_SPLICE,
          tip="Positiva si el tramo sube hacia el lado de la cartela al alejarse del nudo"),
        F(SP + ("slope_right",), "Pendiente del tramo derecho", "slope", help=H_SPLICE,
          tip="Positiva si el tramo sube hacia el lado de la cartela al alejarse del nudo"),
        F(SP + ("cut",), "Del nudo al corte", help=H_SPLICE, tip="Positiva a la derecha"),
        F(SP + ("gap",), "Separación entre los tramos", help=H_SPLICE),
        F(SP + ("shift",), "Desfase entre los talones", help=H_SPLICE,
          tip="Del tramo derecho respecto al izquierdo, positivo hacia la cartela"),
        F(SP + ("web_end",), "Cordón empernado: del primer perno al extremo del tramo",
          help=H_SPLICE),
        F(SP + ("plate",), "Placa bajo las alas del cordón", "bool", help=H_SPLICE,
          tip="Opcional. Une las alas salientes de los dos tramos y centra la sección del "
              "corte con la fuerza"),
        F(SP + ("plate_thickness",), "Placa: espesor", help=H_SPLICE),
        F(SP + ("plate_width",), "Placa: ancho", help=H_SPLICE,
          tip="Vacío: el del cordón, con escalón para los filetes si va soldada"),
        F(SP + ("plate_grade",), "Placa: acero", "steel", help=H_SPLICE),
        F(SP + ("plate_joint",), "Placa: unión a las alas", "choice",
          (("bolts", "Empernada"), ("weld", "Soldada con filetes")), help=H_SPLICE),
        *_bolts(SP, H_SPLICE),
        F(SP + ("rows",), "Pernos: cantidad por línea", "int", maximum=12, help=H_SPLICE,
          tip="En cada ala y en cada tramo"),
        F(SP + ("lines",), "Pernos: líneas", "int", maximum=2, help=H_SPLICE,
          tip="En cada ala"),
        F(SP + ("pitch",), "Pernos: paso", help=H_SPLICE),
        F(SP + ("gage",), "Pernos: entre líneas", help=H_SPLICE),
        F(SP + ("gage_heel",), "Pernos: del talón a la primera línea", help=H_SPLICE,
          tip="En una T, desde el eje del alma"),
        F(SP + ("end",), "Pernos: del primero al extremo del tramo", help=H_SPLICE),
        F(SP + ("edge",), "Pernos: del último al extremo de la placa", help=H_SPLICE),
        F(SP + ("weld",), "Filetes de la placa", help=H_SPLICE),
        F(SP + ("weld_length",), "Largo de cada filete", help=H_SPLICE,
          tip="Por los dos bordes de la placa, en cada tramo"),
        F(SP + ("filler_developed",), "Rellenos unidos más allá de la placa", "bool",
          help=H_SPLICE, tip="Sin marcar, un relleno de más de 6 mm reduce la resistencia de los "
                             "pernos (AISC 360-22 §J5.2)"),
    ],
    SEAT_CONFIG: [
        _configuration("seat", H_SEAT),
        F(CH + ("kind",), "Tipo de cordón", "choice", (
            ("angles", "Dos ángulos espalda con espalda (2L)"), ("tee", "Perfil T (WT)"),
            ("hss", "Tubo HSS cuadrado o rectangular")), help=H_CHORD),
        F(CH + ("section",), "Perfil del cordón", "chord", help=H_CHORD,
          tip="Un ángulo L, un perfil WT o un HSS rectangular del catálogo AISC"),
        F(CH + ("grade",), "Acero del cordón", "choice", (
            ("", "Del perfil (A500 Gr. C en HSS, A572 Gr. 50 en ángulos, A992 en T)"), *GRADES),
          help=H_CHORD),
        F(CH + ("short_leg",), "2L: alas menores contra la cartela", "bool", help=H_CHORD),
        F(CH + ("turned",), "HSS: lado mayor fuera del plano", "bool", help=H_CHORD,
          tip="Sin marcar, el lado mayor va en el plano de la armadura"),
        F(SE + ("chord_end",), "Del nudo al extremo del cordón", help=H_SEAT,
          tip="Vacío: hasta donde terminan la cartela y el asiento"),
        F(("electrode",), "Electrodo", "choice", ELECTRODES, help=H_SEAT),
    ],
    SEAT: [
        F(SE + ("side",), "Cara del cordón que apoya", "choice",
          (("away", "La opuesta a la cartela (cordón inferior)"),
           ("gusset", "La del lado de la cartela (cordón superior)")), help=H_SEAT),
        F(SE + ("length",), "Largo del asiento", help=H_SEAT, tip="A lo largo del cordón"),
        F(SE + ("offset",), "Del nudo al centro del asiento", help=H_SEAT,
          tip="Positivo hacia el vano. Vacío: en el nudo, o más allá de la cartela si apoya por "
              "su lado. La reacción fuera del nudo dobla el cordón"),
        F(SE + ("k",), "K de la franja de la cartela", "float", help=H_SEAT,
          tip="Longitud efectiva de la cartela que carga la reacción"),
        F(SE + ("share",), "Momento que toma la diagonal", "percent", help=H_SEAT,
          tip="Del momento entre la reacción y el nudo. Con 0 % lo toma todo el cordón"),
        F(SE + ("plate",), "Placa de apoyo soldada al cordón", "bool", help=H_SEAT,
          tip="Obligatoria con un cordón HSS que lleve pernos en el asiento"),
        F(SE + ("plate_thickness",), "Placa: espesor", help=H_SEAT),
        F(SE + ("plate_width",), "Placa: ancho", help=H_SEAT, tip="A través de la armadura"),
        F(SE + ("plate_weld",), "Placa: filetes al cordón", help=H_SEAT),
        F(SE + ("plate_grade",), "Placa: acero", "steel", help=H_SEAT),
        F(SE + ("bolts",), "Pernos o anclajes en el asiento", "bool", help=H_SEAT),
        *_bolts(SE, H_SEAT, "fastener"),
        F(SE + ("rows",), "Pernos: filas a lo largo del cordón", "int", maximum=4, help=H_SEAT,
          tip="Cada fila lleva dos pernos, uno a cada lado"),
        F(SE + ("pitch",), "Pernos: paso", help=H_SEAT),
        F(SE + ("gage",), "Pernos: entre los dos lados", help=H_SEAT),
        F(SE + ("sliding",), "Asiento deslizante", "bool", help=H_SEAT,
          tip="Ranuras largas a lo largo del cordón: no pasa fuerza horizontal más que la "
              "fricción"),
        F(SE + ("slot",), "Deslizante: largo de la ranura", help=H_SEAT),
        F(SE + ("movement",), "Deslizante: movimiento a cada lado", help=H_SEAT),
        F(SE + ("friction",), "Deslizante: coeficiente de fricción", "float", help=H_SEAT),
        F(SE + ("stiffeners",), "Rigidizadores sobre el asiento", "bool", help=H_SEAT,
          tip="Un par, a los dos lados de la cartela"),
        F(SE + ("stiffener_thickness",), "Rigidizadores: espesor", help=H_SEAT),
        F(SE + ("stiffener_width",), "Rigidizadores: ancho", help=H_SEAT),
        F(SE + ("stiffener_length",), "Rigidizadores: largo sobre la cartela", help=H_SEAT),
        F(SE + ("stiffener_weld",), "Rigidizadores: filetes", help=H_SEAT),
        F(SE + ("stiffener_grade",), "Rigidizadores: acero", "steel", help=H_SEAT),
    ],
    SUPPORT: [
        F(SE + ("support",), "Apoya sobre", "choice", tuple(te.SUPPORTS.items()), help=H_SEAT),
        F(SE + ("section",), "Perfil de la columna o de la viga", "support", help=H_SEAT,
          tip="W o HSS si es columna, W si es viga"),
        F(SE + ("grade",), "Acero del perfil", "choice", SHAPE_GRADES, help=H_SEAT),
        F(SE + ("turned",), "Columna: alma a través de la armadura", "bool", help=H_SEAT),
        F(SE + ("cap_length",), "Placa superior: largo", help=H_SEAT,
          tip="A lo largo de la armadura"),
        F(SE + ("cap_width",), "Placa superior: ancho", help=H_SEAT),
        F(SE + ("cap_thickness",), "Placa superior: espesor", help=H_SEAT),
        F(SE + ("cap_grade",), "Placa superior: acero", "steel", help=H_SEAT),
        F(SE + ("column_weld",), "Filete de la columna a su placa", help=H_SEAT),
        F(SE + ("parallel",), "Viga: a lo largo de la armadura", "bool", help=H_SEAT),
        F(SE + ("beam_end",), "Viga: el asiento está en su extremo", "bool", help=H_SEAT,
          tip="Resistencias menores del alma (Ec. J10-3 y J10-5)"),
        F(SE + ("beam_stiffened",), "Viga: con rigidizadores bajo el asiento", "bool",
          help=H_SEAT, tip="El programa no los verifica"),
        F(SE + ("fc",), "Concreto: f'c", help=H_SEAT),
        F(SE + ("area_ratio",), "Concreto: A2/A1", "ratio", help=H_SEAT,
          tip="Relación de áreas de AISC 360-22 §J8, de 1 a 4"),
        F(SE + ("hef",), "Anclajes: profundidad efectiva", help=H_SEAT,
          tip="Anclajes con cabeza, colados en sitio"),
        F(SE + ("edge_end",), "Concreto: al borde, hacia el extremo del cordón", help=H_SEAT,
          tip="Desde el anclaje. Vacío: sin borde cercano"),
        F(SE + ("edge_inner",), "Concreto: al borde, hacia el vano", help=H_SEAT,
          tip="Desde el anclaje. Vacío: sin borde cercano"),
        F(SE + ("edge_left",), "Concreto: al borde, a un lado de la armadura", help=H_SEAT,
          tip="Desde el anclaje. Vacío: sin borde cercano"),
        F(SE + ("edge_right",), "Concreto: al borde, al otro lado", help=H_SEAT,
          tip="Desde el anclaje. Vacío: sin borde cercano"),
        F(SE + ("depth",), "Concreto: espesor", help=H_SEAT, tip="Vacío: muy grande"),
        F(SE + ("cracked",), "Concreto fisurado", "bool", help=H_SEAT),
        F(SE + ("grout",), "Mortero bajo el asiento", "bool", help=H_SEAT,
          tip="Reduce el cortante de los anclajes (ACI 318-19 §17.7.1.2.1)"),
    ],
    COLUMN: [
        _configuration("column", H_COLUMN),
        F(CO + ("section",), "Perfil de la columna", "column", help=H_COLUMN, tip="Un perfil W"),
        F(CO + ("grade",), "Acero del perfil", "choice", SHAPE_GRADES, help=H_COLUMN),
        F(CO + ("side",), "La cartela llega a", "choice",
          (("flange", "El ala de la columna"), ("web", "El alma de la columna")), help=H_COLUMN),
        F(CO + ("node",), "El nudo está en", "choice",
          (("face", "La cara de la columna"), ("axis", "El eje de la columna")), help=H_COLUMN,
          tip="Donde se cruzan los ejes del cordón y de las diagonales. En la cara, la columna "
              "toma el momento de la excentricidad"),
        F(CO + ("near_end",), "La unión está en el extremo de la columna", "bool", help=H_COLUMN,
          tip="Resistencias menores del alma de la columna (Ec. J10-3 y J10-5)"),
        F(CO + ("backed",), "Alma: otra armadura igual al otro lado", "bool", help=H_COLUMN,
          tip="El alma de la columna no se dobla si otra unión igual equilibra la fuerza"),
        F(("electrode",), "Electrodo", "choice", ELECTRODES, help=H_COLUMN),
    ],
    COLUMN_LINK: [
        F(CO + ("connection",), "Unión", "choice", tuple(te.CONNECTIONS.items()), help=H_COLUMN),
        F(CO + ("weld",), "Filete", help=H_COLUMN,
          tip="De la cartela a la columna o a la placa de extremo, o de la placa simple a la "
              "columna; por los dos lados"),
        F(CO + ("setback",), "Holgura entre la cartela y la columna", help=H_COLUMN),
        *_bolts(CO, H_COLUMN),
        F(CO + ("rows",), "Pernos: filas", "int", minimum=2, maximum=12, help=H_COLUMN),
        F(CO + ("pitch",), "Pernos: paso", help=H_COLUMN),
        F(CO + ("lev",), "Pernos: al borde de arriba y de abajo", help=H_COLUMN),
        F(CO + ("leh",), "Pernos: al borde vertical", help=H_COLUMN),
        F(CO + ("a",), "Pernos: de la columna a los de la cartela", help=H_COLUMN),
        F(CO + ("thickness",), "Espesor de la placa o de los ángulos", help=H_COLUMN),
        F(CO + ("plate_grade",), "Acero de la placa o de los ángulos", "steel", help=H_COLUMN),
        F(CO + ("angle_leg",), "Ángulos: ala contra la columna", help=H_COLUMN),
        F(CO + ("gage",), "Gramil en la columna", help=H_COLUMN,
          tip="Entre los pernos de los dos lados de la cartela"),
        F(CO + ("plate_width",), "Placa de extremo: ancho", help=H_COLUMN),
        F(CO + ("plate_length",), "Placa de extremo: largo", help=H_COLUMN,
          tip="Vacío: el del borde de la cartela"),
    ],
}
NOTES = {
    SPLICE: "Solo cordones 2L y T. En el corte, la cartela y la placa trabajan juntas; el "
            "contacto entre los tramos no se cuenta.",
    SEAT_CONFIG: "La armadura termina a la izquierda del nudo. El nudo es el punto donde se "
                 "cruzan los ejes.",
    SEAT: "El asiento es paralelo al cordón. La reacción y la fuerza horizontal salen del "
          "equilibrio de las cargas.",
    SUPPORT: "Los datos que no aplican al tipo de apoyo quedan desactivados.",
    COLUMN: "El cordón es una barra más que llega a la cartela. Los ángulos de las diagonales se "
            "miden desde él.",
    COLUMN_LINK: "La unión va centrada en el borde de la cartela.",
    END_GUSSET: "El contorno se cierra solo alrededor de las barras y de la unión. Con los bordes "
                "vacíos el programa da el tamaño; escríbalos para fijarlo.",
}


def full(data: dict[str, Any]) -> dict[str, Any]:
    """The data with the values of the blocks of these pages that are not given."""
    return {**data, **{name: te.block(data, name) for name in ("splice", "seat", "column")}}


def _more(value: Any) -> bool:
    try:
        return int(value or 1) > 1
    except ValueError:
        return True


def _splice_rules(data: dict[str, Any]) -> dict[str, bool]:
    s, on = te.block(data, "splice"), te.spliced(data)
    chord = data.get("chord") or {}
    plate = on and bool(s["plate"])
    bolts = plate and s["plate_joint"] != "weld"
    two = bolts and _more(s["lines"])
    out = dict.fromkeys(te.SPLICE, on)
    out.update(on=te.can_splice(data),
               web_end=on and chord.get("kind") != "tee" and chord.get("joint") == "bolts",
               **dict.fromkeys(("plate_thickness", "plate_width", "plate_grade", "plate_joint",
                                "filler_developed"), plate),
               **dict.fromkeys(("bolt_diameter", "bolt_grade", "bolt_threads", "rows", "lines",
                                "gage_heel", "end", "edge"), bolts),
               gage=two, pitch=bolts and _more(s["rows"]),
               weld=plate and not bolts, weld_length=plate and not bolts)
    return out


def _seat_rules(data: dict[str, Any]) -> dict[str, bool]:
    s = te.block(data, "seat")
    on, bolts, hung = te.role(data) == "seat", bool(s["bolts"]), s["side"] == "gusset"
    below = s["support"]
    out = dict.fromkeys(te.SEAT, on)
    out.update({k: on and bool(s["plate"]) for k in te.SEAT if k.startswith("plate_")})
    out.update({k: on and bolts for k in ("bolt_diameter", "bolt_grade", "bolt_threads", "rows",
                                          "gage", "sliding")})
    out.update(pitch=on and bolts and _more(s["rows"]), stiffeners=on and not hung, k=on,
               **dict.fromkeys(("slot", "movement", "friction"),
                               on and bolts and bool(s["sliding"])),
               **{k: on and not hung and bool(s["stiffeners"]) for k in te.SEAT
                  if k.startswith("stiffener_")},
               **dict.fromkeys(("section", "grade"), on and below != "concrete"),
               **dict.fromkeys(("turned", "cap_length", "cap_width", "cap_thickness", "cap_grade",
                                "column_weld"), on and below == "column"),
               **dict.fromkeys(("parallel", "beam_end", "beam_stiffened"), on and below == "beam"),
               **dict.fromkeys(("fc", "area_ratio"), on and below == "concrete"),
               **dict.fromkeys(("hef", "edge_end", "edge_inner", "edge_left", "edge_right",
                                "depth", "cracked", "grout"),
                               on and bolts and below == "concrete"))
    return out


def _column_rules(data: dict[str, Any]) -> dict[str, bool]:
    s, on = te.block(data, "column"), te.role(data) == "column"
    kind = s["connection"]
    shear = kind in ("plate", "angles")
    out = dict.fromkeys(te.COLUMN, on)
    out.update(backed=on and s["side"] == "web", weld=on and kind != "angles",
               **dict.fromkeys(("setback", "leh", "a"), on and shear),
               **dict.fromkeys(("bolt_diameter", "bolt_grade", "bolt_threads", "rows", "pitch",
                                "lev", "thickness", "plate_grade"), on and kind != "weld"),
               angle_leg=on and kind == "angles", gage=on and kind in ("angles", "end_plate"),
               **dict.fromkeys(("plate_width", "plate_length"), on and kind == "end_plate"))
    return out


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields of the blocks of these pages apply to ``data``."""
    return {(name, key): on for name, rules in (
        ("splice", _splice_rules(data)), ("seat", _seat_rules(data)),
        ("column", _column_rules(data))) for key, on in rules.items()}


def pages_of(role: str) -> tuple[str, ...]:
    """The pages of a support before those of its members."""
    return (SEAT_CONFIG, SEAT, SUPPORT) if role == "seat" else (COLUMN, COLUMN_LINK)
