"""Makes the 13 DNB library folder: drums for chopped two-step breaks, a deep sub, long airy pads,
a soft piano, vocal chops and atmospheres for ambient drum & bass. All synthesized here, no samples.

    python3 tools-dev/make_dnb_sounds.py
"""
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_library import (SR, ROOT, t, env, sat, lp1, hp1, biquad, sweep_lp, sine, saw, tri, room, midi_hz)  # noqa: E402

OUT = os.path.join(ROOT, "card", "synthbox", "library", "13 DNB")


def noise(r, sec):
    return r.uniform(-1, 1, int(SR * sec))


def norm(x, peak=0.89, rms_max=0.2):
    x = np.asarray(x, dtype=float)
    x = x - np.mean(x)
    n = min(len(x) // 4, int(SR * 0.02))
    x[:16] *= np.linspace(0, 1, 16)
    if n:
        x[-n:] *= np.linspace(1, 0, n)
    m = np.max(np.abs(x)) or 1.0
    rms = np.sqrt(np.mean(x ** 2)) or 1.0
    return x * min(peak / m, rms_max / rms)


def save(name, x, rms_max=0.2):
    os.makedirs(OUT, exist_ok=True)
    data = (np.clip(norm(x, rms_max=rms_max), -1, 1) * 32767).astype("<i2")
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


# ---- drums ---------------------------------------------------------------------------------
def kick(r, f0, f1, decay, click):
    sec = 0.45
    f = f1 + (f0 - f1) * np.exp(-t(sec) / 0.03)
    body = sine(f, sec) * env(sec, decay)
    clk = hp1(noise(r, sec), 3000) * env(sec, 0.004) * click
    return sat(body + clk, 1.6)


def snare(r, tone, crack, decay, verb):
    sec = 0.5
    body = sine(tone * (1 + 0.5 * np.exp(-t(sec) / 0.01)), sec) * env(sec, 0.05)
    nz = biquad(noise(r, sec), "bp", 3500, 0.8) * env(sec, decay) * crack
    x = sat(body * 0.7 + nz, 1.4)
    return room(x, verb, 0.25) if verb else x


def ghost(r, decay):
    sec = 0.15
    return biquad(noise(r, sec), "bp", 4200, 1.2) * env(sec, decay) * 0.6 + sine(220, sec) * env(sec, 0.02) * 0.3


def hat(r, decay, f):
    sec = max(0.08, decay * 6)
    return hp1(biquad(noise(r, sec), "bp", f, 0.7), 6000) * env(sec, decay)


def ride(r):
    sec = 1.4
    tones = sum(sine(f, sec) for f in (3150, 4270, 5490, 6820)) / 4
    return hp1(tones * 0.4 + noise(r, sec) * 0.6, 5000) * env(sec, 0.35) + sine(5490, sec) * env(sec, 0.6) * 0.15


def rim(r):
    sec = 0.12
    return (sine(1700, sec) * 0.6 + biquad(noise(r, sec), "bp", 2500, 4) * 0.5) * env(sec, 0.012)


def shaker(r):
    sec = 0.18
    return hp1(noise(r, sec), 7000) * env(sec, 0.04, attack=0.02)


# ---- tones (all with a clear root, so the console can play them as notes) ----------------------
def sub(note):
    sec = 2.4
    f = midi_hz(note)
    x = sine(f, sec) + 0.12 * sine(2 * f, sec)
    return sat(x, 1.2) * env(sec, 1.6, attack=0.01)


def reese(r, note):
    sec = 2.4
    f = midi_hz(note)
    x = sum(saw(f * d, sec) for d in (0.993, 1.0, 1.007)) / 3 + 0.6 * sine(f, sec)
    cut = 400 + 500 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.7 * t(sec)))
    return sweep_lp(sat(x, 1.5), cut, 0.9) * env(sec, 2.0, attack=0.01)


