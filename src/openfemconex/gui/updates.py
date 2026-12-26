# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Look for a newer version on GitHub, show its notes and download it if the user agrees.

The program does not install anything: it leaves the verified file in the folder that the
user chose. The only thing sent is the request itself, with the version of the program.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from datetime import date
from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QTextDocument
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from openfemconex import __version__, updates
from openfemconex.gui import theme
from openfemconex.i18n import tr
from openfemconex.updates import Offer, Package

__all__ = ["Checker", "Downloader", "UpdateDialog", "UpdateWindow"]

AUTO, LAST, SKIP = "updates/auto", "updates/last_check", "updates/skip"
"""Preferences: look when opening, day of the last answer, version not to announce."""


def _request(url: str, timeout: int) -> QNetworkRequest:
    request = QNetworkRequest(QUrl(url))
    request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader,
                      f"OpenFEMConex/{__version__}")
    request.setTransferTimeout(timeout)  # ms without receiving anything
    return request


def _status(reply: QNetworkReply) -> int:
    return int(reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) or 0)


def _megabytes(size: float) -> str:
    return f"{size / 1e6:.0f} MB"


class Checker(QObject):
    """Asks GitHub for the published versions."""

    found = Signal(object)
    """``updates.Offer``."""
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None, url: str = updates.RELEASES_API) -> None:
        super().__init__(parent)
        self.url = url
        self._net = QNetworkAccessManager(self)
        self._reply: QNetworkReply | None = None

    def start(self) -> None:
        if self._reply is not None:
            return
        request = _request(self.url, 15000)
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        self._reply = self._net.get(request)
        self._reply.finished.connect(self._finished)

    def _finished(self) -> None:
        reply, self._reply = self._reply, None
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            if _status(reply) in (403, 429):
                self.failed.emit(tr("GitHub no acepta más consultas desde esta red por ahora. "
                                    "Intente de nuevo en una hora."))
            else:
                self.failed.emit(tr("No se pudo consultar GitHub: {error}",
                                    error=reply.errorString()))
            return
        try:
            releases = updates.read_releases(json.loads(bytes(reply.readAll().data())))
            offer = updates.find_offer(releases, __version__, updates.system_suffix())
        except ValueError:
            self.failed.emit(tr("La respuesta de GitHub no se pudo leer."))
            return
        self.found.emit(offer)


