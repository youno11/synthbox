"""The Synthbox emblem: a black ring with a thin light rim, three black holders at 120 degrees,
a violet hexagon with an acid-green core. Shared by make_logo.py and make_art.py (Pillow and SVG)."""
import math

RING = (12, 12, 14)
RING_EDGE = (96, 104, 140)
HOLDER = (14, 14, 14)
HOLDER_EDGE = (110, 112, 104)
VIOLET = (123, 79, 214)
CORE = (198, 255, 0)
ANGLES = (90, 210, 330)          # holders: up, lower left, lower right


def _hex(cx, cy, a):
    """pointy-top hexagon: a vertex at each holder angle"""
    return [(cx + a * math.cos(math.radians(90 + 60 * k)), cy - a * math.sin(math.radians(90 + 60 * k))) for k in range(6)]


def parts(cx, cy, r):
    """the shapes, in drawing order, for a ring of outer radius r centred at (cx, cy)"""
    ring_w = r * 0.13
    hex_a = r * 0.42
    out = [("ring", (cx, cy, r, ring_w))]
    for ang in ANGLES:
        t = math.radians(ang)
        ux, uy = math.cos(t), -math.sin(t)
        nx, ny = -uy, ux
        w = r * 0.045
        a0, a1 = hex_a * 0.92, r - ring_w * 0.5
        arm = [(cx + ux * a0 + nx * w, cy + uy * a0 + ny * w), (cx + ux * a1 + nx * w, cy + uy * a1 + ny * w),
               (cx + ux * a1 - nx * w, cy + uy * a1 - ny * w), (cx + ux * a0 - nx * w, cy + uy * a0 - ny * w)]
        out.append(("arm", arm))
        c0, c1, cw = hex_a * 0.86, hex_a * 1.18, r * 0.09            # clamp where it grips the hexagon
        clamp = [(cx + ux * c0 + nx * cw, cy + uy * c0 + ny * cw), (cx + ux * c1 + nx * cw, cy + uy * c1 + ny * cw),
                 (cx + ux * c1 - nx * cw, cy + uy * c1 - ny * cw), (cx + ux * c0 - nx * cw, cy + uy * c0 - ny * cw)]
        out.append(("arm", clamp))
    out.append(("hex", _hex(cx, cy, hex_a)))
    out.append(("core", _hex(cx, cy, hex_a * 0.55)))
    return out


def draw(img, cx, cy, r, ss=4):
    """draw onto a Pillow RGB(A) image, antialiased by supersampling"""
    from PIL import Image, ImageDraw
    size = int(r * 2 + 8)
    x0, y0 = int(cx - size / 2), int(cy - size / 2)
    big = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    c = size * ss / 2.0
    for kind, data in parts(c, c, r * ss):
        if kind == "ring":
            x, y, rr, w = data
            d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=RING + (255,), width=int(w))
            e = max(1, ss * 2)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=RING_EDGE + (255,), width=e)
            ri = rr - w
            d.ellipse([x - ri - e, y - ri - e, x + ri + e, y + ri + e], outline=RING_EDGE + (255,), width=e)
        elif kind == "arm":
            d.polygon(data, fill=HOLDER + (255,), outline=HOLDER_EDGE + (255,), width=max(1, ss * 2))
        elif kind == "hex":
            d.polygon(data, fill=VIOLET + (255,))
        else:
            d.polygon(data, fill=CORE + (255,))
    small = big.resize((size, size), Image.LANCZOS)
    img.paste(small, (x0, y0), small)


def svg(cx, cy, r):
    def col(c):
        return "#%02x%02x%02x" % c

    def pts(p):
        return " ".join("%.1f,%.1f" % q for q in p)
    out = []
    for kind, data in parts(cx, cy, r):
        if kind == "ring":
            x, y, rr, w = data
            out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>' % (x, y, rr - w / 2, col(RING), w))
            for re_ in (rr - r * 0.007, rr - w + r * 0.007):
                out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="%.1f"/>' % (x, y, re_, col(RING_EDGE), r * 0.014))
        elif kind == "arm":
            out.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width="%.1f"/>' % (pts(data), col(HOLDER), col(HOLDER_EDGE), r * 0.012))
        else:
            out.append('<polygon points="%s" fill="%s"/>' % (pts(data), col(VIOLET if kind == "hex" else CORE)))
    return "\n".join(out)
