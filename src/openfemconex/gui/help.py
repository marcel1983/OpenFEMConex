# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Help window: the manual topics, shipped as Markdown inside the package."""

from __future__ import annotations

from importlib import resources

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from openfemconex import __version__
from openfemconex.i18n import language, tr

__all__ = ["HelpDialog", "about", "find_section", "headings", "topics"]


def _files(lang: str | None = None) -> list[tuple[str, str]]:
    """(file name, Markdown text) of each help topic, in order."""
    lang = lang or language()
    folder = resources.files("openfemconex.help").joinpath(lang)
    if not folder.is_dir():
        folder = resources.files("openfemconex.help").joinpath("es")
    return [(item.name, item.read_text(encoding="utf-8"))
            for item in sorted(folder.iterdir(), key=lambda p: p.name)
            if item.name.endswith(".md")]


def topics(lang: str | None = None) -> list[tuple[str, str]]:
    """(title, Markdown text) of each help topic, in order."""
    return [(text.splitlines()[0].lstrip("# ").strip(), text) for _, text in _files(lang)]


def headings(text: str) -> list[str]:
    """Section headings (## and ###) of a topic, in order."""
    out = []
    fence = False
    for line in text.splitlines():
        if line.startswith("```"):
            fence = not fence
        elif not fence and line.startswith("##"):
            out.append(line.lstrip("#").strip())
    return out


def find_section(topic: str, section: str = "",
                 lang: str | None = None) -> tuple[int, str]:
    """Index of the topic whose file starts with ``topic`` (e.g. ``"08"``) and the
    heading, in the current language, of ``section`` (a heading of the Spanish text:
    the topics of every language keep the same sections in the same order). Returns
    (0, "") when the topic is not found and an empty heading when the section is not."""
    files = _files(lang)
    index = next((i for i, (name, _) in enumerate(files) if name.startswith(topic)), -1)
    if index < 0:
        return 0, ""
    if not section:
        return index, ""
    spanish = next((text for name, text in _files("es") if name.startswith(topic)), "")
    es, here = headings(spanish), headings(files[index][1])
    if section not in es or len(es) != len(here):
        return index, section if section in here else ""
    return index, here[es.index(section)]


class HelpDialog(QDialog):
    def __init__(self, parent: QWidget | None = None, topic: int = 0,
                 section: str = "") -> None:
        super().__init__(parent)
        self._section = section
        self.setWindowTitle(tr("Ayuda") + " — OpenFEMConex")
        self.resize(1000, 720)
        self.index = QListWidget()
        self.index.setMaximumWidth(240)
        self.page = QTextBrowser()
        self.page.setOpenExternalLinks(True)
        # the topics name their figures relative to the help package (img/<lang>/...)
        self.page.setSearchPaths([str(resources.files("openfemconex.help"))])
        self._topics = topics()
        for title, _ in self._topics:
            self.index.addItem(QListWidgetItem(title))
        self.index.currentRowChanged.connect(self._show)
        row = QHBoxLayout()
        row.addWidget(self.index)
        row.addWidget(self.page, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(row, 1)
        layout.addWidget(buttons)
        self.index.setCurrentRow(min(topic, len(self._topics) - 1))

    def _show(self, row: int) -> None:
        if 0 <= row < len(self._topics):
            self.page.setMarkdown(self._topics[row][1])
            if self._section:
                self.go_to(self._section)

    def showEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().showEvent(event)
        if self._section:  # once laid out, the page can scroll to the section
            section, self._section = self._section, ""
            QTimer.singleShot(0, lambda: self.go_to(section))

    def go_to(self, heading: str) -> bool:
        """Scroll the page so that the section ``heading`` is at the top."""
        block = self.page.document().begin()
        while block.isValid():
            if block.blockFormat().headingLevel() > 0 and block.text().strip() == heading:
                self.page.setTextCursor(QTextCursor(block))
                top = self.page.document().documentLayout().blockBoundingRect(block).top()
                self.page.verticalScrollBar().setValue(int(top))
                return True
            block = block.next()
        return False


def about(parent: QWidget | None) -> None:
    text = {
        "es": "<h3>OpenFEMConex {v}</h3><p>Placas base de columna por elementos finitos "
              "(CalculiX) con verificaciones AISC 360 y ACI 318.</p><p>Software libre bajo "
              "AGPL-3.0-or-later. Usa CalculiX (GPL), Gmsh (GPL), OpenConex (GPL), Qt for "
              "Python (LGPL), VTK y PyVista (BSD/MIT).</p><p>Herramienta de apoyo: la "
              "responsabilidad del diseño corresponde al profesional que lo firma.</p>",
        "en": "<h3>OpenFEMConex {v}</h3><p>Column base plates by finite elements (CalculiX) "
              "with AISC 360 and ACI 318 checks.</p><p>Free software under AGPL-3.0-or-later. "
              "Uses CalculiX (GPL), Gmsh (GPL), OpenConex (GPL), Qt for Python (LGPL), VTK "
              "and PyVista (BSD/MIT).</p><p>A support tool: the design is the responsibility "
              "of the engineer who signs it.</p>",
    }[language()].format(v=__version__)
    box = QMessageBox(parent)
    box.setWindowTitle(tr("Acerca de"))
    box.setTextFormat(Qt.TextFormat.RichText)
    box.setText(text)
    box.exec()
