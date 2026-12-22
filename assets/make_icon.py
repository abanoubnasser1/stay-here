"""Draws the program's icon: python assets/make_icon.py"""
from pathlib import Path

from PIL import Image, ImageDraw

S = 1024
im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
# A monitor, with a phone of its own size standing in front.
d.rounded_rectangle((30, 150, 850, 720), 60, fill="#07363d")
d.rounded_rectangle((70, 190, 810, 680), 30, fill="#ffb27a")
d.polygon([(380, 720), (500, 720), (530, 860), (350, 860)], fill="#8d999b")
d.rounded_rectangle((250, 850, 630, 895), 22, fill="#6d7a7d")
d.rounded_rectangle((560, 260, 970, 1000), 85, fill="#a9b4b6")
d.rounded_rectangle((576, 276, 954, 984), 72, fill="#071416")
d.rounded_rectangle((606, 306, 924, 954), 46, fill="#128491")
d.rounded_rectangle((686, 306, 844, 352), 23, fill="#071416")
for i, c in enumerate(("#ffd9a0", "#ff6b4a", "#ffffff", "#ff6b4a")):
    x, y = 652 + (i % 2) * 126, 430 + (i // 2) * 126
    d.rounded_rectangle((x, y, x + 98, y + 98), 26, fill=c)
here = Path(__file__).resolve().parent
im.resize((256, 256), Image.LANCZOS).save(here / "stay-here.png")
im.save(here / "stay-here.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
