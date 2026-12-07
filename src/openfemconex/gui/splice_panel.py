# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of a beam or column splice: data forms, loads, checks and traces.

Built on the widgets of the through-bolt connection, like the end plate and the
simple shear connection; the pages of data, the load columns, the calculation and
the help sections of each field (F1, help topic 10) are its own.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from openconex.core.materials import STEELS
from openconex.units import Kind
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QSpinBox, QWidget

from openfemconex import end_plate_project as epp
from openfemconex import splice_project as spp
from openfemconex.detailing import DETAIL_COMBO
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

__all__ = ["PAGES", "SPField", "SpliceEditor", "SpliceFemWorker"]

THICKNESS = {"thickness", "inner_thickness", "size", "flange_throat", "web_throat",
             "flange_weld", "web_weld", "weld_reinforcement", "stiffener_thickness",
             "stiffener_plate_weld", "stiffener_flange_weld", "weld_upper", "weld_lower",
             "plate_weld", "member_weld"}


@dataclass(frozen=True)
class SPField(TBField):
    maximum: int = 12
    """``int`` fields: largest value."""

    def quantity_kind(self) -> Kind:
        return Kind.THICKNESS if self.key in THICKNESS else Kind.LENGTH


FL = ("flange",)
WB = ("web",)
WD = ("weld",)
F = SPField
H_UI, H_CONF, H_PATH = "Cargas y reporte", "Configuraciones", "Cómo viaja la fuerza"
H_MEMBERS, H_FLANGE, H_WEB, H_BOLTS = "Miembros", "Cubreplacas de ala", \
    "Cubreplacas de alma", "Pernos"
H_BEARING, H_FILLERS, H_LAYOUT = "Extremos fresados", "Rellenos", "Disposición de pernos"
H_WELDED, H_WELDS = "Empalmes soldados", "Soldaduras"
H_CURVE = "Curva momento-giro"
H_SEISMIC = "Diseño sísmico"
H_END_PLATE = "Empalme con placas de extremo"
H_BUTT = "Placa de tope entre columnas"
"""Sections of help topic 10 (Spanish headings) that F1 opens for the fields."""
THREADS = (("N", "Incluida en el plano de corte (N)"), ("X", "Excluida (X)"))
ELECTRODES = (("E70XX", "E70XX"), ("E80XX", "E80XX"))
JOINTS = (("pjp", "Penetración parcial (PJP)"), ("cjp", "Penetración completa (CJP)"))
SYSTEMS = (("", "Sin diseño sísmico"), ("SFRS", "Sistema sismorresistente (§D2.5)"),
           ("SMF", "Pórtico especial a momento, SMF (§D2.5 y §E3)"))
SE = ("seismic",)
EP = ("end_plate",)
EXTENSION_STIFFENED = ("extended_4_stiffened", "extended_1_3_stiffened",
                       "extended_8_stiffened")
STIFFENER_KEYS = ("stiffener_grade", "stiffener_length", "stiffener_plate_weld",
                  "stiffener_flange_weld")
