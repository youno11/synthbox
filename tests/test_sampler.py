"""Synthbox test suite. Runs on a desktop Linux PC with Python 3 and libSDL2.

    python3 -m unittest discover -s tests -v

Uses SDL's dummy video driver and the disk audio driver, so the audio the engine produces is
written to a file and compared with the source samples.
"""
import array
import glob
import json
import struct
import os
import subprocess
import sys
import tempfile
import time
import unittest
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as h  # noqa: E402

sb = h.sb


def read_text(path):
    with open(path) as f:
        return f.read()


def read_raw(path):
    a = array.array("h")
    with open(path, "rb") as f:
        a.frombytes(f.read())
    return a


class EngineCore(unittest.TestCase):
    """the C engine on its own, driven directly without SDL"""
    @classmethod
    def setUpClass(cls):
        import ctypes, math
        cls.ct, cls.math = ctypes, math
        lib = sb.load_engine()
        if lib is None:
            raise unittest.SkipTest("C engine not built for this machine")
        cls.lib = lib

    def test_clean_stage_limits_softly_and_keeps_the_sound(self):
        ct = self.ct
        n = 22050
        loud = (ct.c_int16 * n)(*[int(32000 * self.math.sin(2 * self.math.pi * 110 * k / sb.RATE)) for k in range(n)])
        for s_ in range(4):
            self.lib.sb_load(s_, loud, n)
        self.lib.sb_clean(1)
        try:
            self.lib.sb_stop_all()
            for s_ in range(4):
                self.lib.sb_trigger(s_)                      # four full-scale voices: far over the top
            buf = (ct.c_uint8 * (2 * 8192))()
            self.lib.sb_callback(None, buf, len(buf))
            out = ct.cast(buf, ct.POINTER(ct.c_int16))
            vals = [out[k] for k in range(2000, 8192)]
            self.assertLess(max(abs(v) for v in vals), 32767, "hard clipping")
            self.assertGreater(max(abs(v) for v in vals), 20000, "too quiet")
            flat = sum(1 for k in range(1, len(vals)) if abs(vals[k]) > 32000 and vals[k] == vals[k - 1])
            self.assertLess(flat, 10, "flat-topped waveform")
        finally:
            self.lib.sb_stop_all()
            self.lib.sb_clean(0)

    def tone(self, f, sec=1.0):
        n = int(sb.RATE * sec)
        return (self.ct.c_int16 * n)(*[int(9000 * self.math.sin(2 * self.math.pi * f * k / sb.RATE)) for k in range(n)])

    def render(self, n):
        out = (self.ct.c_uint8 * (n * 2))()
        self.lib.sb_callback(None, out, n * 2)
        return array.array("h", bytes(out))

    def freq(self, a):
        z = [k for k in range(1, len(a)) if a[k - 1] < 0 <= a[k]]
        return sb.RATE * (len(z) - 1) / (z[-1] - z[0])

    def test_detects_the_note_of_a_tone(self):
        for f in (65.41, 220.0, 440.0):
            buf = self.tone(f)
            self.lib.sb_load(0, buf, len(buf))
            period = self.lib.sb_detect_period(0) / 100.0
            self.assertAlmostEqual(sb.RATE / period, f, delta=f * 0.003)

    def test_noise_has_no_note(self):
        import random
        rnd = random.Random(1)
        buf = (self.ct.c_int16 * sb.RATE)(*[rnd.randint(-10000, 10000) for _ in range(sb.RATE)])
        self.lib.sb_load(0, buf, len(buf))
        self.assertEqual(self.lib.sb_detect_period(0), 0)

    def test_pitched_playback_hits_the_right_frequency(self):
        buf = self.tone(220.0)
        self.lib.sb_load(2, buf, len(buf))
        self.lib.sb_set_volume(256)
        for semis in (0, 7, 12, -12):
            self.lib.sb_stop_all()
            self.lib.sb_trigger_rate(2, int(65536 * 2 ** (semis / 12.0)))
            got = self.freq(self.render(4096)[200:])
            self.assertAlmostEqual(got, 220.0 * 2 ** (semis / 12.0), delta=0.5)
        self.lib.sb_stop_all()

    def test_metronome_is_heard_on_time_but_not_recorded(self):
        self.lib.sb_stop_all()
        rec = (self.ct.c_int16 * sb.RATE)()
        self.lib.sb_rec_start(rec, sb.RATE)
        self.lib.sb_metro(1, 120)
        out = self.render(sb.RATE)
        self.lib.sb_metro(0, 120)
        self.lib.sb_rec_stop()
        starts = [k for k in range(1, len(out)) if abs(out[k]) > 2000 and all(abs(x) < 2000 for x in out[max(0, k - 300):k])]
        self.assertEqual(starts, [1, sb.RATE // 2 + 1])
        self.assertEqual(max(abs(x) for x in rec), 0, "the click must not be recorded")


    # master effects (engine v4)
    def tearDown(self):
        if hasattr(self, "lib"):
            self.lib.sb_fx(0, 0, 0, 120)
            self.lib.sb_seq(0, 120)
            self.lib.sb_seq_len(16)
            self.lib.sb_stop_all()

    def rms(self, a):
        return self.math.sqrt(sum(x * x for x in a) / max(1, len(a)))

    def test_effects_stay_finite_and_recover_from_wild_knobs(self):
        import random
        rnd = random.Random(7)
        noise = (self.ct.c_int16 * sb.RATE)(*[rnd.randint(-32000, 32000) for _ in range(sb.RATE)])
        self.lib.sb_load(0, noise, len(noise))
        for fx in range(1, len(sb.FX_LIST)):
            for blk in range(200):
                if blk % 10 == 0:
                    self.lib.sb_trigger(0)
                self.lib.sb_fx(fx, rnd.randint(0, 100), rnd.randint(0, 100), rnd.randint(30, 300))
                self.render(256)
            self.lib.sb_stop_all()
            self.lib.sb_fx(fx, 60, 60, 120)
            self.lib.sb_trigger(0)
            self.assertGreater(self.rms(self.render(4000)), 2000, "%s went silent" % sb.FX_LIST[fx][0])

    def test_every_effect_changes_the_sound_and_stays_in_range(self):
        buf = self.tone(220.0)
        self.lib.sb_load(0, buf, len(buf))
        self.lib.sb_stop_all()
        self.lib.sb_fx(0, 0, 0, 120)
        self.render(64)
        self.lib.sb_trigger(0)
        dry = self.render(14000)
        self.assertEqual(len(sb.FX_LIST), 25)
        for fx in range(1, len(sb.FX_LIST)):
            name = sb.FX_LIST[fx][0]
            c1, c2 = sb.FX_DEFAULTS.get(name, [70, 60])
            if name in ("ISOLATOR", "EQUALIZER"):
                c1, c2 = 10, 90                                      # flat at 50, so move them off it
            self.lib.sb_stop_all()
            self.lib.sb_fx(0, 0, 0, 120)
            self.render(64)
            self.lib.sb_fx(fx, c1, c2, 120)
            self.render(64)
            self.lib.sb_trigger(0)
            wet = self.render(14000)
            self.assertNotEqual(list(wet), list(dry), "%s did nothing" % name)
            self.assertLess(self.rms(wet), 3 * self.rms(dry), "%s is far louder than dry" % name)

    def test_pitch_effect_moves_by_octaves(self):
        buf = self.tone(220.0)
        self.lib.sb_load(0, buf, len(buf))
        pitch = [n for n, _, _ in sb.FX_LIST].index("PITCH")
        for c1, want in ((100, 440.0), (0, 110.0)):
            self.lib.sb_stop_all()
            self.lib.sb_fx(pitch, c1, 100, 120)
            self.render(64)
            self.lib.sb_trigger(0)
            out = self.render(12000)[4000:]
            hz = sum(1 for k in range(1, len(out)) if out[k - 1] < 0 <= out[k]) * sb.RATE / len(out)
            self.assertAlmostEqual(hz / want, 1.0, delta=0.08)

    def test_delay_echo_lands_on_the_beat_division(self):
        click = (self.ct.c_int16 * 50)(*([20000] * 50))
        self.lib.sb_load(0, click, 50)
        for c2, beats in ((0, 0.25), (40, 0.5), (100, 1.0)):     # 1/16, 1/8, 1/4 at 120 bpm
            self.lib.sb_stop_all()
            self.lib.sb_fx(0, 0, 0, 120)
            self.render(64)
            self.lib.sb_fx(5, 50, c2, 120)
            self.render(64)
            self.lib.sb_trigger(0)
            out = self.render(sb.RATE)
            echo = [k for k in range(100, len(out)) if abs(out[k]) > 3000]
            self.assertEqual(echo[0], int(sb.RATE * 0.5 * beats))

    def test_filter_closed_cuts_highs_and_open_is_dry(self):
        hi = self.tone(6000.0)
        self.lib.sb_load(0, hi, len(hi))
        levels = []
        for c1 in (10, 100):
            self.lib.sb_stop_all()
            self.lib.sb_fx(4, c1, 0, 120)
            self.render(64)
            self.lib.sb_trigger(0)
            levels.append(self.rms(self.render(sb.RATE // 2)[2000:]))
        self.assertLess(levels[0], 100)
        self.assertGreater(levels[1], 6000)

    def test_off_after_an_effect_is_dry_again_and_effect_is_recorded(self):
        buf = self.tone(440.0, 0.5)
        self.lib.sb_load(0, buf, len(buf))
        self.lib.sb_set_volume(256)
        self.lib.sb_stop_all()
        self.lib.sb_fx(0, 0, 0, 120)
        self.render(64)
        self.lib.sb_trigger(0)
        dry = self.render(4000)
        self.lib.sb_stop_all()
        self.lib.sb_fx(1, 100, 0, 120)                           # heavy lo-fi
        self.render(64)
        rec = (self.ct.c_int16 * 4000)()
        self.lib.sb_rec_start(rec, 4000)
        self.lib.sb_trigger(0)
        wet = self.render(4000)
        self.lib.sb_rec_stop()
        self.assertNotEqual(list(wet), list(dry))
        self.assertEqual(list(rec), list(wet), "the take must sound like what was heard")
        self.lib.sb_stop_all()
        self.lib.sb_fx(0, 100, 0, 120)
        self.render(64)
        self.lib.sb_trigger(0)
        self.assertEqual(list(self.render(4000)), list(dry))


    def test_sequencer_triggers_on_exact_sixteenths(self):
        click = (self.ct.c_int16 * 40)(*([12000] * 40))
        self.lib.sb_load(0, click, 40)
        self.lib.sb_seq_track(0, 0, 0b0001000100010001)        # every beat
        for t in (1, 2, 3):
            self.lib.sb_seq_track(t, 0, 0)
        self.lib.sb_stop_all()
        self.lib.sb_seq(1, 120)
        out = self.render(sb.RATE * 2)
        self.lib.sb_seq(0, 120)
        starts = [k for k in range(len(out)) if out[k] > 5000 and (k == 0 or out[k - 1] < 5000)]
        self.assertEqual(starts, [0, 11025, 22050, 33075])       # a quarter note at 120 bpm
        self.assertEqual(self.lib.sb_seq_step(), -1)

    def test_sequencer_36_steps_loops_after_the_last(self):
        click = (self.ct.c_int16 * 40)(*([12000] * 40))
        self.lib.sb_load(0, click, 40)
        self.lib.sb_seq_track(0, 0, (1 << 35) | 1)         # first and 36th step
        for t in (1, 2, 3):
            self.lib.sb_seq_track(t, 0, 0)
        self.lib.sb_stop_all()
        self.lib.sb_seq_len(36)
        self.lib.sb_seq(1, 120)
        out = self.render(int(sb.RATE * 36 * 0.125) + 100)
        self.lib.sb_seq(0, 120)
        self.lib.sb_seq_len(16)
        starts = [k for k in range(len(out)) if out[k] > 5000 and (k == 0 or out[k - 1] < 5000)]
        step = sb.RATE * 0.125                              # a 1/16 at 120 bpm
        ceil = self.math.ceil                               # a step starts on the first sample at or after its time
        self.assertEqual(starts, [0, ceil(35 * step), ceil(36 * step)])

    def test_sequencer_steps_are_recorded(self):
        click = (self.ct.c_int16 * 40)(*([12000] * 40))
        self.lib.sb_load(0, click, 40)
        self.lib.sb_seq_track(0, 0, 1)
        for t in (1, 2, 3):
            self.lib.sb_seq_track(t, 0, 0)
        self.lib.sb_stop_all()
        rec = (self.ct.c_int16 * 2000)()
        self.lib.sb_rec_start(rec, 2000)
        self.lib.sb_seq(1, 120)
        self.render(2000)
        self.lib.sb_seq(0, 120)
        self.lib.sb_rec_stop()
        self.assertEqual(max(rec), 12000)


class SelfTest(unittest.TestCase):
    def test_selftest_finds_sdl2(self):
        out = subprocess.run([sys.executable, os.path.join(h.APP, "synthbox_sampler.py"), "--selftest"],
                             capture_output=True, text=True, env=dict(os.environ))
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("SDL2 ok", out.stdout)

    def test_all_samples_load(self):
        sounds, names = sb.load_sounds()
        self.assertEqual(len(sounds), 24)
        self.assertTrue(all(s is not None for s in sounds))
        self.assertEqual(names[0], "PHONK KICK")


class Engine(unittest.TestCase):
    def test_c_engine_output_is_bit_exact_and_fast(self):
        card = h.fresh_card(engine="c")
        app = sb.App(h.sdl(), False)
        self.assertIsNotNone(app.engine, "C engine did not load")
        app.volume = 1.0
        app.apply_volume()
        app.trigger(0)
        time.sleep(0.8)
        app.close()
        raw = read_raw(os.path.join(card, "audio_out.raw"))
        src = array.array("h")
        src.frombytes(app.sounds[0])
        first = next(k for k, v in enumerate(raw) if v != 0)
        best = min((max(abs(raw[st + k] - src[k]) for k in range(min(len(src), len(raw) - st))), st)
                   for st in range(max(0, first - 4), first + 5))
        self.assertEqual(best[0], 0, "engine output differs from the sample")
        self.assertLess(best[1] / sb.RATE, 0.05, "sound started later than 50 ms")

    def test_python_fallback_plays(self):
        card = h.fresh_card(engine="python")
        app = sb.App(h.sdl(), False)
        self.assertIsNone(app.engine)
        app.trigger(0)
        for _ in range(60):
            app.pump_audio()
            time.sleep(0.01)
        app.close()
        raw = read_raw(os.path.join(card, "audio_out.raw"))
        self.assertTrue(any(raw), "python mixer produced silence")


class Recording(unittest.TestCase):
    def record(self, engine):
        card = h.fresh_card(engine=engine)
        app = sb.App(h.sdl(), False)
        script = {
            3: lambda a: h.button(10),           # SELECT: start
            10: lambda a: h.button(3),
            60: lambda a: h.button(0),
            180: lambda a: h.button(10),         # SELECT: stop
            200: lambda a: a.saver and a.saver.join(10),
            205: lambda a: h.button(9),          # START: quit
        }
        h.run_script(app, script, 400)
        rec = os.path.join(card, "recordings")
        files = sorted(os.listdir(rec))
        self.assertEqual(files, ["rec_0001.wav"])
        with wave.open(os.path.join(rec, files[0])) as w:
            secs = w.getnframes() / w.getframerate()
            data = array.array("h")
            data.frombytes(w.readframes(w.getnframes()))
        self.assertGreater(secs, 1.0)
        self.assertTrue(any(data), "recording is silent")
        self.assertFalse(app.running)

    def test_record_with_c_engine(self):
        self.record("c")

    def test_record_with_python_mixer(self):
        self.record("python")


class Controls(unittest.TestCase):
    def test_pages_volume_cursor_and_start(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        seen = {}
        script = {
            2: lambda a: (h.hat(sb.HAT_RIGHT), h.hat(sb.HAT_DOWN)),
            4: lambda a: seen.update(cursor=(a.bank, a.row)),
            5: lambda a: (h.button(5), h.button(5), h.button(5)),       # R1 x3 -> REC page (index 3)
            7: lambda a: seen.update(page=a.page),
            8: lambda a: (h.button(8), h.button(6), h.button(6)),       # R2 up, L2 down twice
            10: lambda a: seen.update(volume=a.volume),
            11: lambda a: (h.button(0, True), h.button(1, True), h.button(2, True)),
            260: lambda a: seen.update(alive=a.running),
            261: lambda a: h.button(9),
        }
        h.run_script(app, script, 300)
        self.assertEqual(seen["cursor"], (1, 1))
        self.assertEqual(seen["page"], 3)
        self.assertAlmostEqual(seen["volume"], 0.7)
        self.assertTrue(seen["alive"], "holding three buttons must not quit")
        self.assertFalse(app.running, "START must quit")

    def test_axis_dpad_moves_banks(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        for v in (32767, 0, 32767, 0, -32767, 0):
            h.axis(0, v)
            app.poll()
        h.axis(1, 32767); app.poll(); h.axis(1, 20000); app.poll(); h.axis(1, 0); app.poll()
        self.assertEqual((app.bank, app.row), (1, 1))
        app.close()

    def test_drawing_error_does_not_quit(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        calls = {"n": 0}
        real = app.draw_pads

        def flaky():
            calls["n"] += 1
            if calls["n"] == 2:
                raise ValueError("simulated bug")
            real()
        app.draw_pads = flaky
        h.run_script(app, {3: lambda a: h.button(3), 20: lambda a: h.button(3), 40: lambda a: h.button(9)}, 100)
        self.assertGreaterEqual(calls["n"], 3, "loop stopped after the error")
        self.assertFalse(app.running)

    def test_every_page_renders(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        for page in range(len(sb.PAGES)):
            app.page = page
            app.draw()
            w, hh, px = h.frame_rgb(app)
            self.assertGreater(len(set(px[::997])), 3, "page %s looks blank" % sb.PAGES[page])
        app.close()


    def test_every_page_is_shown_and_then_rests(self):
        """the main loop must present each page and stop redrawing when nothing changes"""
        h.fresh_card()
        for page in range(len(sb.PAGES)):
            app = sb.App(h.sdl(), False)
            seen = {}

            def go(a, p=page):
                a.page = p
                a.dirty = True

            def look(a):
                seen["dirty"] = a.dirty
                seen["px"] = h.frame_rgb(a)[2]
            h.run_script(app, {1: go, 30: look}, 31, delay_ms=5)    # run() closes the app at the end
            self.assertFalse(seen["dirty"], "page %s keeps redrawing" % sb.PAGES[page])
            self.assertGreater(len(set(seen["px"][::997])), 3, "page %s was never shown" % sb.PAGES[page])


class Learning(unittest.TestCase):
    def test_first_start_learns_all_buttons(self):
        h.fresh_card(buttons=None)
        app = sb.App(h.sdl(), False)
        self.assertTrue(app.learn)
        self.assertEqual(len(app.steps), len(sb.LEARN_STEPS))
        app.close()

    def test_overlap_triggers_relearn_and_duplicates_are_refused(self):
        bad = dict(h.FULL_BUTTONS, r2=9)  # R2 and START on the same button
        h.fresh_card(buttons=bad)
        app = sb.App(h.sdl(), False)
        self.assertIn("OVERLAP", app.relearn_reason)
        app.on_button(3)
        app.on_button(3)
        self.assertEqual(app.step, 1)
        self.assertIn("ALREADY", app.last_raw)
        app.close()

    def test_missing_button_is_asked_alone(self):
        old = {k: v for k, v in h.FULL_BUTTONS.items() if k != "select"}
        card = h.fresh_card(buttons=old)
        app = sb.App(h.sdl(), False)
        self.assertEqual([l for l, _ in app.steps], ["SELECT"])
        app.on_button(10)
        self.assertFalse(app.learn, "should continue into the sampler")
        with open(os.path.join(card, "buttons.json")) as f:
            self.assertEqual(json.load(f)["select"], 10)
        app.close()

    def test_dpad_can_be_learned_as_axis(self):
        partial = {k: v for k, v in h.FULL_BUTTONS.items() if k not in ("left", "right", "up", "down")}
        card = h.fresh_card(buttons=partial)
        app = sb.App(h.sdl(), False)
        for a, v in ((6, -32767), (6, 32767), (7, -32767), (7, 32767)):
            h.axis(a, v); app.poll(); h.axis(a, 0); app.poll()
        with open(os.path.join(card, "buttons.json")) as f:
            saved = json.load(f)
        self.assertEqual((saved["left"], saved["right"], saved["up"], saved["down"]), ("a6-", "a6+", "a7-", "a7+"))
        app.close()


class Trimming(unittest.TestCase):
    def test_dpad_on_wave_page_trims_and_survives_restart(self):
        card = h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = 1
        app.selected = 6                      # 07 808 SLIDE, 1.4 s
        full = len(app.sounds[6]) // 2
        cursor = (app.bank, app.row)
        for _ in range(10):
            app.move(1, 0)                    # start +50 ms
        for _ in range(4):
            app.move(0, 1)                    # down: end -20 ms
        self.assertEqual((app.bank, app.row), cursor, "D-pad must not move the cursor on WAVE")
        a, b = app.trim_of(6)
        self.assertEqual(a, 10 * (sb.RATE // 200))
        self.assertEqual(b, full - 4 * (sb.RATE // 200))
        self.assertEqual(len(app.play[6]) // 2, b - a)
        app.close()                           # saves trims.json
        with open(os.path.join(card, "trims.json")) as f:
            self.assertEqual(json.load(f), {"07_808_slide.wav": [a, b]})
        app2 = sb.App(h.sdl(), False)
        self.assertEqual(app2.trim_of(6), (a, b))
        app2.close()

    def test_engine_plays_exactly_the_kept_part(self):
        card = h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = 1
        app.selected = 0
        app.volume = 1.0
        app.apply_volume()
        for _ in range(20):
            app.move(1, 0)                    # cut the first 100 ms of the kick
        a, b = app.trim_of(0)
        app.trigger(0)
        time.sleep(0.6)
        app.close()
        raw = read_raw(os.path.join(card, "audio_out.raw"))
        src = array.array("h")
        src.frombytes(app.sounds[0][a * 2:b * 2])
        first = next(k for k, v in enumerate(raw) if v != 0)
        body = range(sb.FADE, min(len(src), len(raw) - first) - sb.FADE)
        best = min(max(abs(raw[st + k] - src[k]) for k in body) for st in range(max(0, first - 4), first + 5))
        self.assertEqual(best, 0, "played audio is not the trimmed part")

    def test_holding_dpad_repeats_and_speeds_up(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = 1
        app.selected = 16                     # 17 WARM PAD, long
        script = {3: lambda a: h.push(sb.SDL_JOYHATMOTION, b13=sb.HAT_RIGHT), 150: lambda a: h.push(sb.SDL_JOYHATMOTION, b13=0)}
        h.run_script(app, script, 170)
        a, _ = app.trim_of(16)
        steps_slow = a // (sb.RATE // 200)
        self.assertGreater(steps_slow, 20, "holding the D-pad should keep moving the marker")
        app.close()

    def test_list_marks_trimmed_samples(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = 1
        app.selected = 2
        app.move(1, 0)
        app.page = 2
        app.draw()
        app.close()
        self.assertIn(2, app.trims)


class Keys(unittest.TestCase):
    def test_buttons_play_the_c_major_scale_from_the_detected_root(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.KEYS_PAGE
        app.selected = 7                                  # 08 808 PUNCH, detected as F2
        root = app.root_of(7)
        self.assertEqual(app.note_name(root), "F2")
        calls = []
        real = app.engine.sb_trigger_rate
        app.engine.sb_trigger_rate = lambda slot, step: (calls.append((slot, step)), real(slot, step))
        cursor = (app.bank, app.row)
        for dx, dy in ((-1, 0), (0, 1), (1, 0), (0, -1)):
            app.move(dx, dy)
        for pad in (0, 3, 2, 1):                           # Y B A X
            app.trigger(pad)
        self.assertEqual((app.bank, app.row), cursor, "D-pad must not move the cursor on KEYS")
        notes = [root + 12 * self.log2(step / 65536.0) for _, step in calls]
        self.assertEqual([round(n) for n in notes], [60, 62, 64, 65, 67, 69, 71, 72])
        app.on_button(8)                                   # R2: octave up
        app.move(-1, 0)
        self.assertEqual(app.last_note, 72)
        self.assertAlmostEqual(app.volume, 0.8, msg="R2 on KEYS changes the octave, not the volume")
        app.page = sb.KEYS_PAGE
        app.draw()
        app.close()

    @staticmethod
    def log2(x):
        import math
        return math.log2(x)

    def test_drums_play_as_if_their_root_were_c4(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.KEYS_PAGE
        app.selected = 0                                   # kick: no pitch
        self.assertIsNone(app.root_of(0))
        steps = []
        app.engine.sb_trigger_rate = lambda slot, step: steps.append(step)
        app.move(-1, 0)                                    # C4
        app.trigger(1)                                     # X: C5
        self.assertEqual(steps, [65536, 131072])
        app.close()

    def test_python_mixer_plays_notes_too(self):
        h.fresh_card(engine="python")
        app = sb.App(h.sdl(), False)
        app.page = sb.KEYS_PAGE
        app.selected = 7
        app.trigger(1)                                     # X: top C, faster than the source
        self.assertEqual(len(app.voices), 1)
        self.assertLess(len(app.voices[0][0]), len(app.play[7]))
        app.close()


class Metronome(unittest.TestCase):
    def test_rec_page_controls_and_saved_tempo(self):
        card = h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.REC_PAGE
        app.move(0, -1)                                    # up: on
        self.assertTrue(app.metro_on)
        for _ in range(5):
            app.move(1, 0)                                 # right: +1 bpm
        app.move(-1, 0)
        self.assertEqual(app.bpm, 124)
        app.move(0, -1)                                    # up: off
        self.assertFalse(app.metro_on)
        app.close()
        with open(os.path.join(card, "state.json")) as f:
            self.assertEqual(json.load(f)["bpm"], 124)
        app2 = sb.App(h.sdl(), False)
        self.assertEqual(app2.bpm, 124)
        app2.close()

    def test_tap_tempo(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.REC_PAGE
        t = {"now": 10000}
        app.sdl = type("FakeTicks", (), {})()
        real = h.sdl()
        for name in ("SDL_LockAudioDevice", "SDL_UnlockAudioDevice", "SDL_Quit", "SDL_CloseAudioDevice"):
            setattr(app.sdl, name, getattr(real, name))
        app.sdl.SDL_GetTicks = lambda: t["now"]
        for _ in range(4):
            app.move(0, 1)                                 # down: tap
            t["now"] += 500                                # every half second = 120 bpm
        self.assertEqual(app.bpm, 120)
        app.sdl = real
        app.close()

    def test_python_mixer_clicks_are_not_recorded(self):
        card = h.fresh_card(engine="python")
        app = sb.App(h.sdl(), False)
        app.set_metro(on=True, bpm=120)
        app.start_rec()
        for _ in range(80):
            app.pump_audio()
            time.sleep(0.01)
        app.stop_rec()
        if app.saver:
            app.saver.join(10)
        app.close()
        out = read_raw(os.path.join(card, "audio_out.raw"))
        self.assertGreater(max(abs(x) for x in out), 2000, "click not heard")
        with wave.open(os.path.join(card, "recordings", "rec_0001.wav")) as w:
            rec = array.array("h")
            rec.frombytes(w.readframes(w.getnframes()))
        self.assertEqual(max(abs(x) for x in rec), 0, "click got into the recording")


class Effects(unittest.TestCase):
    def test_fx_page_controls_volume_untouched_and_saved(self):
        card = h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.FX_PAGE
        vol = app.volume
        app.move(0, 1)                                     # down: next effect
        self.assertEqual(sb.FX_LIST[app.fx][0], "LO-FI")
        app.move(1, 0)                                     # right: knob 1 +2
        app.on_button(app.cfg["r2"])                       # R2: knob 2 +5
        app.on_button(app.cfg["r2"])
        app.on_button(app.cfg["l2"])
        self.assertEqual(app.fx_values(), [62, 45])
        self.assertEqual(app.volume, vol, "L2/R2 turn knob 2 on this page, not the volume")
        app.move(0, -1)
        app.move(0, -1)                                    # up twice: wraps to the end of the list
        self.assertEqual(sb.FX_LIST[app.fx][0], "PITCH")             # the last effect in the list
        app.move(0, 1)
        app.move(0, 1)                                     # back to LO-FI
        app.close()
        with open(os.path.join(card, "state.json")) as f:
            st = json.load(f)
        self.assertEqual(st["fx"], 1)
        self.assertEqual(st["fx_knobs"]["LO-FI"], [62, 45])
        app2 = sb.App(h.sdl(), False)
        self.assertEqual((app2.fx, app2.fx_values()), (1, [62, 45]))
        app2.close()

    def test_delay_text_shows_note_values(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.FX_PAGE
        app.set_fx(fx=5)
        app.fx_knobs["DELAY"][1] = 0
        seen = []
        for _ in range(25):
            seen.append(app.knob_text(2))
            app.on_button(app.cfg["r2"])
        self.assertEqual(sorted(set(seen), key=seen.index), sb.DELAY_TIMES)
        app.close()

    def test_python_mixer_shows_a_note_instead_of_effects(self):
        h.fresh_card(engine="python")
        app = sb.App(h.sdl(), False)
        app.page = sb.FX_PAGE
        app.move(0, 1)
        app.draw()
        app.flush()
        w, hh, px = h.frame_rgb(app)
        reds = sum(1 for i in range(0, len(px), 3)
                   if (px[i] > 200 and px[i + 1] < 120 and px[i + 2] < 100) or (px[i + 2] > 200 and px[i + 1] < 120 and px[i] < 100))
        self.assertGreater(reds, 200, "the red warning should be visible")
        app.close()


class Sequencer(unittest.TestCase):
    def test_seq_page_controls_and_saved_pattern(self):
        card = h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.SEQ_PAGE
        app.on_button(app.cfg["pads"]["Y"])                # step 1 on track Y
        app.move(1, 0)
        app.move(1, 0)                                     # cursor to step 3
        app.on_button(app.cfg["pads"]["B"])                # step 3 on track B
        app.on_button(app.cfg["pads"]["A"])
        app.on_button(app.cfg["pads"]["A"])                # on and off again
        self.assertEqual(app.seq_masks, [0b1, 0, 0, 0b100])
        vol = app.volume
        app.on_button(app.cfg["r2"])                       # R2: next kit, not volume
        self.assertEqual((app.seq_bank, app.volume), (1, vol))
        app.move(0, -1)                                    # up: play
        self.assertTrue(app.seq_on)
        app.move(-1, 0)
        app.move(-1, 0)
        app.move(-1, 0)                                    # wraps to step 16
        self.assertEqual(app.seq_cursor, 15)
        app.move(0, -1)                                    # up: stop
        self.assertFalse(app.seq_on)
        app.close()
        with open(os.path.join(card, "state.json")) as f:
            st = json.load(f)
        self.assertEqual(st["seq"], {"bank": 1, "len": 16, "masks": [1, 0, 0, 4]})
        app2 = sb.App(h.sdl(), False)
        self.assertEqual((app2.seq_bank, app2.seq_masks), (1, [1, 0, 0, 4]))
        app2.close()

    def test_down_opens_length_setting_any_length_and_steps_are_kept(self):
        card = h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.SEQ_PAGE
        app.move(0, 1)                                     # down: length setting
        self.assertTrue(app.seq_len_edit)
        for _ in range(4):
            app.move(1, 0)                                 # 16 -> 20
        self.assertEqual(app.seq_len, 20)
        app.draw()
        app.move(0, 1)                                     # down again: done
        self.assertFalse(app.seq_len_edit)
        app.move(-1, 0)                                    # cursor wraps to step 20
        self.assertEqual(app.seq_cursor, 19)
        app.on_button(app.cfg["pads"]["Y"])
        self.assertEqual(app.seq_masks[0], 1 << 19)
        app.move(0, 1)
        for _ in range(30):
            app.move(-1, 0)                                # down to 1, never below
        self.assertEqual((app.seq_len, app.seq_cursor), (1, 0))
        app.on_button(app.cfg["pads"]["A"])                # a pad closes the setting, edits nothing
        self.assertFalse(app.seq_len_edit)
        self.assertEqual(app.seq_masks, [1 << 19, 0, 0, 0], "hidden steps are kept")
        app.move(0, 1)
        for _ in range(70):
            app.move(1, 0)                                 # up to 64, never above
        self.assertEqual(app.seq_len, 64)
        self.assertEqual(app.seq_views(), 4)
        app.move(0, 1)
        app.page = 0
        app.on_button(app.cfg["pads"]["Y"])
        self.assertEqual(app.seq_masks[0], 1 << 19, "pads on other pages must not edit the pattern")
        app.close()
        with open(os.path.join(card, "state.json")) as f:
            self.assertEqual(json.load(f)["seq"]["len"], 64)

    def test_l2_flips_sub_views_and_cursor_follows(self):
        h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.SEQ_PAGE
        app.on_button(app.cfg["l2"])                       # 16 steps: one view, stays put
        self.assertEqual(app.seq_cursor, 0)
        app.seq_set_len(36)                                # views 1-16, 17-32, 33-36
        self.assertEqual((app.seq_len, app.seq_views()), (36, 3))
        for _ in range(5):
            app.move(1, 0)                                 # column 6
        app.on_button(app.cfg["l2"])
        self.assertEqual(app.seq_cursor, 21)               # same column, steps 17-32
        app.on_button(app.cfg["l2"])
        self.assertEqual(app.seq_cursor, 35)               # last view has 4 steps, cursor clamps to 36
        app.on_button(app.cfg["l2"])
        self.assertEqual(app.seq_cursor, 3)                # wraps to 1-16
        app.seq_cursor = 15
        app.move(1, 0)                                     # walking right past 16 opens the next view
        self.assertEqual(app.seq_cursor // sb.SEQ_VIEW, 1)
        app.on_button(app.cfg["pads"]["X"])
        self.assertEqual(app.seq_masks[1], 1 << 16)
        app.draw()
        app.close()

    def test_python_mixer_shows_a_note(self):
        h.fresh_card(engine="python")
        app = sb.App(h.sdl(), False)
        app.page = sb.SEQ_PAGE
        app.draw()
        w, hh, px = h.frame_rgb(app)
        reds = sum(1 for i in range(0, len(px), 3)
                   if (px[i] > 200 and px[i + 1] < 120 and px[i + 2] < 100) or (px[i + 2] > 200 and px[i + 1] < 120 and px[i] < 100))
        self.assertGreater(reds, 200)
        app.close()


class Library(unittest.TestCase):
    def test_library_has_500_sounds_in_10_folders(self):
        root = sb.LIBRARY_DIRS[0]
        folders = sorted(d for d in os.listdir(root) if d[:2] in ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10"))
        self.assertEqual(len(folders), 10)
        counts = [len([f for f in os.listdir(os.path.join(root, d)) if f.endswith(".wav")]) for d in folders]
        self.assertEqual(counts, [50] * 10)
        self.assertEqual(sb.clean_name("002 808 CS1.wav"), "808 C#1")

    def test_browse_preview_assign_and_kit_survives_restart(self):
        card = h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.LIB_PAGE
        vol = app.volume
        app.on_button(app.cfg["r2"])                       # R2: target bank 2, same pad row
        self.assertEqual((app.selected, app.volume), (4, vol))
        app.on_button(app.cfg["pads"]["X"])                # X: target pad X of bank 2 (and it plays)
        self.assertEqual(app.selected, 5)
        app.on_button(app.cfg["l2"])
        self.assertEqual(app.selected, 1)                  # L2: back to bank 1, pad X
        self.assertEqual(app.lib_folders[:2], [sb.REC_FOLDER, sb.START_FOLDER])  # recordings, then the start kit
        for _ in range(7):
            app.move(0, 1)                                 # down to 06 808
        self.assertEqual(app.lib_folders[app.lib_fi], "06 808")
        app.move(0, -len(app.lib_folders))                 # a full turn wraps back to the same folder
        self.assertEqual(app.lib_folders[app.lib_fi], "06 808")
        app.move(1, 0)                                     # right opens the folder and plays the first sound
        self.assertEqual(app.lib_level, 1)
        self.assertGreater(app.engine.sb_active(), 0, "preview should sound")
        app.move(0, 1)
        app.move(1, 0)                                     # right on a sound: 002 808 C#1 onto S02
        self.assertEqual(app.names[1], "808 C#1")
        self.assertEqual(app.files[1], "lib/06 808/002 808 CS1.wav")
        app.draw()
        app.move(-1, 0)                                    # left goes back to the folders
        self.assertEqual(app.lib_level, 0)
        app.close()
        with open(os.path.join(card, "kit.json")) as f:
            self.assertEqual(json.load(f), {"1": "06 808/002 808 CS1.wav"})
        app2 = sb.App(h.sdl(), False)
        self.assertEqual(app2.names[1], "808 C#1")
        with open(os.path.join(sb.LIBRARY_DIRS[0], "06 808", "002 808 CS1.wav"), "rb") as f:
            self.assertIn(app2.sounds[1][:200], f.read())
        app2.close()

    def test_own_recording_can_go_on_a_pad(self):
        card = h.fresh_card()
        app = sb.App(h.sdl(), False)
        rec = os.path.join(sb.REC_DIRS[0], "rec_0007.wav")
        os.makedirs(sb.REC_DIRS[0], exist_ok=True)
        w = wave.open(rec, "wb")
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sb.RATE)
        w.writeframes(struct.pack("<%dh" % 2000, *([1234] * 2000)))
        w.close()
        app.page = sb.LIB_PAGE
        app.lib_fi = 0
        app.move(1, 0)                                     # open 00 RECORDS
        self.assertEqual(app.lib_sounds(0), ["rec_0007.wav"])
        app.move(1, 0)                                     # put the take on the target pad (S01)
        self.assertEqual(app.files[0], "lib/REC/rec_0007.wav")
        self.assertEqual(len(app.sounds[0]), 4000)
        app.close()
        with open(os.path.join(card, "kit.json")) as f:
            self.assertEqual(json.load(f), {"0": "REC/rec_0007.wav"})
        app2 = sb.App(h.sdl(), False)
        self.assertEqual(app2.files[0], "lib/REC/rec_0007.wav")
        app2.close()

    def test_start_kit_sounds_can_go_back_on_a_pad(self):
        card = h.fresh_card()
        app = sb.App(h.sdl(), False)
        app.page = sb.LIB_PAGE
        app.lib_fi = app.lib_folders.index("06 808")
        app.move(1, 0)
        app.move(1, 0)                                     # S01 gets a library 808
        self.assertTrue(app.files[0].startswith("lib/06 808/"))
        app.move(-1, 0)
        app.lib_fi = app.lib_folders.index(sb.START_FOLDER)
        app.move(1, 0)                                     # 00 START KIT: 01_phonk_kick first
        self.assertEqual(app.lib_sounds(app.lib_fi)[0], "01_phonk_kick.wav")
        app.move(1, 0)
        self.assertEqual(app.names[0], "PHONK KICK")
        app.close()
        with open(os.path.join(card, "kit.json")) as f:
            self.assertEqual(json.load(f), {"0": "START/01_phonk_kick.wav"})

    def test_python_mixer_previews_too(self):
        h.fresh_card(engine="python")
        app = sb.App(h.sdl(), False)
        app.page = sb.LIB_PAGE
        app.lib_fi = 2                                     # 01 KICKS (00 RECORDS is empty on a fresh card)
        app.move(1, 0)
        self.assertEqual(len(app.voices), 1)
        app.close()

    def test_no_library_shows_a_note(self):
        h.fresh_card()
        saved = sb.LIBRARY_DIRS
        sb.LIBRARY_DIRS = ["/nonexistent/library"]
        try:
            app = sb.App(h.sdl(), False)
            app.page = sb.LIB_PAGE
            app.move(0, 1)
            app.move(1, 0)
            app.on_button(app.cfg["pads"]["A"])
            app.draw()
            app.close()
        finally:
            sb.LIBRARY_DIRS = saved


class Songs(unittest.TestCase):
    SONG = {"name": "T", "bpm": 120,
            "pads": {"1Y": "START/01_phonk_kick.wav", "3B": "09 KEYS/046 KEYS BELL A4.wav"},
            "parts": {"beat": {"len": 16, "lanes": [{"pad": "1Y", "hits": "x...o..........."}]},
                      "tune": {"lanes": [{"pad": "3B", "notes": "A4 . C5 .", "step": 2}]},
                      "once": {"len": 4096, "lanes": [{"pad": "1Y", "hits": "x"}]}},
            "sections": [{"name": "A", "bars": 2, "play": ["beat"], "fx": ["VINYL", 40, 50]},
                         {"name": "B", "bars": 1, "play": ["tune", "once"]}]}

    def test_parser_flattens_sections_into_timed_hits(self):
        import synthbox_song as ss
        song = ss.Song(self.SONG)
        self.assertEqual(song.total, 48)
        self.assertEqual([(n, a, b) for n, a, b, _ in song.sections], [("A", 0, 32), ("B", 32, 16)])
        kicks = [(st, round(v, 2)) for st, slot, m, v in song.events if slot == 0]
        self.assertEqual(kicks, [(0, 1.0), (4, 0.55), (16, 1.0), (20, 0.55), (32, 1.0)])
        tune = [(st, m) for st, slot, m, v in song.events if slot == 11]
        self.assertEqual(tune, [(32, 69), (36, 72), (40, 69), (44, 72)])
        self.assertEqual(song.fx, [(0, "VINYL", 40, 50), (32, "OFF", 50, 50)])
        self.assertEqual(ss.note_midi("C#4"), 61)
        self.assertEqual(ss.note_midi("Eb5"), 75)
        self.assertEqual(ss.pad_slot("6B"), 23)
        with self.assertRaises(ValueError):
            ss.pad_slot("7Y")
        with self.assertRaises(ValueError):
            ss.Song({"sections": [{"play": ["nope"]}]})

    def test_engine_plays_events_on_the_exact_sixteenth(self):
        import ctypes
        lib = sb.load_engine()
        if lib is None:
            self.skipTest("C engine not built for this machine")
        click = (ctypes.c_int16 * 200)(*([20000] * 200))
        lib.sb_load(0, click, 200)
        lib.sb_fx(0, 50, 50, 120)
        lib.sb_song_clear()
        for st in (0, 1, 5):
            self.assertEqual(lib.sb_song_add(st, 0, 0, 255), 1)
        self.assertEqual(lib.sb_song_add(2, 0, 0, 255), 0)     # out of order is refused
        lib.sb_song_play(1, 120, 0, 8)
        out = (ctypes.c_uint8 * (sb.RATE * 2 * 2))()
        lib.sb_callback(None, out, len(out))
        a = array.array("h", bytes(out))
        starts = [k for k in range(len(a)) if a[k] != 0 and (k == 0 or a[k - 1] == 0)]
        sixteenth = sb.RATE * 15 // 120                           # 2756 samples at 120 BPM
        self.assertEqual(len(starts), 3)
        for got, step_no in zip(starts, (0, 1, 5)):
            self.assertLessEqual(abs(got - step_no * sb.RATE * 15 / 120), 2)
        self.assertEqual(lib.sb_song_pos(), -1)                  # 8 steps are over: stopped
        lib.sb_song_clear()

    def test_song_page_loads_plays_lights_pads_and_stops(self):
        card = h.fresh_card()
        d = os.path.join(card, "songs")
        os.makedirs(d)
        with open(os.path.join(d, "01 TEST.json"), "w") as f:
            json.dump(self.SONG, f)
        old = sb.SONG_DIRS
        sb.SONG_DIRS = [d]
        try:
            app = sb.App(h.sdl(), False)
        finally:
            sb.SONG_DIRS = old
        app.page = sb.SONG_PAGE
        app.move(1, 0)                                       # right: open the folder
        app.move(1, 0)                                       # right again: load and play
        self.assertTrue(app.song_play)
        self.assertEqual(app.names[11], "KEYS BELL A4")
        self.assertIsNotNone(app.root_of(11))
        t0 = time.time()
        while time.time() - t0 < 2.0 and 11 not in app.song_hits:
            app.pump_audio()
            app.song_poll()
            app.draw()
            time.sleep(0.01)
        self.assertIn(0, app.song_hits)                      # the kick lit up
        app.move(1, 0)                                       # right while playing: next part
        self.assertGreaterEqual(app.song_pos(), 31)
        app.move(-1, 0)                                      # left: stop
        self.assertFalse(app.song_play)
        app.draw()
        with open(os.path.join(card, "kit.json")) if os.path.exists(os.path.join(card, "kit.json")) else open(os.devnull) as f:
            self.assertNotIn("BELL", f.read())               # a song never changes your saved kit
        app.close()

    def test_link_hands_the_song_to_vhs_and_takes_it_back(self):
        card = h.fresh_card()
        link = os.path.join(card, "link")
        fake_vhs = os.path.join(card, "vhs.py")
        open(fake_vhs, "w").close()
        songs = os.path.join(h.ROOT, "card", "synthbox", "songs")
        old = (sb.LINK_DIR, sb.VHS_APPS, sb.SONG_DIRS)
        sb.LINK_DIR, sb.VHS_APPS, sb.SONG_DIRS = link, [fake_vhs], [songs]
        try:
            app = sb.App(h.sdl(), False)
            app.page = sb.SONG_PAGE
            app.song_i = 1
            app.move(1, 0)                                   # play LEVEL 1
            app.on_button(app.cfg["r2"])                     # R2: open VHS
            self.assertFalse(app.running)
            with open(os.path.join(link, "handoff.json")) as f:
                hand = json.load(f)
            self.assertEqual((hand["to"], os.path.basename(hand["song"])), ("vhs", "02 LEVEL 1.json"))
            self.assertIn("01 EP", hand["song"])
            app.close()
            with open(os.path.join(link, "handoff.json"), "w") as f:   # VHS gives it back at step 96
                json.dump({"to": "synthbox", "from": "vhs", "song": hand["song"], "pos": 96}, f)
            app2 = sb.App(h.sdl(), False)
            self.assertEqual(app2.splash_ms, 0)              # no boot poster on the way back
            app2.take_handoff()
            self.assertEqual((app2.page, app2.song_i, app2.song_play), (sb.SONG_PAGE, 1, True))
            self.assertGreaterEqual(app2.song_pos(), 96)
            self.assertFalse(os.path.exists(os.path.join(link, "handoff.json")))
            app2.close()
        finally:
            sb.LINK_DIR, sb.VHS_APPS, sb.SONG_DIRS = old

    def test_song_folders_and_the_mix_page(self):
        h.fresh_card()
        old = sb.SONG_DIRS
        sb.SONG_DIRS = [os.path.join(h.ROOT, "card", "synthbox", "songs")]
        try:
            app = sb.App(h.sdl(), False)
        finally:
            sb.SONG_DIRS = old
        self.assertEqual(app.song_folders, ["01 EP", "02 AMBIENT", "03 FAST TECHNO", "04 HARD TECHNO", "05 AMBIENT DNB", "06 HACKER"])
        app.page = sb.SONG_PAGE
        app.move(0, 1)                                       # folders: down to AMBIENT
        app.move(1, 0)                                       # open it
        self.assertEqual(app.song_view, "songs")
        self.assertIn("02 AMBIENT", app.songs[app.song_i])
        app.move(-1, 0)                                      # back to folders
        self.assertEqual(app.song_view, "folders")
        app.page = sb.MIX_PAGE
        app.mix_pad(0)                                       # Y: deck A plays
        app.mix_row = 4
        for _ in range(21):
            app.mix_move(1, 0)                               # deck B track: into the techno folder
        self.assertIn("03 FAST TECHNO", app.songs[app.decks[1]["song_i"]])
        app.mix_pad(2)                                       # A: deck B plays
        app.mix_pad(1)                                       # X: B takes A's tempo
        self.assertEqual(app.decks[1]["bpm"], app.decks[0]["bpm"])
        app.on_button(app.cfg["r2"])                         # crossfade towards B
        self.assertEqual(app.xfade, 60)
        t0 = time.time()
        while time.time() - t0 < 1.5:
            app.pump_audio()
            app.deck_poll()
            time.sleep(0.01)
        self.assertGreater(app.engine.sb_deck_pos(0), 0)
        self.assertGreater(app.engine.sb_deck_pos(1), 0)
        app.draw()
        app.mix_pad(0)
        self.assertFalse(app.decks[0]["play"])
        app.close()

    def test_shipped_songs_parse_and_their_sounds_exist(self):
        import synthbox_song as ss
        root = os.path.join(h.ROOT, "card", "synthbox")
        files = sorted(glob.glob(os.path.join(root, "songs", "*", "*.json")))
        self.assertEqual(len(files), 60)
        for folder in ("01 EP", "02 AMBIENT", "03 FAST TECHNO", "04 HARD TECHNO", "05 AMBIENT DNB", "06 HACKER"):
            self.assertEqual(len([f for f in files if "/%s/" % folder in f]), 10, folder)
        fx_names = {n for n, _, _ in sb.FX_LIST}
        for path in files:
            song = ss.load_song(path)
            self.assertGreater(song.seconds(), 80, path)
            if "AMBIENT" in path or "TECHNO" in path:     # fast and hard techno too
                self.assertGreaterEqual(song.seconds(), 180, path)          # the long ones: 3 minutes and more
            if "HACKER" in path:
                self.assertTrue(150 <= song.seconds() <= 300, path)          # beats: 2:30 to 5:00
            for rel in song.pads.values():
                full = os.path.join(root, "samples", rel[6:]) if rel.startswith("START/") else os.path.join(root, "library", rel)
                self.assertTrue(os.path.exists(full), rel)
            for _, name, _, _ in song.fx:
                self.assertIn(name, fx_names, path)
            used = {slot for _, slot, _, _ in song.events}
            self.assertTrue(used, path)


class BootPoster(unittest.TestCase):
    def test_poster_stays_for_its_time_then_the_app_runs(self):
        h.fresh_card()
        sb.SPLASH_SECONDS = 0.5
        try:
            app = sb.App(h.sdl(), False)
            self.assertIsNotNone(app.poster, "boot_poster.bmp should load")
            t0 = time.time()
            seen = {}
            h.run_script(app, {1: lambda a: seen.setdefault("poster", a.poster)}, 3)
            self.assertGreaterEqual(time.time() - t0, 0.4)
            self.assertIsNone(seen["poster"], "the poster is gone once the sampler runs")
        finally:
            sb.SPLASH_SECONDS = 0

    def test_any_button_skips_the_poster(self):
        h.fresh_card()
        sb.SPLASH_SECONDS = 5
        try:
            app = sb.App(h.sdl(), False)
            h.button(app.cfg["pads"]["Y"])
            t0 = time.time()
            h.run_script(app, {}, 2)
            self.assertLess(time.time() - t0, 2.0)
        finally:
            sb.SPLASH_SECONDS = 0


class MenuEntry(unittest.TestCase):
    CFG = """<?xml version="1.0"?>
<systemList>
  <system>
    <name>tools</name>
    <fullname>Options</fullname>
    <path>/roms/tools/</path>
    <extension>.sh .SH</extension>
    <command>sudo chmod 666 /dev/tty1; %ROM% 2&gt;&amp;1 &gt;/dev/tty1; printf "\\033c" &gt;&gt; /dev/tty1</command>
    <platform>ignore</platform>
    <theme>tools</theme>
  </system>
</systemList>
"""

    def test_on_is_idempotent_and_off_restores_the_file(self):
        sys.path.insert(0, h.APP)
        import es_system as es
        d = tempfile.mkdtemp(dir=h.TMP)
        cfg = os.path.join(d, "es_systems.cfg")
        with open(cfg, "w") as f:
            f.write(self.CFG)
        theme = os.path.join(d, "themes", "space")
        os.makedirs(os.path.join(theme, "_art", "logos"))
        with open(os.path.join(theme, "_art", "logos", "tools.png"), "w") as f:
            f.write("x")
        settings = os.path.join(d, "es_settings.cfg")
        with open(settings, "w") as f:
            f.write('<config><string name="ThemeSet" value="space" /></config>')
        es.CFG_PATHS, es.THEME_ROOTS, es.SETTINGS = [cfg], [os.path.join(d, "themes")], settings
        es.ICON_DIR = os.path.join(h.ROOT, "card", "synthbox", "icon")
        for _ in range(2):
            sys.argv = ["es_system.py", "on"]
            self.assertEqual(es.main(), 0)
        text = read_text(cfg)
        self.assertEqual(text.count("<name>synthbox</name>"), 1)
        self.assertTrue(es.parses(text))
        self.assertTrue(os.path.exists(os.path.join(theme, "_art", "logos", "synthbox.png")))
        sys.argv = ["es_system.py", "off"]
        self.assertEqual(es.main(), 0)
        self.assertEqual(read_text(cfg), self.CFG)
        self.assertFalse(os.path.exists(os.path.join(theme, "_art", "logos", "synthbox.png")))


class BootWrapper(unittest.TestCase):
    def test_runs_sampler_once_then_menu_and_respects_disable_flag(self):
        d = tempfile.mkdtemp(dir=h.TMP)
        os.makedirs(os.path.join(d, "roms", "synthbox", "app"))
        with open(os.path.join(d, "roms", "synthbox", "app", "synthbox_sampler.py"), "w") as f:
            f.write('print("SAMPLER RAN")\n')
        src = read_text(os.path.join(h.ROOT, "card", "synthbox", "boot", "synthbox_boot.sh"))
        src = src.replace("/roms/", d + "/roms/").replace("/dev/shm/synthbox_ran", d + "/once")
        script = os.path.join(d, "boot.sh")
        with open(script, "w") as f:
            f.write(src)
        first = subprocess.run(["bash", script, "echo", "MENU"], capture_output=True, text=True)
        second = subprocess.run(["bash", script, "echo", "MENU"], capture_output=True, text=True)
        self.assertEqual(first.stdout.strip(), "MENU")
        self.assertEqual(second.stdout.strip(), "MENU")
        log = read_text(os.path.join(d, "roms", "synthbox", "log_sampler.txt"))
        self.assertEqual(log.count("SAMPLER RAN"), 1, "sampler must start once per boot")
        os.remove(os.path.join(d, "once"))
        open(os.path.join(d, "roms", "synthbox", "DISABLE_AUTOSTART"), "w").close()
        subprocess.run(["bash", script, "true"])
        self.assertEqual(read_text(os.path.join(d, "roms", "synthbox", "log_sampler.txt")).count("SAMPLER RAN"), 1)

    def test_all_shell_scripts_parse(self):
        for folder in (os.path.join(h.ROOT, "card", "tools"), os.path.join(h.ROOT, "card", "synthbox", "boot"),
                       os.path.join(h.ROOT, "card", "synthbox", "launch"), os.path.join(h.ROOT, "scripts")):
            for name in os.listdir(folder):
                if name.endswith(".sh"):
                    r = subprocess.run(["bash", "-n", os.path.join(folder, name)], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, name + ": " + r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
