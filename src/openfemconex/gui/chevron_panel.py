# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of the chevron braces: data forms, loads, checks and traces.

Built on the widgets of the braces at a beam-column joint; the pages of data (shapes, the
beam as a member, each brace, the gussets, the angles and the stiffeners), the load columns
and the help sections of each field (F1, help topic 17) are its own.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from typing import Any

from openconex.units import Kind
from PySide6.QtCore import Signal

from openfemconex import chevron_project as cp
from openfemconex import chevron_seismic as cs
from openfemconex.bracing_project import W_KINDS
from openfemconex.detailing import DETAIL_COMBO
from openfemconex.gui.bracing_panel import (
    ELECTRODES,
    HOLES,
    SYSTEMS,
    THREADS,
    TO_BEAM,
    ARField,
    ARForm,
    BracingEditor,
    brace_fields,
    brace_rules,
    w_fields,
    w_rules,
)
from openfemconex.gui.loads import CaseColumn
from openfemconex.gui.through_bolt_panel import (
    FemWorker,
    TBField,
    TBLoadsPanel,
    ThroughBoltEditor,
    ThroughBoltLoads,
    _get,
)
from openfemconex.i18n import tr

__all__ = ["NOTES", "PAGES", "CHFemWorker", "CHForm", "ChevronEditor", "enabled", "pages_used"]

F = ARField
H_UI, H_CONFIG, H_MEMBER = "Cargas y reporte", "Configuraciones", "Viga como miembro"
H_BRACE, H_GUSSET, H_METHOD = "Arriostres", "Cartela", "Métodos de reparto"
H_LAP, H_ANGLES, H_STIFF = "HSS empernado con una placa", "Cartela empernada a la viga", \
    "Atiezadores"
H_W = "Arriostre de perfil W"
H_CURVES = "Curvas fuerza-desplazamiento"
H_PLATES, H_FORCES = "Refuerzo de la sección neta", "Cómo viaja la fuerza"
"""Sections of help topic 17 (Spanish headings) that F1 opens for the fields."""
CONFIG = tuple(cp.CONFIGURATIONS.items())
METHOD = tuple(cp.STRESS_METHODS.items())
MB, BO, BA, ST = ("member",), ("bolts",), ("beam_angles",), ("stiffeners",)
H_SEISMIC = "Diseño sísmico"
CLEARANCES = tuple(cs.CLEARANCES.items())
SE = ("seismic",)


def _brace_page(key: str) -> list[TBField]:
    fields = [replace(f, help=H_LAP if f.key.startswith("lap_") else
                      H_PLATES if f.key.startswith("plate_") else
                      H_SEISMIC if f.key in ("length", "k_brace") else H_BRACE)
              for f in brace_fields(key)]
    fields = [replace(f, tip="Sobre el eje del arriostre, desde el punto de trabajo")
              if f.key == "tip" else
              replace(f, tip="De extremo a extremo. El diseño sísmico lo necesita")
              if f.key == "length" else f for f in fields]
    if key.endswith("_left"):
        fields.insert(0, F((key, "same"), "Igual al arriostre derecho", "bool", help=H_BRACE))
    return fields


def _gusset_page(role: str) -> list[TBField]:
    g = (f"{role}_gusset",)
    return [
        F(g + ("thickness",), "Espesor", help=H_GUSSET),
        F(g + ("right_edge",), "Largo en la viga a la derecha", help=H_GUSSET,
          tip="Desde el punto de trabajo. El contorno se cierra solo alrededor de los "
              "arriostres"),
        F(g + ("left_edge",), "Largo en la viga a la izquierda", help=H_GUSSET,
          tip="Vacío: igual que a la derecha"),
        F(g + ("edge",), "Más allá de la unión, a lo largo del arriostre", help=H_GUSSET),
        F(g + ("side",), "Más allá de la unión, a cada lado", help=H_GUSSET),
        F(g + ("k",), "K de la cartela a compresión", "float", help=H_GUSSET,
          tip="Factor de longitud efectiva de la franja de Whitmore"),
        F(g + ("to_beam",), "Unión a la viga", "choice", TO_BEAM, help=H_ANGLES),
        F(g + ("beam_weld",), "Filete a la viga (dos caras)", help=H_GUSSET),
        F(g + ("beam_rows",), "Ángulos a la viga: pernos por línea", "int", minimum=2,
          maximum=30, help=H_ANGLES),
        F(g + ("beam_start",), "Ángulos a la viga: desde el extremo izquierdo", help=H_ANGLES,
          tip="Desde el extremo izquierdo de la cartela. Vacío: centrados"),
        F(g + ("beam_gap",), "Ángulos a la viga: holgura bajo la cartela", help=H_ANGLES,
          tip="Entre el borde de la cartela y el ala de la viga"),
        F(g + ("zone",), "Largo z de las zonas de los extremos", help=H_METHOD,
          tip="Solo con el método de esfuerzo concentrado, sin atiezadores. Vacío: el que "
              "mejor equilibra la viga, la cartela y la soldadura"),
        F(g + ("work_point",), "Del ala de la viga al punto de trabajo", help=H_FORCES,
          tip="Hacia dentro de la viga. Vacío: en su eje"),
    ]


