# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Button «Medidas propias» of the section fields: a section by its own sizes in the place of one
of the catalogue."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from openconex.core.own_shapes import OWN, own_label, own_sizes
from openconex.core.shapes import aisc_shapes
from openconex.report.builder import fmt
from openconex.units import Kind, UnitSystem, parse
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QAction, QColor, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from openfemconex.gui.icons import icon
from openfemconex.i18n import tr
from openfemconex.own_sections import NAMES, SIZES, TIPS, kinds_for, own_like
from openfemconex.units import with_unit

__all__ = ["OwnSectionDialog", "offer"]

STEEL = QColor("#5b7fb0")
STEEL_NOTE = ("Revise también el acero: A992 es de perfiles laminados. Para placas, por ejemplo, "
              "ASTM A572 Gr. 50.")


LEGS = ("Desde el talón, por fuera. En un ángulo simple el orden no importa: el ala larga va "
        "primero. En uno doble, las alas a van espalda con espalda")
PROPERTIES = (("A", "A", Kind.AREA), ("Ix", "I<sub>x</sub>", Kind.MOMENT_OF_INERTIA),
              ("Iy", "I<sub>y</sub>", Kind.MOMENT_OF_INERTIA),
              ("Zx", "Z<sub>x</sub>", Kind.SECTION_MODULUS), ("rx", "r<sub>x</sub>", Kind.LENGTH),
              ("ry", "r<sub>y</sub>", Kind.LENGTH))


class SectionSketch(QWidget):
    """The section to scale."""

    def __init__(self) -> None:
        super().__init__()
        self.key, self.sizes = "", ()
        self.setMinimumSize(170, 170)

    def show_section(self, key: str, sizes: tuple[float, ...]) -> None:
        self.key, self.sizes = key, sizes
        self.update()

    def outline(self) -> QPainterPath:
        """In mm, with y downwards."""
        path = QPainterPath()
        path.setFillRule(Qt.FillRule.OddEvenFill)
        v = dict(zip(OWN[self.key].sizes, self.sizes, strict=True))
        if self.key == "CHS":
            D, t = v["D"], v["t"]
            path.addEllipse(QRectF(0, 0, D, D))
            path.addEllipse(QRectF(t, t, D - 2 * t, D - 2 * t))
        elif self.key in ("RHS", "SHS"):
            t = v["t"]
            b, d = (v["a"], v["a"]) if self.key == "SHS" else (v["b"], v["d"])
            path.addRoundedRect(QRectF(0, 0, b, d), 2 * t, 2 * t)
            path.addRoundedRect(QRectF(t, t, b - 2 * t, d - 2 * t), t, t)
        elif self.key in ("L", "2L"):
            a, b, t = v["lz"], v["ly"], v["t"]
            path.addRect(QRectF(0, 0, t, a))
            path.addRect(QRectF(t, a - t, b - t, t))
            if self.key == "2L":
                path.addRect(QRectF(-2 * t, 0, t, a))
                path.addRect(QRectF(-b - t, a - t, b - t, t))
        else:
            d, f, tf, tw = v["d"], v["f"], v["tf"], v["tw"]
            web = 0.0 if self.key == "U" else (f - tw) / 2
            path.addRect(QRectF(0, 0, f, tf))
            low = d if self.key == "T" else d - tf
            path.addRect(QRectF(web, tf, tw, low - tf))
            if self.key != "T":
                path.addRect(QRectF(0, low, f, tf))
        return path

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt API)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), self.palette().color(QPalette.ColorRole.Base))
        if not self.key:
            return
        path = self.outline()
        box = path.boundingRect()
        scale = min((self.width() - 24) / box.width(), (self.height() - 24) / box.height())
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(scale, scale)
        p.translate(-box.center())
        p.setPen(QPen(STEEL.darker(140), 0))
        p.setBrush(STEEL)
        p.drawPath(path)


