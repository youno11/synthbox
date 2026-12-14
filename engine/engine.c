/* Synthbox audio engine: a tiny mixer that runs inside SDL's audio thread.
   Python loads the samples and sends triggers; mixing never touches Python.

   Version 3: pitched playback (Q16 step with linear interpolation), pitch
   detection of a slot, and a sample-accurate metronome that is heard but
   never recorded.
   Version 4: one master effect after the mix, in the spirit of the bus effects on classic
   samplers: lo-fi, vinyl, cassette, filter+drive, tempo delay, reverb.
   Chain: voices -> volume -> effect -> limit -> recording and scope -> click.
   Version 5: a 16-step sequencer with 4 tracks that triggers slots inside the audio
   thread, so its timing is exact and it keeps playing while the screen is busy.
   Version 6: 32 slots, slot 24 previews sounds from the library.
   Version 8: 18 more master effects (filters, EQ, modulation, drive, dynamics, echo, pitch).
   Version 7: sequencer length 1..64 steps, 64-bit step masks.
   Version 11: cleaner, fuller sound. Pitched voices use 4-point cubic interpolation instead of
   linear (less aliasing hiss), and a master stage always runs after the effect: DC block, a
   small low shelf for body, a gentle top roll-off for hiss, and a smooth limiter in place of
   hard clipping. sb_clean(0) turns the master stage off. */
#include <math.h>
#include <stdint.h>
#include <string.h>

#define SLOTS 96               /* 24 pads, 24 library preview, 32-55 deck A, 64-87 deck B */
#define VOICES 24
#define SCOPE 512
#define RATE 22050
#define ONE_Q16 65536u

typedef struct { const int16_t *data; int len; } Slot;
typedef struct { int slot; uint64_t pos_q16; uint32_t step_q16; int active; unsigned age; int gain; int bus; } Voice;

static Slot slots[SLOTS];
static Voice voices[VOICES];
static volatile int volume_q8 = 204;
static int16_t scope_buf[SCOPE];
static volatile int scope_len = 0;
static volatile unsigned callbacks = 0;
static unsigned age_counter = 0;
static int16_t *rec_buf = 0;
static volatile int rec_cap = 0, rec_len = 0, rec_on = 0;
static volatile int last_peak = 0;

/* metronome */
static volatile int metro_on = 0, metro_bpm = 120;
static uint64_t metro_clock = 0;      /* samples since the metronome was switched on */
static volatile int metro_beat = 0;   /* beats counted since switch-on */
static int click_pos = -1, click_accent = 0;
#define CLICK_LEN 660                 /* 30 ms */

int sb_version(void) { return 11; }

/* ---- master clean stage (version 11) ----------------------------------------------------- */
static int clean_on = 1;
static float cl_dc_x = 0, cl_dc_y = 0, cl_low = 0, cl_top = 0, cl_env = 0;
void sb_clean(int on) { clean_on = on ? 1 : 0; }
int sb_clean_on(void) { return clean_on; }
static float clean_stage(float x) {
    float y = x - cl_dc_x + 0.9975f * cl_dc_y; cl_dc_x = x; cl_dc_y = y;        /* DC block, about 9 Hz */
    cl_low += 0.034f * (y - cl_low);                                            /* body: +2.5 dB under ~120 Hz */
    y += 0.33f * cl_low;
    cl_top += 0.79f * (y - cl_top);                                             /* gentle roll-off from ~8 kHz */
    y = cl_top * 1.12f;                                                         /* a little make-up */
    float a = y < 0 ? -y : y;                                                   /* limiter: instant attack, ~120 ms release */
    if (a > cl_env) cl_env = a; else cl_env += (a - cl_env) * 0.00038f;
    if (cl_env > 0.84f) y *= 0.84f / cl_env;
    if (y > 0.97f || y < -0.97f) y = tanhf(y);                                  /* safety, never a hard edge */
    return y;
}

/* ---- master effect ------------------------------------------------------------------- */
enum { FX_OFF, FX_LOFI, FX_VINYL, FX_CASSETTE, FX_FILTER, FX_DELAY, FX_REVERB,
       FX_HPF, FX_ISOLATOR, FX_EQ, FX_RESONATOR, FX_CHORUS, FX_FLANGER, FX_PHASER, FX_WAH,
       FX_TREMOLO, FX_SLICER, FX_RINGMOD, FX_CRUSHER, FX_OVERDRIVE, FX_DISTORTION, FX_WARMSAT,
       FX_COMPRESSOR, FX_TAPEECHO, FX_PITCH, FX_COUNT };
static volatile int fx_type = FX_OFF, fx_c1 = 50, fx_c2 = 50, fx_bpm = 120;
static int fx_prev_type = -1;
static uint32_t rng = 0x12345678u;
static float lp1, lp2, hp_x, hp_y, hold_val, crackle, svf_low, svf_band, tone_lp, svf_q = 2.0f;
static int hold_count;
#define DLY_MAX (RATE * 2)
static float dly[DLY_MAX];
static int dly_w;
static float wob_phase, flut_phase;
static float lfo, lfo2, envf, ap_z[4], fb_last, lo_z, hi_z, rm_phase;
static double beat_pos;            /* in beats, for tempo-synced tremolo and slicer */
static const int comb_len[4] = {558, 594, 638, 678};
static const int ap_len[2] = {278, 220};
static float comb_buf[4][700], ap_buf[2][300], comb_lp[4];
static int comb_i[4], ap_i[2];

static float frand(void) {                 /* -1..1, xorshift */
    rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5;
    return (float)(int32_t)rng / 2147483648.0f;
}

