"""Usage: python3 tools-dev/make_library.py [output_dir]

Synthesizes the Synthbox sound library: 10 folders x 50 original one-shots (500 sounds).
Everything is generated from code with a fixed seed, so the library is the same every run.
Output: 22050 Hz mono 16-bit WAV in <output_dir>/<NN FOLDER>/<NNN NAME>.wav"""
import os
import sys
import wave

import numpy as np
from scipy.signal import lfilter

SR = 22050
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "card", "synthbox", "library")
PER_FOLDER = 50
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


# ---- building blocks -------------------------------------------------------------------
def t(sec):
    return np.arange(int(SR * sec)) / SR


def env(sec, decay, attack=0.0):
    e = np.exp(-t(sec) / max(decay, 1e-4))
    if attack > 0:
        n = min(len(e), int(SR * attack))
        e[:n] *= np.linspace(0, 1, n)
    return e


def sat(x, drive):
    return np.tanh(x * drive) / np.tanh(drive) if drive > 0 else x


def crush(x, bits, keep):
    q = 2 ** (bits - 1)
    y = np.round(x * q) / q
    idx = (np.arange(len(y)) // keep) * keep
    return y[np.minimum(idx, len(y) - 1)]


def lp1(x, cutoff):
    a = np.exp(-2 * np.pi * min(cutoff, SR * 0.45) / SR)
    return lfilter([1 - a], [1, -a], x)


def hp1(x, cutoff):
    return x - lp1(x, cutoff)


def biquad(x, kind, f, q):
    f = min(max(f, 20.0), SR * 0.45)
    w = 2 * np.pi * f / SR
    al = np.sin(w) / (2 * q)
    c = np.cos(w)
    if kind == "lp":
        b = [(1 - c) / 2, 1 - c, (1 - c) / 2]
    elif kind == "hp":
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]
    else:  # band-pass, 0 dB peak
        b = [al, 0, -al]
    a = [1 + al, -2 * c, 1 - al]
    return lfilter(np.array(b) / a[0], np.array(a) / a[0], x)


def sweep_lp(x, cut, q, block=64):
    """resonant low-pass whose cutoff follows the array cut, done in short blocks"""
    y = np.zeros_like(x)
    zi = np.zeros(2)
    for s in range(0, len(x), block):
        f = min(max(float(cut[min(s, len(cut) - 1)]), 30.0), SR * 0.45)
        w = 2 * np.pi * f / SR
        al = np.sin(w) / (2 * q)
        c = np.cos(w)
        b = np.array([(1 - c) / 2, 1 - c, (1 - c) / 2]) / (1 + al)
        a = np.array([1, -2 * c / (1 + al), (1 - al) / (1 + al)])
        y[s:s + block], zi = lfilter(b, a, x[s:s + block], zi=zi)
    return y


def phase(freq, sec):
    f = np.broadcast_to(np.asarray(freq, dtype=float), t(sec).shape)
    return np.cumsum(f) / SR


def sine(freq, sec):
    return np.sin(2 * np.pi * phase(freq, sec))


def saw(freq, sec):
    return 2 * (phase(freq, sec) % 1.0) - 1


def square(freq, sec, duty=0.5):
    return np.where((phase(freq, sec) % 1.0) < duty, 1.0, -1.0)


def tri(freq, sec):
    return 2 * np.abs(saw(freq, sec)) - 1


def room(x, amount, tail=0.6):
    pad = np.concatenate([x, np.zeros(int(SR * tail))])
    out = pad.copy()
    for d, g in ((1117, 0.6), (1277, 0.55), (1491, 0.5), (1617, 0.45)):
        out += amount * 0.25 * lfilter([1], np.r_[1, np.zeros(d - 1), -g], pad)
    return out


