"""Usage: python3 tools-dev/make_logo.py [output_dir]  (needs Pillow)

Synthbox system logo and icon in PNG, JPG and SVG: the ring-and-hexagon emblem (emblem.py)
and the sampler's own pixel font."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "card", "synthbox", "app"))
from synthbox_sampler import FONT
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import emblem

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


LOGO_EMBLEM = (110, 110, 92)          # centre x, centre y, radius on the wide logo


def logo_layers(W, H):
    """wide carousel logo: the emblem, SYNTHBOX big, a rule, CORE-3 and hazard block"""
    scale = 12
    tw = 8 * 4 * scale - scale
    x0 = 230
    y0 = 48
    layers = [(ACID, glyph_rects("SYNTHBOX", x0, y0, scale))]
    layers.append((INK, [(x0, y0 + 5 * scale + 24, tw, 4)]))
    layers.append((INK, glyph_rects("SAMPLER CORE-3", x0, y0 + 5 * scale + 44, 5)))
    layers.append((ACID, stripes(x0 + tw - 120, y0 + 5 * scale + 44, 120, 25)))
    # dark outline under everything so the logo reads on light themes too
    o = 3
    outline = [(x - o, y - o, w + 2 * o, h + 2 * o) for _, rects in layers for (x, y, w, h) in rects]
    return [(BG, outline)] + layers


def icon_layers(S):
    """square icon: dark tile; the emblem is drawn over it by with_emblem()"""
    return [(BG, [(0, 0, S, S)])]


ICON_EMBLEM = lambda S: (S // 2, S // 2, S * 0.42)


def raster(layers, W, H, bg):
    im = Image.new("RGBA", (W, H), bg)
    d = ImageDraw.Draw(im)
    for col, rects in layers:
        for x, y, w, h in rects:
            d.rectangle([x, y, x + w - 1, y + h - 1], fill=col + (255,))
    return im


def with_emblem(img, where):
    emblem.draw(img, *where)
    return img


def svg(layers, W, H, bg=None, mark=None):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" shape-rendering="crispEdges">' % (W, H, W, H)]
    if bg:
        parts.append('<rect width="%d" height="%d" fill="#%02x%02x%02x"/>' % ((W, H) + bg))
    for col, rects in layers:
        parts.append('<g fill="#%02x%02x%02x">' % col)
        parts += ['<rect x="%d" y="%d" width="%d" height="%d"/>' % r for r in rects]
        parts.append("</g>")
    if mark:
        parts.append('<g shape-rendering="geometricPrecision">')
        parts.append(emblem.svg(*mark))
        parts.append("</g>")
    parts.append("</svg>")
    return "\n".join(parts)


W, H = 800, 220
L = logo_layers(W, H)
with_emblem(raster(L, W, H, (0, 0, 0, 0)), LOGO_EMBLEM).save(os.path.join(OUT, "logo.png"))
with_emblem(raster(L, W, H, BG + (255,)), LOGO_EMBLEM).convert("RGB").save(os.path.join(OUT, "logo.jpg"), quality=92)
open(os.path.join(OUT, "logo.svg"), "w").write(svg(L, W, H, mark=LOGO_EMBLEM))
S = 512
I = icon_layers(S)
icon = with_emblem(raster(I, S, S, BG + (255,)), ICON_EMBLEM(S))
icon.save(os.path.join(OUT, "icon.png"))
icon.convert("RGB").save(os.path.join(OUT, "icon.jpg"), quality=92)
open(os.path.join(OUT, "icon.svg"), "w").write(svg(I, S, S, mark=ICON_EMBLEM(S)))
# preview on a dark and a light background, like different themes
prev = Image.new("RGB", (W + S // 2 + 30, max(H * 2, S // 2) + 20), (60, 60, 60))
prev.paste(with_emblem(raster(L, W, H, (20, 20, 40, 255)), LOGO_EMBLEM), (0, 0))
prev.paste(with_emblem(raster(L, W, H, (200, 200, 210, 255)), LOGO_EMBLEM), (0, H + 10))
prev.paste(icon.resize((S // 2, S // 2), Image.LANCZOS), (W + 20, 0))
prev.save(os.path.join(ROOT, "docs", "images", "logo.png"))
print("ok")
