# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the free joint: list of bars, ordered list of operations, loads by bar, results.

Each list has its rows on top and the form of the selected row below. The forms are described
with :class:`RowField`; a field can depend on the value of others (``when``). F1 opens the section
of help topic 22 given in ``help``.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial
from typing import Any

from openconex.core.loads import LoadCombination, Method
from openconex.core.materials import BOLTS, STEELS
from openconex.report.builder import fmt
from openconex.units import Kind, parse
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from openfemconex import free_joint_project as fj
from openfemconex import free_joint_report
from openfemconex import free_joint_seismic as seismic
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.free_joint import resolve
from openfemconex.free_joint.shapes import (
    FAMILIES,
    GRADES,
    OWN,
    family_of,
    labels,
    own_label,
    own_like,
    own_sizes,
)
from openfemconex.free_joint_checks import layout
from openfemconex.free_joint_curves import curve_keys, curve_title, solve_curve
from openfemconex.free_joint_seismic import BEAMS, BRACES, COLUMNS
from openfemconex.gui.bracing_panel import ELECTRODES, THREADS, ARField, ARForm
from openfemconex.gui.loads import CaseColumn
from openfemconex.gui.through_bolt_panel import (
    FemWorker,
    TBLoadsPanel,
    ThroughBoltEditor,
    ThroughBoltLoads,
)
from openfemconex.i18n import tr
from openfemconex.own_sections import NAMES, SIZES, TIPS
from openfemconex.report import check_title, combo_text
from openfemconex.units import with_unit
from openfemconex.verdict import passes, worst

__all__ = ["MEMBER_FIELDS", "OPERATION_FIELDS", "FLFemWorker", "FreeJointEditor",
           "RowField", "RowForm", "RowsPage"]

HELP_TOPIC = "22"
H_IDEA, H_BARS, H_OPS = "Cómo se arma un nudo", "Barras", "Operaciones"
H_CUT, H_PLATE, H_PLACE = "Corte", "Placa", "Posición y orientación"
H_COPE, H_CURVES = "Recorte en el extremo", "Curvas"
H_RBS, H_TAPER = "Sección reducida", "Altura variable"
H_SLOT, H_SHAPE = "Ranura en un tubo", "Trozo de perfil"
H_CROSS = "Cruce de tubo y placa"
H_END, H_BOLTS, H_WELD, H_LOADS = "Placa de extremo", "Pernos", "Soldadura", "Cargas"
H_CONCRETE, H_ANCHORS, H_LUG = "Concreto", "Anclas en el concreto", "Llave de cortante"
H_SEISMIC = "Diseño sísmico"
"""Sections of help topic 22 (Spanish headings) that F1 opens for the fields."""
BARS, OPERATIONS = "Barras", "Operaciones"
SECTION_TIP = ("W, T (WT, MT, ST), canal (C, MC), ángulo (L), ángulo doble (2L), HSS o tubo "
               "(Pipe). Para otras medidas, elija arriba una sección propia")
OWN_NAMES = {"": "Del catálogo de AISC", **NAMES}
CATALOGUE = {"I": "W12X26", "B": "HSS8X8X3/8", "HSS": "HSS6X4X3/8", "O": "HSS6.625X0.280",
             "C": "C8X11.5", "L": "L4X3X3/8", "2L": "2L4X3X3/8LLBB", "T": "WT6X20"}
"""The shape of the catalogue that takes the place of a section by its own sizes."""


@dataclass(frozen=True)
class RowField:
    key: str
    label: str
    kind: str = "length"
    """``name``, ``length``, ``number``, ``text``, ``choice``, ``section``, ``steel``, ``bolt``,
    ``bool``, ``member``, ``piece``, ``body`` (a piece or a whole shape), ``concrete``,
    ``pieces``, ``points``, ``stress``, ``area``, ``forces``, ``own`` (kind of section by its own
    sizes) or ``size`` (one of them)."""
    options: tuple = ()
    tip: str = ""
    help: str = ""
    when: Callable[[dict[str, Any]], bool] | None = None
    default: Any = None
    """What a row without the field means."""


F = RowField


def _place() -> tuple[RowField, ...]:
    """Where a plate or a group of bolts is."""
    return (
        F("member", "Medida en los ejes de", "member", (("", "Nudo"),), help=H_PLACE,
          tip="El nudo: x e y horizontales, z hacia arriba. Una barra: x a lo largo, alejándose "
              "del nudo; z en el plano de su alma"),
        F("x", "Centro: x", help=H_PLACE), F("y", "Centro: y", help=H_PLACE),
        F("z", "Centro: z", help=H_PLACE),
        F("plane", "Orientación", "choice", tuple(fj.PLANES.items()), help=H_PLACE,
          tip="Plano que contiene la placa o la retícula de pernos: sus ejes u y v son, en ese "
              "orden, los dos que lo nombran"),
        F("u", "Eje u", "text", help=H_PLACE, when=lambda d: d.get("plane") == "free",
          tip="Tres números separados por comas"),
        F("v", "Eje v", "text", help=H_PLACE, when=lambda d: d.get("plane") == "free",
          tip="Tres números separados por comas"),
        F("angle", "Giro en su plano (°)", "number", help=H_PLACE, tip="De u hacia v"),
    )


def _kind(*kinds: str) -> Callable[[dict[str, Any]], bool]:
    """Shown for the shapes of some families."""
    return lambda d: family_of(str(d.get("section") or "")) in kinds


def _own(d: dict[str, Any]) -> tuple[str, tuple[float, ...]]:
    """Kind of the section by its own sizes of a row, and its sizes [mm]; empty: a catalogue one."""
    return own_sizes(str(d.get("section") or ""), check=False) or ("", ())


def _sized(key: str) -> Callable[[dict[str, Any]], bool]:
    return lambda d: key in getattr(OWN.get(_own(d)[0]), "sizes", ())


def _section(help_: str) -> tuple[RowField, ...]:
    """The shape of a bar or of a fitting: one of the catalogue, or its own sizes. The row keeps
    only its label."""
    return (
        F("own", "Sección", "own", tuple(OWN_NAMES.items()), help=help_,
          tip="Al cambiar a una propia, empieza con las medidas del perfil elegido"),
        F("section", "Perfil", "section", help=help_, tip=SECTION_TIP,
          when=lambda d: not _own(d)[0]),
        *(F(f"own_{k}", label, "size", help=help_, tip=TIPS.get(k, ""), when=_sized(k))
          for k, label in SIZES.items()))


GAP = F("gap", "Separación entre los ángulos", help=H_BARS, when=_kind("2L"),
        tip="Entre las espaldas del ángulo doble. Vacío: la de su designación")
WAYS = tuple((k, k.replace("-", "−")) for k in fj.WAYS)



def _role(*systems: str) -> Callable[[dict[str, Any]], bool]:
    """Shown for some roles in the seismic system."""
    return lambda d: str(d.get("seismic") or "") in systems


