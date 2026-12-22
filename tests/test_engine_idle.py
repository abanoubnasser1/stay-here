"""The real engine with no phone around: shows what to do, reacts to mode changes, stops quickly."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QCoreApplication, QTimer
from stay_here.engine import Engine
app = QCoreApplication([]); e = Engine(); seen = []
e.status.connect(lambda s: seen.append(s)); e.device.connect(lambda *a: seen.append(a[0]))
e.start(); QTimer.singleShot(5000, lambda: e.set_mode("wifi")); QTimer.singleShot(12000, app.quit); app.exec()
t = time.time(); e.shutdown(); print("stopped in %.1fs" % (time.time() - t), "alive:", e._thread.is_alive())
for s in dict.fromkeys(seen): print("-", repr(s))
assert not e._thread.is_alive() and seen
print("engine OK")
