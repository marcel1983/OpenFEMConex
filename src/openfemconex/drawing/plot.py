# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 The OpenFEMConex contributors
"""The sheets of a drawing on a Qt painter: one PDF page per sheet, or an image."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ezdxf.addons.drawing import RenderContext, config
from ezdxf.addons.drawing.backend import Backend
from ezdxf.addons.drawing.frontend import UniversalFrontend
from ezdxf.addons.drawing.pipeline import RenderPipeline2d
from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QImage, QPageSize, QPainter, QPainterPath, QPdfWriter, QPen

__all__ = ["write_image", "write_pdf"]


class _Pipeline(RenderPipeline2d):
    def get_vp_ltype_scale(self) -> float:
        return 1.0  # dashes in millimetres of paper in every viewport


class _Painter(Backend):
    """Draws in black, with the line weights, on a painter whose unit is the millimetre."""

    def __init__(self, painter: QPainter) -> None:
        super().__init__()
        self.painter = painter

    def _pen(self, properties) -> None:
        pen = QPen(QColor("black"), max(properties.lineweight, 0.13))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        self.painter.setPen(pen)
        self.painter.setBrush(Qt.BrushStyle.NoBrush)

    def _fill(self) -> None:
        self.painter.setPen(Qt.PenStyle.NoPen)
        self.painter.setBrush(QColor("black"))

    def set_background(self, color) -> None:
        pass

    def clear(self) -> None:
        pass

    def draw_image(self, image_data, properties) -> None:
        pass

    def draw_point(self, pos, properties) -> None:
        self._pen(properties)
        self.painter.drawPoint(QPointF(pos.x, pos.y))

    def draw_line(self, start, end, properties) -> None:
        self._pen(properties)
        self.painter.drawLine(QPointF(start.x, start.y), QPointF(end.x, end.y))

    def draw_filled_polygon(self, points, properties) -> None:
        self._fill()
        self.painter.drawPolygon([QPointF(p.x, p.y) for p in points.vertices()])

    @staticmethod
    def _path(path, out: QPainterPath) -> QPainterPath:
        from ezdxf.path import Command

        for part in path.to_path().sub_paths() if hasattr(path, "to_path") else [path]:
            out.moveTo(part.start.x, part.start.y)
            for c in part.commands():
                if c.type == Command.LINE_TO:
                    out.lineTo(c.end.x, c.end.y)
                elif c.type == Command.CURVE3_TO:
                    out.quadTo(c.ctrl.x, c.ctrl.y, c.end.x, c.end.y)
                elif c.type == Command.CURVE4_TO:
                    out.cubicTo(c.ctrl1.x, c.ctrl1.y, c.ctrl2.x, c.ctrl2.y, c.end.x, c.end.y)
        return out

    def draw_path(self, path, properties) -> None:
        self._pen(properties)
        self.painter.drawPath(self._path(path, QPainterPath()))

    def draw_filled_paths(self, paths, properties) -> None:
        self._fill()
        out = QPainterPath()
        for path in paths:
            self._path(path, out)
        self.painter.drawPath(out)


def _paint(doc, name: str, painter: QPainter, dots: float) -> None:
    """Draw one sheet; ``dots``: points of the device in a millimetre."""
    height = doc.layout(name).dxf.paper_height
    painter.save()
    painter.scale(dots, -dots)
    painter.translate(0.0, -height)
    configuration = config.Configuration(
        background_policy=config.BackgroundPolicy.WHITE, color_policy=config.ColorPolicy.BLACK,
        lineweight_policy=config.LineweightPolicy.ABSOLUTE)
    frontend = UniversalFrontend(RenderContext(doc), _Pipeline(_Painter(painter)),
                                 config=configuration)
    frontend.draw_layout(doc.layout(name), finalize=False)
    painter.restore()


def _sheets(doc) -> list[str]:
    return [n for n in doc.layout_names_in_taborder() if n != "Model"]


def write_pdf(docs: list[Any], path: str | Path) -> None:
    """All the sheets of the drawings, at full size."""
    writer = QPdfWriter(str(path))
    writer.setResolution(600)
    painter = QPainter()
    for i, (doc, name) in enumerate((d, n) for d in docs for n in _sheets(d)):
        layout = doc.layout(name).dxf
        writer.setPageSize(QPageSize(QSizeF(layout.paper_width, layout.paper_height),
                                     QPageSize.Unit.Millimeter))
        writer.setPageMargins(QMarginsF(0, 0, 0, 0))
        if i:
            writer.newPage()
        elif not painter.begin(writer):
            raise OSError(f"cannot write {path}")
        _paint(doc, name, painter, 600 / 25.4)
    painter.end()


def write_image(doc, name: str, path: str | Path, dpi: float = 110.0) -> None:
    layout = doc.layout(name).dxf
    dots = dpi / 25.4
    image = QImage(round(layout.paper_width * dots), round(layout.paper_height * dots),
                   QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setClipRect(QRectF(image.rect()))
    _paint(doc, name, painter, dots)
    painter.end()
    image.save(str(path))