MEMBER_FIELDS: tuple[RowField, ...] = (
    F("name", "Nombre", "name", help=H_BARS),
    *_section(H_BARS),
    GAP,
    F("grade", "Acero", "steel", help=H_BARS),
    F("azimuth", "Dirección en planta (°)", "number", help=H_BARS,
      tip="Desde el eje x del nudo hacia el eje y"),
    F("slope", "Pendiente (°)", "number", help=H_BARS,
      tip="Sobre la horizontal; 90 es una columna hacia arriba"),
    F("roll", "Giro sobre su eje (°)", "number", help=H_BARS,
      tip="Con 0 el alma queda en un plano vertical"),
    F("reference", "Eje de los datos", "choice",
      (("centroid", "Centroide"), ("back", "Talón o espalda")), help=H_BARS,
      when=_kind("L", "2L", "C", "T"),
      tip="Punto de la sección que va al nudo y desde el que se miden las piezas. Las fuerzas "
          "actúan siempre en el centroide"),
    F("offset_y", "Excentricidad en y", help=H_BARS, tip="Del eje de la barra al nudo"),
    F("offset_z", "Excentricidad en z", help=H_BARS, tip="Del eje de la barra al nudo"),
    F("supported", "Sostiene el nudo", "bool", help=H_BARS,
      tip="Sus extremos son los apoyos del modelo; las demás barras traen las fuerzas"),
    F("continuous", "Sigue al otro lado del nudo", "bool", help=H_BARS),
    F("ends", "Extremos", "choice", (("pinned", "Articulados"), ("fixed", "Empotrados")),
      help=H_BARS, when=lambda d: bool(d.get("supported") and d.get("continuous"))),
    F("length", "Largo desde el nudo", help=H_BARS,
      tip="Vacío: tres veces la mayor dimensión del perfil"),
    F("back_length", "Largo al otro lado", help=H_BARS, tip="Vacío: el mismo",
      when=lambda d: bool(d.get("continuous"))),
    F("carries", "Fuerzas que trae", "forces", help=H_LOADS,
      tip="En las otras direcciones el extremo de la barra queda sujeto, como lo sujeta el "
          "resto de la estructura", when=lambda d: not d.get("supported")),
    F("load_at", "Sección de las cargas, desde el nudo", help=H_LOADS,
      tip="Distancia, a lo largo de la barra, de la sección donde se dan sus fuerzas. "
          "Vacío: en el nudo"),
    F("seismic", "Papel en el sistema sísmico", "choice", tuple(seismic.ROLES.items()),
      help=H_SEISMIC, tip="Con él, el programa agrega las combinaciones con la fuerza que la "
                          "barra entrega al fluir y los requisitos de AISC 341-22"),
    F("brace_length", "Longitud del arriostre, entre rótulas", help=H_SEISMIC, when=_role(*BRACES),
      tip="Para su pandeo. Vacío: su compresión se toma igual a R_y F_y A_g"),
    F("brace_k", "K del arriostre", "number", default=1.0, help=H_SEISMIC, when=_role(*BRACES)),
    F("gusset", "Cartela del arriostre", "piece", (("", "La que se reconozca"),), help=H_SEISMIC,
      when=_role("SCBF")),
    F("clearance", "Holgura para la rótula en la cartela", "choice",
      tuple(seismic.CLEARANCES.items()), help=H_SEISMIC, when=_role("SCBF"),
      tip="El arriostre se pandea fuera del plano y la cartela tiene que poder doblarse ahí"),
    F("hinge", "Rótula plástica, desde el nudo", help=H_SEISMIC, when=_role(*BEAMS),
      tip="A lo largo de la viga: media columna más S_h de AISC 358-22"),
    F("hinge_span", "Distancia entre rótulas L_h", help=H_SEISMIC, when=_role(*BEAMS)),
    F("gravity_shear", "Cortante de gravedad en la rótula", "force", help=H_SEISMIC,
      when=_role(*BEAMS), tip="De 1.2D + f1 L + 0.2S. Vacío: el de las combinaciones"),
    F("cpr", "C_pr", "number", default=0.0, help=H_SEISMIC, when=_role(*BEAMS),
      tip="0: (F_y + F_u)/(2 F_y), hasta 1.2. En una WUF-W es 1.4"),
    F("column_axial", "Compresión de la columna", "force", help=H_SEISMIC, when=_role(*BEAMS),
      tip="Para comparar los momentos de la columna y de la viga"),
    F("prequalified", "Conexión precalificada de AISC 358", "bool", help=H_SEISMIC,
      when=_role(*BEAMS), tip="Usa los φ de AISC 358-22 §2.4.1 en las combinaciones con la rótula"),
    F("story_height", "Altura de entrepiso H", help=H_SEISMIC, when=_role(*COLUMNS),
      tip="Para el cortante M_pc/H. Vacío: no se agrega esa combinación"),
    F("splice_height", "Altura del empalme sobre las alas de la viga", help=H_SEISMIC,
      when=_role(*COLUMNS)),
    F("clear_height", "Altura libre de la columna", help=H_SEISMIC, when=_role(*COLUMNS)),
    F("splice_expected", "Empalme para R_y F_y Z de la viga", "bool", default=True, help=H_SEISMIC,
      when=_role("SMF_splice")),
    F("splice_distance", "De la cara de la columna al empalme", help=H_SEISMIC,
      when=_role("SMF_splice")),
    F("protected", "Largo de la zona protegida", help=H_SEISMIC, when=_role("SMF_splice"),
      tip="Desde la cara de la columna"),
)


def _plane_cut(d: dict[str, Any]) -> bool:
    return d.get("mode") == "plane"


def _blind(d: dict[str, Any]) -> bool:
    return d.get("type") == "blind"


def _grid(d: dict[str, Any]) -> bool:
    return d.get("layout") != "points"


def _outline(d: dict[str, Any]) -> bool:
    return d.get("shape") == "outline"


def _stud(d: dict[str, Any]) -> bool:
    return d.get("kind") == "stud"


def _through(d: dict[str, Any]) -> bool:
    return d.get("kind") == "through"


def _points(help_: str) -> tuple[RowField, ...]:
    """The positions of a group: a grid, or one by one."""
    return (
        F("layout", "Disposición", "choice", (("grid", "Retícula"),
                                              ("points", "Posición de cada perno")), help=help_),
        F("columns", "Columnas (en u)", "number", help=help_, when=_grid),
        F("rows", "Filas (en v)", "number", help=help_, when=_grid),
        F("gage", "Separación entre columnas", help=help_,
          when=lambda d: _grid(d) and str(d.get("columns")) not in ("1", "1.0")),
        F("pitch", "Separación entre filas", help=help_,
          when=lambda d: _grid(d) and str(d.get("rows")) not in ("1", "1.0")),
        F("points", "Posiciones", "points", help=help_, when=lambda d: not _grid(d)),
    )


