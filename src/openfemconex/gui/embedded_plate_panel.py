# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the embedded plate: data forms, loads, checks and traces.

Built on the widgets of the other connections; the pages of data (shear tab, embedded
plate, studs, concrete and reinforcement), the load columns and the help sections of each
field (F1, help topic 18) are its own.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from openconex.units import Kind

from openfemconex import embedded_plate_project as epp
from openfemconex import embedded_plate_seismic as eps
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.bracing_panel import ELECTRODES, ARField, ARForm
from openfemconex.gui.loads import CaseColumn
from openfemconex.gui.through_bolt_panel import (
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

__all__ = ["NOTES", "PAGES", "EmbeddedPlateEditor", "PEForm", "enabled", "pages_used"]

STRESS = {"fc", "fy", "Fu", "Fy"}


@dataclass(frozen=True)
class PEField(ARField):
    def quantity_kind(self) -> Kind:
        if self.key in STRESS:
            return Kind.STRESS
        if self.key in ("axial", "Vmax", "Pmax"):
            return Kind.FORCE
        if self.key == "weld" or (self.key == "thickness" and self.path[0] != "member"):
            return Kind.THICKNESS
        return Kind.LENGTH


F = PEField
H_UI, H_CONFIG, H_TAB = "Cargas y reporte", "Configuraciones", "Placa simple"
H_PLATE, H_STUDS, H_MEMBER = "Placa embebida", "Pernos de cabeza", "Muro o columna"
H_TENSION, H_SHEAR = "Roturas del concreto a tracción", "Roturas del concreto a corte"
H_TOLERANCE, H_BARS, H_FLEXURE = "Tolerancia de colocación", "Refuerzo de anclaje", \
    "Flexión del muro o la columna"
H_ROTATION, H_QUAKE = "Giro y curva momento-giro", "Diseño sísmico"
"""Sections of help topic 18 (Spanish headings) that F1 opens for the fields."""
PL, BO, BE, CO = ("plate",), ("bolts",), ("beam_end",), ("beam_end", "cope")
EM, ST, MB = ("embedded",), ("studs",), ("member",)
VB, TB, HP, RO = ("bars",), ("tension_bars",), ("hairpins",), ("rotation",)
SI = ("seismic",)

SHAPES, TAB, BOLTS, PLATE = "Viga y configuración", "Placa simple", "Pernos de la viga", \
    "Placa embebida"
STUDS, MEMBER, BARS, ANCHOR = "Pernos de cabeza", "Concreto", "Barras del muro o columna", \
    "Refuerzo de anclaje"
QUAKE = "Sismo"
PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", help=H_UI,
          tip="Por ejemplo: PE-1, muro eje 3"),
    ],
    SHAPES: [
        F(("configuration",), "Placa simple", "choice", tuple(epp.CONFIGURATIONS.items()),
          help=H_CONFIG, tip="Convencional: una línea de pernos con a ≤ 3½ in. Extendida: una o "
                             "dos líneas más lejos del concreto"),
        F(("beam",), "Viga", "beam", help=H_TAB),
        F(("beam_grade",), "Acero de la viga", "steel", help=H_TAB),
        F(BE + ("setback",), "Separación de la viga al concreto", help=H_TAB),
        F(CO + ("length",), "Largo del destaje c", help=H_TAB,
          tip="Vacío: viga sin destaje"),
        F(CO + ("top",), "Destaje: profundidad arriba dc", help=H_TAB),
        F(CO + ("bottom",), "Destaje: profundidad abajo", help=H_TAB,
          tip="Vacío: sin destaje abajo"),
    ],
    TAB: [
        F(PL + ("thickness",), "Espesor tp", help=H_TAB),
        F(PL + ("length",), "Largo de la placa", help=H_TAB),
        F(PL + ("grade",), "Acero", "steel", help=H_TAB),
        F(PL + ("a",), "a (cara del concreto a la primera línea de pernos)", help=H_TAB,
          tip="Es la palanca del momento V·a que llega a los pernos de cabeza"),
        F(PL + ("lev",), "lev (perno extremo al borde superior e inferior)", help=H_TAB),
        F(PL + ("leh",), "leh (última línea de pernos al extremo de la placa)", help=H_TAB),
        F(PL + ("lines",), "Líneas de pernos", "choice", ((1, "Una"), (2, "Dos")), help=H_TAB,
          tip="Solo placa extendida"),
        F(PL + ("gage",), "Gramil entre líneas", help=H_TAB,
          tip="Placa extendida con dos líneas"),
        F(PL + ("weld",), "Filete a ambos lados de la placa", help=H_TAB,
          tip="Al menos 5tp/8 para que la placa fluya antes que la soldadura"),
        F(("electrode",), "Electrodo", "choice", ELECTRODES, help=H_TAB),
    ],
    BOLTS: [
        F(BO + ("diameter",), "Diámetro", help=H_TAB),
        F(BO + ("grade",), "Grado", "bolt", help=H_TAB),
        F(BO + ("threads",), "Rosca", "choice",
          (("N", "Incluida en el plano de corte (N)"), ("X", "Excluida (X)")), help=H_TAB),
        F(BO + ("hole",), "Agujero en la placa", "choice",
          (("STD", "Estándar (STD)"), ("SSL", "Ranura corta horizontal (SSL)")), help=H_TAB),
        F(BO + ("rows",), "Número de pernos por línea", "int", help=H_TAB, minimum=2),
        F(BO + ("spacing",), "Separación s", help=H_TAB),
        F(BO + ("top",), "Primer perno desde el tope de la viga", help=H_TAB),
        F(("deformation_considered",), "Deformación en el agujero considerada", "bool",
          help=H_TAB, tip="Aplastamiento 2.4dtFu (marcado) o 3.0dtFu (§J3.11)"),
    ],
    PLATE: [
        F(EM + ("width",), "Ancho", help=H_PLATE),
        F(EM + ("height",), "Alto", help=H_PLATE),
        F(EM + ("thickness",), "Espesor", help=H_PLATE),
        F(EM + ("grade",), "Acero", "steel", help=H_PLATE),
        F(EM + ("tab_x",), "Placa simple: a la derecha del centro", help=H_PLATE,
          tip="Posición de diseño, vista desde la viga; negativo: a la izquierda"),
        F(EM + ("tab_y",), "Placa simple: arriba del centro", help=H_PLATE,
          tip="Del centro de la placa embebida al centro de la placa simple"),
        F(EM + ("tolerance_x",), "Tolerancia de colocación horizontal ±", help=H_TOLERANCE,
          tip="Vacío: 1 in"),
        F(EM + ("tolerance_y",), "Tolerancia de colocación vertical ±", help=H_TOLERANCE,
          tip="Vacío: 1 in"),
        F(EM + ("projection",), "Franja que apoya en el concreto", help=H_PLATE,
          tip="Alrededor de la placa simple. Vacío: dos veces el espesor de la placa embebida"),
    ],
    STUDS: [
        F(ST + ("diameter",), "Diámetro", help=H_STUDS,
          tip="Estándar: 3/8, 1/2, 5/8, 3/4, 7/8 o 1 in"),
        F(ST + ("length",), "Largo nominal, antes de soldar", help=H_STUDS,
          tip="El programa descuenta lo que se funde al soldar"),
        F(ST + ("cols",), "Columnas de pernos", "int", help=H_STUDS),
        F(ST + ("rows",), "Filas de pernos", "int", help=H_STUDS),
        F(ST + ("gage",), "Separación horizontal", help=H_STUDS, tip="Al menos 4 diámetros"),
        F(ST + ("pitch",), "Separación vertical", help=H_STUDS, tip="Al menos 4 diámetros"),
        F(ST + ("perimeter",), "Solo en el contorno", "bool", help=H_STUDS,
          tip="Sin los pernos interiores"),
        F(ST + ("Fu",), "F_u de los pernos", help=H_STUDS, tip="Tipo B: 65 ksi"),
        F(ST + ("Fy",), "F_y de los pernos", help=H_STUDS, tip="Tipo B: 51 ksi"),
    ],
    MEMBER: [
        F(MB + ("kind",), "Elemento", "choice", tuple(epp.MEMBERS.items()), help=H_MEMBER),
        F(MB + ("thickness",), "Espesor en la dirección de los pernos", help=H_MEMBER),
        F(MB + ("width",), "Ancho de la columna", help=H_MEMBER, tip="De la cara con la placa"),
        F(MB + ("offset",), "Placa: a la derecha del eje de la columna", help=H_MEMBER,
          tip="Centro de la placa embebida, visto desde la viga; negativo: a la izquierda"),
        F(MB + ("left",), "Borde izquierdo desde el centro de la placa", help=H_MEMBER,
          tip="Vacío: el muro sigue lejos"),
        F(MB + ("right",), "Borde derecho desde el centro de la placa", help=H_MEMBER,
          tip="Vacío: el muro sigue lejos"),
        F(MB + ("top",), "Borde superior desde el centro de la placa", help=H_MEMBER,
          tip="Vacío: el elemento continúa"),
        F(MB + ("bottom",), "Borde inferior desde el centro de la placa", help=H_SHEAR,
          tip="Vacío: el elemento continúa. El corte de la viga empuja hacia este borde"),
        F(MB + ("fc",), "f'c", help=H_MEMBER),
        F(MB + ("cover",), "Recubrimiento libre", help=H_MEMBER),
        F(MB + ("cracked",), "Concreto fisurado", "bool", help=H_TENSION,
          tip="Sin marcar solo si el análisis muestra que no se fisura en servicio"),
        F(MB + ("lightweight",), "Tipo de concreto", "choice", tuple(epp.CONCRETES.items()),
          help=H_MEMBER),
        F(MB + ("supplementary",), "Refuerzo suplementario", "bool", help=H_TENSION,
          tip="Amarra el posible cono de rotura: φ = 0.75 en vez de 0.70"),
        F(MB + ("edge_reinforcement",), "Refuerzo de borde", "choice",
          tuple(epp.EDGE_REINFORCEMENT.items()), help=H_SHEAR,
          tip="Entre los pernos y el borde, en concreto fisurado"),
        F(MB + ("corner_reinforcement",), "Refuerzo en las esquinas", "bool", help=H_SHEAR,
          tip="Deja usar el coeficiente de pernos soldados cerca de una esquina"),
    ],
    BARS: [
        F(VB + ("use",), "Verificar la flexión del elemento", "bool", help=H_FLEXURE),
        F(VB + ("diameter",), "Barras verticales, diámetro", help=H_FLEXURE),
        F(VB + ("spacing",), "Barras verticales, separación", help=H_FLEXURE,
          tip="Iguales en las dos caras"),
        F(VB + ("axis",), "De la cara al eje de las barras", help=H_FLEXURE),
        F(VB + ("fy",), "f_y", help=H_FLEXURE),
        F(VB + ("axial",), "Carga axial mayorada (compresión +)", help=H_FLEXURE,
          tip="En un muro, la de la franja que trabaja con la conexión"),
        F(VB + ("share",), "α: parte del momento a un lado", "name", help=H_FLEXURE,
          tip="0.5 con igual rigidez arriba y abajo; 1.0 es lo más desfavorable"),
    ],
    ANCHOR: [
        F(TB + ("use",), "Tracción: barras junto a los pernos", "bool", help=H_BARS,
          tip="Reemplazan la rotura del concreto a tracción"),
        F(TB + ("diameter",), "Tracción: diámetro", help=H_BARS),
        F(TB + ("legs",), "Tracción: ramas por perno", "int", help=H_BARS),
        F(TB + ("distance",), "Tracción: del perno a la rama", help=H_BARS,
          tip="No más de 0.5 h_ef"),
        F(TB + ("cover",), "Tracción: recubrimiento en la cara de la placa", help=H_BARS),
        F(TB + ("straight",), "Tracción: largo recto más allá de la rotura", help=H_BARS),
        F(TB + ("spacing",), "Tracción: separación entre barras", help=H_BARS),
        F(TB + ("side_cover",), "Tracción: recubrimiento lateral", help=H_BARS),
        F(TB + ("tied",), "Tracción: gancho dentro de estribos", "bool", help=H_BARS),
        F(TB + ("in_core",), "Tracción: dentro del núcleo de la columna", "bool", help=H_BARS),
        F(TB + ("fy",), "Tracción: f_y", help=H_BARS),
        F(HP + ("use",), "Corte: horquillas hacia el borde", "bool", help=H_BARS,
          tip="Reemplazan la rotura del concreto hacia el borde superior o inferior"),
        F(HP + ("diameter",), "Corte: diámetro", help=H_BARS),
        F(HP + ("legs",), "Corte: ramas en total", "int", help=H_BARS),
        F(HP + ("straight",), "Corte: largo recto más allá de la rotura", help=H_BARS),
        F(HP + ("axis",), "Corte: recubrimiento al eje o media separación", help=H_BARS,
          tip="El menor de los dos"),
        F(HP + ("fy",), "Corte: f_y", help=H_BARS),
    ],
    "Giro": [
        F(RO + ("span",), "Luz de la viga L", help=H_ROTATION,
          tip="Para el giro de su extremo con la reacción mayor"),
        F(RO + ("target",), "Giro objetivo", "name", help=H_ROTATION,
          tip="En rad (0.03) o en porcentaje (3 %)"),
        F(RO + ("drift_check",), "Revisar deriva de piso", "bool", help=H_ROTATION),
        F(RO + ("drift",), "Deriva de diseño Δ/h", "name", help=H_ROTATION,
          tip="En rad (0.02) o en porcentaje (2 %)"),
    ],
    QUAKE: [
        F(SI + ("use",), "Categoría de diseño sísmico C a F", "bool", help=H_QUAKE,
          tip="Aplica ACI 318-19 §17.10. Necesita un caso de carga de tipo E"),
        F(SI + ("option",), "Cómo se protegen los anclajes", "choice", tuple(eps.OPTIONS.items()),
          help=H_QUAKE),
        F(SI + ("Ry",), "R_y de la placa simple", "name", help=H_QUAKE,
          tip="AISC 341, Tabla A3.2. ASTM A572 Gr. 50: 1.1; ASTM A36: 1.3"),
        F(SI + ("Vmax",), "Reacción máxima que entrega la viga", help=H_QUAKE,
          tip="Mayorada, en los pernos de la placa simple"),
        F(SI + ("Pmax",), "Axial máxima que entrega la viga", help=H_QUAKE,
          tip="Vacío: la de cada combinación"),
    ],
}
NOTES = {
    TAB: "La reacción de la viga actúa en estos pernos: una distancia a menor baja la tracción de "
         "los pernos de cabeza.",
    PLATE: "Vista desde la viga. Las verificaciones usan la peor posición de la placa dentro de "
           "la tolerancia de colocación.",
    STUDS: "Pernos con cabeza de AWS D1.1, tipo B, soldados a la cara posterior de la placa.",
    MEMBER: "Un borde que no se da se toma lejos: no limita la resistencia.",
    BARS: "El momento de la conexión se reparte arriba y abajo de la placa; f'c y el espesor son "
          "los de la página Concreto.",
    QUAKE: "Las combinaciones con Ω0 se agregan en Cargas. El programa revisa en cada combinación "
           "si el sismo da más del 20 % de la tracción o del corte.",
    ANCHOR: "Barras que cosen el cono de rotura y se anclan a los dos lados.",
}


