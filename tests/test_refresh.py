"""On Wi-Fi, routine keyframe requests are skipped, but a request after a real loss still goes out."""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from stay_here.engine import VideoSession
class Rsd:
    service = type("S", (), {"address": ("::1", 1)})()
async def sent(wireless, reason):
    s = VideoSession(Rsd(), None, wireless); n = []
    async def pli(): n.append(1)
    s._send_rtcp_pli = pli; s._fire_decoder_refresh(5.0, reason=reason); await asyncio.sleep(0)
    assert s._last_refresh_t == 5.0
    return len(n)
async def main():
    for reason in ("active", "settled"):
        assert await sent(True, reason) == 0 and await sent(False, reason) == 1
    for reason in ("heartbeat", "re-arm"):
        assert await sent(True, reason) == await sent(False, reason) == 1
asyncio.run(main()); print("refresh OK")
