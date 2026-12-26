# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Panels of a through-bolt connection: data forms, combinations, checks and traces.

The main window places these widgets in its own docks when a through-bolt
connection is selected in the project tree; the 3D view is the shared viewer.
"""

from __future__ import annotations

import copy
import threading
from dataclasses import dataclass
from html import escape
from typing import Any, NamedTuple

from openconex.core.checks import CheckResult
from openconex.core.materials import BOLTS, STEELS
from openconex.core.shapes import aisc_shapes
from openconex.report.builder import fmt
from openconex.units import Kind
from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QDoubleSpinBox,
    QFormLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from openfemconex import through_bolt_project as tbp
from openfemconex.gui.loads import CaseColumn, LoadsEditor, LoadsSource
from openfemconex.gui.own_section import offer
from openfemconex.gui.state import ProjectState
from openfemconex.i18n import tr
from openfemconex.own_sections import plate_steel
from openfemconex.report import check_title, clause_text, combo_text, expression_text
from openfemconex.units import with_unit

STRESS = {"fc", "fy", "grout_fc"}
FORCE = {"axial"}


@dataclass(frozen=True)
class TBField:
    path: tuple[str, ...]
    label: str
    kind: str = "text"
    """text (quantity), name, choice, beam, steel, bolt, bool, float."""
    options: tuple[tuple[str, str], ...] = ()
    """choice: (value, label) pairs."""
    tip: str = ""
    help: str = ""
    """Help section (Spanish heading of the connection's topic) that F1 opens for this
    field; empty: the section of its page."""

    @property
    def key(self) -> str:
        return self.path[-1]

    def quantity_kind(self) -> Kind:
        if self.key in STRESS:
            return Kind.STRESS
        if self.key in FORCE:
            return Kind.FORCE
        if self.key == "thickness" and self.path[0] != "member":
            return Kind.THICKNESS
        return Kind.LENGTH


EP = ("end_plate",)
BP = ("back_plate",)
MB = ("member",)
SH = ("shear",)
H_UI, H_PATH, H_SHEAR = "En la interfaz", "Camino de las fuerzas", \
    "1. Cortante: por fricción o con grout"
H_CONCRETE, H_FLEX, H_OPPOSITE = "2. Sección de concreto", "3. Flexión del muro o columna", \
    "4. Conexión opuesta"
H_EP, H_BP, H_MB, H_DATA_SHEAR = "Viga y placa de extremo", "Placa posterior", \
    "Muro o columna", "Cortante"
"""Sections of help topic 06 (Spanish headings) that F1 opens for the fields."""
PAGES: dict[str, list[TBField]] = {
    "Identificación": [
        TBField(("name",), "Nombre de la conexión", "name",
                tip="Por ejemplo: PP-1, muro eje 3", help=H_UI),
    ],
    "Viga": [
        TBField(("beam",), "Perfil", "beam", tip="Perfiles W, M, S y HP del catálogo AISC",
                help=H_PATH),
        TBField(("beam_grade",), "Acero", "steel", help=H_EP),
    ],
    "Placa de extremo": [
        TBField(EP + ("layout",), "Disposición", "choice",
                tuple((k.value, v) for k, v in tbp.LAYOUTS.items()), help=H_EP),
        TBField(EP + ("width",), "Ancho bp", help=H_EP),
        TBField(EP + ("thickness",), "Espesor tp", help=H_EP),
        TBField(EP + ("grade",), "Acero", "steel", help=H_EP),
        TBField(EP + ("bolt_diameter",), "Diámetro de los pernos", help=H_EP),
        TBField(EP + ("bolt_grade",), "Grado de los pernos", "bolt", help=H_EP),
        TBField(EP + ("gage",), "Gramil g", help=H_EP),
        TBField(EP + ("pf",), "pf (fila interior a la cara del patín)", help=H_EP),
        TBField(EP + ("pb",), "pb (entre filas interiores)",
                tip="Solo para las disposiciones con dos filas entre los patines", help=H_EP),
        TBField(EP + ("pf_o",), "pf,o (fila exterior al patín)",
                tip="Placas extendidas", help=H_EP),
        TBField(EP + ("pext",), "Extensión pext", tip="Placas extendidas", help=H_EP),
        TBField(EP + ("web_weld",), "Filete del alma",
                tip="Vacío: soldadura de penetración completa", help=H_EP),
        TBField(EP + ("flange_weld",), "Filete de los patines",
                tip="Vacío: soldadura de penetración completa", help=H_EP),
    ],
    "Placa posterior": [
        TBField(BP + ("width",), "Ancho", help=H_BP),
        TBField(BP + ("height",), "Alto", tip="Vacío: el alto de la placa de extremo + 50 mm",
                help=H_BP),
        TBField(BP + ("thickness",), "Espesor", help=H_CONCRETE),
        TBField(BP + ("grade",), "Acero", "steel", help=H_BP),
        TBField(BP + ("washer",), "Diámetro de arandela",
                tip="Vacío: el núcleo de apoyo es la placa misma", help=H_CONCRETE),
    ],
    "Muro o columna": [
        TBField(MB + ("kind",), "Tipo", "choice", (("wall", "Muro"), ("column", "Columna")),
                help=H_MB),
        TBField(MB + ("thickness",), "Espesor h (dirección de los pernos)", help=H_MB),
        TBField(MB + ("width",), "Ancho de la columna",
                tip="Solo columnas; un muro es continuo a los lados", help=H_MB),
        TBField(MB + ("fc",), "f'c", help=H_CONCRETE),
        TBField(MB + ("cover",), "Recubrimiento libre", help=H_FLEX),
        TBField(MB + ("vertical_diameter",), "Barras verticales, diámetro", help=H_FLEX),
        TBField(MB + ("vertical_spacing",), "Barras verticales, separación", help=H_FLEX),
        TBField(MB + ("horizontal_diameter",), "Barras horizontales, diámetro", help=H_FLEX),
        TBField(MB + ("horizontal_spacing",), "Barras horizontales, separación", help=H_FLEX),
        TBField(MB + ("fy",), "fy del refuerzo", help=H_FLEX),
        TBField(MB + ("cross_ties",), "Estribos que cruzan el espesor", "bool",
                tip="El puntal se revisa con βs = 0.75 en vez de 0.4", help=H_FLEX),
        TBField(MB + ("top",), "Distancia al extremo superior",
                tip="Vacío: el elemento continúa", help=H_MB),
        TBField(MB + ("bottom",), "Distancia al extremo inferior",
                tip="Vacío: el elemento continúa", help=H_MB),
        TBField(MB + ("axial",), "Carga axial (compresión +)", help=H_FLEX),
    ],
    "Viga opuesta": [
        TBField(("opposite", "beam"), "Perfil", "beam", help=H_OPPOSITE),
        TBField(("opposite", "beam_grade"), "Acero", "steel", help=H_OPPOSITE),
    ],
    "Cortante": [
        TBField(SH + ("type",), "Transferencia", "choice",
                (("friction", "Fricción"), ("grout", "Grout en las camisas")), help=H_SHEAR),
        TBField(SH + ("mu",), "Coeficiente de fricción μ", "float", help=H_SHEAR),
        TBField(SH + ("grout_length",), "Largo con grout ℓg", help=H_DATA_SHEAR),
        TBField(SH + ("grout_fc",), "f'c del grout", tip="Vacío: el f'c del concreto",
                help=H_DATA_SHEAR),
        TBField(SH + ("gap",), "Holgura g entre placa y grout", help=H_DATA_SHEAR),
    ],
}
NOTES = {
    "Viga opuesta": "Con viga del otro lado, su placa de extremo es la placa posterior: "
                    "usa la misma placa y los mismos pernos que la viga 1 (filas, gramil y "
                    "diámetro).",
    "Cortante": "Fricción: el cortante pasa por la compresión de cada cara (solo la "
                "compresión permanente según ACI 318 §22.9). Grout: los pernos se apoyan "
                "en el grout de la camisa; vea la ayuda.",
    "Placa posterior": "Placa corrida en la cara opuesta; no se usa cuando hay viga "
                       "opuesta.",
}


def _get(data: dict[str, Any], path: tuple[str, ...]) -> Any:
    node: Any = data
    for key in path:
        if not isinstance(node, dict):
            return ""
        node = node.get(key, "")
    return node


def _angle_labels() -> list[str]:
    """Angles (L) of the AISC catalogue."""
    return list(aisc_shapes().labels("L"))


def _beam_labels() -> list[str]:
    db = aisc_shapes()
    out: list[str] = []
    for t in ("W", "M", "S", "HP"):
        out += db.labels(t)
    return out


class TBForm(QWidget):
    """One page of fields of the current connection."""

    TOGGLES: dict[str, tuple[str, str, dict[str, Any]]] = {
        "Viga opuesta": ("opposite", "Hay una viga del otro lado (conexión opuesta)",
                         tbp.OPPOSITE),
    }
    """Pages with a check box that switches an optional block on (its key, the text
    and the block written when it is switched on)."""
    NOTES: dict[str, str] = NOTES
    HELP_TOPIC = "06"
    """File prefix of the help topic of this connection type (F1)."""
    SECTIONS: dict[str, str] = {
        "Identificación": "En la interfaz", "Viga": "Viga y placa de extremo",
        "Placa de extremo": "Viga y placa de extremo", "Placa posterior": "Placa posterior",
        "Muro o columna": "Muro o columna", "Viga opuesta": "4. Conexión opuesta",
        "Cortante": "Cortante",
    }
    """Help section (Spanish heading) of each page; a field may name its own (F1)."""

    def __init__(self, editor: ThroughBoltEditor, title: str, fields: list[TBField]) -> None:
        super().__init__()
        self.editor = editor
        self.fields = fields
        self.widgets: dict[tuple[str, ...], QWidget] = {}
        self._loading = False
        self.setProperty("help_topic", self.HELP_TOPIC)
        self.setProperty("help_section", self.SECTIONS.get(title, ""))
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"<b>{tr(title)}</b>"))
        self.toggle: QCheckBox | None = None
        self.block: str | tuple[str, ...] = ""
        if title in self.TOGGLES:
            self.block, text, self._default = self.TOGGLES[title]
            self.toggle = QCheckBox(tr(text))
            self.toggle.toggled.connect(self._block_toggled)
            layout.addWidget(self.toggle)
        form = QFormLayout()
        layout.addLayout(form)
        for f in fields:
            w = self._make(f)
            w.setToolTip(tr(f.tip))
            if getattr(f, "help", ""):
                w.setProperty("help_section", f.help)
            self.widgets[f.path] = w
            form.addRow(tr(f.label), w)
        if title in self.NOTES:
            note = QLabel(tr(self.NOTES[title]))
            note.setWordWrap(True)
            note.setStyleSheet("color: palette(mid);")
            layout.addWidget(note)
        layout.addStretch(1)

    def _make(self, f: TBField) -> QWidget:
        if f.kind in ("choice", "steel", "bolt", "beam", "angle"):
            box = QComboBox()
            if f.kind == "choice":
                for value, label in f.options:
                    box.addItem(tr(label), value)
                box.activated.connect(lambda i, f=f, b=box: self._commit(f, b.itemData(i)))
                return box
            if f.kind in ("beam", "angle"):
                box.setEditable(True)
                box.addItems(_beam_labels() if f.kind == "beam" else _angle_labels())
                box.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
                completer = box.completer()
                completer.setFilterMode(Qt.MatchFlag.MatchContains)
                completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            else:
                box.addItems(list(STEELS) if f.kind == "steel"
                             else [n for n in BOLTS if "F3125" in n])
            box.textActivated.connect(lambda text, f=f: self._commit(f, text))
            if box.isEditable():
                offer(box, lambda: self.editor.state.units)
            return box
        if f.kind == "bool":
            check = QCheckBox()
            check.toggled.connect(lambda on, f=f: self._commit(f, on))
            return check
        if f.kind == "float":
            spin = QDoubleSpinBox()
            spin.setRange(0.0, 1.5)
            spin.setDecimals(2)
            spin.setSingleStep(0.05)
            spin.valueChanged.connect(lambda v, f=f: self._commit(f, round(v, 3)))
            return spin
        edit = QLineEdit()
        if f.kind == "text":
            edit.setPlaceholderText(tr("valor con unidad, p. ej. 20 kip o 90 kN")
                                    if f.quantity_kind() is Kind.FORCE
                                    else tr("valor con unidad, p. ej. 1 in o 25 mm"))
        edit.editingFinished.connect(lambda f=f, e=edit: self._commit(f, e.text().strip()))
        return edit

    def _commit(self, f: TBField, value: Any) -> None:
        if self._loading:
            return
        if isinstance(value, str) and f.kind == "text":
            value = with_unit(value, f.quantity_kind(), self.editor.state.units)
        self.editor.update(f.path, value)

    @property
    def _block_path(self) -> tuple[str, ...]:
        return self.block if isinstance(self.block, tuple) else (self.block,)

    def _block_on(self, data: dict[str, Any]) -> bool:
        return bool(_get(data, self._block_path))

    def _block_toggled(self, on: bool) -> None:
        if not self._loading:
            self.editor.update(self._block_path, copy.deepcopy(self._default) if on else None)

    def refresh(self, data: dict[str, Any]) -> None:
        self._loading = True
        try:
            if self.toggle is not None:
                self.toggle.setChecked(self._block_on(data))
            for f in self.fields:
                value = _get(data, f.path)
                w = self.widgets[f.path]
                if self.toggle is not None:
                    w.setEnabled(self._block_on(data))
                if isinstance(w, QComboBox):
                    if f.kind == "choice":
                        w.setCurrentIndex(max(0, w.findData(value)))
                    elif w.isEditable():
                        w.setCurrentText(str(value))
                    else:
                        w.setCurrentIndex(max(0, w.findText(str(value))))
                elif isinstance(w, QCheckBox):
                    w.setChecked(bool(value))
                elif isinstance(w, QDoubleSpinBox):
                    w.setValue(float(value or 0.0))
                elif isinstance(w, QLineEdit):
                    w.setText("" if value is None else str(value))
            self._enable(data)
        finally:
            self._loading = False

    def _enable(self, data: dict[str, Any]) -> None:
        shear = _get(data, SH + ("type",))
        column = _get(data, MB + ("kind",)) == "column"
        layout = _get(data, EP + ("layout",))
        extended = layout.startswith("extended")
        two_rows = layout not in ("flush_2", "extended_4", "extended_4_stiffened")
        rules = {
            SH + ("mu",): shear != "grout", SH + ("grout_length",): shear == "grout",
            SH + ("grout_fc",): shear == "grout", SH + ("gap",): shear == "grout",
            MB + ("width",): column, EP + ("pf_o",): extended, EP + ("pext",): extended,
            EP + ("pb",): two_rows,
        }
        for path, on in rules.items():
            if path in self.widgets:
                self.widgets[path].setEnabled(on)
        if self.fields[0].path[0] == "back_plate":
            for w in self.widgets.values():
                w.setEnabled(not data.get("opposite"))


class ThroughBoltLoads(LoadsSource):
    """Cases and combinations of the through-bolt connection being edited (LRFD)."""

    columns = (CaseColumn("V", "V"), CaseColumn("M", "M", Kind.MOMENT),
               CaseColumn("P", "P"), CaseColumn("V2", "V2"),
               CaseColumn("M2", "M2", Kind.MOMENT), CaseColumn("P2", "P2"))
    methods = tbp.METHODS
    result_heads = ("V", "M", "P", "V2", "M2", "P2")

    def __init__(self, editor: ThroughBoltEditor) -> None:
        self.editor = editor

    @property
    def units(self):
        return self.editor.state.units

    def cases(self) -> list[dict[str, Any]]:
        return list(self.editor.data.get("cases") or [])

    def options(self) -> dict[str, Any]:
        opts = self.editor.data.get("combinations")
        return dict(opts) if isinstance(opts, dict) else {}

    def set_cases(self, cases: list[dict[str, Any]]) -> None:
        self.editor.update(("cases",), cases)

    def set_combinations(self, include_code: bool, custom: list[dict[str, Any]]) -> None:
        opts = self.options()
        opts["include_code"] = include_code
        if custom:
            opts["custom"] = custom
        else:
            opts.pop("custom", None)
        self.editor.update(("combinations",), opts)

    def set_methods(self, methods: list[str]) -> None:
        opts = self.options()
        opts["methods"] = methods
        self.editor.update(("combinations",), opts)

    def set_option(self, key: str, value: Any) -> None:
        opts = self.options()
        if value is None:
            opts.pop(key, None)
        else:
            opts[key] = value
        self.editor.update(("combinations",), opts)

    def combinations(self):
        from openfemconex.load_cases import load_combinations

        data = self.editor.data
        combos = {c.name: c for c in load_combinations(data.get("cases") or [],
                                                       self.options(), self.methods)}
        out = []
        for c in tbp.combinations(data, self.units):
            values = [(getattr(c, k), Kind.MOMENT if k.startswith("M") else Kind.FORCE)
                      for k in self.result_heads]
            out.append((combos[c.name], values))
        return out

    def hidden(self) -> set[str]:
        return set() if self.editor.data.get("opposite") else {"V2", "M2", "P2"}


class TBLoadsPanel(LoadsEditor):
    """The Loads tab of a through-bolt connection."""

    def __init__(self, editor: ThroughBoltEditor) -> None:
        super().__init__(ThroughBoltLoads(editor), intro=(
            "Casos de carga de servicio en la cara del muro o columna, como en la placa base: "
            "las combinaciones ASCE 7 (LRFD) se generan de sus tipos y se pueden editar o "
            "agregar propias. V positivo hacia abajo, M positivo con tracción arriba, P "
            "positiva en compresión; V2, M2 y P2 son de la viga opuesta. Un número sin unidad "
            "se toma en las unidades del proyecto."))
        self.result_heads_hidden()

    def result_heads_hidden(self) -> None:
        opposite = bool(self.source.editor.data.get("opposite"))
        for col in (6, 7, 8):
            self.combos.setColumnHidden(col, not opposite)

    def refresh(self) -> None:
        super().refresh()
        self.result_heads_hidden()


VERDICT = "verdict"


class Solved(NamedTuple):
    """Results of a connection, edited now or not."""

    results: list
    """Its ``ComboResult``: the load combinations and the other groups of checks."""
    names: list[str]
    """Names of the load combinations."""
    ok: bool
    worst: CheckResult | None
    fresh: bool
    """They are those of its current data."""


class ThroughBoltEditor(QObject):
    """The widgets of the through-bolt connection selected in the project tree."""

    changed = Signal()
    """The data of the connection changed (the 3D view follows)."""
    results_changed = Signal()

    PAGES: dict[str, list[TBField]] = PAGES
    """Pages of data fields; another connection type gives its own (and ``FORM``,
    ``LOADS``)."""
    FORM: type = TBForm
    LOADS: type = TBLoadsPanel

    def __init__(self, state: ProjectState) -> None:
        super().__init__()
        self.state = state
        self.index = -1
        self.data: dict[str, Any] = {}
        self.results: list[tbp.ComboResult] = []
        self.error = ""
        self.stale = False
        self._edition = ""
        self.forms = {name: self.FORM(self, name, fields)
                      for name, fields in self.PAGES.items()}
        self.pages: dict[str, QScrollArea] = {}
        for name, form in self.forms.items():
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(form)
            self.pages[name] = scroll
        self.combinations = self.LOADS(self)
        self.checks = QTableWidget(0, 7)
        self.checks.setHorizontalHeaderLabels([tr(h, "column") for h in (
            "Combinación", "Verificación", "Demanda", "Capacidad", "Ratio", "Estado",
            "Referencia")])
        header = self.checks.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.checks.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.checks.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.checks.itemSelectionChanged.connect(self._check_selected)
        self.trace = QTextBrowser()
        self._rows: list = []
        self._solved: tuple | None = None
        """Data and units when the results were computed."""
        self._names: list[str] = []
        """The load combinations of the results (they have other groups of checks too)."""
        self._kept: list[dict[str, Any]] = []
        """Results of the other connections of this type (see :meth:`_keep`)."""
        self._blank: dict[str, Any] | None = None

    # ------------------------------------------------------------------ results at hand
    RESULT_FIELDS = ("results", "_solved", "_names", "_edition", "detailing", "seismic", "geometry",
                     "requirements", "rotation", "blocked", "curve", "curves", "seismic_push")
    """Everything that a calculation leaves in the editor, in any of the types."""

    def _fields(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in self.RESULT_FIELDS if name in vars(self)}

    def _clear(self) -> None:
        for name, value in (self._blank or {}).items():
            setattr(self, name, copy.copy(value))
        self.results, self.stale = [], False

    def _keep(self) -> None:
        """Put aside the results at hand: the editor is going to another connection."""
        if self._blank is None:  # the first time there is nothing calculated
            self._blank = {} if self.results else {k: copy.copy(v)
                                                   for k, v in self._fields().items()}
        if self.results and self._solved is not None:
            self._kept = [k for k in self._kept if k["_solved"] != self._solved]
            self._kept.append({**self._fields(), VERDICT: self.verdict()})
        self._clear()

    def leave(self) -> None:
        """Stop editing the connection; its results are kept."""
        self._keep()
        self.index, self.data = -1, {}

    def forget(self) -> None:
        """Another project: nothing calculated before applies."""
        self.leave()
        self._kept = []

    def key_of(self, index: int) -> tuple:
        """Data and units of connection ``index``: what its results depend on."""
        return self.load(copy.deepcopy(self.state.connections()[index])), self.state.units

    def results_of(self, index: int) -> Solved | None:
        """Results of connection ``index``, edited now or not; None when it has none."""
        edition = self.state.settings.edition
        if index == self.index:
            if not self.results:
                return None
            return Solved(self.results, self._names, *self.verdict(),
                          not self.stale and self._edition == edition)
        key = self.key_of(index)
        found = next((k for k in self._kept if k["_solved"] == key), None)
        if found is None:
            return None
        return Solved(found["results"], found["_names"], *found[VERDICT],
                      found["_edition"] == edition)

    # ------------------------------------------------------------------ data
    def project_replaced(self, structural: bool) -> None:
        """The project changed under the editor (undo, redo or a removal): follow the
        connection, and keep its results only where they still apply. ``structural``:
        connections were added or removed, so the indexes moved."""
        if self.index < 0:
            return
        conns = [self.load(copy.deepcopy(c)) for c in self.state.connections()]
        if structural and conns[self.index:self.index + 1] != [self.data]:
            moved = next((i for i, c in enumerate(conns) if c == self.data), None)
            if moved is None:
                self.leave()
                self._fill_checks()
                return
            self.index = moved
        self.set_index(self.index)
        if self.results:
            self.stale = self._solved != self._solved_key()

    def _solved_key(self) -> tuple:
        return copy.deepcopy(self.data), self.state.units

    def set_index(self, index: int) -> None:
        conns = self.state.connections()
        if not 0 <= index < len(conns):
            self.leave()
            return
        another = index != self.index
        if another:
            self._keep()
        self.index = index
        self.data = self.load(copy.deepcopy(conns[index]))
        if another:
            key = self._solved_key()
            for name, value in next((k for k in self._kept if k["_solved"] == key),
                                    {}).items():
                if name != VERDICT:
                    setattr(self, name, value)
        self.refresh()

    @staticmethod
    def load(data: dict[str, Any]) -> dict[str, Any]:
        """The stored data of a connection, brought to the current format."""
        return tbp.migrate(data)

    def refresh(self) -> None:
        for form in self.forms.values():
            form.refresh(self.data)
        self.combinations.refresh()
        self._validate()
        self._fill_checks()

    def update(self, path: tuple[str, ...], value: Any) -> None:
        node = self.data
        for key in path[:-1]:
            if not isinstance(node.get(key), dict):
                node[key] = {}
            node = node[key]
        if value == "" and path[-1] not in ("name",):
            value = ""
        if node.get(path[-1]) == value:
            return
        node[path[-1]] = value
        plate_steel(self.data, path)
        self.state.set_connection(self.index, self.data)
        if self.results:
            self.stale = True
        self.refresh()
        self.changed.emit()
        self.results_changed.emit()

    def _validate(self) -> None:
        try:
            self.connection()
            self.combination_list()
            self.error = ""
        except Exception as exc:
            self.error = str(exc).strip().splitlines()[0] if str(exc).strip() else \
                type(exc).__name__

    def connection(self):
        return tbp.build(self.data, self.state.units)

    def combination_list(self) -> list:
        return tbp.combinations(self.data, self.state.units)

    def run(self) -> list:
        """Analytic results of every combination (``ComboResult``)."""
        return tbp.with_detailing(self.data, self.state.units,
                                  tbp.run(self.data, self.state.units,
                                          self.state.settings.edition))

    # ------------------------------------------------------------------ checks
    def calculate(self, keep_fem: bool = False) -> bool:
        """Analytic checks; ``keep_fem`` keeps the CalculiX results of the same data."""
        fem = {r.combo.name: r.fem for r in self.results} if keep_fem and not self.stale \
            else {}
        try:
            self.results = self.run()
            for r in self.results:
                r.fem = fem.get(r.combo.name, [])
        except Exception as exc:
            self.error = str(exc)
            self.results = []
            self._fill_checks()
            self.results_changed.emit()
            return False
        self.error, self.stale = "", False
        self._solved = self._solved_key()
        self._names = [c.name for c in self.combination_list()]
        self._edition = self.state.settings.edition
        self._fill_checks()
        self.results_changed.emit()
        return True

    def _fill_checks(self) -> None:
        table = self.checks
        table.setRowCount(0)
        self._rows = []
        units = self.state.units
        for res in self.results:
            for r in res.all_checks:
                row = table.rowCount()
                table.insertRow(row)
                ok = r.status.value != "ng"
                status = tr({"ok": "Cumple", "ng": "No cumple"}.get(r.status.value, "No rige"))
                cells = [combo_text(r.combo), check_title(r), fmt(r.demand, r.kind, units),
                         fmt(r.capacity, r.kind, units),
                         f"{r.ratio:.2f}" if r.applicable else "—", status, clause_text(r.clause)]
                for c, text in enumerate(cells):
                    item = QTableWidgetItem(text)
                    if c in (2, 3, 4):
                        item.setTextAlignment(Qt.AlignmentFlag.AlignRight
                                              | Qt.AlignmentFlag.AlignVCenter)
                    if c in (4, 5):
                        item.setForeground(QColor("#888888" if not r.applicable else
                                                  "#2e9e4f" if ok else "#d03040"))
                    table.setItem(row, c, item)
                self._rows.append(r)
        if not self._rows:
            self.trace.setHtml(tr("<p>Sin verificaciones todavía: use Análisis › Resolver.</p>"))

    def _check_selected(self) -> None:
        rows = self.checks.selectionModel().selectedRows()
        if not rows or rows[0].row() >= len(self._rows):
            return
        r = self._rows[rows[0].row()]
        from openfemconex.gui.main import plain_math

        units = self.state.units
        lines = "".join(
            f"<tr><td>{escape(plain_math(s.symbol))}</td>"
            f"<td>{escape(plain_math(expression_text(s.expression)))}</td>"
            f"<td align='right'>{escape(fmt(s.value, s.kind, units))}</td></tr>" for s in r.steps)
        ok = r.status.value != "ng"
        verdict = (tr("cumple") if ok else tr("no cumple")) if r.applicable else tr("no rige")
        color = ("#2e9e4f" if ok else "#d03040") if r.applicable else "#888888"
        self.trace.setHtml(
            f"<h3>{escape(check_title(r))}</h3><p>"
            + escape(tr("Combinación {name}. Referencia: {clause}.", name=combo_text(r.combo),
                        clause=clause_text(r.clause)))
            + "</p><p>" + tr("Demanda {d}, capacidad {c}, ratio <b>{r}</b>:",
                             d=escape(fmt(r.demand, r.kind, units)),
                             c=escape(fmt(r.capacity, r.kind, units)), r=f"{r.ratio:.2f}")
            + f" <span style='color:{color}'>{verdict}</span>.</p>"
            f"<table cellspacing='0' cellpadding='4' border='1'><tr><th>{tr('Símbolo')}</th>"
            f"<th>{tr('Expresión')}</th><th>{tr('Valor')}</th></tr>{lines}</table>")

    def attach_fem(self, combo: str, sides: list) -> None:
        for r in self.results:
            if r.combo.name == combo:
                r.fem = sides
        self._fill_checks()
        self.results_changed.emit()

    def fem_sides(self) -> list:
        """(label, FemSide) of every solved beam."""
        return [(f"{r.combo.name} · {tr(s.side)}", s) for r in self.results for s in r.fem]

    def fem_dir(self):
        import re

        name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(self.data.get("name", "conexion")))
        return self.state.output_dir() / name / "fem"

    def verdict(self) -> tuple[bool, CheckResult | None]:
        """Whether the connection passes, and the check that governs."""
        return (all(r.ok for r in self.results),
                max((r.worst for r in self.results if r.worst), key=lambda c: c.ratio,
                    default=None))

    def status(self) -> tuple[str, str]:
        """Text and colour for the status bar."""
        if self.error:
            return tr("Datos no válidos: {error}", error=self.error), "#d03040"
        if self.stale or (self.results and self._edition != self.state.settings.edition):
            return tr("Los resultados están desactualizados: vuelva a calcular."), "#d08020"
        if self.results:
            ok, worst = self.verdict()
            text = tr("Cumple" if ok else "No cumple")
            if worst is not None:
                text += ". " + tr("Gobierna: {check}, ratio {ratio} ({combo})",
                                  check=check_title(worst), ratio=f"{worst.ratio:.2f}",
                                  combo=combo_text(worst.combo))
            return text, "#2e9e4f" if ok else "#d03040"
        return tr("Listo. Sin resultados: use Análisis › Resolver."), ""

    @staticmethod
    def help_dir() -> str:
        """Folder of the help figures (the diagrams put in the report), in the language of
        the interface."""
        from importlib import resources

        from openfemconex.i18n import language

        root = resources.files("openfemconex.help") / "img"
        folder = root / language()
        return str(folder if folder.is_dir() else root / "es")

    def _report_args(self) -> tuple:
        return (self.data, self.results, self.state.units, self.state.data.get("info", {}),
                self.state.settings.edition)

    def report_html(self, figure_base: str = "", help_figures: bool | str = True,
                    fem_figures: dict | None = None, picture: bool = True) -> str:
        """``help_figures``: True for the help folder, or the folder (relative to the
        report) where they were copied."""
        folder = help_figures if isinstance(help_figures, str) else (
            self.help_dir() if help_figures else "")
        return tbp.report_html(*self._report_args(), figures=folder, figure_base=figure_base,
                               fem_figures=fem_figures, picture=picture)

    def report_docx(self, path, figure_dir, fem_figures: dict | None = None,
                    picture: bool = True):
        return tbp.report_docx(path, figure_dir, *self._report_args(),
                               figures=self.help_dir(), fem_figures=fem_figures,
                               picture=picture)


class FemWorker(QThread):
    """Solves the combinations of a connection with CalculiX, several at a time (see
    openfemconex.parallel).

    ``solver`` is the ``solve_combination`` of the connection type (through-bolts by
    default). Subclasses add runs of their own (a moment-rotation curve) with
    ``extra_tasks``; they run alongside the combinations."""

    combo_done = Signal(str, object)
    combo_failed = Signal(str, str)
    stage = Signal(str)
    started_combo = Signal(str, str)
    """Name of a CalculiX run and its .sta file."""
    cancelled = Signal()

    def __init__(self, conn, combos: list, out, edition, ccx: str | None = None,
                 fast: bool = False, threads: int | None = None, settings=None,
                 strain_limit: float = 0.05, solver=None, parallel: int = 0,
                 extra_runs: int = 0) -> None:
        from openfemconex.parallel import plan

        super().__init__()
        self.solver = solver
        self.conn, self.combos, self.out, self.edition = conn, combos, out, edition
        self.ccx, self.fast = ccx, fast
        self.settings, self.strain_limit = settings, strain_limit
        self.cancel = threading.Event()
        self.plan = plan(len(combos) + extra_runs, threads, parallel)
        """ccx runs at the same time and threads of each."""
        self.threads = self.plan.threads
        self._stopped = threading.Event()

    def extra_tasks(self) -> list:
        """Runs besides the combinations (callables without arguments)."""
        return []

    def _solve(self, combo) -> None:
        from openfemconex.runner import CcxCancelled
        from openfemconex.through_bolt_fem import solve_combination

        solve_combination = self.solver or solve_combination
        if self.cancel.is_set():
            return
        try:
            sides = solve_combination(
                self.conn, combo, self.out, ed=self.edition, ccx=self.ccx,
                threads=self.threads, cancel=self.cancel, fast=self.fast,
                settings=self.settings, strain_limit=self.strain_limit,
                started=lambda name, sta: self.started_combo.emit(name, str(sta)),
                progress=lambda text, n=combo.name: self.stage.emit(f"{n}: {text}"))
        except CcxCancelled:
            self._stopped.set()
            return
        except Exception as exc:
            self.combo_failed.emit(combo.name, f"{type(exc).__name__}: {exc}")
            return
        self.combo_done.emit(combo.name, sides)

    def run(self) -> None:
        from openfemconex.parallel import run_all

        # the extra runs (a curve) are the longest: start them first
        tasks = self.extra_tasks() + [lambda c=c: self._solve(c) for c in self.combos]
        run_all(tasks, self.plan.runs, self.cancel)
        if self._stopped.is_set() or self.cancel.is_set():
            self.cancelled.emit()