def air_pad(r, note, bright, detune, voice):
    sec = 4.5
    f = midi_hz(note)
    x = sum(saw(f * (1 + detune * k), sec) for k in (-1, -0.4, 0.4, 1)) / 4
    x = x + 0.8 * tri(f, sec) + voice * sine(2 * f, sec) * 0.4
    x = lp1(lp1(x, bright), bright * 1.4)
    wob = 1 + 0.08 * np.sin(2 * np.pi * 0.3 * t(sec))
    x = x * wob * env(sec, 9.0, attack=0.9)
    x[-int(SR * 1.2):] *= np.linspace(1, 0, int(SR * 1.2))
    return room(x, 0.5, 0.8)


def piano(note, soft):
    sec = 3.0
    f = midi_hz(note)
    x = sum(sine(f * k, sec) * env(sec, 1.4 / k ** 0.8) * a for k, a in ((1, 1), (2, 0.45), (3, 0.2), (4, 0.1), (5, 0.05)))
    x = lp1(x, soft) * env(sec, 2.5, attack=0.004)
    return room(x, 0.35, 0.6)


def vox(note, formants):
    sec = 1.3
    f = midi_hz(note) * (1 + 0.006 * np.sin(2 * np.pi * 5.2 * t(sec)))
    src = saw(f, sec) * 0.7 + sine(f, sec) * 0.3
    x = sum(biquad(src, "bp", fm, 6) * g for fm, g in formants)
    x = x * env(sec, 1.0, attack=0.04)
    x[-int(SR * 0.3):] *= np.linspace(1, 0, int(SR * 0.3))
    return room(x, 0.45, 0.6)


# ---- atmosphere and transitions ---------------------------------------------------------------
def rain(r):
    sec = 8.0
    x = lp1(noise(r, sec), 5000) * 0.5
    drops = np.zeros(int(SR * sec))
    for p in r.integers(0, len(drops) - 2000, 900):
        drops[p:p + 400] += biquad(r.uniform(-1, 1, 400), "bp", r.uniform(2000, 6000), 3) * np.exp(-np.arange(400) / 60) * r.uniform(0.3, 1)
    return hp1(x + drops, 200)


def wind(r):
    sec = 8.0
    cut = 300 + 900 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.11 * t(sec) + 1))
    return sweep_lp(noise(r, sec), cut, 3.0) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * t(sec)))


def city(r):
    sec = 8.0
    hum = sine(50, sec) * 0.15 + sine(100, sec) * 0.08
    traffic = lp1(noise(r, sec), 400) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.05 * t(sec)))
    return hum + traffic * 1.5 + hp1(noise(r, sec), 4000) * 0.03


def riser(r, sec):
    cut = np.geomspace(200, 9000, int(SR * sec))
    x = sweep_lp(noise(r, sec), cut, 2.0) * np.linspace(0.1, 1, int(SR * sec)) ** 2
    return x + sine(np.geomspace(110, 880, int(SR * sec)), sec) * 0.2 * np.linspace(0, 1, int(SR * sec))


def downlifter(r):
    sec = 3.0
    cut = np.geomspace(8000, 150, int(SR * sec))
    return room(sweep_lp(noise(r, sec), cut, 2.0) * env(sec, 1.5), 0.4, 0.5)


def impact(r):
    sec = 3.0
    boom = sine(45 + 40 * np.exp(-t(sec) / 0.1), sec) * env(sec, 0.8)
    return room(sat(boom + lp1(noise(r, sec), 1500) * env(sec, 0.3) * 0.6, 1.5), 0.6, 1.0)


def tape_stop(r):
    sec = 1.2
    f = 220 * np.linspace(1, 0.05, int(SR * sec)) ** 1.5
    return (saw(f, sec) * 0.5 + saw(f * 1.5, sec) * 0.3) * np.linspace(1, 0, int(SR * sec))


