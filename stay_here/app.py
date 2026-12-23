"""The phone on your desk: a frameless, real-size iPhone window."""

import argparse
import ipaddress
import logging
import os
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSettings, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QFont,
    QGuiApplication,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import QApplication, QDialog, QInputDialog, QLabel, QLineEdit, QMenu, QPushButton, QSlider, QVBoxLayout, QWidget

from . import arabic, doctor, models
from .notify import Notifier, new_channel

# Settings, log and screenshots: next to the source, or in the user's own folder for the installed program.
if getattr(sys, "frozen", False):
    ROOT = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Stay Here Data"
    ROOT.mkdir(parents=True, exist_ok=True)
    SHOTS = Path.home() / "Pictures" / "Stay Here"
else:
    ROOT = Path(__file__).resolve().parent.parent
    SHOTS = ROOT / "screenshots"
MARGIN = 1.6  # mm around the body, room for the side buttons
CARD_MM = (85.60, 53.98)  # any bank card (ISO/IEC 7810 ID-1)

# Physical key position (PC scan code) -> USB keyboard usage. Using positions rather than letters lets the
# iPhone's own keyboard language decide what is typed, so Arabic works.
SCAN = {0x01: 0x29, 0x0C: 0x2D, 0x0D: 0x2E, 0x0E: 0x2A, 0x0F: 0x2B, 0x1A: 0x2F, 0x1B: 0x30, 0x1C: 0x28}
SCAN |= {0x02 + i: 0x1E + i for i in range(10)}
SCAN |= dict(zip(range(0x10, 0x1A), (0x14, 0x1A, 0x08, 0x15, 0x17, 0x1C, 0x18, 0x0C, 0x12, 0x13)))
SCAN |= dict(zip(range(0x1E, 0x27), (0x04, 0x16, 0x07, 0x09, 0x0A, 0x0B, 0x0D, 0x0E, 0x0F)))
SCAN |= dict(zip(range(0x2C, 0x33), (0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10)))
SCAN |= {0x27: 0x33, 0x28: 0x34, 0x29: 0x35, 0x2B: 0x31, 0x33: 0x36, 0x34: 0x37, 0x35: 0x38, 0x39: 0x2C, 0x3A: 0x39}
SCAN |= {0x2A: 0xE1, 0x36: 0xE5, 0x38: 0xE2, 0x138: 0xE6}
SCAN |= {0x1D: 0xE3, 0x11D: 0xE7}  # Ctrl acts as the iPhone's Command key: Ctrl+C, Ctrl+V...
SCAN |= {0x148: 0x52, 0x150: 0x51, 0x14B: 0x50, 0x14D: 0x4F, 0x147: 0x4A, 0x14F: 0x4D, 0x149: 0x4B, 0x151: 0x4E}
SCAN |= {0x153: 0x4C, 0x11C: 0x28}

SHIFTS = {0xE1, 0xE5}


