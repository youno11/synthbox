"""Shared helpers: run the sampler headless with SDL's dummy video and disk audio drivers,
push fake controller events, and read back the rendered frame."""
import os as _os
_os.environ.setdefault("SBX_CLEAN", "0")      # bit-exact engine tests; the clean stage has its own test
import ctypes
import json
import os
import struct
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "card", "synthbox", "app")
TMP = tempfile.mkdtemp(prefix="synthbox-test-")

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "disk"
os.environ["SDL_DISKAUDIOFILE"] = os.path.join(TMP, "audio_out.raw")
sys.path.insert(0, APP)

import synthbox_sampler as sb  # noqa: E402

FULL_BUTTONS = {"pads": {"Y": 3, "X": 2, "A": 0, "B": 1}, "l1": 4, "r1": 5, "l2": 6, "r2": 8,
                "start": 9, "select": 10, "left": -1, "right": -1, "up": -1, "down": -1}
_sdl = None


def sdl():
    global _sdl
    if _sdl is None:
        _sdl = sb.load_sdl()
        f = _sdl.SDL_GetRendererOutputSize
        f.restype = ctypes.c_int
        f.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
    return _sdl


def fresh_card(buttons=FULL_BUTTONS, engine="c"):
    """point the sampler at a temporary 'card' and settings"""
    card = tempfile.mkdtemp(dir=TMP)
    sb.CARD_BUTTONS = os.path.join(card, "buttons.json")
    if buttons is not None:
        with open(sb.CARD_BUTTONS, "w") as f:
            json.dump(buttons, f)
    sb.REC_DIRS = [os.path.join(card, "recordings")]
    sb.TRIM_FILES = [os.path.join(card, "trims.json")]
    sb.STATE_FILES = [os.path.join(card, "state.json")]
    sb.SAMPLE_DIRS = [os.path.join(ROOT, "card", "synthbox", "samples")]
    sb.LIBRARY_DIRS = [os.path.join(ROOT, "card", "synthbox", "library")]
    sb.KIT_FILES = [os.path.join(card, "kit.json")]
    sb.SPLASH_SECONDS = 0          # no boot poster in tests, unless a test turns it on
    sb.load_settings = lambda: {"engine": engine, "latency": 256, "buffer": 1536}
    os.environ["SDL_DISKAUDIOFILE"] = os.path.join(card, "audio_out.raw")
    return card


def push(etype, b12=None, b13=None, i16_at16=None):
    ev = sb.SDLEvent()
    raw = bytearray(56)
    struct.pack_into("<I", raw, 0, etype)
    if b12 is not None:
        raw[12] = b12
    if b13 is not None:
        raw[13] = b13
    if i16_at16 is not None:
        struct.pack_into("<h", raw, 16, i16_at16)
    ctypes.memmove(ev.data, bytes(raw), 56)
    sdl().SDL_PushEvent(ctypes.byref(ev))


def button(b, hold=False):
    push(sb.SDL_JOYBUTTONDOWN, b12=b)
    if not hold:
        push(sb.SDL_JOYBUTTONUP, b12=b)


def hat(v):
    push(sb.SDL_JOYHATMOTION, b13=v)
    push(sb.SDL_JOYHATMOTION, b13=0)


def axis(a, v):
    push(sb.SDL_JOYAXISMOTION, b12=a, i16_at16=v)


def frame_rgb(app):
    """returns (width, height, bytes) of the current renderer output"""
    w, h = ctypes.c_int(), ctypes.c_int()
    sdl().SDL_GetRendererOutputSize(app.ren, ctypes.byref(w), ctypes.byref(h))
    buf = (ctypes.c_uint8 * (w.value * h.value * 3))()
    sdl().SDL_RenderReadPixels(app.ren, None, 0x17101803, ctypes.cast(buf, ctypes.c_void_p), w.value * 3)
    return w.value, h.value, bytes(buf)


def run_script(app, script, frames, delay_ms=10):
    """script: {frame_number: callable(app)}; runs the real main loop"""
    def on_frame(a, n):
        if n in script:
            script[n](a)
        sdl().SDL_Delay(delay_ms)
    app.run(max_frames=frames, on_frame=on_frame)
