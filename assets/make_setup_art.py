"""Draws the installer's pictures in the program's colours: python assets/make_setup_art.py [ReadexPro.ttf]"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

here = Path(__file__).resolve().parent
out = here / "setup"
out.mkdir(exist_ok=True)
icon = Image.open(here / "stay-here.png").convert("RGBA")
K = 4  # drawn large, then scaled down

# The tall picture on the welcome and finish pages: the icon on a desk, under the name.
im = Image.new("RGB", (164 * K, 314 * K), "#0b5d66")
d = ImageDraw.Draw(im)
if len(sys.argv) > 1:
    f = ImageFont.truetype(sys.argv[1], 33 * K)
    f.set_variation_by_name("Bold")
    d.text((16 * K, 20 * K), "Stay\nHere", font=f, fill="white", spacing=2 * K)
d.rectangle((0, 246 * K, 164 * K, 314 * K), fill="#07363d")
d.rectangle((0, 246 * K, 164 * K, 248 * K), fill="#1b7d87")
big = icon.resize((132 * K, 132 * K), Image.LANCZOS)
im.paste(big, (16 * K, 126 * K), big)
for scale in (1, 1.25, 1.5, 2):
    im.resize((round(164 * scale), round(314 * scale)), Image.LANCZOS).save(out / f"side-{round(scale * 100)}.bmp")

small = Image.new("RGB", (220, 220), "#07363d")
s = icon.resize((196, 196), Image.LANCZOS)
small.paste(s, (12, 12), s)
for px in (55, 69, 83, 110):
    small.resize((px, px), Image.LANCZOS).save(out / f"small-{px}.bmp")