BRACE_PAGES = {key: cp.BRACE_TITLES[key] for key in cp.BRACES}
W_PAGES = {key: title.replace("Arriostre", "Piezas del W")
           for key, title in cp.BRACE_TITLES.items()}
"""Pages of the parts of the W-shape braces."""
GUSSET_PAGES = dict(cp.GUSSET_TITLES)
SHAPES, MEMBER, ANGLES, STIFFENERS = "Perfiles", "Viga como miembro", "Cartela a la viga", \
    "Atiezadores"
SEISMIC = "Sismo"
PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        F(("name",), "Nombre de la conexión", "name", help=H_UI,
          tip="Por ejemplo: CH-1, eje B, nivel 2"),
        F(("curves",), "Curvas de la unión con CalculiX", "bool", help=H_CURVES,
          tip="Fuerza-desplazamiento de los dos arriostres de cada cartela, uno tirado y el "
              "otro empujado: un modelo más por cartela, o dos si los arriostres son "
              "distintos"),
    ],
    SHAPES: [
        F(("configuration",), "Configuración", "choice", CONFIG, help=H_CONFIG),
        F(("method",), "Reparto del momento en la viga", "choice", METHOD, help=H_METHOD),
        F(("beam",), "Viga", "beam", help=H_MEMBER),
        F(("beam_grade",), "Acero de la viga", "steel", help=H_MEMBER),
        F(("plate_grade",), "Acero de cartelas, ángulos y atiezadores", "steel", help=H_GUSSET),
        F(("electrode",), "Electrodo", "choice", ELECTRODES, help=H_GUSSET),
    ],
    MEMBER: [
        F(MB + ("span",), "Luz de la viga", help=H_MEMBER,
          tip="Vacío: no se verifican la flexión ni la fuerza axial de la viga"),
        F(MB + ("position",), "Del apoyo izquierdo al punto de trabajo", help=H_MEMBER,
          tip="Vacío: en el centro de la luz"),
        F(MB + ("Lb",), "L_b: longitud sin arriostrar, flexión", help=H_MEMBER,
          tip="Entre puntos con arriostramiento lateral. Vacío: la luz"),
        F(MB + ("Cb",), "C_b", "name", help=H_MEMBER, tip="Vacío: 1.0"),
        F(MB + ("Ly",), "L_y: longitud de pandeo, eje débil", help=H_MEMBER,
          tip="Vacío: igual a L_b"),
        F(MB + ("Lz",), "L_z: longitud de pandeo, torsión", help=H_MEMBER,
          tip="Vacío: igual a L_y"),
    ],
    BRACE_PAGES["lower_right"]: _brace_page("lower_right"),
    W_PAGES["lower_right"]: w_fields("lower_right"),
    BRACE_PAGES["lower_left"]: _brace_page("lower_left"),
    W_PAGES["lower_left"]: w_fields("lower_left"),
    GUSSET_PAGES["lower"]: _gusset_page("lower"),
    BRACE_PAGES["upper_right"]: _brace_page("upper_right"),
    W_PAGES["upper_right"]: w_fields("upper_right"),
    BRACE_PAGES["upper_left"]: _brace_page("upper_left"),
    W_PAGES["upper_left"]: w_fields("upper_left"),
    GUSSET_PAGES["upper"]: _gusset_page("upper"),
    ANGLES: [
        F(BO + ("bolt_diameter",), "Diámetro de los pernos", help=H_ANGLES),
        F(BO + ("bolt_grade",), "Grado", "bolt", help=H_ANGLES),
        F(BO + ("bolt_threads",), "Rosca", "choice", THREADS, help=H_ANGLES),
        F(BO + ("hole",), "Agujero", "choice", HOLES, help=H_ANGLES),
        F(BO + ("spacing",), "Separación a lo largo de la viga", help=H_ANGLES),
        F(BO + ("lev",), "Del último perno al extremo del ángulo", help=H_ANGLES),
        F(BA + ("thickness",), "Espesor de los ángulos", help=H_ANGLES),
        F(BA + ("a",), "Del ala de la viga a los pernos de la cartela (a)", help=H_ANGLES),
        F(BA + ("leh",), "De los pernos de la cartela al borde (l_eh)", help=H_ANGLES,
          tip="Del ángulo; el borde de la cartela queda a la distancia a menos la holgura"),
        F(BA + ("gage",), "Gramil en el ala de la viga", help=H_ANGLES,
          tip="Entre las dos líneas de pernos del ala, a cada lado del alma"),
        F(BA + ("outstanding_leg",), "Ala del ángulo sobre la viga", help=H_ANGLES),
    ],
    STIFFENERS: [
        F(ST + ("use",), "Atiezadores en los extremos de la cartela", "bool", help=H_STIFF,
          tip="Solo con el método de esfuerzo concentrado"),
        F(ST + ("thickness",), "Espesor", help=H_STIFF),
        F(ST + ("width",), "Ancho desde el alma", help=H_STIFF),
        F(ST + ("inset",), "Del extremo de la cartela al atiezador", help=H_STIFF,
          tip="Al centro del atiezador; las zonas de los extremos miden el doble"),
        F(ST + ("weld",), "Filete al alma y al ala (dos caras)", help=H_STIFF),
        F(ST + ("clip",), "Recorte de la esquina", help=H_STIFF),
        F(ST + ("full_depth",), "De todo el peralte de la viga", "bool", help=H_STIFF),
    ],
    SEISMIC: [
        F(SE + ("system",), "Pórtico arriostrado", "choice", SYSTEMS, help=H_SEISMIC,
          tip="Agrega las fuerzas de capacidad de los arriostres y los requisitos de la unión y "
              "de la viga"),
        F(SE + ("clearance",), "Zona libre de la cartela", "choice", CLEARANCES,
          help=H_SEISMIC, tip="Para que el extremo del arriostre gire fuera del plano (SCBF)"),
        F(SE + ("limited_beam",), "Viga: tracción limitada a la compresión esperada", "bool",
          help=H_SEISMIC, tip="SCBF, Excepción (d) de §F2.3: viga más ligera, que puede fluir "
                              "junto a la cartela"),
        F(SE + ("brace_strength",), "Arriostramiento lateral de la viga: resistencia",
          help=H_SEISMIC, tip="Disponible en cada ala, en el punto de trabajo. Vacío: solo se "
                              "informa la que necesita"),
        F(SE + ("brace_stiffness",), "Arriostramiento lateral de la viga: rigidez",
          help=H_SEISMIC, tip="Por ejemplo, 20 kN/mm. Vacío: solo se informa la que necesita"),
    ],
}
NOTES = {
    SHAPES: "Los dos arriostres de cada cartela llegan en el plano del alma de la viga.",
    MEMBER: "Viga simplemente apoyada. En Cargas, V y M son los de sus propias cargas en el "
            "punto de trabajo: los de los arriostres los agrega el programa.",
    BRACE_PAGES["lower_right"]: "El ángulo y la punta se miden desde el punto de trabajo, en el "
                                "eje de la viga si no se da otro.",
    BRACE_PAGES["upper_right"]: "El ángulo y la punta se miden desde el punto de trabajo, en el "
                                "eje de la viga si no se da otro.",
    **dict.fromkeys(W_PAGES.values(),
                    "El arriostre termina antes de la cartela y estas piezas pasan su fuerza. La "
                    "punta del arriostre es aquí el extremo de las piezas."),
    GUSSET_PAGES["lower"]: "Un largo mayor sobre la viga reduce el efecto chevrón.",
    GUSSET_PAGES["upper"]: "Un largo mayor sobre la viga reduce el efecto chevrón.",
    ANGLES: "Ángulos dobles sobre el ala de la viga, iguales en las dos cartelas; la cantidad de "
            "pernos y el inicio se dan en cada cartela.",
    STIFFENERS: "Un par en cada extremo de la cartela, a los dos lados del alma: toman las "
                "fuerzas concentradas del momento.",
    SEISMIC: "Necesita un caso de carga de tipo E, la luz de la viga, el largo de cada arriostre "
             "y, en OCBF, combinaciones con sobrerresistencia (Ω0).",
}