class Downloader(QObject):
    """Downloads a file next to its final place and moves it there once verified."""

    progress = Signal(float, float)
    """Bytes received and total (float: a Qt int stops at 2 GB)."""
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, package: Package, target: Path, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.package, self.target = package, Path(target)
        self.part = self.target.with_name(self.target.name + ".part")
        self._net = QNetworkAccessManager(self)
        self._reply: QNetworkReply | None = None
        self._file = None
        self._hash = hashlib.sha256()
        self._size = 0

    @property
    def running(self) -> bool:
        return self._reply is not None

    def start(self) -> None:
        try:
            free = shutil.disk_usage(self.target.parent).free
            if free < self.package.size:
                self.failed.emit(tr("No hay espacio en el disco: hacen falta {size}.",
                                    size=_megabytes(self.package.size)))
                return
            self._file = open(self.part, "wb")
        except OSError as error:
            self._write_failed(error)
            return
        self._reply = self._net.get(_request(self.package.url, 60000))
        self._reply.readyRead.connect(self._read)
        self._reply.finished.connect(self._finished)

    def cancel(self) -> None:
        """Stop and delete what was downloaded; emits nothing."""
        reply, self._reply = self._reply, None
        if reply is not None:
            reply.abort()
            reply.deleteLater()
        self._discard()

    def _discard(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None
            self.part.unlink(missing_ok=True)

    def _fail(self, message: str) -> None:
        self.cancel()
        self.failed.emit(message)

    def _write_failed(self, error: OSError) -> None:
        self._fail(tr("No se pudo escribir el archivo: {error}",
                      error=error.strerror or str(error)))

    def _read(self) -> None:
        if self._reply is None:
            return
        data = bytes(self._reply.readAll().data())
        self._size += len(data)
        if self._size > self.package.size:
            self._fail(tr("El archivo descargado no es el publicado. Se borró."))
            return
        self._hash.update(data)
        try:
            self._file.write(data)
        except OSError as error:
            self._write_failed(error)
            return
        self.progress.emit(self._size, self.package.size)

    def _finished(self) -> None:
        if self._reply is None:  # cancelled
            return
        if self._reply.error() != QNetworkReply.NetworkError.NoError:
            self._fail(tr("La descarga se interrumpió: {error}",
                          error=self._reply.errorString()))
            return
        self._read()
        if self._reply is None:  # the last part failed
            return
        if (self._size != self.package.size
                or (self.package.sha256 and self._hash.hexdigest() != self.package.sha256)):
            self._fail(tr("El archivo descargado no es el publicado. Se borró."))
            return
        try:
            self._file.close()
            os.replace(self.part, self.target)
        except OSError as error:
            self._write_failed(error)
            return
        self._file = None
        self._reply.deleteLater()
        self._reply = None
        self.done.emit(str(self.target))


def _install_steps() -> str:
    if sys.platform == "win32":
        return tr("Cierre el programa, descomprima la carpeta completa y ejecute "
                  "<b>openfemconex.exe</b> desde la carpeta nueva.")
    if sys.platform == "darwin":
        return tr("Cierre el programa, abra el archivo y reemplace <b>OpenFEMConex.app</b>. La "
                  "primera vez, ábralo con clic derecho › Abrir.")
    return tr("Cierre el programa, descomprima el archivo y ejecute "
              "<b>openfemconex/openfemconex</b> desde la carpeta nueva.")


class UpdateDialog(QDialog):
    """State of the search, notes of the new version and its download."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.offer = Offer()
        self.download: Downloader | None = None
        self.saved: Path | None = None
        self.setWindowTitle(tr("Actualizaciones") + " — OpenFEMConex")
        self.resize(640, 520)
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.RichText)
        self.title.setWordWrap(True)
        self.notes = QTextBrowser()
        self.notes.setOpenExternalLinks(True)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setOpenExternalLinks(True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.auto = QCheckBox(tr("Buscar una vez al día al abrir el programa"))
        self.auto.setToolTip(tr("Solo pregunta a GitHub qué versiones hay. No envía datos del "
                                "proyecto ni descarga nada sin permiso"))
        self.auto.setChecked(theme.settings().value(AUTO, True, type=bool))
        self.auto.toggled.connect(lambda on: theme.settings().setValue(AUTO, on))
        self.skip_button = QPushButton(tr("Omitir esta versión"))
        self.skip_button.setToolTip(tr("No volver a avisar de esta versión al abrir"))
        self.skip_button.clicked.connect(self._skip)
        self.page_button = QPushButton(tr("Ver en GitHub"))
        self.page_button.clicked.connect(self._open_page)
        self.main_button = QPushButton()
        self.main_button.setDefault(True)
        self.main_button.clicked.connect(self._main_action)
        self.close_button = QPushButton(tr("Cerrar"))
        self.close_button.setAutoDefault(False)
        self.close_button.clicked.connect(self.reject)
        row = QHBoxLayout()
        row.addWidget(self.skip_button)
        row.addStretch(1)
        for button in (self.page_button, self.main_button, self.close_button):
            row.addWidget(button)
        layout = QVBoxLayout(self)
        layout.addWidget(self.title)
        layout.addWidget(self.notes, 1)
        layout.addWidget(self.message)
        layout.addWidget(self.bar)
        layout.addWidget(self.auto)
        layout.addLayout(row)
        self.show_searching()

    @property
    def downloading(self) -> bool:
        return self.download is not None and self.download.running

    # ------------------------------------------------------------------ states
    def _set(self, title: str, message: str = "", *, notes: bool = False, bar: bool = False,
             main: str = "", skip: bool = False) -> None:
        self.title.setText(f"<h3>{title}</h3>")
        self.message.setText(message)
        self.message.setVisible(bool(message))
        self.notes.setVisible(notes)
        self.bar.setVisible(bar)
        self.main_button.setText(main)
        self.main_button.setVisible(bool(main))
        self.skip_button.setVisible(skip)
        self.close_button.setText(tr("Cancelar") if bar and self.downloading else tr("Cerrar"))

    def show_searching(self) -> None:
        self._set(tr("Buscando actualizaciones…"),
                  tr("Versión instalada: {version}", version=__version__))

    def show_error(self, message: str) -> None:
        self._set(tr("No se pudo buscar"), message)

    def show_offer(self, offer: Offer) -> None:
        self.offer = offer
        waiting = "" if offer.waiting is None else tr(
            "La versión {version} ya está publicada, pero su archivo para este sistema todavía "
            "no. Suele tardar unas horas.", version=offer.waiting.name)
        if offer.release is None:
            self._set(tr("No hay una versión nueva para descargar") if waiting
                      else tr("Tiene la última versión"),
                      waiting or tr("Versión instalada: {version}", version=__version__))
            return
        parts = []
        for release in offer.newer:
            parts.append(f"# OpenFEMConex {release.name}\n\n"
                         + (release.notes or tr("Esta versión no tiene notas publicadas.")))
        self.notes.document().setMarkdown(
            "\n\n".join(parts), QTextDocument.MarkdownFeature.MarkdownDialectGitHub
            | QTextDocument.MarkdownFeature.MarkdownNoHTML)
        self.show_ready(waiting)

    def show_ready(self, message: str = "") -> None:
        release, package = self.offer.release, self.offer.package
        lines = [message] if message else []
        if package is None:
            lines.append(tr("No se publica un archivo para este sistema: hay que instalarla "
                            "desde el código."))
        elif not getattr(sys, "frozen", False):
            lines.append(tr("Este programa corre desde el código: también se actualiza con "
                            "<b>git pull</b>."))
        self._set(tr("Hay una versión nueva: {version}", version=release.name)
                  + "<br><small>" + tr("Versión instalada: {version}", version=__version__)
                  + "</small>", "<br>".join(lines), notes=True, skip=True,
                  main="" if package is None else tr("Descargar ({size})…",
                                                     size=_megabytes(package.size)))

    # ------------------------------------------------------------------ actions
    def _main_action(self) -> None:
        if self.saved is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.saved.parent)))
        else:
            self.choose_and_download()

    def _open_page(self) -> None:
        release = self.offer.release or self.offer.waiting
        QDesktopServices.openUrl(QUrl(release.page if release else updates.PAGE))

    def _skip(self) -> None:
        theme.settings().setValue(SKIP, self.offer.release.name)
        self.reject()

    def choose_and_download(self) -> None:
        folder = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DownloadLocation) or str(Path.home())
        path, _ = QFileDialog.getSaveFileName(self, tr("Guardar la versión nueva"),
                                              str(Path(folder) / self.offer.package.name))
        if path:
            self.start_download(Path(path))

    def start_download(self, target: Path) -> None:
        self.download = Downloader(self.offer.package, target, self)
        self.download.progress.connect(self._progress)
        self.download.done.connect(self._downloaded)
        self.download.failed.connect(self._download_failed)
        self.bar.setValue(0)
        self.download.start()
        if self.downloading:
            self._set(tr("Descargando la versión {version}", version=self.offer.release.name),
                      tr("Puede seguir trabajando mientras descarga."), notes=True, bar=True)

    def _progress(self, size: float, total: float) -> None:
        self.bar.setValue(int(1000 * size / total))
        self.bar.setFormat(f"{_megabytes(size)} / {_megabytes(total)}")

    def _downloaded(self, path: str) -> None:
        self.saved = Path(path)
        checked = tr("Descarga completa y comprobada:") if self.offer.package.sha256 else tr(
            "Descarga completa:")
        self._set(tr("Versión {version} descargada", version=self.offer.release.name),
                  f"{checked} {self.saved.name}<br><br>{_install_steps()}",
                  notes=True, main=tr("Abrir la carpeta"))

    def _download_failed(self, message: str) -> None:
        self.show_ready(message)

    def confirm_stop(self) -> bool:
        """True when nothing is being downloaded or the user agrees to cancel it."""
        if not self.downloading:
            return True
        answer = QMessageBox.question(
            self, tr("Actualizaciones"), tr("¿Cancelar la descarga de la versión nueva?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return False
        if self.downloading:  # it may have finished behind the question
            self.download.cancel()
        return True

    def reject(self) -> None:  # also Esc and the button of the window
        if self.confirm_stop():
            super().reject()


class UpdateWindow:
    """Part of the main window that looks for updates."""

    update_dialog: UpdateDialog | None = None
    _update_checker: Checker | None = None

    def check_updates(self) -> None:
        """Help > Check for updates: always answers."""
        if self.update_dialog is not None and self.update_dialog.downloading:
            self.update_dialog.show()
            self.update_dialog.raise_()
            return
        dialog = self._new_update_dialog()
        dialog.show()
        self._search(dialog.show_offer, dialog.show_error)

    def check_updates_on_start(self) -> None:
        """Once a day, and only speaks when there is something to download."""
        store = theme.settings()
        if (store.value(AUTO, True, type=bool)
                and store.value(LAST, "") != date.today().isoformat()):
            self._search(self._announce, lambda _message: None)

    def _search(self, found, failed) -> None:
        if self._update_checker is not None:
            self._update_checker.deleteLater()
        self._update_checker = Checker(self)
        self._update_checker.found.connect(found)
        self._update_checker.failed.connect(failed)
        self._update_checker.start()

    def _new_update_dialog(self) -> UpdateDialog:
        if self.update_dialog is not None:
            self.update_dialog.deleteLater()
        self.update_dialog = UpdateDialog(self)
        return self.update_dialog

    def _announce(self, offer: Offer) -> None:
        store = theme.settings()
        if offer.waiting is None:  # otherwise ask again the next time
            store.setValue(LAST, date.today().isoformat())
        if offer.release is None or offer.release.name == store.value(SKIP, ""):
            return
        dialog = self._new_update_dialog()
        dialog.show_offer(offer)
        dialog.show()

    def _confirm_stop_update(self) -> bool:
        return self.update_dialog is None or self.update_dialog.confirm_stop()
