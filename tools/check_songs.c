// Play every chart with the bot on every difficulty, without drawing.
// Built and run by tools/check_songs.sh. Prints one line per song/difficulty
// that does not finish in phase 4 (song won), then the total failures.
#include <stdio.h>
#include <stdlib.h>
#include "gh3.h"

#define BLIND 0x40000000u
#define STEP_US 16667

static int run(const uint8_t *charts, size_t charts_len, const uint8_t *art, size_t art_len,
               const uint8_t *qb, size_t qb_len, void *g, int song, int diff) {
    gh_init(g);
    gh_start(g, (uint32_t)song, (uint32_t)diff);
    int64_t us = 0;
    for (int frame = 0; frame < 60 * 900; frame++, us += STEP_US) {
        if (gh_stat(g, 0) == 1) {
            gh_audio_ready(g);
            us = (int64_t)gh_stat(g, 41) * 1000;
        }
        int ms = (int)(us / 1000);
        gh_tick(g, charts, charts_len, art, art_len, NULL, 0, NULL, 0, qb, qb_len, ms, STEP_US, IN_BOT | BLIND, 0, 0,
                IN_BOT | BLIND, 0, 0);
        gh_sfx_drain(g, gh_sfx_count(g));
        int phase = gh_stat(g, 0);
        if (phase == 4) return 0;
        if (phase == 5) {
            printf("song %d diff %d failed at %d ms\n", song, diff, ms);
            return 1;
        }
    }
    printf("song %d diff %d did not finish (phase %d, hits %d/%d)\n", song, diff, gh_stat(g, 0),
           gh_stat(g, 14), gh_stat(g, 15));
    return 1;
}

int main(int argc, char **argv) {
    size_t charts_len, art_len, qb_len;
    uint8_t *charts = slurp("assets/charts.bin", &charts_len);
    uint8_t *art = slurp("assets/art.bin", &art_len);
    uint8_t *qb = slurp("assets/qb.bin", &qb_len);
    if (!charts_len) {
        fprintf(stderr, "run from port/ after generating assets (charts.bin missing)\n");
        return 2;
    }
    if (argc < 4) {
        fprintf(stderr, "usage: check_songs FIRST LAST DIFFICULTY...\n");
        return 2;
    }
    int first = atoi(argv[1]), last = atoi(argv[2]);
    void *g = calloc(1, gh_size());
    if (!g) return 2;
    int failures = 0, runs = 0;
    for (int song = first; song <= last; song++) {
        for (int a = 3; a < argc; a++) {
            runs++;
            failures += run(charts, charts_len, art, art_len, qb, qb_len, g, song, atoi(argv[a]));
        }
    }
    printf("%d runs, %d failures\n", runs, failures);
    free(g);
    free(charts);
    free(art);
    free(qb);
    return failures != 0;
}
