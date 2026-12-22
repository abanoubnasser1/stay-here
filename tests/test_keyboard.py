"""The phone's own keyboard comes back once typing on the PC stops. No iPhone needed: python tests/test_keyboard.py"""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from stay_here import engine as E

log = []
class FakeHid:
    def __init__(self, rsd): pass
    async def connect(self): log.append("connect")
    async def create_keyboard_service(self): log.append("attach"); return 7
    async def send_keyboard(self, sid, usages): assert sid == 7; log.append(set(usages))
    async def close(self): log.append("detach")
E.UniversalHIDServiceService = FakeHid
E.KEYBOARD_IDLE_SECONDS = 0.05

class Session(E.VideoSession):
    def __init__(self):
        self._rsd = None; self._keyboard = None; self._keyboard_id = 0; self._keys_down = False; self._last_key = 0.0
    async def _ensure_hid(self): pass

async def main():
    s = Session()
    await s.keys(frozenset()); assert log == [], log  # a stray release attaches nothing
    await s.keys(frozenset({4})); await asyncio.sleep(0.1); await s.idle()
    assert log == ["connect", "attach", {4}], log  # still held: stays attached
    await s.keys(frozenset()); await s.idle(); assert log[-1] == set(), log  # just released: not yet
    await asyncio.sleep(0.1); await s.idle(); await s.idle()
    assert log[-1] == "detach" and log.count("detach") == 1, log
    await s.keys(frozenset({5})); assert log[-3:] == ["connect", "attach", {5}], log  # typing again re-attaches
    await s.release_keyboard()
asyncio.run(main())
print("keyboard OK")