RIB_GRADES = (("", "El de la placa"), *((g, g) for g in STEELS))
BU = ("butt",)
ST = ("stiffeners",)
PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", tip="Por ejemplo: EV-1, eje C",
          help=H_UI),
    ],
    "Miembros": [
        F(("beam",), "Viga", "beam", tip="Perfiles W, M, S y HP del catálogo AISC",
          help=H_MEMBERS),
        F(("beam_grade",), "Acero de la viga", "steel", help=H_MEMBERS),
        F(("upper",), "Columna superior", "beam", help=H_MEMBERS,
          tip="Si es de menor peralte que la inferior, lleva los rellenos"),
        F(("lower",), "Columna inferior", "beam", help=H_MEMBERS),
        F(("column_grade",), "Acero de las columnas", "steel", help=H_MEMBERS),
        F(("gap",), "Separación entre extremos", help=H_PATH,
          tip="Viga: vacío = 1/2 in. Columna con extremos fresados: 0"),
        F(("finished_ends",), "Extremos fresados (apoyo por contacto)", "bool",
          help=H_BEARING, tip="La compresión pasa por contacto; las cubreplacas solo toman "
                              "la tracción neta"),
        F(("filler_developed",), "Rellenos extendidos y desarrollados (§J5.2)", "bool",
          help=H_FILLERS, tip="Sin marcar: los pernos que atraviesan rellenos de más de "
                              "1/4 in se reducen y el relleno se limita a 3/4 in"),
        F(("curve",), "Curva momento-giro con CalculiX", "bool", help=H_CURVE,
          tip="Las vigas la tienen siempre; en columnas es opcional (un modelo más al "
              "resolver)"),
    ],
    "Cubreplacas de ala": [
        F(("plate_grade",), "Acero de las cubreplacas", "steel", help=H_FLANGE),
        F(FL + ("width",), "Ancho de la cubreplaca exterior", help=H_FLANGE),
        F(FL + ("thickness",), "Espesor de la cubreplaca exterior", help=H_FLANGE),
        F(FL + ("inner_width",), "Ancho de cada cubreplaca interior",
          tip="Vacío: sin cubreplacas interiores (pernos a corte simple)", help=H_FLANGE),
        F(FL + ("inner_thickness",), "Espesor de las cubreplacas interiores", help=H_FLANGE),
        F(FL + ("rows",), "Filas de pernos a cada lado", "int", help=H_LAYOUT,
          tip="Dos pernos por fila, separados por el gramil"),
        F(FL + ("spacing",), "Paso entre filas", help=H_LAYOUT),
        F(FL + ("gage",), "Gramil", help=H_LAYOUT),
        F(FL + ("lev_member",), "Extremo del miembro a la primera fila", help=H_LAYOUT),
        F(FL + ("lev_plate",), "Última fila al extremo de la cubreplaca", help=H_LAYOUT),
    ],
    "Pernos de ala": [
        F(FL + ("bolt_diameter",), "Diámetro", help=H_BOLTS),
        F(FL + ("bolt_grade",), "Grado", "bolt", help=H_BOLTS),
        F(FL + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_BOLTS),
    ],
    "Cubreplacas de alma": [
        F(WB + ("height",), "Altura", help=H_WEB),
        F(WB + ("thickness",), "Espesor de cada placa", help=H_WEB),
        F(WB + ("rows",), "Pernos por línea", "int", help=H_LAYOUT),
        F(WB + ("spacing",), "Paso vertical", help=H_LAYOUT),
        F(WB + ("columns",), "Líneas a cada lado", "int", maximum=4, help=H_LAYOUT),
        F(WB + ("column_spacing",), "Separación entre líneas", help=H_LAYOUT),
        F(WB + ("lev_member",), "Extremo del miembro a la primera línea", help=H_LAYOUT),
        F(WB + ("leh_plate",), "Última línea al extremo de la placa", help=H_LAYOUT),
    ],
    "Pernos de alma": [
        F(WB + ("bolt_diameter",), "Diámetro", help=H_BOLTS),
        F(WB + ("bolt_grade",), "Grado", "bolt", help=H_BOLTS),
        F(WB + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_BOLTS),
    ],
    "Soldaduras": [
        F(WD + ("electrode",), "Electrodo", "choice", ELECTRODES, help=H_WELDS),
        F(WD + ("size",), "Tamaño del filete", help=H_WELDS,
          tip="Cubreplacas soldadas: filete a lo largo de los bordes de la cubreplaca"),
        F(WD + ("length",), "Longitud de cada filete longitudinal", help=H_WELDS,
          tip="Por borde de la cubreplaca, a un lado del empalme"),
        F(WD + ("transverse",), "Filete transversal en el extremo de la cubreplaca", "bool",
          help=H_WELDS),
        F(WD + ("setback",), "Extremo del miembro al inicio del filete", help=H_WELDS,
          tip="Vacío = 0: el filete empieza en el extremo del miembro"),
        F(WD + ("joint",), "Soldadura de ranura", "choice", JOINTS, help=H_WELDS),
        F(WD + ("flange_throat",), "Garganta efectiva de las alas (PJP)", help=H_WELDS,
          tip="Según la Tabla J2.1 para el proceso y el bisel"),
        F(WD + ("web_throat",), "Garganta efectiva del alma (PJP)", help=H_WELDS,
          tip="Vacío o 0: el alma no se suelda"),
        F(WD + ("access_length",), "Largo del agujero de acceso", help=H_WELDS),
        F(WD + ("access_height",), "Alto del agujero de acceso", help=H_WELDS),
    ],
    "Placas de extremo": [
        F(EP + ("layout",), "Disposición", "choice",
          tuple((k.value, v) for k, v in epp.LAYOUTS.items()), help=H_END_PLATE),
        F(EP + ("width",), "Ancho bp", help=H_END_PLATE),
        F(EP + ("thickness",), "Espesor tp de cada placa", help=H_END_PLATE),
        F(EP + ("grade",), "Acero", "steel", help=H_END_PLATE),
        F(EP + ("gage",), "Gramil g", help=H_END_PLATE),
        F(EP + ("pf",), "pf,i (cara interior del ala a la primera fila)", help=H_END_PLATE),
        F(EP + ("pb",), "pb (paso entre filas)", help=H_END_PLATE,
          tip="Disposiciones con dos o más filas dentro del ala, y entre las dos filas "
              "exteriores de la 8ES"),
        F(EP + ("pf_o",), "pf,o (cara exterior del ala a la fila exterior)",
          tip="Placas extendidas", help=H_END_PLATE),
        F(EP + ("pext",), "Extensión más allá del ala", tip="Placas extendidas",
          help=H_END_PLATE),
        F(EP + ("ps_o",), "ps,o (fila exterior al rigidizador)",
          tip="Al ras con rigidizador entre las filas", help=H_END_PLATE),
        F(EP + ("stiffener_thickness",), "Espesor del rigidizador",
          tip="Al ras con rigidizador entre las filas; en 4ES, 1/3 y 8ES el de la "
              "extensión (vacío: el espesor del alma de la viga)", help=H_END_PLATE),
        F(EP + ("stiffener_grade",), "Acero del rigidizador", "choice", RIB_GRADES,
          help=H_END_PLATE),
        F(EP + ("stiffener_length",), "Largo del rigidizador de la extensión",
          tip="Vacío: h_st/tan 30° (Guía de Diseño 39, Ec. 4-4)", help=H_END_PLATE),
        F(EP + ("stiffener_plate_weld",), "Filete del rigidizador a la placa (a cada lado)",
          tip="Vacío: CJP. Debe desarrollar la fluencia en tracción del atiezador",
          help=H_END_PLATE),
        F(EP + ("stiffener_flange_weld",), "Filete del rigidizador al ala (a cada lado)",
          tip="Vacío: CJP. Debe desarrollar la fluencia en corte del atiezador", help=H_END_PLATE),
        F(EP + ("ps",), "ps (fila al rigidizador)", tip="Al ras con rigidizador interior",
          help=H_END_PLATE),
        F(EP + ("symmetric",), "Mismo patrón en las dos alas (momento reversible)", "bool",
          tip="Sin marcar: solo dos pernos en el ala comprimida", help=H_END_PLATE),
        F(EP + ("bolt_diameter",), "Diámetro de los pernos", help=H_BOLTS),
        F(EP + ("bolt_grade",), "Grado de los pernos", "bolt", help=H_BOLTS),
        F(EP + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_BOLTS),
        F(EP + ("snug_tight",), "Ajustados sin pretensión (snug-tight)", "bool",
          tip="La fuerza de pretensión de la acción de palanca es una fracción de la de "
              "la tabla J3.1", help=H_BOLTS),
        F(EP + ("flange_weld",), "Filete de las alas a la placa",
          tip="Vacío: soldadura de penetración completa", help=H_END_PLATE),
        F(EP + ("weld_reinforcement",), "Filete de refuerzo de la CJP", help=H_END_PLATE),
        F(EP + ("web_weld",), "Filete del alma a la placa (cada lado)",
          tip="Vacío: soldadura de penetración completa", help=H_END_PLATE),
    ],
    "Placa de tope": [
        F(BU + ("thickness",), "Espesor de la placa", help=H_BUTT),
        F(BU + ("width",), "Ancho (a lo largo de las alas)", help=H_BUTT),
        F(BU + ("depth",), "Largo (a lo largo del alma)", help=H_BUTT,
          tip="Al menos el peralte de la columna mayor más sus filetes"),
        F(BU + ("grade",), "Acero de la placa", "steel", help=H_BUTT),
        F(BU + ("weld_upper",), "Filete de la columna superior (todo alrededor)", help=H_BUTT),
        F(BU + ("weld_lower",), "Filete de la columna inferior (todo alrededor)", help=H_BUTT),
    ],
    "Atiezadores": [
        F(ST + ("count",), "Atiezadores por ala", "int", help=H_BUTT,
          tip="Al menos 2: los exteriores en las puntas del ala de la columna menor"),
        F(ST + ("thickness",), "Espesor", help=H_BUTT,
          tip="Guía de Diseño 39 Ec. 3-36: al menos t_f F_y,col / F_y,st"),
        F(ST + ("grade",), "Acero", "choice", RIB_GRADES, help=H_BUTT),
        F(ST + ("height",), "Alto h_st desde el ala", "text", help=H_BUTT,
          tip="Vacío: hasta la cara exterior del ala de la columna mayor"),
        F(ST + ("length",), "Largo L_st a lo largo de la columna", "text", help=H_BUTT,
          tip="Vacío: h_st/tan 30° (Guía de Diseño 39, Ec. 4-4)"),
        F(ST + ("plate_weld",), "Filete a la placa (a cada lado)", "text", help=H_BUTT,
          tip="Vacío: CJP. Debe desarrollar la fluencia en tracción del atiezador"),
        F(ST + ("member_weld",), "Filete al ala (a cada lado)", "text", help=H_BUTT,
          tip="Vacío: CJP. Debe desarrollar la fluencia en corte del atiezador"),
    ],
    "Diseño sísmico": [
        F(SE + ("system",), "Diseño sísmico (AISC 341-22)", "choice", SYSTEMS, help=H_SEISMIC,
          tip="Agrega las combinaciones de capacidad y los requisitos de AISC 341"),
        F(SE + ("Ry",), "R_y del acero del miembro", "float", help=H_SEISMIC,
          tip="0: el de la Tabla A3.2 de AISC 341 para el acero elegido"),
        F(SE + ("splice_height",), "Empalme sobre la conexión viga-columna inferior",
          "text", help=H_SEISMIC, tip="§D2.5a: 4 ft (1.2 m) o más; vacío: no se verifica"),
        F(SE + ("clear_height",), "Altura libre de la columna entre conexiones", "text",
          help=H_SEISMIC, tip="Si es menor que 8 ft, el empalme va a la mitad de ella"),
        F(SE + ("story_height",), "Altura del piso H", "text", help=H_SEISMIC,
          tip="Cortante requerido Mpc/H (§D2.5c) y ΣMpc/H (§E3.6g)"),
        F(SE + ("distance",), "Cara de la columna al empalme", "text", help=H_SEISMIC,
          tip="Vigas de SMF: el empalme debe quedar fuera de la zona protegida"),
        F(SE + ("protected",), "Largo de la zona protegida", "text", help=H_SEISMIC,
          tip="Desde la cara de la columna, según la conexión precalificada; vacío: 1.5 d"),
        F(SE + ("expected",), "Diseñar para la resistencia esperada R_y F_y Z_x", "bool",
          help=H_SEISMIC, tip="Vigas de SMF: agrega esa combinación de capacidad"),
    ],
}
NOTES = {
    "Miembros": "El empalme de viga une dos tramos del mismo perfil; el de columna, dos "
                "perfiles de la misma serie: los rellenos completan la mitad de la "
                "diferencia de peralte en cada ala.",
    "Cubreplacas de ala": "Las mismas cubreplacas y pernos en las dos alas y a los dos lados "
                          "del empalme. Las distancias se miden como en el esquema de la "
                          "ayuda (F1).",
    "Cubreplacas de alma": "Una placa a cada lado del alma, pernos a doble corte. En vigas "
                           "son obligatorias; en columnas toman el cortante del eje fuerte.",
    "Placas de extremo": "Una placa soldada al extremo de cada tramo y las dos pernadas entre "
                         "sí (Guía de Diseño 16). El electrodo está en Soldaduras.",
    "Placa de tope": "Placa entre dos columnas de distinto peralte, cada una soldada a ella "
                     "con filete todo alrededor. El ala de la columna menor apoya sobre la "
                     "placa en voladizo hasta el ala de la mayor. El electrodo está en "
                     "Soldaduras.",
    "Atiezadores": "Cartelas sobre la columna menor, soldadas a sus alas y a la placa: la "
                   "placa trabaja entre ellas (líneas de fluencia, interpretación del "
                   "programa).",
    "Diseño sísmico": "AISC 341-22: las combinaciones de capacidad se calculan como las demás; las "
               "combinaciones con la carga sísmica amplificada (Ω0) se agregan en Cargas.",
    "Soldaduras": "Solo se habilitan los datos de la configuración elegida: filetes de las "
                  "cubreplacas soldadas, soldaduras de ranura de las columnas o agujeros de "
                  "acceso de la viga CJP.",
}
WEB_DEFAULT = copy.deepcopy(spp.COLUMN_TEMPLATE["web"])


