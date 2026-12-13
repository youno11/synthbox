#!/usr/bin/env python3
"""Renders the sampler pages headless and saves them to docs/images (needs Pillow and libSDL2)."""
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
        a.flush()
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
    8: page(1), 9: lambda a: h.button(1),
    10: lambda a: ([a.nudge_trim(1, 0, fast=True) for _ in range(5)], [a.nudge_trim(0, 1, fast=True) for _ in range(8)]),
    11: lambda a: h.button(1), 16: snap("screen-wave"),
    22: page(2), 24: snap("screen-list"),
    26: page(3), 28: lambda a: h.button(10), 30: lambda a: h.button(3), 90: snap("screen-rec"),
    92: lambda a: h.button(10), 110: lambda a: a.saver and a.saver.join(10),
    112: lambda a: (setattr(a, "selected", 7), page(4)(a), a.set_metro(on=True, bpm=96)),
    114: lambda a: (a.move(-1, 0), a.trigger(0), a.move(1, 0)),
    118: snap("screen-keys"),
    120: page(3), 150: snap("screen-rec-metro"),
    152: lambda a: (a.set_metro(on=False), setattr(a, "selected", 4), a.set_fx(fx=5), page(5)(a)),
    154: lambda a: (h.button(3),), 162: lambda a: (h.button(1),), 172: snap("screen-fx"),
    174: lambda a: (a.set_fx(fx=0), setattr(a, "seq_bank", 0),
                    setattr(a, "seq_masks", [0b0001000100010001, 0b0100010001000100, 0b0000100000001000, 0b1010101010101010]),
                    setattr(a, "seq_cursor", 6), page(6)(a), a.seq_play(True)),
    205: snap("screen-seq"),
    206: lambda a: (setattr(a, "seq_len", 36),
                    setattr(a, "seq_masks", [sum(1 << k for k in range(0, 36, 4)), sum(1 << k for k in (4, 12, 20, 28, 34)),
                                             sum(1 << k for k in range(2, 36, 3)), sum(1 << k for k in range(1, 36, 2))]),
                    setattr(a, "seq_cursor", 21), a.seq_changed()),
    235: snap("screen-seq-36"),
    236: lambda a: (setattr(a, "seq_len_edit", True), setattr(a, "dirty", True)),
    237: snap("screen-seq-length"),
    238: lambda a: (setattr(a, "seq_len_edit", False), a.seq_play(False), setattr(a, "seq_len", 16),
                    setattr(a, "selected", 4), page(7)(a)),
    239: lambda a: a.lib_move(1), 240: lambda a: a.lib_move(1), 242: lambda a: a.lib_move(1),
    244: lambda a: a.lib_move(1), 246: lambda a: a.lib_move(1),
    270: snap("screen-lib-folders"),
    271: lambda a: a.lib_open(1), 272: lambda a: a.lib_move(1), 273: lambda a: a.lib_assign(),
    274: lambda a: a.lib_move(1), 276: lambda a: a.lib_move(1),
    278: lambda a: a.lib_move(1), 310: snap("screen-lib"),
    312: lambda a: h.button(9),
}
h.run_script(app, script, 400)
for name, im in shots.items():
    im.save(os.path.join(OUT, name + ".png"))
    print("saved docs/images/%s.png" % name)
