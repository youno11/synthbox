"""Usage: python3 tools-dev/make_art.py  (needs Pillow and the DejaVu Sans Mono font)

Draws the EmulationStation theme background and the boot splash images."""
import os
import shutil

import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emblem

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.join(REPO, "card", "synthbox")
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "card", "synthbox", "theme", "synthbox", "art", "mono.ttf")
BG = (11, 15, 12)
PANEL = (22, 26, 22)
EMPTY = (35, 38, 35)
LIME = (182, 255, 46)
MAGENTA = (255, 43, 214)
CYAN = (61, 217, 255)
GREEN = (61, 255, 122)
ORANGE = (255, 154, 31)
VIOLET = (169, 139, 255)
COLORS = [LIME, MAGENTA, CYAN, ORANGE, GREEN, VIOLET]


def font(size):
    return ImageFont.truetype(FONT, size)


def scanlines(img, alpha=40):
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(0, img.height, 4):
        d.rectangle([0, y, img.width, y + 1], fill=(0, 0, 0, alpha))
    return img


def clip_grid(d, x0, y0, w, h, cols, rows, gap, seed=7):
    cw = (w - gap * (cols - 1)) // cols
    ch = (h - gap * (rows - 1)) // rows
    n = seed
    for r in range(rows):
        for c in range(cols):
            n = (n * 1103515245 + 12345) & 0x7FFFFFFF
            x = x0 + c * (cw + gap)
            y = y0 + r * (ch + gap)
            fill = EMPTY if n % 5 < 2 else COLORS[(n >> 8) % len(COLORS)]
            d.rectangle([x, y, x + cw, y + ch], fill=fill)


def make_background(w, h, path):
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 34], fill=(38, 38, 38))
    d.polygon([(14, 10), (14, 26), (28, 18)], fill=LIME)
    d.text((40, 8), "120.00   4/4", font=font(18), fill=(217, 217, 217))
    d.ellipse([w - 28, 12, w - 16, 24], fill=MAGENTA)
    clip_grid(d, 20, 52, w - 40, 150, 8, 4, 6)
    d.rectangle([0, h - 30, w, h], fill=(38, 38, 38))
    d.text((14, h - 26), "SYNTHBOX  //  SESSION", font=font(16), fill=LIME)
    scanlines(img)
    img.save(path)


def make_splash(w, h, path, fmt=None):
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    s = w / 640.0
    d.rectangle([0, 0, w, int(34 * s)], fill=(38, 38, 38))
    d.text((int(16 * s), int(8 * s)), "SYNTHBOX//BOOT", font=font(int(18 * s)), fill=LIME)
    emblem.draw(img, w // 2, int(190 * s), 120 * s)
    title = "SYNTHBOX"
    f = font(int(40 * s))
    tw = d.textlength(title, font=f)
    d.text(((w - tw) / 2, int(330 * s)), title, font=f, fill=LIME)
    lines = ["> audio ok", "> sampler ready", "> loading_"]
    y = int(395 * s)
    for i, line in enumerate(lines):
        lf = font(int(16 * s))
        lw = d.textlength(line, font=lf)
        d.text(((w - lw) / 2, y), line, font=lf, fill=GREEN if i < 2 else LIME)
        y += int(22 * s)
    scanlines(img)
    if fmt:
        img.save(path, fmt)
    else:
        img.save(path)


os.makedirs(f"{ROOT}/theme/synthbox/art", exist_ok=True)
os.makedirs(f"{ROOT}/splash", exist_ok=True)
make_background(640, 480, f"{ROOT}/theme/synthbox/art/background.png")
make_splash(640, 480, f"{ROOT}/splash/splash_640x480.png")
make_splash(1024, 768, f"{ROOT}/splash/splash_1024x768.bmp", "BMP")
print("ok")
