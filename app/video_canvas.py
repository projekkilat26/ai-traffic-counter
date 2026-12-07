import math
from dataclasses import dataclass
from typing import List, Optional
from PySide6.QtCore import Qt, QRect, QPoint, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QPixmap, QImage, QFont, QPolygon
from PySide6.QtWidgets import QWidget

from app.categories import DIRECTION_VECTORS


@dataclass
class CountingZone:
    id: int
    name: str
    x1: float
    y1: float
    x2: float
    y2: float
    direction: str = "all"

    def contains_norm(self, nx: float, ny: float) -> bool:
        return self.x1 <= nx <= self.x2 and self.y1 <= ny <= self.y2


class VideoCanvas(QWidget):
    zone_added = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(600, 360)
        self.setMouseTracking(True)
        self._pixmap: Optional[QPixmap] = None
        self._video_rect = QRect()
        self.zones: List[CountingZone] = []
        self.drawing_enabled = False
        self._drag_start: Optional[QPoint] = None
        self._drag_current: Optional[QPoint] = None
        self._next_zone_id = 1
        self._default_direction = "all"
        self._pending_zone_name = ""
        self._bg_color = QColor(11, 13, 16)
        self._placeholder_color = QColor(156, 163, 175)

    def set_theme_colors(self, mode: str):
        if mode == "light":
            self._bg_color = QColor(229, 231, 235)
            self._placeholder_color = QColor(75, 85, 99)
        else:
            self._bg_color = QColor(11, 13, 16)
            self._placeholder_color = QColor(156, 163, 175)
        self.update()

    def set_drawing_enabled(self, enabled: bool, direction: str = "all", zone_name: str = ""):
        self.drawing_enabled = enabled
        self._default_direction = direction
        self._pending_zone_name = zone_name.strip()
        self.setCursor(Qt.CrossCursor if enabled else Qt.ArrowCursor)

    def set_frame(self, rgb_frame):
        h, w, ch = rgb_frame.shape
        bytes_per_line = ch * w
        qimg = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
        self._pixmap = QPixmap.fromImage(qimg.copy())
        self.update()

    def clear_frame(self):
        self._pixmap = None
        self.update()

    def _compute_video_rect(self) -> QRect:
        if not self._pixmap or self._pixmap.isNull():
            return QRect(0, 0, self.width(), self.height())
        scaled = self._pixmap.size().scaled(self.size(), Qt.KeepAspectRatio)
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        return QRect(x, y, scaled.width(), scaled.height())

    def _widget_to_norm(self, pt: QPoint):
        vr = self._video_rect
        if vr.width() <= 0 or vr.height() <= 0:
            return None
        cx = max(vr.left(), min(pt.x(), vr.right()))
        cy = max(vr.top(), min(pt.y(), vr.bottom()))
        nx = (cx - vr.left()) / vr.width()
        ny = (cy - vr.top()) / vr.height()
        return nx, ny

    def mousePressEvent(self, event):
        if self.drawing_enabled and event.button() == Qt.LeftButton and self._pixmap is not None:
            self._drag_start = event.pos()
            self._drag_current = event.pos()
            self.update()

    def mouseMoveEvent(self, event):
        if self.drawing_enabled and self._drag_start is not None:
            self._drag_current = event.pos()
            self.update()

    def mouseReleaseEvent(self, event):
        if self.drawing_enabled and event.button() == Qt.LeftButton and self._drag_start is not None:
            p1 = self._widget_to_norm(self._drag_start)
            p2 = self._widget_to_norm(event.pos())
            self._drag_start = None
            self._drag_current = None
            if p1 and p2:
                x1, x2 = min(p1[0], p2[0]), max(p1[0], p2[0])
                y1, y2 = min(p1[1], p2[1]), max(p1[1], p2[1])
                if (x2 - x1) > 0.02 and (y2 - y1) > 0.02:
                    zname = self._pending_zone_name or f"Zona {self._next_zone_id}"
                    zone = CountingZone(
                        id=self._next_zone_id,
                        name=zname,
                        x1=x1,
                        y1=y1,
                        x2=x2,
                        y2=y2,
                        direction=self._default_direction,
                    )
                    self._next_zone_id += 1
                    self.zones.append(zone)
                    self.zone_added.emit(zone)
            self.set_drawing_enabled(False)
            self.update()

    def _draw_direction_arrow(self, painter: QPainter, rect: QRect, direction: str):
        cx = rect.center().x()
        cy = rect.center().y()
        size = max(14, min(rect.width(), rect.height()) // 4)
        pen = QPen(QColor(250, 204, 21), 3)
        painter.setPen(pen)
        painter.setBrush(QColor(250, 204, 21))

        if direction == "all" or direction not in DIRECTION_VECTORS:
            painter.drawLine(cx - size, cy, cx + size, cy)
            painter.drawLine(cx, cy - size, cx, cy + size)
            return

        ux, uy = DIRECTION_VECTORS[direction]
        dx = ux * size
        dy = uy * size
        p_start = QPoint(int(cx - dx), int(cy - dy))
        p_end = QPoint(int(cx + dx), int(cy + dy))
        painter.drawLine(p_start, p_end)

        angle = math.atan2(dy, dx)
        head = 10
        spread = math.pi / 6.0
        p1 = QPoint(
            int(p_end.x() - head * math.cos(angle - spread)),
            int(p_end.y() - head * math.sin(angle - spread)),
        )
        p2 = QPoint(
            int(p_end.x() - head * math.cos(angle + spread)),
            int(p_end.y() - head * math.sin(angle + spread)),
        )
        painter.drawPolygon(QPolygon([p_end, p1, p2]))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), self._bg_color)

        if self._pixmap and not self._pixmap.isNull():
            self._video_rect = self._compute_video_rect()
            painter.drawPixmap(self._video_rect, self._pixmap)

            vr = self._video_rect
            for z in self.zones:
                rx = int(vr.left() + z.x1 * vr.width())
                ry = int(vr.top() + z.y1 * vr.height())
                rw = int((z.x2 - z.x1) * vr.width())
                rh = int((z.y2 - z.y1) * vr.height())
                zrect = QRect(rx, ry, rw, rh)

                painter.setPen(QPen(QColor(34, 197, 94), 2))
                painter.setBrush(QColor(34, 197, 94, 40))
                painter.drawRect(zrect)

                painter.setPen(QColor(255, 255, 255))
                painter.setFont(QFont("Segoe UI", 9, QFont.Bold))
                painter.drawText(rx + 6, ry + 18, f"{z.name} [{z.direction}]")
                self._draw_direction_arrow(painter, zrect, z.direction)

            if self._drag_start and self._drag_current:
                r = QRect(self._drag_start, self._drag_current).normalized()
                painter.setPen(QPen(QColor(56, 189, 248), 2, Qt.DashLine))
                painter.setBrush(QColor(56, 189, 248, 40))
                painter.drawRect(r)
        else:
            painter.setPen(self._placeholder_color)
            painter.setFont(QFont("Segoe UI", 12))
            painter.drawText(
                self.rect(),
                Qt.AlignCenter,
                "Belum ada video CCTV.\nKlik 'Upload Video CCTV' untuk memulai.",
            )
