# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Search of newer versions: what is offered, and the download against a local server."""

import hashlib
import json
import os
import re
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from openfemconex import __version__, updates
from openfemconex.i18n import EN

LINUX = "-linux-x86_64.tar.gz"
WINDOWS = "-windows-x64.zip"


def asset(tag, suffix=LINUX, size=100, **other):
    name = f"openfemconex-{tag}{suffix}"
    return {"name": name, "size": size, "state": "uploaded", "digest": "sha256:" + "a" * 64,
            "browser_download_url": f"{updates.PAGE}/download/{tag}/{name}", **other}


def release(tag, *assets, body="", **other):
    return {"tag_name": tag, "body": body, "draft": False, "prerelease": True,
            "assets": list(assets), **other}


def offer(*items, installed="0.25.0", suffix=LINUX):
    return updates.find_offer(updates.read_releases(list(items)), installed, suffix)


def test_versions_compare_as_numbers_and_prereleases_count():
    found = offer(release("v0.9.0", asset("v0.9.0")), release("v0.100.0", asset("v0.100.0")),
                  release("v0.26.0", asset("v0.26.0")), release("v0.25.0", asset("v0.25.0")))
    assert found.release.name == "0.100.0"
    assert [r.name for r in found.newer] == ["0.100.0", "0.26.0"]
    assert found.package.sha256 == "a" * 64 and found.waiting is None


def test_nothing_newer():
    assert offer(release("v0.25.0", asset("v0.25.0"))) == updates.Offer()
    assert offer(release("v0.26.0", asset("v0.26.0"), draft=True),
                 release("prueba", asset("prueba"))) == updates.Offer()


def test_version_without_its_file_yet():
    # the file of this system is missing, is of another system or is still uploading
    for assets in ((), (asset("v0.27.0", WINDOWS),), (asset("v0.27.0", state="starter"),)):
        found = offer(release("v0.27.0", *assets))
        assert found.release is None and found.waiting.name == "0.27.0"
        found = offer(release("v0.27.0", *assets), release("v0.26.0", asset("v0.26.0")))
        assert found.release.name == "0.26.0" and found.waiting.name == "0.27.0"
        assert [r.name for r in found.newer] == ["0.26.0"]


def test_system_without_a_published_file():
    found = offer(release("v0.26.0", asset("v0.26.0")), suffix="")
    assert found.release.name == "0.26.0" and found.package is None


def test_files_of_other_places_are_not_offered():
    for bad in ({"browser_download_url": "https://example.com/a.tar.gz"},
                {"browser_download_url": f"http{updates.PAGE[5:]}/download/v0.26.0/a"},
                {"name": "../a" + LINUX}, {"size": 0}):
        assert offer(release("v0.26.0", asset("v0.26.0", **bad))).release is None


def test_answer_that_is_not_a_list():
    for data in ({"message": "rate limit"}, ["x"], None):
        with pytest.raises(ValueError):
            updates.read_releases(data)


def test_suffixes_are_those_of_the_workflow():
    workflow = Path(__file__).parents[1] / ".github" / "workflows" / "package.yml"
    text = workflow.read_text(encoding="utf-8")
    for system, machine in (("linux", "x86_64"), ("darwin", "arm64"), ("win32", "AMD64")):
        suffix = updates.system_suffix(system, machine)
        assert suffix and suffix in text
    assert updates.system_suffix("darwin", "x86_64") == ""
    assert updates.system_suffix("linux", "aarch64") == ""


# ---------------------------------------------------------------------- window
pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QMessageBox, QWidget  # noqa: E402

from openfemconex.gui import theme  # noqa: E402
from openfemconex.gui import updates as gui  # noqa: E402

CONTENT = bytes(range(256)) * 4000


def test_every_text_has_its_english():
    source = Path(gui.__file__).read_text(encoding="utf-8")
    texts = [re.sub(r'"\s+"', "", t) for t in
             re.findall(r'\btr\(\s*"((?:[^"]|"\s+")*)"', source)]
    assert len(texts) > 25
    assert [t for t in texts if t not in EN] == []