OPERATION_FIELDS: dict[str, tuple[RowField, ...]] = {
    "Cut": (
        F("member", "Barra que se corta", "member", help=H_CUT),
        F("mode", "Cortar con", "choice", (("piece", "La cara de una pieza"),
                                           ("plane", "Un plano")), help=H_CUT),
        F("to", "Pieza", "piece", help=H_CUT, when=lambda d: not _plane_cut(d),
          tip="Queda el lado del extremo lejano de la barra"),
        F("gap", "Holgura", help=H_CUT, when=lambda d: not _plane_cut(d)),
        F("web", "Holgura adicional del alma", help=H_CUT, when=lambda d: not _plane_cut(d),
          tip="Para un alma que no se suelda a la cara donde llegan las alas. Vacío: ninguna"),
        F("x", "Punto del plano: x", help=H_CUT, when=_plane_cut),
        F("y", "Punto del plano: y", help=H_CUT, when=_plane_cut),
        F("z", "Punto del plano: z", help=H_CUT, when=_plane_cut),
        F("normal", "Dirección de lo que queda", "text", help=H_CUT, when=_plane_cut,
          tip="Perpendicular al plano: tres números separados por comas, en ejes del nudo"),
    ),
    "Cope": (
        F("member", "Barra", "member", help=H_COPE),
        F("side", "Esquina", "choice", ((1, "Ala +z"), (-1, "Ala −z"), (0, "Las dos")),
          help=H_COPE),
        F("removes", "Se quita", "choice", (("corner", "Ala y alma"),
                                            ("web", "Solo alma (agujero de acceso)")),
          help=H_COPE),
        F("length", "Largo", help=H_COPE, tip="Desde el extremo del alma, a lo largo de la barra"),
        F("depth", "Profundidad", help=H_COPE,
          tip="Desde la cara exterior del ala o, si el ala queda, desde su cara interior"),
    ),
    "Reduce": (
        F("member", "Viga", "member", help=H_RBS),
        F("start", "Distancia a", help=H_RBS, tip="Del extremo de las alas al principio del corte"),
        F("length", "Largo b", help=H_RBS),
        F("depth", "Profundidad c", help=H_RBS,
          tip="La mayor, a la mitad del corte, en cada borde de las dos alas"),
    ),
    "Taper": (
        F("member", "Barra", "member", help=H_TAPER),
        F("flange", "Ala que se inclina", "choice", (("bottom", "Ala −z"), ("top", "Ala +z")),
          help=H_TAPER),
        F("side", "Lado del nudo", "choice", (("front", "El de la barra"),
                                              ("back", "El que sigue detrás")), help=H_TAPER,
          tip="Detrás del nudo solo hay barra si es continua"),
        F("start", "Empieza a", help=H_TAPER, tip="Desde el nudo, a lo largo de la barra; antes "
                                                  "queda un tramo recto"),
        F("angle", "Ángulo (°)", "number", help=H_TAPER, tip="Con el eje de la barra, hacia la "
                                                             "otra ala"),
        F("length", "Largo del tramo inclinado", help=H_TAPER,
          tip="A lo largo de la barra. Vacío: casi hasta su extremo"),
    ),
    "Slot": (
        F("member", "Tubo", "member", help=H_SLOT),
        F("to", "Placa que entra", "piece", help=H_SLOT),
        F("length", "Largo", help=H_SLOT,
          tip="Desde el extremo del tubo, a lo largo de él. En un tubo continuo no se usa: la "
              "placa abre las paredes que atraviesa"),
    ),
    "Cross": (
        F("member", "Tubo", "member", help=H_CROSS),
        F("to", "Placa que lo cruza", "piece", help=H_CROSS,
          tip="Perpendicular al tubo; va antes en la lista"),
        F("whole", "Queda entero", "choice", (("member", "El tubo: la placa lo rodea"),
                                              ("plate", "La placa: corta el tubo")),
          help=H_CROSS),
    ),
    "Shape": (
        F("name", "Nombre", "name", help=H_SHAPE),
        *_section(H_SHAPE),
        GAP,
        F("grade", "Acero", "steel", help=H_SHAPE), F("length", "Largo", help=H_SHAPE),
        F("member", "Medida en los ejes de", "member", (("", "Nudo"),), help=H_SHAPE,
          tip="El nudo: x e y horizontales, z hacia arriba. Una barra: x a lo largo, alejándose "
              "del nudo; z en el plano de su alma"),
        F("x", "Talón o centro: x", help=H_SHAPE,
          tip="A media longitud: el talón de un ángulo, la espalda de un canal, la cara exterior "
              "del ala de una T o el centro de un W o un tubo"),
        F("y", "Talón o centro: y", help=H_SHAPE), F("z", "Talón o centro: z", help=H_SHAPE),
        F("along", "Dirección de su largo", "choice", (*WAYS, ("free", "Otra dirección")),
          help=H_SHAPE,
          tip="El sentido decide a qué lado queda el ala en y: es el producto de z por el largo"),
        F("up", "Dirección de su eje z", "choice", WAYS, help=H_SHAPE,
          when=lambda d: d.get("along") != "free",
          tip="El ala larga de un ángulo va del talón hacia aquí"),
        F("u", "Largo", "text", help=H_SHAPE, when=lambda d: d.get("along") == "free",
          tip="Tres números separados por comas"),
        F("v", "Eje z", "text", help=H_SHAPE, when=lambda d: d.get("along") == "free",
          tip="Tres números separados por comas"),
        F("angle", "Giro sobre su largo (°)", "number", help=H_SHAPE),
        F("cut_to", "Recortar con", "pieces", help=H_SHAPE,
          tip="La cara de cada pieza marcada recorta el trozo"),
    ),
    "Plate": (
        F("name", "Nombre", "name", help=H_PLATE), F("thickness", "Espesor", help=H_PLATE),
        F("grade", "Acero", "steel", help=H_PLATE),
        F("shape", "Forma", "choice", (("rectangle", "Rectángulo"),
                                       ("outline", "Contorno por vértices")), help=H_PLATE),
        F("width", "Ancho (en u)", help=H_PLATE, when=lambda d: not _outline(d)),
        F("height", "Alto (en v)", help=H_PLATE, when=lambda d: not _outline(d)),
        F("points", "Vértices", "points", help=H_PLATE, when=_outline,
          tip="En orden, alrededor de la placa"),
        *_place(),
        F("cut_to", "Recortar con", "pieces", help=H_PLATE,
          tip="La cara de cada pieza marcada recorta la placa"),
    ),
    "EndPlate": (
        F("name", "Nombre", "name", help=H_END), F("member", "Barra", "member", help=H_END),
        F("to", "Apoya en", "piece", help=H_END, tip="La barra se corta contra la placa"),
        F("thickness", "Espesor", help=H_END), F("grade", "Acero", "steel", help=H_END),
        F("width", "Ancho", help=H_END),
        F("top", "Del eje de la barra al borde superior", help=H_END),
        F("bottom", "Del eje de la barra al borde inferior", help=H_END),
    ),
    "Bolts": (
        F("name", "Nombre", "name", help=H_BOLTS),
        F("pieces", "Piezas que une", "pieces", help=H_BOLTS,
          tip="Dos o más, paralelas y en contacto. Un perno puede atravesar un tubo de lado a "
              "lado: marque sus dos paredes"),
        F("type", "Tipo", "choice", (("through", "Con tuerca"), ("blind", "Ciego")), help=H_BOLTS),
        F("diameter", "Diámetro", help=H_BOLTS),
        F("grade", "Grado", "bolt", help=H_BOLTS, when=lambda d: not _blind(d)),
        F("threads", "Rosca", "choice", THREADS, help=H_BOLTS, when=lambda d: not _blind(d)),
        F("shear", "Resistencia nominal a corte", "force", help=H_BOLTS, when=_blind,
          tip="Del fabricante, por perno"),
        F("tension", "Resistencia nominal a tracción", "force", help=H_BOLTS, when=_blind,
          tip="Del fabricante, por perno. Vacío: no se verifica"),
        F("phi", "φ", "number", help=H_BOLTS, when=_blind, tip="Ω = 1.5/φ"),
        F("hole", "Agujero", help=H_BOLTS,
          tip="Vacío: estándar (AISC 360-22, Tabla J3.3). En un perno ciego, el de su fabricante"),
        *_points(H_BOLTS),
        *_place(),
    ),
    "Weld": (
        F("name", "Nombre", "name", help=H_WELD),
        F("piece", "Pieza que se suelda por su borde", "body", help=H_WELD,
          tip="Una pieza, o un perfil entero: todas sus paredes que toquen la otra"),
        F("to", "A la cara de", "body", help=H_WELD),
        F("kind", "Tipo", "choice", (("fillet", "Filete"),
                                     ("cjp", "Penetración completa"),
                                     ("pjp", "Penetración parcial"),
                                     ("flare", "Ranura acampanada en la esquina de un tubo")),
          help=H_WELD),
        F("size", "Cateto", help=H_WELD, when=lambda d: d.get("kind") not in fj.GROOVES),
        F("process", "Proceso de soldadura", "choice", tuple((p, p) for p in fj.PROCESSES),
          help=H_WELD, when=lambda d: d.get("kind") == "flare",
          tip="Da la garganta (AISC 360-22, Tabla J2.2). La pieza es la cara del tubo"),
        F("throat", "Garganta efectiva", help=H_WELD, when=lambda d: d.get("kind") == "pjp",
          tip="La de los dos lados juntos"),
        F("sides", "Lados", "choice", ((2, "Los dos"), (1, "Uno"), (-1, "El otro")),
          help=H_WELD, when=lambda d: d.get("kind") not in ("cjp", "flare")),
        F("electrode", "Electrodo", "choice", ELECTRODES, help=H_WELD),
        F("edges", "Bordes", "text", help=H_WELD,
          tip="Vacío: todos los que tocan la otra pieza. O sus números separados por comas, "
              "contados desde el primer vértice"),
        F("start", "Sin soldar al principio", help=H_WELD,
          tip="En cada borde, desde su extremo más cercano al nudo. Vacío: nada"),
        F("length", "Largo soldado", help=H_WELD,
          tip="En cada borde, desde ahí. Vacío: hasta su otro extremo"),
        F("bearing", "Borde cepillado: apoya por contacto", "bool", help=H_WELD,
          when=lambda d: d.get("kind") not in ("cjp", "flare"),
          tip="La compresión pasa por contacto y el filete toma lo demás"),
    ),
    "Concrete": (
        F("name", "Nombre", "name", help=H_CONCRETE),
        F("plate", "Placa que apoya en él", "piece", help=H_CONCRETE),
        F("side", "Cara de la placa", "choice", ((-1, "La de atrás (contra u × v)"),
                                                 (1, "La de delante (hacia u × v)")),
          help=H_CONCRETE, tip="Cara de la placa que toca el concreto"),
        F("fc", "f'c", "stress", help=H_CONCRETE),
        F("thickness", "Espesor", help=H_CONCRETE,
          tip="Perpendicular a la placa: la altura de la cimentación o el espesor del muro"),
        F("edge_u0", "Del centro de la placa al borde −u", help=H_CONCRETE,
          tip="Vacío: el concreto sigue y no hay borde cerca"),
        F("edge_u1", "Del centro de la placa al borde +u", help=H_CONCRETE,
          tip="Vacío: el concreto sigue y no hay borde cerca"),
        F("edge_v0", "Del centro de la placa al borde −v", help=H_CONCRETE,
          tip="Vacío: el concreto sigue y no hay borde cerca"),
        F("edge_v1", "Del centro de la placa al borde +v", help=H_CONCRETE,
          tip="Vacío: el concreto sigue y no hay borde cerca"),
        F("held", "Se apoya", "choice", (("back", "Por detrás, sobre el terreno"),
                                         ("sides", "Por sus lados, como un muro")),
          help=H_CONCRETE),
        F("grout", "Mortero bajo la placa", help=H_CONCRETE, tip="Espesor. Vacío: sin mortero"),
        F("friction", "Coeficiente de fricción μ", "number", help=H_CONCRETE,
          tip="Toma el cortante en las direcciones donde no lo toman las anclas ni la llave. Con "
              "0 no hay fricción"),
        F("embedded", "La placa queda embebida a ras", "bool", help=H_CONCRETE),
        F("far", "Placa de la otra cara", "piece", (("", "Ninguna"),), help=H_CONCRETE,
          tip="Para los pernos que atraviesan el concreto"),
        F("cracked", "Concreto fisurado en servicio", "bool", help=H_CONCRETE),
        F("supplementary", "Con refuerzo suplementario", "bool", help=H_CONCRETE,
          tip="Sube φ del arrancamiento del concreto (ACI 318-19, Tabla 17.5.3)"),
        F("lightweight", "λ del concreto ligero", "number", help=H_CONCRETE,
          tip="1 en concreto de peso normal"),
        F("area_ratio", "A2/A1", "number", help=H_CONCRETE,
          tip="Vacío o 0: se calcula con los bordes y el espesor"),
        F("seismic", "Diseño sísmico de las anclas", "choice", (
            ("", "No"), ("overstrength", "Fuerzas con Ω0"),
            ("ductile", "Anclas dúctiles a tracción")), help=H_SEISMIC,
          tip="ACI 318-19 §17.10: 0.75 de la resistencia del concreto en las combinaciones donde "
              "el sismo pasa del 20 %"),
    ),
    "Anchors": (
        F("name", "Nombre", "name", help=H_ANCHORS),
        F("concrete", "Concreto", "concrete", help=H_ANCHORS),
        F("kind", "Tipo", "choice", (("rod", "Varilla con tuerca o cabeza"),
                                     ("stud", "Perno de cabeza soldado"),
                                     ("through", "Perno que atraviesa el concreto")),
          help=H_ANCHORS),
        F("diameter", "Diámetro", help=H_ANCHORS),
        F("grade", "Grado", "rod", help=H_ANCHORS, when=lambda d: not _stud(d)),
        F("Fy", "F_y", "stress", help=H_ANCHORS, when=_stud),
        F("Fu", "F_u", "stress", help=H_ANCHORS, when=_stud),
        F("hef", "Profundidad efectiva h_ef", help=H_ANCHORS, when=lambda d: not _through(d),
          tip="De la cara del concreto a la cara de la cabeza que apoya"),
        F("shear", "Toman cortante", "bool", help=H_ANCHORS,
          tip="Las varillas lo toman si sus arandelas van soldadas a la placa"),
        *_points(H_ANCHORS),
        F("u", "Centro del grupo: u", help=H_ANCHORS, when=_grid,
          tip="Desde el centro de la placa"),
        F("v", "Centro del grupo: v", help=H_ANCHORS, when=_grid,
          tip="Desde el centro de la placa"),
        F("hole", "Agujero en la placa", help=H_ANCHORS, when=lambda d: not _stud(d),
          tip="Vacío: el de la Tabla 14-2 del Manual AISC para placas base"),
        F("washer", "Arandela", help=H_ANCHORS, when=lambda d: not _stud(d),
          tip="Diámetro o lado. Vacío: la de la Tabla 14-2 del Manual AISC"),
        F("head", "Área de apoyo de la cabeza A_brg", "area", help=H_ANCHORS,
          when=lambda d: not _through(d),
          tip="Vacío: tuerca hexagonal pesada, o la cabeza estándar del perno soldado"),
    ),
    "Lug": (
        F("name", "Nombre", "name", help=H_LUG),
        F("concrete", "Concreto", "concrete", help=H_LUG),
        F("direction", "Toma el cortante en", "choice", (("u", "u"), ("v", "v"),
                                                         ("both", "Las dos (en cruz)")),
          help=H_LUG),
        F("width", "Ancho", help=H_LUG), F("thickness", "Espesor", help=H_LUG),
        F("embedment", "Profundidad en el concreto", help=H_LUG,
          tip="Bajo el mortero. Apoya hasta dos espesores (ACI 318-19 §17.11.2.1.1)"),
        F("u", "Centro: u", help=H_LUG, tip="Desde el centro de la placa"),
        F("v", "Centro: v", help=H_LUG, tip="Desde el centro de la placa"),
        F("grade", "Acero", "steel", help=H_LUG),
        F("weld", "Cateto de sus dos filetes", help=H_LUG,
          tip="Contra la placa. Vacío: soldadura de penetración completa"),
        F("electrode", "Electrodo", "choice", ELECTRODES, help=H_LUG,
          when=lambda d: bool(str(d.get("weld") or "").strip())),
    ),
}


