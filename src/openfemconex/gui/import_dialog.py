# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Connections from Excel: the preview before adding them, and the template to fill in.

``ImportDialog`` reads the tables that ETABS or SAP2000 export, or a filled template, and
shows each connection it would add with its loads and what has to be revised. ``ImportWindow``
is the part of the main window with the two commands.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from openconex.io.csi import read_tables
from openconex.units import Kind, format_value
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from openfemconex import beam_import, load_sheets, support_import
from openfemconex.gui import import_plan
from openfemconex.gui.connection_picker import families, type_icon
from openfemconex.gui.state import ProjectState
from openfemconex.i18n import tr
from openfemconex.support_import import CASES, COMBINATIONS

__all__ = ["ImportDialog", "ImportWindow", "TemplateDialog"]

HEADS = ("Conexión", "Tipo o columna", "Ubicación", "Apoyo", "Acción", "Combinaciones",
         "Compresión", "Tracción", "Cortante", "Momento", "Nota")
SUM_HEADS = ("Caso", "ΣFx", "ΣFy", "ΣFz", "Modelo Fx", "Modelo Fy", "Modelo Fz", "Comparación")
BEAM_HEADS = ("Caso", "Extremos", "ΣV", "Mayor V", "Extremo", "Mayor P", "Extremo",
              "Diferencia ΔM y ∫V", "Comparación")
BASES, BEAMS = "bases", "beams"
GOOD, BAD = "#2e9e4f", "#d03040"
CHECKED, UNCHECKED = Qt.CheckState.Checked, Qt.CheckState.Unchecked


def _table(heads: tuple[str, ...]) -> QTableWidget:
    table = QTableWidget(0, len(heads))
    table.setHorizontalHeaderLabels([tr(h, "column") for h in heads])
    table.verticalHeader().hide()
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    return table


def _cell(text: str, number: bool = False, color: str = "") -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    item.setToolTip(text)
    item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
    if number:
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    if color:
        item.setForeground(QColor(color))
    return item