class PEForm(ARForm):
    NOTES = NOTES
    HELP_TOPIC = "18"
    SECTIONS = {"Identificación": H_UI, SHAPES: H_CONFIG, TAB: H_TAB, BOLTS: H_TAB,
                PLATE: H_PLATE, STUDS: H_STUDS, MEMBER: H_MEMBER, BARS: H_FLEXURE,
                ANCHOR: H_BARS, QUAKE: H_QUAKE}

    def _commit(self, f: TBField, value: Any) -> None:
        if self._loading or _get(self.editor.data, f.path) == value:
            return
        if f.path == CO + ("length",) and not str(value).strip():
            self.editor.update(CO, None)  # no cope
            return
        TBForm._commit(self, f, value)

    def _enable(self, data: dict[str, Any]) -> None:
        for path, on in enabled(data).items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields apply to ``data``."""
    extended = data.get("configuration") == "extended"
    column = epp.is_column(data)
    cope = bool(_get(data, CO))
    out = {
        PL + ("lines",): extended,
        PL + ("gage",): extended and int(_get(data, PL + ("lines",)) or 1) == 2,
        CO + ("top",): cope, CO + ("bottom",): cope,
        ST + ("gage",): int(_get(data, ST + ("cols",)) or 1) > 1,
        ST + ("pitch",): int(_get(data, ST + ("rows",)) or 1) > 1,
        MB + ("width",): column, MB + ("offset",): column,
        MB + ("left",): not column, MB + ("right",): not column,
    }
    out[RO + ("drift",)] = bool(_get(data, RO + ("drift_check",)))
    quake = epp.used(data, "seismic")
    choice = _get(data, SI + ("option",)) or "overstrength"
    out[SI + ("option",)] = quake
    out[SI + ("Ry",)] = quake and choice == "yield"
    out[SI + ("Vmax",)] = out[SI + ("Pmax",)] = quake and choice == "maximum"
    for page in (BARS, ANCHOR):
        out.update({f.path: epp.used(data, f.path[0]) for f in PAGES[page] if f.key != "use"})
    return out


def pages_used(data: dict[str, Any]) -> list[str]:
    """Geometry pages, in ribbon order."""
    return [name for name in PAGES if name != "Identificación"]


class EmbeddedPlateLoads(ThroughBoltLoads):
    """Cases and combinations of the embedded plate being edited (LRFD)."""

    columns = (CaseColumn("V", "V"), CaseColumn("P", "P"))
    methods = epp.METHODS
    result_heads = epp.CASE_KEYS

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        return [(combos[c.base or c.name].model_copy(update={"name": c.name}),
                 [(c.V, Kind.FORCE), (c.P, Kind.FORCE)])
                for c in epp.combinations(data, self.units)]

    def hidden(self) -> set[str]:
        return set()


class PELoadsPanel(TBLoadsPanel):
    """The Loads tab of an embedded plate."""

    def __init__(self, editor: EmbeddedPlateEditor) -> None:
        super(TBLoadsPanel, self).__init__(EmbeddedPlateLoads(editor), intro=(
            "Casos de carga de servicio de la viga en los pernos de la placa simple: V es la "
            "reacción vertical, positiva hacia abajo, y P la carga axial, positiva en compresión "
            "(negativa: la viga tira de la placa). El momento V·a lo agrega el programa. Las "
            "combinaciones ASCE 7 se generan de los tipos y son LRFD, porque ACI 318 es un código "
            "de resistencia. Un número sin unidad se toma en las unidades del proyecto."))

    def result_heads_hidden(self) -> None:
        """Both forces always apply."""


class EmbeddedPlateEditor(ThroughBoltEditor):
    """The widgets of the embedded plate selected in the project tree."""

    PAGES = PAGES
    FORM = PEForm
    LOADS = PELoadsPanel

    def __init__(self, state) -> None:
        super().__init__(state)
        self.detailing: list = []
        self.blocked = ""
        self.rotation = None
        self.curve = None
        """The moment-rotation curve (``shear_tab_fem.ShearTabCurve``) once solved."""

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    def connection(self) -> epp.Embedded:
        return epp.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return epp.combinations(self.data, self.state.units)

    def run(self) -> list:
        self.curve = None
        res = epp.run(self.data, self.state.units)
        self.detailing, self.blocked, self.rotation = res.detailing, res.blocked, res.rotation
        return [epp.ComboResult(epp.Combination(DETAIL_COMBO), res.detailing), *res.combos]

    def embedded_results(self) -> epp.EmbeddedResults:
        return epp.EmbeddedResults(
            [r for r in self.results if r.combo.name not in (DETAIL_COMBO, CURVE)],
            self.detailing, self.blocked, self.rotation, self.curve)

    def set_curve(self, curve) -> None:
        """Keep the curve and put its checks (rotation capacity, stiffness) in the table."""
        from openfemconex.shear_tab_fem import curve_checks

        self.curve = curve
        self.results = [r for r in self.results if r.combo.name != CURVE]
        if curve is not None:
            self.results.append(epp.ComboResult(epp.Combination(CURVE), curve_checks(curve)))
        self._fill_checks()
        self.results_changed.emit()

    def status(self) -> tuple[str, str]:
        text, color = super().status()
        if not self.results or self.stale or self.error:
            return text, color
        if self.blocked:
            return tr("Disposición de pernos no construible: {error}",
                      error=self.blocked), "#d03040"
        worst = epp.governing([c for r in self.results for c in r.all_checks])
        if worst is not None and color in ("#2e9e4f", "#d03040"):
            text = tr("Cumple" if self.embedded_results().ok else "No cumple") + ". " + tr(
                "Gobierna: {check}, ratio {ratio} ({combo})", check=check_title(worst),
                ratio=f"{worst.ratio:.2f}", combo=combo_text(worst.combo))
        return text, color

    def _report_args(self) -> tuple:
        return (self.data, self.embedded_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return epp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                               picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return epp.report_docx(path, figure_dir, *self._report_args(), figures=self.help_dir(),
                               picture=picture, fem_figures=fem_figures)

    def summary(self) -> str:
        return epp.summary(self.data)
