"""Arabic typing in the order printed on Windows keyboards.

The iPhone gets key positions, not letters, and Apple's Arabic layout puts some letters elsewhere: the key that
types د on Windows types ة there. So while Windows is set to Arabic, look up which key types the same letter
on the iPhone. Apple's layout is from Unicode CLDR (ar-t-k0-osx).
"""

import ctypes
import sys

SHIFT = 0xE1
_KEYS = (
    (0x35, 0x2D, 0x2E),  # ` - =
    (0x14, 0x1A, 0x08, 0x15, 0x17, 0x1C, 0x18, 0x0C, 0x12, 0x13, 0x2F, 0x30, 0x31),  # Q ... ] \
    (0x04, 0x16, 0x07, 0x09, 0x0A, 0x0B, 0x0D, 0x0E, 0x0F, 0x33, 0x34),  # A ... '
    (0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36, 0x37, 0x38),  # Z ... /
)
_PLAIN = ("ـ-=", "ضصثقفغعهخحجة\\", "شسيبلاتنمك؛", "ظطذدزرو،./")
# "." marks a shifted key left alone; the real "." is an unshifted key
_SHIFTED = (
    ".ـ+",
    "\u064e\u064b\u0650\u064d\u064f\u064c\u0652\u0651][}{|",
    "«»ى..آ.٫٬:\"",
    "'.ئءأإؤ><؟",
)

# letter -> (key, needs Shift). Digits stay as they are: which digits appear is the iPhone's choice.
APPLE = {c: (k, True) for keys, row in zip(_KEYS, _SHIFTED) for k, c in zip(keys, row, strict=True) if c != "."}
APPLE |= {c: (k, False) for keys, row in zip(_KEYS, _PLAIN) for k, c in zip(keys, row, strict=True)}


def windows_is_arabic() -> bool:
    if sys.platform != "win32":
        return False
    get = ctypes.windll.user32.GetKeyboardLayout
    get.restype = ctypes.c_void_p
    return ((get(0) or 0) & 0x3FF) == 0x01  # LANG_ARABIC


def chords(text: str) -> list[tuple[int, bool]]:
    """The iPhone keys that type ``text``, or nothing if any part of it isn't on Apple's Arabic layout."""
    found = [APPLE.get(c) for c in text]
    return [] if None in found else found
