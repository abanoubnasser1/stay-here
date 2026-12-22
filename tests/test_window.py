"""Drives the real window against the simulated phone. Run: python tests/test_window.py [folder for pictures]"""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QPoint, QPointF, QSettings, Qt, QEvent
from PySide6.QtGui import QGuiApplication, QKeyEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from stay_here.app import Phone, Calibrate
from stay_here.demo import DemoEngine

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
app = QApplication([])
eng = DemoEngine()
ph = Phone(eng, QSettings(str(Path(tempfile.mkdtemp()) / "s.ini"), QSettings.Format.IniFormat))
ph.show()
ph._on_status("وصّل الآيفون بكابل USB\nأو خليه على نفس الـWi-Fi")
from PySide6.QtCore import QEvent, QObject
class RealInput(QObject):
    """The window really is on screen: drop the user's own mouse and keys. Test events go straight to the widget."""
    KINDS = {QEvent.Type.Wheel, QEvent.Type.MouseMove, QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
             QEvent.Type.MouseButtonDblClick, QEvent.Type.KeyPress, QEvent.Type.KeyRelease}
    def eventFilter(self, obj, ev): return ev.type() in self.KINDS
real_input = RealInput(); ph.windowHandle().installEventFilter(real_input)
QTest.qWait(200); ph.grab().save(str(out / "waiting.png"))
eng.start(); QTest.qWait(400)
s = ph.screen(); ppm = s.geometry().width() / s.physicalSize().width()
got = ph.body.height() / ppm
print(f"body on screen {ph.body.width()/ppm:.1f} x {got:.1f} mm (real 71.5 x 146.7)")
assert abs(got - 146.7) < 0.5 and abs(ph.body.width() / ppm - 71.5) < 0.5
assert ph.image is not None and abs(ph.image.width() - ph.scr.width()) <= 1

def at(u, v):
    return QPoint(round(ph.scr.x() + u * ph.scr.width()), round(ph.scr.y() + v * ph.scr.height()))
QTest.mousePress(ph, Qt.MouseButton.LeftButton, pos=at(.5, .75))
for i in range(6): QTest.mouseMove(ph, at(.5, .75 - i * .05)); QTest.qWait(15)
ph.grab().save(str(out / "drag.png"))
QTest.mouseRelease(ph, Qt.MouseButton.LeftButton, pos=at(.5, .5))
t = [e for e in eng.events if e[0] == "touch"]
assert t[0][1] == "down" and t[-1][1] == "up" and abs(t[0][3] - .75) < .01 and abs(t[-1][3] - .5) < .01, t
eng.events.clear()
QTest.mouseClick(ph, Qt.MouseButton.RightButton, pos=at(.5, .5)); assert eng.events == [("button", "home")], eng.events
eng.events.clear()
QTest.mouseClick(ph, Qt.MouseButton.LeftButton, pos=QPoint(int(ph.pw) - 3, int(ph.body.top() + 48 * ph.k))); assert eng.events == [("button", "lock")], eng.events
eng.events.clear()
QTest.mouseClick(ph, Qt.MouseButton.LeftButton, pos=QPoint(3, int(ph.body.top() + 41 * ph.k))); assert eng.events == [("button", "volume-up")]
eng.events.clear()
c = QPointF(at(.5, .5))
ph.wheelEvent(QWheelEvent(c, ph.mapToGlobal(c), QPoint(), QPoint(0, -120), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
QTest.qWait(250)
assert [e[1] for e in eng.events] == ["down", "move", "up"] and eng.events[1][3] < .5, eng.events

def key(kind, scan): return QKeyEvent(kind, 0, Qt.KeyboardModifier.NoModifier, scan, 0, 0)
P, R = QEvent.Type.KeyPress, QEvent.Type.KeyRelease
eng.events.clear()
ph.keyPressEvent(key(P, 0x2A)); ph.keyPressEvent(key(P, 0x1E)); ph.keyReleaseEvent(key(R, 0x1E)); ph.keyReleaseEvent(key(R, 0x2A))
assert [set(e[1]) for e in eng.events] == [{0xE1}, {0xE1, 4}, {0xE1}, set()], eng.events
# rotation: window turns, touches still land where the picture shows them
eng.timer.stop(); QTest.qWait(50)
ph.rotation = 90; ph.refit(); QTest.qWait(50); ph.grab().save(str(out / "landscape.png"))
assert ph.width() > ph.height()
for uv in ((.2, .3), (.9, .1)):
    w = ph._to_window().map(QPointF(ph.scr.x() + uv[0]*ph.scr.width(), ph.scr.y() + uv[1]*ph.scr.height()))
    g = ph._touch_point(w); assert abs(g[0]-uv[0]) < 1e-6 and abs(g[1]-uv[1]) < 1e-6
ph.rotation = 0; ph.set_zoom(1.5); eng.timer.start(); QTest.qWait(200); ph.grab().save(str(out / "zoom.png"))
ph._menu(); Calibrate(ph)
second = QGuiApplication.screens()[-1]
ph.set_zoom(1); ph.move(second.geometry().center()); QTest.qWait(300)
p2 = ph.screen().geometry().width() / ph.screen().physicalSize().width()
print("on", ph.screen().name(), f"{ph.body.height()/p2:.1f} mm")
assert abs(ph.body.height() / p2 - 146.7) < .5
print("window OK")
