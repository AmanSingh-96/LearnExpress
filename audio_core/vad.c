/* vad.c: the LearnExpress speech detector (VAD = voice activity detector).
 *
 * Answers two questions for every 20 ms of microphone audio: is someone speaking,
 * and how loud is the room. The app uses it to stop recording when the student has
 * finished, to warn about noise, and to cut silence before audio is sent anywhere.
 *
 * Integers only: no floats, no malloc, no C library. So this one file runs
 *   - in the browser, compiled to WebAssembly (static/wasm/vad.wasm)
 *   - on a laptop or a Raspberry Pi, as normal C
 *   - on a small microcontroller, because it needs no FPU and 60 bytes of state
 *
 * audio_core/golden.py does the same steps in Python. The tests run both on the same
 * audio and every output of every frame must be identical (bit-exact).
 *
 * Input: 16 kHz, 16-bit, mono, 320 samples (20 ms) at a time.
 * All decibel values are "Q8": 256 means 1 dB, so -12800 means -50 dB.
 */
#include <stdint.h>

#define FRAME          320            /* samples in 20 ms at 16 kHz */
#define DB(x)          ((int32_t)((x) * 256))
#define SILENCE        DB(-100)       /* level reported for digital silence */
#define START_ABOVE    DB(8)          /* this far above the room noise: speech may be starting */
#define STAY_ABOVE     DB(4)          /* still this far above it: speech goes on */
#define MIN_SPEECH     DB(-55)        /* quieter than this is never speech */
#define NEAR           DB(17)         /* the student is the loudest voice: ignore anything this far below them */
#define UP             230            /* 0.9 dB up when louder, 0.1 dB down when quieter: this settles */
#define DOWN           26             /* where 1 frame in 10 is louder, and one knock barely moves it */
#define FORGET         3              /* 0.6 dB a second while nobody speaks */
#define FLOOR_BIAS     DB(2)          /* the quietest frame is a little below the average noise */
#define START_FRAMES   3              /* 60 ms in a row, so a mouse click is not speech */
#define HANGOVER       15             /* 300 ms, so gaps between words don't end the speech */
#define BUCKETS        4              /* noise floor = quietest frame in the last 3 to 4 seconds */
#define BUCKET_FRAMES  50             /* one bucket is 1 second */

typedef struct {
    int32_t last_x, last_y;           /* DC blocker memory */
    int32_t minimum[BUCKETS];         /* quietest level in each of the last seconds */
    int32_t bucket, in_bucket;
    int32_t level, floor;             /* Q8 dB */
    int32_t own;                      /* how loud the student is: louder than 90% of their frames */
    int32_t run;                      /* loud frames in a row, while silent */
    int32_t hang;                     /* frames left before speech ends */
    int32_t speaking;
    int32_t clipped;                  /* samples at full scale in this frame */
} vad_t;

/* 256 * log2(v) for v >= 1. Shift v into 256..511, count the shifts (whole part), then
 * use log2(1 + f) = f + 0.343 f (1 - f) for the fraction. Largest error: about 0.03 dB. */
static int32_t log2_q8(uint64_t v)
{
    int32_t shifts = 0, f;
    while (v >= 512) { v >>= 1; shifts++; }
    while (v < 256)  { v <<= 1; shifts--; }
    f = (int32_t)v - 256;
    return ((shifts + 8) << 8) + f + ((f * (256 - f) * 88) >> 16);
}

void vad_init(vad_t *s)
{
    int i;
    s->last_x = s->last_y = 0;
    for (i = 0; i < BUCKETS; i++) s->minimum[i] = 0;    /* 0 dB: "nothing quiet heard yet" */
    s->bucket = s->in_bucket = 0;
    s->level = s->floor = s->own = SILENCE;
    s->run = s->hang = s->speaking = s->clipped = 0;
}

/* One frame in, 1 if someone is speaking, else 0. */
int32_t vad_frame(vad_t *s, const int16_t *pcm)
{
    uint64_t energy = 0;
    int32_t x, y, i, above, near;

    /* 1. DC blocker: y[n] = x[n] - x[n-1] + (31/32) y[n-1]. A high-pass filter at about 80 Hz
     *    that removes the microphone's constant offset and low rumble before measuring energy. */
    s->clipped = 0;
    for (i = 0; i < FRAME; i++) {
        x = pcm[i];
        if (x >= 32700 || x <= -32700) s->clipped++;
        y = x - s->last_x + s->last_y - (s->last_y >> 5);
        s->last_x = x;
        s->last_y = y;
        energy += (uint64_t)((int64_t)y * y);
    }

    /* 2. Level in dB below full scale: 10 log10(energy / 320 / 2^30)
     *    = 3.0103 (log2(energy) - log2(320) - 30). In Q8: log2(320) is 2130, 3.0103 is 771. */
    s->level = energy ? ((log2_q8(energy) - 2130 - 30 * 256) * 771) >> 8 : SILENCE;
    if (s->level < SILENCE) s->level = SILENCE;

    /* 3. Noise floor: the quietest frame of the last few seconds (minimum statistics).
     *    Even fast speech has tiny gaps, and in a gap only the room is heard. Pure zeros are
     *    a microphone that is still starting up; they say nothing about the room. */
    if (energy) {
        if (s->in_bucket == 0 || s->level < s->minimum[s->bucket]) s->minimum[s->bucket] = s->level;
        if (++s->in_bucket == BUCKET_FRAMES) {
            s->in_bucket = 0;
            s->bucket = (s->bucket + 1) % BUCKETS;
        }
    }
    s->floor = s->minimum[0];
    for (i = 1; i < BUCKETS; i++)
        if (s->minimum[i] < s->floor) s->floor = s->minimum[i];
    s->floor += FLOOR_BIAS;

    /* 4. Is this the student? The mic is close to them, so voices far below their own level
     *    are other people in the room. */
    if (!s->speaking) s->own -= FORGET;
    else s->own += s->level > s->own ? UP : -DOWN;
    near = s->level > MIN_SPEECH && s->level > s->own - NEAR;

    /* 5. Decision. Two thresholds (hysteresis) stop it from flickering on and off. */
    above = s->level - s->floor;
    if (s->speaking) {
        if (above > STAY_ABOVE && near) s->hang = HANGOVER;
        else if (--s->hang <= 0) { s->speaking = 0; s->run = 0; }
    } else {
        s->run = (above > START_ABOVE && near) ? s->run + 1 : 0;
        if (s->run >= START_FRAMES) {
            s->speaking = 1;
            s->hang = HANGOVER;
            if (s->own < s->floor) s->own = s->floor;
        }
    }
    return s->speaking;
}

/* ---- A single ready-made detector, so JavaScript and ctypes need no struct code ---- */

static vad_t   one;
static int16_t frame[FRAME];

int16_t *vad_buffer(void)     { return frame; }                 /* write 320 samples here */
void     vad_reset(void)      { vad_init(&one); }
int32_t  vad_step(void)       { return vad_frame(&one, frame); } /* then call this */
int32_t  vad_level_q8(void)   { return one.level; }
int32_t  vad_floor_q8(void)   { return one.floor; }
int32_t  vad_clipped(void)    { return one.clipped; }
int32_t  vad_state_bytes(void){ return (int32_t)sizeof(vad_t); }