class SPForm(TBForm):
    TOGGLES = {"Cubreplacas de alma": ("web", "Lleva cubreplacas de alma", WEB_DEFAULT),
               "Atiezadores": ("stiffeners", "Lleva atiezadores (cartelas)", spp.STIFFENERS)}
    NOTES = NOTES
    HELP_TOPIC = "10"
    SECTIONS = {"Identificación": H_UI, "Miembros": H_MEMBERS,
                "Cubreplacas de ala": H_FLANGE, "Pernos de ala": H_BOLTS,
                "Cubreplacas de alma": H_WEB, "Pernos de alma": H_BOLTS,
                "Soldaduras": H_WELDS, "Placas de extremo": H_END_PLATE,
                "Placa de tope": H_BUTT, "Atiezadores": H_BUTT,
                "Diseño sísmico": H_SEISMIC}

    def _make(self, f: TBField) -> QWidget:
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
        finally:
            self._loading = False

    def _enable(self, data: dict[str, Any]) -> None:
        beam = (data.get("member") or "beam") == "beam"
        web = spp.has_web(data)
        groups = spp.uses(data)
        plates, bolts = "flange_plates" in groups, "flange_bolts" in groups
        fillet, groove = "fillet" in groups, "groove" in groups
        pjp = groove and (_get(data, WD + ("joint",)) or "pjp") == "pjp"
        inner = bool(str(_get(data, FL + ("inner_width",)) or "").strip())
        cjp_beam = "access" in groups
        end_plate = "end_plate" in groups
        butt = "butt" in groups
        ribs = spp.stiffened(data)
        layout = str(_get(data, EP + ("layout",)) or "")
        extended = layout.startswith("extended")
        system = _get(data, SE + ("system",)) or ""
        seismic, smf = bool(system), system == "SMF"
        rules = {
            ("beam",): beam, ("beam_grade",): beam, ("upper",): not beam,
            ("lower",): not beam, ("column_grade",): not beam,
            ("gap",): not cjp_beam and not end_plate and not butt,
            ("finished_ends",): not beam, ("curve",): not beam,
            ("filler_developed",): not beam and bolts,
            ("plate_grade",): plates or web,
            **{f.path: plates for f in PAGES["Cubreplacas de ala"]
               if f.path != ("plate_grade",)},
            **{f.path: bolts for f in PAGES["Cubreplacas de ala"][5:]},
            **{f.path: bolts for f in PAGES["Pernos de ala"]},
            FL + ("inner_width",): "inner" in groups,
            FL + ("inner_thickness",): "inner" in groups and inner,
            **{f.path: web for f in PAGES["Cubreplacas de alma"] + PAGES["Pernos de alma"]},
            WB + ("column_spacing",): web and int(_get(data, WB + ("columns",)) or 1) > 1,
            WD + ("electrode",): fillet or groove or end_plate or butt,
            **{f.path: butt for f in PAGES["Placa de tope"]},
            **{f.path: ribs for f in PAGES["Atiezadores"]},
            **{f.path: end_plate for f in PAGES["Placas de extremo"]},
            EP + ("pf_o",): end_plate and extended, EP + ("pext",): end_plate and extended,
            EP + ("pb",): end_plate and layout not in ("flush_2", "extended_4",
                                                       "extended_4_stiffened"),
            EP + ("ps_o",): end_plate and layout == "flush_4_stiffened_between",
            EP + ("stiffener_thickness",): end_plate and layout in (
                "flush_4_stiffened_between", *EXTENSION_STIFFENED),
            **{EP + (k,): end_plate and layout in EXTENSION_STIFFENED
               for k in STIFFENER_KEYS},
            EP + ("ps",): end_plate and layout == "flush_4_stiffened_inside",
            EP + ("weld_reinforcement",): end_plate and not _get(data, EP + ("flange_weld",)),
            **{WD + (k,): fillet for k in ("size", "length", "transverse", "setback")},
            WD + ("joint",): groove,
            WD + ("flange_throat",): pjp, WD + ("web_throat",): pjp,
            WD + ("access_length",): cjp_beam, WD + ("access_height",): cjp_beam,
            **{SE + (k,): seismic for k in ("Ry", "splice_height", "story_height")},
            SE + ("splice_height",): seismic and not beam,
            SE + ("clear_height",): seismic and not beam,
            SE + ("story_height",): seismic and not beam,
            SE + ("distance",): smf and beam, SE + ("protected",): smf and beam,
            SE + ("expected",): smf and beam,
        }
        for path, on in rules.items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)
        if self.toggle is not None:
            if self.block == "stiffeners":
                self.toggle.setEnabled(butt)
            else:
                self.toggle.setEnabled(not beam)  # beams: always (or never, CJP) web plates