class CHForm(ARForm):
    NOTES = NOTES
    HELP_TOPIC = "17"
    SECTIONS = {"Identificación": H_UI, SHAPES: H_CONFIG, MEMBER: H_MEMBER, ANGLES: H_ANGLES,
                STIFFENERS: H_STIFF, SEISMIC: H_SEISMIC,
                **dict.fromkeys(BRACE_PAGES.values(), H_BRACE),
                **dict.fromkeys(W_PAGES.values(), H_W),
                **dict.fromkeys(GUSSET_PAGES.values(), H_GUSSET)}

    def _commit(self, f: TBField, value: Any) -> None:
        if f.key == "same" and not value and not self._loading:
            # the left brace starts from the data it was repeating
            data, key = self.editor.data, f.path[0]
            if _get(data, f.path):
                self.editor.update((key,), {**copy.deepcopy(dict(cp.brace_block(data, key))),
                                            "same": False})
            return
        super()._commit(f, value)

    def refresh(self, data: dict[str, Any]) -> None:
        """A left brace that repeats the right one shows its data."""
        key = self.fields[0].path[0]
        if key in cp.BRACES and _get(data, (key, "same")):
            data = {**data, key: {**cp.brace_block(data, key), "same": True}}
        super().refresh(data)

    def _enable(self, data: dict[str, Any]) -> None:
        for path, on in enabled(data).items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)


