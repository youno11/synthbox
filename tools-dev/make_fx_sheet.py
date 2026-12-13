"""Draws what each of the 24 effects does to a sound wave, using the real C engine.

    python3 tools-dev/make_fx_sheet.py   ->  docs/images/effects.png

The same short phrase (kick, hat, a square-wave note) goes through every effect at its
default knobs. Grey is the dry sound, green is the sound with the effect. The wide strip
shows 2.5 seconds (loudness over time); the small one zooms into 25 ms of the note (the
wave's shape).
"""
import array
import ctypes
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "card", "synthbox", "app")
sys.path.insert(0, APP)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import synthbox_sampler as sb  # noqa: E402

RATE = sb.RATE
SAMPLES = os.path.join(ROOT, "card", "synthbox", "samples")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
BG, PANEL, DRY, WET, INK, DIM = (10, 11, 9), (22, 24, 20), (78, 82, 74), (198, 255, 0), (236, 236, 228), (138, 140, 132)

WHAT = {
    "OFF": "без эффекта",
    "LO-FI": "меньше бит и частоты: зернистый звук",
    "VINYL": "узкая полоса и треск пластинки",
    "CASSETTE": "плёнка плывёт, мягкий перегруз",
    "FILTER": "срезает верха: звук глуше",
    "DELAY": "чистые повторы в темп",
    "REVERB": "хвост комнаты после звука",
    "HP FILTER": "срезает низы: звук тоньше",
    "ISOLATOR": "убирает или поднимает низ и верх",
    "EQUALIZER": "подстраивает бас и верх",
    "RESONATOR": "звон на заданной ноте",
    "CHORUS": "копия чуть сдвинута: шире",
    "FLANGER": "реактивный свист",
    "PHASER": "плавное движение внутри звука",
    "AUTO WAH": "фильтр «вау» следит за громкостью",
    "TREMOLO": "громкость пульсирует в темп",
    "SLICER": "рубит звук на куски в темп",
    "RING MOD": "умножает на тон: металл, радио",
    "CRUSHER": "лесенка вместо плавной волны",
    "OVERDRIVE": "мягко скругляет пики",
    "DISTORTION": "жёстко срезает пики",
    "WARM SAT": "тёплое насыщение, плотнее",
    "COMPRESSOR": "тихое громче, громкое тише",
    "TAPE ECHO": "тёмные плавающие повторы",
    "PITCH": "та же форма, другая высота",
}


def engine():
    lib = ctypes.CDLL(os.path.join(APP, "libsynthbox_x86_64.so"))
    lib.sb_load.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_int16), ctypes.c_int]
    lib.sb_callback.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    lib.sb_fx.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lib.sb_trigger_rate.argtypes = [ctypes.c_int, ctypes.c_uint]
    return lib


def phrase():
    """2 s at 120 BPM: kick on the beats, hat off-beat, a square note held over beats 1-2"""
    n = RATE * 2
    out = [0.0] * n
    kick = sb.read_wav(os.path.join(SAMPLES, "01_phonk_kick.wav"))
    hat = sb.read_wav(os.path.join(SAMPLES, "04_memphis_hat.wav"))
    sq = sb.read_wav(os.path.join(SAMPLES, "16_acid_square.wav"))
    def add(data, at, g):
        for k in range(min(len(data), n - at)):
            out[at + k] += data[k] * g
    beat = RATE // 2
    for b in range(4):
        add(kick, b * beat, 0.8)
        add(hat, b * beat + beat // 2, 0.5)
    add(sq[:int(RATE * 0.9)], RATE // 4, 0.55)
    return array.array("h", [max(-32768, min(32767, int(v))) for v in out])


def run(lib, buf, fx, c1, c2, seconds=2.5):
    lib.sb_fx(fx, c1, c2, 120)
    blank = (ctypes.c_uint8 * 4096)()
    lib.sb_callback(None, blank, 4096)            # the effect resets here
    lib.sb_trigger_rate(0, 65536)
    n = int(RATE * seconds)
    out = (ctypes.c_uint8 * (n * 2))()
    lib.sb_callback(None, out, n * 2)
    lib.sb_fx(0, 50, 50, 120)
    return array.array("h", bytes(out))


def envelope(draw, a, x, y, w, h, color):
    per = max(1, len(a) // w)
    mid = y + h // 2
    for i in range(w):
        seg = a[i * per:(i + 1) * per]
        if not seg:
            break
        hi, lo = max(seg) / 32768.0, min(seg) / 32768.0
        draw.line([(x + i, mid - hi * h / 2), (x + i, mid - lo * h / 2)], fill=color)


def zoom(draw, a, x, y, w, h, color):
    pts = [(x + i * w / (len(a) - 1), y + h / 2 - a[i] / 32768.0 * h / 2 * 1.6) for i in range(len(a))]
    pts = [(px, max(y, min(y + h, py))) for px, py in pts]
    draw.line(pts, fill=color, width=2)


def main():
    lib = engine()
    dry_src = phrase()
    buf = (ctypes.c_int16 * len(dry_src))(*dry_src)
    lib.sb_load(0, buf, len(buf))
    dry = run(lib, buf, 0, 50, 50)
    z0, zn = int(RATE * 0.62), int(RATE * 0.025)  # inside the held note, between kicks
    fxs = sb.FX_LIST[1:]
    cols, cw, chh, pad = 4, 330, 188, 14
    rows = (len(fxs) + cols - 1) // cols
    W, H = cols * cw + pad * 2, rows * chh + 96
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    f_title, f_name, f_txt = ImageFont.truetype(FONT_B, 26), ImageFont.truetype(FONT_B, 17), ImageFont.truetype(FONT, 13)
    d.text((pad, 18), "SYNTHBOX FX: что каждый эффект делает с волной", font=f_title, fill=INK)
    d.text((pad, 56), "серый — без эффекта, зелёный — с эффектом. слева 2,5 секунды, справа 25 мс ноты", font=f_txt, fill=DIM)
    for k, (name, k1, k2) in enumerate(fxs):
        c1, c2 = {"CRUSHER": [12, 60]}.get(name, sb.FX_DEFAULTS.get(name, [50, 50]))   # crusher turned up so the steps show
        wet = run(lib, buf, k + 1, c1, c2)
        x = pad + (k % cols) * cw
        y = 90 + (k // cols) * chh
        d.rectangle([x, y, x + cw - 10, y + chh - 10], fill=PANEL)
        d.text((x + 10, y + 8), "%02d %s" % (k + 1, name), font=f_name, fill=WET)
        d.text((x + 10, y + 30), WHAT.get(name, ""), font=f_txt, fill=DIM)
        ex, ey, ew, eh = x + 10, y + 52, 200, 100
        d.rectangle([ex, ey, ex + ew, ey + eh], fill=BG)
        envelope(d, dry, ex, ey, ew, eh, DRY)
        envelope(d, wet, ex, ey, ew, eh, WET)
        zx, zw = ex + ew + 8, cw - 10 - ew - 28
        d.rectangle([zx, ey, zx + zw, ey + eh], fill=BG)
        zoom(d, dry[z0:z0 + zn], zx, ey, zw, eh, DRY)
        zoom(d, wet[z0:z0 + zn], zx, ey, zw, eh, WET)
        d.text((x + 10, y + chh - 32), "%s %d  %s %d" % (k1, c1, k2, c2), font=f_txt, fill=DIM)
    out = os.path.join(ROOT, "docs", "images", "effects.png")
    img.save(out, optimize=True)
    print("saved", out, img.size)


if __name__ == "__main__":
    main()