static float coef_hz[4] = {-1, -1, -1, -1}, coef_a[4];
static float onepole(float *z, float x, float hz) {
    int k = 0;                              /* tiny cache: expf only when the knob moves */
    while (k < 4 && coef_hz[k] != hz && coef_hz[k] >= 0) k++;
    if (k == 4) k = 0;
    if (coef_hz[k] != hz) { coef_hz[k] = hz; coef_a[k] = expf(-2.0f * 3.14159265f * hz / RATE); }
    float a = coef_a[k];
    *z = (1.0f - a) * x + a * *z;
    return *z;
}

static void fx_reset(void) {
    lp1 = lp2 = hp_x = hp_y = hold_val = crackle = svf_low = svf_band = tone_lp = 0;
    hold_count = 0;
    memset(dly, 0, sizeof(dly)); dly_w = 0;
    memset(comb_buf, 0, sizeof(comb_buf)); memset(ap_buf, 0, sizeof(ap_buf));
    memset(comb_lp, 0, sizeof(comb_lp)); memset(comb_i, 0, sizeof(comb_i)); memset(ap_i, 0, sizeof(ap_i));
    wob_phase = flut_phase = 0;
    lfo = lfo2 = envf = fb_last = lo_z = hi_z = rm_phase = 0;
    memset(ap_z, 0, sizeof(ap_z));
    beat_pos = 0;
}

static float tpt_coef[3];
static int tpt_key = -1;
/* TPT state-variable filter, one step; returns low, band through pointers */
static void tpt(float x, float hz, float q01, float *low, float *band, float *high) {
    int key = (int)hz * 101 + (int)(q01 * 100);
    if (key != tpt_key) {
        tpt_key = key;
        if (hz > RATE * 0.45f) hz = RATE * 0.45f;
        float g = tanf(3.14159265f * hz / RATE), k = 2.0f - 1.9f * q01;
        tpt_coef[0] = 1.0f / (1.0f + g * (g + k)); tpt_coef[1] = g * tpt_coef[0]; tpt_coef[2] = g * tpt_coef[1];
        svf_q = k;
    }
    float v3 = x - svf_low;
    float v1 = tpt_coef[0] * svf_band + tpt_coef[1] * v3;
    float v2 = svf_low + tpt_coef[1] * svf_band + tpt_coef[2] * v3;
    svf_band = 2.0f * v1 - svf_band;
    svf_low = 2.0f * v2 - svf_low;
    *low = v2; *band = v1; *high = x - svf_q * v1 - v2;
}

static float lfo_tick(float *ph, float hz) {       /* sine LFO, -1..1 */
    *ph += hz / RATE;
    if (*ph >= 1.0f) *ph -= 1.0f;
    return sinf(6.2831853f * *ph);
}

static float db_gain(float knob01) {               /* 0..1 -> -24..+12 dB, 0.5 -> 0 dB at about 0.67 */
    return powf(10.0f, ((knob01 - 0.5f) * 24.0f) / 20.0f);
}

void sb_fx(int type, int c1, int c2, int bpm) {
    if (type < 0 || type >= FX_COUNT) type = FX_OFF;
    fx_c1 = c1 < 0 ? 0 : (c1 > 100 ? 100 : c1);
    fx_c2 = c2 < 0 ? 0 : (c2 > 100 ? 100 : c2);
    fx_bpm = bpm < 30 ? 30 : (bpm > 300 ? 300 : bpm);
    fx_type = type;
}

static float delay_read(float samples) {
    float r = (float)dly_w - samples;
    while (r < 0) r += DLY_MAX;
    int i0 = (int)r, i1 = (i0 + 1) % DLY_MAX;
    float f = r - (float)i0;
    return dly[i0 % DLY_MAX] * (1 - f) + dly[i1] * f;
}