UNITS = {"length": Kind.LENGTH, "force": Kind.FORCE, "stress": Kind.STRESS, "area": Kind.AREA}
"""Kinds of field whose text carries a unit."""


class PointsTable(QWidget):
    """Editable list of points u, v."""

    edited = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self._loading = False
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["u", "v"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(140)
        self.table.itemChanged.connect(lambda _: self._emit())
        add, remove = QPushButton(tr("Agregar punto")), QPushButton(tr("Quitar punto"))
        add.clicked.connect(self._add)
        remove.clicked.connect(self._remove)
        row = QHBoxLayout()
        row.addWidget(add)
        row.addWidget(remove)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)
        layout.addLayout(row)

    def set_points(self, points: list) -> None:
        if points == self.points():
            return
        self._loading = True
        self.table.setRowCount(len(points))
        for r, p in enumerate(points):
            for c in range(2):
                self.table.setItem(r, c, QTableWidgetItem(str(p[c])))
        self._loading = False

    def points(self) -> list[list[str]]:
        def text(r: int, c: int) -> str:
            item = self.table.item(r, c)
            return item.text().strip() if item else ""
        return [[text(r, 0), text(r, 1)] for r in range(self.table.rowCount())]

    def _emit(self) -> None:
        if not self._loading:
            self.edited.emit(self.points())

    def _add(self) -> None:
        points = self.points()
        points.insert(self.table.currentRow() + 1 or len(points),
                      list(points[self.table.currentRow()] if points else ["0", "0"]))
        self.edited.emit(points)

    def _remove(self) -> None:
        points, row = self.points(), self.table.currentRow()
        if len(points) > 1:
            del points[row]
            self.edited.emit(points)


