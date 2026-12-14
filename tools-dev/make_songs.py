"""Writes the EP's song files (card/synthbox/songs/*.json). Edit here, run, then render.

    python3 tools-dev/make_songs.py && python3 tools-dev/render_song.py

Every song is in A minor (C major for the DREAMS loops: the same notes), so the album
sounds like one piece. Pads follow the album kit: bank 1 drums, 2 hooks, 3 game sounds,
4 atmosphere, 5 heavy, 6 childhood.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "card", "synthbox", "songs")

KICK, SNARE, CLAP, HAT = "START/01_phonk_kick.wav", "START/02_phonk_snare.wav", "START/03_phonk_clap.wav", "START/04_memphis_hat.wav"
COW_LO, COW_HI, SLIDE, PUNCH = "START/05_cowbell_low.wav", "START/06_cowbell_high.wav", "START/07_808_slide.wav", "START/08_808_punch.wav"
SQUARE, FMBELL, CRACKLE = "START/16_acid_square.wav", "START/18_fm_bell.wav", "START/22_vinyl_crackle.wav"
BOX = "09 KEYS/013 KEYS MUSICBOX C5.wav"
BELL = "09 KEYS/046 KEYS BELL A4.wav"
EPIANO = "09 KEYS/022 KEYS EPIANO A4.wav"
PAD_EM7, PAD_DM9, PAD_GSUS = "09 KEYS/005 KEYS PAD E MIN7.wav", "09 KEYS/015 KEYS PAD D MIN9.wav", "09 KEYS/020 KEYS PAD G SUS2.wav"
B808 = "06 808/010 808 A1.wav"
ACID = "07 BASS/001 BASS ACID A1.wav"
PLUCK = "08 SYNTH/005 SYN PLUCK E4.wav"
K_DIRTY, K_DEEP, H_OPEN, H_TICK = "01 KICKS/003 KICK DIRTY.wav", "01 KICKS/015 KICK DEEP.wav", "04 HATS/003 HAT OPEN.wav", "04 HATS/002 HAT TICK.wav"
RIM, SHAKER, CLAP_WIDE, SN_LOFI = "05 PERC/002 PERC RIM.wav", "05 PERC/005 PERC SHAKER.wav", "03 CLAPS/004 CLAP WIDE.wav", "02 SNARES/001 SNARE LOFI.wav"
GLITCH, RISER, LASER, IMPACT, VOX = "10 FX/005 FX GLITCH.wav", "10 FX/001 FX RISER.wav", "10 FX/004 FX LASER.wav", "10 FX/003 FX IMPACT.wav", "10 FX/006 FX VOX A.wav"
CH = "11 CHILDHOOD/"
FIGHT, PLAY1, PLAY2, CAT1, CAT2 = CH + "001 FIGHT VOICE.wav", CH + "006 PLAYGROUND 1.wav", CH + "007 PLAYGROUND 2.wav", CH + "008 CAT PURR 1.wav", CH + "009 CAT PURR 2.wav"
DREAMS = [CH + "00%d DREAMS C 100 LOOP %d.wav" % (k + 2, k + 1) for k in range(4)]


def once(pad, vol=100, every=4096):
    """a lane that plays the pad once at the start of the section (or every `every` steps)"""
    return {"len": every, "lanes": [{"pad": pad, "hits": "x", "vol": vol}]}


def sec(name, bars, play, fx=None):
    d = {"name": name, "bars": bars, "play": play}
    if fx:
        d["fx"] = fx
    return d


SONGS = []

# 1. BOOT.EXE: the computer wakes up, a music box drifts in tape echo, the yard outside
SONGS.append({"file": "01 BOOT EXE", "name": "BOOT.EXE", "bpm": 90,
  "pads": {"3A": GLITCH, "4B": RISER, "3B": BOX, "4X": PAD_EM7, "4Y": PAD_DM9, "6A": PLAY1, "2B": CRACKLE},
  "parts": {
    "power": {"len": 4096, "lanes": [{"pad": "3A", "hits": "x"}, {"pad": "4B", "hits": "....x", "step": 4, "vol": 80}]},
    "yard": once("6A", 70, 160),
    "dust": once("2B", 60, 64),
    "pad": {"len": 64, "lanes": [{"pad": "4X", "hits": "x", "vol": 55}, {"pad": "4Y", "hits": "x", "step": 32, "vol": 0}]},
    "pad2": {"len": 64, "lanes": [{"pad": "4X", "hits": "x...", "step": 16, "vol": 50}, {"pad": "4Y", "hits": "..x.", "step": 16, "vol": 50}]},
    "box": {"lanes": [{"pad": "3B", "notes": "A4 C5 E5 A4 G4 E4 D4 C4", "step": 4, "vol": 85}]},
    "box_slow": {"lanes": [{"pad": "3B", "notes": "A4 . E5 . G4 . C4 .", "step": 4, "vol": 70}]},
    "last": once("3B", 80)},
  "sections": [sec("WAKE", 4, ["power", "yard", "dust"], ["LO-FI", 45, 40]),
               sec("BOX", 16, ["box", "pad2", "yard", "dust"], ["TAPE ECHO", 45, 40]),
               sec("FADE", 8, ["box_slow", "pad2", "yard"], ["TAPE ECHO", 60, 50]),
               sec("END", 4, ["yard"], ["REVERB", 70, 50])]})
# the very last note: an A on the music box at the start of END
SONGS[-1]["parts"]["last_a"] = {"len": 4096, "lanes": [{"pad": "3B", "notes": "A4", "vol": 75}]}
SONGS[-1]["sections"][3]["play"].append("last_a")
del SONGS[-1]["parts"]["last"], SONGS[-1]["parts"]["pad"]

# 2. LEVEL 1: the hit. Phonk beat, square-wave game riff, 808, "FIGHT!" on the drops
BEAT = {"len": 16, "lanes": [
    {"pad": "1Y", "hits": "x.....x.x......."},
    {"pad": "1X", "hits": "....x.......x..."},
    {"pad": "1A", "hits": "....x.......x...", "vol": 80},
    {"pad": "1B", "hits": "xoxoxoxoxoxoxoxo", "vol": 70}]}
RIFF = {"lanes": [{"pad": "3Y", "notes": "A3 A3 C4 A3 G3 E3 G3 A3  A3 A3 C4 A3 G3 F3 E3 D3", "step": 2, "vol": 75}]}
BASS808 = {"lanes": [{"pad": "2X", "notes": "A1 . . . . . A1 . A1 . . . . . . .  F1 . . . . . F1 . G1 . . . . . . .", "vol": 95}]}
SONGS.append({"file": "02 LEVEL 1", "name": "LEVEL 1", "bpm": 120,
  "pads": {"1Y": KICK, "1X": SNARE, "1A": CLAP, "1B": HAT, "2X": B808, "3Y": SQUARE, "6B": FIGHT, "2Y": COW_HI},
  "parts": {"beat": BEAT, "riff": RIFF, "bass": BASS808, "fight": once("6B", 100),
            "cow": {"lanes": [{"pad": "2Y", "hits": "......x.......x.", "vol": 45}]}},
  "sections": [sec("INTRO", 8, ["riff"], ["CASSETTE", 30, 40]),
               sec("DROP", 16, ["fight", "beat", "bass", "riff"], ["OVERDRIVE", 35, 55]),
               sec("BREAK", 8, ["riff", "bass"], ["FILTER", 45, 30]),
               sec("DROP 2", 24, ["fight", "beat", "bass", "riff", "cow"], ["OVERDRIVE", 40, 55]),
               sec("OUT", 4, ["riff"], ["TAPE ECHO", 50, 45])]})

# 3. SAVE POINT: the warm one. DREAMS loops over a soft beat, bells and vinyl
SOFT = {"len": 16, "lanes": [
    {"pad": "1Y", "hits": "x.......x.x.....", "vol": 75},
    {"pad": "1A", "hits": "....x.......x...", "vol": 60},
    {"pad": "1B", "hits": "x.x.x.x.x.x.x.x.", "vol": 45}]}
SONGS.append({"file": "03 SAVE POINT", "name": "SAVE POINT", "bpm": 100,
  "pads": {"1Y": K_DEEP, "1A": CLAP_WIDE, "1B": H_TICK, "4Y": BELL, "6X": DREAMS[0], "6Y": DREAMS[1],
           "5X": DREAMS[2], "5Y": DREAMS[3], "6A": PLAY1, "6B": CAT1},
  "parts": {"beat": SOFT,
            "dreams": {"len": 256, "lanes": [{"pad": "6X", "hits": "x...", "step": 64, "vol": 85}, {"pad": "6Y", "hits": ".x..", "step": 64, "vol": 85},
                                             {"pad": "5X", "hits": "..x.", "step": 64, "vol": 90}, {"pad": "5Y", "hits": "...x", "step": 64, "vol": 90}]},
            "bells": {"lanes": [{"pad": "4Y", "notes": "A4 . . . F4 . . . C5 . . . G4 . . .", "step": 4, "vol": 60},
                                {"pad": "4Y", "notes": "E5 . . . C5 . . . G4 . . . D5 . . .", "step": 4, "vol": 45}]},
            "yard": once("6A", 55, 160), "cat": once("6B", 70, 160)},
  "sections": [sec("INTRO", 4, ["bells", "yard"], ["CHORUS", 50, 50]),
               sec("DREAMS", 16, ["dreams", "beat"], ["VINYL", 40, 50]),
               sec("REST", 8, ["bells", "cat", "beat"], ["CHORUS", 50, 50]),
               sec("DREAMS 2", 16, ["dreams", "beat", "yard"], ["VINYL", 45, 55]),
               sec("OUT", 4, ["bells", "cat"], ["REVERB", 65, 45])]})

# 4. BOSS FIGHT: heavy techno-phonk at 140, sliced riff, lasers, a break with the yard
HEAVY = {"len": 16, "lanes": [
    {"pad": "5Y", "hits": "x...x...x...x.x."},
    {"pad": "5X", "hits": "..x...x...x...x.", "vol": 70},
    {"pad": "5A", "hits": "....x.......x..x", "vol": 85},
    {"pad": "5B", "hits": "x..x..x...x..x..", "vol": 85}]}
SONGS.append({"file": "04 BOSS FIGHT", "name": "BOSS FIGHT", "bpm": 140,
  "pads": {"5Y": K_DIRTY, "5X": H_OPEN, "5A": RIM, "5B": ACID, "3Y": SQUARE, "3X": LASER, "3A": GLITCH, "6B": FIGHT, "6A": PLAY2, "4A": IMPACT},
  "parts": {"beat": HEAVY,
            "riff": {"lanes": [{"pad": "3Y", "notes": "A2 A2 A2 C3 A2 A2 F2 E2", "step": 2, "vol": 70}]},
            "zap": {"len": 64, "lanes": [{"pad": "3X", "hits": "x", "vol": 70}, {"pad": "3A", "hits": "................................x", "vol": 70}]},
            "hit": once("4A", 90), "fight": once("6B", 100), "yard": once("6A", 50)},
  "sections": [sec("INTRO", 8, ["beat"], ["HP FILTER", 55, 30]),
               sec("FIGHT", 16, ["hit", "beat", "zap"], ["DISTORTION", 45, 50]),
               sec("RIFF", 16, ["beat", "riff", "zap"], ["SLICER", 40, 80]),
               sec("BREAK", 4, ["fight", "yard"], ["REVERB", 60, 45]),
               sec("FINAL", 16, ["hit", "beat", "riff", "zap"], ["DISTORTION", 55, 50]),
               sec("END", 2, ["hit"], ["REVERB", 70, 50])]})

# 5. NO SIGNAL: the dark one. Static, a far-away yard, a 12-step rim drifting over the beat
SONGS.append({"file": "05 NO SIGNAL", "name": "NO SIGNAL", "bpm": 110,
  "pads": {"1Y": KICK, "1X": SN_LOFI, "1B": H_TICK, "5A": RIM, "2X": B808, "4A": VOX, "6A": PLAY2, "2B": CRACKLE},
  "parts": {"beat": {"len": 16, "lanes": [{"pad": "1Y", "hits": "x......x..x....."}, {"pad": "1X", "hits": "....x.......x..."},
                                         {"pad": "1B", "hits": "x.xxx.x.x.xxx.x.", "vol": 55}]},
            "rim": {"len": 12, "lanes": [{"pad": "5A", "hits": "x..x..x..x..", "vol": 70}]},
            "bass": {"lanes": [{"pad": "2X", "notes": "A1 . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .  F1 . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .  C2 . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .  G1 . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .", "vol": 90}]},
            "vox": {"len": 80, "lanes": [{"pad": "4A", "hits": "x", "vol": 85}, {"pad": "4A", "notes": ". . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . E5", "vol": 45}]},
            "static": once("2B", 80, 64), "yard": once("6A", 80, 192)},
  "sections": [sec("STATIC", 8, ["static", "yard", "vox"], ["RING MOD", 30, 50]),
               sec("BASS", 8, ["bass", "yard", "static"], ["WARM SAT", 50, 60]),
               sec("SIGNAL", 24, ["beat", "rim", "bass"], ["CRUSHER", 55, 60]),
               sec("LOST", 16, ["rim", "vox", "yard", "static"], ["TAPE ECHO", 50, 55]),
               sec("CUT", 8, ["yard"], ["FILTER", 30, 30])]})

# 6. CONTINUE?: the LEVEL 1 riff slow and low on the music box, half a beat, the cat at the end
SONGS.append({"file": "06 CONTINUE", "name": "CONTINUE?", "bpm": 89,
  "pads": {"1Y": KICK, "1A": CLAP, "3B": BOX, "4X": PAD_EM7, "4Y": PAD_DM9, "6A": PLAY1, "6B": CAT2},
  "parts": {"riff": {"lanes": [{"pad": "3B", "notes": "A4 A4 C5 A4 G4 E4 G4 A4  A4 A4 C5 A4 G4 F4 E4 D4", "step": 4, "vol": 62}]},
            "half": {"len": 16, "lanes": [{"pad": "1Y", "hits": "x.......x.......", "vol": 65}, {"pad": "1A", "hits": "....x.......x...", "vol": 70}]},
            "pad": {"len": 64, "lanes": [{"pad": "4X", "hits": "x...", "step": 16, "vol": 45}, {"pad": "4Y", "hits": "..x.", "step": 16, "vol": 45}]},
            "yard": once("6A", 65, 160), "cat": once("6B", 75, 160),
            "last_a": {"len": 4096, "lanes": [{"pad": "3B", "notes": "A4", "vol": 75}]}},
  "sections": [sec("COUNTDOWN", 8, ["riff"], ["REVERB", 60, 45]),
               sec("HALF", 16, ["riff", "half", "pad"], ["CASSETTE", 30, 40]),
               sec("MEMORY", 12, ["riff", "pad", "yard", "cat"], ["REVERB", 70, 55]),
               sec("END", 4, ["last_a", "yard", "cat"], ["FILTER", 35, 20])]})

# 7. DVOR: the long calm one at 82, a two-bar beat, 24-step rim and bass, e-piano and the cat
SONGS.append({"file": "07 DVOR", "name": "DVOR", "bpm": 82,
  "pads": {"1Y": K_DEEP, "1A": CLAP_WIDE, "1B": H_TICK, "5A": RIM, "2X": B808, "4Y": BELL, "4B": EPIANO, "6A": PLAY1, "6B": CAT1, "6X": CAT2},
  "parts": {"beat": {"lanes": [{"pad": "1Y", "hits": "x.........x.....x...............", "vol": 80},
                               {"pad": "1A", "hits": "........x...............x.......", "vol": 60},
                               {"pad": "1B", "hits": "x...x...x...x...x...x...x..xx...", "vol": 45}]},
            "drift": {"len": 24, "lanes": [{"pad": "5A", "hits": "x......x..........x.....", "vol": 60},
                                          {"pad": "2X", "notes": "A1 . . . . . . . . . . . E1 . . . . . . . . . . .", "vol": 80}]},
            "keys": {"lanes": [{"pad": "4B", "notes": "A3 . . . . . . . F3 . . . . . . .  C4 . . . . . . . G3 . . . . . . .", "step": 2, "vol": 60},
                               {"pad": "4B", "notes": "E4 . . . . . . . C4 . . . . . . .  G4 . . . . . . . D4 . . . . . . .", "step": 2, "vol": 45}]},
            "bells": {"lanes": [{"pad": "4Y", "notes": ". . . . E5 . . . . . . . C5 . . .  . . . . G5 . . . . . A5 . . . . .", "step": 4, "vol": 40}]},
            "yard": once("6A", 35, 192), "cat": once("6B", 55, 160), "cat2": once("6X", 55, 160)},
  "sections": [sec("YARD", 8, ["yard", "keys"], ["CHORUS", 45, 50]),
               sec("WALK", 24, ["beat", "drift", "keys", "yard"], ["VINYL", 35, 45]),
               sec("EVENING", 16, ["drift", "bells", "keys", "cat"], ["REVERB", 60, 45]),
               sec("HOME", 12, ["beat", "keys", "bells", "cat2"], ["CASSETTE", 25, 35])]})


# 8. LEVEL UP: bright chiptune EDM at 145 in C major: square arpeggios, octave bass, snare-roll build, pumping drop
K_PUNCH, C_SNAP, H_CLOSED, S_TIGHT = "01 KICKS/006 KICK PUNCH.wav", "03 CLAPS/003 CLAP SNAP.wav", "04 HATS/001 HAT CLOSED.wav", "02 SNARES/004 SNARE TIGHT.wav"
ARP = " ".join(["C4 E4 G4 C5 G4 E4 C4 E4"] * 2 + ["A3 C4 E4 A4 E4 C4 A3 C4"] * 2 + ["F3 A3 C4 F4 C4 A3 F3 A3"] * 2 + ["G3 B3 D4 G4 D4 B3 G3 B3"] * 2)
LEAD = "E5 . G5 . A5 G5 E5 .  C5 . E5 . G5 . E5 .  F5 . A5 . C6 A5 G5 .  D5 . G5 . B5 . G5 ."
OCT = "C2 C3 C2 C3 C2 C3 C2 C3  A1 A2 A1 A2 A1 A2 A1 A2  F1 F2 F1 F2 F1 F2 F1 F2  G1 G2 G1 G2 G1 G2 G1 G2"
SONGS.append({"file": "08 LEVEL UP", "name": "LEVEL UP", "bpm": 145,
  "pads": {"1Y": K_PUNCH, "1X": C_SNAP, "1A": H_CLOSED, "1B": S_TIGHT, "3Y": SQUARE, "3B": BOX, "2X": ACID, "2B": PLUCK,
           "4B": RISER, "3X": LASER, "4A": IMPACT, "6B": FIGHT},
  "parts": {"drums": {"len": 64, "lanes": [{"pad": "1Y", "hits": "x...x...x...x..." * 4},
                                          {"pad": "1X", "hits": "....x.......x..." * 4},
                                          {"pad": "1A", "hits": "..x...x...x...x." * 4, "vol": 70},
                                          {"pad": "1B", "hits": "." * 60 + "xxxx", "vol": 80}]},
            "arp": {"lanes": [{"pad": "3Y", "notes": ARP, "vol": 42}]},
            "lead": {"lanes": [{"pad": "2B", "notes": LEAD, "step": 2, "vol": 70}]},
            "box": {"lanes": [{"pad": "3B", "notes": LEAD, "step": 2, "vol": 70}]},
            "bass": {"lanes": [{"pad": "2X", "notes": OCT, "step": 2, "vol": 72}]},
            "roll4": {"len": 16, "lanes": [{"pad": "1B", "hits": "x...x...x...x...", "vol": 70}]},
            "roll8": {"len": 16, "lanes": [{"pad": "1B", "hits": "x.x.x.x.x.x.x.x.", "vol": 80}]},
            "roll16": {"len": 16, "lanes": [{"pad": "1B", "hits": "xxxxxxxxxxxxxxxx", "vol": 90}]},
            "kick4": {"len": 16, "lanes": [{"pad": "1Y", "hits": "x...x...x...x...", "vol": 80}]},
            "rise": once("4B", 90), "zap": {"len": 64, "lanes": [{"pad": "3X", "hits": "x", "vol": 60}]},
            "drop": {"len": 4096, "lanes": [{"pad": "4A", "hits": "x"}, {"pad": "6B", "hits": "x"}]}},
  "sections": [sec("INTRO", 8, ["box"], ["FILTER", 40, 30]),
               sec("BUILD", 4, ["arp", "roll4", "kick4", "rise"], ["HP FILTER", 30, 30]),
               sec("BUILD 2", 2, ["arp", "roll8"], ["HP FILTER", 50, 35]),
               sec("BUILD 3", 1, ["roll16"], ["HP FILTER", 70, 40]),
               sec("GAP", 1, [], None),
               sec("DROP", 16, ["drop", "drums", "arp", "lead", "bass", "zap"], ["TREMOLO", 10, 60]),
               sec("BREAK", 8, ["box", "bass"], ["SLICER", 40, 70]),
               sec("BUILD 4", 4, ["arp", "roll4", "kick4", "rise"], ["HP FILTER", 30, 30]),
               sec("BUILD 5", 2, ["arp", "roll8"], ["HP FILTER", 50, 35]),
               sec("BUILD 6", 1, ["roll16"], ["HP FILTER", 70, 40]),
               sec("GAP 2", 1, [], None),
               sec("DROP 2", 16, ["drop", "drums", "arp", "lead", "bass", "zap"], ["CRUSHER", 30, 40]),
               sec("OUT", 4, ["box"], ["TAPE ECHO", 50, 45])]})


# ---------------------------------------------------------------------------------------------
# helpers for the long tracks
def hits(n, on, soft=(), every=16):
    """a hit string of n steps: `on` and `soft` are step numbers inside each `every`-step group"""
    out = []
    for k in range(n):
        m = k % every
        out.append("x" if m in on else ("o" if m in soft else "."))
    return "".join(out)


def notes_line(seq, gap=0):
    """notes with `gap` rests after each one"""
    return " ".join(sum([[n] + ["."] * gap for n in seq], []))


for s_ in SONGS:
    s_["folder"] = "01 EP"

# ---------------------------------------------------------------------------------------------
# 02 AMBIENT: five long, warm, early-90s style ambient beat tracks with a childhood glow
DRONE, TAPECHORD, WARMPAD, REVSWELL, CRUSHVOX = "START/20_sub_drone.wav", "START/19_tape_chord.wav", "START/17_warm_pad.wav", "START/21_reverse_swell.wav", "START/24_crushed_vox.wav"
ORGAN = "09 KEYS/034 KEYS ORGAN A4.wav"
SUB = "07 BASS/004 BASS SUB C2.wav"
PAD_AM7 = "09 KEYS/010 KEYS PAD A MAJ7.wav"
GHOSTBREAK = {"len": 32, "lanes": [
    {"pad": "1Y", "hits": "x.....x...x.....x.........x.....", "vol": 80},
    {"pad": "1X", "hits": "....x..o....x.......x..o....x..o", "vol": 55},
    {"pad": "1B", "hits": "x.x.x.x.x.x.x.x.x.x.x.x.x.xxx.x.", "vol": 35}]}

SONGS.append({"folder": "02 AMBIENT", "file": "01 FIRST LIGHT", "name": "FIRST LIGHT", "bpm": 88,
  "pads": {"4Y": DRONE, "4X": TAPECHORD, "4A": PAD_DM9, "4B": PAD_EM7, "3B": BOX, "1Y": K_DEEP, "1A": RIM, "1B": SHAKER, "2X": SUB, "6A": PLAY1, "2B": CRACKLE},
  "parts": {"drone": once("4Y", 70, 64), "tape": once("4X", 60, 128),
            "pads": {"len": 128, "lanes": [{"pad": "4A", "hits": "x...", "step": 32, "vol": 55}, {"pad": "4B", "hits": "..x.", "step": 32, "vol": 55}]},
            "box": {"lanes": [{"pad": "3B", "notes": "E5 . A5 . . . G5 . E5 . D5 . . . . .  C5 . E5 . . . D5 . B4 . A4 . . . . .", "step": 2, "vol": 55}]},
            "beat": {"len": 32, "lanes": [{"pad": "1Y", "hits": "x.........x.....x...............", "vol": 70},
                                          {"pad": "1A", "hits": "........x...............x.....x.", "vol": 45},
                                          {"pad": "1B", "hits": "xoxoxoxoxoxoxoxoxoxoxoxoxoxoxoxo", "vol": 30}]},
            "bass": {"lanes": [{"pad": "2X", "notes": "D2 . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .  E2 . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .  G1 . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .  E2 . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .", "vol": 75}]},
            "yard": once("6A", 45, 160), "dust": once("2B", 40, 64)},
  "sections": [sec("DAWN", 8, ["drone", "tape", "dust"], ["TAPE ECHO", 45, 45]),
               sec("BOX", 16, ["drone", "pads", "box", "dust"], ["TAPE ECHO", 40, 50]),
               sec("WALK", 24, ["pads", "box", "beat", "bass", "dust"], ["CHORUS", 45, 45]),
               sec("YARD", 16, ["pads", "beat", "bass", "yard"], ["VINYL", 35, 45]),
               sec("BOX 2", 16, ["pads", "box", "beat", "bass", "yard"], ["CHORUS", 50, 50]),
               sec("FADE", 8, ["drone", "box", "yard"], ["REVERB", 70, 55])]})

SONGS.append({"folder": "02 AMBIENT", "file": "02 SCHOOL BUS", "name": "SCHOOL BUS", "bpm": 96,
  "pads": {"1Y": K_DEEP, "1X": SN_LOFI, "1B": H_TICK, "4B": EPIANO, "4Y": BELL, "2X": SUB, "6A": PLAY2, "4A": WARMPAD},
  "parts": {"break": GHOSTBREAK,
            "keys": {"lanes": [{"pad": "4B", "notes": "A3 . . . . . . .  F3 . . . . . . .  C4 . . . . . . .  G3 . . . . . . .", "step": 4, "vol": 55},
                               {"pad": "4B", "notes": "C4 . . . . . . .  A3 . . . . . . .  E4 . . . . . . .  B3 . . . . . . .", "step": 4, "vol": 45},
                               {"pad": "4B", "notes": "E4 . . . . . . .  C4 . . . . . . .  G4 . . . . . . .  D4 . . . . . . .", "step": 4, "vol": 40}]},
            "bass": {"lanes": [{"pad": "2X", "notes": "A1 . . . . . A1 .  F1 . . . . . F1 .  C2 . . . . . C2 .  G1 . . . . . G1 .", "step": 4, "vol": 80}]},
            "bells": {"lanes": [{"pad": "4Y", "notes": "E5 . C5 . A4 . . .  . . . . . . . .  G5 . E5 . C5 . . .  B4 . . . D5 . . .", "step": 4, "vol": 40}]},
            "warm": once("4A", 55, 64), "bus": once("6A", 50, 192)},
  "sections": [sec("STOP", 8, ["warm", "bus", "keys"], ["CASSETTE", 25, 35]),
               sec("RIDE", 24, ["break", "keys", "bass"], ["VINYL", 35, 45]),
               sec("WINDOW", 16, ["keys", "bells", "bass", "bus"], ["CHORUS", 50, 45]),
               sec("RIDE 2", 24, ["break", "keys", "bass", "bells"], ["VINYL", 40, 50]),
               sec("HOME", 18, ["keys", "bells", "bus"], ["TAPE ECHO", 45, 50])]})

SONGS.append({"folder": "02 AMBIENT", "file": "03 DACHA RAIN", "name": "DACHA RAIN", "bpm": 82,
  "pads": {"2B": CRACKLE, "4A": WARMPAD, "3A": FMBELL, "4Y": BELL, "6B": CAT1, "6X": CAT2, "1Y": K_DEEP, "1B": SHAKER, "4X": PAD_AM7, "4B": PAD_EM7},
  "parts": {"rain": once("2B", 70, 48), "warm": once("4A", 60, 48),
            "chords": {"len": 128, "lanes": [{"pad": "4X", "hits": "x...", "step": 32, "vol": 45}, {"pad": "4B", "hits": "..x.", "step": 32, "vol": 50}]},
            "drops": {"lanes": [{"pad": "4Y", "notes": ". . . . E5 . . . . . . . . . . .  . . A4 . . . . . . . C5 . . . . .  . . . . . . G4 . . . . . . . . .  . E5 . . . . . . . . . . D5 . . .", "vol": 40}]},
            "fm": {"len": 96, "lanes": [{"pad": "3A", "hits": "x", "vol": 45}]},
            "soft": {"len": 32, "lanes": [{"pad": "1Y", "hits": "x...............x.........x.....", "vol": 60},
                                          {"pad": "1B", "hits": "..x...x...x...x...x...x...x...x.", "vol": 30}]},
            "cat": once("6B", 60, 160), "cat2": once("6X", 60, 160)},
  "sections": [sec("RAIN", 12, ["rain", "warm", "drops"], ["REVERB", 60, 45]),
               sec("PORCH", 20, ["rain", "chords", "drops", "fm"], ["PHASER", 30, 40]),
               sec("TEA", 24, ["rain", "chords", "drops", "soft", "cat"], ["CHORUS", 45, 45]),
               sec("NIGHT", 24, ["rain", "warm", "drops", "fm", "soft", "cat2"], ["TAPE ECHO", 45, 50]),
               sec("SLEEP", 12, ["rain", "warm", "cat"], ["REVERB", 75, 55])]})

SONGS.append({"folder": "02 AMBIENT", "file": "04 TV SNOW", "name": "TV SNOW", "bpm": 100,
  "pads": {"6X": DREAMS[0], "6Y": DREAMS[1], "5X": DREAMS[2], "5Y": DREAMS[3], "4A": CRUSHVOX, "2B": CRACKLE, "1Y": K_DEEP, "1A": CLAP_WIDE, "1B": H_TICK, "4B": REVSWELL, "2X": SUB},
  "parts": {"dreams": {"len": 256, "lanes": [{"pad": "6X", "hits": "x...", "step": 64, "vol": 80}, {"pad": "6Y", "hits": ".x..", "step": 64, "vol": 80},
                                             {"pad": "5X", "hits": "..x.", "step": 64, "vol": 85}, {"pad": "5Y", "hits": "...x", "step": 64, "vol": 85}]},
            "snow": once("2B", 75, 64),
            "vox": {"len": 64, "lanes": [{"pad": "4A", "hits": "x", "vol": 40}]},
            "swell": {"len": 64, "lanes": [{"pad": "4B", "hits": "." * 48 + "x", "vol": 50}]},
            "beat": {"len": 16, "lanes": [{"pad": "1Y", "hits": "x.......x.x.....", "vol": 70}, {"pad": "1A", "hits": "....x.......x...", "vol": 50},
                                          {"pad": "1B", "hits": "x.x.x.x.x.x.x.xx", "vol": 35}]},
            "bass": {"lanes": [{"pad": "2X", "notes": "C2 . . . . . . . . . . . . . . .  A1 . . . . . . . . . . . . . . .  F1 . . . . . . . . . . . . . . .  G1 . . . . . . . . . . . . . . .", "vol": 75}]}},
  "sections": [sec("SNOW", 8, ["snow", "vox", "swell"], ["LO-FI", 40, 45]),
               sec("CHANNEL 1", 32, ["dreams", "snow"], ["CASSETTE", 25, 40]),
               sec("CHANNEL 2", 32, ["dreams", "beat", "bass"], ["VINYL", 35, 45]),
               sec("STATIC", 8, ["snow", "vox", "swell"], ["RING MOD", 25, 40]),
               sec("CHANNEL 3", 16, ["dreams", "beat", "bass", "snow"], ["CHORUS", 45, 45]),
               sec("OFF", 4, ["snow"], ["LO-FI", 60, 40])]})

SONGS.append({"folder": "02 AMBIENT", "file": "05 LAST SUMMER", "name": "LAST SUMMER", "bpm": 90,
  "pads": {"3B": BOX, "4B": ORGAN, "2X": SUB, "1Y": K_DEEP, "1X": SN_LOFI, "1B": H_TICK, "4A": WARMPAD, "4Y": BELL, "6A": PLAY1, "6B": CAT1, "2B": CRACKLE},
  "parts": {"ostinato": {"lanes": [{"pad": "3B", "notes": "A4 C5 E5 C5 A4 C5 E5 C5  F4 A4 C5 A4 F4 A4 C5 A4  C5 E5 G5 E5 C5 E5 G5 E5  G4 B4 D5 B4 G4 B4 D5 B4", "step": 2, "vol": 45}]},
            "organ": {"lanes": [{"pad": "4B", "notes": "A3 . . . . . . .  F3 . . . . . . .  C4 . . . . . . .  G3 . . . . . . .", "step": 8, "vol": 40},
                                {"pad": "4B", "notes": "E4 . . . . . . .  C4 . . . . . . .  G4 . . . . . . .  D4 . . . . . . .", "step": 8, "vol": 35}]},
            "bass": {"lanes": [{"pad": "2X", "notes": "A1 . . . . . . . . . . . A1 . . .  F1 . . . . . . . . . . . F1 . . .  C2 . . . . . . . . . . . C2 . . .  G1 . . . . . . . . . . . G1 . . .", "step": 2, "vol": 80}]},
            "break": GHOSTBREAK,
            "bells": {"lanes": [{"pad": "4Y", "notes": "E5 . . . D5 . . . C5 . . . . . . .  A4 . . . C5 . . . G4 . . . . . . .", "step": 4, "vol": 35}]},
            "warm": once("4A", 55, 64), "dust": once("2B", 40, 64), "yard": once("6A", 50, 160), "cat": once("6B", 65, 160)},
  "sections": [sec("JUNE", 8, ["ostinato", "warm", "dust"], ["TAPE ECHO", 40, 45]),
               sec("JULY", 16, ["ostinato", "organ", "dust"], ["CHORUS", 45, 45]),
               sec("RIVER", 24, ["ostinato", "organ", "bass", "break"], ["VINYL", 35, 45]),
               sec("BIKES", 24, ["ostinato", "organ", "bass", "break", "bells", "yard"], ["CHORUS", 50, 50]),
               sec("AUGUST", 24, ["organ", "bass", "bells", "yard"], ["TAPE ECHO", 50, 55]),
               sec("SEPTEMBER", 16, ["ostinato", "warm", "cat"], ["REVERB", 70, 55])]})

# ---------------------------------------------------------------------------------------------
# 03 FAST TECHNO: five driving tracks at 145-160 BPM, each over three minutes
STAB, METAL, RATCHET, STUTTER, ACID_ACC = "08 SYNTH/010 SYN STAB A SUS2.wav", "START/12_metal_fm.wav", "START/11_ratchet_clicks.wav", "START/10_stutter_snare.wav", "START/14_acid_accent.wav"
K_CRUSH, H_CRUSH, CONGA, TOM = "01 KICKS/001 KICK CRUSH.wav", "04 HATS/008 HAT CRUSH.wav", "05 PERC/006 PERC CONGA.wav", "05 PERC/003 PERC TOM.wav"
REESE = "07 BASS/006 BASS REESE D2.wav"
FOUR = {"pad": "1Y", "hits": "x...x...x...x..."}


def techno(kick, extra_lanes, len_=16):
    return {"len": len_, "lanes": [dict(kick)] + extra_lanes}


SONGS.append({"folder": "03 FAST TECHNO", "file": "01 RUSH HOUR", "name": "RUSH HOUR", "bpm": 148,
  "pads": {"1Y": K_DIRTY, "1X": C_SNAP, "1A": H_CLOSED, "1B": H_OPEN, "2X": SUB, "3A": METAL, "3X": STAB, "4B": RISER, "4A": IMPACT},
  "parts": {"kick": {"len": 16, "lanes": [FOUR]},
            "rumble": {"lanes": [{"pad": "2X", "notes": ". . A1 . . . A1 . . . A1 . . . A1 .", "vol": 45}]},
            "hats": {"len": 16, "lanes": [{"pad": "1A", "hits": "xoxoxoxoxoxoxoxo", "vol": 45}, {"pad": "1B", "hits": "..x...x...x...x.", "vol": 60}]},
            "clap": {"len": 16, "lanes": [{"pad": "1X", "hits": "....x.......x...", "vol": 75}]},
            "metal": {"len": 16, "lanes": [{"pad": "3A", "hits": "...x..x....x..x.", "vol": 45}]},
            "stab": {"len": 12, "lanes": [{"pad": "3X", "hits": "x.....x..x..", "vol": 55}]},
            "rise": once("4B", 85), "hit": once("4A", 90)},
  "sections": [sec("ENGINE", 16, ["kick", "rumble", "hats"], ["HP FILTER", 35, 30]),
               sec("PLATFORM", 16, ["kick", "rumble", "hats", "clap", "metal"], ["DISTORTION", 30, 45]),
               sec("EXPRESS", 32, ["hit", "kick", "rumble", "hats", "clap", "metal", "stab"], ["DISTORTION", 40, 50]),
               sec("TUNNEL", 8, ["stab", "rise", "hats"], ["TAPE ECHO", 50, 55]),
               sec("EXPRESS 2", 32, ["hit", "kick", "rumble", "hats", "clap", "metal", "stab"], ["SLICER", 30, 60]),
               sec("ARRIVAL", 12, ["kick", "hats"], ["HP FILTER", 60, 35])]})

ACIDLINE = "A1 A1 A2 A1 C2 A1 A2 E2  A1 A1 G2 A1 C2 D2 A2 A1"
SONGS.append({"folder": "03 FAST TECHNO", "file": "02 ACID RAIN", "name": "ACID RAIN", "bpm": 150,
  "pads": {"1Y": K_PUNCH, "1X": C_SNAP, "1A": H_CLOSED, "1B": H_OPEN, "2X": ACID, "2B": ACID_ACC, "4B": RISER, "4A": IMPACT, "2A": CRACKLE},
  "parts": {"kick": {"len": 16, "lanes": [FOUR]},
            "hats": {"len": 16, "lanes": [{"pad": "1A", "hits": "x.xxx.xxx.xxx.xx", "vol": 40}, {"pad": "1B", "hits": "..x...x...x...x.", "vol": 55}]},
            "clap": {"len": 16, "lanes": [{"pad": "1X", "hits": "....x.......x...", "vol": 70}]},
            "acid": {"lanes": [{"pad": "2X", "notes": ACIDLINE, "vol": 65}]},
            "accent": {"len": 32, "lanes": [{"pad": "2B", "hits": "......x.........x.....x.........", "vol": 50}]},
            "rain": once("2A", 60, 64), "rise": once("4B", 85), "hit": once("4A", 90)},
  "sections": [sec("CLOUDS", 16, ["kick", "hats", "rain"], ["FILTER", 40, 30]),
               sec("DRIZZLE", 16, ["kick", "hats", "acid"], ["AUTO WAH", 40, 60]),
               sec("STORM", 32, ["hit", "kick", "hats", "clap", "acid", "accent"], ["RESONATOR", 45, 45]),
               sec("EYE", 8, ["acid", "rain", "rise"], ["TAPE ECHO", 50, 55]),
               sec("STORM 2", 32, ["hit", "kick", "hats", "clap", "acid", "accent"], ["DISTORTION", 35, 50]),
               sec("PUDDLES", 16, ["kick", "acid", "rain"], ["AUTO WAH", 60, 60])]})

SONGS.append({"folder": "03 FAST TECHNO", "file": "03 METRO", "name": "METRO", "bpm": 145,
  "pads": {"1Y": K_CRUSH, "1X": STUTTER, "1A": H_CRUSH, "1B": RATCHET, "3A": METAL, "2X": SUB, "4A": IMPACT, "6A": PLAY2},
  "parts": {"kick": {"len": 16, "lanes": [FOUR]},
            "rails": {"len": 16, "lanes": [{"pad": "1A", "hits": "xoxoxoxoxoxoxoxo", "vol": 50}, {"pad": "1B", "hits": "......x.......x.", "vol": 55}]},
            "doors": {"len": 32, "lanes": [{"pad": "1X", "hits": "....x.......x.......x.......x.xx", "vol": 65}]},
            "metal": {"len": 24, "lanes": [{"pad": "3A", "hits": "x..x.....x..x......x..x.", "vol": 50}]},
            "sub": {"lanes": [{"pad": "2X", "notes": "A1 . . . . . . . . . . . . . . .  A1 . . . . . . . . . . . F1 . G1 .", "vol": 70}]},
            "crowd": once("6A", 55, 192), "hit": once("4A", 90)},
  "sections": [sec("STATION", 8, ["crowd", "rails"], ["RING MOD", 25, 40]),
               sec("DEPART", 24, ["kick", "rails", "sub"], ["CRUSHER", 55, 50]),
               sec("LINE 1", 32, ["hit", "kick", "rails", "doors", "metal", "sub"], ["DISTORTION", 40, 50]),
               sec("TRANSFER", 8, ["crowd", "metal"], ["TAPE ECHO", 50, 55]),
               sec("LINE 2", 32, ["hit", "kick", "rails", "doors", "metal", "sub"], ["CRUSHER", 35, 55]),
               sec("LAST STOP", 8, ["kick", "crowd"], ["HP FILTER", 60, 35])]})

SONGS.append({"folder": "03 FAST TECHNO", "file": "04 NIGHT SHIFT", "name": "NIGHT SHIFT", "bpm": 152,
  "pads": {"1Y": K_DIRTY, "1X": C_SNAP, "1A": H_CLOSED, "1B": H_OPEN, "5B": REESE, "5A": RIM, "4A": CRUSHVOX, "3X": STAB, "4B": RISER},
  "parts": {"kick": {"len": 16, "lanes": [FOUR]},
            "hats": {"len": 16, "lanes": [{"pad": "1A", "hits": "x.x.x.x.x.x.x.x.", "vol": 40}, {"pad": "1B", "hits": "..x...x...x...x.", "vol": 55}]},
            "clap": {"len": 16, "lanes": [{"pad": "1X", "hits": "....x.......x...", "vol": 65}]},
            "reese": {"len": 32, "lanes": [{"pad": "5B", "hits": "x.......x.......x.......x...x...", "vol": 55}]},
            "drift": {"len": 24, "lanes": [{"pad": "5A", "hits": "x..x..x...x..x..x..x....", "vol": 50}]},
            "vox": {"len": 64, "lanes": [{"pad": "4A", "hits": "................x...............................x.......x.......", "vol": 50}]},
            "stab": {"len": 20, "lanes": [{"pad": "3X", "hits": "x.......x...........", "vol": 45}]},
            "rise": once("4B", 80)},
  "sections": [sec("CLOCK IN", 16, ["kick", "hats", "drift"], ["FLANGER", 30, 40]),
               sec("SHIFT", 32, ["kick", "hats", "clap", "reese", "drift"], ["DISTORTION", 30, 45]),
               sec("BREAK", 8, ["vox", "stab", "rise"], ["TAPE ECHO", 55, 60]),
               sec("OVERTIME", 40, ["kick", "hats", "clap", "reese", "drift", "vox", "stab"], ["FLANGER", 40, 45]),
               sec("CLOCK OUT", 24, ["kick", "drift", "vox"], ["TAPE ECHO", 45, 50])]})

SONGS.append({"folder": "03 FAST TECHNO", "file": "05 HARD GROOVE", "name": "HARD GROOVE", "bpm": 160,
  "pads": {"1Y": K_PUNCH, "1X": C_SNAP, "1A": H_CLOSED, "1B": H_OPEN, "5Y": CONGA, "5X": TOM, "2X": ACID, "4A": IMPACT, "4B": RISER},
  "parts": {"kick": {"len": 16, "lanes": [FOUR]},
            "hats": {"len": 16, "lanes": [{"pad": "1A", "hits": "xxxxxxxxxxxxxxxx", "vol": 35}, {"pad": "1B", "hits": "..x...x...x...x.", "vol": 55}]},
            "clap": {"len": 16, "lanes": [{"pad": "1X", "hits": "....x.......x...", "vol": 70}]},
            "groove": {"len": 16, "lanes": [{"pad": "5Y", "hits": "x..x..x...x..x..", "vol": 55}, {"pad": "5X", "hits": "......x.......x.", "vol": 50}]},
            "groove2": {"len": 12, "lanes": [{"pad": "5Y", "hits": "x.x..x.x..x.", "vol": 50}]},
            "bass": {"lanes": [{"pad": "2X", "notes": ". . A1 . . . A1 . . . A1 . . . A2 .", "vol": 60}]},
            "rise": once("4B", 85), "hit": once("4A", 95)},
  "sections": [sec("WARM", 16, ["kick", "hats", "groove"], ["COMPRESSOR", 60, 50]),
               sec("GROOVE", 32, ["hit", "kick", "hats", "clap", "groove", "bass"], ["OVERDRIVE", 40, 50]),
               sec("PERC", 8, ["groove", "groove2", "rise"], ["SLICER", 40, 60]),
               sec("GROOVE 2", 40, ["hit", "kick", "hats", "clap", "groove", "groove2", "bass"], ["OVERDRIVE", 50, 55]),
               sec("OUT", 32, ["kick", "hats", "groove"], ["HP FILTER", 45, 35])]})


# ---------------------------------------------------------------------------------------------
# 1.18: more songs. Every folder gets ten. The new ones are built from a few recipes, each song
# with its own key, tempo, sounds, patterns and order of sections, so they do not sound alike.
import random

MT = "12 METRO/"
DOORS, DOORS_V, DEPART, PASS, STATION = MT + "001 DOORS CLOSING.wav", MT + "002 DOORS VOICE.wav", MT + "003 TRAIN DEPART.wav", MT + "004 PASSENGERS.wav", MT + "005 STATION.wav"
CARRIAGE = [MT + "%03d CARRIAGE %d.wav" % (6 + k, k + 1) for k in range(3)]
METRO7 = [MT + "%03d METRO %d.wav" % (9 + k, k + 1) for k in range(3)]
TUNNEL = [MT + "%03d TUNNEL %d.wav" % (12 + k, k + 1) for k in range(2)]
TRAINPASS = [MT + "%03d TRAIN PASS %d.wav" % (14 + k, k + 1) for k in range(2)]
NOKIA, NOKIA2 = CH + "010 NOKIA RING.wav", CH + "011 NOKIA RING 2X.wav"

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SCALES = {"minor": [0, 2, 3, 5, 7, 8, 10], "dorian": [0, 2, 3, 5, 7, 9, 10], "major": [0, 2, 4, 5, 7, 9, 11],
          "phrygian": [0, 1, 3, 5, 7, 8, 10], "lydian": [0, 2, 4, 6, 7, 9, 11]}


def nm(m):
    return "%s%d" % (NAMES[m % 12], m // 12 - 1)


class Key:
    def __init__(self, root, scale):
        self.root = NAMES.index(root)
        self.sc = SCALES[scale]

    def deg(self, d, octave):
        """scale degree d (0 = root, may be negative or above 6) in the given octave"""
        o, i = divmod(d, 7)
        return nm(12 * (octave + 1 + o) + self.root + self.sc[i])

    def chord(self, d, octave):
        return [self.deg(d, octave), self.deg(d + 2, octave), self.deg(d + 4, octave)]


def chord_lanes(pad, key, prog, octave, vol, every=16):
    """three lanes: each holds one note of every chord, one chord per `every` steps"""
    return [{"pad": pad, "notes": " ".join(key.chord(d, octave)[i] for d in prog), "step": every, "vol": vol - 6 * i} for i in range(3)]


def arp_lane(pad, key, prog, octave, shape, vol, step=2):
    out = []
    for d in prog:
        for k in shape:
            out.append("." if k is None else key.deg(d + k, octave))
    return {"pad": pad, "notes": " ".join(out), "step": step, "vol": vol}


def bass_lane(pad, key, prog, octave, rhythm, vol):
    """rhythm: 16 chars per bar, R = root, F = fifth, O = octave up, . = rest"""
    out = []
    for d in prog:
        for c in rhythm:
            out.append({"R": key.deg(d, octave), "F": key.deg(d + 4, octave), "O": key.deg(d + 7, octave)}.get(c, "."))
    return {"pad": pad, "notes": " ".join(out), "vol": vol}


def melody_lane(pad, key, rnd, bars, octave, density, vol, step=2):
    out, d = [], rnd.choice([0, 2, 4])
    for _ in range(bars * 16 // step):
        if rnd.random() < density:
            d = max(-2, min(9, d + rnd.choice([-2, -1, -1, 1, 1, 2, 3, -3])))
            out.append(key.deg(d, octave))
        else:
            out.append(".")
    return {"pad": pad, "notes": " ".join(out), "step": step, "vol": vol}


BREAKS = {
    "ghost": GHOSTBREAK["lanes"],
    "half": [{"pad": "1Y", "hits": "x...............x.....x.........", "vol": 75}, {"pad": "1X", "hits": "................x...............", "vol": 55},
             {"pad": "1B", "hits": "x...x...x...x...x...x...x...x.x.", "vol": 30}],
    "shuffle": [{"pad": "1Y", "hits": "x.....x.....x...x.....x.....x...", "vol": 75}, {"pad": "1X", "hits": "....x.......x.o.....x.......x...", "vol": 55},
                {"pad": "1B", "hits": "x.ox.ox.ox.ox.ox.ox.ox.ox.ox.ox.", "vol": 30}],
    "skip": [{"pad": "1Y", "hits": "x.........x.x.......x.....x.....", "vol": 75}, {"pad": "1X", "hits": "....x..........o....x...........", "vol": 55},
             {"pad": "1B", "hits": "..x...x...x...x...x...x...x..xx.", "vol": 30}],
    "dub": [{"pad": "1Y", "hits": "x.......x.......x.......x.......", "vol": 65}, {"pad": "1X", "hits": "........x...............x.....o.", "vol": 45},
            {"pad": "1B", "hits": "..x...x...x...x...x...x...x...x.", "vol": 28}],
}


def ambient(file, name, bpm, root, scale, prog, sounds, beat, plan, fx, seed, texture=(), shape=(0, 2, 4, 2, 7, 4, 2, 4)):
    """a long ambient beat song: bed + chords + arpeggio + bells + bass + a break + textures"""
    rnd = random.Random(seed)
    key = Key(root, scale)
    pads = {"1Y": sounds["kick"], "1X": sounds["snare"], "1B": sounds["hat"], "4Y": sounds["bed"], "4X": sounds["chords"],
            "3B": sounds["arp"], "4A": sounds["bells"], "2X": SUB, "2B": CRACKLE}
    parts = {"bed": once("4Y", 58, 16), "dust": once("2B", 38, 32),
             "chords": {"lanes": chord_lanes("4X", key, prog, 3, 46)},
             "arp": {"lanes": [arp_lane("3B", key, prog, 4, shape, 42)]},
             "bells": {"lanes": [melody_lane("4A", key, rnd, len(prog) * 2, 5, 0.18, 36, 4)]},
             "bass": {"lanes": [bass_lane("2X", key, prog, 1, sounds.get("bassline", "R.......R.....R."), 76)]},
             "beat": {"len": 32, "lanes": [dict(l) for l in BREAKS[beat]]}}
    for k, (pad, path, every, vol) in enumerate(texture):
        pads[pad] = path
        parts["tex%d" % k] = once(pad, vol, every)
    tex = ["tex%d" % k for k in range(len(texture))]
    sections = []
    for i, (sname, bars, what) in enumerate(plan):
        play = []
        for w in what.split():
            play += tex if w == "tex" else ([w] if w in parts else [])
        sections.append(sec(sname, bars, play, fx[i % len(fx)]))
    return {"file": file, "name": name, "bpm": bpm, "pads": pads, "parts": parts, "sections": sections}


def techno_song(file, name, bpm, root, sounds, hat_pat, perc, bassline, plan, fx, texture=(), stab=None, acid=None, rumble="..R...R...R...R.",
                clap="....x.......x..."):
    key = Key(root, "minor")
    pads = {"1Y": sounds["kick"], "1X": sounds["clap"], "1A": sounds["hat"], "1B": H_OPEN, "2X": sounds.get("bass", SUB),
            "5Y": sounds["perc"], "4B": RISER, "4A": IMPACT}
    parts = {"kick": {"len": 16, "lanes": [FOUR]},
             "hats": {"len": 16, "lanes": [{"pad": "1A", "hits": hat_pat, "vol": 42}, {"pad": "1B", "hits": "..x...x...x...x.", "vol": 52}]},
             "clap": {"len": 16, "lanes": [{"pad": "1X", "hits": clap, "vol": 70}]},
             "perc": {"len": len(perc), "lanes": [{"pad": "5Y", "hits": perc, "vol": 50}]},
             "rumble": {"lanes": [bass_lane("2X", key, bassline, 1, rumble, 50)]},
             "rise": once("4B", 82), "hit": once("4A", 90)}
    if stab:
        pads["3X"] = sounds.get("stab", STAB)
        parts["stab"] = {"len": len(stab), "lanes": [{"pad": "3X", "hits": stab, "vol": 50}]}
    if acid:
        pads["2B"] = ACID
        parts["acid"] = {"lanes": [{"pad": "2B", "notes": acid, "vol": 48}]}
    for k, (pad, path, every, vol) in enumerate(texture):
        pads[pad] = path
        parts["tex%d" % k] = once(pad, vol, every)
    tex = ["tex%d" % k for k in range(len(texture))]
    sections = []
    for i, (sname, bars, what) in enumerate(plan):
        play = []
        for w in what.split():
            play += tex if w == "tex" else ([w] if w in parts else [])
        sections.append(sec(sname, bars, play, fx[i % len(fx)]))
    return {"file": file, "name": name, "bpm": bpm, "pads": pads, "parts": parts, "sections": sections}


L = lambda n: "01 KICKS/%03d KICK %s.wav" % n
KICKS = {n: "01 KICKS/%s.wav" % f for n, f in [(1, "001 KICK CRUSH"), (2, "002 KICK CRUSH"), (3, "003 KICK DIRTY"), (4, "004 KICK BOOM"), (6, "006 KICK PUNCH"),
         (7, "007 KICK CRUSH"), (10, "010 KICK DIRTY"), (13, "013 KICK TIGHT"), (15, "015 KICK DEEP"), (17, "017 KICK DEEP"), (19, "019 KICK PUNCH"),
         (24, "024 KICK CRUSH"), (26, "026 KICK BOOM"), (32, "032 KICK CRUSH"), (33, "033 KICK TIGHT"), (37, "037 KICK CRUSH"), (43, "043 KICK DEEP"), (45, "045 KICK BOOM")]}
SNS = {n: "02 SNARES/%s.wav" % f for n, f in [(6, "006 SNARE LOFI"), (10, "010 SNARE ROOM"), (14, "014 SNARE LOFI"), (17, "017 SNARE ROOM"), (21, "021 SNARE LOFI"), (2, "002 SNARE FAT")]}
CLAPS = {n: "03 CLAPS/%s.wav" % f for n, f in [(1, "001 CLAP HALL"), (5, "005 CLAP SNAP"), (9, "009 CLAP WIDE"), (15, "015 CLAP HALL"), (16, "016 CLAP SNAP"), (26, "026 CLAP WIDE")]}
HATS = {n: "04 HATS/%s.wav" % f for n, f in [(2, "002 HAT TICK"), (4, "004 HAT CLOSED"), (5, "005 HAT TICK"), (8, "008 HAT CRUSH"), (11, "011 HAT CRUSH"),
        (13, "013 HAT CLOSED"), (14, "014 HAT TICK"), (16, "016 HAT CRUSH"), (22, "022 HAT CRUSH"), (25, "025 HAT CLOSED")]}
PERC = {n: "05 PERC/%s.wav" % f for n, f in [(4, "004 PERC BLOCK"), (8, "008 PERC RIM"), (9, "009 PERC TOM"), (10, "010 PERC BLOCK"), (12, "012 PERC CONGA"),
        (13, "013 PERC COWBELL"), (15, "015 PERC TOM"), (17, "017 PERC SHAKER"), (20, "020 PERC RIM"), (24, "024 PERC CONGA")]}
PADS_K = {n: "09 KEYS/%s.wav" % f for n, f in [(5, "005 KEYS PAD E MIN7"), (10, "010 KEYS PAD A MAJ7"), (15, "015 KEYS PAD D MIN9"), (20, "020 KEYS PAD G SUS2"),
          (25, "025 KEYS PAD C MIN"), (35, "035 KEYS PAD AS MIN7")]}
STABS = {n: "08 SYNTH/%s.wav" % f for n, f in [(1, "001 SYN STAB C MIN7"), (7, "007 SYN STAB FS MIN9"), (13, "013 SYN STAB C MIN"), (16, "016 SYN STAB DS DIM"),
         (19, "019 SYN STAB FS MIN7"), (31, "031 SYN STAB FS MIN"), (34, "034 SYN STAB A DIM")]}
FXS = {n: "10 FX/%s.wav" % f for n, f in [(2, "002 FX DROP"), (5, "005 FX GLITCH"), (12, "012 FX GLITCH"), (13, "013 FX VOX I"), (20, "020 FX VOX U"),
       (27, "027 FX VOX E"), (34, "034 FX VOX O"), (9, "009 FX DROP")]}

# ---- 01 EP: two more album tracks ---------------------------------------------------------------
SONGS.append(dict(ambient("09 DIAL UP", "DIAL-UP", 94, "A", "minor", [0, 5, 2, 6],
    {"kick": K_DEEP, "snare": SN_LOFI, "hat": HATS[2], "bed": TAPECHORD, "chords": EPIANO, "arp": PLUCK, "bells": BOX, "bassline": "R.....R...R....."},
    "skip", [("RING", 4, "tex bed dust"), ("CONNECT", 8, "bed arp dust"), ("ONLINE", 16, "chords arp beat bass dust"),
             ("CHAT", 8, "chords bells tex"), ("ONLINE 2", 16, "chords arp bells beat bass"), ("LOG OFF", 4, "bed tex")],
    [["LO-FI", 40, 45], ["CASSETTE", 25, 40], ["VINYL", 35, 45], ["TAPE ECHO", 45, 50], ["CHORUS", 45, 45], ["LO-FI", 55, 45]], "dialup",
    texture=[("6B", NOKIA2, 64, 65)]), folder="01 EP"))
SONGS.append(dict(techno_song("10 METRO KID", "METRO KID", 112, "A",
    {"kick": KICK, "clap": CLAP, "hat": HAT, "perc": COW_HI, "bass": B808},
    "xxxxxxxxxxxxxxxx", "x..x..x...x.x...", [0, 0, 5, 6],
    [("STATION", 4, "tex"), ("DOORS", 8, "kick hats perc"), ("RIDE", 16, "kick hats clap perc rumble"), ("TUNNEL", 8, "perc tex rise"),
     ("RIDE 2", 16, "hit kick hats clap perc rumble"), ("LAST STOP", 4, "tex")],
    [["RING MOD", 20, 35], ["WARM SAT", 55, 60], ["DISTORTION", 30, 45], ["TAPE ECHO", 50, 55], ["WARM SAT", 65, 70], ["REVERB", 60, 50]],
    texture=[("6A", DOORS_V, 64, 80), ("6X", CARRIAGE[0], 256, 45)], rumble="R.....R...R....."), folder="01 EP"))

# ---- 02 AMBIENT: five more, 3-5 minutes each ------------------------------------------------------
AMB_PLAN = lambda a, b, c, d, e, f: [("INTRO", a, "bed dust tex"), ("CHORDS", b, "bed chords arp dust"), ("WALK", c, "chords arp beat bass dust"),
                                    ("AWAY", d, "bed chords bells tex"), ("WALK 2", e, "chords arp bells beat bass"), ("OUTRO", f, "bed arp tex")]
SONGS.append(dict(ambient("06 NEW YEAR TV", "NEW YEAR TV", 84, "D", "dorian", [0, 3, 4, 3],
    {"kick": KICKS[17], "snare": SNS[10], "hat": HATS[5], "bed": PADS_K[15], "chords": ORGAN, "arp": BELL, "bells": BOX},
    "half", AMB_PLAN(8, 12, 24, 12, 24, 8), [["CHORUS", 40, 40], ["TAPE ECHO", 45, 50], ["VINYL", 30, 45], ["REVERB", 60, 50], ["CHORUS", 50, 50], ["REVERB", 70, 55]],
    "newyear", texture=[("6A", PLAY2, 192, 40)], shape=(0, 4, 7, 4, 2, 4, 7, 9)), folder="02 AMBIENT"))
SONGS.append(dict(ambient("07 GRANDMAS RADIO", "GRANDMA'S RADIO", 78, "F", "major", [0, 5, 3, 4],
    {"kick": KICKS[43], "snare": SNS[6], "hat": HATS[14], "bed": TAPECHORD, "chords": EPIANO, "arp": BOX, "bells": BELL, "bassline": "R.......F.......".replace("F", "R")},
    "dub", AMB_PLAN(8, 12, 20, 12, 20, 8), [["LO-FI", 35, 40], ["CASSETTE", 30, 40], ["VINYL", 40, 45], ["TAPE ECHO", 50, 55], ["CASSETTE", 35, 45], ["LO-FI", 50, 45]],
    "radio", texture=[("6B", CAT2, 160, 55)], shape=(0, 2, 4, 7, None, 4, 2, None)), folder="02 AMBIENT"))
SONGS.append(dict(ambient("08 NIGHT TRAIN", "NIGHT TRAIN", 92, "E", "minor", [0, 5, 3, 6],
    {"kick": KICKS[15], "snare": SNS[17], "hat": HATS[13], "bed": DRONE, "chords": EPIANO, "arp": PLUCK, "bells": BELL, "bassline": "R...R...R...R..."},
    "shuffle", AMB_PLAN(8, 16, 24, 12, 24, 12), [["PHASER", 30, 40], ["TAPE ECHO", 40, 50], ["CHORUS", 40, 45], ["REVERB", 60, 50], ["FLANGER", 30, 40], ["REVERB", 75, 55]],
    "nighttrain", texture=[("6A", TUNNEL[0], 256, 55), ("6X", TRAINPASS[0], 320, 40)], shape=(0, 2, 4, 2, 0, 2, 4, 6)), folder="02 AMBIENT"))
SONGS.append(dict(ambient("09 SNOW DAY", "SNOW DAY", 86, "G", "lydian", [0, 1, 0, 4],
    {"kick": KICKS[17], "snare": SNS[21], "hat": HATS[2], "bed": WARMPAD, "chords": EPIANO, "arp": BOX, "bells": FMBELL, "bassline": "R...........R..."},
    "ghost", AMB_PLAN(12, 12, 24, 12, 24, 12), [["REVERB", 55, 45], ["CHORUS", 45, 45], ["VINYL", 30, 45], ["TAPE ECHO", 45, 50], ["CHORUS", 55, 50], ["REVERB", 75, 55]],
    "snowday", texture=[("6A", PLAY1, 192, 40), ("6B", CAT1, 160, 50)], shape=(0, 4, 7, 11, 7, 4, 0, None)), folder="02 AMBIENT"))
SONGS.append(dict(ambient("10 EMPTY SCHOOL", "EMPTY SCHOOL", 96, "B", "phrygian", [0, 1, 0, 6],
    {"kick": KICKS[45], "snare": SNS[14], "hat": HATS[4], "bed": PADS_K[25], "chords": ORGAN, "arp": BELL, "bells": BOX, "bassline": "R.......R.R....."},
    "skip", AMB_PLAN(8, 16, 24, 16, 24, 8), [["RESONATOR", 20, 35], ["TAPE ECHO", 45, 55], ["CASSETTE", 25, 40], ["REVERB", 65, 50], ["PHASER", 35, 40], ["REVERB", 70, 55]],
    "school", texture=[("6A", STATION, 256, 35), ("6B", NOKIA, 128, 40)], shape=(0, 2, 4, None, 2, 4, 6, None)), folder="02 AMBIENT"))

# ---- 03 FAST TECHNO: five more, over 3 minutes ---------------------------------------------------
TP = lambda a, b, c, d, e, f: [("INTRO", a, "kick hats tex"), ("BUILD", b, "kick hats perc rumble"), ("MAIN", c, "hit kick hats clap perc rumble stab acid"),
                              ("BREAK", d, "stab acid tex rise"), ("MAIN 2", e, "hit kick hats clap perc rumble stab acid"), ("OUTRO", f, "kick hats tex")]
SONGS.append(dict(techno_song("06 RED LINE", "RED LINE", 146, "F",
    {"kick": KICKS[10], "clap": CLAPS[5], "hat": HATS[4], "perc": PERC[8], "stab": STABS[19]},
    "xoxoxoxoxoxoxoxo", "x..x..x..x..x.....x.....", [0, 0, 3, 4], TP(16, 16, 32, 8, 32, 16),
    [["HP FILTER", 40, 30], ["DISTORTION", 25, 40], ["DISTORTION", 35, 45], ["TAPE ECHO", 50, 55], ["FLANGER", 35, 40], ["HP FILTER", 60, 35]],
    texture=[("6A", METRO7[0], 256, 45)], stab="x.....x...x.....", acid=None), folder="03 FAST TECHNO"))
SONGS.append(dict(techno_song("07 PANEL HOUSE", "PANEL HOUSE", 150, "C",
    {"kick": KICKS[6], "clap": CLAPS[16], "hat": HATS[13], "perc": PERC[10]},
    "x.xxx.xxx.xxx.xx", "x.x..x.x..x.x..x.x..", [0, 5, 0, 6], TP(16, 16, 32, 8, 32, 16),
    [["FILTER", 40, 30], ["AUTO WAH", 35, 55], ["RESONATOR", 40, 45], ["TAPE ECHO", 55, 55], ["AUTO WAH", 50, 60], ["FILTER", 55, 30]],
    texture=[("6B", PLAY2, 192, 40)], acid="C2 C2 C3 C2 D#2 C2 G2 C2  C2 A#1 C3 C2 D#2 F2 G2 C2".replace("C2", "C2"), stab=None), folder="03 FAST TECHNO"))
SONGS.append(dict(techno_song("08 SIGNAL LOST", "SIGNAL LOST", 154, "D",
    {"kick": KICKS[19], "clap": CLAPS[9], "hat": HATS[25], "perc": FXS[12], "stab": STABS[7]},
    "x.x.x.x.x.x.x.xx", "x.......x...x.......x...x...", [0, 0, 0, 5], TP(16, 24, 32, 8, 32, 12),
    [["RING MOD", 25, 40], ["PHASER", 35, 40], ["DISTORTION", 30, 45], ["TAPE ECHO", 55, 60], ["SLICER", 35, 60], ["RING MOD", 40, 40]],
    texture=[("6A", NOKIA2, 128, 45)], stab="x.......x.....x.x.......", acid=None), folder="03 FAST TECHNO"))
SONGS.append(dict(techno_song("09 ESCALATOR", "ESCALATOR", 148, "G",
    {"kick": KICKS[33], "clap": CLAPS[26], "hat": HATS[5], "perc": PERC[13]},
    "xxxxxxxxxxxxxxxx", "x.x...x.x...x.x...x.", [0, 3, 5, 4], TP(16, 16, 32, 12, 32, 16),
    [["HP FILTER", 45, 30], ["TREMOLO", 40, 50], ["COMPRESSOR", 60, 50], ["TAPE ECHO", 50, 55], ["OVERDRIVE", 40, 50], ["HP FILTER", 60, 35]],
    texture=[("6A", DEPART, 256, 45)], acid="G1 G1 G2 G1 A#1 G1 D2 F2  G1 G1 G2 G1 A#1 C2 D2 G1", stab=None, rumble="R...R...R...R..."), folder="03 FAST TECHNO"))
SONGS.append(dict(techno_song("10 WHITE NIGHTS", "WHITE NIGHTS", 156, "E",
    {"kick": KICKS[26], "clap": CLAPS[1], "hat": HATS[2], "perc": PERC[17], "stab": STABS[1]},
    "x.xxx.xxx.xxx.xx", "x..x...x..x..x..x.....x.", [0, 5, 3, 6], TP(16, 16, 40, 8, 32, 16),
    [["FILTER", 45, 30], ["CHORUS", 40, 40], ["WARM SAT", 50, 55], ["REVERB", 60, 50], ["WARM SAT", 60, 60], ["FILTER", 55, 30]],
    texture=[("6A", PADS_K[35], 64, 45)], stab="x.....x.....x...", acid=None), folder="03 FAST TECHNO"))

# ---- 04 HARD TECHNO: ten heavy tracks at 150-165, distorted kicks and the metro ----------------------
HP = lambda a, b, c, d, e, f, g: [("ENTRY", a, "kick tex"), ("PRESSURE", b, "kick hats perc rumble"), ("HARD", c, "hit kick hats clap perc rumble stab"),
                                 ("STOP", d, "tex stab rise"), ("HARDER", e, "hit kick hats clap perc rumble stab acid"),
                                 ("CRUSH", f, "kick perc rumble acid"), ("EXIT", g, "kick tex")]
HT = [
    ("01 DOORS CLOSING", "DOORS CLOSING", 155, "A", KICKS[1], CLAPS[5], HATS[8], PERC[9], STABS[13], "x.x.x.x.x.x.x.x.", "x..x..x...x..x..",
     [0, 0, 1, 0], [("6A", DOORS, 256, 70), ("6X", DOORS_V, 128, 75)], None, ["DISTORTION", "CRUSHER", "OVERDRIVE"]),
    ("02 RAIL GRIND", "RAIL GRIND", 158, "F", KICKS[24], CLAPS[16], HATS[11], METAL, STABS[16], "xxxxxxxxxxxxxxxx", "x.x..x.x..x.x..x.x..x.x.",
     [0, 0, 0, 1], [("6A", TRAINPASS[1], 320, 55)], "F1 F1 F2 F1 G#1 F1 C2 F1  F1 F1 D#2 F1 G#1 A#1 C2 F1", ["DISTORTION", "RESONATOR", "CRUSHER"]),
    ("03 PASSENGERS", "PASSENGERS", 152, "D", KICKS[7], CLAPS[9], HATS[16], RATCHET, STABS[31], "x.xxx.xxx.xxx.xx", "......x.......x.",
     [0, 5, 0, 6], [("6A", PASS, 256, 65)], None, ["OVERDRIVE", "SLICER", "DISTORTION"]),
    ("04 ZHELEZO", "ZHELEZO", 160, "C", KICKS[32], CLAPS[26], HATS[22], PERC[15], STABS[1], "x.x.x.x.x.x.x.xx", "x...x..x...x..x...x.",
     [0, 0, 6, 5], [("6A", CARRIAGE[1], 256, 50)], "C2 C2 C3 C2 D#2 C2 G2 C2  C2 C2 A#2 C2 D#2 F2 G2 C2", ["CRUSHER", "DISTORTION", "RING MOD"]),
    ("05 STUDENCHESKAYA", "STUDENCHESKAYA", 150, "E", KICKS[37], CLAPS[15], HATS[8], PERC[12], STABS[19], "xoxoxoxoxoxoxoxo", "x..x..x..x.x..x.",
     [0, 0, 3, 4], [("6A", STATION, 256, 65)], None, ["DISTORTION", "FLANGER", "OVERDRIVE"]),
    ("06 PANIC BUTTON", "PANIC BUTTON", 165, "G", KICKS[2], CLAPS[5], HATS[11], STUTTER, STABS[16], "xxxxxxxxxxxxxxxx", "x.x.x.x.....x.x.x.x.",
     [0, 1, 0, 1], [("6A", NOKIA2, 128, 55)], "G1 G1 G2 G1 G#1 G1 D2 G1  G1 G1 F2 G1 G#1 A#1 D2 G1", ["CRUSHER", "DISTORTION", "SLICER"]),
    ("07 DEPOT", "DEPOT", 154, "B", KICKS[24], CLAPS[1], HATS[22], PERC[10], STABS[34], "x.xxx.xxx.xxx.xx", "x.x...x.x...x...x.x.x...",
     [0, 0, 5, 6], [("6A", METRO7[1], 256, 50), ("6X", DEPART, 320, 45)], None, ["OVERDRIVE", "PHASER", "DISTORTION"]),
    ("08 NO EXIT", "NO EXIT", 162, "D#", KICKS[1], CLAPS[16], HATS[16], METAL, STABS[13], "x.x.x.x.x.x.x.x.", "x..x..x..x..x..x..x..x..x..x",
     [0, 0, 0, 0], [("6A", TUNNEL[1], 256, 55), ("6X", DOORS_V, 192, 70)], "D#1 D#1 D#2 D#1 F#1 D#1 A#1 D#1  D#1 D#1 C#2 D#1 F#1 G#1 A#1 D#1", ["DISTORTION", "CRUSHER", "RESONATOR"]),
    ("09 CONTROL ROOM", "CONTROL ROOM", 157, "A", KICKS[37], CLAPS[26], HATS[8], RATCHET, STABS[7], "xoxoxoxoxoxoxoxo", "......x.......x.....x.",
     [0, 6, 5, 6], [("6A", CARRIAGE[2], 256, 50)], "A1 A1 A2 A1 C2 A1 E2 A1  A1 A1 G2 A1 C2 D2 E2 A1", ["RING MOD", "DISTORTION", "COMPRESSOR"]),
    ("10 LAST TRAIN", "LAST TRAIN", 150, "E", KICKS[32], CLAPS[15], HATS[11], PERC[9], STABS[19], "x.xxx.xxx.xxx.xx", "x...x...x.x...x.",
     [0, 5, 3, 6], [("6A", METRO7[2], 256, 50), ("6X", DOORS, 320, 55)], None, ["OVERDRIVE", "TAPE ECHO", "DISTORTION"]),
]
for i, (file, name, bpm, root, kick, clap, hat, perc_s, stab_s, hatp, percp, bassp, tex, acid, fxs) in enumerate(HT):
    a, b, c = fxs
    fx = [["HP FILTER", 40, 30], [a, 40, 45], [a, 55, 55], ["TAPE ECHO", 50, 55], [b, 45, 55], [c, 50, 55], ["HP FILTER", 60, 35]]
    song = techno_song(file, name, bpm, root, {"kick": kick, "clap": clap, "hat": hat, "perc": perc_s, "stab": stab_s},
                       hatp, percp, bassp, HP(8, 16, 32, 8, 32, 16, 16 if bpm < 160 else 24), fx, texture=tex,
                       stab=["x.......x.......", "x.....x.....x...", "x..x....x..x....", "x...........x.x."][i % 4], acid=acid,
                       rumble=["..R...R...R...R.", ".RR..RR..RR..RR.", "..RR..RR..RR..RR", ".R.R.R.R.R.R.R.R"][i % 4])
    song["pads"]["1Y"] = kick
    SONGS.append(dict(song, folder="04 HARD TECHNO"))



# ---- 05 AMBIENT DNB: ten airy drum & bass tracks at 170-176, chopped two-step breaks, deep sub,
# long pads, soft piano and vocal chops, built on the 13 DNB sounds -------------------------------
DN = "13 DNB/"
DK = [DN + n + ".wav" for n in ("001 DNB KICK TIGHT", "002 DNB KICK ROUND", "003 DNB KICK SOFT", "004 DNB KICK PUNCH")]
DS = [DN + n + ".wav" for n in ("005 DNB SNARE CRACK", "006 DNB SNARE ROOM", "007 DNB SNARE TIGHT", "008 DNB SNARE SOFT")]
DG = [DN + n + ".wav" for n in ("009 DNB GHOST 1", "010 DNB GHOST 2", "011 DNB GHOST 3")]
D_RIM, D_HAT, D_TICK, D_HSOFT, D_HOPEN, D_RIDE, D_SHAKE = [DN + n + ".wav" for n in ("012 DNB RIM", "013 DNB HAT CLOSED", "014 DNB HAT TICK", "015 DNB HAT SOFT", "016 DNB HAT OPEN", "017 DNB RIDE", "018 DNB SHAKER")]
D_SUB, D_REESE = DN + "019 DNB SUB A1.wav", DN + "021 DNB REESE A1.wav"
D_PADS = [DN + n + ".wav" for n in ("023 DNB PAD WARM A3", "024 DNB PAD GLASS A3", "025 DNB PAD DARK A3", "026 DNB PAD CHOIR A3")]
D_PIANO, D_PIANO_SOFT = DN + "027 DNB PIANO A4.wav", DN + "028 DNB PIANO SOFT A4.wav"
D_VOX = [DN + n + ".wav" for n in ("029 DNB VOX AH A4", "030 DNB VOX OH A4", "031 DNB VOX EE A4", "032 DNB VOX OO A4")]
D_RAIN, D_WIND, D_CITY = DN + "033 DNB ATMOS RAIN.wav", DN + "034 DNB ATMOS WIND.wav", DN + "035 DNB ATMOS CITY.wav"
D_RISE, D_RISE_S, D_DOWN, D_IMPACT, D_STOP = [DN + n + ".wav" for n in ("036 DNB RISER LONG", "037 DNB RISER SHORT", "038 DNB DOWNLIFTER", "039 DNB IMPACT DEEP", "040 DNB TAPE STOP")]

# two-bar breaks (32 sixteenths): kick, snare, ghost snares
DNB_BREAKS = [
    ("x.........x.....x.....x...x.....", "....x.......x.......x.......x...", "..o....o.o....o...o....o...o.o.."),
    ("x.........x.....x.........x.....", "....x.......x.......x.......x..x", ".o....o..o..o.o..o....o....o...."),
    ("x.....x...x.....x.......x.x.....", "....x.......x.......x.......x...", "......o.o.....o..o.o.....o...o.o"),
    ("x.x.......x.....x.x.....x.......", "....x.......x.......x.......x.x.", "...o...o..o..o.....o.o...o...o.."),
]
HALFTIME = ("x...........x...x...............", "........x...............x.......", "...o......o.....o..o......o.....")


def dnb_song(file, name, bpm, root, scale, prog, kit, plan, fx, atmos, vox_i, pad_i, piano_shape, seed, reese=False):
    rnd = random.Random(seed)
    key = Key(root, scale)
    k, sn, gh = DNB_BREAKS[kit % 4]
    hk, hs, hg = HALFTIME
    pads = {"1Y": DK[kit % 4], "1X": DS[kit % 4], "1A": DG[kit % 3], "1B": [D_HAT, D_TICK, D_HSOFT, D_SHAKE][kit % 4],
            "2Y": D_RIDE, "2A": D_HOPEN, "2X": D_REESE if reese else D_SUB, "3Y": D_PADS[pad_i], "3X": D_PIANO_SOFT if kit % 2 else D_PIANO,
            "3A": D_VOX[vox_i], "4Y": atmos, "4X": D_RISE, "4A": D_IMPACT, "4B": D_DOWN, "5Y": D_RIM}
    hat = ["x.x.x.x.x.x.x.x.", "xxx.xxx.xxx.xxx.", "x.xxx.xxx.xxx.xx", "..x...x...x...x."][kit % 4]
    long_prog = [d for d in prog for _ in range(2)]          # a chord every two bars
    parts = {
        "break": {"len": 32, "lanes": [{"pad": "1Y", "hits": k, "vol": 50}, {"pad": "1X", "hits": sn, "vol": 46}, {"pad": "1A", "hits": gh, "vol": 28}]},
        "half": {"len": 32, "lanes": [{"pad": "1Y", "hits": hk, "vol": 48}, {"pad": "1X", "hits": hs, "vol": 44}, {"pad": "1A", "hits": hg, "vol": 26}]},
        "hats": {"len": 16, "lanes": [{"pad": "1B", "hits": hat, "vol": 34}]},
        "ride": {"len": 16, "lanes": [{"pad": "2Y", "hits": "x...x...x...x...", "vol": 26}, {"pad": "2A", "hits": "..........x.....", "vol": 22}]},
        "rim": {"len": 24 if kit % 2 else 20, "lanes": [{"pad": "5Y", "hits": ("x.....x..x....x........." if kit % 2 else "x....x....x..x......"), "vol": 34}]},
        "sub": {"lanes": [bass_lane("2X", key, prog, 1, ["R...........R...", "R.......R.....R.", "R.........R.....", "R...R.......R..."][kit % 4], 46)]},
        "pad": {"lanes": chord_lanes("3Y", key, long_prog, 3, 30, every=16)},
        "piano": {"lanes": [arp_lane("3X", key, prog, 4, piano_shape, 20, step=2)]},
        "vox": {"lanes": [melody_lane("3A", key, rnd, len(prog) * 2, 4, 0.12, 30, step=4)]},
        "atmos": once("4Y", 36, 64),
        "rise": {"len": 128, "lanes": [{"pad": "4X", "hits": "." * 80 + "x", "vol": 60}]},
        "hit": once("4A", 60),
        "down": once("4B", 55),
    }
    sections = []
    for i, (sname, bars, what) in enumerate(plan):
        sections.append(sec(sname, bars, [w for w in what.split() if w in parts], fx[i % len(fx)]))
    return {"file": file, "name": name, "bpm": bpm, "pads": pads, "parts": parts, "sections": sections}


DNB_PLAN = [("INTRO", 16, "atmos pad piano"), ("RISE", 16, "atmos pad piano hats rise"), ("DROP", 40, "hit break hats ride sub pad vox rim"),
            ("FLOAT", 24, "down atmos pad piano vox half"), ("DROP 2", 40, "hit break hats ride sub pad piano vox rim"), ("OUTRO", 16, "atmos pad piano")]
DNB_PLAN_B = [("INTRO", 8, "atmos pad"), ("PIANO", 16, "atmos pad piano"), ("HALF", 16, "half hats sub pad piano"), ("DROP", 40, "hit break hats ride sub pad vox"),
              ("FLOAT", 16, "down atmos pad vox"), ("DROP 2", 40, "hit break hats ride rim sub pad piano vox"), ("OUTRO", 16, "atmos pad piano")]
DFX = lambda a, b: [["REVERB", 55, 45], ["TAPE ECHO", 40, 45], [a, 40, 45], ["REVERB", 65, 55], [b, 45, 50], ["TAPE ECHO", 50, 55], ["REVERB", 70, 55]]
DNB = [
    ("01 BLUE HOUR", "BLUE HOUR", 172, "A", "minor", [0, 5, 2, 6], 0, D_RAIN, 0, 0, (0, 2, 4, 7, 4, 2, 4, None), DNB_PLAN, DFX("CHORUS", "PHASER"), False),
    ("02 WINDOW SEAT", "WINDOW SEAT", 174, "F", "minor", [0, 3, 5, 4], 1, D_CITY, 1, 1, (0, 4, 7, 4, 2, 4, 9, 4), DNB_PLAN_B, DFX("PHASER", "CHORUS"), False),
    ("03 PAPER PLANES", "PAPER PLANES", 170, "D", "dorian", [0, 3, 0, 4], 2, D_WIND, 2, 1, (0, 2, 4, 6, 4, 2, None, 2), DNB_PLAN, DFX("CHORUS", "WARM SAT"), False),
    ("04 AFTERGLOW", "AFTERGLOW", 172, "C", "minor", [0, 5, 6, 4], 3, D_RAIN, 3, 3, (0, 4, 2, 7, 4, 9, 7, 4), DNB_PLAN_B, DFX("FLANGER", "CHORUS"), True),
    ("05 STARLINK", "STARLINK", 174, "E", "minor", [0, 2, 5, 6], 0, D_WIND, 1, 2, (0, 7, 4, 9, 7, 4, 2, None), DNB_PLAN, DFX("RING MOD", "CHORUS"), True),
    ("06 SOFT FOCUS", "SOFT FOCUS", 170, "G", "dorian", [0, 4, 3, 0], 1, D_RAIN, 0, 1, (0, 2, 4, 2, 0, 2, 4, 6), DNB_PLAN_B, DFX("CHORUS", "WARM SAT"), False),
    ("07 COLD SUN", "COLD SUN", 174, "B", "minor", [0, 5, 3, 4], 2, D_CITY, 2, 2, (0, 4, 7, 11, 7, 4, None, 4), DNB_PLAN, DFX("PHASER", "CHORUS"), True),
    ("08 HOME BY MORNING", "HOME BY MORNING", 172, "F#", "minor", [0, 6, 5, 6], 3, D_WIND, 3, 0, (0, 2, 4, 7, None, 7, 4, 2), DNB_PLAN_B, DFX("CHORUS", "CHORUS"), False),
    ("09 LIGHTS OUT", "LIGHTS OUT", 176, "C#", "minor", [0, 5, 2, 4], 0, D_CITY, 0, 3, (0, 4, 2, 4, 7, 4, 2, 4), DNB_PLAN, DFX("FLANGER", "WARM SAT"), True),
    ("10 BALLOONS", "BALLOONS", 170, "D", "minor", [0, 5, 3, 6], 1, D_RAIN, 1, 1, (0, 2, 4, 9, 7, 4, 2, None), DNB_PLAN_B, DFX("CHORUS", "PHASER"), False),
]
for i, (file, name, bpm, root, scale, prog, kit, atmos, vox_i, pad_i, shape, plan, fx, reese) in enumerate(DNB):
    SONGS.append(dict(dnb_song(file, name, bpm, root, scale, prog, kit, plan, fx, atmos, vox_i, pad_i, shape, "dnb%d" % i, reese), folder="05 AMBIENT DNB"))



# ---- 06 HACKER: ten dark, glitchy, techy beats (2:30-5:00): trap, drill, UK garage, grime, glitch-hop,
# boom bap and dark synth, the kind of music that plays while someone breaks into a city's network ----
HK = "14 HACK/"
H_K808, H_KHARD, H_KSHORT, H_SN, H_SNG, H_CLAP, H_RIM, H_HAT, H_HATT, H_HATO = [HK + n + ".wav" for n in (
    "001 HACK KICK 808", "002 HACK KICK HARD", "003 HACK KICK SHORT", "004 HACK SNARE TRAP", "005 HACK SNARE GATED", "006 HACK CLAP",
    "007 HACK RIM", "008 HACK HAT", "009 HACK HAT TIGHT", "010 HACK HAT OPEN")]
H_808, H_SQB, H_WOB, H_ARP, H_PULSE, H_ORGAN, H_KEYS, H_PAD, H_BLEEP, H_VOX = [HK + n + ".wav" for n in (
    "011 HACK 808 A1", "012 HACK SQUARE BASS A1", "013 HACK WOB BASS A1", "014 HACK ARP LEAD A4", "015 HACK PULSE LEAD A4", "016 HACK ORGAN A3",
    "017 HACK DARK KEYS A4", "018 HACK PAD A3", "019 HACK BLEEP A5", "020 HACK VOX CHOP A4")]
H_GL = [HK + "%03d HACK GLITCH %d.wav" % (21 + k, k + 1) for k in range(3)]
H_MODEM, H_TYPE, H_DROP, H_RISE, H_DOWN = [HK + n + ".wav" for n in ("024 HACK MODEM", "025 HACK KEYBOARD", "026 HACK SUB DROP", "027 HACK RISER DIGITAL", "028 HACK POWER DOWN")]

STYLES = {   # 32-step drums: kick, snare, hats, open hat; bass rhythm per bar (R root, F fifth, O octave); lead step
    "trap": ("x.........x.....x.....x...x.....", "........x...............x.......", "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx.x", "..............x...............x.", "R.........R.....", 2),
    "drill": ("x.....x.........x.....x...x.....", "........x..............x........", "x..x..x.x..x..x.x..x..x.x..x.xx.", "......................x.........", "R.....R...O.....", 2),
    "ukg": ("x.........x.....x.......x.x.....", "....x.......x.......x.......x...", "..x.x.x...x.x.x...x.x.x...x.x.x.", "......x...............x.........", "R..R......R..F..", 4),
    "grime": ("x.......x.x.....x.........x.....", "........x...............x.......", "x...x...x...x...x...x...x...x.x.", "..........................x.....", "R..R...R..R.R...", 2),
    "glitch": ("x.....x...x.....x.x...x...x.....", "....x.......x.......x.......x..x", "x.x.x.xxx.x.x.x.x.x.x.xxx.x.x.xx", "..x.......x.......x.......x.....", "R.....R...R.....", 2),
    "boombap": ("x.......x.x.....x.....x...x.....", "....x.......x.......x.......x...", "x.x.x.x.x.x.x.x.x.x.x.x.x.x.x.x.", "..............................x.", "R.......R.R.....", 4),
    "dark": ("x...x...x...x...x...x...x...x...", "....x.......x.......x.......x...", "..x...x...x...x...x...x...x...x.", "..x...x...x...x...x...x...x...x.", "RRRRRRRRRRRRRRRR", 1),
}


def hack_beat(file, name, bpm, root, scale, prog, style, kit, plan, fx, seed, lead=H_ARP, shape=(0, 2, 4, 7, 4, 2, 4, 9), bass=H_808, chords=H_KEYS,
              lead_step=None, glitch=0):
    rnd = random.Random(seed)
    key = Key(root, scale)
    k, sn, hh, oh, brh, ls = STYLES[style]
    kick, snare, hat = kit
    pads = {"1Y": kick, "1X": snare, "1A": hat, "1B": H_HATO, "2X": bass, "3Y": lead, "3X": chords, "3A": H_VOX, "3B": H_BLEEP,
            "4Y": H_PAD, "4X": H_RISE, "4A": H_DROP, "4B": H_DOWN, "5Y": H_GL[glitch % 3], "5X": H_GL[(glitch + 1) % 3], "6Y": H_MODEM, "6X": H_TYPE, "5A": H_RIM}
    gl = "".join("x" if rnd.random() < 0.08 else "." for _ in range(64))
    gl2 = "".join("x" if rnd.random() < 0.05 else "." for _ in range(64))
    parts = {
        "drums": {"len": 32, "lanes": [{"pad": "1Y", "hits": k, "vol": 62}, {"pad": "1X", "hits": sn, "vol": 56}, {"pad": "5A", "hits": "......x........x.....x......x...", "vol": 22}]},
        "hats": {"len": 32, "lanes": [{"pad": "1A", "hits": hh, "vol": 30}, {"pad": "1B", "hits": oh, "vol": 26}]},
        "bass": {"lanes": [bass_lane("2X", key, prog, 1, brh, 56)]},
        "lead": {"lanes": [arp_lane("3Y", key, prog, 4, shape, 26, step=lead_step or ls)]},
        "keys": {"lanes": chord_lanes("3X", key, [d for d in prog for _ in range(2)], 4, 26, every=16)},
        "pad": {"lanes": chord_lanes("4Y", key, [d for d in prog for _ in range(2)], 3, 22, every=32)},
        "vox": {"lanes": [melody_lane("3A", key, rnd, len(prog) * 2, 4, 0.10, 28, step=2)]},
        "bleep": {"lanes": [melody_lane("3B", key, rnd, len(prog), 5, 0.2, 18, step=1)]},
        "glitch": {"len": 64, "lanes": [{"pad": "5Y", "hits": gl, "vol": 30}, {"pad": "5X", "hits": gl2, "vol": 26}]},
        "modem": once("6Y", 34, 128), "typing": once("6X", 34, 32),
        "rise": {"len": 128, "lanes": [{"pad": "4X", "hits": "." * 80 + "x", "vol": 48}]},
        "hit": once("4A", 55), "down": once("4B", 40),
    }
    sections = [sec(sn_, bars, [w for w in what.split() if w in parts], fx[i % len(fx)]) for i, (sn_, bars, what) in enumerate(plan)]
    return {"file": file, "name": name, "bpm": bpm, "pads": pads, "parts": parts, "sections": sections}


def hplan(a, b, c, d, e, f):
    return [("BOOT", a, "typing modem pad bleep"), ("ACCESS", b, "hats pad keys glitch typing"), ("HACK", c, "hit drums hats bass lead keys glitch"),
            ("TRACE", d, "down pad vox bleep glitch rise"), ("HACK 2", e, "hit drums hats bass lead keys vox glitch"), ("LOGOUT", f, "pad keys modem")]


HFX = lambda a, b: [["LO-FI", 25, 50], ["HP FILTER", 35, 30], [a, 30, 45], ["TAPE ECHO", 45, 50], [b, 35, 50], ["REVERB", 60, 50]]
HACK = [
    ("01 ROOT ACCESS", "ROOT ACCESS", 140, "C", "minor", [0, 5, 3, 4], "trap", (H_K808, H_CLAP, H_HAT), hplan(8, 8, 32, 8, 32, 8), HFX("WARM SAT", "CRUSHER"), {}),
    ("02 DEAD DROP", "DEAD DROP", 142, "F", "phrygian", [0, 1, 0, 6], "drill", (H_KSHORT, H_SN, H_HATT), hplan(8, 8, 32, 8, 32, 8), HFX("WARM SAT", "RING MOD"), {"lead": H_KEYS, "shape": (0, None, 2, None, 4, None, 1, None)}),
    ("03 CCTV", "CCTV", 132, "A", "minor", [0, 3, 6, 4], "ukg", (H_KSHORT, H_RIM, H_HATT), hplan(8, 8, 40, 8, 40, 8), HFX("CHORUS", "PHASER"), {"lead": H_ORGAN, "bass": H_SQB, "shape": (0, None, 2, None, 4, 2, None, None)}),
    ("04 BOTNET", "BOTNET", 140, "E", "minor", [0, 0, 5, 6], "grime", (H_KHARD, H_SNG, H_HAT), hplan(8, 8, 32, 8, 32, 8), HFX("DISTORTION", "CRUSHER"), {"bass": H_SQB, "lead": H_PULSE, "glitch": 1}),
    ("05 PACKET LOSS", "PACKET LOSS", 105, "D", "dorian", [0, 3, 4, 3], "glitch", (H_KHARD, H_SN, H_HAT), hplan(4, 8, 24, 8, 24, 4), HFX("CRUSHER", "SLICER"), {"bass": H_WOB, "glitch": 2}),
    ("06 BACKDOOR", "BACKDOOR", 92, "G", "minor", [0, 5, 2, 6], "boombap", (H_K808, H_SN, H_HAT), hplan(4, 8, 24, 8, 24, 4), HFX("VINYL", "WARM SAT"), {"lead": H_KEYS, "shape": (0, 2, 4, None, 7, None, 4, 2)}),
    ("07 ZERO DAY", "ZERO DAY", 100, "B", "minor", [0, 5, 3, 6], "dark", (H_KHARD, H_SNG, H_HAT), hplan(8, 8, 32, 8, 32, 8), HFX("PHASER", "FLANGER"), {"lead": H_PULSE, "lead_step": 1, "shape": (0, 2, 4, 7, 9, 7, 4, 2)}),
    ("08 FIREWALL", "FIREWALL", 150, "D#", "minor", [0, 1, 5, 6], "trap", (H_KHARD, H_SNG, H_HATT), hplan(8, 8, 40, 8, 40, 8), HFX("DISTORTION", "CRUSHER"), {"lead": H_PULSE, "glitch": 2}),
    ("09 SPOOF", "SPOOF", 130, "C#", "minor", [0, 5, 6, 4], "ukg", (H_K808, H_CLAP, H_HAT), hplan(8, 8, 40, 8, 40, 8), HFX("AUTO WAH", "PHASER"), {"lead": H_ORGAN, "bass": H_WOB}),
    ("10 GHOST USER", "GHOST USER", 86, "A", "dorian", [0, 3, 0, 4], "boombap", (H_KSHORT, H_RIM, H_HATT), hplan(4, 8, 28, 8, 28, 4), HFX("TAPE ECHO", "CHORUS"), {"lead": H_KEYS, "shape": (0, None, 4, None, 2, None, 6, None)}),
]
for i, (file, name, bpm, root, scale, prog, style, kit, plan, fx, extra) in enumerate(HACK):
    SONGS.append(dict(hack_beat(file, name, bpm, root, scale, prog, style, kit, plan, fx, "hack%d" % i, **extra), folder="06 HACKER"))


def main():
    import shutil
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    for s in SONGS:
        crackle_pads = {p for p, path in s["pads"].items() if path == CRACKLE}
        for part in s["parts"].values():
            for lane in part["lanes"]:
                if lane["pad"] in crackle_pads:
                    lane["vol"] = int(lane.get("vol", 100) * 0.6)          # 1.20: less hiss
        for sc in s["sections"]:
            if sc.get("fx") and sc["fx"][0] == "VINYL":
                sc["fx"] = [sc["fx"][0], sc["fx"][1], min(sc["fx"][2], 35)]
        s = dict(s)
        fname = s.pop("file")
        folder = os.path.join(OUT, s.pop("folder"))
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, fname + ".json"), "w") as f:
            json.dump(s, f, indent=1, ensure_ascii=False)
        print("wrote", fname)


if __name__ == "__main__":
    main()
