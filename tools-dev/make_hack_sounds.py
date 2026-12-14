"""Makes the 14 HACK library folder: sounds for dark, glitchy, techy hip-hop, trap, drill, grime and
UK garage beats. All synthesized here, no samples.

    python3 tools-dev/make_hack_sounds.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_library import SR, ROOT, t, env, sat, crush, lp1, hp1, biquad, sweep_lp, sine, saw, square, tri, room, midi_hz  # noqa: E402
import make_dnb_sounds as dnb  # noqa: E402

dnb.OUT = os.path.join(ROOT, "card", "synthbox", "library", "14 HACK")
OUT = dnb.OUT


def noise(r, sec):
    return r.uniform(-1, 1, int(SR * sec))


# ---- drums ---------------------------------------------------------------------------------
def kick_808(r, f0, decay, drive):
    sec = 1.2
    f = 48 + (f0 - 48) * np.exp(-t(sec) / 0.04)
    return sat(sine(f, sec) * env(sec, decay) + hp1(noise(r, sec), 2500) * env(sec, 0.003) * 0.5, drive)


def trap_snare(r, gate):
    sec = 0.6
    body = sine(200 * (1 + 0.4 * np.exp(-t(sec) / 0.01)), sec) * env(sec, 0.06)
    nz = biquad(noise(r, sec), "bp", 4000, 0.7) * env(sec, 0.12)
    x = room(sat(body * 0.6 + nz, 1.5), 0.8, 0.4)
    if gate:                                 # gated reverb: full tail, then a hard stop
        n = int(SR * 0.28)
        x = x[:n] * np.r_[np.ones(n - 200), np.linspace(1, 0, 200)]
    return x


def clap(r):
    sec = 0.5
    x = np.zeros(int(SR * sec))
    for d in (0, 0.009, 0.018, 0.03):
        k = int(SR * d)
        x[k:] += (biquad(noise(r, sec), "bp", 1500, 1.5) * env(sec, 0.012))[: len(x) - k]
    return room(x + biquad(noise(r, sec), "bp", 1500, 1.0) * env(sec, 0.1) * 0.5, 0.3, 0.3)


def trap_hat(r, decay):
    sec = max(0.06, decay * 6)
    tones = sum(square(f, sec) for f in (3100, 4600, 6200, 8400)) / 4
    return hp1(tones * 0.5 + noise(r, sec) * 0.5, 7000) * env(sec, decay)


def rim(r):
    sec = 0.1
    return (sine(1900, sec) + biquad(noise(r, sec), "bp", 3000, 5) * 0.6) * env(sec, 0.01)


def keys_click(r):
    """typing on a keyboard: a few soft clicks"""
    sec = 0.8
    x = np.zeros(int(SR * sec))
    for p in (0.0, 0.13, 0.21, 0.36, 0.52, 0.61):
        k = int(SR * p)
        n = 600
        x[k:k + n] += biquad(r.uniform(-1, 1, n), "bp", r.uniform(2500, 4500), 3) * np.exp(-np.arange(n) / 70) * r.uniform(0.5, 1)
    return x


# ---- tones ---------------------------------------------------------------------------------
def drill_808(note):
    sec = 2.2
    f = midi_hz(note)
    x = sine(f * (1 + 0.6 * np.exp(-t(sec) / 0.02)), sec)
    return sat(x * env(sec, 1.4, attack=0.002), 2.2) + 0.15 * sine(2 * f, sec) * env(sec, 1.0)


def square_bass(note):
    sec = 1.0
    f = midi_hz(note)
    return lp1(square(f, sec, 0.5) * 0.6 + sine(f, sec) * 0.5, 1200) * env(sec, 0.5, attack=0.003)


def wob_bass(note):
    sec = 1.6
    f = midi_hz(note)
    x = sum(saw(f * d, sec) for d in (0.995, 1.0, 1.005)) / 3 + 0.5 * sine(f, sec)
    cut = 250 + 1100 * (0.5 + 0.5 * np.sin(2 * np.pi * 2.0 * t(sec) - 1.5))
    return sweep_lp(sat(x, 1.4), cut, 1.2) * env(sec, 1.5, attack=0.005)


def arp_lead(note, duty):
    sec = 0.7
    f = midi_hz(note)
    x = square(f, sec, duty) * 0.5 + saw(f * 1.004, sec) * 0.3
    return lp1(x, 3500) * env(sec, 0.18, attack=0.002)


def organ(note):
    """two-step style organ chord voice: drawbar sines with a quick click"""
    sec = 0.9
    f = midi_hz(note)
    x = sum(sine(f * k, sec) * a for k, a in ((0.5, 0.6), (1, 1.0), (2, 0.6), (3, 0.3), (4, 0.2)))
    return (x * env(sec, 0.35, attack=0.004) + hp1(np.random.default_rng(1).uniform(-1, 1, int(SR * sec)), 3000) * env(sec, 0.004) * 0.2)


def dark_keys(note):
    sec = 2.4
    f = midi_hz(note)
    x = sum(sine(f * k * (1 + 0.0015 * k), sec) * env(sec, 1.2 / k) * a for k, a in ((1, 1), (2, 0.5), (3, 0.25), (5, 0.08)))
    return room(lp1(x, 2200) * env(sec, 2.0, attack=0.003), 0.45, 0.8)


def synth_pad(note):
    sec = 4.0
    f = midi_hz(note)
    x = sum(saw(f * (1 + 0.005 * k), sec) for k in (-1.5, -0.5, 0.5, 1.5)) / 4
    x = lp1(lp1(x, 1100), 1500) * env(sec, 8.0, attack=0.6)
    x[-int(SR * 1.0):] *= np.linspace(1, 0, int(SR * 1.0))
    return room(x, 0.4, 0.6)


def bleep(note):
    sec = 0.25
    return sine(midi_hz(note), sec) * env(sec, 0.06, attack=0.001)


def vox_crush(note):
    x = dnb.vox(note, [(700, 1.0), (1200, 0.5), (2600, 0.2)])[: int(SR * 0.45)]
    x = x * np.r_[np.ones(len(x) - 400), np.linspace(1, 0, 400)]
    return crush(x / (np.max(np.abs(x)) or 1), 6, 2)


# ---- glitches and transitions ------------------------------------------------------------------
def data_glitch(r, length, bits):
    sec = length
    n = int(SR * sec)
    x = np.zeros(n)
    k = 0
    while k < n:
        seg = int(r.integers(80, 900))
        kind = r.integers(0, 3)
        if kind == 0:
            x[k:k + seg] = square(r.uniform(200, 3000), seg / SR)[: max(0, min(seg, n - k))]
        elif kind == 1:
            x[k:k + seg] = r.uniform(-1, 1, seg)[: max(0, min(seg, n - k))]
        k += seg + int(r.integers(0, 400))
    return crush(x * 0.7, bits, 3)


def modem(r):
    sec = 1.8
    x = sine(1200 + 900 * (np.floor(t(sec) * 40) % 2), sec) * 0.4 + sine(2100, sec) * 0.2 * (t(sec) > 0.5)
    x += noise(r, sec) * 0.25 * (t(sec) > 1.0)
    return biquad(x, "bp", 1800, 0.6) * env(sec, 3.0)


def sub_drop(r):
    sec = 2.0
    return sat(sine(np.geomspace(120, 30, int(SR * sec)), sec) * env(sec, 1.2), 1.4)


def digital_riser(r):
    sec = 3.0
    f = np.geomspace(150, 2400, int(SR * sec))
    step = np.floor(t(sec) * 16) / 16
    return crush(square(f, sec, 0.3) * 0.4 * (0.2 + step / sec), 8, 2) + dnb.riser(r, sec) * 0.6


def power_down(r):
    sec = 1.0
    f = 600 * np.linspace(1, 0.04, int(SR * sec)) ** 2
    return square(f, sec, 0.4) * np.linspace(1, 0, int(SR * sec)) * 0.6


SOUNDS = [
    ("001 HACK KICK 808", lambda r: kick_808(r, 160, 0.5, 1.6)),
    ("002 HACK KICK HARD", lambda r: kick_808(r, 220, 0.25, 2.4)),
    ("003 HACK KICK SHORT", lambda r: kick_808(r, 180, 0.12, 1.8)),
    ("004 HACK SNARE TRAP", lambda r: trap_snare(r, False)),
    ("005 HACK SNARE GATED", lambda r: trap_snare(r, True)),
    ("006 HACK CLAP", clap),
    ("007 HACK RIM", rim),
    ("008 HACK HAT", lambda r: trap_hat(r, 0.018)),
    ("009 HACK HAT TIGHT", lambda r: trap_hat(r, 0.008)),
    ("010 HACK HAT OPEN", lambda r: trap_hat(r, 0.12)),
    ("011 HACK 808 A1", lambda r: drill_808(33)),
    ("012 HACK SQUARE BASS A1", lambda r: square_bass(33)),
    ("013 HACK WOB BASS A1", lambda r: wob_bass(33)),
    ("014 HACK ARP LEAD A4", lambda r: arp_lead(69, 0.25)),
    ("015 HACK PULSE LEAD A4", lambda r: arp_lead(69, 0.12)),
    ("016 HACK ORGAN A3", lambda r: organ(69)),
    ("017 HACK DARK KEYS A4", lambda r: dark_keys(69)),
    ("018 HACK PAD A3", lambda r: synth_pad(57)),
    ("019 HACK BLEEP A5", lambda r: bleep(81)),
    ("020 HACK VOX CHOP A4", lambda r: vox_crush(69)),
    ("021 HACK GLITCH 1", lambda r: data_glitch(r, 0.4, 6)),
    ("022 HACK GLITCH 2", lambda r: data_glitch(r, 0.8, 4)),
    ("023 HACK GLITCH 3", lambda r: data_glitch(r, 0.25, 8)),
    ("024 HACK MODEM", modem),
    ("025 HACK KEYBOARD", keys_click),
    ("026 HACK SUB DROP", sub_drop),
    ("027 HACK RISER DIGITAL", digital_riser),
    ("028 HACK POWER DOWN", power_down),
]


def main():
    if os.path.isdir(OUT):
        for f in os.listdir(OUT):
            os.remove(os.path.join(OUT, f))
    for i, (name, gen) in enumerate(SOUNDS):
        r = np.random.default_rng(14000 + i)
        dnb.save(name, gen(r), rms_max=0.12 if "PAD" in name else 0.2)
    print("saved %d sounds to %s" % (len(SOUNDS), OUT))


if __name__ == "__main__":
    main()