class ImportDialog(QDialog):
    """Preview of the connections of an Excel file."""

    def __init__(self, state: ProjectState, loads: dict[str, import_plan.TypeLoads],
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state, self.loads = state, loads
        self.models: dict[str, support_import.Model | beam_import.BeamModel] = {}
        """What the tables of ETABS or SAP2000 give: base plates, beams, or both."""
        self.unread: list[str] = []
        self.entries: list[load_sheets.Entry] = []
        self.items: list[import_plan.Item] = []
        self._names: list[str] = []
        """Names that the file gives, before the changes of the user."""
        self._renamed: dict[str, str] = {}
        self._off: set[str] = set()
        self._loading = False
        self.setWindowTitle(tr("Importar de Excel"))
        self.resize(1180, 720)
        layout = QVBoxLayout(self)
        intro = QLabel(tr(
            "Tablas exportadas a Excel por ETABS o SAP2000 (placas base y vigas a corte "
            "simple), o la plantilla de Excel de este programa (todos los tipos). Nada se agrega "
            "hasta aceptar."))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        row = QHBoxLayout()
        self.path = QLineEdit()
        self.path.setReadOnly(True)
        self.path.setPlaceholderText(tr("Archivo de Excel (.xlsx)"))
        browse = QPushButton(tr("Elegir archivo…"))
        browse.clicked.connect(lambda: self.browse())
        row.addWidget(self.path, 1)
        row.addWidget(browse)
        layout.addLayout(row)
        self.options = self._options()
        layout.addWidget(self.options)
        self.table = _table(HEADS)
        self.table.itemChanged.connect(self._edited)
        layout.addWidget(self.table, 3)
        self.sums_label = QLabel()
        self.sums_label.setWordWrap(True)
        layout.addWidget(self.sums_label)
        self.sums = _table(SUM_HEADS)
        layout.addWidget(self.sums, 1)
        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                               | QDialogButtonBox.StandardButton.Cancel)
        self.ok = box.button(QDialogButtonBox.StandardButton.Ok)
        box.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Cancelar"))
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        self._show_kind()
        self._sync()

    def _options(self) -> QWidget:
        widget = QWidget()
        outer = QHBoxLayout(widget)
        outer.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        outer.addLayout(form, 1)
        self.what = QComboBox()
        self.what.addItem(tr("Placas base (reacciones de los apoyos)"), BASES)
        self.what.addItem(tr("Vigas a corte simple (fuerzas en sus extremos)"), BEAMS)
        self.what.activated.connect(lambda _: self._show_model())
        form.addRow(tr("Qué importar"), self.what)
        self.source = QComboBox()
        self.source.addItem(tr("Casos de carga (el programa forma las combinaciones)"), CASES)
        self.source.addItem(tr("Combinaciones del modelo, ya factorizadas"), COMBINATIONS)
        self.source.activated.connect(lambda _: self._fill_names())
        self.method = QComboBox()
        self.method.addItems(["LRFD", "ASD"])
        self.method.activated.connect(lambda _: self.refresh())
        self.sds = QLineEdit()
        self.sds.setMaximumWidth(80)
        self.sds.setToolTip(tr("Aceleración espectral de diseño de periodo corto: con casos E "
                               "genera las combinaciones sísmicas de ASCE 7 (vacío: sin ellas)"))
        self.sds.editingFinished.connect(self.refresh)
        self.patterns: list[Any] = []
        self.pattern = QComboBox()
        self.pattern.activated.connect(lambda _: self.refresh())
        self.fit = QCheckBox()
        self.fit.setChecked(True)
        self.fit.toggled.connect(lambda _: self.refresh())
        self.separate = QCheckBox()
        self.separate.toggled.connect(lambda _: self.refresh())
        self.reduce = QCheckBox(tr("En cada grupo, dejar solo las combinaciones que pueden "
                                   "gobernar"))
        self.reduce.setChecked(True)
        self.reduce.toggled.connect(lambda _: self.refresh())
        form.addRow(tr("Cargas"), self.source)
        self.method_label = QLabel(tr("Método"))
        form.addRow(self.method_label, self.method)
        form.addRow("S<sub>DS</sub>", self.sds)
        self.pattern_label = QLabel()
        form.addRow(self.pattern_label, self.pattern)
        form.addRow(self.fit)
        form.addRow(self.separate)
        form.addRow(self.reduce)
        self.form = form
        side = QVBoxLayout()
        outer.addLayout(side, 1)
        self.names_label = QLabel()
        side.addWidget(self.names_label)
        self.names = QListWidget()
        self.names.setMaximumHeight(150)
        self.names.itemChanged.connect(lambda _: None if self._loading else self.refresh())
        side.addWidget(self.names)
        return widget

    @property
    def beams(self) -> bool:
        """The preview has the beams of the file, not its bases."""
        return self.what.currentData() == BEAMS

    @property
    def model(self) -> support_import.Model | beam_import.BeamModel | None:
        return self.models.get(self.what.currentData())

    def _show_model(self) -> None:
        """The options and the tables for the bases or for the beams of the file."""
        beams = self.beams
        self.patterns = (import_plan.beam_patterns if beams else import_plan.base_patterns)(
            self.state)
        self.pattern.clear()
        self.pattern.addItems([name for name, _ in self.patterns])
        self.pattern_label.setText(tr("Conexión modelo") if beams else tr("Base modelo"))
        self.pattern.setToolTip(
            tr("Conexión de la que se toman el tipo, la placa o los ángulos, los pernos y las "
               "soldaduras; la viga, el apoyo y las cargas son los del archivo") if beams else
            tr("Placa base de la que se toman la placa, el concreto, los anclajes y las "
               "soldaduras; la columna y las cargas son las del archivo"))
        self.fit.setText(
            tr("Ajustar los pernos y el destaje al tamaño de cada viga") if beams else
            tr("Ajustar la placa y los anclajes al tamaño de cada columna"))
        self.fit.setToolTip(
            tr("Las filas de pernos siguen el peralte de la viga, y una viga sobre otra se "
               "destaja para librar su ala. Es un punto de partida, no un diseño") if beams else
            tr("Conserva las distancias de la base modelo a las caras de la columna. Es un "
               "punto de partida, no un diseño"))
        self.separate.setText(
            tr("Separar los grupos: una conexión por cada extremo") if beams else
            tr("Separar los grupos: una conexión por cada base"))
        self.separate.setToolTip(
            tr("Sin marcar, los extremos con la misma viga y el mismo apoyo son una sola "
               "conexión con las cargas de todos, combinadas extremo por extremo") if beams else
            tr("Sin marcar, las bases con la misma columna y el mismo apoyo son una sola "
               "conexión con las cargas de todas, combinadas nodo por nodo"))
        self.reduce.setToolTip(
            tr("Quita una combinación cuando otras tienen un cortante igual o mayor en el mismo "
               "sentido, una con más carga axial y otra con menos") if beams else
            tr("Quita una combinación cuando otras tienen cortantes y momentos iguales o "
               "mayores, una con más carga axial y otra con menos. No depende de la placa ni de "
               "los anclajes"))
        self.sums_label.setText(
            tr("<b>Fuerzas leídas</b> en los extremos, para compararlas con el programa. En cada "
               "viga, el cambio de momento entre sus extremos es el área de sus cortantes")
            if beams else
            tr("<b>Suma de reacciones</b> de todos los apoyos, en los ejes globales, contra la "
               "reacción total del modelo"))
        self._renamed, self._off, self.items = {}, set(), []
        typed = bool(support_import.case_names(self.model, CASES))
        self.source.setCurrentIndex(0 if typed else 1)
        self._fill_sums()
        self._fill_names()

    # -- file
    def browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("Importar de Excel"), str(
            self.state.path.parent if self.state.path else ""), "Excel (*.xlsx *.xlsm)")
        if path:
            self.open(path)

    def open(self, path: str | Path) -> bool:
        """Read a file; False, with a message, when it has nothing to import."""
        self.models, self.unread, self.entries, self.items = {}, [], [], []
        self._renamed, self._off = {}, set()
        self.path.setText(str(path))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            if load_sheets.is_template(path):
                self.entries = load_sheets.read_sheets(path, {
                    k: v.columns for k, v in self.loads.items()})
                error = "" if self.entries else tr("la plantilla no tiene filas con cargas")
            else:
                self._read_tables(path)
                error = ""
        except Exception as exc:  # any file of the user: say why it was not read
            error = str(exc) or type(exc).__name__
        finally:
            QApplication.restoreOverrideCursor()
        self._show_kind()
        if self.models:
            self._show_model()
        else:
            self.refresh()
        if error:
            self._say(tr("No se pudo leer el archivo: {error}.", error=error), BAD)
        return not error

    def _read_tables(self, path: str | Path) -> None:
        """The bases and the beams of a file of ETABS or SAP2000, whichever it has."""
        tables = read_tables(path)
        beams = beam_import.has_beams(tables)
        errors: list[ValueError] = []
        for kind, title, read, there in (
                (BASES, "Placas base", support_import.read_model,
                 "Joint Reactions" in tables or not beams),
                (BEAMS, "Vigas a corte simple", beam_import.read_beams, beams)):
            if not there:
                continue
            try:
                self.models[kind] = read(tables)
            except ValueError as exc:
                errors.append(exc)
                self.unread.append(f"{tr(title)}: {exc}.")
        if not self.models:
            raise errors[-1]
        # the kind with something to add
        some = {k: bool(m.data.ends if k == BEAMS else m.data.supports)
                for k, m in self.models.items()}
        first = next((k for k, v in some.items() if v), next(iter(self.models)))
        self.what.setCurrentIndex(self.what.findData(first))

    def _show_kind(self) -> None:
        """The options of each kind of file."""
        model = bool(self.models)
        for w in (self.source, self.method, self.pattern, self.fit, self.separate, self.names,
                  self.names_label):
            w.setEnabled(model)
        self.options.setVisible(model or bool(self.entries))
        for w in (self.sums, self.sums_label):
            w.setVisible(model)
        for w in (self.names, self.names_label, self.fit, self.separate, self.reduce):
            w.setVisible(model)
        for w in (self.source, self.method, self.pattern):
            self.form.setRowVisible(w, model)
        self.form.setRowVisible(self.what, len(self.models) > 1)

    def _fill_names(self) -> None:
        self._loading = True
        try:
            source = self.source.currentData()
            self.names_label.setText(tr("Casos que se importan") if source == CASES
                                     else tr("Combinaciones que se importan"))
            self.names.clear()
            for name in support_import.case_names(self.model, source):
                case = self.model.data.cases[name]
                kind = f"  [{case.load_type.value}]" if source == CASES and case.load_type else ""
                item = QListWidgetItem(name + kind)
                item.setData(Qt.ItemDataRole.UserRole, name)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(CHECKED)
                self.names.addItem(item)
        finally:
            self._loading = False
        self.refresh()

    # -- preview
    def _sds(self) -> float | None:
        text = self.sds.text().strip().replace(",", ".")
        try:
            return float(text) if text else None
        except ValueError:
            self.sds.clear()
            return None

    def refresh(self) -> None:
        """Compute again what would be added."""
        if self._loading:
            return
        for r, i in enumerate(self.items):  # what the user changed in the table stays
            if not i.error and not i.unchanged:
                self._off.discard(self._names[r])
                if not self._checked(r):
                    self._off.add(self._names[r])
        self.items = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            if self.model is not None:
                chosen = {i.data(Qt.ItemDataRole.UserRole) for i in map(
                    self.names.item, range(self.names.count())) if i.checkState() == CHECKED}
                items = import_plan.beam_items if self.beams else import_plan.base_items
                self.items = items(
                    self.state, self.model, self.patterns[self.pattern.currentIndex()][1](),
                    source=self.source.currentData(), chosen=chosen,
                    method=self.method.currentText(), separate=self.separate.isChecked(),
                    fit=self.fit.isChecked(), reduce=self.reduce.isChecked(), sds=self._sds())
            elif self.entries:
                self.items = import_plan.sheet_items(self.state, self.loads, self.entries,
                                                     self._sds())
        finally:
            QApplication.restoreOverrideCursor()
        self._names = [i.name for i in self.items]
        for item in self.items:
            item.name = self._renamed.get(item.name, item.name)
        self._fill_table()
        notes = (*self.unread, *(self.model.notes if self.model is not None else ()))
        self._say("<br>".join(notes))

    def _fill_table(self) -> None:
        self._loading = True
        units = self.state.units
        try:
            self.table.setRowCount(0)
            self.table.setRowCount(len(self.items))
            for r, item in enumerate(self.items):
                name = QTableWidgetItem(item.name)
                name.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                skip = bool(item.error) or item.unchanged
                if not skip:
                    name.setFlags(name.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    if item.index is None:
                        name.setFlags(name.flags() | Qt.ItemFlag.ItemIsEditable)
                off = skip or self._names[r] in self._off
                name.setCheckState(UNCHECKED if off else CHECKED)
                self.table.setItem(r, 0, name)
                action = (tr("No se importa") if item.error else tr("Sin cambios")
                          if item.unchanged else tr("Nueva")
                          if item.index is None else tr("Cambia sus cargas"))
                note = item.error or " ".join(item.notes)
                cells = [item.title, item.where, item.support, action,
                         "" if item.error else str(item.count) if item.total <= item.count
                         else tr("{n} de {total}", n=item.count, total=item.total)]
                for c, text in enumerate(cells, start=1):
                    self.table.setItem(r, c, _cell(text, c == 5, BAD if c == 4 and item.error
                                                   else ""))
                for c, key in enumerate("PTVM", start=6):
                    value = item.extremes.get(key)
                    kind = Kind.MOMENT if key == "M" else Kind.FORCE
                    self.table.setItem(r, c, _cell(
                        "" if value is None else format_value(value, kind, units, 5), True))
                self.table.setItem(r, 10, _cell(note, color=BAD if note else ""))
            self.table.horizontalHeaderItem(1).setText(
                tr("Viga y apoyo") if self.model is not None and self.beams
                else tr(HEADS[1], "column"))
            model = self.model is not None
            for c in (3, 6, 7, 8, 9):
                self.table.setColumnHidden(c, not model or (c == 9 and self.beams))
            self.table.resizeColumnsToContents()
            self.table.resizeRowsToContents()
        finally:
            self._loading = False
        self._sync()

    def _fill_checks(self) -> None:
        """The forces read from the beams, by case."""
        units = self.state.units
        checks = self.model.checks
        self.sums.setRowCount(len(checks))
        for r, c in enumerate(checks):
            verdict, color = (("", "") if c.error is None else (tr("Igual"), GOOD) if c.ok
                              else (tr("No coincide en {name}", name=c.error_at), BAD))
            values = [c.case, str(c.ends), *(format_value(c.V, Kind.FORCE, units, 6),
                                             format_value(c.V_max, Kind.FORCE, units, 6)), c.V_at,
                      format_value(c.P_max, Kind.FORCE, units, 6), c.P_at,
                      "" if c.error is None else f"{100 * c.error:.1f} %", verdict]
            for i, text in enumerate(values):
                self.sums.setItem(r, i, _cell(text, i in (1, 2, 3, 5, 7),
                                              color if i == 8 else ""))

    def _fill_sums(self) -> None:
        heads = BEAM_HEADS if self.beams else SUM_HEADS
        self.sums.clear()
        self.sums.setColumnCount(len(heads))
        self.sums.setHorizontalHeaderLabels([tr(h, "column") for h in heads])
        if self.beams:
            self._fill_checks()
            return
        units = self.state.units
        sums = self.model.sums
        self.sums.setRowCount(len(sums))
        for r, s in enumerate(sums):
            values = [*s.joints, *(s.model or (None,) * 3)]
            texts = ["" if v is None else format_value(v, Kind.FORCE, units, 6) for v in values]
            verdict, color = ((tr("El archivo no tiene la tabla Base Reactions"), "")
                              if s.model is None else (tr("Igual"), GOOD) if s.ok
                              else (tr("No coincide"), BAD))
            for c, text in enumerate([s.case, *texts, verdict]):
                self.sums.setItem(r, c, _cell(text, 0 < c < 7, color if c == 7 else ""))

    def _say(self, text: str, color: str = "") -> None:
        wrong = []
        if self.model is not None and self.beams:
            wrong = [c.case for c in self.model.checks if c.error is not None and not c.ok]
        elif self.model is not None:
            wrong = [s.case for s in self.model.sums if s.model is not None and not s.ok]
        if wrong:
            names = ", ".join(wrong)
            warning = (tr("Los momentos y los cortantes de una viga no concuerdan en {names}: "
                          "faltan estaciones en la tabla o sus valores cambiaron.", names=names)
                       if self.beams else
                       tr("La suma de reacciones no es la del modelo en {names}: puede haber "
                          "apoyos que no están en las tablas, como resortes.", names=names))
            text = f"<span style='color:{BAD}'>{warning}</span>" + (f"<br>{text}" if text else "")
        self.message.setStyleSheet(f"color: {color};" if color else "")
        self.message.setText(text)

    def _checked(self, row: int) -> bool:
        cell = self.table.item(row, 0)
        return cell is not None and cell.checkState() == CHECKED

    def _edited(self, cell: QTableWidgetItem) -> None:
        if self._loading or cell.column() != 0:
            return
        item = self.items[cell.row()]
        name = cell.text().strip()
        others = {i.name for i in self.items if i is not item}
        others |= {n for _, n, *_ in import_plan._entries(self.state)}
        if name != item.name and (not name or name in others):
            self._loading = True
            cell.setText(item.name)
            self._loading = False
        else:
            item.name = self._renamed[self._names[cell.row()]] = name
        self._sync()

    def _sync(self) -> None:
        n = len(self.selected())
        self.ok.setEnabled(n > 0)
        self.ok.setText(tr("Agregar ({n})", n=n))

    def selected(self) -> list[import_plan.Item]:
        return [i for r, i in enumerate(self.items) 
                if not i.error and not i.unchanged and self._checked(r)]


class TemplateDialog(QDialog):
    """Types that go in the template of loads."""

    def __init__(self, kinds: set[str], available: set[str], parent: QWidget | None = None
                 ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Plantilla de Excel"))
        self.resize(520, 560)
        layout = QVBoxLayout(self)
        intro = QLabel(tr("Elija los tipos de conexión. El archivo lleva una hoja por tipo, con "
                          "las columnas de sus cargas; después se lee con Importar de Excel."))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.leaves: dict[str, QTreeWidgetItem] = {}
        for family, types in families():
            types = [t for t in types if t.key in available]
            if not types:
                continue
            top = QTreeWidgetItem([tr(family, "family")])
            top.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
                         | Qt.ItemFlag.ItemIsAutoTristate)
            self.tree.addTopLevelItem(top)
            for t in types:
                leaf = QTreeWidgetItem(top, [tr(t.title)])
                leaf.setIcon(0, type_icon(t.key))
                leaf.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                leaf.setCheckState(0, CHECKED if t.key in kinds else UNCHECKED)
                self.leaves[t.key] = leaf
            top.setExpanded(any(t.key in kinds for t in types))
        self.tree.itemChanged.connect(lambda *_: self._sync())
        layout.addWidget(self.tree, 1)
        self.filled = QCheckBox(tr("Escribir las cargas que ya tiene el proyecto"))
        self.filled.setChecked(True)
        layout.addWidget(self.filled)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save
                               | QDialogButtonBox.StandardButton.Cancel)
        self.ok = box.button(QDialogButtonBox.StandardButton.Save)
        self.ok.setText(tr("Guardar"))
        box.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Cancelar"))
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        self._sync()

    def _sync(self) -> None:
        self.ok.setEnabled(bool(self.kinds()))

    def kinds(self) -> list[str]:
        return [k for k, leaf in self.leaves.items() if leaf.checkState(0) == CHECKED]


