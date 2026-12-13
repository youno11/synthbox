"""Usage: python3 tools-dev/make_boot_poster.py  (needs Playwright with Chromium, and Pillow)

Renders tools-dev/boot_poster.html (a dark 640x480 screen in a neo-futurist and functional style:
sweeping lines and orbits around the emblem from emblem.py, "ЯДРО", and an empty terminal
panel where the app prints its boot log) to card/synthbox/app/boot_poster.bmp, which the sampler shows while it
starts. Also writes boot_poster.json with where the terminal text goes, so the app can print into it.
Fonts come from tools-dev/fonts (Unbounded and JetBrains Mono, both SIL OFL 1.1)."""
import io
import json
import math
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import emblem

OUT = os.path.join(os.path.dirname(HERE), "card", "synthbox", "app")


LIME, INK, GREY, LINE, BAND, BG = "#C6FF00", "#E9ECF0", "#8A90A0", "#2A2E38", "#12141B", "#05060A"
CX, CY = 178, 206


def neo():
    """neo-futurist sweeps and orbits around the emblem, with functional marks in the Marathon spirit"""
    out = []
    # one wide dark band sweeping across the screen behind everything
    out.append('<path d="M -40 470 C 120 330, 300 120, 700 40 L 700 120 C 340 190, 170 380, 40 520 Z" fill="%s"/>' % BAND)
    # long thin sweeps, like airflow lines over a fast shape
    sweeps = [("M -20 420 C 140 300, 330 110, 680 70", LINE, 1),
              ("M -20 446 C 150 330, 350 140, 680 96", LINE, 1),
              ("M -20 470 C 170 360, 380 170, 680 128", "#3A3F4C", 1),
              ("M 330 520 C 420 360, 520 300, 680 280", LINE, 1),
              ("M -20 398 C 120 280, 300 92, 520 40", LIME, 1.6)]
    for d, col, w in sweeps:
        out.append('<path d="%s" fill="none" stroke="%s" stroke-width="%s"/>' % (d, col, w))
    # tilted orbits around the emblem
    for rx, ry, rot, col, w, dash in ((150, 52, -24, "#3A3F4C", 1, ""), (172, 60, -24, LINE, 1, "2 6"),
                                      (138, 138, 0, LINE, 1, "")):
        out.append('<ellipse cx="%d" cy="%d" rx="%d" ry="%d" transform="rotate(%d %d %d)" fill="none" stroke="%s" stroke-width="%s"%s/>'
                   % (CX, CY, rx, ry, rot, CX, CY, col, w, ' stroke-dasharray="%s"' % dash if dash else ""))
    # small lime marker riding the inner orbit
    a = math.radians(-35)
    out.append('<circle cx="%.1f" cy="%.1f" r="4" fill="%s"/>' % (CX + 138 * math.cos(a), CY - 138 * math.sin(a), LIME))
    # corner brackets and a centre cross on the emblem panel
    for x, y, dx, dy in ((36, 66, 1, 1), (320, 66, -1, 1), (36, 346, 1, -1), (320, 346, -1, -1)):
        out.append('<path d="M %d %d L %d %d L %d %d" fill="none" stroke="%s" stroke-width="2"/>'
                   % (x, y + 16 * dy, x, y, x + 16 * dx, y, GREY))
    out.append('<g transform="translate(%d %d)">%s</g>' % (CX, CY, emblem.svg(0, 0, 96)))
    return "".join(out)


with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 640, "height": 480}, device_scale_factor=1)
    page.goto("file://" + os.path.join(HERE, "boot_poster.html"))
    page.evaluate("svg => { document.getElementById('art').innerHTML = svg }", neo())
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(300)
    bar = page.evaluate("""() => {
        const b = document.getElementById('term').getBoundingClientRect();
        return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height)};
    }""")
    png = page.locator("#poster").screenshot()
    browser.close()

img = Image.open(io.BytesIO(png)).convert("RGB")
assert img.size == (640, 480), img.size
img.save(os.path.join(OUT, "boot_poster.bmp"), "BMP")
with open(os.path.join(OUT, "boot_poster.json"), "w") as f:
    json.dump({"term": bar}, f)
img.save(os.path.join(os.path.dirname(HERE), "docs", "images", "boot-poster.png"))
print("saved, terminal at", bar)