/* x is -1..1 after the volume; returns the processed sample */
static float fx_process(float x) {
    float a = fx_c1 / 100.0f, b = fx_c2 / 100.0f, y = x;
    switch (fx_type) {
    case FX_LOFI: {                         /* c1 depth: rate and bit crush, c2 tone */
        int hold = 1 + (int)(a * 11);
        if (hold_count++ % hold == 0) hold_val = x;
        float levels = powf(2.0f, 14.0f - a * 10.0f);
        y = roundf(hold_val * levels) / levels;
        y = onepole(&tone_lp, y, 1500.0f + b * 9000.0f);
        break;
    }
    case FX_VINYL: {                        /* c1 wear: narrow band and grit, c2 crackle and hiss */
        float hp = x - hp_x + 0.985f * hp_y; hp_x = x; hp_y = hp;      /* about 50 Hz high-pass */
        y = onepole(&lp1, hp, 7000.0f - a * 5000.0f);
        y = tanhf(y * (1.0f + a * 2.0f)) / (1.0f + a * 0.6f);
        if (frand() > 1.0f - 0.0006f * (0.2f + b * 3.0f)) crackle = frand() * (0.06f + b * 0.2f);
        crackle *= 0.86f;
        y += crackle * 0.6f + frand() * 0.0012f * b;      /* v11: quieter hiss */
        break;
    }
    case FX_CASSETTE: {                     /* c1 wow and flutter, c2 saturation */
        dly[dly_w] = x;
        wob_phase += 0.55f / RATE; if (wob_phase > 1) wob_phase -= 1;
        flut_phase += 6.3f / RATE; if (flut_phase > 1) flut_phase -= 1;
        float d = 0.006f * RATE + a * (0.004f * RATE * sinf(6.2831853f * wob_phase) + 0.0004f * RATE * sinf(6.2831853f * flut_phase));
        y = delay_read(d);
        dly_w = (dly_w + 1) % DLY_MAX;
        y = tanhf(y * (1.0f + b * 4.0f)) / (1.0f + b * 1.2f);
        y = onepole(&lp1, y, 8000.0f - b * 3500.0f);
        break;
    }
    case FX_FILTER: {                       /* c1 cutoff, c2 resonance; TPT state-variable low-pass */
        static int last_c1 = -1, last_c2 = -1;
        static float fa1, fa2, fa3;
        if (fx_c1 != last_c1 || fx_c2 != last_c2) {
            last_c1 = fx_c1; last_c2 = fx_c2;
            float hz = 60.0f * powf(2.0f, a * 7.2f);       /* 60 Hz .. about 9 kHz */
            if (hz > RATE * 0.45f) hz = RATE * 0.45f;
            float g = tanf(3.14159265f * hz / RATE), k = 2.0f - 1.9f * b;
            fa1 = 1.0f / (1.0f + g * (g + k)); fa2 = g * fa1; fa3 = g * fa2;
        }
        float in = tanhf(x * 1.5f) / 1.2f;
        float v3 = in - svf_low;
        float v1 = fa1 * svf_band + fa2 * v3;
        float v2 = svf_low + fa2 * svf_band + fa3 * v3;
        svf_band = 2.0f * v1 - svf_band;
        svf_low = 2.0f * v2 - svf_low;
        float open = (a - 0.85f) / 0.15f;     /* the last stretch of the knob fades to dry */
        open = open < 0 ? 0 : (open > 1 ? 1 : open);
        y = v2 * (1.0f - open) + x * open;
        break;
    }
    case FX_DELAY: {                        /* c1 feedback and level, c2 time: 1/16 1/8 3/16 1/4 */
        static const float div[4] = {0.25f, 0.5f, 0.75f, 1.0f};
        int k = (int)(b * 3.999f);
        float t = 60.0f / fx_bpm * div[k] * RATE;
        if (t > DLY_MAX - 2) t = DLY_MAX - 2;
        float wet = delay_read(t);
        dly[dly_w] = x + wet * (a * 0.85f);
        dly_w = (dly_w + 1) % DLY_MAX;
        y = x + wet * (0.25f + a * 0.5f);
        break;
    }
    case FX_REVERB: {                       /* c1 size, c2 mix */
        float fb = 0.70f + a * 0.27f, damp = 0.25f, out = 0;
        for (int c = 0; c < 4; c++) {
            float v = comb_buf[c][comb_i[c]];
            comb_lp[c] = v * (1 - damp) + comb_lp[c] * damp;
            comb_buf[c][comb_i[c]] = x * 0.25f + comb_lp[c] * fb;
            if (++comb_i[c] >= comb_len[c]) comb_i[c] = 0;
            out += v;
        }
        for (int c = 0; c < 2; c++) {
            float v = ap_buf[c][ap_i[c]];
            ap_buf[c][ap_i[c]] = out + v * 0.5f;
            out = v - out;
            if (++ap_i[c] >= ap_len[c]) ap_i[c] = 0;
        }
        y = x * (1.0f - b * 0.5f) + out * b;
        break;
    }
    case FX_HPF: {                          /* c1 cutoff, c2 resonance */
        float hz = 30.0f * powf(2.0f, a * 8.0f), lo, bd, hi;
        tpt(x, hz, b, &lo, &bd, &hi);
        float open = a < 0.08f ? (0.08f - a) / 0.08f : 0;  /* the very start of the knob is dry */
        y = hi * (1.0f - open) + x * open;
        break;
    }
    case FX_ISOLATOR: {                     /* c1 lows, c2 highs: 0 kills, 50 flat, 100 boosts */
        float low = onepole(&lo_z, x, 250.0f);
        float rest = x - low;
        float high = rest - onepole(&hi_z, rest, 3000.0f);
        float mid = rest - high;
        float gl = a < 0.5f ? a * 2.0f : 1.0f + (a - 0.5f) * 2.0f;
        float gh = b < 0.5f ? b * 2.0f : 1.0f + (b - 0.5f) * 2.0f;
        y = low * gl + mid + high * gh;
        break;
    }
    case FX_EQ: {                           /* c1 bass, c2 treble shelves, 50 = flat (+/-12 dB) */
        float low = onepole(&lo_z, x, 200.0f);
        float high = x - onepole(&hi_z, x, 4000.0f);
        float gl = powf(10.0f, (a - 0.5f) * 24.0f / 20.0f) - 1.0f;
        float gh = powf(10.0f, (b - 0.5f) * 24.0f / 20.0f) - 1.0f;
        y = x + low * gl + high * gh;
        break;
    }
    case FX_RESONATOR: {                    /* c1 pitch, c2 ring time: a tuned comb */
        float hz = 55.0f * powf(2.0f, a * 5.0f);
        float d = RATE / hz;
        float fb = 0.5f + 0.48f * b;
        float wet = delay_read(d);
        dly[dly_w] = x + wet * fb;
        dly_w = (dly_w + 1) % DLY_MAX;
        y = x * 0.5f + wet * 0.5f;
        break;
    }
    case FX_CHORUS: {                       /* c1 depth, c2 mix */
        dly[dly_w] = x;
        float m1 = lfo_tick(&lfo, 0.8f), m2 = lfo_tick(&lfo2, 1.13f);
        float base = 0.015f * RATE, depth = (0.0005f + 0.004f * a) * RATE;
        float wet = 0.5f * (delay_read(base + depth * m1) + delay_read(base * 1.3f + depth * m2));
        dly_w = (dly_w + 1) % DLY_MAX;
        y = x * (1.0f - b * 0.5f) + wet * b;
        break;
    }
    case FX_FLANGER: {                      /* c1 rate, c2 feedback */
        float m = lfo_tick(&lfo, 0.05f + 2.0f * a * a);
        float d = (0.001f + 0.0035f * (m * 0.5f + 0.5f)) * RATE;
        float wet = delay_read(d);
        dly[dly_w] = x + wet * (0.9f * b);
        dly_w = (dly_w + 1) % DLY_MAX;
        y = 0.6f * (x + wet);
        break;
    }
    case FX_PHASER: {                       /* c1 rate, c2 depth */
        float m = lfo_tick(&lfo, 0.05f + 3.0f * a * a) * 0.5f + 0.5f;
        float hz = 200.0f + (300.0f + 3500.0f * b) * m;
        float t = tanf(3.14159265f * hz / RATE), c = (t - 1.0f) / (t + 1.0f);
        float v = x + fb_last * 0.5f;
        for (int k = 0; k < 4; k++) {
            float o = c * v + ap_z[k];
            ap_z[k] = v - c * o;
            v = o;
        }
        fb_last = v;
        y = 0.6f * (x + v);
        break;
    }
    case FX_WAH: {                          /* c1 speed, c2 resonance: an auto-wah sweeping a band-pass */
        float m = lfo_tick(&lfo, 0.2f + 6.0f * a) * 0.5f + 0.5f;
        float lo, bd, hi;
        tpt(x, 300.0f * powf(2.0f, m * 3.2f), 0.55f + 0.4f * b, &lo, &bd, &hi);
        y = bd * 1.6f + x * 0.15f;
        break;
    }
    case FX_TREMOLO:                        /* c1 rate (1/4 1/8 1/16 1/8T), c2 depth */
    case FX_SLICER: {                       /* c1 pattern, c2 depth */
        static const float tdiv[4] = {1.0f, 0.5f, 0.25f, 1.0f / 3.0f};
        static const unsigned short pat[8] = {0xFFFF, 0x5555, 0x7777, 0x6D6D, 0x9249, 0xEEEE, 0xB5AD, 0x3333};
        beat_pos += fx_bpm / (60.0 * RATE);
        float g;
        if (fx_type == FX_TREMOLO) {
            float div = tdiv[(int)(a * 3.999f)];
            float ph = (float)fmod(beat_pos / div, 1.0);
            g = 0.5f + 0.5f * cosf(6.2831853f * ph);
        } else {
            int step = (int)(fmod(beat_pos * 4.0, 16.0));
            float in_step = (float)fmod(beat_pos * 4.0, 1.0);
            int on = (pat[(int)(a * 7.999f)] >> (15 - step)) & 1;
            float target = on && in_step < 0.7f ? 1.0f : 0.0f;
            envf += (target - envf) * 0.08f;                     /* about 0.5 ms edges, no clicks */
            g = envf;
        }
        y = x * (1.0f - b + b * g);
        break;
    }
    case FX_RINGMOD: {                      /* c1 frequency, c2 mix */
        float hz = 20.0f * powf(2.0f, a * 7.0f);
        float car = lfo_tick(&rm_phase, hz);
        y = x * (1.0f - b) + x * car * b;
        break;
    }
    case FX_CRUSHER: {                      /* c1 bits (16 down to 2), c2 sample-rate drop */
        int hold = 1 + (int)(b * b * 31);
        if (hold_count++ % hold == 0) hold_val = x;
        float levels = powf(2.0f, 15.0f - a * 14.0f);
        y = roundf(hold_val * levels) / levels;
        break;
    }
    case FX_OVERDRIVE: {                    /* c1 drive, c2 tone */
        float d = 1.0f + a * 12.0f;
        float v = tanhf(x * d) / (0.6f + 0.4f * tanhf(d));
        y = onepole(&tone_lp, v, 1200.0f + b * 9000.0f) * (0.9f / (1.0f + a * 3.0f));   /* about as loud as dry */
        break;
    }
    case FX_DISTORTION: {                   /* c1 drive, c2 tone: hard clipping */
        float v = x * (1.0f + a * 40.0f);
        v = v > 0.6f ? 0.6f : (v < -0.6f ? -0.6f : v);
        y = onepole(&tone_lp, v, 900.0f + b * 9000.0f) * 0.5f;
        break;
    }
    case FX_WARMSAT: {                      /* c1 drive, c2 mix: soft, a little uneven, darker */
        float d = 1.0f + a * 5.0f;
        float v = tanhf(x * d + 0.15f * a) - tanhf(0.15f * a);
        v = onepole(&tone_lp, v, 9000.0f - a * 4000.0f) / (1.0f + a * 2.0f);
        y = x * (1.0f - b) + v * b;
        break;
    }
    case FX_COMPRESSOR: {                   /* c1 amount, c2 make-up gain */
        float lev = fabsf(x);
        envf += (lev - envf) * (lev > envf ? 0.01f : 0.0005f);
        float thr = 0.5f - a * 0.45f, ratio = 1.0f + a * 9.0f, g = 1.0f;
        if (envf > thr) g = (thr + (envf - thr) / ratio) / envf;
        y = x * g * (1.0f + b * 3.0f);
        break;
    }
    case FX_TAPEECHO: {                     /* c1 time (60..600 ms), c2 feedback; darker, wobbly repeats */
        wob_phase += 0.7f / RATE; if (wob_phase > 1) wob_phase -= 1;
        float d = (0.06f + 0.54f * a) * RATE * (1.0f + 0.004f * sinf(6.2831853f * wob_phase));
        float wet = onepole(&tone_lp, delay_read(d), 3200.0f);
        dly[dly_w] = x + tanhf(wet * (0.2f + 0.8f * b) * 1.2f);
        dly_w = (dly_w + 1) % DLY_MAX;
        y = x + wet * 0.6f;
        break;
    }
    case FX_PITCH: {                        /* c1 semitones (-12..+12), c2 mix: two crossfaded grains */
        float semi = roundf(a * 24.0f) - 12.0f;
        float ratio = powf(2.0f, semi / 12.0f);
        float win = 0.05f * RATE;
        dly[dly_w] = x;
        lfo += (1.0f - ratio) / win;                         /* grain read position runs at the new speed */
        if (lfo >= 1.0f) lfo -= 1.0f;
        if (lfo < 0.0f) lfo += 1.0f;
        float p2 = lfo + 0.5f; if (p2 >= 1.0f) p2 -= 1.0f;
        float g1 = sinf(3.14159265f * lfo), g2 = sinf(3.14159265f * p2);
        float wet = delay_read(4.0f + lfo * win) * g1 + delay_read(4.0f + p2 * win) * g2;
        dly_w = (dly_w + 1) % DLY_MAX;
        y = x * (1.0f - b) + wet * 1.3f * b;
        break;
    }
    default:
        break;
    }
    return y;
}