@pytest.fixture
def server():
    """Local server with the files of ``paths``; "cut" closes before the end."""
    paths = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            status, body = paths.get(self.path, (404, b"no"))
            self.send_response(200 if status == "cut" else status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            try:
                self.wfile.write(body[:len(body) // 2] if status == "cut" else body)
            except ConnectionError:  # the download was cancelled
                pass

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    httpd.paths, httpd.root = paths, f"http://127.0.0.1:{httpd.server_port}"
    yield httpd
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture
def store(monkeypatch, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(theme, "settings", lambda: settings)
    return settings


class Window(gui.UpdateWindow, QWidget):
    pass


@pytest.fixture
def window(qtbot, store, server, monkeypatch):
    """A window whose searches go to the local server, on Linux."""
    monkeypatch.setattr(updates, "system_suffix", lambda: LINUX)
    checker = gui.Checker
    monkeypatch.setattr(gui, "Checker", lambda parent: checker(parent, server.root + "/api"))
    w = Window()
    qtbot.addWidget(w)
    return w


def publish(server, *items):
    server.paths["/api"] = (200, json.dumps(items).encode())


def package(server, content=CONTENT, sha256=None, size=None):
    server.paths["/file"] = (200, content)
    return updates.Package("new" + LINUX, server.root + "/file", size or len(CONTENT),
                           hashlib.sha256(CONTENT).hexdigest() if sha256 is None else sha256)


def test_download_is_verified(qtbot, server, tmp_path):
    down = gui.Downloader(package(server), tmp_path / "new.zip")
    with qtbot.waitSignal(down.done, timeout=10000):
        down.start()
    assert (tmp_path / "new.zip").read_bytes() == CONTENT
    assert not down.part.exists() and not down.running


@pytest.mark.parametrize("case", ["digest", "short", "long", "missing", "cut"])
def test_bad_download_leaves_nothing(qtbot, server, tmp_path, case):
    (tmp_path / "new.zip").write_bytes(b"before")
    pack = package(server, {"digest": CONTENT[::-1], "short": CONTENT[:-1],
                            "long": CONTENT + b"x"}.get(case, CONTENT))
    if case == "missing":
        server.paths.clear()
    if case == "cut":
        server.paths["/file"] = ("cut", CONTENT)
    down = gui.Downloader(pack, tmp_path / "new.zip")
    with qtbot.waitSignal(down.failed, timeout=10000):
        down.start()
    assert not down.part.exists() and not down.running
    assert (tmp_path / "new.zip").read_bytes() == b"before"


def test_folder_that_cannot_be_written(qtbot, server, tmp_path):
    down = gui.Downloader(package(server), tmp_path / "no" / "new.zip")
    with qtbot.waitSignal(down.failed, timeout=10000):
        down.start()


def test_search_by_hand_shows_the_notes_and_downloads(qtbot, server, window, tmp_path):
    publish(server, release("v99.1.0", asset("v99.1.0")),
            release("v99.0.0", asset("v99.0.0"), body="## Llave\n\n<b>Corrección</b> uno"))
    window.check_updates()
    dialog = window.update_dialog
    assert "Buscando" in dialog.title.text()
    qtbot.waitUntil(lambda: dialog.offer.release is not None, timeout=10000)
    assert "99.1.0" in dialog.title.text() and __version__ in dialog.title.text()
    notes = dialog.notes.toPlainText()
    assert "no tiene notas" in notes and "Corrección" in notes
    assert notes.index("99.1.0") < notes.index("99.0.0")
    dialog.offer = updates.Offer(dialog.offer.release, package(server), dialog.offer.newer)
    dialog.start_download(tmp_path / "new.zip")
    assert dialog.downloading
    qtbot.waitUntil(lambda: dialog.saved is not None, timeout=10000)
    assert "comprobada" in dialog.message.text()
    assert dialog.saved.read_bytes() == CONTENT


def test_search_by_hand_always_answers(qtbot, server, window):
    window.check_updates()  # 404
    qtbot.waitUntil(lambda: "No se pudo" in window.update_dialog.title.text(), timeout=10000)
    server.paths["/api"] = (403, b"{}")
    window.check_updates()
    qtbot.waitUntil(lambda: "una hora" in window.update_dialog.message.text(), timeout=10000)
    publish(server, release("v0.1.0", asset("v0.1.0")))
    window.check_updates()
    qtbot.waitUntil(lambda: "última versión" in window.update_dialog.title.text(),
                    timeout=10000)
    publish(server, release("v99.0.0"))
    window.check_updates()
    qtbot.waitUntil(lambda: "todavía" in window.update_dialog.message.text(), timeout=10000)


def test_search_on_start(qtbot, server, window, store):
    server.paths["/api"] = (500, b"")
    window.check_updates_on_start()
    with qtbot.waitSignal(window._update_checker.failed, timeout=10000):
        pass
    assert window.update_dialog is None and not store.contains(gui.LAST)  # silent
    publish(server, release("v99.0.0"))  # without files: asks again the next time
    window.check_updates_on_start()
    with qtbot.waitSignal(window._update_checker.found, timeout=10000):
        pass
    assert window.update_dialog is None and not store.contains(gui.LAST)
    publish(server, release("v99.0.0", asset("v99.0.0")))
    window.check_updates_on_start()
    qtbot.waitUntil(lambda: window.update_dialog is not None, timeout=10000)
    assert window.update_dialog.isVisible()
    assert store.value(gui.LAST) == date.today().isoformat()
    window.update_dialog.skip_button.click()
    assert store.value(gui.SKIP) == "99.0.0"
    # once a day, and not again for the skipped version
    window._update_checker = window.update_dialog = None
    window.check_updates_on_start()
    assert window._update_checker is None
    store.setValue(gui.LAST, "2000-01-01")
    window.check_updates_on_start()
    with qtbot.waitSignal(window._update_checker.found, timeout=10000):
        pass
    assert window.update_dialog is None


def test_search_on_start_can_be_turned_off(window, store):
    dialog = window._new_update_dialog()
    assert dialog.auto.isChecked()
    dialog.auto.setChecked(False)
    window.check_updates_on_start()
    assert window._update_checker is None


def test_cancel_asks_first(qtbot, server, window, tmp_path, monkeypatch):
    dialog = window._new_update_dialog()
    dialog.show_offer(offer(release("v99.0.0", asset("v99.0.0"))))
    dialog.offer = updates.Offer(dialog.offer.release, package(server), dialog.offer.newer)
    dialog.show()
    dialog.start_download(tmp_path / "new.zip")
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: QMessageBox.StandardButton.No)
    assert not window._confirm_stop_update()
    dialog.reject()
    assert dialog.downloading and dialog.isVisible()
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: QMessageBox.StandardButton.Yes)
    assert window._confirm_stop_update()
    assert not dialog.downloading and list(tmp_path.glob("new*")) == []
