/* Synthbox audio engine: a tiny mixer that runs inside SDL's audio thread.
   Python loads the samples and sends triggers; mixing never touches Python. */
#include <stdint.h>
#include <string.h>

#define SLOTS 24
#define VOICES 8
#define SCOPE 512

typedef struct { const int16_t *data; int len; } Slot;
typedef struct { int slot; int pos; int active; unsigned age; } Voice;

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

int sb_version(void) { return 2; }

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

void sb_trigger(int slot) {
    if (slot < 0 || slot >= SLOTS || !slots[slot].data || slots[slot].len <= 0) return;
    int pick = -1;
    for (int v = 0; v < VOICES; v++)               /* retrigger the same pad */
        if (voices[v].active && voices[v].slot == slot) { pick = v; break; }
    if (pick < 0)
        for (int v = 0; v < VOICES; v++)           /* free voice */
            if (!voices[v].active) { pick = v; break; }
    if (pick < 0) {                                /* steal the oldest */
        unsigned oldest = 0xFFFFFFFFu; pick = 0;
        for (int v = 0; v < VOICES; v++)
            if (voices[v].age < oldest) { oldest = voices[v].age; pick = v; }
    }
    voices[pick].slot = slot;
    voices[pick].pos = 0;
    voices[pick].age = ++age_counter;
    voices[pick].active = 1;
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
        if (voices[v].active && voices[v].slot == slot && voices[v].age >= best) { best = voices[v].age; pos = voices[v].pos; }
    return pos;
}

int sb_scope(int16_t *out, int max) {
    int n = scope_len < max ? scope_len : max;
    memcpy(out, scope_buf, (size_t)n * sizeof(int16_t));
    return n;
}

unsigned sb_callbacks(void) { return callbacks; }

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
            if (vo->pos >= s->len || !s->data) { vo->active = 0; continue; }
            acc += s->data[vo->pos++];
        }
        acc = (acc * vol) >> 8;
        if (acc > 32767) acc = 32767;
        if (acc < -32768) acc = -32768;
        out[i] = (int16_t)acc;
        int a = acc < 0 ? -acc : acc;
        if (a > peak) peak = a;
    }
    last_peak = peak;
    if (rec_on && rec_buf) {
        int room = rec_cap - rec_len;
        int k = n < room ? n : room;
        if (k > 0) { memcpy(rec_buf + rec_len, out, (size_t)k * sizeof(int16_t)); rec_len += k; }
        if (rec_len >= rec_cap) rec_on = 0;
    }
    int m = n < SCOPE ? n : SCOPE;
    memcpy(scope_buf, out, (size_t)m * sizeof(int16_t));
    scope_len = m;
    callbacks++;
}