class OwnSectionDialog(QDialog):
    """Kind and sizes of a section; :attr:`label` is what goes in the field."""

    def __init__(self, kinds: list[str], current: str, units: UnitSystem,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Sección con medidas propias"))
        self.units, self.current, self.label = units, current, ""
        self.inches = "in" in units.unit(Kind.LENGTH)
        self.kind = QComboBox()
        for k in kinds:
            self.kind.addItem(tr(NAMES[k]), k)
        self.kind.activated.connect(self._start)
        self.edits: dict[str, QLineEdit] = {}
        self.form = QFormLayout()
        self.form.addRow(tr("Sección"), self.kind)
        used = {s for k in kinds for s in OWN[k].sizes}
        for key in (k for k in SIZES if k in used):
            edit = QLineEdit()
            edit.setPlaceholderText(tr("valor con unidad, p. ej. 1 in o 25 mm"))
            edit.setToolTip(tr(LEGS if key in ("lz", "ly") else TIPS.get(key, "")))
            edit.textEdited.connect(self._show)
            self.edits[key] = edit
            self.form.addRow(tr({"lz": "Ala a", "ly": "Ala b"}.get(key, SIZES[key])), edit)
        self.sketch, self.props = SectionSketch(), QLabel()
        self.props.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.note, self.error = QLabel(tr(STEEL_NOTE)), QLabel()
        for w in (self.note, self.error):
            w.setWordWrap(True)
        self.error.setStyleSheet("color: #d03040;")
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                        | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        left, row, layout = QVBoxLayout(), QHBoxLayout(), QVBoxLayout(self)
        left.addLayout(self.form)
        left.addStretch(1)
        right = QVBoxLayout()
        right.addWidget(self.sketch, 1)
        right.addWidget(self.props)
        row.addLayout(left, 1)
        row.addLayout(right)
        layout.addLayout(row, 1)
        for w in (self.note, self.error, self.buttons):
            layout.addWidget(w)
        found = own_sizes(current, check=False)
        self.kind.setCurrentIndex(max(0, self.kind.findData(found[0] if found else
                                                           _alike(kinds, current))))
        self._start()

    def _start(self) -> None:
        """The sizes of the section of the field, or of an example when it is of another kind."""
        key = self.kind.currentData()
        found = own_sizes(self.current, check=False)
        sizes = found[1] if found and found[0] == key else own_like(key, self.current)
        for k, edit in self.edits.items():
            self.form.setRowVisible(edit, k in OWN[key].sizes)
        for k, v in zip(OWN[key].sizes, sizes, strict=True):
            self.edits[k].setText(f"{round(v / 25.4, 4):g} in" if self.inches else f"{v:.6g} mm")
        self.note.setVisible(key == "I")
        self._show()

    def _show(self) -> None:
        key = self.kind.currentData()
        self.label = ""
        try:
            sizes = tuple(float(parse(with_unit(self.edits[k].text(), Kind.LENGTH, self.units),
                                      Kind.LENGTH, self.units)) for k in OWN[key].sizes)
        except ValueError:
            self._wrong(tr("Escriba todas las medidas, con su unidad."))
            return
        label = own_label(key, sizes, self.inches)
        try:
            row = aisc_shapes().get(label)
        except (LookupError, ValueError):
            self._wrong(tr("Esas medidas no forman una sección: revise los espesores."))
            return
        self.label = label
        self.sketch.show_section(key, sizes)
        p = row.properties
        lines = [f"<b>{label}</b>", *(f"{name} = {fmt(p[k], kind, self.units)}"
                                       for k, name, kind in PROPERTIES if p.get(k))]
        self.props.setText("<br>".join(lines))
        self.error.clear()
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)

    def _wrong(self, text: str) -> None:
        self.error.setText(text)
        self.props.clear()
        self.sketch.show_section("", ())
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)


def _alike(kinds: list[str], current: str) -> str:
    """The first of ``kinds`` that is like a shape of the catalogue."""
    return next((k for k in kinds_for([current]) if k in kinds), "")


def offer(box: QComboBox, units: Callable[[], UnitSystem], same: bool = False) -> QAction:
    """Put the button in an editable list of shapes. It gives the kinds of section that the list
    has; with ``same``, only those of the family of the shape chosen, because another field says
    which family it is."""
    action = QAction(icon("sections"), tr("Medidas propias…"), box)
    action.setToolTip(tr("Sección con medidas propias, que no está en el catálogo AISC"))

    def choose(*_: Any) -> None:
        current = box.currentText().strip()
        kinds = kinds_for([box.itemText(i) for i in range(box.count())])
        if same:
            mine = set(kinds_for([current]))
            if mine & {"RHS", "SHS", "CHS"}:
                mine |= {"RHS", "SHS", "CHS"}
            kinds = [k for k in kinds if k in mine] or kinds
        dialog = OwnSectionDialog(kinds, current, units(), box)
        if dialog.exec() and dialog.label:
            box.setEditText(dialog.label)
            box.textActivated.emit(dialog.label)

    def typed() -> None:
        """A label typed by hand is not in the list, so the list does not announce it."""
        text = box.currentText().strip()
        if own_sizes(text, check=False):
            box.textActivated.emit(text)

    action.triggered.connect(choose)
    box.lineEdit().editingFinished.connect(typed)
    box.lineEdit().addAction(action, QLineEdit.ActionPosition.TrailingPosition)
    return action
