// The native app. Run from port/. Test helpers: GH3_SCRIPT="frame:KEY,...",
// GH3_SONG (index or id), GH3_DIFF (0..3), GH3_BOT=1, GH3_SHOT_FRAME with
// GH3_SHOT (BMP, then quit), GH3_QUIT_FRAME, GH3_PERF=1.
#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <math.h>
#include <string.h>
#include "audio.h"
#include "gh3.h"
#include "host.h"
#include "movie.h"
#include "stage_threads.h"

static double now_ms(void) {
    return (double)SDL_GetPerformanceCounter() * 1000.0 / (double)SDL_GetPerformanceFrequency();
}

static int env_int(const char *name, int fallback) {
    const char *s = getenv(name);
    return s && *s ? atoi(s) : fallback;
}

static const char *save_path(void) {
    const char *p = getenv("GH3_SAVE");
    return p && *p ? p : "gh3_save.bin";
}

static int write_save(void *g, const uint8_t *qb, size_t qb_len) {
    uint32_t sz = gh_save_size(g);
    if (sz == 0) return 0;
    uint8_t *buf = malloc(sz);
    if (!buf) return 0;
    uint32_t n = gh_save_write(g, qb, qb_len, buf, sz);
    int ok = 0;
    if (n > 0) {
        FILE *f = fopen(save_path(), "wb");
        if (f) {
            ok = fwrite(buf, 1, n, f) == n;
            if (fclose(f) != 0) ok = 0;
        }
    }
    free(buf);
    return ok;
}

// Start, stop and load the sound as the game asks. web/main.js: sync().
static void sync_audio(void *g) {
    static int readied, loaded = -1;
    int phase = gh_stat(g, 0), song = gh_stat(g, 1), start_pos = gh_stat(g, 41);
    int coop = gh_stat(g, 32) == 1;
    int key = song * 2 + coop;
    audio_preview(gh_stat(g, 16) - 1);
    if (phase != 1) readied = 0;
    else if (!readied) {
        audio_run(0);
        if (audio_load(song, coop)) {
            loaded = key;
            audio_rewind(start_pos);
            gh_audio_ready(g);
            readied = 1;
        }
    }
    audio_gains(gh_stat(g, 9), gh_stat(g, 10), gh_stat(g, 11), gh_stat(g, 12));
    audio_stereo(gh_stat(g, 18));
    audio_preview_gain(gh_stat(g, 25) / 1000.0f);
    audio_menu(gh_stat(g, 19), gh_stat(g, 20) / 1000.0f);
    audio_run(gh_stat(g, 2) && loaded == key);
    uint32_t n = gh_sfx_count(g);
    for (uint32_t i = 0; i < n; i++) audio_sfx(gh_sfx_id(g, i), gh_sfx_gain(g, i) / 1000.0f);
    gh_sfx_drain(g, n);
    audio_movie(gh_stat(g, 28), gh_stat(g, 27), gh_stat(g, 30), gh_stat(g, 29), gh_stat(g, 31));
}

typedef struct { double sum, max; int n; } Stat;

static void note(Stat *s, double v) {
    s->sum += v;
    s->n++;
    if (v > s->max) s->max = v;
}

static void report(const char *name, Stat s) {
    if (s.n) fprintf(stderr, "%s: avg %.2f ms, max %.2f ms (%d frames)\n", name, s.sum / s.n, s.max, s.n);
}