class Phone(QWidget):
    def __init__(self, engine, settings: QSettings) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.engine, self.settings = engine, settings
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Stay Here")
        self.setWindowIcon(QIcon(self._icon()))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.model = models.lookup(settings.value("product", ""))[0]
        self.zoom = float(settings.value("zoom", 1.0))
        self.on_top = settings.value("on_top", "true") == "true"
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.on_top)
        engine.host = settings.value("host", "")
        self.product, self.known = "", True
        self.message, self.notice, self.info = "", "", ""
        self.image: QImage | None = None
        self.rotation = 0
        self.pressed = False
        self.held: dict[int, int] = {}  # PC key (scan code) -> key held down on the phone
        self.wheel_pos: QPointF | None = None
        self.wheel_timer = QTimer(self, singleShot=True, interval=140, timeout=self._wheel_end)
        self.notice_timer = QTimer(self, singleShot=True, interval=5000, timeout=lambda: self._set_notice(""))
        self._fitted_screen = None
        self._chrome: QPixmap | None = None
        self.help_rect = QRectF()
        self.stopped = False
        self.notifier = Notifier(self)
        self.notifier.stop_requested.connect(self.stop_sharing)
        self.notifier.failed.connect(lambda: self._set_notice("الإشعار ماوصلش للآيفون\nاتأكد من الإنترنت"))

        engine.frame_ready.connect(self._on_frame)
        engine.status.connect(self._on_status)
        engine.device.connect(self._on_device)
        engine.notice.connect(self._set_notice)
        engine.display.connect(self._on_display)
        engine.sharing.connect(self.announce)
        engine.host_found.connect(lambda h: settings.setValue("host", h))
        self.refit()
        if pos := settings.value("pos"):
            if any(s.availableGeometry().contains(pos) for s in QGuiApplication.screens()):
                self.move(pos)

    # ----- real-size geometry
    def px_per_mm(self) -> float:
        """Logical pixels per real millimetre on the monitor the window is on."""
        s = self.screen()
        calibrated = self.settings.value(f"ppmm/{s.name().strip('.\\\\/')}")
        if calibrated:
            return float(calibrated) / s.devicePixelRatio()
        mm = s.physicalSize()
        if mm.width() < 50:  # monitor does not report its size
            return 96 / 25.4
        return s.geometry().width() / mm.width()

    @property
    def landscape(self) -> bool:
        return self.rotation in (90, -90) or self._wide()

    def _wide(self) -> bool:
        return self.image is not None and self.image.width() > self.image.height()

    def refit(self) -> None:
        self._fitted_screen = self.screen()
        k = self.k = self.px_per_mm() * self.zoom
        m = self.model
        self.pw, self.ph = (m.body_w + 2 * MARGIN) * k, (m.body_h + 2 * MARGIN) * k
        self.body = QRectF(MARGIN * k, MARGIN * k, m.body_w * k, m.body_h * k)
        sw, sh = m.screen_w * k, m.screen_h * k
        self.scr = QRectF(self.pw / 2 - sw / 2, self.ph / 2 - sh / 2, sw, sh)
        size = QSize(round(self.pw), round(self.ph))
        self.resize(size.transposed() if self.landscape else size)
        dpr = self.devicePixelRatioF()
        self.engine.target = (max(1, round(sw * dpr)), max(1, round(sh * dpr)))
        self._chrome = None
        self.update()

    def _to_window(self) -> QTransform:
        """Portrait phone coordinates -> window coordinates."""
        t = QTransform()
        if self.landscape:
            t.translate(self.ph / 2, self.pw / 2)
            t.rotate(self.rotation or 90)
            t.translate(-self.pw / 2, -self.ph / 2)
        return t

    def _phone_point(self, pos: QPointF) -> QPointF:
        return self._to_window().inverted()[0].map(pos)

    def _touch_point(self, pos: QPointF) -> tuple[float, float]:
        """Window position -> 0..1 on the streamed picture."""
        if self._wide():  # the phone already sends an upright landscape picture
            r = self._to_window().mapRect(self.scr)
        else:
            r, pos = self.scr, self._phone_point(pos)
        u, v = (pos.x() - r.x()) / r.width(), (pos.y() - r.y()) / r.height()
        return min(1.0, max(0.0, u)), min(1.0, max(0.0, v))

    def _button_at(self, p: QPointF) -> str:
        """Side buttons, in portrait coordinates. The click area is wider than the drawn button."""
        y = (p.y() - self.body.top()) / self.k
        reach = max(MARGIN * self.k + 3, 9)
        if p.x() > self.pw - reach and 38 < y < 58:
            return "lock"
        if p.x() < reach:
            if 36 < y < 47:
                return "volume-up"
            if 48 < y < 60:
                return "volume-down"
        if self.model.cutout == "home":
            c = QPointF(self.pw / 2, (self.scr.bottom() + self.body.bottom()) / 2)
            if (p - c).manhattanLength() < 7 * self.k:
                return "home"
        return ""

    # ----- engine events
    def _on_frame(self) -> None:
        got = self.engine.take_frame()
        if got is None:
            return
        before = self.landscape
        self.image, self.rotation = got
        self.message = ""
        if self.landscape != before:
            self.refit()
        self.update()

    def _on_status(self, text: str) -> None:
        self.message = text
        if text:
            was = self.landscape
            self.image, self.rotation, self.pressed = None, 0, False
            if was:
                self.refit()
        self.update()

    def _on_device(self, product: str, name: str, transport: str) -> None:
        model, known = models.lookup(product)
        self.info = f"{name} ({model.name if known else product}) - {transport}"
        self.setWindowTitle(f"{name} - Stay Here")
        self.product, self.known = product, known
        if known:
            self.settings.setValue("product", product)
            self.model = model
            self.refit()

    def _on_display(self, w: int, h: int) -> None:
        """A model newer than our table: size it from what the phone says about its own screen."""
        if not self.known:
            self.model = models.from_pixels(self.product, w, h)
            self.refit()

    def _set_notice(self, text: str) -> None:
        self.notice = text
        if text:
            self.notice_timer.start()
        self.update()

    # ----- painting
    @staticmethod
    def _icon() -> QPixmap:
        pm = QPixmap(64, 64)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#8a8d93"), 3))
        p.setBrush(QColor("#111"))
        p.drawRoundedRect(QRectF(17, 3, 30, 58), 8, 8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#4c8dff"))
        p.drawRoundedRect(QRectF(21, 8, 22, 48), 4, 4)
        p.end()
        return pm

    def _draw_chrome(self) -> QPixmap:
        """The phone body, cached: it only changes with size or model."""
        dpr = self.devicePixelRatioF()
        pm = QPixmap(round(self.pw * dpr), round(self.ph * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        k, b = self.k, self.body
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#5d6066"))
        for x, y, h in ((b.left() - 0.6 * k, 25, 5), (b.left() - 0.6 * k, 37, 9), (b.left() - 0.6 * k, 49, 9)):
            p.drawRoundedRect(QRectF(x, b.top() + y * k, 1.2 * k, h * k), 0.4 * k, 0.4 * k)
        p.drawRoundedRect(QRectF(b.right() - 0.6 * k, b.top() + 40 * k, 1.2 * k, 16 * k), 0.4 * k, 0.4 * k)
        bezel = (self.model.body_w - self.model.screen_w) / 2
        radius = (self.model.corner + bezel if self.model.corner else 9.5) * k
        metal = QLinearGradient(b.topLeft(), b.topRight())
        for at, c in ((0, "#9a9da3"), (0.04, "#5a5d63"), (0.5, "#74777d"), (0.96, "#5a5d63"), (1, "#9a9da3")):
            metal.setColorAt(at, QColor(c))
        p.setBrush(metal)
        p.drawRoundedRect(b, radius, radius)
        edge = 1.0 * k
        p.setBrush(QColor("#050506"))
        p.drawRoundedRect(b.adjusted(edge, edge, -edge, -edge), radius - edge, radius - edge)
        if self.model.cutout == "home":
            c = QPointF(self.pw / 2, (self.scr.bottom() + b.bottom()) / 2)
            p.setPen(QPen(QColor("#3a3c40"), 0.5 * k))
            p.drawEllipse(c, 5.4 * k, 5.4 * k)
        p.end()
        return pm

    def _draw_cutout(self, p: QPainter) -> None:
        k, s, cx = self.k, self.scr, self.scr.center().x()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#050506"))
        if self.model.cutout == "island":
            p.drawRoundedRect(QRectF(cx - 10.4 * k, s.top() + 1.9 * k, 20.8 * k, 6.1 * k), 3.05 * k, 3.05 * k)
        elif self.model.cutout.startswith("notch"):
            w = (34.8 if self.model.cutout == "notch-wide" else 26.8) * k
            r = QRectF(cx - w / 2, s.top() - 4 * k, w, 9.4 * k)
            p.drawRoundedRect(r, 3.2 * k, 3.2 * k)

    def paintEvent(self, _event) -> None:
        if self._chrome is None:
            self._chrome = self._draw_chrome()
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        to_window = self._to_window()
        p.setTransform(to_window)
        p.drawPixmap(0, 0, self._chrome)
        radius = self.model.corner * self.k
        clip = QPainterPath()
        clip.addRoundedRect(self.scr, radius, radius)
        p.setClipPath(clip)
        if self.image is not None and not self.message:
            if self._wide():
                p.setTransform(QTransform())
                p.drawImage(to_window.mapRect(self.scr), self.image)
                p.setTransform(to_window)
            else:
                p.drawImage(self.scr, self.image)
        else:
            self._draw_message(p)
        self._draw_cutout(p)
        p.setClipping(False)
        p.setTransform(QTransform())
        if self.notice:
            self._draw_notice(p, to_window.mapRect(self.scr))
        p.end()

    def _draw_message(self, p: QPainter) -> None:
        g = QLinearGradient(self.scr.topLeft(), self.scr.bottomRight())
        g.setColorAt(0, QColor("#1c2b4a"))
        g.setColorAt(1, QColor("#0c1120"))
        p.fillRect(self.scr, g)
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        p.setPen(QColor("#f2f5fb"))
        p.setFont(self._font(self.scr.width() / 17))
        r = self.scr.adjusted(self.scr.width() * 0.06, 0, -self.scr.width() * 0.06, 0)
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap), self.message)
        b = self.help_rect = QRectF(0, 0, self.scr.width() * 0.72, self.scr.width() * 0.16)
        b.moveCenter(QPointF(self.scr.center().x(), self.scr.bottom() - self.scr.height() * 0.13))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 38))
        p.drawRoundedRect(b, b.height() / 2, b.height() / 2)
        p.setPen(QColor("white"))
        p.drawText(b, int(Qt.AlignmentFlag.AlignCenter), "رجّع العرض" if self.stopped else "مش بيوصل؟ افحص")

    def _draw_notice(self, p: QPainter, s: QRectF) -> None:
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        p.setFont(self._font(min(s.width(), s.height()) / 19))
        flags = int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap)
        room = s.adjusted(s.width() * 0.1, 0, -s.width() * 0.1, 0)
        t = p.boundingRect(room, flags, self.notice)
        t.moveBottom(s.bottom() - 12 * self.k)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(15, 18, 26, 225))
        p.drawRoundedRect(t.adjusted(-10, -7, 10, 7), 9, 9)
        p.setPen(QColor("white"))
        p.drawText(t, flags, self.notice)

    @staticmethod
    def _font(px: float) -> QFont:
        f = QFont("Segoe UI")
        f.setPixelSize(max(11, round(px)))
        return f

    # ----- mouse = finger
    def mousePressEvent(self, e) -> None:
        pt = self._phone_point(e.position())
        on_screen = self.scr.contains(pt)
        if e.button() == Qt.MouseButton.LeftButton:
            if on_screen and self.image is not None:
                self._wheel_end()
                self.pressed = True
                self.engine.send("touch", "down", *self._touch_point(e.position()))
            elif self.image is None and self.help_rect.contains(pt):
                self.resume_sharing() if self.stopped else self.troubleshoot()
            elif name := self._button_at(pt):
                self.engine.send("button", name)
            else:
                self.windowHandle().startSystemMove()
        elif e.button() == Qt.MouseButton.RightButton:
            if on_screen and self.image is not None:
                self.engine.send("button", "home")
            else:
                self._menu().exec(e.globalPosition().toPoint())
        elif e.button() == Qt.MouseButton.MiddleButton:
            self.engine.send("button", "lock")

    def mouseMoveEvent(self, e) -> None:
        if self.pressed:
            self.engine.send("touch", "move", *self._touch_point(e.position()))

    def mouseReleaseEvent(self, e) -> None:
        if self.pressed and e.button() == Qt.MouseButton.LeftButton:
            self.pressed = False
            self.engine.send("touch", "up", *self._touch_point(e.position()))

    def wheelEvent(self, e) -> None:
        dy = e.angleDelta().y()
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.set_zoom(self.zoom * (1.05 if dy > 0 else 1 / 1.05))
            return
        if self.image is None or self.pressed:
            return
        # A wheel turn becomes a short finger drag, lifted once the wheel stops.
        if self.wheel_pos is None:
            if not self.scr.contains(self._phone_point(e.position())):
                return
            self.wheel_pos = e.position()
            self.engine.send("touch", "down", *self._touch_point(self.wheel_pos))
        area = self._to_window().mapRect(self.scr)
        nxt = self.wheel_pos + QPointF(0, dy / 120 * area.height() * 0.08)
        if not area.adjusted(0, area.height() * 0.1, 0, -area.height() * 0.1).contains(nxt):
            self._wheel_end()  # ran out of screen: lift, the next notch starts over at the cursor
            return
        self.wheel_pos = nxt
        self.engine.send("touch", "move", *self._touch_point(nxt))
        self.wheel_timer.start()

    def _wheel_end(self) -> None:
        self.wheel_timer.stop()
        if self.wheel_pos is not None:
            self.engine.send("touch", "up", *self._touch_point(self.wheel_pos))
            self.wheel_pos = None

    # ----- keyboard
    def keyPressEvent(self, e) -> None:
        scan = e.nativeScanCode()
        usage = SCAN.get(scan)
        if usage is None or e.isAutoRepeat() or self.image is None:
            return
        held = set(self.held.values())
        command = held & {0xE2, 0xE3, 0xE6, 0xE7}
        if usage == 0x19 and held & {0xE3, 0xE7}:  # Ctrl+V: hand over the PC clipboard first
            if text := QGuiApplication.clipboard().text():
                self.engine.send("paste", text)
        if not command and self.windows_arabic and arabic.windows_is_arabic():
            shift = bool(held & SHIFTS)
            keys = arabic.chords(e.text())
            if len(keys) == 1 and keys[0][1] == shift:
                usage = keys[0][0]
            elif keys:  # another Shift state, or two letters on one key (لا): press them here and now
                for key, shifted in keys:
                    down = (held - SHIFTS) | ({arabic.SHIFT} if shifted else set())
                    self.engine.send("keys", frozenset(down | {key}))
                    self.engine.send("keys", frozenset(down))
                self.engine.send("keys", frozenset(held))
                return
        self.held[scan] = usage
        self._send_keys()

    def keyReleaseEvent(self, e) -> None:
        if not e.isAutoRepeat() and self.held.pop(e.nativeScanCode(), None) is not None:
            self._send_keys()

    def _send_keys(self) -> None:
        self.engine.send("keys", frozenset(self.held.values()))

    @property
    def windows_arabic(self) -> bool:
        return self.settings.value("windows_arabic", "true") == "true"

    def toggle_arabic(self) -> None:
        self.settings.setValue("windows_arabic", "false" if self.windows_arabic else "true")

    def focusNextPrevChild(self, _next) -> bool:
        return False  # Tab belongs to the phone

    def focusOutEvent(self, e) -> None:
        if self.held:  # never leave a key stuck down on the phone
            self.held.clear()
            self.engine.send("keys", frozenset())
        super().focusOutEvent(e)

    # ----- menu
    def _menu(self) -> QMenu:
        m = QMenu(self)
        m.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        if self.info:
            m.addAction(self.info).setEnabled(False)
            m.addSeparator()
        for text, name in (("الشاشة الرئيسية", "home"), ("قفل / فتح الشاشة", "lock"), ("Siri", "siri")):
            m.addAction(text, lambda n=name: self.engine.send("button", n))
        m.addAction("حفظ لقطة شاشة", self.save_shot)
        m.addSeparator()
        size = m.addMenu("الحجم")
        for text, z in (("الحجم الحقيقي", 1.0), ("125%", 1.25), ("150%", 1.5), ("175%", 1.75)):
            a = size.addAction(text, lambda z=z: self.set_zoom(z))
            a.setCheckable(True)
            a.setChecked(abs(self.zoom - z) < 0.01)
        size.addSeparator()
        size.addAction("ضبط المقاس بكارت بنك…", self.calibrate)
        conn = m.addMenu("الاتصال")
        group = QActionGroup(conn)
        for text, mode in (("تلقائي", "auto"), ("USB", "usb"), ("Wi-Fi", "wifi")):
            a: QAction = conn.addAction(text, lambda x=mode: self.engine.set_mode(x))
            a.setCheckable(True)
            a.setChecked(self.engine.mode == mode)
            group.addAction(a)
        conn.addSeparator()
        conn.addAction(f"عنوان الآيفون: {self.engine.host or 'تلقائي'}…", self.ask_host)
        setup = conn.addAction("تجهيز الـWi-Fi (والكابل متوصل)", lambda: self.engine.send("setup-wifi"))
        setup.setEnabled(self.image is not None)
        if self.stopped:
            m.addAction("رجّع العرض", self.resume_sharing)
        else:
            m.addAction("إيقاف العرض", self.stop_sharing)
        a = m.addAction("حروف عربي بترتيب ويندوز", self.toggle_arabic)
        a.setCheckable(True)
        a.setChecked(self.windows_arabic)
        m.addAction("إشعار على الآيفون بزرار إيقاف…", lambda: NotifySetup(self).exec())
        m.addAction("فحص وحل مشاكل الاتصال…", self.troubleshoot)
        top = m.addAction("فوق كل النوافذ", self.toggle_top)
        top.setCheckable(True)
        top.setChecked(self.on_top)
        m.addSeparator()
        m.addAction("تصغير", self.showMinimized)
        m.addAction("خروج", self.close)
        return m

    # ----- stopping, here or from the phone
    @property
    def notify_on(self) -> bool:
        return self.settings.value("notify", "false") == "true"

    def channels(self) -> tuple[str, str]:
        for key in ("notify_channel", "notify_stop_channel"):
            if not self.settings.value(key):
                self.settings.setValue(key, new_channel())
        return self.settings.value("notify_channel"), self.settings.value("notify_stop_channel")

    def announce(self) -> None:
        if self.notify_on:
            self.notifier.start(*self.channels())

    def stop_sharing(self) -> None:
        self.stopped = True
        self.notifier.stop()
        self.engine.pause()
        self.update()

    def resume_sharing(self) -> None:
        self.stopped = False
        self.engine.resume()
        self.update()

    def troubleshoot(self) -> None:
        CheckUp(self, self.engine.host).exec()

    def ask_host(self) -> None:
        text, ok = QInputDialog.getText(
            self,
            "عنوان الآيفون",
            "اكتب IP الآيفون (Settings > Wi-Fi، علامة i)، أو سيبها فاضية للبحث التلقائي:",
            text=self.engine.host,
        )
        text = text.strip()
        if not ok:
            return
        if text:
            try:
                ipaddress.ip_address(text)
            except ValueError:
                self._set_notice("العنوان مش صحيح")
                return
        self.settings.setValue("host", text)
        self.engine.set_host(text)

    def set_zoom(self, z: float) -> None:
        self.zoom = min(3.0, max(0.5, z))
        self.settings.setValue("zoom", self.zoom)
        self.refit()

    def toggle_top(self) -> None:
        self.on_top = not self.on_top
        self.settings.setValue("on_top", "true" if self.on_top else "false")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.on_top)
        self.show()

    def save_shot(self) -> None:
        if self.engine.full_frame is None or self.image is None:
            self._set_notice("مفيش شاشة معروضة")
            return
        img = self.engine.full_frame()
        folder = SHOTS
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / time.strftime("iphone-%Y%m%d-%H%M%S.png")
        self._set_notice(f"اتحفظت في {folder.name}\n{path.name}" if img.save(str(path)) else "الحفظ فشل")

    def calibrate(self) -> None:
        dlg = Calibrate(self)
        if dlg.exec():
            s = self.screen()
            self.settings.setValue(f"ppmm/{s.name().strip('.\\\\/')}", dlg.ppmm * s.devicePixelRatio())
            self.zoom = 1.0
            self.settings.setValue("zoom", 1.0)
            self.refit()

    # ----- window
    def showEvent(self, e) -> None:
        super().showEvent(e)
        self.refit()

    def moveEvent(self, e) -> None:
        super().moveEvent(e)
        if self.screen() is not self._fitted_screen:  # another monitor, another pixel size
            self.refit()

    def closeEvent(self, e) -> None:
        self.settings.setValue("pos", self.pos())
        self.hide()
        self.notifier.stop()
        self.engine.shutdown()
        e.accept()
        QApplication.quit()