def midi_hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def note_name(n):
    return "%s%d" % (NOTES[n % 12], n // 12 - 1)


def fit(x, sec):
    n = int(SR * sec)
    return x[:n] if len(x) >= n else np.concatenate([x, np.zeros(n - len(x))])


# ---- generators: each returns (audio, tag) for index i --------------------------------
def kick(r, i):
    sec = r.uniform(0.25, 0.9)
    hi, lo = r.uniform(120, 260), r.uniform(38, 62)
    pitch = lo + (hi - lo) * np.exp(-t(sec) / r.uniform(0.02, 0.06))
    body = sine(pitch, sec) * env(sec, r.uniform(0.08, 0.45))
    click = biquad(r.uniform(-1, 1, int(SR * 0.004)), "bp", r.uniform(2000, 5000), 0.8)
    body[:len(click)] += click * r.uniform(0.2, 0.9)
    drive = r.choice([1.0, 2.0, 4.0, 8.0])
    x = sat(body, drive)
    tag = ["DEEP", "PUNCH", "BOOM", "TIGHT"][int(hi > 190) + 2 * int(sec < 0.45)]
    if drive >= 8:
        tag = "DIRTY"
    if r.random() < 0.2:
        x = crush(x, 8, 2)
        tag = "CRUSH"
    return x, tag


def snare(r, i):
    sec = r.uniform(0.15, 0.5)
    f0 = r.uniform(150, 260)
    tone = sine(f0 * (1 + 0.5 * np.exp(-t(sec) / 0.01)), sec) * env(sec, r.uniform(0.03, 0.08))
    nz = biquad(r.uniform(-1, 1, len(tone)), "bp", r.uniform(1800, 6000), r.uniform(0.4, 1.2))
    nz *= env(sec, r.uniform(0.05, 0.2))
    x = sat(tone * r.uniform(0.4, 1.0) + nz, r.choice([1.0, 2.5, 5.0]))
    tag = "TIGHT" if sec < 0.25 else "FAT"
    if r.random() < 0.3:
        x = room(x, 0.5, 0.4)
        tag = "ROOM"
    if r.random() < 0.25:
        x = crush(x, 7, 3)
        tag = "LOFI"
    return x, tag


def clap(r, i):
    sec = r.uniform(0.3, 0.7)
    x = np.zeros(int(SR * sec))
    bursts = r.integers(3, 6)
    for b in range(bursts):
        off = int(SR * b * r.uniform(0.007, 0.014))
        d = 0.012 if b < bursts - 1 else r.uniform(0.08, 0.25)
        n = len(x) - off
        x[off:] += r.uniform(-1, 1, n) * np.exp(-np.arange(n) / SR / d)
    x = biquad(x, "bp", r.uniform(900, 2200), r.uniform(0.6, 1.5))
    tag = "WIDE" if bursts > 4 else "SNAP"
    if r.random() < 0.35:
        x = room(x, 0.6, 0.5)
        tag = "HALL"
    return sat(x, 2.0), tag


def hat(r, i):
    is_open = i % 3 == 2
    sec = r.uniform(0.35, 0.8) if is_open else r.uniform(0.05, 0.14)
    base = r.uniform(280, 420)
    metal = sum(square(base * k, sec) for k in (1.0, 1.4471, 1.6170, 1.9265, 2.5028, 2.6637))
    nz = r.uniform(-1, 1, len(metal)) * r.uniform(0.3, 1.2)
    x = biquad(metal / 6 + nz, "hp", r.uniform(6000, 8500), 0.7)
    x *= env(sec, sec / r.uniform(2.5, 5))
    tag = "OPEN" if is_open else ["CLOSED", "TICK", "MEMPHIS"][i % 3 if i % 3 < 2 else 0]
    if r.random() < 0.2:
        x = crush(x, 6, 2)
        tag = "CRUSH"
    return x, tag


def perc(r, i):
    kind = i % 6
    if kind == 0:                      # cowbell
        sec = r.uniform(0.3, 0.7)
        f = r.uniform(520, 820)
        x = biquad(square(f, sec) + square(f * 1.48, sec), "bp", f * 1.6, 1.5) * env(sec, r.uniform(0.08, 0.25))
        return x, "COWBELL"
    if kind == 1:                      # rim / clave
        sec = 0.12
        f = r.uniform(1500, 2600)
        return sine(f, sec) * env(sec, 0.012) + biquad(r.uniform(-1, 1, int(SR * sec)), "bp", f, 3) * env(sec, 0.006), "RIM"
    if kind == 2:                      # tom
        sec = r.uniform(0.3, 0.7)
        f = r.uniform(80, 220)
        return sat(sine(f * (1 + 0.6 * np.exp(-t(sec) / 0.03)), sec) * env(sec, r.uniform(0.1, 0.3)), 1.5), "TOM"
    if kind == 3:                      # wood block
        sec = 0.15
        f = r.uniform(700, 1400)
        return sine(f, sec) * env(sec, 0.02) + 0.5 * sine(f * 2.7, sec) * env(sec, 0.01), "BLOCK"
    if kind == 4:                      # shaker
        sec = r.uniform(0.12, 0.25)
        e = np.sin(np.pi * np.linspace(0, 1, int(SR * sec))) ** 2
        return biquad(r.uniform(-1, 1, len(e)), "hp", 5000, 0.7) * e, "SHAKER"
    sec = r.uniform(0.2, 0.45)         # conga
    f = r.uniform(180, 380)
    x = sine(f * (1 + 0.25 * np.exp(-t(sec) / 0.015)), sec) * env(sec, r.uniform(0.06, 0.15))
    return x, "CONGA"


def bass808(r, i):
    n = 24 + i % 24                    # C1 .. B2
    sec = r.uniform(0.8, 1.6)
    f = midi_hz(n)
    glide = r.random() < 0.3
    freq = np.full(int(SR * sec), f)
    if glide:
        k = int(SR * 0.12)
        freq[:k] = np.linspace(f * 2 ** (r.choice([-5, 5, 7, 12]) / 12), f, k)
    x = sine(freq * (1 + 0.15 * np.exp(-t(sec) / 0.02)), sec) * env(sec, r.uniform(0.3, 0.9))
    x = sat(x, r.choice([1.5, 3.0, 6.0]))
    return x, "%s%s" % (note_name(n), " GLIDE" if glide else "")


def bass(r, i):
    n = 33 + i % 24                    # A1 .. G#3
    f = midi_hz(n)
    sec = r.uniform(0.3, 0.8)
    kind = i % 4
    if kind == 0:                      # acid
        osc = saw(f, sec) if r.random() < 0.6 else square(f, sec)
        cut = 200 + r.uniform(800, 3500) * np.exp(-t(sec) / r.uniform(0.05, 0.2))
        x = sat(sweep_lp(osc, cut, r.uniform(3, 9)), 2.5) * env(sec, sec * 0.6)
        return x, "ACID " + note_name(n)
    if kind == 1:                      # reese
        x = saw(f, sec) + saw(f * 1.007, sec) + saw(f * 0.994, sec)
        return biquad(x / 3, "lp", r.uniform(500, 1400), 0.8) * env(sec, sec, 0.01), "REESE " + note_name(n)
    if kind == 2:                      # fm
        mod = sine(f * r.choice([1, 2, 3]), sec) * r.uniform(1, 4) * env(sec, 0.1)
        return np.sin(2 * np.pi * phase(f, sec) + mod) * env(sec, sec * 0.5), "FM " + note_name(n)
    x = sine(f, sec) + 0.3 * tri(f * 2, sec)  # sub
    return x * env(sec, sec * 0.7, 0.005), "SUB " + note_name(n)


CHORDS = {"MIN7": [0, 3, 7, 10], "MAJ7": [0, 4, 7, 11], "MIN9": [0, 3, 7, 10, 14], "SUS2": [0, 2, 7],
          "MIN": [0, 3, 7], "DIM": [0, 3, 6]}


def synth(r, i):
    n = 48 + i % 12
    kind = i % 3
    if kind == 0:                      # chord stab
        name = list(CHORDS)[i // 3 % len(CHORDS)]
        sec = r.uniform(0.4, 0.9)
        x = sum(saw(midi_hz(n + k), sec) for k in CHORDS[name])
        cut = 300 + 4000 * np.exp(-t(sec) / r.uniform(0.06, 0.2))
        x = sweep_lp(x / len(CHORDS[name]), cut, 1.2) * env(sec, sec * 0.5)
        return x, "STAB %s %s" % (NOTES[n % 12], name)
    if kind == 1:                      # pluck
        sec = r.uniform(0.3, 0.7)
        x = square(midi_hz(n + 12), sec, r.uniform(0.2, 0.5))
        cut = 200 + 6000 * np.exp(-t(sec) / r.uniform(0.02, 0.06))
        return sweep_lp(x, cut, 2.0) * env(sec, sec * 0.4), "PLUCK " + note_name(n + 12)
    sec = r.uniform(0.6, 1.1)          # lead
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.5 * t(sec))
    x = saw(midi_hz(n + 12) * vib, sec) + 0.5 * square(midi_hz(n + 12) * 1.003 * vib, sec)
    return biquad(x, "lp", r.uniform(1500, 4000), 1.0) * env(sec, sec, 0.01), "LEAD " + note_name(n + 12)


def keys(r, i):
    n = 60 + i % 12
    f = midi_hz(n)
    kind = i % 5
    if kind == 0:                      # fm bell
        sec = 1.4
        ratio = r.choice([1.4, 2.0, 3.5, 2.76])
        mod = sine(f * ratio, sec) * r.uniform(2, 6) * env(sec, 0.25)
        return np.sin(2 * np.pi * phase(f, sec) + mod) * env(sec, 0.5), "BELL " + note_name(n)
    if kind == 1:                      # electric piano
        sec = 1.2
        mod = sine(f, sec) * 1.5 * env(sec, 0.15)
        x = np.sin(2 * np.pi * phase(f, sec) + mod) + 0.2 * sine(f * 4, sec) * env(sec, 0.05)
        return x * env(sec, 0.6), "EPIANO " + note_name(n)
    if kind == 2:                      # music box
        sec = 1.0
        x = sine(f * 2, sec) + 0.4 * sine(f * 6.1, sec) * env(sec, 0.08)
        return x * env(sec, 0.35), "MUSICBOX " + note_name(n + 12)
    if kind == 3:                      # organ
        sec = 0.9
        x = sum(a * sine(f * h, sec) for h, a in ((0.5, 0.6), (1, 1), (2, 0.5), (3, 0.3), (4, 0.2)))
        return x * env(sec, 5, 0.01) * np.linspace(1, 0.7, len(x)), "ORGAN " + note_name(n)
    sec = 1.8                          # pad
    name = list(CHORDS)[i // 5 % len(CHORDS)]
    x = sum(saw(midi_hz(n - 12 + k) * (1 + d), sec) for k in CHORDS[name] for d in (-0.004, 0.004))
    x = biquad(x, "lp", 1200, 0.7) * np.minimum(1, t(sec) / 0.4) * np.minimum(1, (sec - t(sec)) / 0.5)
    return x, "PAD %s %s" % (NOTES[n % 12], name)


def fx(r, i):
    kind = i % 7
    if kind == 0:                      # riser
        sec = r.uniform(1.0, 2.0)
        cut = 300 * (40 ** (t(sec) / sec))
        return sweep_lp(r.uniform(-1, 1, int(SR * sec)), cut, 2.0) * (t(sec) / sec) ** 2, "RISER"
    if kind == 1:                      # downlifter
        sec = r.uniform(0.8, 1.6)
        return sine(2000 * (0.02 ** (t(sec) / sec)), sec) * env(sec, sec / 3) * 0.7, "DROP"
    if kind == 2:                      # impact
        sec = 1.2
        boom = sine(50 * (1 + 2 * np.exp(-t(sec) / 0.05)), sec) * env(sec, 0.4)
        nz = lp1(r.uniform(-1, 1, int(SR * sec)), 2500) * env(sec, 0.15)
        return room(sat(boom + nz, 3), 0.5, 0.6), "IMPACT"
    if kind == 3:                      # laser
        sec = r.uniform(0.2, 0.5)
        return square(r.uniform(1500, 3000) * (0.1 ** (t(sec) / sec)), sec) * env(sec, sec / 2) * 0.5, "LASER"
    if kind == 4:                      # glitch: shuffled crushed slices
        sec = 0.6
        src = sat(saw(r.uniform(60, 200), sec) * square(r.uniform(3, 12), sec), 3)
        sl = int(SR * r.choice([0.02, 0.03, 0.05]))
        parts = [src[k:k + sl] for k in range(0, len(src), sl)]
        r.shuffle(parts)
        return crush(np.concatenate(parts), int(r.integers(4, 8)), int(r.integers(1, 4))), "GLITCH"
    if kind == 5:                      # vocal formant chop
        sec = r.uniform(0.3, 0.6)
        vowel, forms = list({"A": (800, 1200), "E": (400, 2300), "I": (300, 2800),
                             "O": (500, 900), "U": (350, 700)}.items())[i % 5]
        src = saw(r.uniform(110, 220), sec)
        x = biquad(src, "bp", forms[0], 6) + 0.6 * biquad(src, "bp", forms[1], 8)
        return x * env(sec, sec, 0.01), "VOX " + vowel
    sec = 1.5                          # vinyl / tape noise
    nz = lp1(r.uniform(-1, 1, int(SR * sec)), 3000) * 0.15
    pops = (r.random(int(SR * sec)) > 0.9985) * r.uniform(-1, 1, int(SR * sec))
    return nz + lfilter([1], [1, -0.8], pops), "VINYL"


FOLDERS = [("KICKS", "KICK", kick), ("SNARES", "SNARE", snare), ("CLAPS", "CLAP", clap),
           ("HATS", "HAT", hat), ("PERC", "PERC", perc), ("808", "808", bass808),
           ("BASS", "BASS", bass), ("SYNTH", "SYN", synth), ("KEYS", "KEYS", keys), ("FX", "FX", fx)]


def finish(x, sec_max=2.0):
    x = np.asarray(x, dtype=float)[: int(SR * sec_max)]
    x = x - np.mean(x)
    n = min(len(x) // 4, int(SR * 0.01))
    x[:16] *= np.linspace(0, 1, 16)
    if n > 0:
        x[-n:] *= np.linspace(1, 0, n)
    # cut the silent tail so the card stays small
    loud = np.nonzero(np.abs(x) > 1e-3 * (np.max(np.abs(x)) or 1))[0]
    if len(loud):
        x = x[: loud[-1] + 1]
    m = np.max(np.abs(x)) or 1.0
    rms = np.sqrt(np.mean(x ** 2)) or 1.0
    return x * min(0.89 / m, 0.2 / rms)


def save(path, x):
    data = (np.clip(finish(x), -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def main():
    total = 0
    for k, (folder, word, gen) in enumerate(FOLDERS):
        d = os.path.join(OUT, "%02d %s" % (k + 1, folder))
        os.makedirs(d, exist_ok=True)
        for i in range(PER_FOLDER):
            r = np.random.default_rng(1000 * k + i)        # each sound has its own seed
            x, tag = gen(r, i)
            name = "%03d %s %s" % (i + 1, word, tag) if not tag.startswith(word) else "%03d %s" % (i + 1, tag)
            save(os.path.join(d, name.replace("#", "S") + ".wav"), x)
            total += 1
    print("saved %d sounds to %s" % (total, OUT))


if __name__ == "__main__":
    main()
