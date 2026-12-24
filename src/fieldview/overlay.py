"""Transparent always-on-top overlay renderer."""
from __future__ import annotations

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QBrush
from PySide6.QtWidgets import QApplication, QWidget

from .config import OverlaySettings
from .vision import TrackedPlayer


class Overlay(QWidget):
    def __init__(self, settings: OverlaySettings):
        super().__init__()
        self.settings = settings
        self.setWindowTitle("FIELDVIEW Overlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        screen = QApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())
        self.players: list[TrackedPlayer] = []
        self.frame_size = (1080, 1920, 3)
        self.fps = 0.0
        self.latency = "—"
        self.cpu = 0.0
        self.gpu = 0.0
        self.setVisible(False)

    def update_data(self, shape, players, fps, latency, cpu=0.0, gpu=0.0):
        self.frame_size = shape
        self.players = players
        self.fps = fps
        self.latency = latency
        self.cpu = cpu
        self.gpu = gpu
        self.update()

    def paintEvent(self, event):
        if not self.isVisible():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        sx = self.width() / max(1, self.frame_size[1])
        sy = self.height() / max(1, self.frame_size[0])

        color_map = {
            "FRIEND": QColor(self.settings.friend_color),
            "OPPONENT": QColor(self.settings.opponent_color),
            "UNCERTAIN": QColor(self.settings.uncertain_color),
            "UNKNOWN": QColor(self.settings.unknown_color),
        }

        # trails
        if self.settings.show_trails:
            for p in self.players:
                pts = list(p.history)
                if len(pts) < 2:
                    continue
                pen = QPen(color_map.get(p.team, color_map["UNKNOWN"]), 1.5)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(pen)
                for a, b in zip(pts, pts[1:]):
                    painter.drawLine(
                        QPointF(a[0] * sx, a[1] * sy),
                        QPointF(b[0] * sx, b[1] * sy),
                    )

        # boxes + labels
        if self.settings.show_boxes:
            for p in self.players:
                c = color_map.get(p.team, color_map["UNKNOWN"])
                rect = QRectF(p.x1 * sx, p.y1 * sy, p.width * sx, p.height * sy)
                painter.setPen(QPen(c, self.settings.box_thickness))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(rect, 4, 4)

                if self.settings.show_names or self.settings.show_confidence or self.settings.show_velocity:
                    parts = []
                    if self.settings.show_names and p.name:
                        parts.append(p.name)
                    elif p.track_id is not None:
                        parts.append(f"ID {p.track_id}")
                    parts.append(p.team)
                    if self.settings.show_confidence:
                        parts.append(f"{p.confidence:.0%}")
                    if self.settings.show_velocity and p.speed > 5:
                        parts.append(f"{p.direction} {p.speed:.0f}")
                    label = "  •  ".join(parts)
                    painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                    text_w = max(90, len(label) * 6.4)
                    bg = QRectF(rect.left(), max(2, rect.top() - 22), text_w, 18)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor(12, 14, 19, self.settings.label_opacity))
                    painter.drawRoundedRect(bg, 3, 3)
                    painter.setPen(c)
                    painter.drawText(QPointF(bg.left() + 5, bg.bottom() - 4), label)

        # radar
        if self.settings.show_radar:
            self._draw_radar(painter, sx, sy, color_map)

        # crosshair
        if self.settings.show_crosshair:
            cx, cy = self.width() / 2, self.height() / 2
            painter.setPen(QPen(QColor(self.settings.crosshair_color), 2))
            painter.drawLine(QPointF(cx - 12, cy), QPointF(cx + 12, cy))
            painter.drawLine(QPointF(cx, cy - 12), QPointF(cx, cy + 12))
            painter.drawEllipse(QPointF(cx, cy), 3, 3)

        # HUD
        painter.setPen(QColor(245, 245, 248, 210))
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        hud = (
            f"FIELDVIEW  •  {len(self.players)} TRACKED  •  {self.fps:.0f} FPS  •  {self.latency}"
            f"  •  CPU {self.cpu:.0f}%  •  GPU {self.gpu:.0f}%"
        )
        painter.drawText(16, 26, hud)
        painter.end()

    def _draw_radar(self, painter: QPainter, sx: float, sy: float, color_map: dict):
        radius = self.settings.radar_size // 2
        cx = self.width() + self.settings.radar_x if self.settings.radar_x < 0 else self.settings.radar_x
        cy = self.settings.radar_y
        painter.setPen(QPen(QColor(255, 255, 255, 90), 1))
        painter.setBrush(QColor(10, 12, 17, 190))
        painter.drawEllipse(QPointF(cx, cy), radius, radius)
        painter.drawLine(cx - radius, cy, cx + radius, cy)
        painter.drawLine(cx, cy - radius, cx, cy + radius)

        fw, fh = max(1, self.frame_size[1]), max(1, self.frame_size[0])
        for p in self.players:
            px = cx + ((p.center[0] / fw) - 0.5) * radius * 1.7
            py = cy + ((p.center[1] / fh) - 0.5) * radius * 1.7
            c = color_map.get(p.team, color_map["UNKNOWN"])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(c)
            painter.drawEllipse(QPointF(px, py), 4.5, 4.5)
            # direction tick
            if p.speed > 12 and len(p.history) >= 2:
                vx, vy = p.velocity
                mag = max(1.0, (vx * vx + vy * vy) ** 0.5)
                dx, dy = (vx / mag) * 9, (vy / mag) * 9
                painter.setPen(QPen(c, 1.5))
                painter.drawLine(QPointF(px, py), QPointF(px + dx, py + dy))

        painter.setPen(QColor(230, 230, 235))
        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        painter.drawText(cx - 36, cy + radius + 14, "SCREEN RADAR")
