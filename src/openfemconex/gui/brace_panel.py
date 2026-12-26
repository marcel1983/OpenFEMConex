# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Page of the braces at the base plate (Geometría › Arriostres).

One brace per face of the column (+x, −x, +y, −y). The page edits the ``braces`` list
of the OpenFEMConex additions (:func:`openfemconex.extras.parse_braces`): a switch per
face, the brace, its gusset, the bolts of an angle brace, the parts of a W-shape brace
(the fields of :func:`openfemconex.gui.bracing_panel.w_fields`) and the axial force of the
brace in each load case. Every field opens its section of help topic 09 with F1.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from openconex.core.materials import BOLTS
from openconex.core.shapes import aisc_shapes
from openconex.units import Kind
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QCompleter,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from openfemconex import bracing_w as bw
from openfemconex.gui.bracing_panel import H_W, PART_GRADES, w_fields, w_rules
from openfemconex.gui.bracing_panel import SECTION_LABELS as PART_LABELS
from openfemconex.gui.own_section import offer
from openfemconex.gui.state import ProjectState
from openfemconex.i18n import tr
from openfemconex.own_sections import kind_of
from openfemconex.units import convert_text, with_unit

__all__ = ["BRACE_FIELDS", "BraceEditor", "HELP_TOPIC", "H_REINFORCEMENT", "SYSTEMS",
           "default_brace"]

HELP_TOPIC = "09"
H_BRACE, H_GUSSET, H_BOLTS, H_LOADS = ("Arriostre", "Cartela", "Pernos del arriostre",
                                       "Cargas del arriostre")
H_SEISMIC = "Diseño sísmico"
H_REINFORCEMENT = "Refuerzo de la sección neta"
SYSTEMS = (("", "Ninguno (fuerzas del análisis)"),
           ("OCBF", "OCBF: pórtico arriostrado ordinario (AISC 341-22 F1)"),
           ("SCBF", "SCBF: pórtico arriostrado especial (AISC 341-22 F2)"))
FACES = ("+x", "-x", "+y", "-y")
KINDS = (("hss", "Tubo HSS o PIPE ranurado y soldado"), ("angle", "Ángulo simple apernado"),
         ("double_angle", "Ángulo doble apernado"), *bw.KINDS.items())
TYPICAL = {"hss": "HSS6X6X3/8", "L": "L4X4X1/2", "W": "W10X33"}
"""Section that a brace gets when it changes to another family of shapes."""


@dataclass(frozen=True)
class BraceField:
    path: tuple[str, ...]
    """Key of the value in the brace entry, e.g. ``("gusset", "thickness")``."""
    label: str
    default: Any
    kind: str = "length"
    """length, thickness, number, int, bool, choice, steel, section, text."""
    options: tuple[Any, ...] = ()
    tip: str = ""
    only: str = ""
    """``hss``, ``angle``, ``bolted`` (angles and W shapes) or ``w``: field shown for those
    kinds of brace only."""
    names: tuple[tuple[str, str], ...] = ()
    """``choice``: titles of the options."""

    @property
    def key(self) -> str:
        return "/".join(self.path)


def _f(path: str, *args: Any, **kw: Any) -> BraceField:
    return BraceField(tuple(path.split("/")), *args, **kw)


