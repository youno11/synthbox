"""Usage: python3 tools-dev/make_boot_poster.py  (needs Playwright with Chromium, and Pillow)

Renders tools-dev/boot_poster.html (a 640x480 HUD screen: segmented electric-blue and lime
rings around the emblem from emblem.py) to card/synthbox/app/boot_poster.bmp, which the sampler shows while it
starts. Also writes boot_poster.json with where the loading bar goes, so the app can fill it.
Fonts come from tools-dev/fonts (Unbounded and JetBrains Mono, both SIL OFL 1.1)."""
import io
import json
import math
import random
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import emblem

OUT = os.path.join(os.path.dirname(HERE), "card", "synthbox", "app")


BLUE, LIME, PINK, NAVY, DEEP = "#2F45E8", "#D8F51E", "#FF3E7A", "#0B1030", "#060818"
CX, CY = 200, 236


def sector(r0, r1, a0, a1):
    """annulus piece from angle a0 to a1 (degrees, counter-clockwise from 3 o'clock)"""
    p = []
    for r, (s, e) in ((r1, (a0, a1)), (r0, (a1, a0))):
        n = max(2, int(abs(e - s) / 3))
        for k in range(n + 1):
            a = math.radians(s + (e - s) * k / n)
            p.append("%.1f,%.1f" % (CX + r * math.cos(a), CY - r * math.sin(a)))
    return '<polygon points="%s"' % " ".join(p)


def hud():
    """segmented rings in electric blue and lime around the emblem, glitch blocks, ticks, crosshairs"""
    rnd = random.Random(2126)
    out = []
    for a0, a1 in ((-60, 95), (110, 150), (175, 250), (262, 285)):          # big outer band
        out.append(sector(178, 232, a0, a1) + ' fill="%s"/>' % BLUE)
    for a0, a1 in ((128, 168), (190, 214), (96, 106)):                       # lime pieces on top of it
        out.append(sector(178, 210, a0, a1) + ' fill="%s"/>' % LIME)
    for a0, a1 in ((20, 80), (140, 200), (230, 330)):                         # middle band
        out.append(sector(140, 170, a0, a1) + ' fill="%s" opacity="0.85"/>' % BLUE)
    out.append(sector(172, 176, 0, 359.9) + ' fill="%s"/>' % NAVY)
    for k in range(48):                                                       # fine ticks
        a = math.radians(k * 7.5)
        r0, r1 = (240, 250) if k % 6 else (236, 256)
        out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2"/>'
                   % (CX + r0 * math.cos(a), CY - r0 * math.sin(a), CX + r1 * math.cos(a), CY - r1 * math.sin(a),
                      LIME if k % 12 == 0 else BLUE))
    for _ in range(26):                                                       # glitch blocks on the bands
        a = math.radians(rnd.uniform(0, 360))
        r = rnd.uniform(150, 235)
        w, h = rnd.choice([(14, 4), (22, 6), (8, 10), (30, 3), (6, 6)])
        x, y = CX + r * math.cos(a), CY - r * math.sin(a)
        col = rnd.choice([DEEP, DEEP, LIME, "#6F82FF"])
        out.append('<rect x="%.1f" y="%.1f" width="%d" height="%d" fill="%s"/>' % (x, y, w, h, col))
    out.append('<circle cx="%d" cy="%d" r="134" fill="%s"/>' % (CX, CY, NAVY))
    for x, y in ((40, 40), (360, 40), (40, 384), (600, 140)):                 # pink crosshairs
        out.append('<g stroke="%s" stroke-width="2"><line x1="%d" y1="%d" x2="%d" y2="%d"/><line x1="%d" y1="%d" x2="%d" y2="%d"/>'
                   '<line x1="%d" y1="%d" x2="%d" y2="%d"/></g>'
                   % (PINK, x - 18, y, x - 6, y, x + 6, y, x + 18, y, x, y - 5, x, y + 5))
    out.append('<g transform="translate(%d %d)">%s</g>' % (CX, CY, emblem.svg(0, 0, 100)))
    return "".join(out)


with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 640, "height": 480}, device_scale_factor=1)
    page.goto("file://" + os.path.join(HERE, "boot_poster.html"))
    page.evaluate("svg => { document.getElementById('art').innerHTML = svg }", hud())
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(300)
    bar = page.evaluate("""() => {
        const b = document.getElementById('bar').getBoundingClientRect();
        return {x: Math.round(b.x) + 2, y: Math.round(b.y) + 2, w: Math.round(b.width) - 4, h: Math.round(b.height) - 4};
    }""")
    png = page.locator("#poster").screenshot()
    browser.close()

img = Image.open(io.BytesIO(png)).convert("RGB")
assert img.size == (640, 480), img.size
img.save(os.path.join(OUT, "boot_poster.bmp"), "BMP")
with open(os.path.join(OUT, "boot_poster.json"), "w") as f:
    json.dump({"bar": bar}, f)
img.save(os.path.join(os.path.dirname(HERE), "docs", "images", "boot-poster.png"))
print("saved, loading bar at", bar)
