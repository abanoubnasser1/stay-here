"""A simulated phone, to try the window without an iPhone: python -m stay_here --demo"""

import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter

from .engine import Engine

W, H = 1170, 2532


class DemoEngine(Engine):
    def __init__(self) -> None:
        super().__init__()
        self.events: list[tuple] = []
        self.finger: tuple[float, float] | None = None
        self.scroll = 0.0
        self.last_key = ""
        self.timer = QTimer(self, interval=33, timeout=self.tick)

    def start(self) -> None:
        self.device.emit("iPhone14,5", "Demo iPhone", "Demo")
        self.status.emit("")
        self.timer.start()
        self.sharing.emit()

    def shutdown(self) -> None:
        self.timer.stop()

    def pause(self) -> None:
        self.timer.stop()
        self.status.emit("العرض متوقف")

    def resume(self) -> None:
        self.start()

    def set_mode(self, mode: str) -> None:
        self.mode = mode

    def send(self, *event) -> None:
        self.events.append(event)
        if event[0] == "touch":
            _, phase, u, v = event
            if phase == "move" and self.finger:
                self.scroll += (v - self.finger[1]) * H
            self.finger = None if phase == "up" else (u, v)
        else:
            self.last_key = f"{event[0]} {event[1:] and event[1]}"

    def tick(self) -> None:
        img = QImage(W, H, QImage.Format.Format_RGB32)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, W, H)
        g.setColorAt(0, QColor("#3a7bd5"))
        g.setColorAt(1, QColor("#8e54e9"))
        p.fillRect(img.rect(), g)
        p.setPen(QColor("white"))
        f = QFont("Segoe UI")
        f.setPixelSize(52)
        p.setFont(f)
        p.drawText(QRectF(70, 40, 260, 80), Qt.AlignmentFlag.AlignCenter, time.strftime("%H:%M"))
        f.setPixelSize(38)
        p.setFont(f)
        colors = ("#ff5f57", "#febc2e", "#28c840", "#0a84ff", "#ff9f0a", "#bf5af2")
        for i in range(24):
            x, y = 90 + (i % 4) * 265, 240 + (i // 4) * 300 + self.scroll
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(colors[i % 6]))
            p.drawRoundedRect(QRectF(x, y, 180, 180), 42, 42)
            p.setPen(QColor("white"))
            p.drawText(QRectF(x - 30, y + 185, 240, 50), Qt.AlignmentFlag.AlignCenter, f"App {i + 1}")
        p.drawText(QRectF(0, H - 240, W, 60), Qt.AlignmentFlag.AlignCenter, self.last_key)
        if self.finger:
            p.setBrush(QColor(255, 255, 255, 150))
            p.drawEllipse(QPointF(self.finger[0] * W, self.finger[1] * H), 60, 60)
        p.end()
        w, h = self.target_for(W, H)
        small = img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.publish(small, 0, lambda: img)