BRACE_FIELDS: dict[str, list[BraceField]] = {
    H_BRACE: [
        _f("name", "Nombre", "", "text"),
        _f("angle", "Ángulo con la horizontal (°)", 45.0, "number",
           tip="Entre 15° y 75°"),
        _f("kind", "Tipo", "hss", "choice", tuple(k for k, _ in KINDS)),
        _f("section", "Perfil", "HSS6X6X3/8", "section",
           tip="HSS, PIPE o W del catálogo AISC; para ángulos, el perfil de UN ángulo"),
        _f("grade", "Acero", "", "steel",
           tip="Vacío: A500 Gr. C para HSS, A36 para ángulos y A992 para W"),
        _f("tip", "Punta (desde el punto de trabajo)", "400 mm",
           tip="Distancia del punto de trabajo al extremo del arriostre, a lo largo de su eje; "
               "en un W, al extremo de sus piezas"),
        _f("eb", "e_b del punto de trabajo", "0 mm",
           tip="Profundidad del punto de trabajo bajo la cara superior de la placa base"),
        _f("weld", "Filete del HSS a la cartela", "8 mm", "thickness", only="hss"),
        _f("weld_length", "Largo de cada filete (l)", "250 mm", only="hss"),
        _f("slot_gap", "Holgura de la ranura", "3 mm", only="hss",
           tip="Ancho de la ranura menos el espesor de la cartela"),
    ],
    H_GUSSET: [
        _f("gusset/thickness", "Espesor", "16 mm", "thickness"),
        _f("gusset/grade", "Acero", "ASTM A572 Gr. 50", "steel"),
        _f("gusset/length", "Largo sobre la placa base", "300 mm"),
        _f("gusset/height", "Alto junto a la columna", "300 mm"),
        _f("gusset/edge", "Borde más allá de la unión", "40 mm"),
        _f("gusset/side", "Borde a cada lado de la unión", "40 mm"),
        _f("gusset/clip", "Recorte de esquina", "20 mm"),
        _f("gusset/to_column", "Soldada a la columna", True, "bool",
           tip="Solo en las caras ±x de una columna I; en otro caso va a la placa sola"),
        _f("gusset/gap", "Separación a la columna", "0 mm",
           tip="Si no está soldada a la columna"),
        _f("gusset/weld_plate", "Filete a la placa base", "8 mm", "thickness"),
        _f("gusset/weld_column", "Filete a la columna", "8 mm", "thickness"),
        _f("gusset/k", "K de la franja de Whitmore", 0.65, "number"),
    ],
    H_BOLTS: [
        _f("bolts/diameter", "Diámetro", "3/4 in", only="bolted"),
        _f("bolts/grade", "Grado", "ASTM F3125 Gr. A325", "choice",
           tuple(b for b in BOLTS if "F1554" not in b), only="bolted"),
        _f("bolts/threads", "Hilos", "N", "choice", ("N", "X"), only="bolted",
           tip="N: hilos incluidos en el plano de corte; X: excluidos"),
        _f("bolts/rows", "Pernos por línea", 3, "int", (2, 12), only="angle"),
        _f("bolts/lines", "Líneas de gramil", 1, "int", (1, 2), only="angle"),
        _f("bolts/pitch", "Paso", "3 in", only="angle"),
        _f("bolts/gage", "Distancia entre líneas", "0 mm", only="angle"),
        _f("bolts/gage_heel", "Gramil desde el talón", "0 mm", only="angle",
           tip="0: la mitad del ala"),
        _f("bolts/end", "Distancia al extremo del ángulo", "1.5 in", only="angle",
           tip="Del perno más cercano al punto de trabajo al extremo del ángulo"),
    ],
    H_W: [],
    H_REINFORCEMENT: [
        _f("reinforcement/thickness", "Espesor de cada placa (vacío: sin refuerzo)", "",
           "thickness",
           tip="HSS rectangular: una placa en cada pared paralela a la cartela; HSS redondo: "
               "una barra a cada lado, a 90° de la ranura; ángulos: una "
               "placa en la cara exterior del ala saliente de cada ángulo; W con ángulos "
               "empernados a las alas y placas en el alma: una placa en cada ala (AISC 341-22 "
               "F2.5b(c))"),
        _f("reinforcement/width", "Ancho de cada placa", ""),
        _f("reinforcement/before", "Largo del lado de la cartela", "",
           tip="Desde la sección reducida (fin de la ranura o perno más lejano) hacia el "
               "extremo del arriostre"),
        _f("reinforcement/beyond", "Largo más allá de la sección reducida", "",
           tip="Desde el fin de la ranura o el último perno"),
        _f("reinforcement/grade", "Acero de las placas", "", "steel",
           tip="Vacío: ASTM A572 Gr. 50"),
        _f("reinforcement/weld", "Filete de las placas", "", "thickness"),
    ],
    H_SEISMIC: [
        _f("length", "Longitud del arriostre", "",
           tip="Entre puntos de trabajo; da la resistencia esperada en compresión y KL/r "
               "(vacío: C_exp = R_y F_y A_g)"),
        _f("k", "K del arriostre", 1.0, "number"),
    ],
}