class Calibrate(QDialog):
    """Match an on-screen rectangle to a real bank card, for monitors that report a wrong size."""

    def __init__(self, phone: Phone) -> None:
        super().__init__(phone)
        self.setWindowTitle("ضبط المقاس")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.ppmm = phone.px_per_mm()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("حط كارت بنك على الشاشة، وحرّك المؤشر لحد ما المستطيل يبقى قد الكارت بالظبط."))
        self.card = QWidget()
        self.card.setStyleSheet("background:#2f6fed;border-radius:10px;")
        self.card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        lay.addWidget(self.card, alignment=Qt.AlignmentFlag.AlignCenter)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        slider.setRange(200, 1200)
        slider.valueChanged.connect(self._set)
        lay.addWidget(slider)
        save = QPushButton("حفظ")
        save.clicked.connect(self.accept)
        lay.addWidget(save)
        slider.setValue(round(self.ppmm * 100))
        self._set(slider.value())

    def _set(self, value: int) -> None:
        self.ppmm = value / 100
        self.card.setFixedSize(round(CARD_MM[0] * self.ppmm), round(CARD_MM[1] * self.ppmm))


class NotifySetup(QDialog):
    """Turns on the notification that the ntfy app shows on the iPhone."""

    def __init__(self, phone: Phone) -> None:
        super().__init__(phone)
        self.phone = phone
        self.setWindowTitle("إشعار على الآيفون - Stay Here")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        text = QLabel(wordWrap=True, textFormat=Qt.TextFormat.RichText)
        text.setText(
            '<p dir="rtl">كل ما شاشة الآيفون تتعرض هنا، يوصلك إشعار عليه فيه زرار <b>إيقاف العرض</b>.</p>'
            '<p dir="rtl"><b>1.</b> نزّل تطبيق <b>ntfy</b> المجاني على الآيفون من الـApp Store، ووافق على الإشعارات.</p>'
            '<p dir="rtl"><b>2.</b> افتحه ودوس +، والصق اسم القناة ده، ودوس Subscribe:</p>'
        )
        lay.addWidget(text)
        name = QLineEdit(phone.channels()[0], readOnly=True)
        name.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        lay.addWidget(name)
        self.copy = QPushButton("انسخ الاسم على الآيفون")
        self.copy.setEnabled(phone.image is not None)
        self.copy.clicked.connect(self._copy)
        lay.addWidget(self.copy)
        note = QLabel(
            "عشان تشوف الزرار، دوس على الإشعار دوسة طويلة. الإشعار بيعدّي على سيرفر ntfy.sh، ومفيش فيه أي حاجة من شاشتك."
            " ما تديش اسم القناة لحد.",
            wordWrap=True,
        )
        lay.addWidget(note)
        self.toggle = QPushButton("اقفل الإشعار" if phone.notify_on else "شغّل الإشعار")
        self.toggle.clicked.connect(self._toggle)
        lay.addWidget(self.toggle)

    def _copy(self) -> None:
        self.phone.engine.send("paste", self.phone.channels()[0])
        self.copy.setText("اتنسخ. الصقه في ntfy على الآيفون")

    def _toggle(self) -> None:
        on = not self.phone.notify_on
        self.phone.settings.setValue("notify", "true" if on else "false")
        if not on:
            self.phone.notifier.stop()
        elif self.phone.image is not None:
            self.phone.announce()  # doubles as a test: the notification arrives now
        self.accept()


