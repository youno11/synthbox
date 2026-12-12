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
import traceback
import struct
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

BG = (10, 11, 9)
INK = (226, 228, 216)
ACID = (198, 255, 0)
DIM = (96, 100, 90)
GRID = (40, 43, 37)
ALERT = (255, 72, 48)
PAGES = ["PADS", "WAVE", "LIST", "REC"]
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
    }
    for name, (res, args) in sig.items():
        f = getattr(lib, name)
        f.restype = res
        f.argtypes = args
    return lib


CARD_BUTTONS = "/roms/synthbox/buttons.json"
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
        if lib.sb_version() != 2:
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


def load_sounds():
    for d in (os.path.expanduser("~/synthbox/samples"), "/roms/synthbox/samples"):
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
    return "".join(c if c in FONT else " " for c in base).strip() or "SAMPLE"


class App:
    def __init__(self, sdl, learn):
        self.sdl = sdl
        self.learn = learn
        self.cfg = load_buttons()
        self.pad_by_button = {}
        for name, num in self.cfg.get("pads", {}).items():
            if name in PAD_ORDER:
                self.pad_by_button[int(num)] = PAD_ORDER.index(name)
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
        self.text("SYNTHBOX/MK-I  STARTING", 16, 220, ACID, 3)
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
                for k, data in enumerate(self.sounds):
                    if data:
                        buf = (ctypes.c_int16 * (len(data) // 2)).from_buffer_copy(data)
                        self.engine_bufs.append(buf)
                        engine.sb_load(k, buf, len(buf))
                engine.sb_set_volume(int(self.volume * 256))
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
        idx = self.bank * PADS + pad
        self.flash[idx] = 3
        self.row = pad
        self.selected = idx
        self.dirty = True
        data = self.sounds[idx] if idx < len(self.sounds) else None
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
            self.sdl.SDL_QueueAudio(self.dev, buf, len(buf))

    def move(self, dx, dy):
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
        """0..1 position of the newest voice of this pad, or None"""
        data = self.sounds[idx] if idx < len(self.sounds) else None
        if not data:
            return None
        if self.engine is not None:
            pos = self.engine.sb_voice_pos(idx)
            return None if pos < 0 else min(1.0, pos * 2 / len(data))
        for v in self.voices:
            if v[0] is data:
                return min(1.0, v[1] / len(data))
        return None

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
        if b in self.pad_by_button:
            self.trigger(self.pad_by_button[b])
        elif b == cfg.get("l1"):
            self.page = (self.page - 1) % len(PAGES)
        elif b == cfg.get("r1"):
            self.page = (self.page + 1) % len(PAGES)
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
            self.text("SYNTHBOX/MK-I", 16, 10, INK, 2)
        tx = 168
        for k, name in enumerate(PAGES):
            label = "%02d %s" % (k + 1, name)
            if k == self.page:
                self.fill(tx - 6, 5, self.text_w(label, 2) + 12, 20, ACID)
                self.text(label, tx, 10, BG, 2)
            else:
                self.text(label, tx, 10, DIM, 2)
            tx += 92
        vol = "VOL %03d" % round(self.volume * 100)
        self.text(vol, W - 16 - self.text_w(vol, 2), 10, INK, 2)
        self.fill(16, 30, W - 32, 1, DIM)
        self.fill(16, 449, W - 32, 1, GRID)
        self.text(legend, 16, 458, DIM, 2)
        self.stripes(W - 16 - 72, 457, 72, 12, ACID if self.is_playing() else GRID)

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
            self.text(letter, 16, ry + (ph - 15) // 2, ACID if p == self.row else INK, 3)
        for b in range(BANKS):
            for p in range(PADS):
                idx = b * PADS + p
                x, y = x0 + b * (pw + gap_x), y0 + p * (ph + gap_y)
                has = idx < len(self.sounds) and self.sounds[idx] is not None
                lit = self.flash[idx] > 0
                in_bank = b == self.bank
                if lit:
                    self.fill(x, y, pw, ph, ACID)
                elif has:
                    self.fill(x, y, pw, ph, GRID if in_bank else BG)
                if idx == self.selected:
                    self.frame(x - 3, y - 3, pw + 6, ph + 6, ACID, 3)
                self.frame(x, y, pw, ph, ACID if lit else (INK if in_bank and has else (DIM if has else GRID)))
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
        self.text("RECORDINGS  SYNTHBOX/RECORDINGS", 16, 244, DIM, 2)
        for k, (fname, secs, size) in enumerate(self.list_recordings()):
            y = 266 + k * 28
            if not fname:
                self.text("NONE YET", 16, y, DIM, 2)
                break
            label = os.path.splitext(fname)[0].upper().replace("_", " ")
            self.text(label, 16, y, ACID if k == 0 and self.last_saved.endswith("SAVED") else INK, 2)
            info = "%02d:%02d  %.1f MB" % (int(secs) // 60, int(secs) % 60, size / 1e6)
            self.text(info, W - 16 - self.text_w(info, 2), y, DIM, 2)
            self.fill(16, y + 16, W - 32, 1, GRID)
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
        self.chrome("YXAB PLAY  L1 R1 PAGE  L2 R2 VOL")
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
        for c, (lo, hi) in enumerate(self.wave_columns(idx, cols)):
            top = mid - hi * half // span
            bot = mid - lo * half // span
            self.fill(bx + 2 + c, top, 1, max(1, bot - top), ACID)
        frac = self.play_fraction(idx)
        if frac is not None:
            self.fill(bx + 2 + int(cols * frac), by + 1, 2, bh - 2, INK)
        self.ticks(bx, by, bw, bh, INK)
        n = len(data) // 2 if data else 0
        peak = 0
        if data:
            peak = (audioop.max(data, 2) if audioop is not None else 0) * 100 // 32768
        stats = "LEN %04d MS  PEAK %03d%%  ZOOM X%.1f  %d HZ  MONO" % (n * 1000 // RATE, peak, zoom, RATE)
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
            ms = "%04d" % (len(data) // 2 * 1000 // RATE) if data else "----"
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
        self.text("SYNTHBOX/MK-I", 16, 10, INK, 2)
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
        self.dirty = any(self.flash) or (self.page in (1, 3) and self.is_playing())

    def draw(self):
        if self.learn:
            self.draw_learn()
        elif self.page == 0:
            self.draw_pads()
        elif self.page == 1:
            self.draw_wave()
        elif self.page == 2:
            self.draw_list()
        else:
            self.draw_rec()

    def run(self, max_frames=0, on_frame=None):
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
