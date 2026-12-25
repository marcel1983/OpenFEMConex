# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The commands that write the drawings of the connections and their STEP files: which ones,
how and in which folder. ``DrawingWindow`` is the part of the main window."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from openfemconex.drawing.export import FIRST, Drawings, can_draw, export, name_of
from openfemconex.gui.state import ProjectState
from openfemconex.i18n import tr
from openfemconex.step import Solids
from openfemconex.step import export as export_solids

__all__ = ["DrawingDialog", "DrawingWindow", "StepDialog"]

PDF = "planos.pdf"
CHECKED, UNCHECKED = Qt.CheckState.Checked, Qt.CheckState.Unchecked


class ExportDialog(QDialog):
    """Connections to write and the folder of the files."""

    title = ""
    intro = ""
    suffix = ""
    """Of the folder, after the name of the project."""

    def __init__(self, state: ProjectState, entries: list[tuple[int, str]], current: int,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr(self.title))
        self.resize(560, 560)
        layout = QVBoxLayout(self)
        intro = QLabel(tr(self.intro))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.list = QListWidget()
        for index, text in entries:
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, index)
            if self.can(state, index):
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(CHECKED if index == current else UNCHECKED)
            else:
                item.setFlags(Qt.ItemFlag.NoItemFlags)
                item.setText(f"{text} ({tr('sin plano por ahora')})")
            self.list.addItem(item)
        layout.addWidget(self.list, 1)
        row = QHBoxLayout()
        for text, value in (("Marcar todas", CHECKED), ("Desmarcar todas", UNCHECKED)):
            button = QPushButton(tr(text))
            button.clicked.connect(lambda _=False, v=value: self.mark(v))
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)
        form = QFormLayout()
        self._options(state, form)
        self.folder = QLineEdit()
        if state.path is not None:
            path = state.path.resolve()
            self.folder.setText(str(path.with_name(path.stem + self.suffix)))
        browse = QPushButton(tr("Elegir…"))
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.folder, 1)
        row.addWidget(browse)
        form.addRow(tr("Carpeta"), row)
        layout.addLayout(form)
        self._extras(layout)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save
                               | QDialogButtonBox.StandardButton.Cancel)
        self.ok = box.button(QDialogButtonBox.StandardButton.Save)
        self.ok.setText(tr("Exportar"))
        box.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Cancelar"))
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        self.list.itemChanged.connect(lambda _: self._sync())
        self.folder.textChanged.connect(lambda _: self._sync())
        self._sync()

    def can(self, state: ProjectState, index: int) -> bool:
        return True

    def _options(self, state: ProjectState, form: QFormLayout) -> None:
        """Rows above the folder."""

    def _extras(self, layout: QVBoxLayout) -> None:
        """What goes below the folder."""

    def mark(self, value: Qt.CheckState) -> None:
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                item.setCheckState(value)

    def chosen(self) -> list[int]:
        items = [self.list.item(i) for i in range(self.list.count())]
        return [i.data(Qt.ItemDataRole.UserRole) for i in items
                if i.flags() & Qt.ItemFlag.ItemIsUserCheckable and i.checkState() == CHECKED]

    def _browse(self) -> None:
        path = QFileDialog.getExistingDirectory(self, tr("Carpeta de los archivos"),
                                                self.folder.text())
        if path:
            self.folder.setText(path)

    def _sync(self) -> None:
        self.ok.setEnabled(bool(self.chosen()) and bool(self.folder.text().strip()))


class DrawingDialog(ExportDialog):
    """Connections to draw and how."""

    title = "Planos DXF"
    intro = ("Elija las conexiones. Cada una sale en un archivo DXF con sus láminas: vistas con "
             "cotas y soldaduras, detalle de cada placa y lista de materiales.")
    suffix = "_planos"

    def can(self, state: ProjectState, index: int) -> bool:
        return can_draw(state.data, index)

    def _options(self, state: ProjectState, form: QFormLayout) -> None:
        self.format = QComboBox()
        self.format.addItem(tr("Milímetros, lámina A3"), False)
        self.format.addItem(tr("Pulgadas, lámina ANSI B (11 x 17 in)"), True)
        units = str((state.data.get("info") or {}).get("units") or "")
        self.format.setCurrentIndex(1 if units.startswith("US") else 0)
        form.addRow(tr("Cotas y láminas"), self.format)
        self.first = QSpinBox()
        self.first.setRange(1, 9000)
        self.first.setPrefix("S-")
        self.first.setValue(FIRST)
        form.addRow(tr("Primera lámina"), self.first)

    def _extras(self, layout: QVBoxLayout) -> None:
        self.pdf = QCheckBox(tr("Escribir también un PDF con todas las láminas"))
        self.pdf.setChecked(True)
        layout.addWidget(self.pdf)