def enabled(data: dict[str, Any]) -> dict[tuple[str, ...], bool]:
    """Which fields apply to ``data``."""
    span, concentrated = cp.has_span(data), cp.concentrated(data)
    stiffened, seismic = cp.stiffened(data), cs.system(data)
    out: dict[tuple[str, ...], bool] = {
        MB + (key,): span for key in ("position", "Lb", "Cb", "Ly", "Lz")}
    for key in cp.BRACES:
        role = key.split("_")[0]
        own = not (key.endswith("_left") and _get(data, (key, "same")))
        on = role in cp.roles(data)
        out.update(brace_rules(data, key, on and own, bool(seismic)))
        out.update(w_rules(data, key, on and own))
        if key.endswith("_left"):
            out[(key, "same")] = on
    for role in cp.ROLES:
        g, on = (f"{role}_gusset",), role in cp.roles(data)
        angles = _get(data, g + ("to_beam",)) == "angles"
        out.update({f.path: on for f in _gusset_page(role)})
        out[g + ("beam_weld",)] = on and not angles
        out.update({g + (key,): on and angles for key in ("beam_rows", "beam_start", "beam_gap")})
        out[g + ("zone",)] = on and concentrated and not stiffened
    out.update({f.path: cp.bolted(data) for f in PAGES[ANGLES]})
    out.update({f.path: stiffened for f in PAGES[STIFFENERS]})
    out[ST + ("use",)] = concentrated
    out.update({SE + (key,): seismic == "SCBF" for key in ("clearance", "limited_beam")})
    out.update({SE + (key,): bool(seismic) for key in ("brace_strength", "brace_stiffness")})
    return out


def is_w(data: dict[str, Any], key: str) -> bool:
    """Whether the brace ``key`` is a W shape with its own data."""
    own = not (key.endswith("_left") and _get(data, (key, "same")))
    return own and _get(data, (key, "kind")) in W_KINDS


def pages_used(data: dict[str, Any]) -> list[str]:
    """Geometry pages that apply to ``data``, in ribbon order."""
    out = [SHAPES, MEMBER]
    for role in cp.ROLES:
        if role in cp.roles(data):
            for key in (f"{role}_right", f"{role}_left"):
                out += [BRACE_PAGES[key], *([W_PAGES[key]] if is_w(data, key) else [])]
            out.append(GUSSET_PAGES[role])
    return [*out, *([ANGLES] if cp.bolted(data) else []),
            *([STIFFENERS] if cp.concentrated(data) else []), SEISMIC]


class ChevronLoads(ThroughBoltLoads):
    """Cases and combinations of the chevron connection being edited (LRFD or ASD)."""

    columns = tuple(CaseColumn(k, cp.CASE_LABELS[k], Kind.MOMENT if k == "M" else Kind.FORCE)
                    for k in cp.CASE_KEYS)
    methods = cp.METHODS
    result_heads = tuple(cp.CASE_LABELS[k] for k in cp.CASE_KEYS)

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        # those of capacity design stand for one of the generated combinations
        return [(combos[c.seismic.base if c.seismic else c.name].model_copy(
                    update={"name": c.name, "source": c.source}),
                 [(c.values.get(col.key, 0.0), col.kind) for col in self.columns])
                for c in cp.combinations(data, self.units)]

    def hidden(self) -> set[str]:
        return set(cp.CASE_KEYS) - set(cp.used_keys(self.editor.data))


