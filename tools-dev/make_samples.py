"""Usage: python3 tools-dev/make_samples.py [output_dir]

Synthesizes 24 original one-shots in a phonk / IDM / acid / ambient palette.
Output: 22050 Hz mono 16-bit WAV, named so they sort into the sampler's 6 banks x 4 pads (Y X A B)."""
import os
import sys
import wave

import numpy as np

SR = 22050
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "card", "synthbox", "samples")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(1993)


def t(sec):
    return np.arange(int(SR * sec)) / SR


def env_exp(sec, decay):
    return np.exp(-t(sec) / decay)


def noise(sec):
    return rng.uniform(-1, 1, int(SR * sec))


def sat(x, drive):
    return np.tanh(x * drive) / np.tanh(drive)


def crush(x, bits, keep):
    """bit depth and sample-and-hold rate reduction"""
    q = 2 ** (bits - 1)
    y = np.round(x * q) / q
    idx = (np.arange(len(y)) // keep) * keep
    return y[np.minimum(idx, len(y) - 1)]


def onepole_lp(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.zeros_like(x)
    s = 0.0
    for i, v in enumerate(x):
        s = (1 - a) * v + a * s
        y[i] = s
    return y


def hp(x, cutoff):
    return x - onepole_lp(x, cutoff)


def svf(x, cut, res):
    """resonant low-pass, cutoff can be an array (per sample)"""
    cut = np.broadcast_to(np.asarray(cut, dtype=float), x.shape)
    low = band = 0.0
    q = 1.0 - res
    y = np.zeros_like(x)
    for i, v in enumerate(x):
        f = 2 * np.sin(np.pi * min(cut[i], SR * 0.22) / SR)
        low += f * band
        high = v - low - q * band
        band += f * high
        y[i] = low
    return y


def bandpass(x, center, width):
    return hp(onepole_lp(x, center + width), max(20, center - width))


def osc_saw(freq, sec):
    ph = np.cumsum(np.broadcast_to(np.asarray(freq, dtype=float), t(sec).shape)) / SR
    return 2 * (ph % 1.0) - 1


def osc_square(freq, sec, duty=0.5):
    ph = np.cumsum(np.broadcast_to(np.asarray(freq, dtype=float), t(sec).shape)) / SR
    return np.where((ph % 1.0) < duty, 1.0, -1.0)


def osc_sine(freq, sec):
    ph = np.cumsum(np.broadcast_to(np.asarray(freq, dtype=float), t(sec).shape)) / SR
    return np.sin(2 * np.pi * ph)


def reverb(x, amount=0.3, tail=1.2):
    """cheap comb-filter room, adds a tail"""
    pad = np.concatenate([x, np.zeros(int(SR * tail))])
    out = pad.copy()
    for d, g in ((1117, 0.6), (1277, 0.55), (1491, 0.5), (1617, 0.45)):
        buf = pad.copy()
        for i in range(d, len(buf)):
            buf[i] += g * buf[i - d]
        out += amount * 0.25 * buf
    return out


def finish(x, peak=0.89, fade=0.01):
    x = np.asarray(x, dtype=float)
    x = x - np.mean(x)
    n = int(SR * fade)
    if len(x) > 2 * n:
        x[:32] *= np.linspace(0, 1, 32)
        x[-n:] *= np.linspace(1, 0, n)
    m = np.max(np.abs(x)) or 1.0
    rms = np.sqrt(np.mean(x ** 2)) or 1.0
    # equal loudness across the pack, with headroom so four pads can play together
    gain = min(peak / m, 0.2 / rms)
    return x * gain


def save(name, x):
    data = (np.clip(finish(x), -1, 1) * 32767).astype("<i2")
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def note(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def kick_808(sec, f_hi, f_lo, decay, drive):
    tt = t(sec)
    freq = f_lo + (f_hi - f_lo) * np.exp(-tt / 0.035)
    body = osc_sine(freq, sec) * env_exp(sec, decay)
    click = onepole_lp(noise(0.006), 4000)
    body[: len(click)] += click * 0.6
    return sat(body, drive)


def cowbell(base, sec=0.6):
    # classic two detuned square oscillators through a band-pass, fast decay
    x = osc_square(base, sec) + osc_square(base * 1.48, sec)
    x = bandpass(x, base * 1.6, base * 0.9)
    e = 0.65 * env_exp(sec, 0.05) + 0.35 * env_exp(sec, 0.22)
    return sat(x * e * 3, 2.5)


def bass_808(n, sec, glide_from=None, drive=4.0):
    tt = t(sec)
    f = note(n)
    if glide_from is not None:
        f = note(n) + (note(glide_from) - note(n)) * np.exp(-tt / 0.08)
    x = osc_sine(f, sec) + 0.15 * osc_sine(np.asarray(f) * 2, sec)
    e = np.minimum(1, tt / 0.004) * np.exp(-tt / (sec * 0.45))
    return sat(x * e, drive)


def acid(n, sec, cut_peak, res, accent, square=False, slide_from=None):
    tt = t(sec)
    f = np.full_like(tt, note(n))
    if slide_from is not None:
        f = note(n) + (note(slide_from) - note(n)) * np.exp(-tt / 0.06)
    x = osc_square(f, sec) if square else osc_saw(f, sec)
    cut = 180 + cut_peak * np.exp(-tt / (0.09 if not accent else 0.06))
    y = svf(x, cut, res)
    amp = np.minimum(1, tt / 0.003) * np.exp(-tt / (sec * 0.6))
    return sat(y * amp * (1.6 if accent else 1.0), 2.2 if accent else 1.4)


def fm_bell(n, sec, ratio, index, decay):
    tt = t(sec)
    mod = np.sin(2 * np.pi * note(n) * ratio * tt) * index * np.exp(-tt / (decay * 0.5))
    car = np.sin(2 * np.pi * note(n) * tt + mod)
    return car * np.exp(-tt / decay)


def pad_chord(notes, sec, detune=0.004, wow=0.0):
    tt = t(sec)
    x = np.zeros_like(tt)
    for n in notes:
        for d in (-detune, 0, detune):
            f = note(n) * (1 + d) * (1 + wow * np.sin(2 * np.pi * 0.7 * tt))
            x += osc_saw(f, sec)
    x = onepole_lp(onepole_lp(x, 1400), 1800)
    e = np.minimum(1, tt / 0.35) * np.minimum(1, (sec - tt) / 0.6)
    return x * e


# Bank 1: phonk drums
save("01_phonk_kick.wav", kick_808(0.55, 190, 48, 0.22, 3.0))
sn = bandpass(noise(0.35), 3200, 2600) * env_exp(0.35, 0.07) + 0.6 * osc_sine(185, 0.35) * env_exp(0.35, 0.04)
save("02_phonk_snare.wav", crush(sat(sn * 2, 2.0), 10, 2))
clap = np.zeros(int(SR * 0.4))
for k, off in enumerate((0, 0.011, 0.022)):
    burst = bandpass(noise(0.4 - off), 1600, 900) * env_exp(0.4 - off, 0.012 if k < 2 else 0.11)
    i = int(SR * off)
    n = min(len(burst), len(clap) - i)
    clap[i:i + n] += burst[:n]
save("03_phonk_clap.wav", sat(clap * 2, 1.8))
save("04_memphis_hat.wav", crush(hp(noise(0.09), 6500) * env_exp(0.09, 0.018), 8, 2))

# Bank 2: cowbell melody and distorted 808
save("05_cowbell_low.wav", cowbell(540))
save("06_cowbell_high.wav", cowbell(720))
save("07_808_slide.wav", bass_808(34, 1.4, glide_from=46, drive=5.0))
save("08_808_punch.wav", bass_808(41, 0.9, drive=6.0))

# Bank 3: IDM / glitch percussion
save("09_glitch_kick.wav", crush(kick_808(0.35, 320, 55, 0.09, 6.0), 6, 3))
g = np.zeros(int(SR * 0.5))
grain = bandpass(noise(0.03), 2500, 2000) + 0.5 * osc_sine(240, 0.03)
pos = 0.0
for k in range(9):
    step = 0.055 * (0.78 ** k)
    i = int(SR * pos)
    seg = grain * (0.9 ** k) * env_exp(0.03, 0.01)
    g[i:i + len(seg)] += seg[: max(0, len(g) - i)]
    pos += step
save("10_stutter_snare.wav", crush(g, 9, 1))
r = np.zeros(int(SR * 0.4))
for k, off in enumerate(np.cumsum([0, 0.03, 0.025, 0.02, 0.06, 0.018, 0.018])):
    c = hp(noise(0.012), 8000) * env_exp(0.012, 0.003) * (1 - k * 0.08)
    i = int(SR * off)
    r[i:i + len(c)] += c[: max(0, len(r) - i)]
save("11_ratchet_clicks.wav", r)
save("12_metal_fm.wav", fm_bell(76, 0.45, 3.53, 6.0, 0.08) + 0.3 * hp(noise(0.45), 5000) * env_exp(0.45, 0.02))

# Bank 4: acid bass line notes
save("13_acid_c.wav", acid(36, 0.45, 2600, 0.92, False))
save("14_acid_accent.wav", acid(36, 0.45, 4200, 0.95, True))
save("15_acid_slide_up.wav", acid(43, 0.5, 3200, 0.93, True, slide_from=36))
save("16_acid_square.wav", acid(39, 0.45, 2400, 0.9, False, square=True))

# Bank 5: ambient pads and bells
save("17_warm_pad.wav", reverb(pad_chord([57, 60, 64, 67], 2.6), 0.35, 1.0))
bell = fm_bell(84, 1.6, 2.0, 2.2, 0.5) + 0.4 * fm_bell(91, 1.6, 3.5, 1.2, 0.3)
bell[-int(SR * 0.3):] *= np.linspace(1, 0, int(SR * 0.3))
save("18_fm_bell.wav", reverb(bell, 0.4, 1.2))
save("19_tape_chord.wav", crush(reverb(pad_chord([53, 57, 60, 64], 2.4, 0.006, wow=0.006), 0.3, 0.8), 12, 1))
save("20_sub_drone.wav", onepole_lp(osc_saw(note(29), 3.0) + osc_saw(note(29) * 1.003, 3.0), 300) * np.minimum(1, t(3.0) / 0.5) * np.minimum(1, (3.0 - t(3.0)) / 0.8))

# Bank 6: FX
sw = hp(noise(1.6), 3000) * (t(1.6) / 1.6) ** 3
save("21_reverse_swell.wav", sw)
crackle = onepole_lp(noise(2.5), 2500) * 0.08
for _ in range(160):
    i = rng.integers(0, len(crackle) - 40)
    crackle[i:i + 40] += rng.uniform(-1, 1) * env_exp(40 / SR, 0.0006)[:40]
save("22_vinyl_crackle.wav", hp(crackle, 300))
riser = np.zeros(int(SR * 1.5))
pos, k = 0.0, 0
while pos < 1.45:
    step = max(0.02, 0.16 * (0.86 ** k))
    seg = acid(48 + k, step, 3000, 0.9, True)[: int(SR * step)]
    i = int(SR * pos)
    riser[i:i + len(seg)] += seg[: max(0, len(riser) - i)]
    pos += step
    k += 1
save("23_stutter_riser.wav", crush(riser, 8, 2))
# formant "ah": buzz through resonances near 700 / 1100 / 2500 Hz
buzz = osc_saw(note(50) * (1 + 0.01 * np.sin(2 * np.pi * 5 * t(1.0))), 1.0)
vox = bandpass(buzz, 700, 120) * 1.0 + bandpass(buzz, 1100, 150) * 0.7 + bandpass(buzz, 2500, 250) * 0.3
save("24_crushed_vox.wav", crush(vox * np.minimum(1, t(1.0) / 0.05) * np.exp(-t(1.0) / 0.6), 7, 3))

# demo loop so the pack can be heard on a computer: 4 bars phonk at 140 bpm
beat = 60 / 140 / 4
demo = np.zeros(int(SR * beat * 64) + SR)


def load(name):
    with wave.open(os.path.join(OUT, name)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32767


def place(name, step, gain=1.0):
    x = load(name) * gain
    i = int(SR * beat * step)
    demo[i:i + len(x)] += x[: max(0, len(demo) - i)]


for bar in range(4):
    o = bar * 16
    for s_ in (0, 6, 10):
        place("01_phonk_kick.wav", o + s_)
    place("02_phonk_snare.wav", o + 4, 0.8)
    place("03_phonk_clap.wav", o + 12, 0.7)
    for s_ in range(0, 16, 2):
        place("04_memphis_hat.wav", o + s_, 0.35)
    for s_, n in zip((0, 3, 6, 8, 11, 14), ("05", "06", "05", "06", "05", "06")):
        place(n + ("_cowbell_low.wav" if n == "05" else "_cowbell_high.wav"), o + s_, 0.45)
    place("07_808_slide.wav" if bar % 2 == 0 else "08_808_punch.wav", o, 0.7)
demo = sat(demo * 0.6, 1.5)
data = (np.clip(demo / np.max(np.abs(demo)) * 0.89, -1, 1) * 32767).astype("<i2")
with wave.open(os.path.join(os.path.dirname(OUT.rstrip("/")), "demo_phonk_loop.wav"), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(data.tobytes())
print("done")
