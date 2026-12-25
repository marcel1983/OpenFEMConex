# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The command that writes the drawings of the connections: which ones, the format of the
sheets and the folder. ``DrawingWindow`` is the part of the main window."""

from __future__ import annotations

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

__all__ = ["DrawingDialog", "DrawingWindow"]

PDF = "planos.pdf"
CHECKED, UNCHECKED = Qt.CheckState.Checked, Qt.CheckState.Unchecked


class DrawingDialog(QDialog):
    """Connections to draw and how."""

    def __init__(self, state: ProjectState, entries: list[tuple[int, str]], current: int,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Planos DXF"))
        self.resize(560, 560)
        layout = QVBoxLayout(self)
        intro = QLabel(tr(
            "Elija las conexiones. Cada una sale en un archivo DXF con sus láminas: vistas con "
            "cotas y soldaduras, detalle de cada placa y lista de materiales."))
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.list = QListWidget()
        for index, text in entries:
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, index)
            if can_draw(state.data, index):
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
        self.folder = QLineEdit()
        if state.path is not None:
            path = state.path.resolve()
            self.folder.setText(str(path.with_name(path.stem + "_planos")))
        browse = QPushButton(tr("Elegir…"))
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.folder, 1)
        row.addWidget(browse)
        form.addRow(tr("Carpeta"), row)
        layout.addLayout(form)
        self.pdf = QCheckBox(tr("Escribir también un PDF con todas las láminas"))
        self.pdf.setChecked(True)
        layout.addWidget(self.pdf)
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
        path = QFileDialog.getExistingDirectory(self, tr("Carpeta de los planos"),
                                                self.folder.text())
        if path:
            self.folder.setText(path)

    def _sync(self) -> None:
        self.ok.setEnabled(bool(self.chosen()) and bool(self.folder.text().strip()))


class DrawingWindow:
    """The command of the main window."""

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
        wait = QProgressDialog(tr("Dibujando…"), tr("Detener"), 0, len(chosen), self)
        wait.setWindowTitle(tr("Planos DXF"))
        wait.setWindowModality(Qt.WindowModality.WindowModal)
        wait.setMinimumDuration(500)

        def progress(done: int, name: str) -> bool:
            wait.setLabelText(tr("Dibujando {name}…", name=name))
            wait.setValue(done)
            QApplication.processEvents()
            return not wait.wasCanceled()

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

    def _tell_drawings(self, out: Drawings, folder: Path) -> None:
        text = tr("Planos escritos: {n} archivos DXF, {s} láminas.", n=len(out.files),
                  s=out.sheets)
        self.log.appendPlainText(f"{text} {folder}")
        self.statusBar().showMessage(text, 8000)
        data: dict[str, Any] = self.state.data
        lines = [tr("No se pudo dibujar {name}: {error}", name=name_of(data, i), error=e)
                 for i, e in out.failed.items()]
        lines += [tr("{name}, por definir: {what}.", name=name_of(data, i), what="; ".join(p))
                  for i, p in out.pending.items() if p]
        box = QMessageBox(QMessageBox.Icon.Warning if out.failed else
                          QMessageBox.Icon.Information, tr("Planos DXF"), text, parent=self)
        box.setInformativeText("\n\n".join(lines[:6]))
        if len(lines) > 6:
            box.setDetailedText("\n\n".join(lines))
        look = box.addButton(tr("Abrir carpeta"), QMessageBox.ButtonRole.ActionRole)
        box.addButton(tr("Cerrar"), QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() is look:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder.resolve())))
