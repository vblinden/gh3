// Frames at chosen song times, without window or sound, on a fixed clock.
// capture [-s song] [-d diff] [-o dir] [-t ms,ms,...]   (run from port/)
// capture -m [-o dir] [-f frame,...] [-i "frame:KEY,..."]  (menus at 60 Hz)
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gh3.h"
#include "movie.h"

#define STEP_US 16667

// GH3_SCRIPT syntax: frame:KEY, or frame:KEY*hold frames held.
static const char *cap_save_path(void) {
    const char *p = getenv("GH3_SAVE");
    return p && *p ? p : "gh3_save.bin";
}

static int cap_write_save(void *g, const uint8_t *qb, size_t qb_len) {
    uint32_t sz = gh_save_size(g);
    if (sz == 0) return 0;
    uint8_t *buf = malloc(sz);
    if (!buf) return 0;
    uint32_t n = gh_save_write(g, qb, qb_len, buf, sz);
    int ok = 0;
    if (n > 0) {
        FILE *f = fopen(cap_save_path(), "wb");
        if (f) {
            ok = fwrite(buf, 1, n, f) == n;
            if (fclose(f) != 0) ok = 0;
        }
    }
    free(buf);
    return ok;
}

static void cap_sync_save(void *g, const uint8_t *qb, size_t qb_len,
                          uint8_t **boot, size_t *boot_len) {
    if (*boot) {
        uint32_t rc = gh_save_restore(g, qb, qb_len, *boot, *boot_len);
        if (rc != 2) { free(*boot); *boot = NULL; *boot_len = 0; }
    }
    // The game raises these requests during the SAVING.../LOADING... dialog
    // screen and keeps it visible while the ack is pending (docs/PERSISTENCE.md).
    if (gh_save_request(g)) gh_save_ack(g, cap_write_save(g, qb, qb_len) ? 1u : 0u);
    if (gh_load_request(g)) {
        size_t len = 0;
        uint8_t *d = slurp(cap_save_path(), &len);
        int ok = 0;
        if (len > 0) ok = gh_save_restore(g, qb, qb_len, d, len) == 0;
        free(d);
        gh_load_ack(g, ok ? 1u : 0u);
    }
}

static uint32_t scripted(int frame, const char *s) {
    uint32_t bits = 0;
    while (s && *s) {
        int at = 0, len = 0, hold = 2;
        char name[16];
        if (sscanf(s, "%d:%15[A-Z]%n", &at, name, &len) == 2) {
            if (s[len] == '*') hold = atoi(s + len + 1);
            if (frame >= at && frame < at + hold) {
                if (!strcmp(name, "UP")) bits |= 1u << 9;
                else if (!strcmp(name, "DOWN")) bits |= 1u << 10;
                else if (!strcmp(name, "LEFT")) bits |= 1u << 11;
                else if (!strcmp(name, "RIGHT")) bits |= 1u << 12;
                else if (!strcmp(name, "ENTER") || !strcmp(name, "ACCEPT")) bits |= 1u << 13;
                else if (!strcmp(name, "ESC") || !strcmp(name, "BACK")) bits |= 1u << 14;
                else if (!strcmp(name, "START")) bits |= 1u << 8;
                else if (!strcmp(name, "TAB")) bits |= 1u << 15;
                else if (!strcmp(name, "DEL")) bits |= 1u << 16;
                else if (!strcmp(name, "BOT")) bits |= IN_BOT;
                else if (!strcmp(name, "SPACE")) bits |= (1u << 5) | (1u << 13);
            }
        }
        s = strchr(s, ',');
        if (s) s++;
    }
    return bits;
}

// Same keys for player 2's script (-i2): arrows/ENTER/ESC map to P2's pad bits.
static int menu_mode(const uint8_t *charts, size_t charts_len, const uint8_t *art, size_t art_len,
                     const uint8_t *stage, size_t stage_len, const uint8_t *band, size_t band_len,
                     const uint8_t *qb, size_t qb_len, const char *out, const char *frames, const char *script,
                     const char *script2) {
    int wanted[256], n = 0;
    for (const char *p = frames; p && n < 256; p = strchr(p, ','), p = p ? p + 1 : NULL)
        wanted[n++] = atoi(p);
    if (!n) wanted[n++] = 5;
    void *g = calloc(1, gh_size());
    if (!g) return 2;
    gh_init(g);
    size_t boot_len = 0;
    uint8_t *boot = slurp(cap_save_path(), &boot_len);
    if (boot_len == 0) { free(boot); boot = NULL; }
    int left = n, last = 0;
    for (int i = 0; i < n; i++) if (wanted[i] > last) last = wanted[i];
    int64_t us = 0;
    uint32_t phase = 0;
    // CAP_AUTO=n also saves a frame every n frames while no song is playing.
    int every = getenv("CAP_AUTO") ? atoi(getenv("CAP_AUTO")) : 0;
    for (int frame = 1; frame <= last; frame++) {
        // A song started from the menus runs on the same fixed clock.
        if (gh_stat(g, 0) == 1) {
            gh_audio_ready(g);
            us = (int64_t)gh_stat(g, 41) * 1000;
        } else us += STEP_US;
        if ((uint32_t)gh_stat(g, 0) != phase) {
            phase = gh_stat(g, 0);
            fprintf(stderr, "frame %d: phase %u\n", frame, (unsigned)phase);
        }
        uint32_t bits = scripted(frame, script);
        uint32_t bits2 = scripted(frame, script2);
        // While the bot plays, the other keys of the script wait.
        if ((bits & IN_BOT) && gh_stat(g, 0) == 2) bits = IN_BOT;
        gh_tick(g, charts, charts_len, art, art_len, stage, stage_len, band, band_len, qb, qb_len,
                (int)(us / 1000), STEP_US, bits, 0, 0, bits2, 0, 0);
        gh_sfx_drain(g, gh_sfx_count(g));
        cap_sync_save(g, qb, qb_len, &boot, &boot_len);
        movie_render(g, (uint32_t *)g);
        if (every > 0 && frame % every == 0 && gh_stat(g, 0) != 2) {
            char path[1024];
            snprintf(path, sizeof path, "%s/menu_%06d.bmp", out, frame);
            save_bmp(path, g);
        }
        for (int i = 0; i < n; i++) {
            if (wanted[i] != frame) continue;
            char path[1024];
            snprintf(path, sizeof path, "%s/menu_%04d.bmp", out, frame);
            save_bmp(path, g);
            printf("%s\n", path);
            wanted[i] = INT32_MIN;
            left--;
        }
    }
    free(boot);
    free(g);
    return left != 0;
}

