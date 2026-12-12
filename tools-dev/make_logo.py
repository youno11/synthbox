"""Usage: python3 tools-dev/make_logo.py [output_dir]  (needs Pillow)

Synthbox system logo and icon in PNG, JPG and SVG, drawn with the sampler's own pixel font."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "card", "synthbox", "app"))
from synthbox_sampler import FONT
from PIL import Image, ImageDraw

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "card", "synthbox", "icon")
os.makedirs(OUT, exist_ok=True)
ACID = (198, 255, 0)
INK = (226, 228, 216)
BG = (10, 11, 9)


def glyph_rects(text, x, y, scale):
    rects = []
    for ch in text.upper():
        g = FONT.get(ch, FONT[" "])
        for k, c in enumerate(g):
            if c == "#":
                rects.append((x + (k % 3) * scale, y + (k // 3) * scale, scale, scale))
        x += 4 * scale
    return rects


def stripes(x, y, w, h, period=12):
    rects = []
    for row in range(h):
        off = row % period
        for sx in range(-period + off, w, period):
            a, b = max(0, sx), min(w, sx + period // 2)
            if b > a:
                rects.append((x + a, y + row, b - a, 1))
    return rects


def logo_layers(W, H):
    """wide carousel logo: SYNTHBOX big, a rule, MK-I and hazard block"""
    scale = 14
    tw = 8 * 4 * scale - scale
    x0 = (W - tw) // 2
    y0 = 40
    layers = [(ACID, glyph_rects("SYNTHBOX", x0, y0, scale))]
    layers.append((INK, [(x0, y0 + 5 * scale + 24, tw, 4)]))
    layers.append((INK, glyph_rects("SAMPLER MK-I", x0, y0 + 5 * scale + 44, 5)))
    layers.append((ACID, stripes(x0 + tw - 120, y0 + 5 * scale + 44, 120, 25)))
    # dark outline under everything so the logo reads on light themes too
    o = 3
    outline = [(x - o, y - o, w + 2 * o, h + 2 * o) for _, rects in layers for (x, y, w, h) in rects]
    return [(BG, outline)] + layers


def icon_layers(S):
    """square icon: the console's pad diamond with an acid X pad"""
    m = S // 8
    p = (S - 2 * m) // 3
    cells = {(1, 0): ACID, (0, 1): INK, (2, 1): INK, (1, 2): INK}
    layers = [(BG, [(0, 0, S, S)])]
    for (cx, cy), col in cells.items():
        x, y = m + cx * p, m + cy * p
        layers.append((col, [(x + 6, y + 6, p - 12, p - 12)]))
    layers.append((ACID, glyph_rects("SB", S - m - 2 * 4 * 8 + 8, S - m - 5 * 8, 8)))
    return layers


def raster(layers, W, H, bg):
    im = Image.new("RGBA", (W, H), bg)
    d = ImageDraw.Draw(im)
    for col, rects in layers:
        for x, y, w, h in rects:
            d.rectangle([x, y, x + w - 1, y + h - 1], fill=col + (255,))
    return im


def svg(layers, W, H, bg=None):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" shape-rendering="crispEdges">' % (W, H, W, H)]
    if bg:
        parts.append('<rect width="%d" height="%d" fill="#%02x%02x%02x"/>' % ((W, H) + bg))
    for col, rects in layers:
        parts.append('<g fill="#%02x%02x%02x">' % col)
        parts += ['<rect x="%d" y="%d" width="%d" height="%d"/>' % r for r in rects]
        parts.append("</g>")
    parts.append("</svg>")
    return "\n".join(parts)


W, H = 800, 220
L = logo_layers(W, H)
raster(L, W, H, (0, 0, 0, 0)).save(os.path.join(OUT, "logo.png"))
raster(L, W, H, BG + (255,)).convert("RGB").save(os.path.join(OUT, "logo.jpg"), quality=92)
open(os.path.join(OUT, "logo.svg"), "w").write(svg(L, W, H))
S = 512
I = icon_layers(S)
raster(I, S, S, BG + (255,)).save(os.path.join(OUT, "icon.png"))
raster(I, S, S, BG + (255,)).convert("RGB").save(os.path.join(OUT, "icon.jpg"), quality=92)
open(os.path.join(OUT, "icon.svg"), "w").write(svg(I, S, S))
# preview on a dark and a light background, like different themes
prev = Image.new("RGB", (W + S // 2 + 30, max(H * 2, S // 2) + 20), (60, 60, 60))
prev.paste(raster(L, W, H, (20, 20, 40, 255)), (0, 0))
prev.paste(raster(L, W, H, (200, 200, 210, 255)), (0, H + 10))
prev.paste(raster(I, S, S, BG + (255,)).resize((S // 2, S // 2), Image.NEAREST), (W + 20, 0))
prev.save(os.path.join(ROOT, "docs", "images", "logo.png"))
print("ok")