class SpliceLoads(ThroughBoltLoads):
    """Cases and combinations of the splice being edited (LRFD or ASD)."""

    columns = (CaseColumn("V", "V"), CaseColumn("M", "M", Kind.MOMENT), CaseColumn("P", "P"),
               CaseColumn("Vw", "Vw"), CaseColumn("Mw", "Mw", Kind.MOMENT))
    methods = spp.METHODS
    result_heads = ("V", "M", "P", "Vw", "Mw")

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        out = []
        for c in spp.combinations(data, self.units):
            values = [(getattr(c, k), Kind.MOMENT if k.startswith("M") else Kind.FORCE)
                      for k in self.result_heads]
            out.append((combos[c.name], values))
        return out

    def hidden(self) -> set[str]:
        return {"Vw", "Mw"} if (self.editor.data.get("member") or "beam") == "beam" else set()


class SPLoadsPanel(TBLoadsPanel):
    """The Loads tab of a splice."""

    def __init__(self, editor: SpliceEditor) -> None:
        super(TBLoadsPanel, self).__init__(SpliceLoads(editor), intro=(
            "Casos de carga de servicio en la sección del empalme: las combinaciones ASCE 7 "
            "(LRFD o ASD) se generan de sus tipos y se pueden editar o agregar propias. V y M "
            "son el cortante y el momento del eje fuerte, P la axial positiva en compresión; "
            "en columnas, Vw y Mw son el cortante y el momento del eje débil. Un número sin "
            "unidad se toma en "
            "las unidades del proyecto."))
        self.result_heads_hidden()

    def result_heads_hidden(self) -> None:
        beam = (self.source.editor.data.get("member") or "beam") == "beam"
        heads = [self.combos.horizontalHeaderItem(i).text()
                 for i in range(self.combos.columnCount())]
        for i, head in enumerate(heads):
            if head in ("Vw", "Mw"):
                self.combos.setColumnHidden(i, beam)