W_DEFAULTS = {**bw.DEFAULTS["w_web"], **bw.DEFAULTS["w_flanges"]}


def _w_field(f) -> BraceField:
    """A field of the parts of a W shape at a beam-column joint, for this page."""
    kind = {"text": "length"}.get(f.kind, f.kind)
    if f.key in ("w_weld", "w_plate_thickness"):
        kind = "thickness"
    options: tuple[Any, ...] = ()
    if kind == "choice":
        options = tuple(v for v, _ in f.options)
    elif kind == "int":
        options = (f.minimum, f.maximum)
    names = f.options if kind == "choice" and f.options is not PART_GRADES else ()
    if f.options is PART_GRADES:
        names = (("", "A992 en las T; en los ángulos, el de la cartela"),)
    return BraceField((f.key,), f.label, W_DEFAULTS.get(f.key, ""), kind, options, f.tip,
                      "w", names)


BRACE_FIELDS[H_W] = [_w_field(f) for f in w_fields("brace")]

_KIND_OF = {"length": Kind.LENGTH, "thickness": Kind.THICKNESS}


def _applies(f: BraceField, kind: str) -> bool:
    """Whether the field ``f`` is one of a brace of ``kind``."""
    family = _family(kind)
    return {"": True, "hss": family == "hss", "angle": family == "L", "w": family == "W",
            "bolted": family != "hss"}[f.only]


def default_brace(face: str) -> dict[str, Any]:
    """A new brace on ``face`` with the default values of the fields."""
    out: dict[str, Any] = {"face": face}
    for fields in BRACE_FIELDS.values():
        for f in fields:
            if f.only not in ("", "hss") or f.default in ("", None):
                continue
            _put(out, f.path, f.default)
    if face in ("+y", "-y"):
        out["gusset"]["to_column"] = False
        out["gusset"]["gap"] = "10 mm"
    return out


def _get(data: dict[str, Any], path: tuple[str, ...], default: Any = None) -> Any:
    for key in path[:-1]:
        data = data.get(key) or {}
    return data.get(path[-1], default)


