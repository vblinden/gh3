// The Blood core (port/CONTRACT.md) and small file helpers.
#ifndef GH3_H
#define GH3_H
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

uint32_t gh_size(void);
void gh_init(void *g);
// Stage threads (native/stage_threads.h).
#define STAGE_WORDS 24
uint32_t gh_stage_inputs(const void *g, uint32_t *out, size_t len);
void gh_stage_supplied(void *g);
uint32_t gh_stage_draw(void *g, const uint32_t *inputs, size_t len, const uint8_t *stage, size_t stage_len,
                       const uint8_t *band, size_t band_len, uint32_t y0, uint32_t y1);
void gh_start(void *g, uint32_t song, uint32_t difficulty);
void gh_start_coop(void *g, uint32_t song, uint32_t d1, uint32_t d2, uint32_t part1, uint32_t part2);
void gh_set_venue(void *g, uint32_t venue);
uint32_t gh_tick(void *g, const uint8_t *charts, size_t charts_len, const uint8_t *art, size_t art_len,
                 const uint8_t *stage, size_t stage_len, const uint8_t *band, size_t band_len,
                 const uint8_t *qb, size_t qb_len,
                 int32_t song_ms, uint32_t dt_us, uint32_t input, uint32_t whammy, uint32_t tilt,
                 uint32_t input2, uint32_t whammy2, uint32_t tilt2);
void gh_audio_ready(void *g);
int32_t gh_stat(const void *g, uint32_t id);
uint32_t gh_sfx_count(const void *g);
uint32_t gh_sfx_id(const void *g, uint32_t i);
uint32_t gh_sfx_gain(const void *g, uint32_t i);
void gh_sfx_drain(void *g, uint32_t n);
// Persistence (docs/PERSISTENCE.md). Slices are passed as pointer + length.
uint32_t gh_save_size(const void *g);
uint32_t gh_save_write(const void *g, const uint8_t *qb, size_t qb_len, uint8_t *out, size_t out_len);
uint32_t gh_save_restore(void *g, const uint8_t *qb, size_t qb_len, const uint8_t *data, size_t data_len);
uint32_t gh_save_request(const void *g);
void gh_save_ack(void *g, uint32_t ok);
uint32_t gh_load_request(const void *g);
void gh_load_ack(void *g, uint32_t ok);
uint32_t gh_save_autosave(const void *g);

#define SCR_W 960
#define SCR_H 540
#define IN_BOT 0x80000000u

// A whole file, or an empty slice if it is not there yet.
static inline uint8_t *slurp(const char *path, size_t *len) {
    *len = 0;
    FILE *f = fopen(path, "rb");
    long n = 0;
    if (f && !fseek(f, 0, SEEK_END)) n = ftell(f);
    uint8_t *data = calloc(1, n > 0 ? (size_t)n : 1);
    if (f && n > 0 && !fseek(f, 0, SEEK_SET)) *len = fread(data, 1, (size_t)n, f);
    if (f) fclose(f);
    return data;
}

static inline void save_bmp(const char *path, const uint32_t *fb) {
    FILE *f = fopen(path, "wb");
    if (!f) { perror(path); return; }
    uint32_t size = SCR_W * SCR_H * 3, head[13] = {0};
    head[0] = 54 + size;
    head[2] = 54;
    head[3] = 40;
    head[4] = SCR_W;
    head[5] = SCR_H;
    head[6] = 1 | 24 << 16;
    head[8] = size;
    fwrite("BM", 1, 2, f);
    fwrite(head, 4, 13, f);
    for (int y = SCR_H - 1; y >= 0; y--) {
        uint8_t row[SCR_W * 3];
        for (int x = 0; x < SCR_W; x++) {
            uint32_t px = fb[y * SCR_W + x];
            row[x * 3] = px >> 16;
            row[x * 3 + 1] = px >> 8;
            row[x * 3 + 2] = px;
        }
        fwrite(row, 1, sizeof row, f);
    }
    fclose(f);
}

#endif
