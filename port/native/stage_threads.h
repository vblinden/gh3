// Draws the 3D stage of a song on worker threads, as web/stage_worker.js does:
// the main thread only draws the highway and HUD on top of the newest finished
// picture, which is one frame behind. Each worker has its own core state and
// draws its share of the rows. Without a picture the core draws the stage
// itself. After ../gh2-decomp/port/native/stage_threads.h.
#ifndef GH3_STAGE_THREADS_H
#define GH3_STAGE_THREADS_H

#include <SDL.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "gh3.h"

#define STAGE_WORKERS 3

typedef struct {
    SDL_Thread *thread;
    SDL_sem *go;
    void *g;
    uint32_t y0, y1, ok;
    double ms;
} StageWorker;

static struct {
    int on, quit;
    SDL_atomic_t busy;
    StageWorker w[STAGE_WORKERS];
    uint32_t inputs[STAGE_WORDS];
    uint32_t edges[STAGE_WORKERS + 1];
    int asked;                 // a picture was asked for and not yet taken
    uint32_t *picture;         // the newest finished picture
    uint32_t song;             // its song
    int have;
    const uint8_t *stage, *band;
    size_t stage_len, band_len;
} g_st;

static double stage_now(void) {
    return (double)SDL_GetPerformanceCounter() * 1000.0 / (double)SDL_GetPerformanceFrequency();
}

static int stage_worker(void *arg) {
    StageWorker *w = (StageWorker *)arg;
    for (;;) {
        SDL_SemWait(w->go);
        if (g_st.quit) return 0;
        double began = stage_now();
        w->ok = gh_stage_draw(w->g, g_st.inputs, STAGE_WORDS, g_st.stage, g_st.stage_len,
                              g_st.band, g_st.band_len, w->y0, w->y1);
        w->ms = stage_now() - began;
        SDL_AtomicAdd(&g_st.busy, -1);
    }
}

static void stage_threads_stop(void) {
    g_st.quit = 1;
    for (int i = 0; i < STAGE_WORKERS; i++) {
        StageWorker *w = &g_st.w[i];
        if (w->thread) { SDL_SemPost(w->go); SDL_WaitThread(w->thread, NULL); }
        if (w->go) SDL_DestroySemaphore(w->go);
        free(w->g);
    }
    free(g_st.picture);
    memset(&g_st, 0, sizeof(g_st));
}

// `stage` and `band` must outlive the threads. GH3_STAGE_THREADS=0 turns them
// off; with GH3_SHOT they are off unless it is set.
static void stage_threads_start(const uint8_t *stage, size_t stage_len,
                                const uint8_t *band, size_t band_len) {
    const char *env = getenv("GH3_STAGE_THREADS");
    if (env ? !strcmp(env, "0") : getenv("GH3_SHOT") != NULL) return;
    if (SDL_GetCPUCount() < 4) return;
    g_st.stage = stage;
    g_st.stage_len = stage_len;
    g_st.band = band;
    g_st.band_len = band_len;
    for (int i = 0; i <= STAGE_WORKERS; i++) g_st.edges[i] = SCR_H * i / STAGE_WORKERS;
    g_st.picture = (uint32_t *)malloc(SCR_W * SCR_H * 4);
    int ok = g_st.picture != NULL;
    for (int i = 0; ok && i < STAGE_WORKERS; i++) {
        StageWorker *w = &g_st.w[i];
        w->g = calloc(1, gh_size());
        w->go = SDL_CreateSemaphore(0);
        if (!w->g || !w->go) { ok = 0; break; }
        gh_init(w->g);
        w->thread = SDL_CreateThreadWithStackSize(stage_worker, "stage", 8u << 20, w);
        if (!w->thread) ok = 0;
    }
    if (!ok) { stage_threads_stop(); return; }
    g_st.on = 1;
}

// Move the row boundaries towards equal drawing time.
static void stage_balance(void) {
    double share = 0.0, before = 0.0;
    uint32_t next[STAGE_WORKERS + 1];
    for (int i = 0; i < STAGE_WORKERS; i++) share += g_st.w[i].ms / STAGE_WORKERS;
    memcpy(next, g_st.edges, sizeof(next));
    for (int k = 1, band = 0; k < STAGE_WORKERS; k++) {
        while (band < STAGE_WORKERS - 1 && before + g_st.w[band].ms < share * k) before += g_st.w[band++].ms;
        double part = (share * k - before) / (g_st.w[band].ms > 0.01 ? g_st.w[band].ms : 0.01);
        double ideal = g_st.edges[band] + (double)(g_st.edges[band + 1] - g_st.edges[band]) * (part < 1.0 ? part : 1.0);
        double at = g_st.edges[k] + (ideal - g_st.edges[k]) * 0.3 + 0.5;
        double lo = next[k - 1] + 24, hi = SCR_H - 24 * (STAGE_WORKERS - k);
        next[k] = (uint32_t)(at < lo ? lo : at > hi ? hi : at);
    }
    memcpy(g_st.edges, next, sizeof(next));
}

// Before a tick: hand the core the newest finished stage picture.
static void stage_supply(void *g) {
    if (!g_st.on) return;
    if (g_st.asked && SDL_AtomicGet(&g_st.busy) == 0) {
        g_st.asked = 0;
        g_st.have = 1;
        for (int i = 0; i < STAGE_WORKERS; i++) {
            StageWorker *w = &g_st.w[i];
            if (!w->ok) { g_st.have = 0; continue; }
            memcpy(g_st.picture + w->y0 * SCR_W, (uint32_t *)w->g + w->y0 * SCR_W,
                   (size_t)(w->y1 - w->y0) * SCR_W * 4);
        }
        g_st.song = g_st.inputs[0];
        stage_balance();
    }
    uint32_t now[STAGE_WORDS];
    if (!gh_stage_inputs(g, now, STAGE_WORDS) || (g_st.have && now[0] != g_st.song)) g_st.have = 0;
    else if (g_st.have) {
        memcpy(g, g_st.picture, SCR_W * SCR_H * 4);
        gh_stage_supplied(g);
    }
}

// After a tick: ask for the next picture once the last one is finished.
static void stage_request(void *g) {
    if (!g_st.on || g_st.asked) return;
    if (!gh_stage_inputs(g, g_st.inputs, STAGE_WORDS)) return;
    g_st.asked = 1;
    SDL_AtomicSet(&g_st.busy, STAGE_WORKERS);
    for (int i = 0; i < STAGE_WORKERS; i++) {
        g_st.w[i].y0 = g_st.edges[i];
        g_st.w[i].y1 = g_st.edges[i + 1];
        SDL_SemPost(g_st.w[i].go);
    }
}

#endif
