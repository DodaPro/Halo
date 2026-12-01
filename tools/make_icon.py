# -*- coding: utf-8 -*-
"""
Halo — icon generator
=====================
Draws the decided Halo mark (six rounded segments in a circle, the
top one lit cyan, on a black rounded square) with Pillow and writes:

    assets/halo.ico          multi-size Windows icon (16..256)
    assets/halo-icon-256.png

Why generate it in code? The binary assets cannot travel through
every channel the source does (some git tooling is text-only), so
the release workflow regenerates the .ico from this script before
building — the design stays identical everywhere. The same drawing
exists at runtime in halo/ui/main_window.py (_drawn_icon) as the
fallback icon for source checkouts.

Run:  python tools/make_icon.py
"""

import math
import os

from PIL import Image, ImageDraw

SIZES = [(16, 16), (20, 20), (24, 24), (32, 32), (48, 48),
         (64, 64), (128, 128), (256, 256)]
MASTER = 1024

BG = (5, 8, 11, 255)
WHITE = (244, 247, 245, 255)
CYAN = (63, 227, 255, 255)


def draw_master():
    img = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    margin = MASTER * 0.03
    d.rounded_rectangle(
        [margin, margin, MASTER - margin, MASTER - margin],
        radius=MASTER * 0.22, fill=BG)
    center = MASTER / 2
    radius = MASTER * 0.32
    brush = MASTER * 0.125 / 2          # segment stroke half-width
    span = 34.0                          # arc degrees per segment
    for i in range(6):
        color = CYAN if i == 0 else WHITE
        start = 90.0 - span / 2 - i * 60.0     # segment 0 at the top
        steps = int(span / 0.4)
        for s in range(steps + 1):
            ang = math.radians(start + span * s / steps)
            x = center + radius * math.cos(ang)
            y = center - radius * math.sin(ang)
            d.ellipse([x - brush, y - brush, x + brush, y + brush],
                      fill=color)
    return img


def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    assets = os.path.join(root, "assets")
    os.makedirs(assets, exist_ok=True)
    master = draw_master()
    png_path = os.path.join(assets, "halo-icon-256.png")
    master.resize((256, 256), Image.LANCZOS).save(png_path)
    ico_path = os.path.join(assets, "halo.ico")
    master.save(ico_path, format="ICO", sizes=SIZES)
    print("wrote", ico_path)
    print("wrote", png_path)


if __name__ == "__main__":
    main()