/* recording: Python owns the buffer, the audio thread appends the output to it */
void sb_rec_start(int16_t *buf, int cap) { rec_on = 0; rec_buf = buf; rec_cap = cap; rec_len = 0; rec_on = 1; }
int sb_rec_stop(void) { rec_on = 0; return rec_len; }
int sb_rec_len(void) { return rec_len; }
int sb_rec_on(void) { return rec_on; }
int sb_peak(void) { return last_peak; }

void sb_load(int slot, const int16_t *data, int len) {
    if (slot < 0 || slot >= SLOTS) return;
    for (int v = 0; v < VOICES; v++)
        if (voices[v].active && voices[v].slot == slot) voices[v].active = 0;
    slots[slot].data = data;
    slots[slot].len = data ? len : 0;
}

static int pick_voice(int slot, int reuse_same_slot) {
    int pick = -1;
    if (reuse_same_slot)
        for (int v = 0; v < VOICES; v++)           /* retrigger the same pad */
            if (voices[v].active && voices[v].slot == slot && voices[v].step_q16 == ONE_Q16) { pick = v; break; }
    if (pick < 0)
        for (int v = 0; v < VOICES; v++)           /* free voice */
            if (!voices[v].active) { pick = v; break; }
    if (pick < 0) {                                /* steal the oldest short sound; long beds keep playing */
        unsigned oldest = 0xFFFFFFFFu;
        for (int v = 0; v < VOICES; v++)
            if (slots[voices[v].slot].len < RATE * 4 && voices[v].age < oldest) { oldest = voices[v].age; pick = v; }
        if (pick < 0) {
            oldest = 0xFFFFFFFFu; pick = 0;
            for (int v = 0; v < VOICES; v++)
                if (voices[v].age < oldest) { oldest = voices[v].age; pick = v; }
        }
    }
    return pick;
}

