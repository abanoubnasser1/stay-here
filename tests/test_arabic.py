"""Presses every key of the real Windows Arabic layout on the window and reads back what an iPhone would type."""
import ctypes as C, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QImage, QKeyEvent
from PySide6.QtWidgets import QApplication
from stay_here import arabic
from stay_here.app import SCAN, SHIFTS, Phone
from stay_here.demo import DemoEngine

u = C.WinDLL("user32"); u.LoadKeyboardLayoutW.restype = C.c_void_p
layout = C.c_void_p(u.LoadKeyboardLayoutW("00000401", 0x80))
def windows(scan, shift):
    st = (C.c_ubyte * 256)(); st[0x10] = 0x80 * shift; b = C.create_unicode_buffer(8)
    n = u.ToUnicodeEx(u.MapVirtualKeyExW(scan, 1, layout), scan, st, b, 8, 4, layout)
    return b.value[: max(n, 0)]
apple = {v: k for k, v in arabic.APPLE.items()}
def phone_types(reports):
    out, before = "", frozenset()
    for now in reports:
        for key in now - before - SHIFTS: out += apple.get((key, bool(now & SHIFTS)), "?")
        before = now
    assert not before, "a key is stuck down"
    return out

app = QApplication([])
eng = DemoEngine(); ph = Phone(eng, QSettings(str(Path(tempfile.mkdtemp()) / "s.ini"), QSettings.Format.IniFormat))
ph.image = QImage(10, 20, QImage.Format.Format_RGB32)
P, R = QEvent.Type.KeyPress, QEvent.Type.KeyRelease
def key(kind, scan, text=""): app.sendEvent(ph, QKeyEvent(kind, 0, Qt.KeyboardModifier.NoModifier, scan, 0, 0, text))
def reports(): return [x[1] for x in eng.events if x[0] == "keys"]
def press(scan, shift, text):
    eng.events.clear()
    if shift: key(P, 0x2A)
    key(P, scan, text); key(R, scan, text)
    if shift: key(R, 0x2A)
    assert not ph.held
    return reports()
in_arabic = [True]; arabic.windows_is_arabic = lambda: in_arabic[0]
checked, missing = 0, []
for shift in (0, 1):
    for scan, usage in SCAN.items():
        text = windows(scan, shift)
        if not 4 <= usage <= 0x38 or not text.strip() or ord(text[0]) < 32: continue
        if not arabic.chords(text):
            missing.append(text); assert press(scan, shift, text)[shift] >= {usage}; continue
        assert phone_types(press(scan, shift, text)) == text, (hex(scan), shift, text)
        checked += 1
assert windows(0x1B, 0) == "د" and windows(0x30, 0) == "لا"
assert set("1234567890") <= set(missing) and not any("\u0621" <= c <= "\u0652" for c in missing), missing
# two keys at once, released in the other order
eng.events.clear(); key(P, 0x1B, "د"); key(P, 0x32, "ة"); key(R, 0x1B); key(R, 0x32); assert phone_types(reports()) == "دة"
# Windows itself delivers the two letters of لا as two presses of one key
eng.events.clear(); key(P, 0x30, "ل"); key(P, 0x30, "ا"); key(R, 0x30); assert phone_types(reports()) == "لا" and not ph.held
eng.events.clear(); key(P, 0x2A); key(P, 0x22, "ل"); key(P, 0x22, "أ"); key(R, 0x22); key(R, 0x2A); assert phone_types(reports()) == "لأ"
# Ctrl shortcuts, English, and the switch in the menu all keep plain key positions
eng.events.clear(); key(P, 0x1D); key(P, 0x2E, "ؤ"); assert reports()[-1] == {0xE3, 0x06}; key(R, 0x2E); key(R, 0x1D)
in_arabic[0] = False; assert press(0x1B, 0, "]")[0] == {0x30}
in_arabic[0] = True; ph.toggle_arabic(); assert press(0x1B, 0, "د")[0] == {0x30}; ph._menu()
ph.toggle_arabic(); assert press(0x1B, 0, "د")[0] == {0x19}
print("arabic OK:", checked, "keys the same,", "left alone:", " ".join(missing))
