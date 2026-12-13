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


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".json"):
            os.remove(os.path.join(OUT, f))
    for s in SONGS:
        s = dict(s)
        fname = s.pop("file")
        with open(os.path.join(OUT, fname + ".json"), "w") as f:
            json.dump(s, f, indent=1, ensure_ascii=False)
        print("wrote", fname)


if __name__ == "__main__":
    main()
