"""Render Synthbox songs to WAV on a computer, with the same C engine the console runs.

    python3 tools-dev/render_song.py                 # every song in card/synthbox/songs -> renders/
    python3 tools-dev/render_song.py --roots         # print the detected note of each pitched pad

The console starts from its own kit; here the 24 starting samples sit on the pads, and
each song's "pads" replace them, exactly as the SONG page does.
"""
import array
import ctypes
import glob
import os
import sys
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "card", "synthbox", "app")
CARD = os.path.join(ROOT, "card", "synthbox")
sys.path.insert(0, APP)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import synthbox_song  # noqa: E402
import synthbox_sampler as sb  # noqa: E402

RATE = sb.RATE


def engine():
    lib = ctypes.CDLL(os.path.join(APP, "libsynthbox_x86_64.so"))
    assert lib.sb_version() == 10, "engine version"
    i16p = ctypes.POINTER(ctypes.c_int16)
    lib.sb_load.argtypes = [ctypes.c_int, i16p, ctypes.c_int]
    lib.sb_song_add.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_uint, ctypes.c_int]
    lib.sb_song_fx.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lib.sb_song_play.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
    lib.sb_callback.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    lib.sb_detect_period.argtypes = [ctypes.c_int]
    lib.sb_fx.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    return lib


def resolve(rel):
    rel = str(rel)
    if rel.startswith("START/"):
        return os.path.join(CARD, "samples", rel[6:])
    if rel.startswith("REC/"):
        return os.path.join(CARD, "recordings", rel[4:])
    return os.path.join(CARD, "library", rel)


def read(path):
    data = sb.read_wav(path)
    if data is None:
        raise OSError("cannot read " + path)
    return data[:RATE * sb.LIB_MAX_SEC]


class Rig:
    def __init__(self):
        self.lib = engine()
        self.bufs = {}
        self.names = {}
        starts = sorted(glob.glob(os.path.join(CARD, "samples", "*.wav")))[:24]
        for slot, path in enumerate(starts):
            self.put(slot, read(path), os.path.basename(path))

    def put(self, slot, data, name):
        buf = (ctypes.c_int16 * len(data))(*data)
        self.lib.sb_load(slot, buf, len(buf))
        self.bufs[slot] = buf
        self.names[slot] = name

    def root(self, slot):
        p = self.lib.sb_detect_period(slot) / 100.0
        if p <= 0:
            return None
        import math
        return 69 + 12 * math.log2(RATE / p / 440.0)

    def load_song(self, song):
        for slot, rel in song.pads.items():
            self.put(slot, read(resolve(rel)), os.path.basename(rel))
        fx_index = {name: k for k, (name, _, _) in enumerate(sb.FX_LIST)}
        self.lib.sb_song_clear()
        roots = {}
        for st, slot, midi, vol in song.events:
            rate = 0
            if midi is not None:
                if slot not in roots:
                    roots[slot] = self.root(slot)
                r = roots[slot]
                rate = int(65536 * max(1 / 64.0, min(16.0, 2 ** ((midi - (r if r is not None else 60.0)) / 12.0))))
            self.lib.sb_song_add(st, slot, rate, int(255 * max(0.0, min(1.0, vol))))
        for st, name, c1, c2 in song.fx:
            if name not in fx_index:
                raise ValueError("unknown effect " + name)
            self.lib.sb_song_fx(st, fx_index[name], c1, c2)
        return roots

    def render(self, song, tail_s=3.0):
        self.lib.sb_song_play(1, song.bpm, 0, song.total)
        out = array.array("h")
        chunk = (ctypes.c_int16 * 1024)()
        tail = 0
        while True:
            self.lib.sb_callback(None, chunk, 2048)
            out.extend(chunk)
            if self.lib.sb_song_pos() < 0:
                tail += 1024
                if tail >= RATE * tail_s:
                    break
            if len(out) > RATE * 600:
                break
        self.lib.sb_fx(0, 50, 50, 120)
        return out


def write_wav(path, data):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())


def main():
    songs = sorted(glob.glob(os.path.join(CARD, "songs", "**", "*.json"), recursive=True))
    out_dir = os.path.join(ROOT, "renders")
    os.makedirs(out_dir, exist_ok=True)
    for path in songs:
        rig = Rig()
        song = synthbox_song.load_song(path)
        roots = rig.load_song(song)
        if "--only" in sys.argv and sys.argv[sys.argv.index("--only") + 1] not in path:
            continue
        if "--roots" in sys.argv:
            for slot, r in sorted(roots.items()):
                print("  %-24s %-28s root %s" % (os.path.basename(path), rig.names[slot], "none" if r is None else "%.2f (%s)" % (r, sb.App.note_name(r))))
            continue
        data = rig.render(song)
        peak = max(abs(min(data)), max(data)) if data else 0
        rel = os.path.relpath(path, os.path.join(CARD, "songs"))
        name = os.path.splitext(rel)[0]
        os.makedirs(os.path.dirname(os.path.join(out_dir, name + ".wav")), exist_ok=True)
        write_wav(os.path.join(out_dir, name + ".wav"), data)
        print("%-18s %5.1f s  peak %5.1f%%  events %d" % (name, len(data) / RATE, 100.0 * peak / 32768, len(song.events)))


if __name__ == "__main__":
    main()
