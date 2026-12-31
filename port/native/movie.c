#include "movie.h"
#include "gh3.h"
#include "movies_meta.h"
#define STBI_ONLY_JPEG
#define STBI_NO_STDIO
#include "stb_image.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define SCR_W_LOCAL 960
#define SCR_H_LOCAL 540

static uint8_t *mdata;
static size_t msize;
static int m_index = -1;
static int m_serial = -1;
static uint32_t m_frames, m_width, m_height, m_fps_num = 1, m_fps_den = 1;
static uint32_t m_last_frame = 0xffffffffu;
static uint8_t *m_rgba;

static uint16_t rd16(const uint8_t *p) { return (uint16_t)(p[0] | p[1] << 8); }
static uint32_t rd32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static void clear_loaded(void) {
    free(mdata);
    mdata = NULL;
    msize = 0;
    free(m_rgba);
    m_rgba = NULL;
    m_frames = m_width = m_height = 0;
    m_last_frame = 0xffffffffu;
}

static int load_movie(int index) {
    clear_loaded();
    m_index = index;
    if (!mdata && index >= 0 && index < MOVIE_COUNT) {
        char path[1200];
        const char *dir = getenv("GH3_MOVIES_DIR");
        if (!dir || !*dir) dir = "web/data/movies";
        snprintf(path, sizeof path, "%s/%s.ghm", dir, MOVIE_NAMES[index]);
        FILE *f = fopen(path, "rb");
        if (f) {
            fseek(f, 0, SEEK_END);
            long n = ftell(f);
            fseek(f, 0, SEEK_SET);
            if (n > 24) {
                uint8_t *d = malloc((size_t)n);
                if (d && fread(d, 1, (size_t)n, f) == (size_t)n) {
                    if (!memcmp(d, "GH3M", 4)) {
                        uint32_t frames = rd32(d + 12);
                        uint32_t off = rd32(d + 20);
                        if (frames > 0 && frames < 1000000u && off == 24u &&
                            (uint64_t)24 + (uint64_t)(frames + 1) * 4 <= (uint64_t)n) {
                            int ok = 1;
                            uint32_t prev = 0;
                            for (uint32_t i = 0; i <= frames; i++) {
                                uint32_t o = rd32(d + 24 + i * 4);
                                if (o > (uint32_t)n || o < prev) { ok = 0; break; }
                                prev = o;
                            }
                            if (ok) {
                                mdata = d;
                                msize = (size_t)n;
                                m_width = rd16(d + 4);
                                m_height = rd16(d + 6);
                                m_fps_num = rd16(d + 8);
                                m_fps_den = rd16(d + 10);
                                m_frames = frames;
                                if (m_width && m_height && m_fps_num && m_fps_den) {
                                    fclose(f);
                                    return 1;
                                }
                                clear_loaded();
                                fclose(f);
                                return 0;
                            }
                        }
                    }
                }
                free(d);
            }
            fclose(f);
        }
    }
    return 0;
}

static void fill_black(uint32_t *fb) {
    for (int i = 0; i < SCR_W_LOCAL * SCR_H_LOCAL; i++) fb[i] = 0xff000000u;
}

// Bilinear scale of the decoded RGBA frame to 960x540 (the movie's 4:3 frame
// fills the logical 16:9 framebuffer; the host's 4:3 presentation squeezes it
// back to 4:3, and widescreen fills it).
static void scale_to_fb(const uint8_t *src, uint32_t sw, uint32_t sh, uint32_t *fb) {
    if (!src || sw == 0 || sh == 0) { fill_black(fb); return; }
    for (int y = 0; y < SCR_H_LOCAL; y++) {
        float fy = ((float)y + 0.5f) * (float)sh / (float)SCR_H_LOCAL - 0.5f;
        int y0 = (int)floorf(fy);
        float wy = fy - (float)y0;
        if (y0 < 0) { y0 = 0; wy = 0; }
        int y1 = y0 + 1;
        if (y1 >= (int)sh) { y1 = (int)sh - 1; wy = 0; }
        const uint8_t *r0 = src + (size_t)y0 * sw * 4;
        const uint8_t *r1 = src + (size_t)y1 * sw * 4;
        uint32_t *out = fb + (size_t)y * SCR_W_LOCAL;
        for (int x = 0; x < SCR_W_LOCAL; x++) {
            float fx = ((float)x + 0.5f) * (float)sw / (float)SCR_W_LOCAL - 0.5f;
            int x0 = (int)floorf(fx);
            float wx = fx - (float)x0;
            if (x0 < 0) { x0 = 0; wx = 0; }
            int x1 = x0 + 1;
            if (x1 >= (int)sw) { x1 = (int)sw - 1; wx = 0; }
            const uint8_t *p00 = r0 + (size_t)x0 * 4, *p01 = r0 + (size_t)x1 * 4;
            const uint8_t *p10 = r1 + (size_t)x0 * 4, *p11 = r1 + (size_t)x1 * 4;
            float w00 = (1 - wx) * (1 - wy), w01 = wx * (1 - wy), w10 = (1 - wx) * wy, w11 = wx * wy;
            uint32_t r = (uint32_t)(p00[0] * w00 + p01[0] * w01 + p10[0] * w10 + p11[0] * w11);
            uint32_t g = (uint32_t)(p00[1] * w00 + p01[1] * w01 + p10[1] * w10 + p11[1] * w11);
            uint32_t b = (uint32_t)(p00[2] * w00 + p01[2] * w01 + p10[2] * w10 + p11[2] * w11);
            out[x] = 0xff000000u | (b << 16) | (g << 8) | r;
        }
    }
}

int movie_render(void *g, uint32_t *fb) {
    int active = gh_stat(g, 27);
    if (!active) return 0;
    int index = gh_stat(g, 28);
    int time_ms = gh_stat(g, 29);
    int serial = gh_stat(g, 31);
    if (index != m_index || serial != m_serial) {
        if (index != m_index || !mdata) {
            if (!load_movie(index)) m_index = index;
        }
        m_serial = serial;
        m_last_frame = 0xffffffffu;
    }
    if (!mdata || index < 0 || index >= MOVIE_COUNT) {
        fill_black(fb);
        return 1;
    }
    if (time_ms < 0) time_ms = 0;
    uint64_t frame = (uint64_t)time_ms * m_fps_num / ((uint64_t)1000 * m_fps_den);
    if (frame >= m_frames) frame = m_frames - 1;
    if ((uint32_t)frame != m_last_frame) {
        uint32_t off0 = rd32(mdata + 24 + (size_t)frame * 4);
        uint32_t off1 = rd32(mdata + 24 + ((size_t)frame + 1) * 4);
        if (off1 > off0 && off1 <= msize) {
            int w = 0, h = 0, comp = 0;
            uint8_t *rgba = stbi_load_from_memory(mdata + off0, (int)(off1 - off0), &w, &h, &comp, 4);
            if (rgba) {
                free(m_rgba);
                m_rgba = rgba;
                m_last_frame = (uint32_t)frame;
                // JPEG dimensions should match the header; use the actual ones.
                m_width = (uint32_t)w;
                m_height = (uint32_t)h;
            } else {
                m_last_frame = 0xffffffffu;
            }
        }
    }
    if (m_rgba && m_last_frame != 0xffffffffu) scale_to_fb(m_rgba, m_width, m_height, fb);
    else fill_black(fb);
    return 1;
}