static void start_voice(int pick, int slot, uint32_t step) {
    voices[pick].slot = slot;
    voices[pick].pos_q16 = 0;
    voices[pick].step_q16 = step;
    voices[pick].age = ++age_counter;
    voices[pick].gain = 256;
    voices[pick].bus = 0;
    voices[pick].active = 1;
}

void sb_trigger(int slot) {
    if (slot < 0 || slot >= SLOTS || !slots[slot].data || slots[slot].len <= 0) return;
    start_voice(pick_voice(slot, 1), slot, ONE_Q16);
}

/* play a slot at another speed: step_q16 = 65536 * 2^(semitones/12). Several notes of
   one slot can sound together, like keys of a piano. */
void sb_trigger_rate(int slot, unsigned step_q16) {
    if (slot < 0 || slot >= SLOTS || !slots[slot].data || slots[slot].len <= 0) return;
    if (step_q16 < 1024) step_q16 = 1024;              /* 1/64 speed  */
    if (step_q16 > 16u * ONE_Q16) step_q16 = 16u * ONE_Q16;
    start_voice(pick_voice(slot, 0), slot, step_q16);
}

void sb_stop_all(void) { for (int v = 0; v < VOICES; v++) voices[v].active = 0; }

/* ---- step sequencer: 4 tracks x 16 sixteenth-note steps ------------------------- */
#define SEQ_TRACKS 4
#define SEQ_MAX 64
static volatile int seq_on = 0, seq_bpm = 120, seq_cur = -1, seq_len = 16;
static volatile uint64_t seq_mask[SEQ_TRACKS];
static volatile int seq_slot[SEQ_TRACKS] = {0, 1, 2, 3};
static int seq_next = 0;
static uint64_t seq_acc_q16 = 0;
static volatile unsigned seq_count = 0;

void sb_seq(int on, int bpm) {
    if (bpm < 30) bpm = 30;
    if (bpm > 300) bpm = 300;
    seq_bpm = bpm;
    if (on && !seq_on) { seq_next = 0; seq_acc_q16 = ~(uint64_t)0 >> 1; seq_cur = -1; }   /* first step at once */
    if (!on) seq_cur = -1;
    seq_on = on ? 1 : 0;
}
void sb_seq_track(int track, int slot, unsigned long long mask) {
    if (track < 0 || track >= SEQ_TRACKS) return;
    seq_slot[track] = slot;
    seq_mask[track] = (uint64_t)mask;
}
void sb_seq_len(int steps) {
    if (steps < 1) steps = 1;
    if (steps > SEQ_MAX) steps = SEQ_MAX;
    seq_len = steps;
}
int sb_seq_step(void) { return seq_on ? seq_cur : -1; }
unsigned sb_seq_count(void) { return seq_count; }

static void seq_tick(void) {
    uint64_t period_q16 = ((uint64_t)RATE * 15u << 16) / (unsigned)seq_bpm;   /* one 1/16 note */
    seq_acc_q16 += 65536u;
    if (seq_acc_q16 < period_q16) return;
    seq_acc_q16 = seq_acc_q16 >= 2 * period_q16 ? 0 : seq_acc_q16 - period_q16;
    int len = seq_len;
    int step = seq_next % len;
    seq_next = (step + 1) % len;
    seq_cur = step;
    seq_count++;
    for (int t = 0; t < SEQ_TRACKS; t++)
        if (seq_mask[t] & ((uint64_t)1 << step)) sb_trigger(seq_slot[t]);
}

