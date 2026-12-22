"""The "being shown" notification and its stop button, against a small stand-in for ntfy.
python tests/test_notify.py [--real]  (--real goes through ntfy.sh itself)"""
import json, os, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from stay_here import notify
from stay_here.app import NotifySetup, Phone
from stay_here.demo import DemoEngine
from stay_here.engine import Engine

sent, stops = [], []
class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        (sent if self.path == "/" else stops).append(body)
        self.send_response(200); self.end_headers(); self.wfile.write(b'{"time": 5}')
    def do_GET(self):
        assert "since=5" in self.path, self.path
        self.send_response(200); self.end_headers(); self.wfile.write(b'{"event":"open"}\n'); self.wfile.flush()
        for _ in range(200):
            if stops: self.wfile.write(b'{"event":"message","message":"%s"}\n' % stops.pop()); return
            time.sleep(0.05)
real = "--real" in sys.argv
if not real:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake); server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    notify.SERVER = f"http://127.0.0.1:{server.server_port}"

def until(ok, seconds=15):
    end = time.time() + seconds
    while not ok() and time.time() < end: QTest.qWait(50)
    assert ok()

app = QApplication([])
eng = DemoEngine()
ph = Phone(eng, QSettings(str(Path(tempfile.mkdtemp()) / "s.ini"), QSettings.Format.IniFormat))
ph.show(); eng.start(); until(lambda: ph.image is not None)
assert not ph.notify_on and ph.notifier._run is None and not sent  # off unless asked for
dlg = NotifySetup(ph); dlg._copy(); assert eng.events[-1] == ("paste", ph.channels()[0])
if len(sys.argv) > 1 and not real: dlg.show(); QTest.qWait(200); dlg.grab().save(sys.argv[1])
dlg._toggle(); assert ph.notify_on
QTest.qWait(4000 if real else 500)
if not real:
    msg = json.loads(sent[0]); assert len(sent) == 1 and msg["topic"] == ph.channels()[0]
    eng.sharing.emit(); QTest.qWait(200); assert len(sent) == 1  # a quick reconnect is not announced again
    url = msg["actions"][0]["url"]
else:
    url = f"{notify.SERVER}/{ph.channels()[1]}"
urllib.request.urlopen(urllib.request.Request(url, b"stop", method="POST"), timeout=10).close()  # the phone's button
until(lambda: ph.stopped); until(lambda: ph.image is None)
assert ph.message == "العرض متوقف" and ph.notifier._run is None
QTest.qWait(300); assert ph.image is None
ph.grab()
QTest.mouseClick(ph, Qt.MouseButton.LeftButton, pos=ph.help_rect.center().toPoint())  # "show it again"
until(lambda: ph.image is not None); assert not ph.stopped
ph.close()

# the real engine: once stopped it must not look for the phone by itself
e = Engine(); seen, tries = [], []
async def session(): tries.append(1); await e._restart.wait()
e._session = session; e.status.connect(seen.append); e.start(); until(lambda: tries)
e.pause(); until(lambda: "العرض متوقف" in seen); e.set_mode("wifi"); QTest.qWait(3500); assert len(tries) == 1, tries
e.resume(); until(lambda: len(tries) == 2); e.pause(); QTest.qWait(200); t = time.time(); e.shutdown()
assert time.time() - t < 2 and not e._thread.is_alive()
print("notify OK")