class ImportWindow:
    """The commands of the main window."""

    state: ProjectState

    def _type_loads(self) -> dict[str, import_plan.TypeLoads]:
        return import_plan.type_loads(self.loads, self.editors())

    def import_excel(self) -> None:
        """Preview an Excel file and add its connections as one change."""
        if self._solving():
            self.statusBar().showMessage(
                tr("Espere a que termine el cálculo o deténgalo"), 6000)
            return
        dialog = ImportDialog(self.state, self._type_loads(), self)
        if dialog.exec():
            self.add_imported(dialog.selected())

    def add_imported(self, items: list[Any]) -> None:
        self._restoring = True
        try:
            change = self.state.import_connections(
                [i.result() for i in items], lambda c: self._sync_editors(c.structural))
        finally:
            self._restoring = False
        if change is None:
            return
        if self.state.conflicts:
            QMessageBox.information(self, tr("Importar de Excel"), tr(
                "El proyecto define de otra forma estos materiales o secciones, y se usan los "
                "del proyecto: {names}. Revise las conexiones antes de calcularlas.",
                names=", ".join(self.state.conflicts)))
        if change.index is not None and change.index != self._current_index():
            self.set_mode(self._mode_of(change.index), change.index)
        self.statusBar().showMessage(tr("Conexiones importadas: {n}. Con Deshacer se quitan "
                                        "todas.", n=len(items)), 8000)

    def make_loads_template(self, path: str | None = None, kinds: list[str] | None = None
                            ) -> Path | None:
        """Write the Excel template for the types chosen."""
        loads = self._type_loads()
        filled = True
        if kinds is None:
            used = {kind for _, _, kind, *_ in import_plan._entries(self.state)}
            dialog = TemplateDialog(used, set(loads), self)
            if not dialog.exec():
                return None
            kinds, filled = dialog.kinds(), dialog.filled.isChecked()
        opened = path is None
        if path is None:
            folder = self.state.path.parent if self.state.path else Path.home()
            path, _ = QFileDialog.getSaveFileName(
                self, tr("Plantilla de Excel"), str(folder / tr("cargas_conexiones.xlsx")),
                "Excel (*.xlsx)")
            if not path:
                return None
            if not path.lower().endswith(".xlsx"):
                path += ".xlsx"
        try:
            out = load_sheets.write_template(path, import_plan.type_sheets(
                self.state, loads, kinds, filled), self.state.units)
        except OSError as exc:
            QMessageBox.warning(self, tr("Plantilla de Excel"), tr(
                "No se pudo escribir {path}: {error}", path=path, error=exc))
            return None
        self.statusBar().showMessage(tr("Excel escrito en {path}", path=out), 8000)
        if opened:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))
        return out
