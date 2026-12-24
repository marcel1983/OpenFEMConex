# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Shared setup of the tests."""

import sys

import pytest


@pytest.hookimpl(trylast=True)
def pytest_runtest_teardown():
    """Destroy the windows that the test closed.

    pytest-qt closes them with deleteLater(), which waits for an event loop that never
    runs again. They pile up, and every new window takes longer than the one before.
    """
    widgets = sys.modules.get("PySide6.QtWidgets")
    if widgets is None or widgets.QApplication.instance() is None:
        return
    from PySide6.QtCore import QCoreApplication, QEvent

    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
