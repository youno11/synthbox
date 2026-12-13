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
   Version 7: sequencer length 1..64 steps, 64-bit step masks. */
#include <math.h>
#include <stdint.h>
#include <string.h>

#define SLOTS 32               /* 24 pads, slot 24 is the library preview, the rest spare */
#define VOICES 8
#define SCOPE 512
#define RATE 22050
#define ONE_Q16 65536u

typedef struct { const int16_t *data; int len; } Slot;
typedef struct { int slot; uint64_t pos_q16; uint32_t step_q16; int active; unsigned age; } Voice;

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

int sb_version(void) { return 7; }

/* ---- master effect ------------------------------------------------------------------- */
enum { FX_OFF, FX_LOFI, FX_VINYL, FX_CASSETTE, FX_FILTER, FX_DELAY, FX_REVERB, FX_COUNT };
static volatile int fx_type = FX_OFF, fx_c1 = 50, fx_c2 = 50, fx_bpm = 120;
static int fx_prev_type = -1;
static uint32_t rng = 0x12345678u;
static float lp1, lp2, hp_x, hp_y, hold_val, crackle, svf_low, svf_band, tone_lp;
static int hold_count;
#define DLY_MAX (RATE * 2)
static float dly[DLY_MAX];
static int dly_w;
static float wob_phase, flut_phase;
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
        y += crackle + frand() * 0.004f * b;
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
    if (pick < 0) {                                /* steal the oldest */
        unsigned oldest = 0xFFFFFFFFu; pick = 0;
        for (int v = 0; v < VOICES; v++)
            if (voices[v].age < oldest) { oldest = voices[v].age; pick = v; }
    }
    return pick;
}

static void start_voice(int pick, int slot, uint32_t step) {
    voices[pick].slot = slot;
    voices[pick].pos_q16 = 0;
    voices[pick].step_q16 = step;
    voices[pick].age = ++age_counter;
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
        int32_t acc = 0;
        if (seq_on) seq_tick();
        for (int v = 0; v < VOICES; v++) {
            Voice *vo = &voices[v];
            if (!vo->active) continue;
            const Slot *s = &slots[vo->slot];
            int idx = (int)(vo->pos_q16 >> 16);
            if (!s->data || idx >= s->len) { vo->active = 0; continue; }
            if (vo->step_q16 == ONE_Q16) {
                acc += s->data[idx];
            } else {
                int frac = (int)(vo->pos_q16 & 0xFFFF);
                int a = s->data[idx];
                int b = idx + 1 < s->len ? s->data[idx + 1] : 0;
                acc += a + (int)(((int64_t)(b - a) * frac) >> 16);
            }
            vo->pos_q16 += vo->step_q16;
        }
        acc = (acc * vol) >> 8;
        if (fx_type != FX_OFF) {
            float yv = fx_process((float)acc / 32768.0f) * 32768.0f;
            if (!(yv > -1e6f && yv < 1e6f)) { yv = 0; fx_reset(); }   /* NaN or runaway: clear the effect */
            acc = (int32_t)(yv > 40000.0f ? 40000.0f : (yv < -40000.0f ? -40000.0f : yv));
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
