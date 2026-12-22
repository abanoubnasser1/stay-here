"""HEVC decode, crop, squeeze repair and scaling, without a phone."""
import sys, time, threading, asyncio
from pathlib import Path
from fractions import Fraction
from types import SimpleNamespace as NS
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import av, numpy as np
from stay_here.engine import Engine, VideoSession, collapsed_size

W, H = 1184, 2544  # 1170x2532 padded to 16
def frame(i):
    a = np.zeros((H, W, 3), np.uint8); a[:2532, :1170] = (200, 40, 40); a[600+i*20:900+i*20, 300:800] = (40, 200, 40); return a
enc = av.CodecContext.create("libx265", "w")
enc.width, enc.height, enc.pix_fmt = W, H, "yuv420p"; enc.framerate = 60; enc.time_base = Fraction(1, 60)
enc.options = {"preset": "ultrafast", "tune": "zerolatency", "x265-params": "log-level=none:bframes=0"}
aus = [bytes(p) for i in range(40) for p in enc.encode(av.VideoFrame.from_ndarray(frame(i), "rgb24"))]
nals = [n for n in aus[0].replace(b"\0\0\0\1", b"\0\0\1").split(b"\0\0\1") if n]
ps = {(n[0] >> 1) & 63: n for n in nals}
eng = Engine(); eng.target = (233, 505)
loop = asyncio.new_event_loop(); threading.Thread(target=loop.run_forever, daemon=True).start()
s = VideoSession(NS(service=NS(address=("::1", 0))), eng); s._loop = loop; s._display_size = (1170, 2532)
t = s._new_transcoder(ps[32], ps[33], ps[34]); t0 = time.time()
for a in aus: t.feed(a)
while s._frames_emitted < 40 and time.time() - t0 < 20: time.sleep(.005)
dt = time.time() - t0; t.close()
print(f"{s._frames_emitted} frames, {dt/40*1000:.1f} ms each"); assert s._frames_emitted == 40
full = eng.full_frame(); assert (full.width(), full.height()) == (1170, 2532)
c = full.pixelColor(1165, 2525); assert c.red() > 170 and c.green() < 80, c.getRgb()
img, rot = eng.take_frame(); assert (img.width(), img.height()) == (233, 505)
c = img.pixelColor(230, 502); assert c.red() > 170 and c.green() < 80, c.getRgb()
sq = np.full((H, W, 3), 128, np.uint8); sq[:1280, :720] = (30, 30, 200)
vf = av.VideoFrame.from_ndarray(sq, "rgb24").reformat(format="yuvj420p")
got = collapsed_size(vf); print("squeezed", got); assert abs(got[0]-720) <= 16 and abs(got[1]-1280) <= 16
s._publish(vf); img, _ = eng.take_frame()
for x, y in ((3, 3), (228, 500)): assert img.pixelColor(x, y).blue() > 170 and img.pixelColor(x, y).red() < 60, (x, y, img.pixelColor(x, y).getRgb())
assert collapsed_size(av.VideoFrame.from_ndarray(np.zeros((H, W, 3), np.uint8), "rgb24").reformat(format="yuvj420p")) is None

# The picture must keep moving when the phone never answers a keyframe request.
class Silent:
    sent = 0
    def __init__(self): self.q = asyncio.Queue()
    async def recv(self, *_): return await self.q.get()
    async def sendto(self, *_): Silent.sent += 1
async def ignored_request():
    v = VideoSession(NS(service=NS(address=("::1", 0))), eng)
    v._loop = asyncio.get_running_loop(); v._display_size = (1170, 2532)
    tr = v._active_transport = Silent(); v._rtcp_dest = ("::1", 1); v._local_ssrc = v._remote_ssrc = 1
    tasks = [asyncio.create_task(v._udp_recv_and_pipe(tr)), asyncio.create_task(v._decoder_refresh_loop())]
    seq = 0
    for au in aus:
        nn = [n for n in au.replace(b"\0\0\0\1", b"\0\0\1").split(b"\0\0\1") if n]
        for i, n in enumerate(nn):
            last = i == len(nn) - 1
            tr.q.put_nowait(bytes([0x80, 100 | (last << 7)]) + seq.to_bytes(2, "big") + bytes(8) + n); seq += 1
        await asyncio.sleep(.03)
    await asyncio.sleep(.5)
    for x in tasks: x.cancel()
    v._transcoder.close(); return v._frames_emitted
n = asyncio.run(ignored_request()); print(f"unanswered requests: {Silent.sent}, pictures shown: {n}/40"); assert Silent.sent and n == 40
print("video OK")