class SpliceEditor(ThroughBoltEditor):
    """The widgets of the splice selected in the project tree."""

    PAGES = PAGES
    FORM = SPForm
    LOADS = SPLoadsPanel

    def __init__(self, state) -> None:
        super().__init__(state)
        self.detailing: list = []
        self.seismic: list = []
        self.curve = None
        """Moment-rotation curve (splice_fem.SpliceCurve) of the last solution."""

    def wants_curve(self) -> bool:
        """Beams always get the moment-rotation curve; columns when it is ticked."""
        return spp.wants_curve(self.data)

    def set_curve(self, curve) -> None:
        self.curve = curve
        self.results_changed.emit()

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def connection(self):
        return spp.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return spp.combinations(self.data, self.state.units)

    def run(self) -> list:
        self.curve = None
        res = spp.run(self.data, self.state.units)
        self.detailing, self.seismic = res.detailing, res.seismic
        out = list(res.combos)
        if res.detailing:  # welded splices without bolts have no layout block
            out.insert(0, spp.ComboResult(spp.Combination(DETAIL_COMBO), res.detailing))
        if res.seismic:
            out.append(spp.ComboResult(spp.Combination(spp.SEISMIC_COMBO), res.seismic))
        return out

    def splice_results(self) -> spp.SpliceResults:
        combos = [r for r in self.results
                  if r.combo.name not in (DETAIL_COMBO, spp.SEISMIC_COMBO)]
        return spp.SpliceResults(combos, self.detailing, self.curve, self.seismic)

    def _report_args(self) -> tuple:
        return (self.data, self.splice_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return spp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                               picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return spp.report_docx(path, figure_dir, *self._report_args(),
                               figures=self.help_dir(), picture=picture,
                               fem_figures=fem_figures)

    def summary(self) -> str:
        return spp.summary(self.data)

    @staticmethod
    def new(name: str) -> dict[str, Any]:
        return copy.deepcopy(spp.new_connection(name))


class SpliceFemWorker(FemWorker):
    """The CalculiX runs of a splice: the ticked combinations and, when asked for
    (always for beams), the moment-rotation curve alongside them."""

    curve_done = Signal(object)
    curve_failed = Signal(str)

    def __init__(self, conn, combos: list, out, edition, *, curve: bool = True,
                 **kwargs) -> None:
        from openfemconex import splice_fem

        super().__init__(conn, combos, out, edition, solver=splice_fem.solve_combination,
                         extra_runs=1 if curve else 0, **kwargs)
        self.curve = curve

    def extra_tasks(self) -> list:
        return [self._curve] if self.curve else []

    def _curve(self) -> None:
        from openfemconex import splice_fem
        from openfemconex.runner import CcxCancelled

        try:
            curve = splice_fem.moment_rotation(
                self.conn, self.out, ccx=self.ccx, threads=self.threads, cancel=self.cancel,
                fast=self.fast, settings=self.settings,
                started=lambda name, sta: self.started_combo.emit(name, str(sta)),
                progress=lambda text: self.stage.emit(f"{splice_fem.CURVE}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curve_failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.curve_done.emit(curve)