class CHLoadsPanel(TBLoadsPanel):
    """The Loads tab of a chevron connection."""

    def __init__(self, editor: ChevronEditor) -> None:
        super(TBLoadsPanel, self).__init__(ChevronLoads(editor), intro=(
            "Casos de carga de servicio. P: fuerza de cada arriostre, inferior o superior, a la "
            "derecha o a la izquierda (tracción positiva, compresión negativa). De la viga, en el "
            "punto de trabajo y solo por sus propias cargas: V cortante, M momento (positivo con "
            "tracción abajo) y N fuerza axial a la izquierda de la unión (tracción positiva). Sin "
            "N, la viga reparte por mitades la fuerza horizontal de los arriostres. Las "
            "combinaciones ASCE 7 (LRFD o ASD) se generan de los tipos, con el viento y el sismo "
            "en los dos sentidos. Un número sin unidad se toma en las unidades del proyecto."))
        self.result_heads_hidden()

    def result_heads_hidden(self) -> None:
        hidden = self.source.hidden()
        for i, key in enumerate(cp.CASE_KEYS):
            self.combos.setColumnHidden(3 + i, key in hidden)


class ChevronEditor(ThroughBoltEditor):
    """The widgets of the chevron connection selected in the project tree."""

    PAGES = PAGES
    FORM = CHForm
    LOADS = CHLoadsPanel
    BRACE = cp.BRACE

    def __init__(self, state) -> None:
        super().__init__(state)
        self.detailing: list = []
        self.curves: list = []
        """Curves (``ar_curves.ARCurve``) of the last solution."""
        self.requirements: list = []
        """Those of AISC 341-22 that do not depend on the loads."""

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        return data

    set_brace_kind = BracingEditor.set_brace_kind
    set_w_part = BracingEditor.set_w_part

    def connection(self):
        return cp.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return cp.combinations(self.data, self.state.units)

    def curve_runs(self) -> list[str]:
        """Runs of the curves that "Resolver" adds."""
        return cp.curve_runs(self.data, self.connection())

    def add_curves(self, curves: list) -> None:
        new = {c.key for c in curves}
        self.curves = sorted([c for c in self.curves if c.key not in new] + curves,
                             key=lambda c: c.key.split(".")[:2] + [c.key.endswith("compression")])
        self.results_changed.emit()

    def run(self) -> list:
        self.curves = []
        res = cp.run(self.data, self.state.units)
        self.detailing, self.requirements = res.detailing, res.seismic
        out = [cp.ComboResult(cp.Combination(DETAIL_COMBO), res.detailing), *res.combos]
        if res.seismic:
            out.insert(1, cp.ComboResult(cp.Combination(cs.SEISMIC_COMBO), res.seismic))
        return out

    def chevron_results(self) -> cp.ChevronResults:
        combos = [r for r in self.results
                  if r.combo.name not in (DETAIL_COMBO, cs.SEISMIC_COMBO)]
        return cp.ChevronResults(combos, self.detailing, list(self.curves), self.requirements)

    def _report_args(self) -> tuple:
        return (self.data, self.chevron_results(), self.state.units,
                self.state.data.get("info", {}))

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return cp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                              picture=picture, fem_figures=fem_figures)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return cp.report_docx(path, figure_dir, *self._report_args(), figures=self.help_dir(),
                              picture=picture, fem_figures=fem_figures)

    def summary(self) -> str:
        return cp.summary(self.data)


class CHFemWorker(FemWorker):
    """The CalculiX runs of a chevron connection: the ticked combinations and the curves
    alongside them."""

    curves_done = Signal(str, list)
    """Key of a run and its curves."""
    curves_failed = Signal(str, str)

    def __init__(self, joint, combos: list, out, edition, *, curves: list[str] | tuple = (),
                 **kwargs) -> None:
        from openfemconex import ch_fem

        super().__init__(joint, combos, out, edition, solver=ch_fem.solve_combination,
                         extra_runs=len(curves), **kwargs)
        self.curves = list(curves)
        """Keys of the runs to solve (``ch_curves.run_keys``)."""

    def extra_tasks(self) -> list:
        return [lambda k=key: self._curves(k) for key in self.curves]

    def _curves(self, key: str) -> None:
        from openfemconex import ch_curves
        from openfemconex.runner import CcxCancelled

        title = tr(ch_curves.run_title(key))
        try:
            curves = ch_curves.solve_run(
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