/* ---- song player: a whole track as a list of timed hits -------------------------
   The app turns a song file into events (step = 1/16 note, slot, speed, gain) sorted by
   step, plus effect changes. Playing walks the list in time, sample-accurately. */
#define SONG_MAX 16384
#define SONG_FX_MAX 256
typedef struct { uint32_t step; uint32_t step_q16; uint8_t slot; uint8_t gain; } SongEv;
typedef struct { uint32_t step; int type, c1, c2; } SongFx;
static SongEv song_ev[SONG_MAX];
static SongFx song_fx[SONG_FX_MAX];
static volatile int song_n = 0, song_fx_n = 0, song_on = 0, song_bpm = 120;
static volatile int song_cur = -1;
static uint32_t song_next = 0, song_end = 0;
static int song_i = 0, song_fi = 0;
static uint64_t song_acc_q16 = 0;

void sb_song_clear(void) { song_on = 0; song_n = 0; song_fx_n = 0; song_cur = -1; }
int sb_song_add(unsigned step, int slot, unsigned step_q16, int gain) {
    if (song_n >= SONG_MAX || slot < 0 || slot >= SLOTS) return 0;
    if (song_n && step < song_ev[song_n - 1].step) return 0;      /* must come in order */
    song_ev[song_n].step = step;
    song_ev[song_n].step_q16 = step_q16 ? step_q16 : ONE_Q16;
    song_ev[song_n].slot = (uint8_t)slot;
    song_ev[song_n].gain = (uint8_t)(gain < 0 ? 0 : (gain > 255 ? 255 : gain));
    song_n++;
    return 1;
}
int sb_song_fx(unsigned step, int type, int c1, int c2) {
    if (song_fx_n >= SONG_FX_MAX) return 0;
    song_fx[song_fx_n].step = step; song_fx[song_fx_n].type = type;
    song_fx[song_fx_n].c1 = c1; song_fx[song_fx_n].c2 = c2;
    song_fx_n++;
    return 1;
}
void sb_song_play(int on, int bpm, unsigned from_step, unsigned end_step) {
    if (bpm < 30) bpm = 30;
    if (bpm > 300) bpm = 300;
    song_bpm = bpm;
    if (on) {
        song_end = end_step;
        song_next = from_step;
        song_i = 0;
        while (song_i < song_n && song_ev[song_i].step < from_step) song_i++;
        song_fi = 0;
        int last = -1;                                   /* the effect in force at from_step */
        while (song_fi < song_fx_n && song_fx[song_fi].step <= from_step) last = song_fi++;
        if (last >= 0) sb_fx(song_fx[last].type, song_fx[last].c1, song_fx[last].c2, song_bpm);
        song_acc_q16 = ~(uint64_t)0 >> 1;                /* first step at once */
        song_cur = -1;
        song_on = 1;
    } else {
        song_on = 0;
        song_cur = -1;
    }
}
int sb_song_pos(void) { return song_on ? (song_cur < 0 ? (int)song_next : song_cur) : -1; }   /* before the first tick: where it starts */

static void start_song_voice(const SongEv *e) {
    if (!slots[e->slot].data || slots[e->slot].len <= 0) return;
    int pick = pick_voice(e->slot, e->step_q16 == ONE_Q16);
    start_voice(pick, e->slot, e->step_q16);
    voices[pick].gain = e->gain + (e->gain >> 7);        /* 255 -> 256 */
}

static void song_tick(void) {
    uint64_t period_q16 = ((uint64_t)RATE * 15u << 16) / (unsigned)song_bpm;
    song_acc_q16 += 65536u;
    if (song_acc_q16 < period_q16) return;
    song_acc_q16 = song_acc_q16 >= 2 * period_q16 ? 0 : song_acc_q16 - period_q16;
    uint32_t step = song_next++;
    if (step >= song_end) { song_on = 0; song_cur = -1; return; }
    song_cur = (int)step;
    while (song_fi < song_fx_n && song_fx[song_fi].step <= step) {
        sb_fx(song_fx[song_fi].type, song_fx[song_fi].c1, song_fx[song_fi].c2, song_bpm);
        if (fx_type != fx_prev_type) { fx_reset(); fx_prev_type = fx_type; }
        song_fi++;
    }
    while (song_i < song_n && song_ev[song_i].step <= step) {
        if (song_ev[song_i].step == step) start_song_voice(&song_ev[song_i]);
        song_i++;
    }
}

/* ---- two DJ decks: each plays a song on its own bus, with gain, filter and tempo ---- */
#define DECKS 2
#define DECK_MAX 16384
typedef struct {
    SongEv ev[DECK_MAX];
    int n, i, on, cur, bpm, gain, filt;
    uint32_t next, end;
    uint64_t acc;
    float lp, hp_lp;
} Deck;
static Deck decks[DECKS];

