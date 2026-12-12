#!/usr/bin/env python3
"""Renders the four sampler pages headless and saves them to docs/images (needs Pillow and libSDL2)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tests"))
import harness as h  # noqa: E402
from PIL import Image  # noqa: E402

sb = h.sb
OUT = os.path.join(h.ROOT, "docs", "images")
h.fresh_card()
app = sb.App(h.sdl(), False)
shots = {}


def snap(name):
    def f(a):
        a.dirty = True
        a.draw()
        w, hh, px = h.frame_rgb(a)
        shots[name] = Image.frombytes("RGB", (w, hh), px).resize((640, 480), Image.LANCZOS)
    return f


def page(n):
    def f(a):
        a.page = n
        a.dirty = True
    return f


script = {
    2: lambda a: (h.hat(sb.HAT_RIGHT),),
    4: lambda a: (h.button(3), h.button(1)),
    6: snap("screen-pads"),
    8: page(1), 9: lambda a: h.button(1), 20: snap("screen-wave"),
    22: page(2), 24: snap("screen-list"),
    26: page(3), 28: lambda a: h.button(10), 30: lambda a: h.button(3), 90: snap("screen-rec"),
    92: lambda a: h.button(10), 110: lambda a: a.saver and a.saver.join(10), 112: lambda a: h.button(9),
}
h.run_script(app, script, 300)
for name, im in shots.items():
    im.save(os.path.join(OUT, name + ".png"))
    print("saved docs/images/%s.png" % name)
