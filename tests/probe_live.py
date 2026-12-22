"""Counts what arrives at each stage of the live stream. Needs an iPhone; saves no pictures. python tests/probe_live.py [seconds]"""
import sys, time, collections, logging
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QCoreApplication, QTimer
from stay_here import engine as E
C = collections.Counter()
class H(logging.Handler):
    def emit(self, r):
        m = r.getMessage()
        C[f"log {r.levelname}: {m[:110]}"] += 1
root = logging.getLogger(); root.setLevel(logging.INFO); root.addHandler(H())
for n in ("vnc_server", "hevc_av"): logging.getLogger("pymobiledevice3.remote.core_device." + n).setLevel(logging.DEBUG)
def count(cls, name, key):
    f = getattr(cls, name)
    def w(self, *a, **k): C[key] += 1; return f(self, *a, **k)
    setattr(cls, name, w)
count(E.Decoder, "feed", "2 pictures fed to decoder"); count(E.Decoder, "_emit_frame", "3 pictures decoded")
count(E.Decoder, "_fire_decode_error", "decode errors"); count(E.Engine, "publish", "4 published")
dep = E.VncStreamServer._udp_recv_and_pipe.__globals__; real = dep["rtp_payload"]
def rp(d): C["1 packets"] += 1; return real(d)
dep["rtp_payload"] = rp
app = QCoreApplication([]); e = E.Engine(); e.target = (233, 505)
if len(sys.argv) > 2: e.mode, e.host = "wifi", sys.argv[2]
e.device.connect(lambda p, n, t: print("connected over", t))
def got(): C["5 reached window"] += 1; e.take_frame()
e.frame_ready.connect(got); e.status.connect(lambda s: s and print("status:", s.replace("\n", " ")))
e.start(); secs = int(sys.argv[1]) if len(sys.argv) > 1 else 20
t = QTimer(interval=4000); t.timeout.connect(lambda: print({k: v for k, v in sorted(C.items()) if not k.startswith("log")}, flush=True)); t.start()
QTimer.singleShot(secs * 1000, app.quit); app.exec(); e.shutdown()
for k, v in C.most_common():
    if k.startswith("log"): print(v, k)
