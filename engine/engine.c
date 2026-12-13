/* Synthbox audio engine: a tiny mixer that runs inside SDL's audio thread.
   Python loads the samples and sends triggers; mixing never touches Python.

   Version 3: pitched playback (Q16 step with linear interpolation), pitch
   detection of a slot, and a sample-accurate metronome that is heard but
   never recorded. */
#include <stdint.h>
#include <string.h>

#define SLOTS 24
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

int sb_version(void) { return 3; }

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
    for (int i = 0; i < n; i++) {
        int32_t acc = 0;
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
