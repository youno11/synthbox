"""Synthbox song files: a whole track as text the sampler can read, play and show.

A song is JSON:

    {"name": "LEVEL 1", "bpm": 120,
     "pads":  {"1Y": "START/01_phonk_kick.wav", "3B": "09 KEYS/013 KEYS MUSICBOX C5.wav"},
     "parts": {"beat": {"len": 16, "lanes": [{"pad": "1Y", "hits": "x.....x.x......."}]},
               "riff": {"lanes": [{"pad": "3B", "notes": "A4 . C5 . E5 . A4 .", "vol": 80}]}},
     "sections": [{"name": "INTRO", "bars": 4, "play": ["riff"], "fx": ["TAPE ECHO", 40, 40]}]}

pads      bank 1-6 + pad Y/X/A/B -> a sound, written like kit.json (library path, START/, REC/)
parts     short patterns; a lane plays one pad with hits (x = hit, o = soft hit, . = rest)
          or notes (A3, C#4, Eb5, . = rest), one token per `step` sixteenths (default 1)
sections  the order of the track: each plays some parts for `bars` bars (16 steps a bar),
          every part looping from the start of the section, with one effect for the section
"""
import json

PAD_ORDER = ["Y", "X", "A", "B"]
BANKS = 6
NOTE_BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def pad_slot(key):
    """'2X' -> slot 5 (bank 2, pad X)"""
    key = str(key).strip().upper()
    if len(key) != 2 or not key[0].isdigit() or key[1] not in PAD_ORDER:
        raise ValueError("pad %r: write it as bank and pad, like 1Y or 4B" % key)
    bank = int(key[0])
    if not 1 <= bank <= BANKS:
        raise ValueError("pad %r: bank must be 1-%d" % (key, BANKS))
    return (bank - 1) * 4 + PAD_ORDER.index(key[1])


def slot_name(slot):
    return "%d%s" % (slot // 4 + 1, PAD_ORDER[slot % 4])


def note_midi(tok):
    """'A3' -> 57, 'C#4' -> 61, 'Eb5' -> 75"""
    t = tok.strip()
    if not t or t[0].upper() not in NOTE_BASE:
        raise ValueError("note %r" % tok)
    n = NOTE_BASE[t[0].upper()]
    i = 1
    while i < len(t) and t[i] in "#b":
        n += 1 if t[i] == "#" else -1
        i += 1
    try:
        octave = int(t[i:])
    except ValueError:
        raise ValueError("note %r: needs an octave, like A3" % tok)
    return 12 * (octave + 1) + n


def lane_events(lane):
    """(offset, midi or None, volume 0..1) for one pass of a lane, and its length in steps"""
    step = int(lane.get("step", 1))
    if step < 1:
        raise ValueError("step must be 1 or more")
    vol = float(lane.get("vol", 100)) / 100.0
    out = []
    if "notes" in lane:
        toks = str(lane["notes"]).split()
        for k, tok in enumerate(toks):
            if tok in (".", "-", "_"):
                continue
            out.append((k * step, note_midi(tok), vol))
        return out, len(toks) * step
    hits = "".join(str(lane.get("hits", "")).split())
    for k, c in enumerate(hits):
        if c in "xX":
            out.append((k * step, None, vol))
        elif c in "oO":
            out.append((k * step, None, vol * 0.55))
        elif c not in ".-_":
            raise ValueError("hits may only hold x, o and .")
    return out, len(hits) * step


class Song:
    def __init__(self, data):
        if not isinstance(data, dict):
            raise ValueError("a song is a JSON object")
        self.name = str(data.get("name", "SONG"))[:24]
        self.bpm = int(data.get("bpm", 120))
        if not 30 <= self.bpm <= 300:
            raise ValueError("bpm must be 30-300")
        self.pads = {pad_slot(k): str(v) for k, v in dict(data.get("pads", {})).items()}
        parts = {}
        for pname, part in dict(data.get("parts", {})).items():
            lanes = []
            longest = 0
            for lane in part.get("lanes", []):
                slot = pad_slot(lane["pad"])
                evs, n = lane_events(lane)
                lanes.append((slot, evs, n))
                longest = max(longest, n)
            plen = int(part.get("len", longest or 16))
            parts[pname] = (plen, lanes)
        self.parts = parts
        self.events = []      # (step, slot, midi or None, volume 0..1), sorted by step
        self.fx = []          # (step, effect name, knob 1, knob 2)
        self.sections = []    # (name, first step, steps, part names)
        pos = 0
        for sec in data.get("sections", []):
            steps = int(round(float(sec.get("bars", 4)) * 16))
            if steps <= 0:
                continue
            names = [p for p in sec.get("play", []) if p in parts]
            missing = [p for p in sec.get("play", []) if p not in parts]
            if missing:
                raise ValueError("section %s plays unknown part %s" % (sec.get("name"), missing[0]))
            fx = sec.get("fx")
            if fx:
                fx = list(fx) + [50, 50]
                self.fx.append((pos, str(fx[0]).upper(), int(fx[1]), int(fx[2])))
            else:
                self.fx.append((pos, "OFF", 50, 50))
            for pname in names:
                plen, lanes = parts[pname]
                for slot, evs, n in lanes:
                    rep = 0
                    while rep * plen < steps:
                        for off, midi, vol in evs:
                            s = rep * plen + off
                            if off < plen and s < steps:
                                self.events.append((pos + s, slot, midi, vol))
                        rep += 1
            self.sections.append((str(sec.get("name", "PART"))[:12], pos, steps, names))
            pos += steps
        if not self.sections:
            raise ValueError("a song needs at least one section")
        self.events.sort(key=lambda e: (e[0], e[1]))
        self.total = pos

    def section_at(self, step):
        for k, (name, start, steps, names) in enumerate(self.sections):
            if start <= step < start + steps:
                return k
        return len(self.sections) - 1

    def seconds(self):
        return self.total * 15.0 / self.bpm


def load_song(path):
    with open(path) as f:
        return Song(json.load(f))