void sb_deck_clear(int d) { if (d < 0 || d >= DECKS) return; decks[d].on = 0; decks[d].n = 0; decks[d].cur = -1; }
int sb_deck_add(int d, unsigned step, int slot, unsigned step_q16, int gain) {
    if (d < 0 || d >= DECKS) return 0;
    Deck *k = &decks[d];
    if (k->n >= DECK_MAX || slot < 0 || slot >= SLOTS) return 0;
    if (k->n && step < k->ev[k->n - 1].step) return 0;
    SongEv *e = &k->ev[k->n++];
    e->step = step; e->slot = (uint8_t)slot;
    e->step_q16 = step_q16 ? step_q16 : ONE_Q16;
    e->gain = (uint8_t)(gain < 0 ? 0 : (gain > 255 ? 255 : gain));
    return 1;
}
void sb_deck_set(int d, int gain_q8, int filt, int bpm) {
    if (d < 0 || d >= DECKS) return;
    decks[d].gain = gain_q8 < 0 ? 0 : (gain_q8 > 512 ? 512 : gain_q8);
    decks[d].filt = filt < -100 ? -100 : (filt > 100 ? 100 : filt);
    decks[d].bpm = bpm < 30 ? 30 : (bpm > 300 ? 300 : bpm);
}
void sb_deck_play(int d, int on, unsigned from_step, unsigned end_step) {
    if (d < 0 || d >= DECKS) return;
    Deck *k = &decks[d];
    if (on) {
        k->end = end_step; k->next = from_step; k->i = 0;
        while (k->i < k->n && k->ev[k->i].step < from_step) k->i++;
        k->acc = ~(uint64_t)0 >> 1; k->cur = -1; k->on = 1;
    } else {
        k->on = 0; k->cur = -1;
        for (int v = 0; v < VOICES; v++) if (voices[v].bus == d + 1) voices[v].active = 0;
    }
}
int sb_deck_pos(int d) {
    if (d < 0 || d >= DECKS || !decks[d].on) return -1;
    return decks[d].cur < 0 ? (int)decks[d].next : decks[d].cur;
}
static void deck_tick(int d) {
    Deck *k = &decks[d];
    uint64_t period_q16 = ((uint64_t)RATE * 15u << 16) / (unsigned)(k->bpm > 0 ? k->bpm : 120);
    k->acc += 65536u;
    if (k->acc < period_q16) return;
    k->acc = k->acc >= 2 * period_q16 ? 0 : k->acc - period_q16;
    uint32_t step = k->next++;
    if (step >= k->end) { k->on = 0; k->cur = -1; return; }
    k->cur = (int)step;
    while (k->i < k->n && k->ev[k->i].step <= step) {
        SongEv *e = &k->ev[k->i];
        if (e->step == step && slots[e->slot].data && slots[e->slot].len > 0) {
            int pick = pick_voice(e->slot, e->step_q16 == ONE_Q16);
            start_voice(pick, e->slot, e->step_q16);
            voices[pick].gain = e->gain + (e->gain >> 7);
            voices[pick].bus = d + 1;
        }
        k->i++;
    }
}
static int32_t deck_mix(int d, int32_t x) {
    Deck *k = &decks[d];
    float y = (float)x;
    if (k->filt < 0) {                                   /* turn left: low-pass, darker */
        float a = 1.0f - 0.97f * (float)(-k->filt) / 100.0f;
        k->lp += a * (y - k->lp);
        y = k->lp;
    } else if (k->filt > 0) {                            /* turn right: high-pass, thinner */
        float a = 0.003f + 0.25f * (float)k->filt / 100.0f;
        k->hp_lp += a * (y - k->hp_lp);
        y = y - k->hp_lp;
    } else {
        k->lp = y; k->hp_lp = 0.0f;
    }
    if (!(y > -1e7f && y < 1e7f)) { y = 0; k->lp = 0; k->hp_lp = 0; }
    return (int32_t)(y * (float)k->gain / 256.0f);
}

void sb_set_volume(int q8) { volume_q8 = q8 < 0 ? 0 : (q8 > 256 ? 256 : q8); }

int sb_active(void) {
    int n = 0;
    for (int v = 0; v < VOICES; v++) n += voices[v].active;
    return n;
}

/* position in samples of the newest voice playing this slot, or -1 */
int sb_voice_pos(int slot) {
    int pos = -1; unsigned best = 0;
    for (int v = 0; v < VOICES; v++)
        if (voices[v].active && voices[v].slot == slot && voices[v].age >= best) {
            best = voices[v].age; pos = (int)(voices[v].pos_q16 >> 16);
        }
    return pos;
}

/* steps (Q16) of the active voices, for showing sounding notes; returns how many */
int sb_voice_steps(unsigned *out, int max) {
    int n = 0;
    for (int v = 0; v < VOICES && n < max; v++)
        if (voices[v].active) out[n++] = voices[v].step_q16;
    return n;
}

int sb_scope(int16_t *out, int max) {
    int n = scope_len < max ? scope_len : max;
    memcpy(out, scope_buf, (size_t)n * sizeof(int16_t));
    return n;
}

unsigned sb_callbacks(void) { return callbacks; }

/* ---- pitch detection (YIN) ---------------------------------------------------------
   Returns the period of the slot's fundamental in 1/100 samples, or 0 if no clear pitch
   (drums, noise). Looks at a window shortly after the attack. Runs in the caller's thread. */
int sb_detect_period(int slot) {
    if (slot < 0 || slot >= SLOTS || !slots[slot].data) return 0;
    const int16_t *x = slots[slot].data;
    int len = slots[slot].len;
    const int W = 1024, min_lag = RATE / 1200, max_lag_full = RATE / 40;
    int start = len / 10;
    if (start > 2200) start = 2200;
    int max_lag = max_lag_full;
    if (start + W + max_lag >= len) { start = 0; max_lag = len - W - 1; }
    if (max_lag <= min_lag + 2) return 0;
    if (max_lag > max_lag_full) max_lag = max_lag_full;

    static double d[RATE / 40 + 2];
    double running = 0.0;
    d[0] = 1.0;
    int best = 0;
    for (int tau = 1; tau <= max_lag; tau++) {
        double sum = 0.0;
        for (int i = 0; i < W; i++) {
            double diff = (double)x[start + i] - (double)x[start + i + tau];
            sum += diff * diff;
        }
        running += sum;
        d[tau] = running > 0 ? sum * tau / running : 1.0;
    }
    for (int tau = min_lag; tau < max_lag; tau++) {
        if (d[tau] < 0.12) {
            while (tau + 1 < max_lag && d[tau + 1] < d[tau]) tau++;
            best = tau;
            break;
        }
    }
    if (!best) return 0;
    double a = d[best - 1], b = d[best], c = d[best + 1];
    double den = a - 2 * b + c;
    double shift = den != 0 ? 0.5 * (a - c) / den : 0.0;
    if (shift > 1 || shift < -1) shift = 0;
    return (int)((best + shift) * 100.0 + 0.5);
}