class PiecesList(QListWidget):
    """Pieces to tick."""

    edited = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(120)
        self.itemChanged.connect(lambda _: self.edited.emit(self.ticked()))

    def set_pieces(self, names: list[str], ticked: list[str]) -> None:
        self.blockSignals(True)
        self.clear()
        for name in names + [t for t in ticked if t not in names]:
            item = QListWidgetItem(fj.piece_label(name))
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if name in ticked
                               else Qt.CheckState.Unchecked)
            self.addItem(item)
        self.blockSignals(False)

    def ticked(self) -> list[str]:
        return [self.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.count())
                if self.item(i).checkState() == Qt.CheckState.Checked]


class ForcesBox(QWidget):
    """The six forces of a member, to tick."""

    edited = Signal(list)

    def __init__(self) -> None:
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        self.boxes = {k: QCheckBox(k) for k in fj.CASE_KEYS}
        for i, box in enumerate(self.boxes.values()):
            grid.addWidget(box, i // 3, i % 3)
            box.clicked.connect(lambda _=False: self.edited.emit(
                [k for k, b in self.boxes.items() if b.isChecked()]))

    def set_forces(self, keys: list[str]) -> None:
        for k, box in self.boxes.items():
            box.setChecked(k in keys)


class RowForm(QWidget):
    """Form of one row: a member, or an operation of one kind."""

    def __init__(self, page: RowsPage, fields: tuple[RowField, ...]) -> None:
        super().__init__()
        self.page, self.fields = page, fields
        self.form = QFormLayout(self)
        self.widgets: dict[str, QWidget] = {}
        for f in fields:
            w = self._make(f)
            w.setToolTip(tr(f.tip))
            w.setProperty("help_section", f.help)
            self.widgets[f.key] = w
            self.form.addRow(tr(f.label), w)

    def _make(self, f: RowField) -> QWidget:
        def commit(value: Any) -> None:
            self.page.commit(f, value)

        if f.kind in ("choice", "own", "member", "piece", "body", "concrete", "steel", "bolt",
                      "rod", "section"):
            box = QComboBox()
            if f.kind in ("choice", "own"):
                for value, text in f.options:
                    box.addItem(tr(text), value)
            elif f.kind == "steel":
                box.addItems(list(STEELS))
            elif f.kind == "bolt":
                box.addItems([n for n in BOLTS if "F3125" in n])
            elif f.kind == "rod":
                box.addItems(list(BOLTS))
            elif f.kind == "section":
                box.setEditable(True)
                box.addItems([n for k in FAMILIES for n in labels(k)])
                box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
                box.completer().setFilterMode(Qt.MatchFlag.MatchContains)
                box.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
                box.textActivated.connect(commit)
                box.lineEdit().editingFinished.connect(lambda: commit(box.currentText().strip()))
                return box
            if f.kind in ("steel", "bolt", "rod"):
                box.textActivated.connect(commit)
            else:
                box.activated.connect(lambda i: commit(box.itemData(i)))
            return box
        if f.kind == "bool":
            check = QCheckBox()
            check.clicked.connect(commit)
            return check
        if f.kind in ("points", "pieces", "forces"):
            w = {"points": PointsTable, "pieces": PiecesList, "forces": ForcesBox}[f.kind]()
            w.edited.connect(commit)
            return w
        edit = QLineEdit()
        if f.kind in ("length", "size"):
            edit.setPlaceholderText(tr("valor con unidad, p. ej. 1 in o 25 mm"))
        elif f.kind == "force":
            edit.setPlaceholderText(tr("valor con unidad, p. ej. 80 kN"))
        elif f.kind == "stress":
            edit.setPlaceholderText(tr("valor con unidad, p. ej. 28 MPa o 4 ksi"))
        elif f.kind == "area":
            edit.setPlaceholderText(tr("valor con unidad, p. ej. 600 mm² o 1 in²"))
        edit.editingFinished.connect(lambda: commit(edit.text().strip()))
        return edit

    def refresh(self, row: dict[str, Any], data: dict[str, Any], upto: int | None) -> None:
        bars = [str(m.get("name")) for m in data.get("members") or ()]
        pieces = fj.piece_names(data, upto)
        own, sizes = _own(row)
        inches = str(row.get("section") or "").strip().lower().endswith("in")
        for f in self.fields:
            w, value = self.widgets[f.key], row.get(f.key, f.default)
            if f.kind == "own":
                value = own
            elif f.kind == "size":
                size = dict(zip(OWN[own].sizes if own else (), sizes, strict=True)).get(
                    f.key.removeprefix("own_"), 0.0)
                value = f"{round(size / 25.4, 4):g} in" if inches else f"{size:.6g} mm"
            self.form.setRowVisible(w, f.when is None or f.when(row))
            if f.kind in ("member", "piece", "body", "concrete"):
                known = [(v, tr(t)) for v, t in f.options]
                if f.kind == "body":
                    known += [(n, tr("{name}: todo el perfil", name=n))
                              for n in fj.body_names(data, upto)]
                if f.kind in ("member", "concrete"):
                    known += [(n, n) for n in (bars if f.kind == "member" else
                                               fj.concrete_names(data, upto))]
                else:
                    known += [(n, fj.piece_label(n)) for n in pieces]
                if value not in [v for v, _ in known]:  # missing: shown, so that it is noticed
                    known.insert(0, (value, str(value or "—")))
                w.clear()
                for v, text in known:
                    w.addItem(text, v)
                w.setCurrentIndex(w.findData(value))
            elif f.kind in ("choice", "own"):
                w.setCurrentIndex(max(0, w.findData(value)))
            elif f.kind in ("steel", "bolt", "rod", "section"):
                w.setCurrentText(str(value or ""))
            elif f.kind == "bool":
                w.setChecked(bool(value))
            elif f.kind == "points":
                w.set_points(list(value or ()))
            elif f.kind == "pieces":
                w.set_pieces(pieces, list(value or ()))
            elif f.kind == "forces":
                w.set_forces(list(value or ()))
            else:
                w.setText("" if value is None else f"{value:g}" if isinstance(value, float)
                          else str(value))


class RowsPage(QWidget):
    """The bars or the operations: their list, its buttons and the form of the selected row."""

    def __init__(self, editor: FreeJointEditor, key: str,
                 forms: dict[str, tuple[RowField, ...]], help_section: str) -> None:
        super().__init__()
        self.editor, self.key = editor, key
        self.setProperty("help_topic", HELP_TOPIC)
        self.setProperty("help_section", help_section)
        self.rows = QListWidget()
        self.rows.setMaximumHeight(140)
        self.rows.currentRowChanged.connect(self._selected)
        self._loading = False
        layout = QVBoxLayout(self)
        note = {"members": "Barras que llegan al nudo. Al menos una lo sostiene.",
                "operations": "Se hacen en este orden: cada una puede usar las piezas de las "
                              "anteriores."}[key]
        text = QLabel(tr(note))
        text.setWordWrap(True)
        layout.addWidget(text)
        layout.addWidget(self.rows)
        self.buttons = QHBoxLayout()
        layout.addLayout(self.buttons)
        self.add_button = QToolButton()
        self.add_button.setText(tr("Agregar"))
        if key == "members":
            self.add_button.clicked.connect(lambda: self.add("member"))
        else:
            menu = QMenu(self.add_button)
            for op, name in fj.OPERATION_NAMES.items():
                menu.addAction(tr(name), lambda op=op: self.add(op))
            menu.addSeparator()
            menu.addAction(tr("Par de rigidizadores"), lambda: self.add("stiffeners"))
            self.add_button.setMenu(menu)
            self.add_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.buttons.addWidget(self.add_button)
        for text_, slot in (("Duplicar", self.duplicate), ("Quitar", self.remove),
                            ("↑", lambda: self.move_row(-1)), ("↓", lambda: self.move_row(1))):
            b = QToolButton()
            b.setText(tr(text_))
            b.clicked.connect(lambda _=False, slot=slot: slot())
            self.buttons.addWidget(b)
        self.buttons.addStretch(1)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color: #d03040;")
        layout.addWidget(self.error)
        self.stack = QStackedWidget()
        self.forms = {kind: RowForm(self, fields) for kind, fields in forms.items()}
        for form in self.forms.values():
            self.stack.addWidget(form)
        layout.addWidget(self.stack)
        layout.addStretch(1)

    # -- data
    def data_rows(self) -> list[dict[str, Any]]:
        return list(self.editor.data.get(self.key) or [])

    @property
    def index(self) -> int:
        return self.rows.currentRow()

    def _title(self, row: dict[str, Any]) -> str:
        if self.key == "members":
            text = f"{row.get('name')} · {row.get('section')}"
            return text + (" · " + tr("sostiene el nudo") if row.get("supported") else "")
        kind = tr(fj.OPERATION_NAMES.get(str(row.get("op")), str(row.get("op"))))
        name = row.get("name") or (row.get("member") if row.get("op") in fj.NAMELESS else "")
        return f"{kind}: {name}" if name else kind

    def refresh(self) -> None:
        rows, current = self.data_rows(), max(self.index, 0)
        failed = self.editor.failed if self.key == "operations" else None
        self._loading = True
        try:
            while self.rows.count() > len(rows):
                self.rows.takeItem(self.rows.count() - 1)
            for i, row in enumerate(rows):
                if i >= self.rows.count():
                    self.rows.addItem("")
                item = self.rows.item(i)
                number = f"{i + 1}. " if self.key == "operations" else ""
                item.setText(number + self._title(row))
                item.setForeground(QColor("#d03040") if i == failed else
                                   self.rows.palette().text().color())
            self.rows.setCurrentRow(min(current, len(rows) - 1))
        finally:
            self._loading = False
        self.error.setText(self.editor.error)
        self._show_form()

    def _show_form(self) -> None:
        rows, i = self.data_rows(), self.index
        self.stack.setVisible(0 <= i < len(rows))
        if not 0 <= i < len(rows):
            return
        form = self.forms.get(str(rows[i].get("op", "member")))
        if form is None:  # an operation of a later version
            self.stack.hide()
            return
        self.stack.setCurrentWidget(form)
        form.refresh(rows[i], self.editor.data, i if self.key == "operations" else None)

    def _selected(self, _: int) -> None:
        if not self._loading:
            self._show_form()
            self.editor.select(self.key, self.index)

    def commit(self, f: RowField, value: Any) -> None:
        rows, i = copy.deepcopy(self.data_rows()), self.index
        if not 0 <= i < len(rows):
            return
        units = self.editor.state.units
        if f.kind in ("own", "size"):
            try:
                label = self._own_section(rows[i], f, value, units)
            except ValueError:
                self.error.setText(tr("«{value}» no es una medida.", value=value))
                return
            f, value = replace(f, key="section", kind="section"), label
        if f.kind in UNITS:
            value = with_unit(value, UNITS[f.kind], units)
        elif f.kind == "points":
            value = [[with_unit(v or "0", Kind.LENGTH, units) for v in p] for p in value]
        elif f.kind == "number":
            try:
                value = float(value.replace(",", ".") or 0)
            except ValueError:
                pass  # kept as typed: the reader says that it is not valid
        old = rows[i].get(f.key)
        if value == old:
            return
        data = copy.deepcopy(self.editor.data)
        if f.kind == "name":
            taken = fj.names(data) - {old}
            if not value or value in taken or "." in value:
                self.error.setText(tr("El nombre no puede estar vacío, repetirse ni llevar "
                                      "puntos."))
                self.forms[str(rows[i].get("op", "member"))].widgets["name"].setText(str(old))
                return
            fj.rename(data, str(old), value)
        data[self.key][i][f.key] = value
        if f.kind == "section" and family_of(value) not in ("", family_of(str(old or ""))):
            data[self.key][i]["grade"] = GRADES[family_of(value)]
        self.editor.replace(data)

    @staticmethod
    def _own_section(row: dict[str, Any], f: RowField, value: Any, units) -> str:
        """The label of a row when its kind of section, or one of its sizes, changes."""
        section, (own, sizes) = str(row.get("section") or ""), _own(row)
        inches = "in" in units.unit(Kind.LENGTH)
        if f.kind == "own":
            if value == own:
                return section
            return own_label(value, own_like(value, section), inches) if value else \
                CATALOGUE[OWN[own].kind]
        size = float(parse(with_unit(value, Kind.LENGTH, units), Kind.LENGTH, units))
        new = [size if k == f.key.removeprefix("own_") else v
               for k, v in zip(OWN[own].sizes, sizes, strict=True)]
        return own_label(own, new, inches)

    # -- list
    def select_row(self, index: int) -> None:
        self.rows.setCurrentRow(index)

    def _store(self, rows: list[dict[str, Any]], current: int) -> None:
        data = copy.deepcopy(self.editor.data)
        data[self.key] = rows
        self.editor.replace(data)
        self.select_row(current)

    def add(self, kind: str) -> None:
        """Add a row after the selected one."""
        data, rows, at = self.editor.data, self.data_rows(), self.index + 1
        members = data.get("members") or []
        holding = next((str(m["name"]) for m in members if m.get("supported")), "")
        other = next((str(m["name"]) for m in members if not m.get("supported")), "")
        pieces = next((fj.walls(m) for m in members if m.get("supported")), [""])
        facing = next((p for p in pieces if p.endswith((".top", ".face_zp"))), pieces[0])
        if kind == "member":
            new = [fj.new_member(fj.free(data, "barra"), supported=not members)]
        elif kind == "stiffeners":
            try:
                new = fj.stiffeners(data, holding, self.editor.state.units)
            except (StopIteration, ValueError):
                self.error.setText(tr("Los rigidizadores van en la barra que sostiene el nudo: "
                                      "revise sus datos."))
                return
        elif kind == "Cut":
            new = [fj.new_operation("Cut", member=other,
                                    to=facing)]
        elif kind == "Cross":
            plates = [str(o["name"]) for o in rows[:at] if o.get("op") == "Plate"]
            new = [fj.new_operation(kind, member=holding, to=plates[-1] if plates else "")]
        elif kind in ("Cope", "Reduce", "Taper", "Slot"):
            new = [fj.new_operation(kind, member=other)]
        elif kind == "Concrete":
            plates = [str(o["name"]) for o in rows[:at] if o.get("op") in ("Plate", "EndPlate")]
            new = [fj.new_operation("Concrete", fj.free(data, "concreto"),
                                    plate=plates[-1] if plates else "")]
        elif kind in ("Anchors", "Lug"):
            blocks = fj.concrete_names(data, at)
            new = [fj.new_operation(kind, fj.free(data, "anclas" if kind == "Anchors" else "llave"),
                                    concrete=blocks[-1] if blocks else "")]
        else:
            base = {"Plate": "placa", "Shape": "ángulo", "EndPlate": "placa de extremo",
                    "Bolts": "pernos", "Weld": "soldadura"}[kind]
            values = {"EndPlate": {"member": other, "to": facing}}
            new = [fj.new_operation(kind, fj.free(data, base), **values.get(kind, {}))]
        self._store(rows[:at] + new + rows[at:], at)

    def duplicate(self) -> None:
        rows, i = self.data_rows(), self.index
        if 0 <= i < len(rows):
            twin = copy.deepcopy(rows[i])
            if twin.get("name"):
                twin["name"] = fj.free(self.editor.data, str(twin["name"]))
            if self.key == "members":
                twin["supported"] = False
            self._store(rows[:i + 1] + [twin] + rows[i + 1:], i + 1)

    def remove(self) -> None:
        rows, i = self.data_rows(), self.index
        if 0 <= i < len(rows):
            self._store(rows[:i] + rows[i + 1:], max(0, min(i, len(rows) - 2)))

    def move_row(self, step: int) -> None:
        rows, i = self.data_rows(), self.index
        if 0 <= i < len(rows) and 0 <= i + step < len(rows):
            rows[i], rows[i + step] = rows[i + step], rows[i]
            self._store(rows, i + step)


# ------------------------------------------------------------------------- loads
class FreeJointLoads(ThroughBoltLoads):
    """Cases and combinations of the bar chosen in the Loads tab."""

    columns = tuple(CaseColumn(k, k, Kind.MOMENT if k.startswith("M") else Kind.FORCE)
                    for k in fj.CASE_KEYS)
    methods = fj.METHODS
    result_heads = fj.CASE_KEYS

    def __init__(self, editor: FreeJointEditor) -> None:
        super().__init__(editor)
        self.bar = ""

    def cases(self) -> list[dict[str, Any]]:
        """The cases with the forces of the bar at their first level, as the table wants them;
        ``loads`` keeps those of every bar."""
        out = []
        for case in self.editor.data.get("cases") or ():
            row = {k: v for k, v in case.items() if k not in fj.CASE_KEYS}
            out.append({**row, **((case.get("loads") or {}).get(self.bar) or {})})
        return out

    def set_cases(self, cases: list[dict[str, Any]]) -> None:
        out = []
        for case in cases:
            own = {k: case[k] for k in fj.CASE_KEYS if k in case}
            row = {k: v for k, v in case.items() if k not in fj.CASE_KEYS}
            loads = copy.deepcopy(row.get("loads") or {})
            loads.pop(self.bar, None)
            if own and self.bar:
                loads[self.bar] = own
            out.append({**row, "loads": loads})
        super().set_cases(out)

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [], self.options(),
                                                       self.methods)}
        out = []
        for c in fj.combinations(data, self.units):
            f = c.forces.get(self.bar)
            out.append((combos.get(c.name) or LoadCombination(
                name=c.name, method=c.method, factors={}, source=c.source), [
                (getattr(f, k) if f else 0.0, Kind.MOMENT if k.startswith("M") else Kind.FORCE)
                for k in fj.CASE_KEYS]))
        return out

    def hidden(self) -> set[str]:
        m = next((m for m in self.editor.data.get("members") or () if m.get("name") == self.bar),
                 None)
        if m is None or m.get("supported"):
            return set()
        return set(fj.CASE_KEYS) - set(m.get("carries") or ())