// -v NAME selects a venue (z_party, z_dive, ...) for a direct song capture;
// without it the song's tier venue is used (docs/STAGEDRAW.md).
static int cap_venue(const char *s) {
    static const char *names[] = {"z_party", "z_dive", "z_video", "z_artdeco",
                                  "z_prison", "z_wikker", "z_budokan", "z_hell"};
    for (int i = 0; i < 8; i++) if (!strcmp(s, names[i])) return i;
    char *end = NULL;
    long n = strtol(s, &end, 10);
    if (end && *end == '\0' && n >= 0 && n < 8) return (int)n;
    return -1;
}

int main(int argc, char **argv) {
    int song = 0, diff = 3, n = 0, menu = 0, times[256], coop = 0, venue = -1;
    int cd1 = 0, cd2 = 0, cp1 = 0, cp2 = 0;
    const char *out = ".", *list = "0", *frames = "5", *script = "", *script2 = "";
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "-m")) { menu = 1; continue; }
        if (i + 1 >= argc) { fprintf(stderr, "missing value for %s\n", argv[i]); return 2; }
        if (!strcmp(argv[i], "-s")) song = atoi(argv[++i]);
        else if (!strcmp(argv[i], "-d")) diff = atoi(argv[++i]);
        else if (!strcmp(argv[i], "-o")) out = argv[++i];
        else if (!strcmp(argv[i], "-t")) list = argv[++i];
        else if (!strcmp(argv[i], "-f")) frames = argv[++i];
        else if (!strcmp(argv[i], "-i")) script = argv[++i];
        else if (!strcmp(argv[i], "-i2")) script2 = argv[++i];
        else if (!strcmp(argv[i], "-v")) {
            venue = cap_venue(argv[++i]);
            if (venue < 0) { fprintf(stderr, "unknown venue %s\n", argv[i]); return 2; }
        } else if (!strcmp(argv[i], "-c")) {
            coop = 1;
            if (sscanf(argv[++i], "%d,%d,%d,%d", &cd1, &cd2, &cp1, &cp2) != 4) {
                fprintf(stderr, "-c wants d1,d2,part1,part2\n"); return 2;
            }
        } else { fprintf(stderr, "unknown option %s\n", argv[i]); return 2; }
    }
    void *g = NULL;
    size_t charts_len, art_len, stage_len, band_len, qb_len;
    uint8_t *charts = slurp("assets/charts.bin", &charts_len), *art = slurp("assets/art.bin", &art_len);
    uint8_t *stage = slurp("assets/stage.bin", &stage_len), *band = slurp("assets/band.bin", &band_len);
    uint8_t *qb = slurp("assets/qb.bin", &qb_len);
    if (menu) {
        int rc = menu_mode(charts, charts_len, art, art_len, stage, stage_len, band, band_len,
                           qb, qb_len, out, frames, script, script2);
        free(charts); free(art); free(stage); free(band); free(qb);
        return rc;
    }
    for (const char *p = list; p && n < 256; p = strchr(p, ','), p = p ? p + 1 : NULL) times[n++] = atoi(p);
    g = calloc(1, gh_size());
    gh_init(g);
    if (coop) gh_start_coop(g, (uint32_t)song, (uint32_t)cd1, (uint32_t)cd2, (uint32_t)cp1, (uint32_t)cp2);
    else gh_start(g, (uint32_t)song, (uint32_t)diff);
    if (venue >= 0) gh_set_venue(g, (uint32_t)venue);
    if (gh_stat(g, 0) != 1) { fprintf(stderr, "the game did not ask for the song\n"); return 1; }
    gh_audio_ready(g);
    int64_t us = (int64_t)gh_stat(g, 41) * 1000;
    int left = n;
    for (int frame = 0; left > 0 && frame < 60 * 3600; frame++, us += STEP_US) {
        if (gh_stat(g, 0) == 1) {
            gh_audio_ready(g);
            us = (int64_t)gh_stat(g, 41) * 1000;
        }
        int ms = (int)(us / 1000);
        gh_tick(g, charts, charts_len, art, art_len, stage, stage_len, band, band_len, qb, qb_len,
                ms, STEP_US, IN_BOT, 0, 0, IN_BOT, 0, 0);
        gh_sfx_drain(g, gh_sfx_count(g));
        for (int i = 0; i < n; i++) {
            if (times[i] == INT32_MIN || ms < times[i]) continue;
            char path[1024];
            snprintf(path, sizeof path, "%s/s%02d_%06d.bmp", out, song, times[i]);
            save_bmp(path, g);
            printf("%s\n", path);
            times[i] = INT32_MIN;
            left--;
        }
    }
    free(charts);
    free(art);
    free(stage);
    free(band);
    free(qb);
    free(g);
    return left != 0;
}
