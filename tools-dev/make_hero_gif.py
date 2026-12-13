"""Three-slide animated picture for the top of the README: boot poster -> PADS -> SONG.

    python3 tools-dev/make_hero_gif.py   ->  docs/images/hero.gif
"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMG = os.path.join(ROOT, "docs", "images")
SLIDES = ["boot-poster.png", "screen-pads.png", "screen-song.png"]
HOLD, FADE = 1800, 6          # ms each slide stays, frames per crossfade


def main():
    shots = [Image.open(os.path.join(IMG, f)).convert("RGB").resize((640, 480), Image.LANCZOS) for f in SLIDES]
    frames, times = [], []
    for k, a in enumerate(shots):
        b = shots[(k + 1) % len(shots)]
        frames.append(a); times.append(HOLD)
        for i in range(1, FADE + 1):
            frames.append(Image.blend(a, b, i / (FADE + 1.0))); times.append(60)
    pal = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
    out = os.path.join(IMG, "hero.gif")
    pal[0].save(out, save_all=True, append_images=pal[1:], duration=times, loop=0, optimize=True, disposal=1)
    print("saved", out, os.path.getsize(out) // 1024, "KB,", len(frames), "frames")


if __name__ == "__main__":
    main()
