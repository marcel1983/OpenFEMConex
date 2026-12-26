# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""Icons drawn with QPainter, so the program ships no image files."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

STEEL = QColor("#3d5a80")
ACCENT = QColor("#e07a1f")
CONCRETE = QColor("#9aa0a6")
GREEN = QColor("#2e8b57")
RED = QColor("#c0392b")
SIZE = 64


def _pen(color: QColor, width: float = 4.0) -> QPen:
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _poly(*pts: tuple[float, float]) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in pts])


def _column(p: QPainter) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(STEEL)
    p.drawRect(QRectF(12, 10, 40, 9))
    p.drawRect(QRectF(12, 45, 40, 9))
    p.drawRect(QRectF(28, 19, 8, 26))


def _sections(p: QPainter) -> None:
    """Built-up I-shape: three plates with weld marks."""
    p.setPen(_pen(STEEL, 2))
    p.setBrush(QColor("#c9d6e8"))
    p.drawRect(QRectF(10, 8, 44, 8))
    p.drawRect(QRectF(10, 48, 44, 8))
    p.drawRect(QRectF(28, 16, 8, 32))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ACCENT)
    for x, y, dx, dy in ((28, 16, -4, 4), (36, 16, 4, 4), (28, 48, -4, -4), (36, 48, 4, -4)):
        p.drawPolygon(_poly((x, y), (x + dx, y), (x, y + dy)))


def _materials(p: QPainter) -> None:
    """Stress-strain curve on axes."""
    p.setPen(_pen(QColor("#6b7075"), 3))
    p.drawLine(QPointF(10, 54), QPointF(56, 54))
    p.drawLine(QPointF(10, 54), QPointF(10, 8))
    p.setPen(_pen(ACCENT, 4))
    path = QPainterPath(QPointF(10, 54))
    path.lineTo(QPointF(18, 26))
    path.lineTo(QPointF(28, 26))
    path.quadTo(QPointF(40, 12), QPointF(54, 14))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)


def _plate(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 3))
    p.setBrush(QColor("#c9d6e8"))
    p.drawRect(QRectF(8, 8, 48, 48))
    p.setBrush(Qt.GlobalColor.white)
    for x in (18, 46):
        for y in (18, 46):
            p.drawEllipse(QPointF(x, y), 4, 4)


def _anchor(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 6))
    p.drawLine(QPointF(32, 8), QPointF(32, 50))
    p.setPen(_pen(ACCENT, 6))
    p.drawLine(QPointF(22, 16), QPointF(42, 16))
    p.drawLine(QPointF(22, 52), QPointF(42, 52))


def _concrete(p: QPainter) -> None:
    p.setPen(_pen(QColor("#6b7075"), 3))
    p.setBrush(CONCRETE)
    p.drawPolygon(_poly((8, 24), (32, 14), (56, 24), (56, 50), (32, 58), (8, 50)))
    p.drawLine(QPointF(8, 24), QPointF(32, 34))
    p.drawLine(QPointF(56, 24), QPointF(32, 34))
    p.drawLine(QPointF(32, 34), QPointF(32, 58))


def _weld(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 6))
    p.drawLine(QPointF(8, 50), QPointF(56, 50))
    p.drawLine(QPointF(24, 8), QPointF(24, 50))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ACCENT)
    p.drawPolygon(_poly((27, 47), (27, 26), (48, 47)))


def _stiffener(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 6))
    p.drawLine(QPointF(8, 52), QPointF(56, 52))
    p.drawLine(QPointF(20, 8), QPointF(20, 52))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ACCENT)
    p.drawPolygon(_poly((24, 12), (24, 48), (52, 48), (52, 40)))


def _rebar(p: QPainter) -> None:
    p.setPen(_pen(QColor("#6b7075"), 3))
    p.setBrush(CONCRETE)
    p.drawRect(QRectF(10, 10, 44, 44))
    p.setPen(_pen(ACCENT, 4))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(QRectF(17, 17, 30, 30))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(STEEL)
    for x in (17, 32, 47):
        for y in (17, 32, 47):
            if (x, y) != (32, 32):
                p.drawEllipse(QPointF(x, y), 4, 4)