class FreeJointLoadsPanel(TBLoadsPanel):
    """The Loads tab: the forces of one bar at a time, and what reaches the node."""

    def __init__(self, editor: FreeJointEditor) -> None:
        super(TBLoadsPanel, self).__init__(FreeJointLoads(editor), intro=(
            "Fuerzas de servicio de cada barra, en sus propios ejes y en la sección que se da en "
            "sus datos: N positiva en tracción, Vy y Vz a lo largo de sus ejes y y z, Mx, My y Mz "
            "alrededor de ellos, tal como actúan sobre el extremo de la barra. Un número sin "
            "unidad se toma en las unidades del proyecto."))
        self.setProperty("help_topic", HELP_TOPIC)
        self.setProperty("help_section", H_LOADS)
        self.bar_box = QComboBox()
        self.bar_box.activated.connect(lambda i: self.set_bar(str(self.bar_box.itemData(i))))
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("<b>Barra</b>")))
        row.addWidget(self.bar_box, 1)
        self.layout().insertLayout(1, row)
        self.layout().addWidget(QLabel(tr("<b>Lo que llega al nudo</b> (ejes del nudo)")))
        self.balance = QTableWidget(0, 8)
        self.balance.setHorizontalHeaderLabels(
            [tr("Combinación"), "Fx", "Fy", "Fz", "Mx", "My", "Mz", tr("Equilibrio")])
        self.balance.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.balance.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.layout().addWidget(self.balance, 2)

    def result_heads_hidden(self) -> None:
        """The forces that the bar does not bring are not shown."""
        hidden = self.source.hidden()
        for i, key in enumerate(fj.CASE_KEYS):
            self.combos.setColumnHidden(3 + i, key in hidden)

    def set_bar(self, name: str) -> None:
        self.source.bar = name
        self.refresh()

    def refresh(self) -> None:
        members = self.source.editor.data.get("members") or []
        names = [str(m.get("name")) for m in members]
        if self.source.bar not in names:
            self.source.bar = next((str(m["name"]) for m in members if not m.get("supported")),
                                   names[0] if names else "")
        self.bar_box.clear()
        for m in members:
            text = str(m.get("name"))
            if m.get("supported") and fj.goes_on(m):
                text += " (" + tr("sostiene el nudo: N es la fuerza que sigue por la barra") + ")"
            elif m.get("supported"):
                text += " (" + tr("sostiene el nudo: solo para comprobar el equilibrio") + ")"
            self.bar_box.addItem(text, m.get("name"))
        self.bar_box.setCurrentIndex(self.bar_box.findData(self.source.bar))
        super().refresh()
        self._fill_balance()

    def _fill_balance(self) -> None:
        self.balance.setRowCount(0)
        editor, units = self.source.editor, self.source.units
        for name, b in editor.balances():
            r = self.balance.rowCount()
            self.balance.insertRow(r)
            state = tr("No cierra") if b.unbalanced else tr("Cierra") if b.given else "—"
            cells = [name, *(fmt(float(v), Kind.FORCE, units) for v in b.force),
                     *(fmt(float(v), Kind.MOMENT, units) for v in b.moment), state]
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if c == 7 and b.given:
                    item.setForeground(QColor("#d03040" if b.unbalanced else "#2e9e4f"))
                self.balance.setItem(r, c, item)