class StepDialog(ExportDialog):
    """Connections to write as solids."""

    title = "Piezas en STEP"
    intro = ("Elija las conexiones. Cada una sale en un archivo STEP, en milímetros, con sus "
             "perfiles, placas y pernos como sólidos con nombre y las placas con sus agujeros. "
             "Las soldaduras no se incluyen.")
    suffix = "_step"


class DrawingWindow:
    """The commands of the main window."""

    state: ProjectState

    def export_drawings(self) -> Drawings | None:
        """Ask what to draw and write the files."""
        entries = [(i, self._name_of(i)) for i in self._batch_indexes()]
        dialog = DrawingDialog(self.state, entries, self._current_index(), self)
        if not dialog.exec():
            return None
        return self.write_drawings(dialog.chosen(), dialog.folder.text().strip(),
                                   dialog.format.currentData(), dialog.first.value(),
                                   dialog.pdf.isChecked())

    def write_drawings(self, chosen: list[int], folder: str | Path, imperial: bool = False,
                       first: int = FIRST, pdf: bool = True) -> Drawings | None:
        wait, progress = self._wait_export(tr("Planos DXF"), len(chosen))
        try:
            out = export(self.state.data, chosen, folder, imperial, first, PDF if pdf else "",
                         progress)
        except OSError as exc:  # no permission, or the file is open in another program
            QMessageBox.warning(self, tr("Planos DXF"),
                                tr("No se pudieron escribir los planos: {error}", error=exc))
            return None
        finally:
            wait.close()
        self._tell_drawings(out, Path(folder))
        return out

    def _wait_export(self, title: str, count: int
                     ) -> tuple[QProgressDialog, Callable[[int, str], bool]]:
        wait = QProgressDialog(tr("Escribiendo…"), tr("Detener"), 0, count, self)
        wait.setWindowTitle(title)
        wait.setWindowModality(Qt.WindowModality.WindowModal)
        wait.setMinimumDuration(500)

        def progress(done: int, name: str) -> bool:
            wait.setLabelText(tr("Escribiendo {name}…", name=name))
            wait.setValue(done)
            QApplication.processEvents()
            return not wait.wasCanceled()

        return wait, progress

    def export_step(self) -> Solids | None:
        """Ask which connections and write their STEP files."""
        entries = [(i, self._name_of(i)) for i in self._batch_indexes()]
        dialog = StepDialog(self.state, entries, self._current_index(), self)
        if not dialog.exec():
            return None
        return self.write_step(dialog.chosen(), dialog.folder.text().strip())

    def write_step(self, chosen: list[int], folder: str | Path) -> Solids | None:
        wait, progress = self._wait_export(tr("Piezas en STEP"), len(chosen))
        try:
            out = export_solids(self.state.data, chosen, folder, progress)
        except OSError as exc:
            QMessageBox.warning(self, tr("Piezas en STEP"),
                                tr("No se pudieron escribir los archivos: {error}", error=exc))
            return None
        finally:
            wait.close()
        self._tell_step(out, Path(folder))
        return out

    def _tell_step(self, out: Solids, folder: Path) -> None:
        data: dict[str, Any] = self.state.data
        text = tr("Archivos STEP escritos: {n}, con {s} piezas.", n=len(out.files),
                  s=sum(out.pieces.values()))
        lines = [tr("No se pudo escribir {name}: {error}", name=name_of(data, i), error=e)
                 for i, e in out.failed.items()]
        lines += [f"{name_of(data, i)}: {'; '.join(p)}." for i, p in out.pending.items() if p]
        self._tell_export(tr("Piezas en STEP"), text, lines, bool(out.failed), folder)

    def _tell_drawings(self, out: Drawings, folder: Path) -> None:
        text = tr("Planos escritos: {n} archivos DXF, {s} láminas.", n=len(out.files),
                  s=out.sheets)
        data: dict[str, Any] = self.state.data
        lines = [tr("No se pudo dibujar {name}: {error}", name=name_of(data, i), error=e)
                 for i, e in out.failed.items()]
        lines += [tr("{name}, por definir: {what}.", name=name_of(data, i), what="; ".join(p))
                  for i, p in out.pending.items() if p]
        self._tell_export(tr("Planos DXF"), text, lines, bool(out.failed), folder)

    def _tell_export(self, title: str, text: str, lines: list[str], failed: bool,
                     folder: Path) -> None:
        self.log.appendPlainText(f"{text} {folder}")
        self.statusBar().showMessage(text, 8000)
        box = QMessageBox(QMessageBox.Icon.Warning if failed else
                          QMessageBox.Icon.Information, title, text, parent=self)
        box.setInformativeText("\n\n".join(lines[:6]))
        if len(lines) > 6:
            box.setDetailedText("\n\n".join(lines))
        look = box.addButton(tr("Abrir carpeta"), QMessageBox.ButtonRole.ActionRole)
        box.addButton(tr("Cerrar"), QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() is look:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder.resolve())))