int main(void) {
    if (!host_init()) return 1;
    audio_init("web/data");
    void *g = calloc(1, gh_size());
    size_t charts_len, art_len, stage_len, band_len, qb_len;
    uint8_t *charts = slurp("assets/charts.bin", &charts_len), *art = slurp("assets/art.bin", &art_len);
    uint8_t *stage = slurp("assets/stage.bin", &stage_len), *band = slurp("assets/band.bin", &band_len);
    uint8_t *qb = slurp("assets/qb.bin", &qb_len);
    gh_init(g);
    size_t boot_save_len = 0;
    uint8_t *boot_save = slurp(save_path(), &boot_save_len);
    int boot_pending = boot_save_len > 0;
    const char *song = getenv("GH3_SONG");
    if (song) {
        int index = audio_song_index(song);
        gh_start(g, index >= 0 ? (uint32_t)index : (uint32_t)atoi(song), (uint32_t)env_int("GH3_DIFF", 3));
    }
    stage_threads_start(stage, stage_len, band, band_len);
    int bot = env_int("GH3_BOT", 0), perf = env_int("GH3_PERF", 0);
    int shot = env_int("GH3_SHOT_FRAME", 0), quit_at = env_int("GH3_QUIT_FRAME", 0);
    Stat tick = {0}, frame_time = {0}, preview_frame = {0}, clock_error = {0};
    double last = now_ms();
    int last_song_ms = 0, was_running = 0, last_preview = 0;

    for (int frame = 1;; frame++) {
        Input in = host_input(gh_stat(g, 0), frame);
        if (in.quit) break;
        double now = now_ms(), dt = now - last;
        last = now;
        int song_ms = audio_clock_ms();
        // Clock error: how far the song time moved against real time since the last frame.
        int is_running = gh_stat(g, 2);
        if (perf && is_running && was_running > 2) note(&clock_error, fabs((song_ms - last_song_ms) - dt));
        was_running = is_running ? was_running + 1 : 0;
        last_song_ms = song_ms;
        stage_supply(g);
        gh_tick(g, charts, charts_len, art, art_len, stage, stage_len, band, band_len, qb, qb_len,
                song_ms, (uint32_t)(fmin(dt, 100.0) * 1000.0), in.bits | (bot ? IN_BOT : 0), in.whammy, in.tilt,
                in.bits2 | (bot ? IN_BOT : 0), in.whammy2, in.tilt2);
        double ticked = now_ms();
        stage_request(g);
        if (boot_pending) {
            uint32_t rc = gh_save_restore(g, qb, qb_len, boot_save, boot_save_len);
            if (rc != 2) { free(boot_save); boot_save = NULL; boot_pending = 0; }
        }
        // gh_save_request/gh_load_request only rise during the PS2 dialog's
        // SAVING.../LOADING... screen; the ack is recorded while the dialog
        // keeps that screen up for its display time (docs/PERSISTENCE.md).
        if (gh_save_request(g)) gh_save_ack(g, write_save(g, qb, qb_len) ? 1u : 0u);
        if (gh_load_request(g)) {
            size_t len = 0;
            uint8_t *d = slurp(save_path(), &len);
            int ok = 0;
            if (len > 0) ok = gh_save_restore(g, qb, qb_len, d, len) == 0;
            free(d);
            gh_load_ack(g, ok ? 1u : 0u);
        }
        movie_render(g, (uint32_t *)g);
        int preview = gh_stat(g, 16);
        sync_audio(g);
        double synced = now_ms();
        if (perf && frame > 1) {
            note(&tick, ticked - now);
            note(&frame_time, dt);
            // Time the sound took away from a frame in which the preview changed.
            if (preview != last_preview) note(&preview_frame, synced - ticked);
        }
        last_preview = preview;
        if (shot && frame == shot && getenv("GH3_SHOT")) save_bmp(getenv("GH3_SHOT"), g);
        if ((shot && frame >= shot) || (quit_at && frame >= quit_at)) break;
        host_present(g, gh_stat(g, 21) != 0);
    }
    if (perf) {
        fprintf(stderr, "phase %d, song time %d ms\n", (int)gh_stat(g, 0), audio_clock_ms());
        report("tick", tick);
        report("frame", frame_time);
        report("preview switch", preview_frame);
        report("song clock error", clock_error);
    }
    if (gh_save_autosave(g) && gh_save_size(g) > 0) write_save(g, qb, qb_len);
    if (boot_save) free(boot_save);
    stage_threads_stop();
    audio_shutdown();
    host_shutdown();
    free(charts);
    free(art);
    free(stage);
    free(band);
    free(qb);
    free(g);
    return 0;
}
