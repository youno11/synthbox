#!/usr/bin/env python3
"""Synthbox sampler for ArkOS. Needs only Python 3 and the system SDL2 library (no pygame).

Run:   python3 synthbox_sampler.py             normal mode
       python3 synthbox_sampler.py --learn     shows raw button numbers on screen
       python3 synthbox_sampler.py --selftest  checks that SDL2 loads, then exits
Samples: .wav files in ~/synthbox/samples or /roms/synthbox/samples, 24 at most,
         assigned to pads in alphabetical order. Without files, test tones are used.
Buttons: edit buttons.json next to this file. Run --learn to find the numbers.
Quit: Start, or hold any three buttons for two seconds.
"""
import array
import ctypes
import ctypes.util
import json
import math
import os
import threading
import time
import platform
import re
import traceback
import struct
import synthbox_song
import sys
import wave

try:
    import audioop  # C module in Python 3.7, makes mixing fast
except ImportError:
    audioop = None

W, H = 640, 480
BANKS, PADS = 6, 4
RATE = 22050
MAX_VOICES = 4
CHUNK = 512
QUEUE_TARGET = 1536  # samples kept queued (70 ms); override with "buffer" in settings.json

BG = (0, 0, 0)
INK = (238, 238, 238)
OP_BLUE = (52, 132, 255)
OP_GREEN = (56, 214, 112)
OP_WHITE = (232, 232, 232)
OP_ORANGE = (255, 96, 40)
ACID = OP_GREEN                      # the main accent
DIM = (104, 104, 112)
GRID = (36, 36, 42)
ALERT = (255, 60, 48)
PAD_COLORS = [OP_BLUE, OP_GREEN, OP_WHITE, OP_ORANGE]   # Y X A B, like four colour-coded encoders
VERSION = "1.21.0"
PAGES = ["PADS", "WAVE", "LIST", "REC", "KEYS", "FX", "SEQ", "LIB", "SONG", "MIX", "TAPE"]
SONG_PAGE = 8
MIX_PAGE = 9
TAPE_PAGE = 10
DECK_BASE = [32, 64]                 # engine slots for deck A and deck B sounds
MIX_ROWS = ["TRACK", "VOL", "FILTER", "TEMPO"]
KEYS_PAGE, REC_PAGE, WAVE_PAGE, FX_PAGE, SEQ_PAGE, LIB_PAGE = 4, 3, 1, 5, 6, 7
PREVIEW_SLOT = 24
LIB_ROWS = 13
REC_FOLDER = "00 RECORDS"            # your own recordings, shown as the first library folder (resampling)
START_FOLDER = "00 START KIT"        # the 24 starting sounds from synthbox/samples, so they can always go back on a pad
LIB_MAX_SEC = 30                    # a sound put on a pad from the library is cut to this length
GLOW_MS = 220
SEQ_MAX = 64                         # pattern length 1..64 steps of 1/16, set with down arrow on SEQ
SEQ_VIEW = 16                        # steps shown at once; longer patterns are split into sub-views
# master effects, in the engine's order: name, knob 1, knob 2 (a bus effect, like on classic samplers)
FX_LIST = [
    ("OFF", None, None),
    ("LO-FI", "DEPTH", "TONE"),
    ("VINYL", "WEAR", "CRACKLE"),
    ("CASSETTE", "WOBBLE", "SATURATE"),
    ("FILTER", "CUTOFF", "RESO"),
    ("DELAY", "FEEDBACK", "TIME"),
    ("REVERB", "SIZE", "MIX"),
    ("HP FILTER", "CUTOFF", "RESO"),
    ("ISOLATOR", "LOW", "HIGH"),
    ("EQUALIZER", "BASS", "TREBLE"),
    ("RESONATOR", "PITCH", "RING"),
    ("CHORUS", "DEPTH", "MIX"),
    ("FLANGER", "RATE", "FEEDBACK"),
    ("PHASER", "RATE", "DEPTH"),
    ("AUTO WAH", "SPEED", "RESO"),
    ("TREMOLO", "RATE", "DEPTH"),
    ("SLICER", "PATTERN", "DEPTH"),
    ("RING MOD", "FREQ", "MIX"),
    ("CRUSHER", "BITS", "RATE"),
    ("OVERDRIVE", "DRIVE", "TONE"),
    ("DISTORTION", "DRIVE", "TONE"),
    ("WARM SAT", "DRIVE", "MIX"),
    ("COMPRESSOR", "AMOUNT", "GAIN"),
    ("TAPE ECHO", "TIME", "FEEDBACK"),
    ("PITCH", "SEMI", "MIX"),
]
FX_DEFAULTS = {"LO-FI": [60, 40], "VINYL": [50, 50], "CASSETTE": [50, 40],
               "FILTER": [50, 30], "DELAY": [45, 40], "REVERB": [55, 35],
               "HP FILTER": [40, 30], "ISOLATOR": [50, 50], "EQUALIZER": [60, 55], "RESONATOR": [40, 60],
               "CHORUS": [50, 50], "FLANGER": [30, 60], "PHASER": [30, 60], "AUTO WAH": [30, 60],
               "TREMOLO": [34, 70], "SLICER": [30, 90], "RING MOD": [50, 50], "CRUSHER": [50, 30],
               "OVERDRIVE": [40, 60], "DISTORTION": [40, 50], "WARM SAT": [50, 70], "COMPRESSOR": [50, 30],
               "TAPE ECHO": [50, 45], "PITCH": [71, 100]}
FX_ABOUT = {"OFF": "THE SOUND AS IT IS", "LO-FI": "FEWER BITS AND LESS TOP|GRAINY OLD SAMPLER", "VINYL": "NARROW BAND AND CRACKLE|LIKE A WORN RECORD",
            "CASSETTE": "WOBBLING TAPE, SOFT SATURATION", "FILTER": "CUTS THE TOP|DULL, FAR AWAY", "DELAY": "CLEAN ECHOES IN TIME",
            "REVERB": "A ROOM AFTER EACH SOUND", "HP FILTER": "CUTS THE LOWS|THIN, LIKE A RADIO", "ISOLATOR": "KILL OR BOOST LOW AND HIGH",
            "EQUALIZER": "MORE OR LESS BASS AND TREBLE", "RESONATOR": "RINGS AT ONE PITCH", "CHORUS": "A DETUNED COPY|WIDER, FLOATING",
            "FLANGER": "A JET SWEEP", "PHASER": "SLOW MOTION INSIDE THE SOUND", "AUTO WAH": "A WAH THAT FOLLOWS THE LEVEL",
            "TREMOLO": "VOLUME PULSES IN TIME", "SLICER": "CHOPS THE SOUND IN TIME|8 PATTERNS", "RING MOD": "TIMES A TONE|METAL AND RADIO",
            "CRUSHER": "STAIRS INSTEAD OF A SMOOTH WAVE", "OVERDRIVE": "ROUNDS THE PEAKS|WARM DIRT", "DISTORTION": "CLIPS THE PEAKS HARD",
            "WARM SAT": "THICKER AND WARMER", "COMPRESSOR": "QUIET UP, LOUD DOWN", "TAPE ECHO": "DARK, WOBBLY ECHOES",
            "PITCH": "SAME SOUND, OTHER PITCH|UP TO 12 SEMITONES"}
FX_ROWS = 14                         # effects shown at once in the FX list
DELAY_TIMES = ["1/16", "1/8", "3/16", "1/4"]
SCALE = [0, 2, 4, 5, 7, 9, 11, 12]              # C major, eight notes up to the next C
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
STATE_FILES = ["/roms/synthbox/state.json"]
MAX_REC_SEC = 600
REC_DIRS = ["/roms/synthbox/recordings", os.path.expanduser("~/synthbox/recordings")]
K_R = 114
BAR = (38, 38, 38)
EMPTY = (35, 38, 35)
WHITE = (255, 255, 255)
GREY = (217, 217, 217)
LIME = (182, 255, 46)
MAGENTA = (255, 43, 214)
CYAN = (61, 217, 255)
GREEN = (61, 255, 122)
ORANGE = (255, 154, 31)
VIOLET = (169, 139, 255)
COLORS = [LIME, MAGENTA, CYAN, ORANGE, GREEN, VIOLET]
PAD_ORDER = ["Y", "X", "A", "B"]

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BUTTONS = {
    "pads": {"Y": 3, "X": 2, "A": 0, "B": 1},
    "l1": 4,
    "r1": 5,
    "l2": 6,
    "r2": 7,
    "start": 9,
    "left": -1,
    "right": -1,
    "up": -1,
    "down": -1,
}

# SDL2 constants
SDL_INIT_AUDIO = 0x10
SDL_INIT_VIDEO = 0x20
SDL_INIT_JOYSTICK = 0x200
SDL_WINDOW_FULLSCREEN_DESKTOP = 0x1001
SDL_QUIT = 0x100
SDL_KEYDOWN = 0x300
SDL_JOYAXISMOTION = 0x600
SDL_JOYHATMOTION = 0x602
AXIS_ON, AXIS_OFF = 16000, 8000
SDL_JOYBUTTONDOWN = 0x603
SDL_JOYBUTTONUP = 0x604
AUDIO_S16LSB = 0x8010
K_ESC, K_SPACE, K_Q = 27, 32, 113
K_A, K_S, K_X, K_Z = 97, 115, 120, 122
K_RIGHT, K_LEFT = 0x4000004F, 0x40000050
HAT_UP, HAT_RIGHT, HAT_DOWN, HAT_LEFT = 0x01, 0x02, 0x04, 0x08
K_DOWN, K_UP = 0x40000051, 0x40000052

FONT = {
    "*": "#.#.#.#.#......", "#": "#.#####.#####.#",
    "<": "..#.#.#...#...#", ">": "#...#...#.#.#..", "^": ".#.#.#.........", "+": "....#.###.#....",
    'A': ".#.#.#####.##.#", 'B': "##.#.###.#.###.", 'C': ".###..#..#...##",
    'D': "##.#.##.##.###.", 'E': "####..##.#..###", 'F': "####..##.#..#..",
    'G': ".###..#.##.#.##", 'H': "#.##.#####.##.#", 'I': "###.#..#..#.###",
    'J': "..#..#..##.#.#.", 'K': "#.##.###.#.##.#", 'L': "#..#..#..#..###",
    'M': "#.########.##.#", 'N': "##.#.##.##.##.#", 'O': ".#.#.##.##.#.#.",
    'P': "##.#.###.#..#..", 'Q': ".#.#.##.###..##", 'R': "##.#.###.#.##.#",
    'S': ".###...#...###.", 'T': "###.#..#..#..#.", 'U': "#.##.##.##.####",
    'V': "#.##.##.##.#.#.", 'W': "#.##.########.#", 'X': "#.##.#.#.#.##.#",
    'Y': "#.##.#.#..#..#.", 'Z': "###..#.#.#..###", '0': "####.##.##.####",
    '1': ".#.##..#..#.###", '2': "##...#.#.#..###", '3': "##...#.#...###.",
    '4': "#.##.####..#..#", '5': "####..##...###.", '6': ".###..####.####",
    '7': "###..#.#..#..#.", '8': "####.#####.####", '9': "####.####..###.",
    '/': "..#..#.#.#..#..", '%': "#.#..#.#.#..#.#", '-': "......###......",
    ':': "....#.....#....", '(': ".#.#..#..#...#.", ')': ".#...#..#..#.#.",
    '.': ".............#.", '=': "...###...###...", ',': "..........#.#..",
    ' ': "...............",
}


class SDLEvent(ctypes.Structure):
    _fields_ = [("data", ctypes.c_uint8 * 56)]


class SDLRect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("w", ctypes.c_int), ("h", ctypes.c_int)]


class SDLPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int)]


class SDLAudioSpec(ctypes.Structure):
    _fields_ = [
        ("freq", ctypes.c_int), ("format", ctypes.c_uint16), ("channels", ctypes.c_uint8),
        ("silence", ctypes.c_uint8), ("samples", ctypes.c_uint16), ("padding", ctypes.c_uint16),
        ("size", ctypes.c_uint32), ("callback", ctypes.c_void_p), ("userdata", ctypes.c_void_p),
    ]


def load_sdl():
    names = [ctypes.util.find_library("SDL2"), "libSDL2-2.0.so.0", "libSDL2.so",
             "/usr/lib/aarch64-linux-gnu/libSDL2-2.0.so.0", "/usr/lib/libSDL2-2.0.so.0"]
    for n in names:
        if not n:
            continue
        try:
            lib = ctypes.CDLL(n)
            break
        except OSError:
            continue
    else:
        raise OSError("libSDL2 not found")
    vp, i, u32 = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32
    sig = {
        "SDL_Init": (i, [u32]), "SDL_Quit": (None, []), "SDL_GetError": (ctypes.c_char_p, []),
        "SDL_CreateWindow": (vp, [ctypes.c_char_p, i, i, i, i, u32]),
        "SDL_CreateRenderer": (vp, [vp, i, u32]),
        "SDL_RenderSetLogicalSize": (i, [vp, i, i]),
        "SDL_SetRenderDrawColor": (i, [vp, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8]),
        "SDL_RenderClear": (i, [vp]),
        "SDL_RenderFillRect": (i, [vp, ctypes.POINTER(SDLRect)]),
        "SDL_RenderFillRects": (i, [vp, ctypes.POINTER(SDLRect), i]),
        "SDL_RenderDrawLines": (i, [vp, ctypes.POINTER(SDLPoint), i]),
        "SDL_RenderDrawRect": (i, [vp, ctypes.POINTER(SDLRect)]),
        "SDL_RenderPresent": (None, [vp]),
        "SDL_RenderReadPixels": (i, [vp, vp, u32, vp, i]),
        "SDL_PollEvent": (i, [ctypes.POINTER(SDLEvent)]),
        "SDL_PushEvent": (i, [ctypes.POINTER(SDLEvent)]),
        "SDL_Delay": (None, [u32]),
        "SDL_GetTicks": (u32, []),
        "SDL_ShowCursor": (i, [i]),
        "SDL_NumJoysticks": (i, []),
        "SDL_JoystickOpen": (vp, [i]),
        "SDL_OpenAudioDevice": (u32, [ctypes.c_char_p, i, ctypes.POINTER(SDLAudioSpec), ctypes.POINTER(SDLAudioSpec), i]),
        "SDL_PauseAudioDevice": (None, [u32, i]),
        "SDL_QueueAudio": (i, [u32, vp, u32]),
        "SDL_GetQueuedAudioSize": (u32, [u32]),
        "SDL_ClearQueuedAudio": (None, [u32]),
        "SDL_CloseAudioDevice": (None, [u32]),
        "SDL_LockAudioDevice": (None, [u32]),
        "SDL_UnlockAudioDevice": (None, [u32]),
        "SDL_RWFromFile": (vp, [ctypes.c_char_p, ctypes.c_char_p]),
        "SDL_LoadBMP_RW": (vp, [vp, i]),
        "SDL_CreateTextureFromSurface": (vp, [vp, vp]),
        "SDL_FreeSurface": (None, [vp]),
        "SDL_RenderCopy": (i, [vp, vp, vp, vp]),
        "SDL_DestroyTexture": (None, [vp]),
    }
    for name, (res, args) in sig.items():
        f = getattr(lib, name)
        f.restype = res
        f.argtypes = args
    return lib


CARD_BUTTONS = "/roms/synthbox/buttons.json"
SPLASH_SECONDS = 4.5            # the boot poster; "splash_seconds" in settings.json overrides, 0 turns it off
LEARN_STEPS = [("Y", "pad"), ("X", "pad"), ("A", "pad"), ("B", "pad"), ("L1", "l1"), ("R1", "r1"),
               ("L2", "l2"), ("R2", "r2"), ("START", "start"), ("SELECT", "select"), ("DPAD LEFT", "left"), ("DPAD RIGHT", "right"),
               ("DPAD UP", "up"), ("DPAD DOWN", "down")]


def buttons_path():
    for p in (CARD_BUTTONS, os.path.join(HERE, "buttons.json")):
        if os.path.exists(p):
            return p
    return None


T0 = time.time()


def step(msg):
    """startup log line, flushed at once so a hang shows where it stopped"""
    print("[%6.2fs] %s" % (time.time() - T0, msg), flush=True)


def load_engine():
    """C mixer that runs in SDL's audio thread. Returns None if it cannot be loaded."""
    arch = platform.machine().lower()
    name = {"aarch64": "libsynthbox_aarch64.so", "arm64": "libsynthbox_aarch64.so",
            "x86_64": "libsynthbox_x86_64.so", "amd64": "libsynthbox_x86_64.so"}.get(arch)
    if not name:
        return None
    lib = None
    candidates = [os.path.join(HERE, name), os.path.join("/home/ark/synthbox", name)]
    for path in candidates:
        if not os.path.exists(path):
            continue
        try:
            lib = ctypes.CDLL(path)
            break
        except OSError as e:
            step("engine load failed from %s: %s" % (path, e))
            # the ROMS card may be mounted noexec; run a copy from memory instead
            try:
                import shutil
                tmp = os.path.join("/dev/shm" if os.path.isdir("/dev/shm") else "/tmp", name)
                shutil.copyfile(path, tmp)
                lib = ctypes.CDLL(tmp)
                step("engine loaded from %s" % tmp)
                break
            except OSError as e2:
                step("engine copy failed: %s" % e2)
    if lib is None:
        return None
    try:
        if lib.sb_version() != 11:
            return None
    except AttributeError:
        return None
    i16p = ctypes.POINTER(ctypes.c_int16)
    lib.sb_load.argtypes = [ctypes.c_int, i16p, ctypes.c_int]
    lib.sb_load.restype = None
    for f in ("sb_trigger", "sb_set_volume"):
        getattr(lib, f).argtypes = [ctypes.c_int]
        getattr(lib, f).restype = None
    lib.sb_stop_all.argtypes = []
    lib.sb_stop_all.restype = None
    lib.sb_active.restype = ctypes.c_int
    lib.sb_voice_pos.argtypes = [ctypes.c_int]
    lib.sb_voice_pos.restype = ctypes.c_int
    lib.sb_scope.argtypes = [i16p, ctypes.c_int]
    lib.sb_scope.restype = ctypes.c_int
    lib.sb_callbacks.restype = ctypes.c_uint
    lib.sb_rec_start.argtypes = [i16p, ctypes.c_int]
    lib.sb_trigger_rate.argtypes = [ctypes.c_int, ctypes.c_uint]
    lib.sb_trigger_rate.restype = None
    lib.sb_detect_period.argtypes = [ctypes.c_int]
    lib.sb_detect_period.restype = ctypes.c_int
    lib.sb_seq.argtypes = [ctypes.c_int, ctypes.c_int]
    lib.sb_seq.restype = None
    lib.sb_seq_track.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_ulonglong]
    lib.sb_seq_len.argtypes = [ctypes.c_int]
    lib.sb_seq_len.restype = None
    lib.sb_seq_track.restype = None
    lib.sb_seq_step.argtypes = []
    lib.sb_seq_step.restype = ctypes.c_int
    lib.sb_fx.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lib.sb_fx.restype = None
    lib.sb_song_clear.argtypes = []
    lib.sb_song_clear.restype = None
    lib.sb_song_add.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_uint, ctypes.c_int]
    lib.sb_song_add.restype = ctypes.c_int
    lib.sb_song_fx.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lib.sb_song_fx.restype = ctypes.c_int
    lib.sb_song_play.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
    lib.sb_song_play.restype = None
    lib.sb_song_pos.argtypes = []
    lib.sb_song_pos.restype = ctypes.c_int
    lib.sb_deck_clear.argtypes = [ctypes.c_int]
    lib.sb_deck_clear.restype = None
    lib.sb_deck_add.argtypes = [ctypes.c_int, ctypes.c_uint, ctypes.c_int, ctypes.c_uint, ctypes.c_int]
    lib.sb_deck_add.restype = ctypes.c_int
    lib.sb_deck_set.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lib.sb_deck_set.restype = None
    lib.sb_deck_play.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
    lib.sb_deck_play.restype = None
    lib.sb_deck_pos.argtypes = [ctypes.c_int]
    lib.sb_deck_pos.restype = ctypes.c_int
    lib.sb_metro.argtypes = [ctypes.c_int, ctypes.c_int]
    lib.sb_clean.argtypes = [ctypes.c_int]
    lib.sb_clean.restype = None
    lib.sb_clean(0 if os.environ.get("SBX_CLEAN") == "0" else 1)   # clean master stage; tests that compare bits turn it off
    lib.sb_metro.restype = None
    lib.sb_metro_beat.argtypes = []
    lib.sb_metro_beat.restype = ctypes.c_int
    lib.sb_rec_start.restype = None
    for f in ("sb_rec_stop", "sb_rec_len", "sb_rec_on", "sb_peak"):
        getattr(lib, f).argtypes = []
        getattr(lib, f).restype = ctypes.c_int
    return lib


