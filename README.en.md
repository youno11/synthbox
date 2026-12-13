# Synthbox

A sampler for ArkOS handhelds (R36S and its clones, RK3326). 24 pads in 6 banks, recording what you play straight to the SD card, its own icon in the main menu, and about 12 ms audio latency.

[Русская версия](README.md)

![Synthbox: boot poster, pads and the song page](docs/images/hero.gif)

![What the 24 effects do to a sound wave](docs/images/effects.png)

## Features

- **24 pads, 6 banks.** Y, X, A, B play the four pads of the selected bank; the D-pad moves a cursor over the grid.
- **Nine pages:** PADS (grid), WAVE (waveform, trimming), LIST (all samples and status), REC (recorder and metronome), KEYS (piano), FX (effects), SEQ (sequencer), LIB (library), SONG (whole tracks the console plays and shows pad by pad; see docs/songs.md).
- **Get it in one command:** `git clone https://github.com/youno11/synthbox.git ~/Projects/synthbox`
- **500-sound library (LIB page):** 10 folders of 50: kicks, snares, claps, hats, perc, 808, bass, synth, keys, FX. All synthesized from code, no third-party samples. Scroll with the D-pad, each sound plays as you land on it, right puts it on a pad. A map of all 24 pads shows what is where.
- **Step sequencer (SEQ page)** in the style of classic drum machines: 4 tracks, any pattern length from 1 to 64 steps, at the metronome tempo. It runs inside the audio engine, so timing is exact and it keeps playing while you switch pages.
- **Master effects (FX page):** Lo-Fi, Vinyl, Cassette, Filter, tempo Delay, Reverb. One effect on the whole sound with two knobs; recordings capture the sound with the effect, as you hear it. 24 effects in all: also HP filter, isolator, EQ, resonator, chorus, flanger, phaser, auto-wah, tremolo, slicer, ring mod, crusher, overdrive, distortion, warm saturation, compressor, tape echo and pitch shift.
- **Piano (KEYS page).** Any pad plays the notes of a scale; the keyboard shows the sounding notes and the engine detects the sample's own note.
- **Metronome** with tap tempo; you hear it, the recording doesn't.
- **Trim samples on the console.** On the WAVE page the D-pad moves the start and end; the WAV files are not changed.
- **Recording to the card.** SELECT starts and stops a take; each take is saved as a WAV file in `synthbox/recordings`.
- **Low latency.** The mixer is written in C and runs in SDL's audio thread, apart from Python and the screen. If it cannot load, the sampler falls back to a Python mixer.
- **Own icon in the ArkOS menu**, and optionally boot straight into the sampler.
- **24 original samples included** (phonk, glitch, acid, ambient, FX), synthesized by a script in this repo and free to use in your music.
- **Nothing to install** on the console: it only needs Python 3 and SDL2, which ArkOS already has. No Wi-Fi needed.

## Quick start

1. Get `synthbox-pack.zip` from the releases, or build it with `scripts/package.sh`.
2. Put the console's card in your computer. Copy the `synthbox` folder to the root of the `EASYROMS` partition and the files from `tools` into its `tools` folder.
3. On a Mac, run `dot_clean -m /Volumes/EASYROMS`.
4. Put the card back, open **Tools** in the menu and run **Synthbox Setup**. Press the buttons the screen asks for.
5. Reboot.

## Controls

| Button | Action |
|---|---|
| Y, X, A, B | play the pads of the selected bank |
| D-pad left / right | bank |
| D-pad up / down | row (which pad the WAVE page shows) |
| D-pad on the WAVE page | trim: left/right start, up/down end |
| L1 / R1 | previous / next page |
| L2 / R2 | volume down / up |
| SELECT | record: start / stop |
| D-pad and Y B A X on KEYS | scale notes, L2/R2 octave |
| D-pad on REC | metronome: up on/off, left/right tempo, down tap |
| FX page | up/down effect, left/right knob 1, L2/R2 knob 2 |
| SEQ page | left/right step, Y X A B set a step, up start/stop, down pattern length (left/right 1 to 64), L2 step view (16 at a time), R2 kit |
| LIB page | up/down scroll, right opens a folder or loads the sound to the target pad, left back, Y X A B pick the pad, L2/R2 pick the bank |
| START | quit to the menu |

The detailed guides in `docs/` are in Russian. The code comments and the in-app text are in English.

## Development

```
bash engine/build.sh                          # build the C engine (needs: pip install ziglang)
python3 -m unittest discover -s tests -v      # 56 tests, desktop Linux with libSDL2
bash scripts/package.sh                       # dist/synthbox-pack.zip
```

## License

MIT, see [LICENSE](LICENSE). The theme font (DejaVu Sans Mono) has its own free license, see [NOTICE](NOTICE).