class CheckUp(QDialog):
    """Runs the connection check-up and shows each finding with its fix."""

    ICON = {doctor.OK: ("✓", "#1d9a4b"), doctor.BAD: ("✕", "#d13438"), doctor.INFO: ("!", "#b86e00")}

    class Worker(QThread):
        done = Signal(list)

        def __init__(self, parent, host: str) -> None:
            super().__init__(parent)
            self.host = host

        def run(self) -> None:
            try:
                self.done.emit(doctor.examine(self.host))
            except Exception:
                logging.getLogger("stay_here").exception("check-up failed")
                self.done.emit([doctor.Check(doctor.BAD, "الفحص نفسه فشل", "اقفل الأداة وافتحها، وجرّب تاني.")])

    def __init__(self, parent: QWidget | None, host: str) -> None:
        super().__init__(parent)
        self.host = host
        self.checks: list[doctor.Check] = []
        self.worker: CheckUp.Worker | None = None
        self.setWindowTitle("فحص الاتصال - Stay Here")
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        self.text = QLabel(wordWrap=True, textFormat=Qt.TextFormat.RichText)
        self.text.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
        lay.addWidget(self.text)
        self.again = QPushButton("افحص تاني")
        self.again.clicked.connect(self.start)
        lay.addWidget(self.again)
        self.start()

    def start(self) -> None:
        self.again.setEnabled(False)
        self.text.setText("بفحص الكابل والـWi-Fi… ثواني")
        self.worker = CheckUp.Worker(self, self.host)
        self.worker.done.connect(self.show_checks)
        self.worker.start()

    def show_checks(self, checks: list) -> None:
        self.checks = checks
        rows = []
        for c in checks:
            mark, colour = self.ICON[c.state]
            fix = f"<br>{c.fix}" if c.fix else ""
            rows.append(f'<p dir="rtl"><b><span style="color:{colour}">{mark}</span> {c.title}</b>{fix}</p>')
        self.text.setText("".join(rows))
        self.again.setEnabled(True)
        self.adjustSize()

    def done(self, result: int) -> None:
        if self.worker:
            self.worker.wait()  # a running thread must not outlive its dialog
        super().done(result)


def main() -> int:
    ap = argparse.ArgumentParser(prog="stay_here")
    ap.add_argument("--demo", action="store_true", help="run with a simulated phone")
    args = ap.parse_args()
    handler = RotatingFileHandler(ROOT / "stay_here.log", maxBytes=1_000_000, backupCount=1, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler], format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    if args.demo:
        from .demo import DemoEngine as Engine
    else:
        from .engine import Engine
    engine = Engine()
    phone = Phone(engine, QSettings(str(ROOT / "settings.ini"), QSettings.Format.IniFormat))
    phone.show()
    engine.start()
    return app.exec()