def load_settings():
    for p in ("/roms/synthbox/settings.json", os.path.join(HERE, "settings.json")):
        if os.path.exists(p):
            try:
                with open(p) as f:
                    return json.load(f)
            except (OSError, ValueError):
                pass
    return {}


def load_buttons():
    cfg = json.loads(json.dumps(DEFAULT_BUTTONS))
    path = buttons_path()
    if path:
        try:
            with open(path) as f:
                user = json.load(f)
            cfg.update(user)
        except (OSError, ValueError):
            pass
    return cfg


def tone(freq, ms, kind):
    n = int(RATE * ms / 1000)
    out = array.array("h", bytes(2 * n))
    for k in range(n):
        t = k / RATE
        env = 1.0 - k / n
        if kind == "saw":
            v = 2.0 * ((t * freq) % 1.0) - 1.0
        elif kind == "square":
            v = 1.0 if math.sin(2 * math.pi * freq * t) >= 0 else -1.0
        else:
            v = math.sin(2 * math.pi * freq * t)
        out[k] = int(v * env * 11000)
    return out


def builtin_sounds():
    kinds = ["sine", "saw", "square", "saw"]
    base = [110, 146.83, 196, 261.63, 329.63, 440]
    return [tone(base[b] * (1 + p * 0.25), 300, kinds[p]) for b in range(BANKS) for p in range(PADS)]