SOUNDS = [
    ("001 DNB KICK TIGHT", lambda r: kick(r, 180, 55, 0.12, 0.6)),
    ("002 DNB KICK ROUND", lambda r: kick(r, 140, 48, 0.2, 0.3)),
    ("003 DNB KICK SOFT", lambda r: kick(r, 120, 50, 0.16, 0.1)),
    ("004 DNB KICK PUNCH", lambda r: kick(r, 220, 60, 0.1, 0.9)),
    ("005 DNB SNARE CRACK", lambda r: snare(r, 210, 1.0, 0.08, 0.2)),
    ("006 DNB SNARE ROOM", lambda r: snare(r, 190, 0.9, 0.12, 0.6)),
    ("007 DNB SNARE TIGHT", lambda r: snare(r, 240, 1.1, 0.05, 0.0)),
    ("008 DNB SNARE SOFT", lambda r: snare(r, 180, 0.6, 0.1, 0.4)),
    ("009 DNB GHOST 1", lambda r: ghost(r, 0.025)),
    ("010 DNB GHOST 2", lambda r: ghost(r, 0.04)),
    ("011 DNB GHOST 3", lambda r: ghost(r, 0.015)),
    ("012 DNB RIM", rim),
    ("013 DNB HAT CLOSED", lambda r: hat(r, 0.02, 9000)),
    ("014 DNB HAT TICK", lambda r: hat(r, 0.01, 11000)),
    ("015 DNB HAT SOFT", lambda r: hat(r, 0.03, 7500)),
    ("016 DNB HAT OPEN", lambda r: hat(r, 0.15, 8500)),
    ("017 DNB RIDE", ride),
    ("018 DNB SHAKER", shaker),
    ("019 DNB SUB A1", lambda r: sub(33)),
    ("020 DNB SUB F1", lambda r: sub(29)),
    ("021 DNB REESE A1", lambda r: reese(r, 33)),
    ("022 DNB REESE D2", lambda r: reese(r, 38)),
    ("023 DNB PAD WARM A3", lambda r: air_pad(r, 57, 1400, 0.006, 0.2)),
    ("024 DNB PAD GLASS A3", lambda r: air_pad(r, 57, 3200, 0.004, 0.6)),
    ("025 DNB PAD DARK A3", lambda r: air_pad(r, 57, 800, 0.009, 0.0)),
    ("026 DNB PAD CHOIR A3", lambda r: air_pad(r, 57, 1800, 0.005, 1.0)),
    ("027 DNB PIANO A4", lambda r: piano(69, 3000)),
    ("028 DNB PIANO SOFT A4", lambda r: piano(69, 1500)),
    ("029 DNB VOX AH A4", lambda r: vox(69, [(800, 1.0), (1150, 0.6), (2900, 0.2)])),
    ("030 DNB VOX OH A4", lambda r: vox(69, [(450, 1.0), (800, 0.5), (2830, 0.15)])),
    ("031 DNB VOX EE A4", lambda r: vox(69, [(350, 0.8), (2000, 0.6), (2800, 0.3)])),
    ("032 DNB VOX OO A4", lambda r: vox(69, [(325, 1.0), (700, 0.4), (2530, 0.1)])),
    ("033 DNB ATMOS RAIN", rain),
    ("034 DNB ATMOS WIND", wind),
    ("035 DNB ATMOS CITY", city),
    ("036 DNB RISER LONG", lambda r: riser(r, 4.0)),
    ("037 DNB RISER SHORT", lambda r: riser(r, 2.0)),
    ("038 DNB DOWNLIFTER", downlifter),
    ("039 DNB IMPACT DEEP", impact),
    ("040 DNB TAPE STOP", tape_stop),
]


def main():
    if os.path.isdir(OUT):
        for f in os.listdir(OUT):
            os.remove(os.path.join(OUT, f))
    for i, (name, gen) in enumerate(SOUNDS):
        r = np.random.default_rng(13000 + i)
        quiet = "ATMOS" in name or "PAD" in name
        save(name, gen(r), rms_max=0.12 if quiet else 0.2)
    print("saved %d sounds to %s" % (len(SOUNDS), OUT))


if __name__ == "__main__":
    main()