def _put(data: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    for key in path[:-1]:
        data = data.setdefault(key, {})
    if value in ("", None):
        data.pop(path[-1], None)
    else:
        data[path[-1]] = value


def _sections() -> list[str]:
    db = aisc_shapes()
    return [*db.labels("HSS"), *db.labels("PIPE"), *db.labels("L"), *db.labels("W")]


def _family(kind: str) -> str:
    """``hss``, ``L`` or ``W``: the shapes that a kind of brace takes."""
    return "W" if kind in bw.KINDS else "hss" if kind == "hss" else "L"


def _shape_family(section: str) -> str:
    """The same for a section, one of the catalogue or by its own sizes."""
    return {"angle": "L", "w": "W"}.get(kind_of(section), "hss")


class BraceEditor(QWidget):
    """Braces at the base plate: one switch per face and the data of the chosen one."""

    def __init__(self, state: ProjectState) -> None:
        super().__init__()
        self.state = state
        self._loading = False
        self.face = FACES[0]
        self.items: dict[str, dict[str, Any]] = {}
        """Every brace edited in this session by face, also those switched off, so
        that switching a face off and on again keeps its data."""
        self.widgets: dict[str, QWidget] = {}
        self.rows: dict[str, tuple[QLabel, QWidget]] = {}
        layout = QVBoxLayout(self)
        intro = QLabel(tr(
            "Arriostres diagonales que llegan a la placa base mediante una cartela, uno por "
            "cara de la columna. Su fuerza se suma a la de la columna en cada combinación y "
            "la cartela, sus soldaduras y la unión del arriostre se verifican por separado "
            "(AISC 360-22, Manual 16.ª ed. Parte 13)."))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        faces = QHBoxLayout()
        self.face_group = QButtonGroup(self)
        self.face_group.setExclusive(True)
        self.face_buttons: dict[str, QPushButton] = {}
        for face in FACES:
            b = QPushButton(face)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, f=face: self.select(f))
            self.face_group.addButton(b)
            self.face_buttons[face] = b
            faces.addWidget(b)
        faces.addStretch(1)
        layout.addLayout(faces)
        self.enabled = QCheckBox()
        bold = self.enabled.font()
        bold.setBold(True)
        self.enabled.setFont(bold)
        self.enabled.toggled.connect(self._toggled)
        self._help(self.enabled, H_BRACE)
        layout.addWidget(self.enabled)

        self.groups: dict[str, QGroupBox] = {}
        for heading, fields in BRACE_FIELDS.items():
            box = QGroupBox(tr(heading))
            form = QFormLayout(box)
            for f in fields:
                w = self._widget(f)
                w.setToolTip(tr(f.tip))
                self._help(w, heading)
                label = QLabel(tr(f.label))
                form.addRow(label, w)
                self.widgets[f.key] = w
                self.rows[f.key] = (label, w)
            if heading == H_SEISMIC:
                self.system = QComboBox()
                for value, text in SYSTEMS:
                    self.system.addItem(tr(text), value)
                self.system.setToolTip(tr("Sistema sísmico de todos los arriostres del "
                                          "proyecto: fuerzas de capacidad de AISC 341-22"))
                self.system.activated.connect(self._system_changed)
                self._help(self.system, heading)
                form.insertRow(0, QLabel(tr("Sistema (todos los arriostres)")), self.system)
            if heading == H_W:
                self.curves = QCheckBox(tr("Curvas fuerza-desplazamiento (todos los "
                                           "arriostres W)"))
                self.curves.setToolTip(tr("\"Resolver\" agrega la curva de cada arriostre W en "
                                          "tracción y en compresión con CalculiX"))
                self.curves.toggled.connect(self._curves_changed)
                self._help(self.curves, heading)
                form.addRow(self.curves)
            self._help(box, heading)
            self.groups[heading] = box
            layout.addWidget(box)

        box = QGroupBox(tr(H_LOADS))
        inner = QVBoxLayout(box)
        note = QLabel(tr("Fuerza axial del arriostre en cada caso de carga (tracción +). Se "
                         "combina con los mismos factores que las fuerzas de la columna."))
        note.setWordWrap(True)
        inner.addWidget(note)
        self.forces = QTableWidget(0, 2)
        self.forces.setHorizontalHeaderLabels([tr("Caso"), tr("Fuerza axial")])
        self.forces.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.forces.verticalHeader().hide()
        self.forces.itemChanged.connect(self._commit)
        inner.addWidget(self.forces)
        self._help(box, H_LOADS)
        self._help(self.forces, H_LOADS)
        self.groups[H_LOADS] = box
        layout.addWidget(box)
        layout.addStretch(1)

        state.loaded.connect(self.refresh)
        state.changed.connect(self._sync_external)
        self.refresh()

    # ------------------------------------------------------------------ widgets
    @staticmethod
    def _help(w: QWidget, section: str) -> None:
        w.setProperty("help_topic", HELP_TOPIC)
        w.setProperty("help_section", section)

    def _widget(self, f: BraceField) -> QWidget:
        if f.kind == "choice":
            w = QComboBox()
            names = dict(KINDS) | dict(f.names)
            for option in f.options:
                w.addItem(tr(names.get(option, option)), option)
            w.activated.connect(self._commit)
            return w
        if f.kind == "steel":
            w = QComboBox()
            if f.default == "":
                w.addItem(tr("(por defecto)"), "")
            for name in self.state.steel_names():
                w.addItem(name, name)
            w.activated.connect(self._commit)
            return w
        if f.kind in ("section", "part"):
            w = QComboBox()
            w.setEditable(True)
            w.addItems(_sections() if f.kind == "section" else list(PART_LABELS["part"]()))
            w.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            w.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
            w.completer().setFilterMode(Qt.MatchFlag.MatchContains)
            w.textActivated.connect(self._commit)
            w.lineEdit().editingFinished.connect(self._commit)
            offer(w, lambda: self.state.units, same=True)
            return w
        if f.kind == "int":
            w = QSpinBox()
            w.setRange(*(f.options or (1, 99)))
            w.valueChanged.connect(self._commit)
            return w
        if f.kind == "bool":
            w = QCheckBox()
            w.toggled.connect(self._commit)
            return w
        w = QLineEdit()
        w.editingFinished.connect(self._commit)
        return w

    def _value(self, f: BraceField) -> Any:
        w = self.widgets[f.key]
        if isinstance(w, QComboBox):
            return w.currentText().strip() if f.kind in ("section", "part") else w.currentData()
        if isinstance(w, QSpinBox):
            return w.value()
        if isinstance(w, QCheckBox):
            return w.isChecked()
        text = w.text().strip()
        if not text:
            return None
        if f.kind == "number":
            try:
                return float(text.replace(",", "."))
            except ValueError:
                return text
        if f.kind == "text":
            return text
        return with_unit(text, _KIND_OF[f.kind], self.state.units)

    def _show(self, f: BraceField, value: Any) -> None:
        w = self.widgets[f.key]
        if f.default not in ("", None) and value in ("", None):
            value = f.default
        if isinstance(w, QComboBox):
            if f.kind in ("section", "part"):
                w.setEditText(str(value or ""))
            else:
                w.setCurrentIndex(max(0, w.findData(value if value is not None else "")))
        elif isinstance(w, QSpinBox):
            w.setValue(int(value))
        elif isinstance(w, QCheckBox):
            w.setChecked(bool(value))
        elif f.kind in ("length", "thickness"):
            w.setText(convert_text(str(value), self.state.units) if value else "")
        else:
            w.setText("" if value is None else str(value))

    # ------------------------------------------------------------------ state
    def _stored(self) -> list[dict[str, Any]]:
        return list(self.state.ext("braces") or [])

    def _system_changed(self, *_: object) -> None:
        if not self._loading:
            self.state.set_ext("brace_system", self.system.currentData() or None)

    def _curves_changed(self, on: bool) -> None:
        if not self._loading:
            self.state.set_ext("brace_curves", None if on else False)

    def refresh(self) -> None:
        """Data of the project just opened."""
        self._loading = True
        try:
            system = str(self.state.ext("brace_system") or "").upper()
            self.system.setCurrentIndex(max(0, self.system.findData(system)))
            self.curves.setChecked(bool(self.state.ext("brace_curves") is not False))
        finally:
            self._loading = False
        self.items = {b.get("face", "+x"): copy.deepcopy(b) for b in self._stored()}
        if self.items and self.face not in self.items:
            self.face = next(f for f in FACES if f in self.items)
        self._load_face()

    def _sync_external(self) -> None:
        # the units or the load cases may have changed: the table of forces follows them
        if not self._loading:
            stored = {b.get("face"): b for b in self._stored()}
            for face, item in stored.items():
                self.items[face] = copy.deepcopy(item)
            self._fill_forces(self.items.get(self.face, {}))

    def select(self, face: str) -> None:
        self.face = face
        self._load_face()

    def _load_face(self) -> None:
        self._loading = True
        try:
            for face, b in self.face_buttons.items():
                b.setChecked(face == self.face)
                on = face in {x.get("face") for x in self._stored()}
                b.setText(f"{face} ●" if on else face)
            active = self.face in {x.get("face") for x in self._stored()}
            self.enabled.setText(tr("Arriostre en la cara {face}", face=self.face))
            self.enabled.setChecked(active)
            item = self.items.get(self.face) or default_brace(self.face)
            for fields in BRACE_FIELDS.values():
                for f in fields:
                    self._show(f, _get(item, f.path))
            self._fill_forces(item)
        finally:
            self._loading = False
        self._enable()

    def _fill_forces(self, item: dict[str, Any]) -> None:
        loading, self._loading = self._loading, True
        try:
            forces = item.get("forces") or {}
            names = [str(c.get("name", "")) for c in self.state.block("cases") or []]
            names += [n for n in forces if n not in names]
            self.forces.setRowCount(len(names))
            for r, name in enumerate(names):
                cell = QTableWidgetItem(name)
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.forces.setItem(r, 0, cell)
                value = forces.get(name, "")
                self.forces.setItem(r, 1, QTableWidgetItem(
                    convert_text(str(value), self.state.units) if value != "" else ""))
        finally:
            self._loading = loading

    def _enable(self) -> None:
        on = self.enabled.isChecked()
        kind = self.widgets["kind"].currentData()
        family = _family(kind)
        w_shown = self._w_shown()
        for fields in BRACE_FIELDS.values():
            for f in fields:
                label, w = self.rows[f.key]
                shown = _applies(f, kind) and (f.only != "w" or w_shown[f.key])
                label.setVisible(shown)
                w.setVisible(shown)
                w.setEnabled(on)
        self.groups[H_BOLTS].setVisible(family != "hss")
        self.groups[H_W].setVisible(family == "W")
        self.groups[H_REINFORCEMENT].setVisible(
            family != "W" or bw.reinforced({"kind": kind, **self._w_values()}))
        self.rows["reinforcement/before"][0].setVisible(family != "W")  # starts at its end
        self.widgets["reinforcement/before"].setVisible(family != "W")
        self.forces.setEnabled(on)
        to_column = self.widgets["gusset/to_column"].isChecked()
        self.widgets["gusset/gap"].setEnabled(on and not to_column)
        self.widgets["gusset/weld_column"].setEnabled(on and to_column)

    def _w_values(self) -> dict[str, Any]:
        return {f.key: self._value(f) for f in BRACE_FIELDS[H_W]}

    def _w_shown(self) -> dict[str, bool]:
        """Which fields of the parts of a W shape apply."""
        data = {"brace": {"kind": self.widgets["kind"].currentData(), **self._w_values()}}
        return {path[-1]: on for path, on in w_rules(data, "brace", True).items()}

    def _toggled(self, on: bool) -> None:
        if not self._loading:
            if on and self.face not in self.items:
                self.items[self.face] = default_brace(self.face)
                self._loading = True
                try:
                    for fields in BRACE_FIELDS.values():
                        for f in fields:
                            self._show(f, _get(self.items[self.face], f.path))
                finally:
                    self._loading = False
            self._commit()
        self._enable()

    def current(self) -> dict[str, Any]:
        """The brace of the selected face as shown in the page."""
        item = copy.deepcopy(self.items.get(self.face) or default_brace(self.face))
        item["face"] = self.face
        kind = self.widgets["kind"].currentData()
        w_shown = self._w_shown()
        for fields in BRACE_FIELDS.values():
            for f in fields:
                if not _applies(f, kind) or f.only == "w" and not w_shown[f.key]:
                    _put(item, f.path, None)
                    continue
                _put(item, f.path, self._value(f))
        forces = {}
        for r in range(self.forces.rowCount()):
            name, value = self.forces.item(r, 0), self.forces.item(r, 1)
            text = value.text().strip() if value else ""
            if name and text:
                forces[name.text()] = with_unit(text, Kind.FORCE, self.state.units)
        if kind == "hss":
            item.pop("bolts", None)
        if not item.get("reinforcement", {}).get("thickness"):
            item.pop("reinforcement", None)  # no plates: nothing else to keep
        if forces:
            item["forces"] = forces
        else:
            item.pop("forces", None)
        return item

    def _fit_parts(self, kind: str) -> None:
        """A usual shape for the parts of a W when theirs is of the other kind."""
        part = self.widgets["w_section"]
        tee = kind == "w_web" and self.widgets["w_part"].currentData() == "tee"
        if (kind_of(part.currentText()) == "angle") == tee:
            part.setEditText(bw.DEFAULTS["w_web"]["w_section"] if tee
                             else "L3X3X1/2" if kind == "w_web"
                             else bw.DEFAULTS["w_flanges"]["w_section"])
            self.widgets["w_grade"].setCurrentIndex(0)

    def _commit(self, *_: object) -> None:
        if self._loading:
            self._enable()
            return
        section, kind = self.widgets["section"], self.widgets["kind"].currentData()
        family = _family(kind)
        if _shape_family(section.currentText()) != family:
            # the section no longer fits the kind of brace: start from a typical one
            section.setEditText(TYPICAL[family])
            self.widgets["grade"].setCurrentIndex(0)
        if family == "W":
            self._fit_parts(kind)
        self._enable()
        self.items[self.face] = self.current()
        faces = {b.get("face") for b in self._stored()}
        if self.enabled.isChecked():
            faces.add(self.face)
        else:
            faces.discard(self.face)
        braces = [self.items[f] for f in FACES if f in faces and f in self.items]
        self._loading = True
        try:
            self.state.set_ext("braces", braces or None)
        finally:
            self._loading = False
        for face, b in self.face_buttons.items():
            b.setText(f"{face} ●" if face in faces else face)