def read_wav(path):
    with wave.open(path, "rb") as w:
        ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width == 2:
        data = array.array("h")
        data.frombytes(raw[: len(raw) // 2 * 2])
        if sys.byteorder == "big":
            data.byteswap()
    elif width == 1:
        data = array.array("h", ((b - 128) << 8 for b in raw))
    else:
        return None
    if ch > 1:
        data = array.array("h", (sum(data[k:k + ch]) // ch for k in range(0, len(data) - ch + 1, ch)))
    if rate != RATE and rate > 0:
        step = rate / RATE
        m = int(len(data) / step)
        data = array.array("h", (data[int(k * step)] for k in range(m)))
    return data


LOADED_FILES = []
SAMPLE_DIRS = [os.path.expanduser("~/synthbox/samples"), "/roms/synthbox/samples"]
LIBRARY_DIRS = ["/roms/synthbox/library", os.path.expanduser("~/synthbox/library")]
KIT_FILES = ["/roms/synthbox/kit.json"]
LINK_DIR = "/roms/synthbox/link"           # Synthbox Link: hand-over between this app and Synthbox VHS
VHS_APPS = ["/roms/synthbox-vhs/vhs.py"]
SONG_DIRS = ["/roms/synthbox/songs", os.path.expanduser("~/synthbox/songs"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "songs")]
TRIM_FILES = ["/roms/synthbox/trims.json"]
MIN_TRIM = RATE // 20          # shortest allowed sample: 50 ms
FADE = 64                      # samples of fade at trimmed edges, avoids clicks


def load_sounds():
    del LOADED_FILES[:]
    for d in SAMPLE_DIRS:
        if os.path.isdir(d):
            files = sorted(f for f in os.listdir(d) if f.lower().endswith(".wav"))
            if files:
                out, names = [], []
                for name in files[: BANKS * PADS]:
                    try:
                        out.append(read_wav(os.path.join(d, name)))
                    except (OSError, wave.Error, EOFError):
                        out.append(None)
                    names.append(clean_name(name))
                    LOADED_FILES.append(name)
                out += [None] * (BANKS * PADS - len(out))
                names += ["EMPTY"] * (BANKS * PADS - len(names))
                return out, names
    names = ["TONE %d %s" % (b + 1, PAD_ORDER[p]) for b in range(BANKS) for p in range(PADS)]
    return builtin_sounds(), names


def clean_name(fname):
    base = os.path.splitext(fname)[0].replace("_", " ").replace("-", " ").upper().strip()
    head = base.split(" ", 1)
    if len(head) == 2 and head[0].isdigit():
        base = head[1]
    base = re.sub(r"\b([A-G])S(\d)\b", r"\1#\2", base)
    return "".join(c if c in FONT else " " for c in base).strip() or "SAMPLE"


def mix_color(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))


class App:
    def __init__(self, sdl, learn):
        self.sdl = sdl
        self.learn = learn
        self.cfg = load_buttons()
        self.pad_by_button = {}
        for name, num in self.cfg.get("pads", {}).items():
            if name in PAD_ORDER:
                self.pad_by_button[int(num)] = PAD_ORDER.index(name)
        step("synthbox %s, python %s" % (VERSION, platform.python_version()))
        step("loading samples")
        sounds, self.names = ([], []) if learn else load_sounds()
        step("samples loaded: %d" % sum(1 for x in sounds if x is not None))
        self.sounds = []
        for snd in sounds:
            if snd is None:
                self.sounds.append(None)
                continue
            if sys.byteorder == "big":
                snd = array.array("h", snd)
                snd.byteswap()
            self.sounds.append(snd.tobytes())
        self.files = list(LOADED_FILES) + [None] * (BANKS * PADS - len(LOADED_FILES))
        if not learn:
            self.load_kit()
        self.trims = {}
        self.load_trims()
        self.play = [self.build_play(k) for k in range(len(self.sounds))]
        self.held_dir = None
        self.held_t0 = 0
        self.held_last = 0
        self.trims_changed = 0
        self.octave = 0
        self.sounding = []          # (midi note, ticks when it ends)
        self.last_note = None
        self.root_cache = {}
        self.metro_on = False
        self.bpm = 120
        self.taps = []
        self.metro_beat_seen = 0
        self.metro_beat_seen_ui = 0
        self.beat_t = -1000
        self.beat_accent = False
        self.metro_clock = 0        # python mixer only
        self.click = None
        self.state_changed = 0
        self.fx = 0
        self.fx_knobs = {k: list(v) for k, v in FX_DEFAULTS.items()}
        self.lib_root = next((d for d in LIBRARY_DIRS if os.path.isdir(d)), None)
        self.lib_folders = sorted(f for f in os.listdir(self.lib_root)
                                  if os.path.isdir(os.path.join(self.lib_root, f))) if self.lib_root else []
        if not learn and self.start_dir():
            self.lib_folders.insert(0, START_FOLDER)
        if not learn and self.rec_dir():
            self.lib_folders.insert(0, REC_FOLDER)
        self.lib_cache = {}
        self.lib_level = 0          # 0 folders, 1 sounds
        self.lib_fi = 0
        self.lib_si = 0
        self.lib_glow_t0 = 0
        self.lib_wave = None        # (path, bytes) of the highlighted sound
        self.lib_note = ""
        self.preview_buf = None
        self.song_folders = []
        self.songs = self.find_songs()
        self.song_i = 0
        self.song_fi = 0
        self.song_view = "folders"
        self.decks = [{"song_i": -1, "song": None, "vol": 80, "filt": 0, "bpm": 120, "play": False, "seen": -2} for _ in range(2)]
        self.deck_bufs = [{}, {}]
        self.xfade = 50
        self.mix_row = 0
        self.song = None            # the loaded Song
        self.song_loaded = -1
        self.song_play = False
        self.song_from = 0
        self.song_seen = -2
        self.song_hits = {}         # slot -> (ticks, midi or None) for lighting the pad map
        self.song_err = ""
        self.seq_on = False
        self.seq_bank = 0
        self.seq_masks = [0] * PADS
        self.seq_len = 16
        self.seq_len_edit = False
        self.seq_cursor = 0
        self.seq_seen = -1
        self.load_state()
        settings = load_settings()
        try:
            self.queue_bytes = max(256, min(8192, int(settings.get("buffer", QUEUE_TARGET)))) * 2
        except (TypeError, ValueError):
            self.queue_bytes = QUEUE_TARGET * 2
        self.silence = bytes(CHUNK * 2)
        self.dirty = True
        self.batches = []
        self.text_cache = {}
        self.bank = 0
        self.page = 0
        self.selected = 0
        self.row = 0
        self.recording = False
        self.rec_buf = None
        self.rec_chunks = []
        self.rec_samples = 0
        self.rec_t0 = 0
        self.rec_drawn = 0
        self.saving = False
        self.saver = None
        self.last_saved = ""
        self.rec_files = []
        self.errors = 0
        self.last_out = b""
        self.was_playing = False
        self.wave_cache = {}
        self.volume = 0.8
        self.flash = [0] * (BANKS * PADS)
        self.tape_marks = []
        self.tape_seen = [0] * (BANKS * PADS)
        self.tape_song_seen = {}
        self.tape_keys_seen = set()
        self.tape_style = 0
        self.tape_glitch = 0
        self.tape_sec = -1
        self.tape_t0 = 0
        self.voices = []
        self.held = set()
        self.held_since = 0
        self.last_raw = "NONE"
        self.running = True
        self.step = 0
        self.learned = {"pads": {}}
        self.steps = list(LEARN_STEPS)
        self.partial = False
        self.relearn_reason = ""
        self.axis_state = {}
        if not learn:
            saved = self.saved_buttons()
            missing = self.missing_steps()
            clash = self.clashes(saved) if saved else []
            if not os.path.exists(CARD_BUTTONS) and os.path.isdir(os.path.dirname(CARD_BUTTONS)):
                # no buttons learned on this card yet: learn them all, then start
                self.learn = True
                self.partial = True
                self.steps = list(LEARN_STEPS)
                self.learned = {"pads": {}}
                self.relearn_reason = "FIRST START, PRESS EACH BUTTON"
            elif clash:
                # two actions share one button (e.g. R2 and START): learn everything again
                step("buttons overlap: %s" % ", ".join(clash))
                self.learn = True
                self.partial = True
                self.steps = list(LEARN_STEPS)
                self.learned = {"pads": {}}
                self.relearn_reason = "BUTTONS OVERLAP, LEARN AGAIN"
            elif missing:
                # buttons.json from an older version: ask only for the new buttons, then carry on
                self.learn = True
                self.partial = True
                self.steps = missing
                self.learned = json.loads(json.dumps(saved or {}))
                self.learned.setdefault("pads", {})
                self.relearn_reason = "NEW BUTTON FOR THIS VERSION"
        self.done_at = 0
        self.rect = SDLRect()

        step("SDL_Init")
        if sdl.SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_JOYSTICK) != 0:
            raise RuntimeError("SDL_Init: %s" % sdl.SDL_GetError())
        step("create window")
        self.win = sdl.SDL_CreateWindow(b"Synthbox", 0, 0, W, H, SDL_WINDOW_FULLSCREEN_DESKTOP)
        if not self.win:
            raise RuntimeError("SDL_CreateWindow: %s" % sdl.SDL_GetError())
        step("create renderer")
        self.ren = sdl.SDL_CreateRenderer(self.win, -1, 0)
        if not self.ren:
            raise RuntimeError("SDL_CreateRenderer: %s" % sdl.SDL_GetError())
        sdl.SDL_RenderSetLogicalSize(self.ren, W, H)
        sdl.SDL_ShowCursor(0)
        # show something right away, so a later hang is never a blank screen
        sdl.SDL_SetRenderDrawColor(self.ren, BG[0], BG[1], BG[2], 255)
        sdl.SDL_RenderClear(self.ren)
        self.poster = None
        try:
            self.splash_ms = int(float(settings.get("splash_seconds", SPLASH_SECONDS)) * 1000)
        except (TypeError, ValueError):
            self.splash_ms = int(SPLASH_SECONDS * 1000)
        try:
            with open(os.path.join(LINK_DIR, "handoff.json")) as f:
                if json.load(f).get("to") == "synthbox":
                    self.splash_ms = 0          # back from VHS: no boot poster again
        except (OSError, ValueError, AttributeError):
            pass
        if not learn and self.splash_ms > 0:
            self.load_poster()
        if self.poster:
            self.poster_t0 = sdl.SDL_GetTicks()
            sdl.SDL_RenderCopy(self.ren, self.poster, None, None)
        else:
            self.emblem(W // 2, 180, 90)
            label = "SYNTHBOX/CORE-3  STARTING"
            self.text(label, (W - self.text_w(label, 3)) // 2, 300, ACID, 3)
        self.flush()
        sdl.SDL_RenderPresent(self.ren)
        step("first frame shown, joysticks: %d" % sdl.SDL_NumJoysticks())
        for k in range(sdl.SDL_NumJoysticks()):
            sdl.SDL_JoystickOpen(k)

        self.engine = None
        self.engine_bufs = []
        self.draw_ms = 0
        self.dev = 0
        try:
            latency = max(64, min(4096, int(settings.get("latency", 256))))
        except (TypeError, ValueError):
            latency = 256
        self.latency = latency
        step("opening audio")
        engine = load_engine() if str(settings.get("engine", "c")).lower() == "c" and not learn else None
        if engine is not None:
            want, have = SDLAudioSpec(), SDLAudioSpec()
            want.freq, want.format, want.channels, want.samples = RATE, AUDIO_S16LSB, 1, latency
            want.callback = ctypes.cast(engine.sb_callback, ctypes.c_void_p).value
            # allowed_changes 0: SDL converts for us, so the engine always gets 22050 Hz mono s16
            self.dev = sdl.SDL_OpenAudioDevice(None, 0, ctypes.byref(want), ctypes.byref(have), 0)
            if self.dev:
                self.engine = engine
                self.engine_bufs = {}
                for k in range(len(self.play)):
                    self.engine_load(k)
                engine.sb_set_volume(int(self.volume * 256))
                self.apply_fx()
                self.apply_seq()
                sdl.SDL_PauseAudioDevice(self.dev, 0)
        if self.engine is not None:
            step("audio: C engine, latency %d" % latency)
        if not self.dev:
            step("audio: python queue")
            want, have = SDLAudioSpec(), SDLAudioSpec()
            want.freq, want.format, want.channels, want.samples = RATE, AUDIO_S16LSB, 1, 1024
            self.dev = sdl.SDL_OpenAudioDevice(None, 0, ctypes.byref(want), ctypes.byref(have), 0)
            if self.dev:
                sdl.SDL_PauseAudioDevice(self.dev, 0)

    # audio
    def trigger(self, pad):
        if self.page == LIB_PAGE and not self.learn:
            # Y X A B pick the target pad in the target bank, and you hear what it holds now
            self.bank = self.selected // PADS
            self.lib_note = ""
        if self.page == SEQ_PAGE and not self.learn:
            if self.seq_len_edit:
                self.seq_len_edit = False
                self.dirty = True
                return
            self.seq_toggle(pad)
            return
        if self.page == KEYS_PAGE and not self.learn:
            self.play_note({0: 4, 3: 5, 2: 6, 1: 7}[pad])
            return
        idx = self.bank * PADS + pad
        self.flash[idx] = 3
        self.row = pad
        self.selected = idx
        self.dirty = True
        data = self.play[idx] if idx < len(self.play) else None
        if data is None or not self.dev:
            return
        if self.engine is not None:
            self.sdl.SDL_LockAudioDevice(self.dev)
            self.engine.sb_trigger(idx)
            self.sdl.SDL_UnlockAudioDevice(self.dev)
            return
        self.voices = [v for v in self.voices if v[0] is not data]
        self.voices.append([data, 0])
        if len(self.voices) > MAX_VOICES:
            self.voices.pop(0)

    def mix_chunk(self):
        n = CHUNK * 2
        alive = []
        if audioop is not None:
            acc = self.silence
            for v in self.voices:
                data, pos = v
                seg = data[pos:pos + n]
                if len(seg) < n:
                    seg += self.silence[: n - len(seg)]
                acc = audioop.add(acc, seg, 2)
                v[1] = pos + n
                if v[1] < len(data):
                    alive.append(v)
            self.voices = alive
            if self.volume != 1.0:
                acc = audioop.mul(acc, 2, self.volume)
            self.last_out = acc
            return acc
        acc = [0] * CHUNK
        for v in self.voices:
            data, pos = v
            seg = array.array("h")
            seg.frombytes(data[pos:pos + n])
            for k, x in enumerate(seg):
                acc[k] += x
            v[1] = pos + n
            if v[1] < len(data):
                alive.append(v)
        self.voices = alive
        vol = self.volume
        out = array.array("h", (max(-32768, min(32767, int(a * vol))) for a in acc)).tobytes()
        self.last_out = out
        return out

    def pump_audio(self):
        if not self.dev or self.engine is not None:
            return
        while self.sdl.SDL_GetQueuedAudioSize(self.dev) < self.queue_bytes:
            buf = self.silence if not self.voices else self.mix_chunk()
            if self.recording and self.engine is None:
                if self.rec_samples < MAX_REC_SEC * RATE:
                    self.rec_chunks.append(buf)
                    self.rec_samples += len(buf) // 2
                else:
                    self.stop_rec()
            buf = self.add_clicks(buf)
            self.sdl.SDL_QueueAudio(self.dev, buf, len(buf))

    # piano
    def root_of(self, idx):
        """detected MIDI note of the pad's (trimmed) sample, or None for drums and noise"""
        if idx in self.root_cache:
            return self.root_cache[idx]
        root = None
        if self.engine is not None and idx < len(self.play) and self.play[idx]:
            period = self.engine.sb_detect_period(idx) / 100.0
            if period > 0:
                root = 69 + 12 * math.log2(RATE / period / 440.0)
        self.root_cache[idx] = root
        return root

    @staticmethod
    def note_name(midi):
        m = int(round(midi))
        return "%s%d" % (NOTE_NAMES[m % 12], m // 12 - 1)

    def play_note(self, degree):
        idx = self.selected
        data = self.play[idx] if idx < len(self.play) else None
        midi = 60 + 12 * self.octave + SCALE[degree]
        self.last_note = midi
        self.dirty = True
        now = self.sdl.SDL_GetTicks()
        if not data or not self.dev:
            self.sounding.append((midi, now + 150))
            return
        root = self.root_of(idx)
        rate = 2 ** ((midi - (root if root is not None else 60.0)) / 12.0)
        rate = max(1 / 64.0, min(16.0, rate))
        self.sounding.append((midi, now + int(len(data) / 2 / RATE / rate * 1000)))
        self.sounding = self.sounding[-16:]
        if self.engine is not None:
            self.sdl.SDL_LockAudioDevice(self.dev)
            self.engine.sb_trigger_rate(idx, int(65536 * rate))
            self.sdl.SDL_UnlockAudioDevice(self.dev)
        elif audioop is not None:
            pitched = audioop.ratecv(data, 2, 1, max(1, int(RATE * rate)), RATE, None)[0]
            self.voices.append([pitched, 0])
            if len(self.voices) > MAX_VOICES:
                self.voices.pop(0)

    # metronome
    def state_path(self):
        for p in STATE_FILES:
            if os.path.isdir(os.path.dirname(p)):
                return p
        return os.path.join(HERE, "state.json")

    def load_state(self):
        try:
            with open(self.state_path()) as f:
                st = json.load(f)
            self.bpm = max(30, min(300, int(st.get("bpm", 120))))
            self.fx = max(0, min(len(FX_LIST) - 1, int(st.get("fx", 0))))
            seq = dict(st.get("seq", {}))
            self.seq_bank = max(0, min(BANKS - 1, int(seq.get("bank", 0))))
            self.seq_len = max(1, min(SEQ_MAX, int(seq.get("len", 16))))
            masks = [int(m) & ((1 << SEQ_MAX) - 1) for m in list(seq.get("masks", []))[:PADS]]
            self.seq_masks = masks + [0] * (PADS - len(masks))
            for name, knobs in dict(st.get("fx_knobs", {})).items():
                if name in self.fx_knobs:
                    self.fx_knobs[name] = [max(0, min(100, int(knobs[0]))), max(0, min(100, int(knobs[1])))]
        except (OSError, ValueError, TypeError, IndexError, AttributeError):
            pass

    def save_state(self):
        try:
            tmp = self.state_path() + ".part"
            with open(tmp, "w") as f:
                json.dump({"bpm": self.bpm, "fx": self.fx, "fx_knobs": self.fx_knobs,
                           "seq": {"bank": self.seq_bank, "len": self.seq_len, "masks": self.seq_masks}}, f)
            os.replace(tmp, self.state_path())
        except OSError as e:
            step("state not saved: %s" % e)

    def set_metro(self, on=None, bpm=None):
        if on is not None:
            self.metro_on = on
            if on:
                self.metro_clock = 0
                self.metro_beat_seen = 0
        if bpm is not None:
            self.bpm = max(30, min(300, int(bpm)))
            self.state_changed = self.sdl.SDL_GetTicks()
        if self.engine is not None:
            self.engine.sb_metro(1 if self.metro_on else 0, self.bpm)
            self.apply_fx()
            self.apply_seq()
        self.dirty = True

    # sound library
    def kit_path(self):
        return KIT_FILES[0]

    def load_kit(self):
        try:
            with open(self.kit_path()) as f:
                kit = json.load(f)
        except (OSError, ValueError):
            return
        for key, rel in dict(kit).items():
            try:
                idx = int(key)
                path = self.lib_abspath(rel)
                data = read_wav(path) if path else None
            except (OSError, ValueError, TypeError, wave.Error, EOFError):
                continue
            if data is None or not 0 <= idx < len(self.sounds):
                continue
            if sys.byteorder == "big":
                data.byteswap()
            self.sounds[idx] = data.tobytes()[:RATE * 2 * LIB_MAX_SEC]
            self.names[idx] = clean_name(os.path.basename(rel))
            self.files[idx] = "lib/" + rel

    def lib_abspath(self, rel):
        """library paths are relative to the library folder; REC/<file> means your recordings folder"""
        rel = str(rel)
        if rel.startswith("REC/"):
            d = self.rec_dir()
            return os.path.join(d, rel[4:]) if d else None
        if rel.startswith("START/"):
            d = self.start_dir()
            return os.path.join(d, rel[6:]) if d else None
        root = getattr(self, "lib_root", None) or next((d for d in LIBRARY_DIRS if os.path.isdir(d)), None)
        return os.path.join(root, rel) if root else None

    def start_dir(self):
        return next((d for d in SAMPLE_DIRS if os.path.isdir(d)), None)

    def lib_sounds(self, fi):
        if not self.lib_folders:
            return []
        folder = self.lib_folders[fi]
        if folder == START_FOLDER:
            d = self.start_dir()
            try:
                return sorted(f for f in os.listdir(d) if f.lower().endswith(".wav")) if d else []
            except OSError:
                return []
        if folder == REC_FOLDER:                       # never cached: new takes appear right away
            d = self.rec_dir()
            try:
                return sorted((f for f in os.listdir(d) if f.lower().endswith(".wav")), reverse=True) if d else []
            except OSError:
                return []
        if folder not in self.lib_cache:
            try:
                names = sorted(f for f in os.listdir(os.path.join(self.lib_root, folder)) if f.lower().endswith(".wav"))
            except OSError:
                names = []
            self.lib_cache[folder] = names
        return self.lib_cache[folder]

    def lib_rel(self):
        names = self.lib_sounds(self.lib_fi)
        if not names:
            return None
        folder = self.lib_folders[self.lib_fi]
        name = names[self.lib_si % len(names)]
        if folder == START_FOLDER:
            return "START/" + name
        return "REC/" + name if folder == REC_FOLDER else os.path.join(folder, name)

    def lib_read(self, rel):
        if self.lib_wave and self.lib_wave[0] == rel:
            return self.lib_wave[1]
        try:
            path = self.lib_abspath(rel)
            data = read_wav(path) if path else None
        except (OSError, wave.Error, EOFError):
            data = None
        if data is not None and sys.byteorder == "big":
            data.byteswap()
        raw = data.tobytes()[:RATE * 2 * LIB_MAX_SEC] if data is not None else None
        self.lib_wave = (rel, raw)
        return raw

    def lib_preview(self):
        rel = self.lib_rel()
        data = self.lib_read(rel) if rel else None
        if not data or not self.dev:
            return
        if self.engine is not None:
            buf = (ctypes.c_int16 * (len(data) // 2)).from_buffer_copy(data)
            self.sdl.SDL_LockAudioDevice(self.dev)
            self.engine.sb_load(PREVIEW_SLOT, buf, len(buf))
            self.preview_buf = buf
            self.engine.sb_trigger(PREVIEW_SLOT)
            self.sdl.SDL_UnlockAudioDevice(self.dev)
        else:
            self.voices.append([data, 0])
            if len(self.voices) > MAX_VOICES:
                self.voices.pop(0)

    def lib_move(self, dy):
        if self.lib_level == 0:
            if self.lib_folders:
                self.lib_fi = (self.lib_fi + dy) % len(self.lib_folders)
                self.lib_si = 0
        else:
            n = len(self.lib_sounds(self.lib_fi))
            if n:
                self.lib_si = (self.lib_si + dy) % n
                self.lib_preview()
        self.lib_glow_t0 = self.sdl.SDL_GetTicks()
        self.dirty = True

    def lib_open(self, level):
        if level == 1 and not self.lib_sounds(self.lib_fi):
            return
        self.lib_level = level
        self.lib_glow_t0 = self.sdl.SDL_GetTicks()
        if level == 1:
            self.lib_preview()
        self.dirty = True

    def lib_assign(self):
        """A on a sound: put it on the target pad (the pad picked on PADS, or with L2/R2 here)"""
        rel = self.lib_rel()
        data = self.lib_read(rel) if rel else None
        if not data:
            return
        idx = self.selected
        self.sounds[idx] = data
        self.names[idx] = clean_name(os.path.basename(rel))
        self.files[idx] = "lib/" + rel
        self.trims.pop(idx, None)
        self.root_cache.pop(idx, None)
        self.play[idx] = self.build_play(idx)
        self.engine_load(idx)
        try:
            with open(self.kit_path()) as f:
                kit = json.load(f)
        except (OSError, ValueError):
            kit = {}
        kit[str(idx)] = rel
        try:
            with open(self.kit_path() + ".part", "w") as f:
                json.dump(kit, f, indent=1)
            os.replace(self.kit_path() + ".part", self.kit_path())
        except OSError as e:
            step("kit not saved: %s" % e)
        self.lib_note = "LOADED"
        self.flash[idx] = 6
        self.dirty = True

    # step sequencer
    def apply_seq(self):
        if self.engine is None:
            return
        for t in range(PADS):
            self.engine.sb_seq_track(t, self.seq_bank * PADS + t, self.seq_masks[t])
        self.engine.sb_seq_len(self.seq_len)
        self.engine.sb_seq(1 if self.seq_on else 0, self.bpm)

    def seq_changed(self):
        self.apply_seq()
        self.state_changed = self.sdl.SDL_GetTicks()
        self.dirty = True

    def seq_toggle(self, track):
        self.seq_masks[track] ^= 1 << self.seq_cursor
        if not self.seq_on and self.seq_masks[track] >> self.seq_cursor & 1 and self.engine is not None:
            self.engine.sb_trigger(self.seq_bank * PADS + track)      # hear the step you set
        self.seq_changed()

    def seq_set_len(self, n):
        """pattern length 1..64; steps past the end are kept for when it grows again"""
        self.seq_len = max(1, min(SEQ_MAX, n))
        self.seq_cursor = min(self.seq_cursor, self.seq_len - 1)
        self.seq_changed()

    def seq_views(self):
        return (self.seq_len + SEQ_VIEW - 1) // SEQ_VIEW

    def seq_next_view(self):
        """L2 on SEQ: next sub-view (1-16, 17-32, 33-36), the cursor keeps its column"""
        view = (self.seq_cursor // SEQ_VIEW + 1) % self.seq_views()
        col = self.seq_cursor % SEQ_VIEW
        self.seq_cursor = min(view * SEQ_VIEW + col, self.seq_len - 1)
        self.dirty = True

    def seq_play(self, on=None):
        self.seq_on = (not self.seq_on) if on is None else on
        self.seq_seen = -1
        self.seq_changed()

    def seq_step(self):
        return self.engine.sb_seq_step() if self.engine is not None else -1

    # master effect
    def fx_values(self):
        name = FX_LIST[self.fx][0]
        return self.fx_knobs.get(name, [0, 0])

    def apply_fx(self):
        if self.engine is not None:
            c1, c2 = self.fx_values()
            self.engine.sb_fx(self.fx, c1, c2, self.bpm)

    def set_fx(self, fx=None, d1=0, d2=0):
        if fx is not None:
            self.fx = fx % len(FX_LIST)
        name = FX_LIST[self.fx][0]
        if name in self.fx_knobs and (d1 or d2):
            k = self.fx_knobs[name]
            k[0] = max(0, min(100, k[0] + d1))
            k[1] = max(0, min(100, k[1] + d2))
        self.apply_fx()
        self.state_changed = self.sdl.SDL_GetTicks()
        self.dirty = True

    def knob_text(self, which):
        name, l1, l2 = FX_LIST[self.fx]
        c1, c2 = self.fx_values()
        if which == 2 and name == "DELAY":
            return DELAY_TIMES[min(3, int(c2 / 100.0 * 3.999))]
        if which == 1:
            if name == "TREMOLO":
                return ["1/4", "1/8", "1/16", "1/8T"][min(3, int(c1 / 100.0 * 3.999))]
            if name == "SLICER":
                return "P%d" % (1 + min(7, int(c1 / 100.0 * 7.999)))
            if name == "PITCH":
                semi = int(round(c1 / 100.0 * 24)) - 12
                return "%+d" % semi if semi else "0"
            if name == "RING MOD":
                return "%dHZ" % int(20 * 2 ** (c1 / 100.0 * 7))
            if name == "CRUSHER":
                return "%dBIT" % max(1, int(round(15 - c1 / 100.0 * 14)) + 1)
            if name == "TAPE ECHO":
                return "%dMS" % int(60 + 540 * c1 / 100.0)
        return "%03d" % (c1 if which == 1 else c2)

    def tap_tempo(self):
        now = self.sdl.SDL_GetTicks()
        self.taps = [t for t in self.taps if now - t < 2500] + [now]
        if len(self.taps) >= 2:
            gaps = [self.taps[k + 1] - self.taps[k] for k in range(max(0, len(self.taps) - 5), len(self.taps) - 1)]
            self.set_metro(bpm=round(60000.0 / (sum(gaps) / len(gaps))))
        self.dirty = True

    def make_click(self, accent):
        freq = 1760 if accent else 1320
        n = RATE * 30 // 1000
        amp = 9 if accent else 6
        return array.array("h", (int(32767 * math.sin(2 * math.pi * freq * k / RATE) * (1 - k / n) * amp / 16) for k in range(n)))

    def add_clicks(self, buf):
        """python mixer: put metronome clicks into an output chunk (after it was recorded)"""
        if not self.metro_on:
            return buf
        out = array.array("h")
        out.frombytes(buf)
        period = RATE * 60 // self.bpm
        for k in range(len(out)):
            if self.metro_clock % period == 0:
                self.click = [self.make_click(self.metro_beat_seen % 4 == 0), 0]
                self.metro_beat_seen += 1
            self.metro_clock += 1
            if self.click is not None:
                c, pos = self.click
                out[k] = max(-32768, min(32767, out[k] + c[pos]))
                pos += 1
                self.click = None if pos >= len(c) else [c, pos]
        return out.tobytes()

    def metro_beat(self):
        if self.engine is not None:
            return self.engine.sb_metro_beat()
        return self.metro_beat_seen

    def move(self, dx, dy):
        if self.page == LIB_PAGE and not self.learn:
            if dy:
                self.lib_move(dy)
                now = self.sdl.SDL_GetTicks()
                self.held_dir, self.held_t0, self.held_last = (0, dy), now, now
            elif dx > 0:
                if self.lib_level == 0:
                    self.lib_open(1)
                else:
                    self.lib_assign()                      # right on a sound: put it on the target pad
            elif dx < 0:
                self.lib_open(0)
            return
        if self.page == SONG_PAGE and not self.learn:
            self.song_move(dx, dy)
            return
        if self.page == MIX_PAGE and not self.learn:
            self.mix_move(dx, dy)
            return
        if self.page == SEQ_PAGE and not self.learn and self.seq_len_edit:
            if dx:
                self.seq_set_len(self.seq_len + dx)
                now = self.sdl.SDL_GetTicks()
                self.held_dir, self.held_t0, self.held_last = (dx, 0), now, now
            elif dy:
                self.seq_len_edit = False                  # down (or up) closes the length setting
                self.dirty = True
            return
        if self.page == SEQ_PAGE and not self.learn:
            if dx:
                self.seq_cursor = (self.seq_cursor + dx) % self.seq_len
                now = self.sdl.SDL_GetTicks()
                self.held_dir, self.held_t0, self.held_last = (dx, 0), now, now
                self.dirty = True
            elif dy < 0:
                self.seq_play()
            elif dy > 0:                                   # open the length setting
                self.seq_len_edit = True
                self.dirty = True
            return
        if self.page == FX_PAGE and not self.learn:
            if dy:
                self.set_fx(fx=self.fx + dy)
            elif dx:
                self.set_fx(d1=2 * dx)
                now = self.sdl.SDL_GetTicks()
                self.held_dir, self.held_t0, self.held_last = (dx, 0), now, now
            return
        if self.page == KEYS_PAGE and not self.learn:
            degree = {(-1, 0): 0, (0, 1): 1, (1, 0): 2, (0, -1): 3}.get((dx, dy))
            if degree is not None:
                self.play_note(degree)
            return
        if self.page == REC_PAGE and not self.learn:
            if dy < 0:
                self.set_metro(on=not self.metro_on)
            elif dy > 0:
                self.tap_tempo()
            elif dx:
                self.set_metro(bpm=self.bpm + dx)
                now = self.sdl.SDL_GetTicks()
                self.held_dir, self.held_t0, self.held_last = (dx, 0), now, now
            return
        if self.page == 1 and not self.learn:
            self.nudge_trim(dx, dy)
            now = self.sdl.SDL_GetTicks()
            self.held_dir, self.held_t0, self.held_last = (dx, dy), now, now
            return
        self.bank = (self.bank + dx) % BANKS
        self.row = (self.row + dy) % PADS
        self.selected = self.bank * PADS + self.row
        self.dirty = True

    # recording
    def rec_dir(self):
        for d in REC_DIRS:
            parent = os.path.dirname(d)
            if os.path.isdir(parent):
                try:
                    os.makedirs(d, exist_ok=True)
                    return d
                except OSError:
                    continue
        return None

    def toggle_rec(self):
        if self.recording:
            self.stop_rec()
        elif not self.saving:
            self.start_rec()
        self.dirty = True

    def start_rec(self):
        if not self.dev or self.rec_dir() is None:
            self.last_saved = "NO PLACE TO SAVE"
            return
        if self.engine is not None:
            self.rec_buf = (ctypes.c_int16 * (MAX_REC_SEC * RATE))()
            self.sdl.SDL_LockAudioDevice(self.dev)
            self.engine.sb_rec_start(self.rec_buf, len(self.rec_buf))
            self.sdl.SDL_UnlockAudioDevice(self.dev)
        else:
            self.rec_chunks = []
            self.rec_samples = 0
        self.recording = True
        self.rec_t0 = self.sdl.SDL_GetTicks()
        step("recording started")

    def rec_seconds(self):
        if not self.recording:
            return 0.0
        if self.engine is not None:
            return self.engine.sb_rec_len() / RATE
        return self.rec_samples / RATE

    def stop_rec(self):
        if not self.recording:
            return
        self.recording = False
        if self.engine is not None:
            self.sdl.SDL_LockAudioDevice(self.dev)
            n = self.engine.sb_rec_stop()
            self.sdl.SDL_UnlockAudioDevice(self.dev)
            data = ctypes.string_at(ctypes.addressof(self.rec_buf), n * 2)
            self.rec_buf = None
        else:
            data = b"".join(self.rec_chunks)
            self.rec_chunks = []
        if not data:
            return
        self.saving = True
        self.saver = threading.Thread(target=self.save_wav, args=(data,), daemon=True)
        self.saver.start()

    def save_wav(self, data):
        try:
            d = self.rec_dir()
            k = 1
            while os.path.exists(os.path.join(d, "rec_%04d.wav" % k)):
                k += 1
            path = os.path.join(d, "rec_%04d.wav" % k)
            with wave.open(path + ".part", "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(RATE)
                w.writeframes(data)
            os.replace(path + ".part", path)
            self.last_saved = "REC %04d SAVED" % k
            step("saved %s (%.1f s)" % (path, len(data) / 2 / RATE))
        except Exception as e:
            self.last_saved = "SAVE FAILED"
            step("save failed: %s" % e)
        self.saving = False
        self.rec_files = []
        self.dirty = True

    def list_recordings(self):
        if self.rec_files:
            return self.rec_files
        d = self.rec_dir()
        out = []
        if d:
            try:
                names = sorted((f for f in os.listdir(d) if f.lower().endswith(".wav")), reverse=True)
            except OSError:
                names = []
            for f in names[:6]:
                try:
                    size = os.path.getsize(os.path.join(d, f))
                except OSError:
                    continue
                out.append((f, max(0, size - 44) / 2 / RATE, size))
        self.rec_files = out or [("", 0, 0)]
        return self.rec_files

    def level(self):
        if self.engine is not None:
            return self.engine.sb_peak() / 32768
        if self.last_out and self.is_playing() and audioop is not None:
            return audioop.max(self.last_out, 2) / 32768
        return 0.0

    def apply_volume(self):
        if self.engine is not None:
            self.engine.sb_set_volume(int(self.volume * 256))

    def is_playing(self):
        if self.engine is not None:
            return self.engine.sb_active() > 0
        return bool(self.voices)

    def play_fraction(self, idx):
        """0..1 position of the newest voice of this pad within the whole sample, or None"""
        data = self.sounds[idx] if idx < len(self.sounds) else None
        if not data:
            return None
        full = len(data) // 2
        t0, _ = self.trim_of(idx)
        if self.engine is not None:
            pos = self.engine.sb_voice_pos(idx)
            return None if pos < 0 else min(1.0, (t0 + pos) / full)
        for v in self.voices:
            if v[0] is self.play[idx]:
                return min(1.0, (t0 + v[1] // 2) / full)
        return None

    # trimming
    def trim_key(self, idx):
        f = self.files[idx] if idx < len(self.files) else None
        return f if f else "builtin_%02d" % (idx + 1)

    def trim_path(self):
        for p in TRIM_FILES:
            if os.path.isdir(os.path.dirname(p)):
                return p
        return os.path.join(HERE, "trims.json")

    def load_trims(self):
        try:
            with open(self.trim_path()) as f:
                saved = json.load(f)
        except (OSError, ValueError):
            saved = {}
        for k, data in enumerate(self.sounds):
            t = saved.get(self.trim_key(k)) if data else None
            if isinstance(t, list) and len(t) == 2:
                n = len(data) // 2
                a, b = max(0, int(t[0])), min(n, int(t[1]))
                if b - a >= MIN_TRIM:
                    self.trims[k] = [a, b]

    def save_trims(self):
        try:
            with open(self.trim_path()) as f:
                saved = json.load(f)
        except (OSError, ValueError):
            saved = {}
        for k, data in enumerate(self.sounds):
            if not data:
                continue
            a, b = self.trim_of(k)
            if a == 0 and b == len(data) // 2:
                saved.pop(self.trim_key(k), None)
            else:
                saved[self.trim_key(k)] = [a, b]
        try:
            tmp = self.trim_path() + ".part"
            with open(tmp, "w") as f:
                json.dump(saved, f, indent=1, sort_keys=True)
            os.replace(tmp, self.trim_path())
            step("trims saved")
        except OSError as e:
            step("trims not saved: %s" % e)

    def trim_of(self, idx):
        data = self.sounds[idx] if idx < len(self.sounds) else None
        if not data:
            return 0, 0
        return tuple(self.trims.get(idx, (0, len(data) // 2)))

    def build_play(self, idx):
        """the bytes that actually play: the trimmed part with short fades at cut edges"""
        data = self.sounds[idx] if idx < len(self.sounds) else None
        if not data:
            return None
        a, b = self.trim_of(idx)
        if a == 0 and b == len(data) // 2:
            return data
        seg = array.array("h")
        seg.frombytes(data[a * 2:b * 2])
        n = len(seg)
        f = min(FADE, n // 4)
        if a > 0:
            for k in range(f):
                seg[k] = seg[k] * k // f
        if b < len(data) // 2:
            for k in range(f):
                seg[n - 1 - k] = seg[n - 1 - k] * k // f
        return seg.tobytes()

    def engine_load(self, idx):
        if self.engine is None:
            return
        data = self.play[idx] if idx < len(self.play) else None
        buf = (ctypes.c_int16 * (len(data) // 2)).from_buffer_copy(data) if data else None
        self.sdl.SDL_LockAudioDevice(self.dev)
        if buf is not None:
            self.engine.sb_load(idx, buf, len(buf))
        else:
            self.engine.sb_load(idx, None, 0)
        self.sdl.SDL_UnlockAudioDevice(self.dev)
        self.engine_bufs[idx] = buf  # keep it alive while the engine points at it

    def nudge_trim(self, dx, dy, fast=False):
        """D-pad on the WAVE page: left/right move the start, up/down move the end"""
        idx = self.selected
        data = self.sounds[idx] if idx < len(self.sounds) else None
        if not data:
            return
        n = len(data) // 2
        a, b = self.trim_of(idx)
        stp = (RATE // 40) if fast else (RATE // 200)   # 25 ms or 5 ms
        if dx:
            a = max(0, min(b - MIN_TRIM, a + dx * stp))
        if dy:
            b = max(a + MIN_TRIM, min(n, b - dy * stp))   # up = longer, down = shorter
        if a == 0 and b == n:
            self.trims.pop(idx, None)
        else:
            self.trims[idx] = [a, b]
        old = self.play[idx]
        self.root_cache.pop(idx, None)
        self.play[idx] = self.build_play(idx)
        self.voices = [v for v in self.voices if v[0] is not old]
        self.engine_load(idx)
        self.trims_changed = self.sdl.SDL_GetTicks()
        self.dirty = True

    def scope_samples(self):
        if not self.is_playing():
            return None
        if self.engine is not None:
            buf = (ctypes.c_int16 * 512)()
            n = self.engine.sb_scope(buf, 512)
            return list(buf[:n])
        a = array.array("h")
        a.frombytes(self.last_out)
        return a

    def stop_all(self):
        self.voices = []
        if self.engine is not None:
            self.sdl.SDL_LockAudioDevice(self.dev)
            self.engine.sb_stop_all()
            self.sdl.SDL_UnlockAudioDevice(self.dev)
            return
        if self.dev:
            self.sdl.SDL_ClearQueuedAudio(self.dev)

    # input
    def saved_buttons(self):
        path = buttons_path()
        if not path:
            return None
        try:
            with open(path) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    @staticmethod
    def assignments(mapping, skip_key=None):
        """button number -> action name, for every learned action except skip_key"""
        out = {}
        for k, v in mapping.get("pads", {}).items():
            if k != skip_key and isinstance(v, int) and v >= 0:
                out.setdefault(v, []).append(k)
        for k, v in mapping.items():
            if k == "pads" or k == skip_key or not isinstance(v, int) or v < 0:
                continue
            out.setdefault(v, []).append(k.upper())
        return out

    def clashes(self, mapping):
        return ["%s on button %d" % (" and ".join(v), b) for b, v in sorted(self.assignments(mapping).items()) if len(v) > 1]

    def missing_steps(self):
        path = buttons_path()
        if not path:
            return []
        try:
            with open(path) as f:
                saved = json.load(f)
        except (OSError, ValueError):
            return []
        out = []
        for label, key in LEARN_STEPS:
            if key == "pad":
                if label not in saved.get("pads", {}):
                    out.append((label, key))
            elif key not in saved:
                out.append((label, key))
        return out

    def learn_axis(self, code):
        if self.step < len(self.steps) and self.steps[self.step][1] in ("left", "right", "up", "down"):
            self.learned[self.steps[self.step][1]] = code
            self.step += 1
            if self.step >= len(self.steps):
                self.save_learned()

    def learn_record(self, value, is_hat=False):
        if self.step >= len(self.steps):
            return
        label, key = self.steps[self.step]
        if not is_hat:
            taken = self.assignments(self.learned, skip_key=label if key == "pad" else key)
            if value in taken:
                self.last_raw = "BUTTON %d IS ALREADY %s" % (value, taken[value][0])
                return
        if key in ("left", "right", "up", "down"):
            self.learned[key] = -1 if is_hat else value
        elif is_hat:
            return
        elif key == "pad":
            self.learned["pads"][label] = value
        else:
            self.learned[key] = value
        self.step += 1
        if self.step >= len(self.steps):
            self.save_learned()

    def save_learned(self):
        target = CARD_BUTTONS if os.path.isdir(os.path.dirname(CARD_BUTTONS)) else os.path.join(HERE, "buttons.json")
        try:
            with open(target, "w") as f:
                json.dump(self.learned, f, indent=2)
            self.last_raw = "SAVED"
        except OSError:
            self.last_raw = "SAVE FAILED"
        if self.partial:
            # continue straight into the sampler with the completed mapping
            self.cfg = load_buttons()
            self.cfg.update(self.learned)
            self.pad_by_button = {int(n): PAD_ORDER.index(k) for k, n in self.cfg.get("pads", {}).items() if k in PAD_ORDER}
            self.learn = False
            self.partial = False
            self.dirty = True
            return
        self.done_at = self.sdl.SDL_GetTicks()

    def on_button(self, b):
        self.last_raw = "BUTTON %d" % b
        self.dirty = True
        if self.learn:
            self.learn_record(b)
            return
        cfg = self.cfg
        if b in self.pad_by_button and self.page == MIX_PAGE:
            self.mix_pad(self.pad_by_button[b])
        elif b in self.pad_by_button:
            self.trigger(self.pad_by_button[b])
        elif b == cfg.get("l1"):
            self.page = (self.page - 1) % len(PAGES)
        elif b == cfg.get("r1"):
            self.page = (self.page + 1) % len(PAGES)
        elif b in (cfg.get("l2"), cfg.get("r2")) and self.page == LIB_PAGE:
            step_b = -1 if b == cfg.get("l2") else 1       # target bank, same pad row
            self.bank = (self.selected // PADS + step_b) % BANKS
            self.selected = self.bank * PADS + self.selected % PADS
            self.lib_note = ""
            self.dirty = True
        elif b == cfg.get("l2") and self.page == SEQ_PAGE:
            self.seq_next_view()
        elif b == cfg.get("r2") and self.page == SEQ_PAGE:
            self.seq_bank = (self.seq_bank + 1) % BANKS
            self.seq_changed()
        elif b == cfg.get("r2") and self.page == SONG_PAGE:
            self.open_vhs()
        elif b in (cfg.get("l2"), cfg.get("r2")) and self.page == MIX_PAGE:
            self.xfade = max(0, min(100, self.xfade + (-10 if b == cfg.get("l2") else 10)))
            self.deck_apply(0)
            self.deck_apply(1)
        elif b == cfg.get("l2") and self.page == FX_PAGE:
            self.set_fx(d2=-5)
        elif b == cfg.get("r2") and self.page == FX_PAGE:
            self.set_fx(d2=5)
        elif b in (cfg.get("l2"), cfg.get("r2")) and self.page == TAPE_PAGE:
            self.tape_style = (self.tape_style + (1 if b == cfg.get("r2") else -1)) % 3
            self.dirty = True
        elif b == cfg.get("l2") and self.page == KEYS_PAGE:
            self.octave = max(-2, self.octave - 1)
        elif b == cfg.get("r2") and self.page == KEYS_PAGE:
            self.octave = min(2, self.octave + 1)
        elif b == cfg.get("l2"):
            self.volume = max(0.0, round(self.volume - 0.1, 1))
            self.apply_volume()
        elif b == cfg.get("r2"):
            self.volume = min(1.0, round(self.volume + 0.1, 1))
            self.apply_volume()
        elif b == cfg.get("start"):
            step("quit: START (button %d)" % b)
            self.running = False
        elif b == cfg.get("select"):
            self.toggle_rec()
        elif b == cfg.get("right"):
            self.move(1, 0)
        elif b == cfg.get("left"):
            self.move(-1, 0)
        elif b == cfg.get("up"):
            self.move(0, -1)
        elif b == cfg.get("down"):
            self.move(0, 1)

    def on_axis(self, axis, value):
        prev = self.axis_state.get(axis, 0)
        if value <= -AXIS_ON:
            now = -1
        elif value >= AXIS_ON:
            now = 1
        elif abs(value) < AXIS_OFF:
            now = 0
        else:
            now = prev
        self.axis_state[axis] = now
        if now == 0 and prev != 0:
            self.held_dir = None
        if now == prev or now == 0:
            return
        code = "a%d%s" % (axis, "+" if now > 0 else "-")
        self.last_raw = "AXIS %d %s" % (axis, "+" if now > 0 else "-")
        self.dirty = True
        if self.learn:
            self.learn_axis(code)
            return
        cfg = self.cfg
        for key, (dx, dy) in (("left", (-1, 0)), ("right", (1, 0)), ("up", (0, -1)), ("down", (0, 1))):
            if cfg.get(key) == code:
                self.move(dx, dy)
                return
        # not learned as an axis: even axes move sideways, odd axes up/down (D-pad or left stick)
        if axis % 2 == 0:
            self.move(now, 0)
        else:
            self.move(0, now)

    def on_hat(self, value):
        if value == 0:
            self.held_dir = None
            return
        self.last_raw = "HAT %d" % value
        self.dirty = True
        if self.learn:
            if value:
                self.learn_record(value, is_hat=True)
            return
        if value & HAT_RIGHT:
            self.move(1, 0)
        elif value & HAT_LEFT:
            self.move(-1, 0)
        elif value & HAT_UP:
            self.move(0, -1)
        elif value & HAT_DOWN:
            self.move(0, 1)

    def on_key(self, sym):
        if sym in (K_ESC, K_Q):
            self.running = False
            return
        self.last_raw = "KEY %d" % sym
        self.dirty = True
        if self.learn:
            return
        keys = {K_A: 0, K_S: 1, K_Z: 2, K_X: 3}
        if sym in keys:
            self.trigger(keys[sym])
        elif sym == K_RIGHT:
            self.move(1, 0)
        elif sym == K_LEFT:
            self.move(-1, 0)
        elif sym == K_UP:
            self.move(0, -1)
        elif sym == K_DOWN:
            self.move(0, 1)
        elif sym == K_SPACE:
            self.stop_all()
        elif sym == K_R:
            self.toggle_rec()
        elif sym == 0x2C:  # comma: previous page
            self.page = (self.page - 1) % len(PAGES)
        elif sym == 0x2E:  # period: next page
            self.page = (self.page + 1) % len(PAGES)

    def poll(self):
        ev = SDLEvent()
        while self.sdl.SDL_PollEvent(ctypes.byref(ev)):
            raw = bytes(ev.data)
            etype = struct.unpack_from("<I", raw, 0)[0]
            if etype == SDL_QUIT:
                step("quit: the system asked the app to close")
                self.running = False
            elif etype == SDL_JOYBUTTONDOWN:
                b = raw[12]
                if not self.held:
                    self.held_since = self.sdl.SDL_GetTicks()
                self.held.add(b)
                self.on_button(b)
            elif etype == SDL_JOYBUTTONUP:
                self.held.discard(raw[12])
                if raw[12] in (self.cfg.get("left"), self.cfg.get("right"), self.cfg.get("up"), self.cfg.get("down")):
                    self.held_dir = None
            elif etype == SDL_JOYAXISMOTION:
                self.on_axis(raw[12], struct.unpack_from("<h", raw, 16)[0])
            elif etype == SDL_JOYHATMOTION:
                self.on_hat(raw[13])
            elif etype == SDL_KEYDOWN:
                self.on_key(struct.unpack_from("<i", raw, 20)[0])
        if self.learn and len(self.held) >= 3 and self.sdl.SDL_GetTicks() - self.held_since > 2000:
            self.running = False
        if self.done_at and self.sdl.SDL_GetTicks() - self.done_at > 2500:
            self.running = False

    # drawing
    def fill(self, x, y, w, h, color):
        if self.batches and self.batches[-1][0] == color:
            self.batches[-1][1].append((int(x), int(y), int(w), int(h)))
        else:
            self.batches.append((color, [(int(x), int(y), int(w), int(h))]))

    def flush(self):
        sdl, ren = self.sdl, self.ren
        for color, rects in self.batches:
            if color == "L":
                col, pts = rects
                arr = (SDLPoint * len(pts))(*pts)
                sdl.SDL_SetRenderDrawColor(ren, col[0], col[1], col[2], 255)
                sdl.SDL_RenderDrawLines(ren, arr, len(pts))
                continue
            arr = (SDLRect * len(rects))(*rects)
            sdl.SDL_SetRenderDrawColor(ren, color[0], color[1], color[2], 255)
            sdl.SDL_RenderFillRects(ren, arr, len(rects))
        self.batches = []

    def frame(self, x, y, w, h, color, t=1):
        self.fill(x, y, w, t, color)
        self.fill(x, y + h - t, w, t, color)
        self.fill(x, y, t, h, color)
        self.fill(x + w - t, y, t, h, color)

    def lines(self, pts, color):
        self.batches.append(("L", (color, pts)))

    def ticks(self, x, y, w, h, color, n=8):
        """corner registration marks"""
        for cx, cy, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
            self.fill(min(cx, cx + dx * n), cy - (1 if dy < 0 else 0), n, 1, color)
            self.fill(cx - (1 if dx < 0 else 0), min(cy, cy + dy * n), 1, n, color)

    def stripes(self, x, y, w, h, color):
        """diagonal hazard stripes, 6 px period"""
        for row in range(h):
            off = row % 12
            for sx in range(-12 + off, w, 12):
                a, b = max(0, sx), min(w, sx + 6)
                if b > a:
                    self.fill(x + a, y + row, b - a, 1, color)

    def text(self, s, x, y, color, scale=3):
        key = (s, x, y, scale)
        rects = self.text_cache.get(key)
        if rects is None:
            rects = []
            cx = x
            for ch in s.upper():
                g = FONT.get(ch, FONT[" "])
                for k, c in enumerate(g[:15]):
                    if c == "#":
                        rects.append((cx + (k % 3) * scale, y + (k // 3) * scale, scale, scale))
                cx += 4 * scale
            if len(self.text_cache) > 400:
                self.text_cache.clear()
            self.text_cache[key] = rects
        if self.batches and self.batches[-1][0] == color:
            self.batches[-1][1].extend(rects)
        else:
            self.batches.append((color, list(rects)))

    def text_w(self, s, scale):
        return len(s) * 4 * scale - scale

    def chrome(self, legend):
        self.fill(0, 0, W, H, BG)
        if self.recording:
            t = self.rec_seconds()
            badge = "REC %02d:%02d" % (int(t) // 60, int(t) % 60)
            self.fill(10, 5, self.text_w(badge, 2) + 12, 20, ALERT)
            self.text(badge, 16, 10, BG, 2)
        elif self.saving:
            self.text("SAVING", 16, 10, ALERT, 2)
        else:
            self.emblem(24, 16, 10)
            self.text("SYNTHBOX", 40, 10, INK, 2)
            for i, c in enumerate(PAD_COLORS):
                self.fill(112 + i * 13, 11, 9, 9, c)
        tx = 176
        for k, name in enumerate(PAGES):
            label = "%d %s" % (k + 1, name) if k == self.page else "%d" % (k + 1)
            if k == self.page:
                self.fill(tx - 6, 5, self.text_w(label, 2) + 12, 20, ACID)
                self.text(label, tx, 10, BG, 2)
            else:
                self.text(label, tx, 10, DIM, 2)
            tx += self.text_w(label, 2) + 14
        if self.metro_on:
            lit = self.sdl.SDL_GetTicks() - self.beat_t < 120
            self.fill(530, 9, 12, 12, (ALERT if self.beat_accent else ACID) if lit else GRID)
            self.text("%d" % self.bpm, 546, 10, INK if lit else DIM, 2)
        vol = "VOL %03d" % round(self.volume * 100)
        self.text(vol, W - 16 - self.text_w(vol, 2), 10, INK, 2)
        self.fill(16, 30, W - 32, 1, DIM)
        self.fill(16, 449, W - 32, 1, GRID)
        self.text(legend, 16, 458, DIM, 2)
        for i, c in enumerate(PAD_COLORS):
            self.fill(W - 16 - 72 + i * 19, 457, 15, 12, c if self.is_playing() else GRID)

    def draw_pads(self):
        self.chrome("DPAD MOVE  YXAB PLAY  L1 R1 PAGE  L2 R2 VOL")
        x0, y0, gap_x, gap_y = 44, 62, 6, 8
        pw = (W - 16 - x0 - gap_x * (BANKS - 1)) // BANKS
        ph = (440 - y0 - gap_y * (PADS - 1)) // PADS
        for b in range(BANKS):
            cx = x0 + b * (pw + gap_x)
            label = str(b + 1)
            if b == self.bank:
                self.fill(cx, 38, pw, 18, ACID)
                self.text(label, cx + (pw - self.text_w(label, 2)) // 2, 42, BG, 2)
            else:
                self.text(label, cx + (pw - self.text_w(label, 2)) // 2, 42, DIM, 2)
        for p, letter in enumerate(PAD_ORDER):
            ry = y0 + p * (ph + gap_y)
            self.text(letter, 16, ry + (ph - 15) // 2, PAD_COLORS[p], 3)
            if p == self.row:
                self.fill(10, ry + (ph - 15) // 2, 3, 15, PAD_COLORS[p])
        for b in range(BANKS):
            for p in range(PADS):
                idx = b * PADS + p
                x, y = x0 + b * (pw + gap_x), y0 + p * (ph + gap_y)
                has = idx < len(self.sounds) and self.sounds[idx] is not None
                lit = self.flash[idx] > 0
                in_bank = b == self.bank
                pc = PAD_COLORS[p]
                if lit:
                    self.fill(x, y, pw, ph, pc)
                elif has:
                    self.fill(x, y, pw, ph, GRID if in_bank else BG)
                if idx == self.selected:
                    self.frame(x - 3, y - 3, pw + 6, ph + 6, pc, 3)
                self.frame(x, y, pw, ph, pc if lit or (in_bank and has) else (DIM if has else GRID))
                if in_bank and has and not lit:
                    self.fill(x, y, pw, 3, pc)
                ink = BG if lit else (INK if in_bank else DIM)
                self.text("S%02d" % (idx + 1), x + 6, y + 6, BG if lit else DIM, 2)
                name = self.names[idx] if idx < len(self.names) else "EMPTY"
                line1, line2 = "", ""
                for word in name.split(" "):
                    if not line2 and len(line1) + len(word) + (1 if line1 else 0) <= 10:
                        line1 = (line1 + " " + word).strip()
                    else:
                        line2 = (line2 + " " + word).strip()
                self.text(line1[:10], x + 6, y + ph - (30 if line2 else 16), ink, 2)
                if line2:
                    self.text(line2[:10], x + 6, y + ph - 16, ink, 2)
        self.flush_and_present()

    def draw_rec(self):
        self.chrome("SELECT REC  YXAB PLAY  L1 R1 PAGE")
        self.text("RECORDER", 16, 44, DIM, 2)
        d = self.rec_dir()
        try:
            st = os.statvfs(d) if d else None
            free = "FREE %.1f GB" % (st.f_bavail * st.f_frsize / 1e9) if st else "NO CARD"
        except OSError:
            free = "FREE ?"
        self.text(free, W - 16 - self.text_w(free, 2), 44, DIM, 2)
        if self.recording:
            t = self.rec_seconds()
            self.fill(16, 74, 44, 44, ALERT)
            self.text("REC", 76, 74, ALERT, 9)
            stamp = "%02d:%02d.%d" % (int(t) // 60, int(t) % 60, int(t * 10) % 10)
            self.text(stamp, 16, 136, INK, 8)
            left = "MAX %02d:00" % (MAX_REC_SEC // 60)
            self.text(left, W - 16 - self.text_w(left, 2), 150, DIM, 2)
            frac = min(1.0, t / MAX_REC_SEC)
            done = int((W - 32) * frac)
            self.fill(16, 184, done, 4, ALERT)
            self.fill(16 + done, 184, (W - 32) - done, 4, GRID)
        elif self.saving:
            self.text("SAVING", 16, 74, ALERT, 9)
        else:
            self.text("READY", 16, 74, DIM, 9)
            self.text("PRESS SELECT TO RECORD WHAT YOU PLAY", 16, 136, INK, 2)
            if self.last_saved:
                self.text(self.last_saved, 16, 158, ACID, 2)
        lv = self.level()
        self.text("LEVEL", 16, 208, DIM, 2)
        bw = W - 32 - 64
        self.frame(80, 204, bw, 18, GRID)
        segs = 40
        sw = bw // segs
        for k in range(int(segs * min(1.0, lv))):
            self.fill(80 + 2 + k * sw, 207, sw - 2, 12, ALERT if k >= segs * 0.9 else ACID)
        self.text("METRO", 16, 240, DIM, 2)
        self.text("%s  %d BPM" % ("ON" if self.metro_on else "OFF", self.bpm), 80, 240, ACID if self.metro_on else INK, 2)
        beat = (self.metro_beat() - 1) % 4 if self.metro_on else -1
        for k in range(4):
            col = (ALERT if k == 0 else ACID) if k == beat else GRID
            self.fill(260 + k * 18, 239, 12, 12, col)
        hint = "^ ON/OFF  < > TEMPO  V TAP"
        self.text(hint, W - 16 - self.text_w(hint, 2), 240, DIM, 2)
        self.text("RECORDINGS  SYNTHBOX/RECORDINGS", 16, 276, DIM, 2)
        for k, (fname, secs, size) in enumerate(self.list_recordings()[:5]):
            y = 298 + k * 28
            if not fname:
                self.text("NONE YET", 16, y, DIM, 2)
                break
            label = os.path.splitext(fname)[0].upper().replace("_", " ")
            self.text(label, 16, y, ACID if k == 0 and self.last_saved.endswith("SAVED") else INK, 2)
            info = "%02d:%02d  %.1f MB" % (int(secs) // 60, int(secs) % 60, size / 1e6)
            self.text(info, W - 16 - self.text_w(info, 2), y, DIM, 2)
            self.fill(16, y + 16, W - 32, 1, GRID)
        self.flush_and_present()

    # FX page: a pocket LCD, a 24-key grid and two knobs
    LCD_BG, LCD_GHOST, LCD_INK, BEZEL = (150, 164, 134), (138, 151, 123), (30, 36, 28), (34, 36, 32)
    SEG = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
           "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcfgd"}
    BOT = [  # three frames of the little LCD robot that dances to the beat
        ["......#.......", "......#.......", "...########...", "...#......#...", "...#.#..#.#...", "...#......#...",
         "...#.####.#...", "...########...", ".#..######..#.", ".#..######..#.", ".#..######..#.", "....##..##....",
         "....##..##....", "...###..###..."],
        [".....#........", "......#.......", "...########...", "...#......#...", "...#.#..#.#...", ".#.#......#...",
         ".#.#.####.#...", ".#.########...", ".##.######....", "....######..#.", "....######..#.", "....##..##....",
         "...##...##....", "..###....###.."],
        ["........#.....", ".......#......", "...########...", "...#......#...", "...#.#..#.#...", "...#......#.#.",
         "...#.####.#.#.", "...########.#.", "....######.##.", ".#..######....", ".#..######....", "....##..##....",
         "....##...##...", "..###....###.."],
    ]

    def seg_digit(self, ch, x, y, w, h, on, ghost):
        t = max(3, w // 6)
        segs = {"a": (x + t, y, w - 2 * t, t), "d": (x + t, y + h - t, w - 2 * t, t), "g": (x + t, y + h // 2 - t // 2, w - 2 * t, t),
                "f": (x, y + t, t, h // 2 - t), "b": (x + w - t, y + t, t, h // 2 - t),
                "e": (x, y + h // 2 + t // 2, t, h // 2 - t), "c": (x + w - t, y + h // 2 + t // 2, t, h // 2 - t)}
        lit = self.SEG.get(ch, "")
        for k, r in segs.items():
            self.fill(r[0], r[1], r[2], r[3], on if k in lit else ghost)

    def disc(self, cx, cy, r, col):
        pts = [(cx + r * math.cos(a * math.pi / 12), cy + r * math.sin(a * math.pi / 12)) for a in range(24)]
        self.fill_poly(pts, col)

    def fx_frame(self):
        """which of the three robot frames: it dances in eighths while anything plays"""
        moving = self.is_playing() or self.song_play or self.seq_on
        if not moving:
            return 0
        return (self.sdl.SDL_GetTicks() // max(60, 30000 // max(30, self.bpm))) % 3

    def draw_fx(self):
        self.chrome("^ V EFFECT  < > KNOB 1  L2 R2 KNOB 2  YXAB PLAY")
        name, l1, l2 = FX_LIST[self.fx]
        bg, ghost, ink = self.LCD_BG, self.LCD_GHOST, self.LCD_INK
        # the LCD
        lx, ly, lw, lh = 16, 44, 392, 256
        self.fill(lx, ly, lw, lh, self.BEZEL)
        lx, ly, lw, lh = lx + 8, ly + 8, lw - 16, lh - 16
        self.fill(lx, ly, lw, lh, bg)
        num = "%02d" % self.fx
        for i, ch in enumerate(num):
            self.seg_digit(ch, lx + 12 + i * 40, ly + 12, 32, 56, ink, ghost)
        self.text(name if self.fx else "OFF", lx + 104, ly + 16, ink, 3)
        self.text("FX %02d OF %d" % (self.fx, len(FX_LIST) - 1), lx + 104, ly + 50, ghost if not self.fx else ink, 2)
        # two segment meters
        c1, c2 = self.fx_values()
        for row, (label, val) in enumerate(((l1, c1), (l2, c2))):
            y = ly + 92 + row * 34
            self.text("%d" % (row + 1), lx + 12, y + 4, ink, 2)
            for k in range(12):
                on = label is not None and val >= (k + 1) * 100 / 12.0 - 4
                self.fill(lx + 30 + k * 16, y, 12, 20, ink if on else ghost)
            if label:
                self.text(label[:8], lx + 30 + 12 * 16 + 6, y + 4, ink, 2)
        # the robot, three frames
        frame = self.BOT[self.fx_frame()] if self.fx else self.BOT[0]
        px, bx, by = 5, lx + lw - 14 * 5 - 14, ly + 76
        for r, line in enumerate(frame):
            for c, chx in enumerate(line):
                if chx == "#":
                    self.fill(bx + c * px, by + r * px, px - 1, px - 1, ink)
        # the wave after the effect, drawn in LCD ink
        sy, sh = ly + 166, 66
        self.fill(lx + 10, sy + sh // 2, lw - 20, 1, ghost)
        samples = self.scope_samples() if self.engine is not None else None
        if samples:
            n, bw, mid = len(samples), lw - 20, sy + sh // 2
            pts = [(lx + 10 + k, mid - int(samples[k * n // bw] * (sh // 2 - 2) / 32768)) for k in range(0, bw, 2)]
            self.lines(pts, ink)
        if self.engine is None:
            self.fill(lx + 6, sy + 14, 300, 30, ALERT)
            self.text("FX NEEDS THE C ENGINE", lx + 12, sy + 22, BG, 2)
        # right: 24 keys, one per effect
        gx, gy, kw, kh, gap = 424, 48, 44, 38, 6
        for k in range(1, len(FX_LIST)):
            col, row = (k - 1) % 4, (k - 1) // 4
            x, y = gx + col * (kw + gap), gy + row * (kh + gap)
            sel = k == self.fx
            self.fill(x, y, kw, kh, ACID if sel else (30, 30, 36))
            self.fill(x, y + kh - 3, kw, 3, (30, 150, 80) if sel else (16, 16, 20))
            t = "%d" % k
            self.text(t, x + (kw - self.text_w(t, 2)) // 2, y + 12, BG if sel else DIM, 2)
        # two knobs
        for which, (label, val) in enumerate(((l1, c1), (l2, c2))):
            cx, cy, r = 470 + which * 100, 368, 28
            self.disc(cx, cy, r + 3, (16, 16, 20))
            self.disc(cx, cy, r, (52, 52, 60) if label else (30, 30, 36))
            if label:
                a = math.radians(-225 + 270 * val / 100.0)
                ex, ey = cx + (r - 6) * math.cos(a), cy + (r - 6) * math.sin(a)
                kc = OP_BLUE if which == 0 else OP_GREEN
                self.disc(cx, cy, r, kc)
                self.disc(cx, cy, r - 7, (20, 20, 24))
                for o in (-1, 0, 1):
                    self.lines([(cx + o, cy), (int(ex) + o, int(ey))], OP_WHITE)
                    self.lines([(cx, cy + o), (int(ex), int(ey) + o)], OP_WHITE)
                vt = self.knob_text(which + 1)
                self.text(vt, cx - self.text_w(vt, 2) // 2, cy + r + 10, INK, 2)
                self.text(label[:7], cx - self.text_w(label[:7], 2) // 2, cy - r - 22, DIM, 2)
            hint = "< >" if which == 0 else "L2 R2"
            self.text(hint, cx - self.text_w(hint, 2) // 2, cy + r + 30, DIM, 2)
        # left bottom: what the effect does
        about = FX_ABOUT.get(name, "")
        self.text(name if self.fx else "NO EFFECT", 16, 318, ACID if self.fx else DIM, 3)
        for i, line in enumerate(about.split("|")):
            self.text(line, 16, 350 + i * 20, INK, 2)
        self.text("BANK %d  BPM %d" % (self.bank + 1, self.bpm), 16, 420, DIM, 2)
        self.flush_and_present()

    def fill_poly(self, pts, col):
        """solid convex polygon by horizontal spans"""
        ys = [p[1] for p in pts]
        n = len(pts)
        for y in range(int(math.floor(min(ys))), int(math.ceil(max(ys)))):
            yc = y + 0.5
            xs = []
            for i in range(n):
                (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            if len(xs) >= 2:
                a, b = min(xs), max(xs)
                if b - a >= 0.5:
                    self.fill(int(round(a)), y, max(1, int(round(b - a))), 2, col)   # 2 rows tall: no gaps when the screen is scaled

    def emblem(self, cx, cy, r):
        """the Synthbox emblem: black ring with a light rim, three dark holders at 120 degrees, violet hexagon, acid core"""
        ring, rim, holder, edge, violet = (12, 12, 14), (96, 104, 140), (14, 14, 14), (110, 112, 104), (123, 79, 214)
        ring_w = max(1.5, r * 0.13)
        inner = r - ring_w
        for y in range(int(cy - r), int(cy + r)):    # the ring, as spans left and right of the hole
            dy = abs(y + 0.5 - cy)
            if dy > r:
                continue
            xo = math.sqrt(r * r - dy * dy)
            xi = math.sqrt(inner * inner - dy * dy) if dy < inner else 0.0
            if xi <= 0:
                self.fill(int(round(cx - xo)), y, max(1, int(round(2 * xo))), 2, ring)
            else:
                w = max(1, int(round(xo - xi)))
                self.fill(int(round(cx - xo)), y, w, 2, ring)
                self.fill(int(round(cx + xi)), y, w, 2, ring)
        segs = max(24, int(r * 2))
        for rr in (r, inner + 0.5):                      # thin rims so the black ring reads on the dark screen
            self.lines([(int(round(cx + rr * math.cos(2 * math.pi * i / segs))), int(round(cy + rr * math.sin(2 * math.pi * i / segs))))
                        for i in range(segs + 1)], rim)
        hex_a = r * 0.42
        hw = max(0.8, r * 0.05)
        for ang in (90, 210, 330):
            ux, uy = math.cos(math.radians(ang)), -math.sin(math.radians(ang))
            nx, ny = -uy, ux
            a0, a1 = hex_a * 0.9, r - ring_w * 0.5
            quad = lambda w0: [(cx + ux * a0 + nx * w0, cy + uy * a0 + ny * w0), (cx + ux * a1 + nx * w0, cy + uy * a1 + ny * w0),
                               (cx + ux * a1 - nx * w0, cy + uy * a1 - ny * w0), (cx + ux * a0 - nx * w0, cy + uy * a0 - ny * w0)]
            if r >= 30:
                self.fill_poly(quad(hw + 1.5), edge)       # a light rim so black holders read on the dark screen
            self.fill_poly(quad(hw), holder if r >= 30 else edge)
        for a, col in ((hex_a, violet), (hex_a * 0.55, ACID)):
            self.fill_poly([(cx + a * math.cos(math.radians(90 + 60 * k)), cy - a * math.sin(math.radians(90 + 60 * k)))
                            for k in range(6)], col)

    def glow_text(self, s, x, y, scale, k):
        """text that lights up: grey at k=0, glowing acid green at k=1"""
        def mix(a, b):
            return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))
        if k > 0:
            halo = mix(BG, (46, 72, 0))
            for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)):
                self.text(s, x + ox, y + oy, halo, scale)
        self.text(s, x, y, mix(DIM, ACID), scale)

    def plate(self, x, y, w, label, state, k):
        """a list row on a grey plate; state 0 idle, 1 dim column, 2 picked but other column, 3 selected (glows)"""
        if state == 3:
            mix = lambda a, b: tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))
            self.fill(x, y - 4, w, 20, mix((40, 40, 46), (20, 80, 44)))
            self.frame(x, y - 4, w, 20, mix((40, 40, 46), ACID), 1)
            self.glow_text(label, x + 8, y + 1, 2, k)
        else:
            plate = {0: (40, 40, 46), 1: (24, 24, 28), 2: (40, 40, 46)}[state]
            ink = {0: (150, 154, 144), 1: (80, 84, 76), 2: INK}[state]
            self.fill(x, y - 4, w, 20, plate)
            self.text(label, x + 8, y + 1, ink, 2)

    # songs
    def find_songs(self):
        """every song, grouped by folder: songs/<folder>/<song>.json (loose files count as SONGS)"""
        found, seen = [], set()
        for d in SONG_DIRS:
            if not os.path.isdir(d):
                continue
            entries = sorted(os.listdir(d))
            loose = [f for f in entries if f.lower().endswith(".json") and not f.startswith(".")]
            for f in loose:
                if ("", f) not in seen:
                    seen.add(("", f))
                    found.append(os.path.join(d, f))
            for sub in entries:
                full = os.path.join(d, sub)
                if sub.startswith(".") or not os.path.isdir(full):
                    continue
                for f in sorted(os.listdir(full)):
                    if f.lower().endswith(".json") and not f.startswith(".") and (sub, f) not in seen:
                        seen.add((sub, f))
                        found.append(os.path.join(full, f))
        self.song_folders = []
        for path in found:
            label = self.song_folder_of(path)
            if label not in self.song_folders:
                self.song_folders.append(label)
        return found

    @staticmethod
    def song_folder_of(path):
        parent = os.path.basename(os.path.dirname(path))
        return "SONGS" if parent == "songs" else parent.upper()

    def folder_songs(self):
        folder = self.song_folders[self.song_fi] if self.song_folders else ""
        return [i for i, p in enumerate(self.songs) if self.song_folder_of(p) == folder]

    def song_move(self, dx, dy):
        if self.song_view == "folders":
            if dy and self.song_folders:
                self.song_fi = (self.song_fi + dy) % len(self.song_folders)
            elif dx > 0 and self.song_folders:
                self.song_view = "songs"
                idx = self.folder_songs()
                if idx and self.song_i not in idx:
                    self.song_i = idx[0]
            self.dirty = True
            return
        if dx < 0 and not self.song_play:
            self.song_view = "folders"
            self.dirty = True
            return
        if dy and self.songs:
            idx = self.folder_songs() or list(range(len(self.songs)))
            k = idx.index(self.song_i) if self.song_i in idx else 0
            self.song_i = idx[(k + dy) % len(idx)]
        elif dx > 0:
            if self.song_loaded != self.song_i or self.song is None:
                if self.song_load(self.song_i):
                    self.song_start(0)
            elif self.song_play:
                k = self.song.section_at(max(0, self.song_pos()))
                if k + 1 < len(self.song.sections):
                    self.song_start(self.song.sections[k + 1][1])
            else:
                self.song_start(self.song_from)
        elif dx < 0 and self.song is not None:
            if self.song_play:
                self.song_from = self.song.sections[self.song.section_at(max(0, self.song_pos()))][1]
                self.song_stop()
            else:
                k = self.song.section_at(self.song_from)
                self.song_from = self.song.sections[max(0, k - 1)][1]
        self.dirty = True

    def write_handoff(self, data):
        try:
            os.makedirs(LINK_DIR, exist_ok=True)
            tmp = os.path.join(LINK_DIR, "handoff.json.part")
            with open(tmp, "w") as f:
                json.dump(data, f)
            os.replace(tmp, os.path.join(LINK_DIR, "handoff.json"))
            return True
        except OSError as e:
            step("link: cannot write handoff: %s" % e)
            return False

    def open_vhs(self):
        """R2 on SONG: hand the song (and where it is) to Synthbox VHS, which opens next"""
        if not any(os.path.exists(p) for p in VHS_APPS):
            self.song_err = "INSTALL SYNTHBOX VHS FIRST"
            self.dirty = True
            return
        if not self.songs:
            return
        pos = max(0, self.song_pos()) if self.song_play else self.song_from
        if self.write_handoff({"to": "vhs", "from": "synthbox", "song": self.songs[self.song_i],
                               "pos": int(pos if self.song_loaded == self.song_i else 0), "t": int(time.time())}):
            step("link: handing over to vhs")
            self.running = False

    def take_handoff(self):
        """coming back from Synthbox VHS: open SONG on the same song, playing from where it was"""
        path = os.path.join(LINK_DIR, "handoff.json")
        try:
            with open(path) as f:
                h = json.load(f)
        except (OSError, ValueError):
            return
        if h.get("to") != "synthbox":
            return
        try:
            os.remove(path)
        except OSError:
            pass
        song = h.get("song")
        if song in self.songs:
            self.page = SONG_PAGE
            self.song_i = self.songs.index(song)
            self.song_view = "songs"
            if self.song_folder_of(song) in self.song_folders:
                self.song_fi = self.song_folders.index(self.song_folder_of(song))
            if self.song_load(self.song_i):
                self.song_start(max(0, int(h.get("pos", 0))))
            step("link: back from vhs on %s" % os.path.basename(song))

    def song_load(self, i):
        """read a song file, put its sounds on the pads (for this session) and hand it to the engine"""
        self.song_stop()
        self.song_err = ""
        try:
            song = synthbox_song.load_song(self.songs[i])
        except (OSError, ValueError, KeyError, TypeError) as e:
            self.song_err = str(e)[:60].upper()
            step("song %s: %s" % (self.songs[i], e))
            return False
        for slot, rel in song.pads.items():
            data = self.lib_read(rel)
            if not data or slot >= len(self.sounds):
                self.song_err = ("MISSING " + rel)[:60].upper()
                step("song sound missing: %s" % rel)
                continue
            self.sounds[slot] = data
            self.names[slot] = clean_name(os.path.basename(rel))
            self.files[slot] = "song/" + rel
            self.trims.pop(slot, None)
            self.root_cache.pop(slot, None)
            self.play[slot] = self.build_play(slot)
            self.engine_load(slot)
        self.song, self.song_loaded, self.song_from = song, i, 0
        if self.engine is None:
            self.song_err = "SONGS NEED THE C ENGINE"
            return False
        fx_index = {name: k for k, (name, _, _) in enumerate(FX_LIST)}
        self.sdl.SDL_LockAudioDevice(self.dev)
        self.engine.sb_song_clear()
        for st, slot, midi, vol in song.events:
            rate = 0
            if midi is not None:
                root = self.root_of(slot)
                r = 2 ** ((midi - (root if root is not None else 60.0)) / 12.0)
                rate = int(65536 * max(1 / 64.0, min(16.0, r)))
            self.engine.sb_song_add(st, slot, rate, int(255 * max(0.0, min(1.0, vol))))
        for st, name, c1, c2 in song.fx:
            self.engine.sb_song_fx(st, fx_index.get(name, 0), c1, c2)
        self.sdl.SDL_UnlockAudioDevice(self.dev)
        return True

    def song_start(self, from_step):
        if self.song is None or self.engine is None:
            return
        if self.seq_on:
            self.seq_play(False)
        self.song_hits = {}
        self.song_seen = from_step - 1
        self.song_ev = 0
        while self.song_ev < len(self.song.events) and self.song.events[self.song_ev][0] < from_step:
            self.song_ev += 1
        self.sdl.SDL_LockAudioDevice(self.dev)
        self.engine.sb_song_play(1, self.song.bpm, from_step, self.song.total)
        self.sdl.SDL_UnlockAudioDevice(self.dev)
        self.song_play = True

    def song_stop(self):
        if self.song_play and self.engine is not None:
            self.sdl.SDL_LockAudioDevice(self.dev)
            self.engine.sb_song_play(0, 120, 0, 0)
            self.sdl.SDL_UnlockAudioDevice(self.dev)
            self.apply_fx()                       # your own effect comes back
        self.song_play = False

    def song_pos(self):
        return self.engine.sb_song_pos() if self.engine is not None else -1

    def song_poll(self):
        pos = self.song_pos()
        if pos < 0:                               # reached the end
            self.song_play = False
            self.song_from = 0
            self.apply_fx()
            self.dirty = True
            return
        if pos == self.song_seen:
            return
        now = self.sdl.SDL_GetTicks()
        evs = self.song.events
        while self.song_ev < len(evs) and evs[self.song_ev][0] <= pos:
            st, slot, midi, vol = evs[self.song_ev]
            if st > self.song_seen:
                self.song_hits[slot] = (now, midi)
            self.song_ev += 1
        self.song_seen = pos
        self.dirty = True

    def draw_song(self):
        k = min(1.0, (self.sdl.SDL_GetTicks() - self.lib_glow_t0) / float(GLOW_MS))
        if not self.songs:
            self.chrome("^ V SONG")
            self.text("NO SONGS FOUND", 16, 84, ALERT, 2)
            self.text("PUT .JSON FILES IN SYNTHBOX/SONGS", 16, 104, DIM, 2)
            self.flush_and_present()
            return
        if self.song_view == "folders":
            self.chrome("^ V FOLDER  > OPEN  YXAB PLAY")
            self.text("FOLDERS", 16, 44, INK, 3)
            for i, label in enumerate(self.song_folders[:14]):
                n = sum(1 for p in self.songs if self.song_folder_of(p) == label)
                self.plate(16, 78 + i * 24, 164, label[:14], 3 if i == self.song_fi else 0, k)
                self.text("%d" % n, 16 + 164 - 8 - self.text_w("%d" % n, 2), 79 + i * 24, DIM, 2)
        else:
            self.chrome("^ V SONG  > PLAY NEXT  < STOP BACK  R2 VHS")
            folder = self.song_folders[self.song_fi] if self.song_folders else "SONGS"
            self.text(folder[:14], 16, 44, INK, 3)
            for row, i in enumerate(self.folder_songs()[:14]):
                label = os.path.splitext(os.path.basename(self.songs[i]))[0].upper()[:18]
                state = 3 if i == self.song_i else (2 if i == self.song_loaded else 0)
                self.plate(16, 78 + row * 24, 164, label, state, k)
        x0 = 186
        song = self.song
        if song is None or self.song_loaded != self.song_i or (self.song_view == "folders" and not self.song_play):
            self.text("> TO OPEN" if self.song_view == "folders" else "> TO LOAD AND PLAY", x0, 84, DIM, 2)
            if self.song_err:
                self.text(self.song_err[:34], x0, 110, ALERT, 2)
            self.flush_and_present()
            return
        pos = self.song_pos() if self.song_play else self.song_from
        pos = max(0, pos)
        bar, beat = pos // 16 + 1, pos % 16 // 4 + 1
        total_s = int(song.seconds())
        now_s = int(pos * 15.0 / song.bpm)
        self.text(song.name[:18], x0, 44, ACID if self.song_play else INK, 3)
        self.text("%d BPM  BAR %d.%d  %d:%02d / %d:%02d" % (song.bpm, bar, beat, now_s // 60, now_s % 60, total_s // 60, total_s % 60), x0, 74, DIM, 2)
        # timeline of sections
        tw, ty = W - 16 - x0, 96
        for name, start, steps, parts in song.sections:
            x = x0 + tw * start // song.total
            w = max(2, tw * steps // song.total - 2)
            cur = start <= pos < start + steps
            self.fill(x, ty, w, 14, ACID if cur else (44, 44, 50))
            if w > 40:
                self.text(name[:w // 8], x + 3, ty + 3, BG if cur else DIM, 2)
        self.fill(x0 + tw * pos // max(1, song.total), ty - 4, 2, 22, ALERT)
        k = song.section_at(pos)
        name, start, steps, parts = song.sections[k]
        self.text("PART %s" % name, x0, 122, INK, 2)
        self.text("PLAYS " + " ".join(p.upper() for p in parts)[:28], x0, 140, DIM, 2)
        fxs = [f for f in song.fx if f[0] <= pos]
        if fxs:
            self.text("FX %s %d %d" % fxs[-1][1:], x0, 158, ACID, 2)
        # pads: 6 banks x 4, lit while they sound, with the note they play
        mx, my, cw, ch = x0 + 16, 190, 104, 40
        for p in range(PADS):
            self.text(PAD_ORDER[p], mx + p * cw + 4, my - 14, DIM, 2)
        now = self.sdl.SDL_GetTicks()
        for b in range(BANKS):
            y = my + b * ch
            self.text("%d" % (b + 1), mx - 16, y + 12, DIM, 2)
            for p in range(PADS):
                idx = b * PADS + p
                x = mx + p * cw
                hit = self.song_hits.get(idx)
                lit = hit is not None and now - hit[0] < 180
                used = idx in song.pads
                self.fill(x, y, cw - 4, ch - 4, PAD_COLORS[p] if lit else ((40, 40, 46) if used else (18, 18, 22)))
                nm = self.names[idx] if idx < len(self.names) else ""
                self.text(nm[:12], x + 3, y + 5, BG if lit else (INK if used else DIM), 2)
                if hit is not None and hit[1] is not None:
                    self.text(self.note_name(hit[1]), x + 3, y + 21, BG if lit else ACID, 2)
        if self.song_err:
            self.text(self.song_err[:40], x0, H - 40, ALERT, 2)
        self.flush_and_present()

    # MIX: two decks, a crossfader, volume, filter and tempo per deck
    def mix_move(self, dx, dy):
        rows = 2 * len(MIX_ROWS)
        if dy:
            self.mix_row = (self.mix_row + dy) % rows
        elif dx:
            d, what = self.mix_row // len(MIX_ROWS), MIX_ROWS[self.mix_row % len(MIX_ROWS)]
            deck = self.decks[d]
            if what == "TRACK" and self.songs:
                i = deck["song_i"]
                self.deck_load(d, (i + dx) % len(self.songs) if i >= 0 else (0 if dx > 0 else len(self.songs) - 1))
            elif what == "VOL":
                deck["vol"] = max(0, min(100, deck["vol"] + 5 * dx))
            elif what == "FILTER":
                deck["filt"] = max(-100, min(100, deck["filt"] + 10 * dx))
            elif what == "TEMPO":
                deck["bpm"] = max(60, min(200, deck["bpm"] + dx))
            self.deck_apply(d)
        self.dirty = True

    def mix_pad(self, p):
        """Y plays/stops deck A, A plays/stops deck B, X syncs tempo, B restarts the deck under the cursor"""
        if self.engine is None:
            return
        cur = self.mix_row // len(MIX_ROWS)
        if p in (0, 2):
            self.deck_toggle(0 if p == 0 else 1)
        elif p == 1:
            other = 1 - cur
            if self.decks[other]["song"] is not None:
                self.decks[cur]["bpm"] = self.decks[other]["bpm"]
                self.deck_apply(cur)
        elif p == 3:
            deck = self.decks[cur]
            if deck["song"] is not None:
                if deck["play"]:
                    self.engine.sb_deck_play(cur, 1, 0, deck["song"].total)
                deck["seen"] = -2
        self.dirty = True

    def deck_gain(self, d):
        x = self.xfade / 100.0
        side = min(1.0, (1.0 - x) * 2) if d == 0 else min(1.0, x * 2)
        return int(256 * self.decks[d]["vol"] / 100.0 * side)

    def deck_apply(self, d):
        if self.engine is not None:
            deck = self.decks[d]
            self.engine.sb_deck_set(d, self.deck_gain(d), deck["filt"], deck["bpm"])

    def deck_load(self, d, i):
        """put a song on a deck: its sounds go to that deck's own slots, so both decks keep their sounds"""
        deck = self.decks[d]
        deck["song_i"] = i
        deck["song"] = None
        if self.engine is None:
            return
        self.engine.sb_deck_play(d, 0, 0, 0)
        deck["play"] = False
        try:
            song = synthbox_song.load_song(self.songs[i])
        except (OSError, ValueError, KeyError, TypeError) as e:
            step("deck %d: %s" % (d, e))
            return
        base, bufs = DECK_BASE[d], {}
        used = {slot for _, slot, _, _ in song.events}
        for slot in sorted(used):
            data = self.lib_read(song.pads[slot]) if slot in song.pads else (self.play[slot] if slot < len(self.play) else None)
            if not data or len(data) < 4:
                continue
            data = bytes(data)                          # little-endian 16-bit, like every pad
            buf = (ctypes.c_int16 * (len(data) // 2)).from_buffer_copy(data[:len(data) // 2 * 2])
            self.sdl.SDL_LockAudioDevice(self.dev)
            self.engine.sb_load(base + slot, buf, len(buf))
            self.sdl.SDL_UnlockAudioDevice(self.dev)
            bufs[slot] = buf
        old = self.deck_bufs[d]
        self.deck_bufs[d] = bufs
        del old
        roots = {}
        self.sdl.SDL_LockAudioDevice(self.dev)
        self.engine.sb_deck_clear(d)
        for st, slot, midi, vol in song.events:
            if slot not in bufs:
                continue
            rate = 0
            if midi is not None:
                if slot not in roots:
                    per = self.engine.sb_detect_period(base + slot) / 100.0
                    roots[slot] = 69 + 12 * math.log2(RATE / per / 440.0) if per > 0 else None
                r = roots[slot]
                rate = int(65536 * max(1 / 64.0, min(16.0, 2 ** ((midi - (r if r is not None else 60.0)) / 12.0))))
            self.engine.sb_deck_add(d, st, base + slot, rate, int(255 * max(0.0, min(1.0, vol))))
        self.sdl.SDL_UnlockAudioDevice(self.dev)
        deck["song"] = song
        deck["bpm"] = song.bpm
        deck["seen"] = -2
        self.deck_apply(d)

    def deck_toggle(self, d):
        deck = self.decks[d]
        if deck["song"] is None:
            if not self.songs:
                return
            self.deck_load(d, deck["song_i"] if deck["song_i"] >= 0 else min(d, len(self.songs) - 1))
            if deck["song"] is None:
                return
        if deck["play"]:
            self.engine.sb_deck_play(d, 0, 0, 0)
            deck["play"] = False
        else:
            if self.song_play:
                self.song_stop()
            self.deck_apply(d)
            self.engine.sb_deck_play(d, 1, 0, deck["song"].total)
            deck["play"] = True

    def deck_poll(self):
        for d, deck in enumerate(self.decks):
            if not deck["play"]:
                continue
            pos = self.engine.sb_deck_pos(d)
            if pos < 0:
                deck["play"] = False
                self.dirty = True
            elif pos // 4 != deck["seen"] // 4:
                deck["seen"] = pos
                self.dirty = True

    def draw_mix(self):
        self.chrome("^ V ROW  < > SET  Y DECK A  A DECK B  X SYNC  L2 R2 FADE")
        cols = [(16, OP_BLUE), (W // 2 + 8, OP_ORANGE)]
        cw = W // 2 - 24
        for d, (x0, col) in enumerate(cols):
            deck = self.decks[d]
            song = deck["song"]
            self.fill(x0, 44, cw, 4, col)
            self.text("DECK %s" % "AB"[d], x0, 56, col, 3)
            state = "PLAY" if deck["play"] else ("READY" if song else "EMPTY")
            self.text(state, x0 + cw - self.text_w(state, 2), 60, INK if deck["play"] else DIM, 2)
            name = song.name if song else "NO TRACK"
            self.text(name[:16], x0, 86, INK, 2)
            if song:
                self.text(self.song_folder_of(self.songs[deck["song_i"]])[:16], x0, 104, DIM, 2)
                pos = max(0, self.engine.sb_deck_pos(d)) if deck["play"] and self.engine is not None else 0
                ty = 124
                for nm, start, steps, parts in song.sections:
                    xx = x0 + cw * start // song.total
                    w = max(2, cw * steps // song.total - 2)
                    cur = start <= pos < start + steps and deck["play"]
                    self.fill(xx, ty, w, 12, col if cur else (40, 40, 46))
                self.fill(x0 + cw * pos // max(1, song.total), ty - 4, 2, 20, INK)
                secs, tot = int(pos * 15.0 / max(1, deck["bpm"])), int(song.total * 15.0 / max(1, deck["bpm"]))
                beat_on = deck["play"] and pos % 16 < 4
                self.fill(x0, 146, 10, 10, col if beat_on else GRID)
                self.text("%d:%02d / %d:%02d" % (secs // 60, secs % 60, tot // 60, tot % 60), x0 + 18, 146, DIM, 2)
            for r, what in enumerate(MIX_ROWS):
                y = 178 + r * 46
                sel = self.mix_row == d * len(MIX_ROWS) + r
                if sel:
                    self.fill(x0 - 4, y - 6, cw + 8, 40, (30, 30, 36))
                    self.fill(x0 - 4, y - 6, 3, 40, col)
                self.text(what, x0 + 4, y, INK if sel else DIM, 2)
                vx, vw = x0 + 96, cw - 104
                if what == "TRACK":
                    self.text(("< %s >" % (name[:12])) if sel else name[:14], vx, y, INK, 2)
                elif what == "VOL":
                    self.fill(vx, y + 4, vw, 8, GRID)
                    self.fill(vx, y + 4, vw * deck["vol"] // 100, 8, col)
                    self.text("%d" % deck["vol"], vx, y + 16, DIM, 2)
                elif what == "FILTER":
                    mid = vx + vw // 2
                    self.fill(vx, y + 7, vw, 2, GRID)
                    self.fill(mid - 1, y + 2, 2, 12, DIM)
                    fx_ = mid + (vw // 2) * deck["filt"] // 100
                    self.fill(min(mid, fx_), y + 4, abs(fx_ - mid) + 2, 8, col)
                    lab = "LOW" if deck["filt"] < 0 else ("HIGH" if deck["filt"] > 0 else "OPEN")
                    self.text("%s %d" % (lab, abs(deck["filt"])), vx, y + 16, DIM, 2)
                else:
                    orig = song.bpm if song else 0
                    self.text("%d BPM" % deck["bpm"], vx, y, INK, 2)
                    if song and deck["bpm"] != orig:
                        self.text("WAS %d" % orig, vx, y + 16, DIM, 2)
        # crossfader
        fy, fx0, fw = 382, 80, W - 160
        self.text("A", fx0 - 24, fy + 2, OP_BLUE, 3)
        self.text("B", fx0 + fw + 12, fy + 2, OP_ORANGE, 3)
        self.fill(fx0, fy + 8, fw, 4, GRID)
        for k in range(11):
            self.fill(fx0 + fw * k // 10, fy + 2, 1, 16, DIM)
        hx = fx0 + fw * self.xfade // 100
        self.fill(hx - 14, fy - 4, 28, 28, mix_color(OP_BLUE, OP_ORANGE, self.xfade / 100.0))
        self.fill(hx - 1, fy - 4, 2, 28, BG)
        self.text("L2 < CROSSFADE > R2", W // 2 - self.text_w("L2 < CROSSFADE > R2", 2) // 2, fy + 34, DIM, 2)
        if self.engine is None:
            self.text("MIX NEEDS THE C ENGINE", 16, 420, ALERT, 2)
        self.flush_and_present()

    def _scale(self, c, f):
        f = 0.0 if f < 0 else (1.0 if f > 1 else f)
        return (int(c[0] * f), int(c[1] * f), int(c[2] * f))

    def tape_hue(self, idx, midi, keys):
        if keys and midi is not None:
            return COLORS[int(round(midi)) % len(COLORS)]
        base = PAD_COLORS[idx % PADS]
        bank = idx // PADS
        return self._scale(base, 0.55 + 0.45 * bank / max(1, BANKS - 1))

    def tape_reel(self, cx, cy, r, ang, accent):
        for yy in range(int(cy - r), int(cy + r) + 1):
            dy = yy + 0.5 - cy
            if abs(dy) > r:
                continue
            dx = int(math.sqrt(r * r - dy * dy))
            self.fill(cx - dx, yy, 2 * dx, 1, (22, 22, 26))
        for sp in range(3):
            a = ang + sp * 2.094
            self.lines([(cx, cy), (cx + int(r * 0.82 * math.cos(a)), cy + int(r * 0.82 * math.sin(a)))], self._scale(accent, 0.85))
        self.fill(cx - 2, cy - 2, 5, 5, accent)

    def draw_tape(self):
        """11 TAPE: a VHS-cassette screen that paints the music live -- each track its own colour, each note its own flash."""
        now = self.sdl.SDL_GetTicks()
        self.chrome("L2 R2 VIEW  YXAB PLAY  L1 R1 PAGE")
        sx, sy, sw, sh = 16, 70, W - 32, 300
        base_y = sy + sh - 6
        playing = self.is_playing() or self.song_play
        song = self.song if self.song_play else None
        if song is not None:
            accent = COLORS[sum(ord(c) for c in song.name) % len(COLORS)]
            tname = song.name.upper()[:22]
        else:
            accent = ACID
            tname = "LIVE"
        if self.tape_t0 == 0 and playing:
            self.tape_t0 = now
        life = 750.0
        if playing:
            got = set()
            fresh = []
            if song is not None:
                for idx, hv in list(self.song_hits.items()):
                    t, midi = hv
                    if self.tape_song_seen.get(idx) != t:
                        self.tape_song_seen[idx] = t
                        if now - t < 200 and idx not in got:
                            got.add(idx); fresh.append((idx, midi, False))
            for idx in range(BANKS * PADS):
                cur = self.flash[idx]
                if cur > self.tape_seen[idx] and cur >= 3 and idx not in got:
                    got.add(idx); fresh.append((idx, self.root_of(idx), False))
                self.tape_seen[idx] = cur
            cur_keys = set(m for m, _ in self.sounding)
            for m in cur_keys - self.tape_keys_seen:
                fresh.append((self.selected, m, True))
            self.tape_keys_seen = cur_keys
            for idx, midi, keys in fresh[:6]:
                col = self.tape_hue(idx, midi, keys)
                if midi is not None and midi > 20:
                    fx = max(0.0, min(1.0, (midi - 36) / 48.0))
                else:
                    fx = (idx + 0.5) / (BANKS * PADS)
                self.tape_marks.append([sx + int(sw * fx), col, now, idx])
            self.tape_marks = self.tape_marks[-48:]
        else:
            self.tape_keys_seen = set(m for m, _ in self.sounding)
        self.tape_marks = [m for m in self.tape_marks if now - m[2] < life]
        # screen + scanlines
        self.fill(sx, sy, sw, sh, (8, 10, 12))
        for yy in range(sy, sy + sh, 4):
            self.fill(sx, yy, sw, 1, (0, 0, 0))
        self.frame(sx - 1, sy - 1, sw + 2, sh + 2, GRID)
        # waveform "signal"
        a = self.scope_samples()
        if a:
            npts = 200
            stepn = max(1, len(a) // npts)
            mid = sy + sh // 2
            amp = sh // 2 - 8
            heavy = self.tape_style == 2
            pts = [(sx + k * (sw - 1) // (npts - 1), mid - a[min(len(a) - 1, k * stepn)] * amp // 32768) for k in range(npts)]
            self.lines(pts, self._scale(accent, 1.0 if heavy else 0.4))
            if heavy:
                self.lines([(x + 2, y) for x, y in pts], self._scale(MAGENTA, 0.5))
        # notes
        if self.tape_style == 1:
            level = [0.0] * (BANKS * PADS)
            for x, col, born, idx in self.tape_marks:
                lv = 1.0 - (now - born) / life
                if lv > level[idx]:
                    level[idx] = lv
            cw = sw // (BANKS * PADS)
            for idx in range(BANKS * PADS):
                lv = level[idx]
                if lv <= 0:
                    continue
                h = int((sh - 20) * lv)
                self.fill(sx + idx * cw + 1, base_y - h, max(2, cw - 2), h, self._scale(self.tape_hue(idx, None, False), 0.35 + 0.65 * lv))
        else:
            for x, col, born, idx in self.tape_marks:
                f = (now - born) / life
                b = 1.0 - f
                y = base_y - int((sh - 26) * f)
                self.fill(x - 2, y, 5, int(16 * b) + 2, self._scale(col, 0.4 * b))
                self.fill(x - 3, y - 3, 7, 7, self._scale(col, 0.35 + 0.65 * b))
        # cassette header: reels, tape, play, timecode
        ang = now / (220.0 if playing else 100000.0)
        self.tape_reel(60, 52, 11, ang, accent)
        self.tape_reel(W - 60, 52, 11, ang, accent)
        self.fill(74, 51, W - 148, 2, self._scale(accent, 0.5))
        self.fill_poly([(96, 45), (96, 59), (108, 52)], accent if playing else DIM)
        self.text("SP", 114, 46, DIM, 2)
        if song is not None:
            secs = int(max(0, self.song_pos()) * 15.0 / song.bpm)
        else:
            secs = (now - self.tape_t0) // 1000 if self.tape_t0 else 0
        tc = "%d:%02d:%02d" % (secs // 60, secs % 60, (now // 40) % 30)
        self.text(tc, W // 2 - self.text_w(tc, 2) // 2, 46, INK if playing else DIM, 2)
        # tracking glitch on section change
        if song is not None:
            k = song.section_at(max(0, self.song_pos()))
            if k != self.tape_sec:
                self.tape_sec = k
                self.tape_glitch = now
        if now - self.tape_glitch < 220:
            gy = sy + (now * 7 % (sh - 30))
            self.fill(sx, gy, sw, 5, (210, 210, 220))
            self.fill(sx, gy + 6, sw, 2, self._scale(CYAN, 0.7))
            self.text("TRACKING", sx + 8, gy - 14, INK, 2)
        # bottom strip
        self.text(tname, sx, 380, accent, 2)
        label = ["STREAKS", "BARS", "SIGNAL"][self.tape_style]
        self.text(label, W - 16 - self.text_w(label, 2), 380, DIM, 2)
        if song is not None:
            nm = song.sections[self.tape_sec][0] if 0 <= self.tape_sec < len(song.sections) else ""
            tot = int(song.seconds())
            self.text("PART %s  %d BPM  %d:%02d / %d:%02d" % (nm, song.bpm, secs // 60, secs % 60, tot // 60, tot % 60), sx, 398, DIM, 2)
        else:
            self.text("PLAY PADS, KEYS OR A SONG TO SEE IT ON TAPE", sx, 398, DIM, 2)
        pw = sw // (BANKS * PADS)
        recent = {}
        for x, col, born, idx in self.tape_marks:
            recent[idx] = max(recent.get(idx, 0.0), 1.0 - (now - born) / life)
        for idx in range(BANKS * PADS):
            self.fill(sx + idx * pw, 418, pw - 1, 10, self._scale(self.tape_hue(idx, None, False), 0.2 + 0.8 * recent.get(idx, 0.0)))
        lvl = 0
        if a:
            lvl = max((abs(v) for v in a), default=0) * sw // 32768
        self.fill(sx, 434, sw, 6, (20, 20, 24))
        self.fill(sx, 434, lvl, 6, accent)
        self.flush_and_present()

    def draw_lib(self):
        self.chrome("^ V MOVE  > OPEN LOAD  < BACK  YXAB PAD  L2 R2 BANK")
        if not self.lib_folders:
            self.text("NO LIBRARY FOUND", 16, 60, ALERT, 3)
            self.text("COPY THE LIBRARY FOLDER TO SYNTHBOX/LIBRARY", 16, 96, DIM, 2)
            self.flush_and_present()
            return
        k = min(1.0, (self.sdl.SDL_GetTicks() - self.lib_glow_t0) / float(GLOW_MS))
        total = sum(len(self.lib_sounds(i)) for i in range(len(self.lib_folders)))
        self.text("LIBRARY", 16, 44, INK, 3)
        self.text("%d SOUNDS" % total, 140, 50, DIM, 2)
        y0, rh = 78, 24
        # folders on grey plates
        ftop = max(0, min(self.lib_fi - LIB_ROWS // 2, len(self.lib_folders) - LIB_ROWS))   # scroll when there are more folders than rows
        for j, folder in enumerate(self.lib_folders[ftop:ftop + LIB_ROWS]):
            i = ftop + j
            if i == self.lib_fi:
                state = 3 if self.lib_level == 0 else 2
            else:
                state = 0 if self.lib_level == 0 else 1
            self.plate(16, y0 + j * rh, 124, folder[:12], state, k)
        # sounds of the highlighted folder
        names = self.lib_sounds(self.lib_fi)
        top = max(0, min(self.lib_si - LIB_ROWS // 2, len(names) - LIB_ROWS))
        for j, fname in enumerate(names[top:top + LIB_ROWS]):
            i = top + j
            label = "%03d %s" % (i + 1, clean_name(fname))[:24]
            if self.lib_level == 1:
                state = 3 if i == self.lib_si else 0
            else:
                state = 1
            self.plate(148, y0 + j * rh, 236, label, state, k)
        if len(names) > LIB_ROWS:                      # scroll bar
            bar_h = LIB_ROWS * rh - 4
            self.fill(388, y0 - 4, 2, bar_h, GRID)
            self.fill(388, y0 - 4 + bar_h * top // len(names), 2, max(8, bar_h * LIB_ROWS // len(names)), DIM)
        # pad map: 6 banks x 4 pads, the target framed in acid
        mx, my, cw, ch = 424, 78, 50, 42
        self.text("PADS", mx - 20, 50, DIM, 2)
        for p in range(PADS):
            self.text(PAD_ORDER[p], mx + p * cw + 19, my - 14, DIM, 2)
        for b in range(BANKS):
            y = my + b * ch
            self.text("%d" % (b + 1), mx - 16, y + 12, ACID if b == self.selected // PADS else DIM, 2)
            for p in range(PADS):
                idx = b * PADS + p
                x = mx + p * cw
                name = self.names[idx] if idx < len(self.names) else "EMPTY"
                w1, _, w2 = name.partition(" ")
                if idx == self.selected:
                    self.fill(x, y, cw - 4, ch - 4, ACID)
                    self.text(w1[:5], x + 3, y + 6, BG, 2)
                    self.text(w2[:5], x + 3, y + 22, BG, 2)
                else:
                    lib = self.files[idx] is not None and str(self.files[idx]).startswith("lib/")
                    self.fill(x, y, cw - 4, ch - 4, (40, 40, 46) if lib else (26, 26, 30))
                    self.text(w1[:5], x + 3, y + 6, INK, 2)
                    self.text(w2[:5], x + 3, y + 22, DIM, 2)
                    if self.flash[idx]:
                        self.frame(x, y, cw - 4, ch - 4, INK, 1)
        # what is on the target now, and the highlighted sound's waveform
        cur = self.names[self.selected] if self.selected < len(self.names) else "EMPTY"
        tgt = "B%d %s: %s" % (self.selected // PADS + 1, PAD_ORDER[self.selected % PADS], cur)
        self.text(tgt[:26], mx - 20, my + BANKS * ch + 6, ACID, 2)
        if self.lib_note:
            self.text(self.lib_note, mx - 20, my + BANKS * ch + 26, INK, 2)
        wy, wh = 402, 36
        rel = self.lib_rel() if self.lib_level == 1 else None
        data = self.lib_read(rel) if rel else None
        if data:
            samples = array.array("h")
            samples.frombytes(data)
            n = len(samples)
            cols = (384 - 16) // 2
            col = ACID if k >= 1 else DIM
            for c in range(cols):
                seg = samples[c * n // cols:(c + 1) * n // cols] or samples[-1:]
                pk = max(max(seg), -min(seg))
                hgt = max(1, pk * (wh // 2) // 32768)
                self.fill(16 + c * 2, wy + wh // 2 - hgt, 1, 2 * hgt, col)
            info = "%.2f S" % (n / float(RATE))
            self.text(info, 384 - self.text_w(info, 2), wy - 14, DIM, 2)
        self.flush_and_present()

    def draw_seq(self):
        if self.seq_len_edit:
            self.chrome("< > LENGTH  HOLD FAST  V OK")
        else:
            self.chrome("< > STEP  YXAB SET  ^ PLAY  V LENGTH  L2 VIEW  R2 KIT")
        state = "PLAY" if self.seq_on else "STOP"
        self.text(state, 16, 44, ACID if self.seq_on else DIM, 4)
        info = "%d BPM  KIT B%d  STEP %02d/%d" % (self.bpm, self.seq_bank + 1, self.seq_cursor + 1, self.seq_len)
        self.text(info, W - 16 - self.text_w(info, 2), 52, INK, 2)
        if self.engine is None:
            self.text("SEQ NEEDS THE C ENGINE", 16, 100, ALERT, 2)
            self.text("SET ENGINE C IN SETTINGS.JSON", 16, 124, DIM, 2)
            self.flush_and_present()
            return
        n = self.seq_len
        view = self.seq_cursor // SEQ_VIEW
        first = view * SEQ_VIEW
        shown = min(SEQ_VIEW, n - first)
        playing = self.seq_step()
        # sub-view tabs: 1-16 / 17-32 / 33-36
        tx = 150
        for v in range(self.seq_views()):
            lab = "%d-%d" % (v * SEQ_VIEW + 1, min(n, (v + 1) * SEQ_VIEW))
            tw = self.text_w(lab, 2)
            if v == view:
                self.fill(tx - 5, 74, tw + 10, 16, ACID)
                self.text(lab, tx, 77, BG, 2)
            else:
                hot = playing >= 0 and playing // SEQ_VIEW == v
                self.text(lab, tx, 77, INK if hot else DIM, 2)
            tx += tw + 22
        if self.seq_views() > 1:
            self.text("L2", tx, 77, DIM, 2)
        bars = "%d STEPS = %s BAR%s" % (n, ("%g" % (n / 16.0)), "" if n == 16 else "S")
        if self.seq_len_edit:
            self.fill(150, 66, W - 166, 32, BG)
            self.frame(150, 66, W - 166, 32, ACID, 2)
            self.glow_text("< LENGTH %02d >" % n, 162, 73, 3, 1.0)
            self.text(bars, W - 26 - self.text_w(bars, 2), 77, INK, 2)
        x0, y0 = 150, 116
        cw = (W - 16 - x0) // SEQ_VIEW                   # always 29 px: 16 steps per view
        rh = 64
        for c in range(shown):
            step = first + c
            x = x0 + c * cw
            lab = "%d" % (step + 1)
            lx = x + max(0, (cw - 3 - self.text_w(lab, 2)) // 2)
            if step == self.seq_cursor:
                self.fill(x, y0 - 18, cw - 3, 14, ACID)
                self.text(lab, lx, y0 - 15, BG, 2)
            else:
                self.text(lab, lx, y0 - 15, INK if step % 4 == 0 else DIM, 2)
        for t in range(PADS):
            y = y0 + t * rh
            slot = self.seq_bank * PADS + t
            name = self.names[slot] if slot < len(self.names) else "EMPTY"
            self.text(PAD_ORDER[t], 16, y + 10, PAD_COLORS[t], 3)
            first_word, _, rest = name.partition(" ")
            self.text(first_word[:12], 44, y + 12, INK, 2)
            self.text(rest[:12], 44, y + 30, DIM, 2)
            for c in range(shown):
                step = first + c
                x = x0 + c * cw
                on = self.seq_masks[t] >> step & 1
                col = PAD_COLORS[t] if on else (GRID if step // 4 % 2 == 0 else (20, 20, 24))
                self.fill(x, y + 4, cw - 3, rh - 14, col)
                if step == playing:
                    self.fill(x, y + rh - 8, cw - 3, 4, ALERT if on else INK)
            self.fill(16, y + rh - 3, W - 32, 1, GRID)
        cx = x0 + (self.seq_cursor - first) * cw
        self.frame(cx - 2, y0 + 2, cw + 1, PADS * rh - 8, INK, 1)
        # overview of the whole pattern, the open sub-view framed
        oy = y0 + PADS * rh + 8
        ow = (W - 16 - x0) // n
        self.text("ALL", 16, oy + 2, DIM, 2)
        for st in range(n):
            x = x0 + st * ow
            hits = sum(self.seq_masks[t] >> st & 1 for t in range(PADS))
            col = ALERT if st == playing else (ACID if hits else GRID)
            hgt = 4 + 3 * hits
            self.fill(x, oy + 16 - hgt, max(1, ow - 1), hgt, col)
        self.frame(x0 + first * ow - 2, oy - 2, shown * ow + 3, 22, INK, 1)
        self.flush_and_present()

    def draw_keys(self):
        self.chrome("DPAD+YXAB NOTES  L2 R2 OCTAVE  L1 R1 PAGE")
        idx = self.selected
        name = self.names[idx] if idx < len(self.names) else "EMPTY"
        self.text("SOURCE", 16, 44, DIM, 2)
        self.text(name[:24], 16, 60, INK, 3)
        root = self.root_of(idx)
        if root is not None:
            cents = int(round(100 * (root - round(root))))
            info = "ROOT %s %+d C" % (self.note_name(root), cents)
        else:
            info = "NO PITCH, PLAYS AS C4"
        self.text(info, W - 16 - self.text_w(info, 2), 44, ACID if root is not None else DIM, 2)
        octv = "OCT %+d" % self.octave
        self.text(octv, W - 16 - self.text_w(octv, 2), 64, INK, 2)
        now = self.sdl.SDL_GetTicks()
        self.sounding = [(m, t) for (m, t) in self.sounding if t > now]
        on = set(m for m, _ in self.sounding)
        low = 48 + 12 * self.octave          # three octaves: one below the scale, the scale, one above
        whites = [n for n in range(low, low + 37) if n % 12 in (0, 2, 4, 5, 7, 9, 11)]
        kw = (W - 32) // len(whites)
        kx0 = (W - kw * len(whites)) // 2
        ky, kh = 92, 168
        playable = {60 + 12 * self.octave + st: lab for st, lab in zip(SCALE, ["<", "V", ">", "^", "Y", "B", "A", "X"])}
        xpos = {}
        for k, n in enumerate(whites):
            x = kx0 + k * kw
            xpos[n] = x
            self.fill(x + 1, ky, kw - 2, kh, ACID if n in on else INK)
            if n % 12 == 0:
                self.text("C%d" % (n // 12 - 1), x + 4, ky + kh - 16, BG, 2)
            if n in playable:
                self.fill(x + 2, ky + kh + 6, kw - 4, 18, ACID if n in on else GRID)
                lab = playable[n]
                self.text(lab, x + (kw - self.text_w(lab, 2)) // 2, ky + kh + 10, BG if n in on else INK, 2)
        bw = kw * 6 // 10
        for n in range(low, low + 37):
            if n % 12 in (1, 3, 6, 8, 10) and n - 1 in xpos:
                x = xpos[n - 1] + kw - bw // 2
                self.fill(x, ky, bw, kh * 6 // 10, ACID if n in on else BG)
                self.frame(x, ky, bw, kh * 6 // 10, DIM)
        if root is not None and low <= round(root) < low + 37:
            r = int(round(root))
            cx = xpos[r] + kw // 2 if r in xpos else xpos.get(r - 1, kx0) + kw
            self.fill(cx - 6, ky - 10, 12, 8, ALERT)
        if self.last_note is not None:
            hz = 440.0 * 2 ** ((self.last_note - 69) / 12.0)
            self.text(self.note_name(self.last_note), 16, 300, ACID if on else INK, 10)
            self.text("%.1f HZ" % hz, 16, 360, INK, 3)
        else:
            self.text("PLAY A NOTE", 16, 310, DIM, 3)
        ox, oy, ow, oh = 260, 296, W - 16 - 260, 140
        omid = oy + oh // 2
        self.frame(ox, oy, ow, oh, GRID)
        self.fill(ox + 1, omid, ow - 2, 1, GRID)
        a = self.scope_samples()
        if a:
            npts = 180
            stp = max(1, len(a) // npts)
            pts = [(ox + 2 + k * (ow - 4) // (npts - 1), omid - a[min(len(a) - 1, k * stp)] * (oh // 2 - 4) // 32768) for k in range(npts)]
            self.lines(pts, ACID)
        self.flush_and_present()

    def wave_columns(self, idx, cols):
        key = (idx, cols)
        if key in self.wave_cache:
            return self.wave_cache[key]
        data = self.sounds[idx] if idx < len(self.sounds) else None
        out = []
        if data:
            n = len(data) // 2
            step = max(1, n // cols)
            for c in range(cols):
                seg = data[c * step * 2:(c + 1) * step * 2]
                if not seg:
                    out.append((0, 0))
                elif audioop is not None:
                    out.append(audioop.minmax(seg, 2))
                else:
                    a = array.array("h")
                    a.frombytes(seg)
                    out.append((min(a), max(a)))
        self.wave_cache[key] = out
        return out

    def draw_wave(self):
        self.chrome("DPAD L/R START  U/D END  YXAB PLAY")
        idx = self.selected
        name = self.names[idx] if idx < len(self.names) else "EMPTY"
        data = self.sounds[idx] if idx < len(self.sounds) else None
        self.text("SOURCE", 16, 44, DIM, 2)
        self.text(name[:30], 16, 60, INK, 3)
        code = "S%02d / B%d %s" % (idx + 1, idx // PADS + 1, PAD_ORDER[idx % PADS])
        self.text(code, W - 16 - self.text_w(code, 2), 44, ACID, 2)
        bx, by, bw, bh = 16, 92, W - 32, 196
        mid = by + bh // 2
        self.frame(bx, by, bw, bh, GRID)
        for k in range(1, 10):
            self.fill(bx + k * bw // 10, by + 1, 1, bh - 2, GRID)
        self.fill(bx + 1, mid, bw - 2, 1, DIM)
        cols = bw - 4
        half = bh // 2 - 6
        raw_peak = (audioop.max(data, 2) if (data and audioop is not None) else 32767) or 32767
        zoom = min(8.0, 32767 / raw_peak)
        span = int(32768 / zoom)
        full = len(data) // 2 if data else 1
        t0, t1 = self.trim_of(idx)
        c0, c1 = cols * t0 // full, cols * t1 // full
        for c, (lo, hi) in enumerate(self.wave_columns(idx, cols)):
            top = mid - hi * half // span
            bot = mid - lo * half // span
            self.fill(bx + 2 + c, top, 1, max(1, bot - top), ACID if c0 <= c < c1 else DIM)
        if data and (t0 > 0 or t1 < full):
            for c, label in ((c0, "S"), (min(c1, cols - 1), "E")):
                self.fill(bx + 2 + c, by + 1, 2, bh - 2, ALERT)
                self.fill(bx + 2 + c - (14 if label == "E" else 0), by + 1, 14, 14, ALERT)
                self.text(label, bx + 2 + c - (11 if label == "E" else -3), by + 3, BG, 2)
        frac = self.play_fraction(idx)
        if frac is not None:
            self.fill(bx + 2 + int(cols * frac), by + 1, 2, bh - 2, INK)
        self.ticks(bx, by, bw, bh, INK)
        n = len(data) // 2 if data else 0
        peak = 0
        if data:
            peak = (audioop.max(data, 2) if audioop is not None else 0) * 100 // 32768
        if data and (t0 > 0 or t1 < full):
            stats = "TRIM %04d-%04d MS  LEN %04d MS  PEAK %03d%%" % (t0 * 1000 // RATE, t1 * 1000 // RATE, (t1 - t0) * 1000 // RATE, peak)
        else:
            stats = "LEN %04d MS  PEAK %03d%%  ZOOM X%.1f  UNTRIMMED" % (n * 1000 // RATE, peak, zoom)
        self.text(stats, 16, 300, INK, 2)
        self.text("OUT", 16, 330, DIM, 2)
        ox, oy, ow, oh = 16, 346, W - 32, 92
        omid = oy + oh // 2
        self.frame(ox, oy, ow, oh, GRID)
        self.fill(ox + 1, omid, ow - 2, 1, GRID)
        a = self.scope_samples()
        if a:
            npts = 240
            step = max(1, len(a) // npts)
            pts = [(ox + 2 + k * (ow - 4) // (npts - 1), omid - a[min(len(a) - 1, k * step)] * (oh // 2 - 4) // 32768)
                   for k in range(npts)]
            self.lines(pts, ACID)
        else:
            self.text("IDLE", ox + 8, oy + 8, DIM, 2)
        self.flush_and_present()

    def draw_list(self):
        self.chrome("YXAB PLAY  L1 R1 PAGE  L/R BANK")
        for idx in range(BANKS * PADS):
            col, row = divmod(idx, 12)
            x, y = 16 + col * 312, 44 + row * 30
            if idx // PADS == self.bank:
                self.fill(x, y, 4, 22, ACID)
            name = self.names[idx] if idx < len(self.names) else "EMPTY"
            data = self.sounds[idx] if idx < len(self.sounds) else None
            color = ACID if self.flash[idx] > 0 or idx == self.selected else (INK if data else DIM)
            self.text("%02d" % (idx + 1), x + 12, y + 6, DIM, 2)
            self.text(name[:22], x + 40, y + 6, color, 2)
            if data:
                a, b = self.trim_of(idx)
                ms = ("%04d" if b - a == len(data) // 2 else "%04d*") % ((b - a) * 1000 // RATE)
            else:
                ms = "----"
            self.text(ms, x + 296 - self.text_w(ms, 2), y + 6, DIM, 2)
            self.fill(x + 12, y + 26, 284, 1, GRID)
        if self.engine is not None:
            sysline = "ENGINE C  LAT %d (%d MS)  VOICES %d/8" % (self.latency, self.latency * 1000 // RATE, self.engine.sb_active())
        else:
            sysline = "ENGINE PY  BUF %d  VOICES %d/%d  MIX %s" % (self.queue_bytes // 2, len(self.voices), MAX_VOICES, "C" if audioop else "PY")
        self.text(sysline, 16, 404, DIM, 2)
        sysline = "DRAW %d MS  AUDIO %s  LAST INPUT: %s" % (self.draw_ms, "OK" if self.dev else "NONE", self.last_raw)
        self.text(sysline, 16, 424, DIM, 2)
        self.flush_and_present()

    def draw_learn(self):
        self.fill(0, 0, W, H, BG)
        self.emblem(24, 16, 10)
        self.text("SYNTHBOX/CORE-3", 40, 10, INK, 2)
        step = "LEARN %02d/%02d" % (min(self.step + 1, len(self.steps)), len(self.steps))
        self.text(step, W - 16 - self.text_w(step, 2), 10, ACID, 2)
        self.fill(16, 30, W - 32, 1, DIM)
        if self.step < len(self.steps):
            self.text("PRESS", 16, 120, DIM, 4)
            if self.partial and self.relearn_reason:
                self.text(self.relearn_reason, 16, 90, ALERT if "OVERLAP" in self.relearn_reason else INK, 2)
            self.text(self.steps[self.step][0], 16, 160, ACID, 10)
        else:
            self.text("DONE", 16, 140, ACID, 12)
        self.text("LAST  " + self.last_raw, 16, 330, INK, 2)
        self.fill(16, 449, W - 32, 1, GRID)
        self.text("HOLD 3 BUTTONS 2 SEC TO QUIT", 16, 458, DIM, 2)
        self.stripes(W - 16 - 72, 457, 72, 12, ACID)
        self.flush_and_present()

    def flush_and_present(self):
        self.flush()
        self.sdl.SDL_RenderPresent(self.ren)
        for k, f in enumerate(self.flash):
            if f:
                self.flash[k] = f - 1
        self.dirty = any(self.flash) or (self.page in (1, 3, 4, 5, 6) and self.is_playing()) or \
            (self.page == KEYS_PAGE and bool(self.sounding)) or \
            (self.page == TAPE_PAGE and (self.is_playing() or self.song_play or bool(self.tape_marks)))

    def draw(self):
        if self.learn:
            self.draw_learn()
        elif self.page == 0:
            self.draw_pads()
        elif self.page == 1:
            self.draw_wave()
        elif self.page == 2:
            self.draw_list()
        elif self.page == REC_PAGE:
            self.draw_rec()
        elif self.page == KEYS_PAGE:
            self.draw_keys()
        elif self.page == FX_PAGE:
            self.draw_fx()
        elif self.page == SEQ_PAGE:
            self.draw_seq()
        elif self.page == SONG_PAGE:
            self.draw_song()
        elif self.page == MIX_PAGE:
            self.draw_mix()
        elif self.page == TAPE_PAGE:
            self.draw_tape()
        else:
            self.draw_lib()

    def load_poster(self):
        """the boot poster: boot_poster.bmp (640x480) next to this file, plus where its loading bar is"""
        path = os.path.join(HERE, "boot_poster.bmp")
        if not os.path.exists(path):
            return
        surf = self.sdl.SDL_LoadBMP_RW(self.sdl.SDL_RWFromFile(path.encode(), b"rb"), 1)
        if not surf:
            step("poster not loaded: %s" % self.sdl.SDL_GetError())
            return
        self.poster = self.sdl.SDL_CreateTextureFromSurface(self.ren, surf)
        self.sdl.SDL_FreeSurface(surf)
        self.poster_term = (365, 83, 244, 356)
        try:
            with open(os.path.join(HERE, "boot_poster.json")) as f:
                b = json.load(f)["term"]
                self.poster_term = (int(b["x"]), int(b["y"]), int(b["w"]), int(b["h"]))
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def boot_lines(self):
        """the boot log the poster's terminal types out, from what was really loaded"""
        lines = [("SBX CORE-3 // BOOT", INK),
                 ("> AUDIO %s 22050 HZ" % ("C ENGINE" if self.engine is not None else "PY MIXER"), ACID),
                 ("> LOAD SAMPLES", ACID)]
        for k, name in enumerate(self.names[:BANKS * PADS]):
            ok = "OK" if k < len(self.sounds) and self.sounds[k] else "--"
            lines.append(("%04X S%02d %-14s %s" % (0x1000 + k * 0x40, k + 1, name[:14], ok), DIM))
        total = sum(len(self.lib_sounds(i)) for i in range(len(self.lib_folders)))
        kit = sum(1 for f in self.files if f and str(f).startswith("lib/"))
        lines += [("> LIBRARY %d SOUNDS / KIT %d" % (total, kit), ACID),
                  ("> SEQ %d STEPS  %d BPM" % (self.seq_len, self.bpm), ACID),
                  ("> FX %s" % FX_LIST[self.fx][0], ACID),
                  ("> CORE ONLINE", ACID),
                  ("READY", INK)]
        return lines

    def hold_poster(self):
        """keep the boot poster up for splash_seconds, filling its loading bar; any button skips it"""
        if not self.poster:
            return
        sdl = self.sdl
        ev = SDLEvent()
        skipped = False
        log = self.boot_lines()
        tx, ty, tw, th = self.poster_term
        row = 13
        rows = th // row - 2                              # last rows hold the progress line
        while not skipped:
            now = sdl.SDL_GetTicks()
            done = (now - self.poster_t0) / float(self.splash_ms)
            if done >= 1:
                break
            while sdl.SDL_PollEvent(ctypes.byref(ev)):
                etype = struct.unpack_from("<I", bytes(ev.data), 0)[0]
                if etype in (SDL_JOYBUTTONDOWN, SDL_KEYDOWN):
                    skipped = True
                elif etype == SDL_QUIT:
                    self.running = False
                    skipped = True
            sdl.SDL_RenderCopy(self.ren, self.poster, None, None)
            shown = log[:min(len(log), 1 + int(done * 1.15 * len(log)))]
            for i, (text, col) in enumerate(shown[-rows:]):
                self.text(text[:tw // 8], tx, ty + i * row, col, 2)
            if (now // 250) % 2:                          # blinking cursor after the last line
                last = shown[-rows:]
                cy = ty + (len(last) - 1) * row
                self.fill(tx + min(tw - 8, self.text_w(last[-1][0][:tw // 8], 2) + 6), cy, 6, 10, ACID)
            cells = 18
            full = int(cells * min(1.0, done))
            bar = "LOAD (%s%s) %3d%%" % ("*" * full, "-" * (cells - full), int(100 * min(1.0, done)))
            self.text(bar, tx, ty + th - row, ACID, 2)
            self.flush()
            sdl.SDL_RenderPresent(self.ren)
            sdl.SDL_Delay(30)
        step("poster %s after %d ms" % ("skipped" if skipped else "shown", sdl.SDL_GetTicks() - self.poster_t0))
        sdl.SDL_DestroyTexture(self.poster)
        self.poster = None
        self.dirty = True

    def run(self, max_frames=0, on_frame=None):
        self.hold_poster()
        try:
            self.take_handoff()
        except Exception:
            step("link: handoff failed:\n" + traceback.format_exc())
        n = 0
        last_draw = 0
        while self.running:
            try:
                self.pump_audio()
                self.poll()
                self.pump_audio()
                now = self.sdl.SDL_GetTicks()
                playing = self.is_playing()
                if playing != self.was_playing:
                    self.was_playing = playing
                    self.dirty = True
                if self.held_dir and self.page in (WAVE_PAGE, REC_PAGE, FX_PAGE, SEQ_PAGE, LIB_PAGE) and not self.learn:
                    held = now - self.held_t0
                    if held > 300 and now - self.held_last >= (50 if self.page == WAVE_PAGE else 90):
                        self.held_last = now
                        if self.page == WAVE_PAGE:
                            self.nudge_trim(self.held_dir[0], self.held_dir[1], fast=held > 1200)
                        elif self.page == LIB_PAGE:
                            if self.held_dir[1]:
                                self.lib_move(self.held_dir[1])
                        elif self.page == SEQ_PAGE:
                            if self.held_dir[0] and self.seq_len_edit:
                                self.seq_set_len(self.seq_len + self.held_dir[0] * (4 if held > 1200 else 1))
                            elif self.held_dir[0]:
                                self.seq_cursor = (self.seq_cursor + self.held_dir[0]) % self.seq_len
                                self.dirty = True
                        elif self.page == FX_PAGE:
                            if self.held_dir[0]:
                                self.set_fx(d1=self.held_dir[0] * (4 if held > 1200 else 1))
                        elif self.held_dir[0]:
                            self.set_metro(bpm=self.bpm + self.held_dir[0] * (5 if held > 1500 else 1))
                if self.page == FX_PAGE and self.fx and self.fx_frame() != getattr(self, "fx_frame_seen", 0):
                    self.fx_frame_seen = self.fx_frame()
                    self.dirty = True
                if self.page == LIB_PAGE and self.sdl.SDL_GetTicks() - self.lib_glow_t0 < GLOW_MS + 40:
                    self.dirty = True
                if self.song_play:
                    self.song_poll()
                if self.engine is not None and any(d["play"] for d in self.decks):
                    self.deck_poll()
                if self.seq_on:
                    st = self.seq_step()
                    if st != self.seq_seen:
                        self.seq_seen = st
                        if self.page == SEQ_PAGE:
                            self.dirty = True
                if self.metro_on:
                    b = self.metro_beat()
                    if b != self.metro_beat_seen_ui:
                        self.metro_beat_seen_ui = b
                        self.beat_t = now
                        self.beat_accent = (b - 1) % 4 == 0
                        self.dirty = True
                    elif now - self.beat_t >= 120 and now - self.beat_t < 200:
                        self.dirty = True
                if self.state_changed and now - self.state_changed > 800:
                    self.state_changed = 0
                    self.save_state()
                if self.trims_changed and now - self.trims_changed > 800:
                    self.trims_changed = 0
                    self.save_trims()
                if self.recording:
                    if self.engine is not None and not self.engine.sb_rec_on():
                        self.stop_rec()  # reached the maximum length
                    elif now - self.rec_drawn >= 200:
                        self.rec_drawn = now
                        self.dirty = True
                if self.dirty and now - last_draw >= 33:
                    t0 = self.sdl.SDL_GetTicks()
                    self.draw()
                    self.draw_ms = self.sdl.SDL_GetTicks() - t0
                    last_draw = now
                    self.pump_audio()
                self.errors = 0
            except Exception:
                # never crash out of the sampler: log it and keep going
                self.errors += 1
                step("error (kept running):\n" + traceback.format_exc())
                self.batches = []
                if self.errors > 50:
                    step("too many errors in a row, quitting")
                    break
            n += 1
            if on_frame:
                on_frame(self, n)
            if max_frames and n >= max_frames:
                break
            self.sdl.SDL_Delay(5)
        self.close()

    def close(self):
        if self.poster:
            self.sdl.SDL_DestroyTexture(self.poster)
            self.poster = None
        if self.state_changed:
            self.save_state()
        if self.engine is not None:
            self.engine.sb_metro(0, self.bpm)
            self.engine.sb_seq(0, self.bpm)
            for d in range(2):
                self.engine.sb_deck_play(d, 0, 0, 0)
        if self.trims_changed:
            self.save_trims()
        if self.recording:
            self.stop_rec()
        if self.saver is not None:
            self.saver.join(timeout=30)
        if self.dev:
            self.sdl.SDL_CloseAudioDevice(self.dev)
            self.dev = 0
        self.sdl.SDL_Quit()


def main():
    try:
        sdl = load_sdl()
    except OSError as e:
        print("Synthbox: %s" % e)
        return 2
    if "--selftest" in sys.argv:
        ok = sdl.SDL_Init(0) == 0
        sdl.SDL_Quit()
        print("Synthbox selftest: SDL2 %s" % ("ok" if ok else "failed"))
        return 0 if ok else 3
    watchdog = None
    if "--boot" in sys.argv:
        # at boot a stuck start must never leave a blank screen: give up and let the menu start
        def give_up():
            step("startup took longer than 15 s, exiting so the menu can start")
            os._exit(5)
        watchdog = threading.Timer(15.0, give_up)
        watchdog.daemon = True
        watchdog.start()
    try:
        app = App(sdl, "--learn" in sys.argv)
    except RuntimeError as e:
        step("start failed: %s" % e)
        return 4
    if watchdog is not None:
        watchdog.cancel()
    step("running")
    app.run()
    step("quit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