# ------------------------------------------------------------------------- editor
class FreeJointEditor(ThroughBoltEditor):
    """The widgets of the free joint selected in the project tree."""

    selected = Signal()
    """Another bar or operation was selected in its list (the 3D view shows it)."""
    PAGES = {"Identificación": [
        ARField(("name",), "Nombre de la conexión", "name", help=H_IDEA,
                tip="Por ejemplo: NL-1, nudo eje C-4"),
        ARField(("curves",), "Curvas de las barras con CalculiX", "bool", help=H_CURVES,
                tip="Momento-giro o fuerza-desplazamiento de cada barra con carga: un modelo más "
                    "por barra")]}
    LOADS = FreeJointLoadsPanel

    class FORM(ARForm):
        HELP_TOPIC = HELP_TOPIC
        SECTIONS = {"Identificación": H_IDEA}
        NOTES: dict[str, str] = {}

        def _enable(self, data: dict[str, Any]) -> None:
            """Every field applies."""

    def __init__(self, state) -> None:
        self.failed: int | None = None
        self.selection: tuple[str, int] = ("", -1)
        self.bars = self.operations = None
        super().__init__(state)
        self.bars = RowsPage(self, "members", {"member": MEMBER_FIELDS}, H_BARS)
        self.operations = RowsPage(self, "operations", OPERATION_FIELDS, H_OPS)
        for name, page in ((BARS, self.bars), (OPERATIONS, self.operations)):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            self.pages[name] = scroll
        self.detailing: list = []
        self.requirements: list = []
        """Of the seismic design (:mod:`openfemconex.free_joint_seismic`)."""
        self.curves: list = []
        """Of the last solution (``free_joint_curves.FreeCurve``)."""
        self.values = QTableWidget(0, 4)
        """Forces and strains of the model, besides the checks."""
        self.values.setHorizontalHeaderLabels([tr(h, "column") for h in (
            "Combinación", "Pieza", "Resultado", "Valor")])
        self.values.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.values.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents)

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    # -- data
    def replace(self, data: dict[str, Any]) -> None:
        """Another version of the whole entry (one step of the history)."""
        if data == self.data:
            return
        self.data = data
        self.state.set_connection(self.index, self.data)
        if self.results:
            self.stale = True
        self.refresh()
        self.changed.emit()
        self.results_changed.emit()

    def refresh(self) -> None:
        self._validate()
        super().refresh()
        for page in (self.bars, self.operations):
            if page is not None:
                page.refresh()

    def select(self, key: str, index: int) -> None:
        self.selection = (key, index)
        self.selected.emit()

    def draft(self):
        return fj.draft(self.data, self.state.units)

    def connection(self):
        return fj.build(self.data, self.state.units)

    def _validate(self) -> None:
        self.failed = None
        try:
            self.failed = self.draft()[1].failed
        except Exception:  # super() words it
            pass
        super()._validate()

    def combination_list(self) -> list:
        return fj.combinations(self.data, self.state.units)

    def fem_sides(self) -> list:
        """(label, FemSide): one model by combination, so its name is enough."""
        return [(r.combo.name, s) for r in self.results for s in r.fem]

    def balances(self) -> list[tuple[str, fj.Balance]]:
        """Combination and what reaches the node; empty while the data are not valid."""
        try:
            joint = self.draft()[0]
            if joint is None:
                return []
            return [(c.name, fj.balance(joint, c)) for c in self.combination_list()]
        except Exception:  # the loads are being edited: their table says why
            return []

    def unbalanced(self) -> list[str]:
        return [name for name, b in self.balances() if b.unbalanced]

    # -- results
    def run(self) -> list:
        """The layout, that needs no model, and the combinations still without checks."""
        self.curves = []
        source, combos = resolve(self.connection()), self.combination_list()
        self.detailing = layout(source, fj.piece_label)
        self.requirements = seismic.requirements(source, self.roles(), combos)
        first = [fj.ComboResult(fj.Combination(DETAIL_COMBO, Method.LRFD), checks=self.detailing)]
        if self.requirements:
            first.append(fj.ComboResult(fj.Combination(seismic.COMBO, Method.LRFD),
                                        checks=self.requirements))
        return [*first, *(fj.ComboResult(c) for c in combos)]

    def joint_results(self) -> fj.JointResults:
        apart = (DETAIL_COMBO, seismic.COMBO)
        return fj.JointResults([r for r in self.results if r.combo.name not in apart],
                               self.detailing, self.seismic_checks(), list(self.curves))

    def roles(self) -> dict[str, seismic.Role]:
        """Of its members in the seismic system."""
        return seismic.roles(self.data, self.state.units)

    def seismic_checks(self) -> list:
        """The requirements, and the drift of the curves already solved."""
        if not self.requirements:
            return []
        return [*self.requirements,
                *seismic.drift_checks(self.connection(), self.roles(), self.curves)]

    def curve_keys(self) -> list[str]:
        """Curves that "Resolver" adds."""
        return curve_keys(self.connection(), self.combination_list()) \
            if self.data.get("curves", True) else []

    def add_curve(self, curve) -> None:
        self.curves = sorted([c for c in self.curves if c.key != curve.key] + [curve],
                             key=lambda c: c.key)
        for r in self.results:
            if r.combo.name == seismic.COMBO:
                r.checks = self.seismic_checks()
        self._fill_checks()
        self.results_changed.emit()

    def _fill_checks(self) -> None:
        super()._fill_checks()
        table, units = self.values, self.state.units
        table.setRowCount(0)
        for res in self.results:
            for side in res.fem:
                for piece, what, value, kind in fj.result_rows(side):
                    row = table.rowCount()
                    table.insertRow(row)
                    text = f"{100 * value:.2f} %" if kind is None else fmt(value, kind, units)
                    for c, cell in enumerate((res.combo.name, piece, tr(what), text)):
                        table.setItem(row, c, QTableWidgetItem(cell))

    def verdict(self):
        """It only passes with every loaded combination solved."""
        results = self.joint_results()
        return results.ok, worst(results.all_checks())

    def missing(self) -> list[str]:
        """Loaded combinations without a solved model, when nothing solved fails: the joint has
        no verdict yet."""
        results = self.joint_results()
        return results.missing if passes(results.all_checks()) else []

    def _report_args(self) -> tuple:
        return (self.data, self.joint_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return free_joint_report.report_html(
            *self._report_args(), figures=folder, figure_base=figure_base, picture=picture,
            fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return free_joint_report.report_docx(
            path, figure_dir, *self._report_args(), figures=self.help_dir(), picture=picture,
            fem_figures=fem_figures)

    def status(self) -> tuple[str, str]:
        if self.error:
            return tr("Datos no válidos: {error}", error=self.error), "#d03040"
        if self.stale:
            return tr("Los resultados están desactualizados: vuelva a calcular."), "#d08020"
        bad = self.unbalanced()
        if bad:
            return tr("Las cargas no están en equilibrio en {names}: revise Cargas.",
                      names=", ".join(bad)), "#d08020"
        missing = self.missing() if self.results else []
        if missing:
            _, top = self.verdict()
            text = tr("Incompleto: falta resolver con CalculiX {names}.", names=", ".join(missing))
            if top is not None:
                text += " " + tr("Gobierna: {check}, ratio {ratio} ({combo})",
                                 check=check_title(top), ratio=f"{top.ratio:.2f}",
                                 combo=combo_text(top.combo))
            return text, "#d08020"
        return super().status()


class FLFemWorker(FemWorker):
    """The CalculiX runs of a free joint: the ticked combinations and the curves of its
    members."""

    curve_done = Signal(str, object)
    curve_failed = Signal(str, str)

    def __init__(self, joint, combos: list, out, *, curves: list[str] | tuple = (),
                 roles: dict[str, seismic.Role] | None = None, **kwargs) -> None:
        self.roles = roles or {}
        super().__init__(joint, combos, out, None,
                         solver=partial(fj.solve_combination, roles=self.roles),
                         extra_runs=len(curves), **kwargs)
        self.curves = list(curves)

    def extra_tasks(self) -> list:
        return [lambda k=key: self._curve(k) for key in self.curves]

    def _curve(self, key: str) -> None:
        from openfemconex.runner import CcxCancelled

        title = curve_title(key)
        try:
            curve = solve_curve(
                self.conn, key, self.out, ccx=self.ccx, threads=self.threads, cancel=self.cancel,
                fast=self.fast, settings=self.settings,
                started=lambda name, sta: self.started_combo.emit(name, str(sta)),
                progress=lambda text: self.stage.emit(f"{title}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.curve_failed.emit(key, f"{type(exc).__name__}: {exc}")
            return
        self.curve_done.emit(key, curve)