def _lug(p: QPainter) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(CONCRETE)
    p.drawRect(QRectF(6, 26, 52, 32))
    p.setBrush(STEEL)
    p.drawRect(QRectF(6, 16, 52, 10))
    p.setBrush(RED)
    p.drawRect(QRectF(27, 26, 10, 24))


def _brace(p: QPainter) -> None:
    """Base plate, column, gusset and a diagonal brace."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(STEEL)
    p.drawRect(QRectF(6, 50, 52, 7))
    p.drawRect(QRectF(12, 6, 8, 44))
    p.setBrush(ACCENT)
    p.drawPolygon(_poly((20, 50), (42, 50), (20, 26)))
    p.setPen(_pen(STEEL, 7))
    p.drawLine(QPointF(28, 42), QPointF(56, 12))


def _load(p: QPainter) -> None:
    p.setPen(_pen(RED, 6))
    p.drawLine(QPointF(32, 8), QPointF(32, 44))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(RED)
    p.drawPolygon(_poly((18, 38), (46, 38), (32, 58)))


def _combo(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 5))
    for y in (16, 32, 48):
        p.drawLine(QPointF(24, y), QPointF(54, y))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ACCENT)
    for y in (16, 32, 48):
        p.drawEllipse(QPointF(12, y), 5, 5)


def _mesh(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 3))
    for i in range(5):
        v = 8 + 12 * i
        p.drawLine(QPointF(v, 8), QPointF(v, 56))
        p.drawLine(QPointF(8, v), QPointF(56, v))


def _play(p: QPainter) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(GREEN)
    p.drawPolygon(_poly((18, 10), (52, 32), (18, 54)))


def _stop(p: QPainter) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(RED)
    p.drawRoundedRect(QRectF(14, 14, 36, 36), 5, 5)


def _results(p: QPainter) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    for i, color in enumerate(("#30123b", "#28bbec", "#a2fc3c", "#fb8022", "#7a0403")):
        p.setBrush(QColor(color))
        p.drawRect(QRectF(10 + 9 * i, 12, 9, 40))


def _check(p: QPainter) -> None:
    p.setPen(_pen(GREEN, 8))
    path = QPainterPath(QPointF(10, 34))
    path.lineTo(26, 50)
    path.lineTo(54, 14)
    p.drawPath(path)


def _table(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 3))
    p.setBrush(Qt.GlobalColor.white)
    p.drawRect(QRectF(8, 10, 48, 44))
    p.drawLine(QPointF(8, 24), QPointF(56, 24))
    p.drawLine(QPointF(8, 39), QPointF(56, 39))
    p.drawLine(QPointF(28, 10), QPointF(28, 54))


def _arrow(p: QPainter, tip: float, tail: float) -> None:
    """Vertical arrow over the table of an Excel file."""
    side = 9 if tip > tail else -9
    p.setPen(_pen(GREEN, 6))
    p.drawLine(QPointF(44, tail), QPointF(44, tip))
    p.drawLine(QPointF(35, tip - side), QPointF(44, tip))
    p.drawLine(QPointF(53, tip - side), QPointF(44, tip))


def _import(p: QPainter) -> None:
    _table(p)
    _arrow(p, 50, 20)


def _export(p: QPainter) -> None:
    _table(p)
    _arrow(p, 16, 46)


def _page(p: QPainter, fold: bool = True) -> None:
    p.setPen(_pen(STEEL, 3))
    p.setBrush(Qt.GlobalColor.white)
    p.drawPolygon(_poly((14, 6), (40, 6), (52, 18), (52, 58), (14, 58)))
    if fold:
        p.drawLine(QPointF(40, 6), QPointF(40, 18))
        p.drawLine(QPointF(40, 18), QPointF(52, 18))


def _drawing(p: QPainter) -> None:
    """A sheet with its title block, a plate with holes and a dimension."""
    p.setPen(_pen(STEEL, 3))
    p.setBrush(Qt.GlobalColor.white)
    p.drawRect(QRectF(5, 12, 54, 40))
    p.drawLine(QPointF(48, 12), QPointF(48, 52))
    p.drawRect(QRectF(14, 19, 25, 17))
    p.setPen(_pen(ACCENT, 3))
    for x in (20, 33):
        p.drawEllipse(QPointF(x, 27.5), 2, 2)
    p.drawLine(QPointF(14, 44), QPointF(39, 44))
    for x in (14, 39):
        p.drawLine(QPointF(x, 41), QPointF(x, 47))


def _solid(p: QPainter) -> None:
    """A block in isometric view, with a hole."""
    p.setPen(_pen(STEEL, 3))
    p.setBrush(Qt.GlobalColor.white)
    p.drawPolygon([QPointF(32, 8), QPointF(56, 20), QPointF(32, 32), QPointF(8, 20)])
    p.drawPolygon([QPointF(8, 20), QPointF(32, 32), QPointF(32, 57), QPointF(8, 45)])
    p.drawPolygon([QPointF(32, 32), QPointF(56, 20), QPointF(56, 45), QPointF(32, 57)])
    p.setPen(_pen(ACCENT, 3))
    p.drawEllipse(QPointF(32, 20), 8, 4)


def _report(p: QPainter) -> None:
    _page(p)
    p.setPen(_pen(ACCENT, 3))
    for y in (28, 38, 48):
        p.drawLine(QPointF(22, y), QPointF(44, y))


def _new(p: QPainter) -> None:
    _page(p)
    p.setPen(_pen(GREEN, 5))
    p.drawLine(QPointF(33, 28), QPointF(33, 50))
    p.drawLine(QPointF(22, 39), QPointF(44, 39))


def _open(p: QPainter) -> None:
    p.setPen(_pen(QColor("#a66a00"), 3))
    p.setBrush(QColor("#f2c14e"))
    p.drawPolygon(_poly((6, 16), (24, 16), (30, 22), (56, 22), (56, 52), (6, 52)))


def _save(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 3))
    p.setBrush(QColor("#c9d6e8"))
    p.drawPolygon(_poly((8, 8), (46, 8), (56, 18), (56, 56), (8, 56)))
    p.setBrush(Qt.GlobalColor.white)
    p.drawRect(QRectF(18, 8, 22, 14))
    p.drawRect(QRectF(16, 34, 32, 22))


def _browser(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 3))
    p.setBrush(Qt.GlobalColor.white)
    p.drawEllipse(QPointF(32, 32), 24, 24)
    p.drawEllipse(QPointF(32, 32), 10, 24)
    p.drawLine(QPointF(8, 32), QPointF(56, 32))


def _pdf(p: QPainter) -> None:
    _page(p)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(RED)
    p.drawRect(QRectF(8, 30, 40, 18))


def _view(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 3))
    p.setBrush(QColor("#c9d6e8"))
    p.drawPolygon(_poly((32, 8), (54, 20), (32, 32), (10, 20)))
    p.drawPolygon(_poly((10, 20), (32, 32), (32, 56), (10, 44)))
    p.drawPolygon(_poly((54, 20), (32, 32), (32, 56), (54, 44)))


def _help(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 3))
    p.setBrush(QColor("#c9d6e8"))
    p.drawEllipse(QPointF(32, 32), 24, 24)
    p.setPen(_pen(STEEL, 6))
    path = QPainterPath(QPointF(24, 24))
    path.cubicTo(24, 12, 42, 12, 41, 24)
    path.cubicTo(40, 31, 32, 31, 32, 39)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    p.drawPoint(QPointF(32, 48))


def _info(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 3))
    p.setBrush(QColor("#c9d6e8"))
    p.drawEllipse(QPointF(32, 32), 24, 24)
    p.setPen(_pen(STEEL, 6))
    p.drawLine(QPointF(32, 28), QPointF(32, 46))
    p.drawPoint(QPointF(32, 19))


def _undo(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 6))
    p.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath(QPointF(16, 24))
    path.lineTo(36, 24)
    path.cubicTo(58, 24, 58, 52, 36, 52)
    path.lineTo(22, 52)
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(STEEL)
    p.drawPolygon(_poly((4, 24), (22, 9), (22, 39)))


def _redo(p: QPainter) -> None:
    p.translate(SIZE, 0)
    p.scale(-1, 1)
    _undo(p)


def _duplicate(p: QPainter) -> None:
    p.setPen(_pen(STEEL, 3))
    p.setBrush(QColor("#c9d6e8"))
    p.drawRect(QRectF(8, 8, 32, 38))
    p.setBrush(Qt.GlobalColor.white)
    p.drawRect(QRectF(24, 20, 32, 38))
    p.setPen(_pen(GREEN, 5))
    p.drawLine(QPointF(40, 30), QPointF(40, 48))
    p.drawLine(QPointF(31, 39), QPointF(49, 39))


def _free(p: QPainter) -> None:
    """The copy of a connection, taken apart in pieces."""
    p.setPen(_pen(STEEL, 3))
    p.setBrush(QColor("#c9d6e8"))
    p.drawRect(QRectF(6, 6, 14, 52))
    p.drawRect(QRectF(26, 14, 8, 34))
    p.drawRect(QRectF(40, 20, 20, 22))
    p.setPen(_pen(GREEN, 4))
    p.drawLine(QPointF(24, 56), QPointF(58, 56))
    p.drawLine(QPointF(51, 50), QPointF(58, 56))
    p.drawLine(QPointF(51, 62), QPointF(58, 56))


def _template(p: QPainter) -> None:
    """A page with a bookmark."""
    _page(p, fold=False)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(ACCENT)
    p.drawPolygon(_poly((24, 6), (42, 6), (42, 40), (33, 31), (24, 40)))


def _update(p: QPainter) -> None:
    """Arrow down onto a tray: a version to download."""
    p.setPen(_pen(GREEN, 7))
    p.drawLine(QPointF(32, 8), QPointF(32, 40))
    p.drawLine(QPointF(20, 28), QPointF(32, 40))
    p.drawLine(QPointF(44, 28), QPointF(32, 40))
    p.setPen(_pen(STEEL, 6))
    p.drawPolyline(_poly((10, 42), (10, 55), (54, 55), (54, 42)))


_PAINTERS: dict[str, Callable[[QPainter], None]] = {
    "column": _column, "plate": _plate, "anchor": _anchor, "concrete": _concrete,
    "weld": _weld, "stiffener": _stiffener, "lug": _lug, "brace": _brace, "rebar": _rebar,
    "load": _load, "combo": _combo, "mesh": _mesh, "play": _play,
    "stop": _stop, "results": _results, "check": _check, "table": _table, "report": _report,
    "help": _help, "info": _info, "new": _new, "open": _open, "save": _save,
    "browser": _browser, "sections": _sections, "materials": _materials, "pdf": _pdf, "view": _view,
    "undo": _undo, "redo": _redo, "duplicate": _duplicate, "free": _free, "template": _template,
    "import": _import, "export": _export, "drawing": _drawing, "solid": _solid,
    "update": _update,
}


def icon(name: str) -> QIcon:
    pixmap = QPixmap(SIZE, SIZE)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _PAINTERS[name](painter)
    painter.end()
    return QIcon(pixmap)


def app_icon() -> QIcon:
    pixmap = QPixmap(SIZE, SIZE)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _concrete(painter)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(STEEL)
    painter.drawRect(QRectF(26, 2, 12, 24))
    painter.setBrush(ACCENT)
    painter.drawRect(QRectF(14, 22, 36, 6))
    painter.end()
    return QIcon(pixmap)