/* ---- metronome ------------------------------------------------------------------------ */
void sb_metro(int on, int bpm) {
    if (bpm < 30) bpm = 30;
    if (bpm > 300) bpm = 300;
    metro_bpm = bpm;
    if (on && !metro_on) { metro_clock = 0; metro_beat = 0; click_pos = -1; }
    metro_on = on ? 1 : 0;
}
int sb_metro_beat(void) { return metro_beat; }

static int click_sample(void) {
    /* short sine burst: 1760 Hz accent on beat 1, 1320 Hz otherwise, fast decay */
    static const int16_t sine[32] = {0, 6393, 12540, 18205, 23170, 27245, 30274, 32138, 32767, 32138,
        30274, 27245, 23170, 18205, 12540, 6393, 0, -6393, -12540, -18205, -23170, -27245, -30274,
        -32138, -32767, -32138, -30274, -27245, -23170, -18205, -12540, -6393};
    unsigned freq = click_accent ? 1760 : 1320;
    unsigned phase = (unsigned)(((uint64_t)click_pos * freq * 32u) / RATE) & 31u;
    int env = 256 - click_pos * 256 / CLICK_LEN;
    return (sine[phase] * env / 256) * (click_accent ? 9 : 6) / 16;
}

/* SDL_AudioCallback: mono signed 16-bit */
void sb_callback(void *userdata, uint8_t *stream, int len) {
    (void)userdata;
    int16_t *out = (int16_t *)stream;
    int n = len / 2;
    int vol = volume_q8;
    int peak = 0;
    if (fx_type != fx_prev_type) { fx_reset(); fx_prev_type = fx_type; }
    for (int i = 0; i < n; i++) {
        int32_t acc = 0, bus[DECKS + 1] = {0, 0, 0};
        if (seq_on) seq_tick();
        if (song_on) song_tick();
        for (int d = 0; d < DECKS; d++) if (decks[d].on) deck_tick(d);
        for (int v = 0; v < VOICES; v++) {
            Voice *vo = &voices[v];
            if (!vo->active) continue;
            const Slot *s = &slots[vo->slot];
            int idx = (int)(vo->pos_q16 >> 16);
            if (!s->data || idx >= s->len) { vo->active = 0; continue; }
            int smp;
            if (vo->step_q16 == ONE_Q16) {
                smp = s->data[idx];
            } else {
                /* 4-point cubic (Catmull-Rom): smoother than a straight line, so pitched notes hiss less */
                float t = (float)(vo->pos_q16 & 0xFFFF) * (1.0f / 65536.0f);
                float p0 = idx > 0 ? s->data[idx - 1] : s->data[idx];
                float p1 = s->data[idx];
                float p2 = idx + 1 < s->len ? s->data[idx + 1] : 0.0f;
                float p3 = idx + 2 < s->len ? s->data[idx + 2] : 0.0f;
                float c = p1 + 0.5f * t * (p2 - p0 + t * (2.0f * p0 - 5.0f * p1 + 4.0f * p2 - p3 + t * (3.0f * (p1 - p2) + p3 - p0)));
                smp = (int)c;
            }
            bus[vo->bus] += vo->gain == 256 ? smp : (smp * vo->gain) >> 8;
            vo->pos_q16 += vo->step_q16;
        }
        acc = bus[0];
        for (int d = 0; d < DECKS; d++) if (bus[d + 1] || decks[d].on) acc += deck_mix(d, bus[d + 1]);
        acc = (acc * vol) >> 8;
        if (fx_type != FX_OFF) {
            float yv = fx_process((float)acc / 32768.0f) * 32768.0f;
            if (!(yv > -1e6f && yv < 1e6f)) { yv = 0; fx_reset(); }   /* NaN or runaway: clear the effect */
            acc = (int32_t)(yv > 40000.0f ? 40000.0f : (yv < -40000.0f ? -40000.0f : yv));
        }
        if (clean_on) {
            float yv = clean_stage((float)acc / 32768.0f) * 32767.0f;
            acc = (int32_t)yv;
        }
        if (acc > 32767) acc = 32767;
        if (acc < -32768) acc = -32768;
        out[i] = (int16_t)acc;
        int a = acc < 0 ? -acc : acc;
        if (a > peak) peak = a;
    }
    last_peak = peak;
    /* the recording gets the music only, before the click is added */
    if (rec_on && rec_buf) {
        int room = rec_cap - rec_len;
        int k = n < room ? n : room;
        if (k > 0) { memcpy(rec_buf + rec_len, out, (size_t)k * sizeof(int16_t)); rec_len += k; }
        if (rec_len >= rec_cap) rec_on = 0;
    }
    int m = n < SCOPE ? n : SCOPE;
    memcpy(scope_buf, out, (size_t)m * sizeof(int16_t));
    scope_len = m;
    if (metro_on) {
        uint64_t period = (uint64_t)RATE * 60u / (unsigned)metro_bpm;
        for (int i = 0; i < n; i++) {
            if (metro_clock % period == 0) {
                click_accent = (metro_beat % 4) == 0;
                click_pos = 0;
                metro_beat++;
            }
            metro_clock++;
            if (click_pos >= 0) {
                int32_t s = out[i] + click_sample();
                if (s > 32767) s = 32767;
                if (s < -32768) s = -32768;
                out[i] = (int16_t)s;
                if (++click_pos >= CLICK_LEN) click_pos = -1;
            }
        }
    }
    callbacks++;
}
