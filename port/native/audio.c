#include <SDL.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "audio.h"
#include "movies_meta.h"

#define STB_VORBIS_HEADER_ONLY
#include "stb_vorbis.c"

#define SR 44100
#define STEMS 3                 // guitar, song, rhythm
#define VOICES 16
#define NAMES 1024
#define BUFFER 512
#define DRIFT_MAX (SR * 40 / 1000) // how far a whammy may take the guitar from the other stems
#define XFADE (SR / 100)

typedef struct { int16_t *pcm; int64_t frames; } Clip; // interleaved stereo at SR
typedef struct { Clip clip; int64_t pos; float level, target; } Preview;
typedef struct { const Clip *clip; int64_t pos; float level; } Voice;

static SDL_AudioDeviceID dev;
static char dir[1024];
static char *song_names[NAMES], *sfx_names[NAMES], *menu_names[16];
static int n_songs, n_sfx, n_menu;

// Everything below up to the loader is shared with the callback (device lock).
static Clip stems[STEMS], sfx[NAMES];
static int loaded = -1;
static int64_t pos;             // song position in frames, negative in the count-in
static int running;
static float run_level;
static float gain[STEMS], gain_to[STEMS] = {1, 1, 1};
static float pitch = 1, pitch_to = 1;
static double drift, old_drift; // guitar read position minus pos
static int fade_left;
static Preview previews[2];
static Voice voices[VOICES];
// Menu music: one decoded track at a time, chosen at random without repeat.
static Clip menu_clip;
static int64_t menu_pos;
// Movie audio: one clip at a time, synced to gh_stat 27..31 by audio_movie().
static Clip movie_clip;
static int movie_clip_index = -1;
static int movie_active, movie_paused, movie_state_index = -1;
static int64_t movie_pos = -1;
static float movie_level, movie_target;
static float menu_level, menu_target, menu_gain = 0.89f, menu_gain_to = 0.89f;
static int menu_current = -1;
static int menu_ended;
static float preview_gain = 1.0f;
static int stereo_on = 1;
static float alpha;             // per sample, 4 ms
static double clock_from, clock_to, clock_at;
static int clock_set;

static struct {
    SDL_Thread *thread;
    SDL_mutex *lock;
    SDL_cond *wake;
    int quit, song, preview, preview_serial;
    int menu_track, menu_serial;
    int movie_index, movie_serial;
} req = { .song = -1, .preview = -1, .menu_track = -1, .movie_index = -1 };

static double now_ms(void) {
    return (double)SDL_GetPerformanceCounter() * 1000.0 / (double)SDL_GetPerformanceFrequency();
}

static float approach(float v, float to) {
    v += (to - v) * alpha;
    return fabsf(to - v) < 1e-4f ? to : v;
}

static float at(const Clip *c, int64_t i, int ch) {
    return i >= 0 && i < c->frames ? c->pcm[i * 2 + ch] : 0.0f;
}

static float at_f(const Clip *c, double p, int ch) {
    int64_t i = (int64_t)floor(p);
    float t = (float)(p - (double)i);
    return at(c, i, ch) * (1 - t) + at(c, i + 1, ch) * t;
}

// The guitar stem bends by reading at its own rate. When it gets DRIFT_MAX from
// the other stems, or the bend ends, it crossfades back to their position.
static void guitar(float out[2]) {
    pitch = approach(pitch, pitch_to);
    if (fabsf(pitch - 1) < 0.002f && pitch_to == 1) pitch = 1;
    if (!fade_left && (fabs(drift) > DRIFT_MAX || (pitch == 1 && drift != 0))) {
        old_drift = drift;
        drift = 0;
        fade_left = XFADE;
    }
    float t = (float)fade_left / XFADE;
    for (int ch = 0; ch < 2; ch++) {
        float s = at_f(&stems[0], (double)pos + drift, ch);
        if (fade_left) s += (at_f(&stems[0], (double)pos + old_drift, ch) - s) * t;
        out[ch] = s;
    }
    if (fade_left) { fade_left--; old_drift += pitch - 1; }
    drift += pitch - 1;
}

static void mix(void *unused, Uint8 *stream, int len) {
    (void)unused;
    int16_t *out = (int16_t *)stream;
    int frames = len / 4;
    clock_from = (double)pos;
    for (int f = 0; f < frames; f++) {
        float l = 0, r = 0;
        run_level = approach(run_level, running ? 1.0f : 0.0f);
        for (int s = 0; s < STEMS; s++) gain[s] = approach(gain[s], gain_to[s]);
        if (running || run_level > 0) {
            float g[2];
            guitar(g);
            l = g[0] * gain[0];
            r = g[1] * gain[0];
            for (int s = 1; s < STEMS; s++) {
                l += at(&stems[s], pos, 0) * gain[s];
                r += at(&stems[s], pos, 1) * gain[s];
            }
            l *= run_level;
            r *= run_level;
            pos++;
        }
        for (int i = 0; i < 2; i++) {
            Preview *p = &previews[i];
            if (p->level == 0 && p->target == 0) continue;
            p->level = approach(p->level, p->target);
            float g = p->level * preview_gain;
            l += at(&p->clip, p->pos, 0) * g;
            r += at(&p->clip, p->pos, 1) * g;
            if (++p->pos >= p->clip.frames) p->pos = 0;
        }
        for (int i = 0; i < VOICES; i++) {
            Voice *v = &voices[i];
            if (!v->clip) continue;
            l += at(v->clip, v->pos, 0) * v->level;
            r += at(v->clip, v->pos, 1) * v->level;
            if (++v->pos >= v->clip->frames) v->clip = NULL;
        }
        if (menu_clip.pcm && !menu_ended) {
            menu_level = approach(menu_level, menu_target);
            menu_gain = approach(menu_gain, menu_gain_to);
            if (menu_level > 0 || menu_target > 0) {
                float g = menu_level * menu_gain;
                l += at(&menu_clip, menu_pos, 0) * g;
                r += at(&menu_clip, menu_pos, 1) * g;
                if (++menu_pos >= menu_clip.frames) { menu_pos = 0; menu_ended = 1; }
            }
        }
        movie_target = (movie_active && !movie_paused) ? 1.0f : 0.0f;
        if (movie_clip.pcm) {
            movie_level = approach(movie_level, movie_target);
            if (movie_level > 0.0001f && movie_pos >= 0) {
                l += at(&movie_clip, movie_pos, 0) * movie_level;
                r += at(&movie_clip, movie_pos, 1) * movie_level;
                if (!movie_paused) {
                    if (++movie_pos >= movie_clip.frames) movie_pos = movie_clip.frames;
                }
            }
        }
        if (!stereo_on) { float m = (l + r) * 0.5f; l = r = m; }
        out[f * 2] = (int16_t)(l > 32767 ? 32767 : l < -32768 ? -32768 : l);
        out[f * 2 + 1] = (int16_t)(r > 32767 ? 32767 : r < -32768 ? -32768 : r);
    }
    clock_to = (double)pos;
    clock_at = now_ms();
    if (running) clock_set = 1;
}

// ---- loader thread ----

static Clip decode(const char *folder, const char *name, const char *suffix) {
    char path[2048];
    snprintf(path, sizeof path, "%s/%s/%s%s.ogg", dir, folder, name, suffix);
    Clip c = {0};
    int ch = 0, rate = 0;
    short *raw = NULL;
    int n = stb_vorbis_decode_filename(path, &ch, &rate, &raw);
    if (n <= 0 || ch < 1 || rate <= 0) { free(raw); return c; }
    c.frames = (int64_t)n * SR / rate;
    c.pcm = malloc((size_t)c.frames * 4);
    if (!c.pcm) { c.frames = 0; free(raw); return c; }
    for (int64_t i = 0; i < c.frames; i++) {
        double p = (double)i * rate / SR;
        int64_t a = (int64_t)p, b = a + 1 < n ? a + 1 : a;
        float t = (float)(p - (double)a);
        for (int k = 0; k < 2; k++) {
            int src = k < ch ? k : 0;
            c.pcm[i * 2 + k] = (int16_t)(raw[a * ch + src] * (1 - t) + raw[b * ch + src] * t);
        }
    }
    free(raw);
    return c;
}

static void load_song(int song, int coop) {
    static const char *suffix[STEMS] = { "_guitar", "_song", "_rhythm" };
    static const char *coop_suffix[STEMS] = { "_coop_guitar", "_coop_song", "_coop_rhythm" };
    Clip next[STEMS] = {0}, old[STEMS];
    if (song < n_songs)
        for (int s = 0; s < STEMS; s++)
            next[s] = decode("audio", song_names[song], coop ? coop_suffix[s] : suffix[s]);
    if (!next[1].pcm) fprintf(stderr, "no audio for song %d%s; it plays silent\n", song, coop ? " (coop)" : "");
    SDL_LockAudioDevice(dev);
    memcpy(old, stems, sizeof old);
    memcpy(stems, next, sizeof stems);
    loaded = song * 2 + (coop ? 1 : 0);
    SDL_UnlockAudioDevice(dev);
    for (int s = 0; s < STEMS; s++) free(old[s].pcm);
}

static void load_preview(int song, int serial) {
    if (song < 0 || song >= n_songs) return;
    Clip c = decode("audio", song_names[song], "_preview");
    if (!c.pcm) return;
    Clip old = c;
    SDL_LockMutex(req.lock);
    if (serial == req.preview_serial) { // else the list has moved on
        SDL_LockAudioDevice(dev);
        Preview *p = &previews[previews[0].level <= previews[1].level ? 0 : 1];
        old = p->clip;
        *p = (Preview){ c, 0, 0, 1 };
        SDL_UnlockAudioDevice(dev);
    }
    SDL_UnlockMutex(req.lock);
    free(old.pcm);
}

static void load_menu_track(int track) {
    Clip c = (Clip){0};
    if (track >= 0 && track < n_menu) c = decode("menu", menu_names[track], "");
    SDL_LockAudioDevice(dev);
    Clip old = menu_clip;
    menu_clip = c;
    menu_pos = 0;
    menu_level = 0;
    menu_ended = c.pcm ? 0 : 1;
    menu_current = track;
    SDL_UnlockAudioDevice(dev);
    free(old.pcm);
}

static void load_movie(int index) {
    Clip c = (Clip){0};
    if (index >= 0 && index < MOVIE_COUNT) c = decode("movies", MOVIE_NAMES[index], "");
    SDL_LockAudioDevice(dev);
    Clip old = movie_clip;
    movie_clip = c;
    movie_clip_index = index;
    movie_pos = -1;
    movie_level = 0;
    SDL_UnlockAudioDevice(dev);
    free(old.pcm);
}

static int loader(void *unused) {
    (void)unused;
    for (int i = 0; i < n_sfx; i++) {
        Clip c = decode("sfx", sfx_names[i], "");
        SDL_LockAudioDevice(dev);
        sfx[i] = c;
        SDL_UnlockAudioDevice(dev);
    }
    int song = -1, serial = 0, menu_serial = 0, movie_serial = 0;
    for (;;) {
        SDL_LockMutex(req.lock);
        while (!req.quit && req.song == song && req.preview_serial == serial &&
               req.menu_serial == menu_serial && req.movie_serial == movie_serial)
            SDL_CondWait(req.wake, req.lock);
        int quit = req.quit, new_song = req.song, preview = req.preview, new_serial = req.preview_serial;
        int menu_track = req.menu_track, new_menu_serial = req.menu_serial;
        int movie_index = req.movie_index, new_movie_serial = req.movie_serial;
        SDL_UnlockMutex(req.lock);
        if (quit) return 0;
        if (new_song != song) {
            song = new_song;
            load_song(song / 2, song & 1);
        }
        if (new_serial != serial) load_preview(preview, serial = new_serial);
        if (new_menu_serial != menu_serial) load_menu_track(menu_track);
        if (new_menu_serial != menu_serial) menu_serial = new_menu_serial;
        if (new_movie_serial != movie_serial) load_movie(movie_index);
        if (new_movie_serial != movie_serial) movie_serial = new_movie_serial;
    }
}

// ---- names ----

// The names in a JSON list: its strings, or the "name" of its objects.
static int read_names(const char *file, char **out) {
    char path[2048];
    snprintf(path, sizeof path, "%s/%s", dir, file);
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); return 0; }
    static char text[1 << 18];
    size_t len = fread(text, 1, sizeof text - 1, f);
    fclose(f);
    text[len] = 0;
    int objects = strstr(text, "\"name\"") != NULL, n = 0, is_id = 0;
    for (char *p = strchr(text, '['); p && *p && n < NAMES; p++) {
        if (*p != '"') continue;
        char *s = p + 1, *e = strchr(s, '"');
        if (!e) break;
        char *after = e + 1 + strspn(e + 1, " \t\r\n");
        if (*after == ':') is_id = e - s == 4 && !memcmp(s, "name", 4);
        else if (!objects || is_id) {
            out[n] = SDL_calloc(1, (size_t)(e - s) + 1);
            memcpy(out[n++], s, (size_t)(e - s));
            is_id = 0;
        }
        p = e;
    }
    return n;
}

// ---- called by the game thread ----

void audio_init(const char *data_dir) {
    snprintf(dir, sizeof dir, "%s", data_dir);
    n_songs = read_names("songs.json", song_names);
    n_sfx = read_names("sfx.json", sfx_names);
    n_menu = read_names("menu.json", menu_names);
    for (int i = 0; i < n_menu; i++) {
        // menu.json's "file" is menu/<name>.ogg; decode() takes the folder and
        // bare name, so keep only the name.
        char *slash = strrchr(menu_names[i], '/');
        if (slash) memmove(menu_names[i], slash + 1, strlen(slash));
        char *dot = strrchr(menu_names[i], '.');
        if (dot) *dot = 0;
    }
    alpha = 1.0f - expf(-1.0f / (0.004f * SR));
    SDL_AudioSpec want;
    SDL_zero(want);
    want.freq = SR;
    want.format = AUDIO_S16SYS;
    want.channels = 2;
    want.samples = BUFFER;
    want.callback = mix;
    dev = SDL_OpenAudioDevice(NULL, 0, &want, NULL, 0); // SDL converts to the device's format
    if (!dev) { // the clock comes from the audio device, so play silently rather than not at all
        fprintf(stderr, "no audio: %s\n", SDL_GetError());
        SDL_AudioQuit();
        if (!SDL_AudioInit("dummy")) dev = SDL_OpenAudioDevice(NULL, 0, &want, NULL, 0);
    }
    if (!dev) { fprintf(stderr, "no audio: %s\n", SDL_GetError()); return; }
    req.lock = SDL_CreateMutex();
    req.wake = SDL_CreateCond();
    req.thread = SDL_CreateThread(loader, "audio-load", NULL);
    SDL_PauseAudioDevice(dev, 0);
}

int audio_song_index(const char *id) {
    for (int i = 0; i < n_songs; i++)
        if (!strcmp(song_names[i], id)) return i;
    return -1;
}

int audio_load(int song, int coop) {
    if (!dev) return 1;
    int key = song * 2 + (coop ? 1 : 0);
    SDL_LockMutex(req.lock);
    if (req.song != key) { req.song = key; SDL_CondSignal(req.wake); }
    SDL_UnlockMutex(req.lock);
    SDL_LockAudioDevice(dev);
    int ready = loaded == key;
    SDL_UnlockAudioDevice(dev);
    return ready;
}

static double shown, shown_at;  // the clock the game saw last, in frames, and when
static int following;

void audio_rewind(int pos_ms) {
    SDL_LockAudioDevice(dev);
    pos = (int64_t)pos_ms * SR / 1000;
    drift = 0;
    fade_left = 0;
    running = 0;
    run_level = 0;
    clock_set = 0;
    shown = (double)pos;
    following = 0;
    SDL_UnlockAudioDevice(dev);
}

void audio_run(int run) {
    SDL_LockAudioDevice(dev);
    if (run != running) { running = run; clock_set = 0; }
    SDL_UnlockAudioDevice(dev);
}

// The position moves a buffer at a time. Between buffers follow real time and
// lean towards where the position is due; never go back.
int audio_clock_ms(void) {
    SDL_LockAudioDevice(dev);
    double from = clock_from, to = clock_to, when = clock_at;
    int run = running && clock_set;
    SDL_UnlockAudioDevice(dev);
    double now = now_ms(), rate = SR / 1000.0;
    if (run) {
        double due = from + (now - when) * rate;
        if (due > to) due = to;
        double next = shown + (now - shown_at) * rate, off = due - next;
        if (!following || off > 40 * rate || off < -40 * rate) next = due > shown ? due : shown;
        else if ((next += off * 0.05) < shown) next = shown;
        shown = next;
    }
    following = run;
    shown_at = now;
    return (int)floor(shown / rate);
}

void audio_gains(int guitar_milli, int song_milli, int rhythm_milli, int pitch_milli) {
    SDL_LockAudioDevice(dev);
    gain_to[0] = guitar_milli / 1000.0f;
    gain_to[1] = song_milli / 1000.0f;
    gain_to[2] = rhythm_milli / 1000.0f;
    pitch_to = pitch_milli > 0 ? pitch_milli / 1000.0f : 1.0f;
    SDL_UnlockAudioDevice(dev);
}

void audio_stereo(int stereo) {
    if (!dev) return;
    SDL_LockAudioDevice(dev);
    stereo_on = stereo ? 1 : 0;
    SDL_UnlockAudioDevice(dev);
}

void audio_preview_gain(float gain) {
    if (!dev) return;
    SDL_LockAudioDevice(dev);
    preview_gain = gain < 0 ? 0 : gain;
    SDL_UnlockAudioDevice(dev);
}

static int menu_was_on, menu_pending = -1, menu_seed = 0x51ed270b;

// Called every frame by main.c from gh_stat 19 (on) and 20 (gain). Picks a
// random non-repeating Menu_Music_Array stream when the menu wants music.
void audio_menu(int on, float gain) {
    if (!dev) return;
    SDL_LockAudioDevice(dev);
    if (on && !menu_was_on) menu_ended = 1; // fresh random stream on re-entry
    menu_was_on = on;
    menu_target = on ? 1.0f : 0.0f;
    menu_gain_to = gain < 0 ? 0 : gain > 1 ? 1 : gain;
    int ended = menu_ended;
    int current = menu_current;
    int loaded = menu_clip.pcm != NULL && !menu_ended;
    SDL_UnlockAudioDevice(dev);
    if (!on) { menu_pending = -1; return; }
    if (loaded || n_menu <= 0) { menu_pending = -1; return; }
    if (menu_pending >= 0 && menu_pending == current && !ended) return;
    if (menu_pending < 0 || menu_pending == current) {
        menu_seed = menu_seed * 1103515245 + 12345;
        unsigned r = ((unsigned)menu_seed >> 16) % (unsigned)n_menu;
        int track = (int)r;
        if (n_menu > 1 && track == current) track = (track + 1) % n_menu;
        SDL_LockMutex(req.lock);
        req.menu_track = track;
        req.menu_serial++;
        SDL_CondSignal(req.wake);
        SDL_UnlockMutex(req.lock);
        menu_pending = track;
    }
}

// Sync the movie audio with the game's movie clock (gh_stat 27..31). Starts
// a background decode of web/data/movies/<name>.ogg when the serial changes,
// seeks when the clock jumps, and pauses the sound while the movie is paused.
void audio_movie(int index, int active, int paused, int time_ms, int serial) {
    if (!dev) return;
    static int requested_serial = -1;
    if (active && index >= 0 && index < MOVIE_COUNT && serial != requested_serial) {
        requested_serial = serial;
        SDL_LockMutex(req.lock);
        req.movie_index = index;
        req.movie_serial++;
        SDL_CondSignal(req.wake);
        SDL_UnlockMutex(req.lock);
    }
    SDL_LockAudioDevice(dev);
    static int sync_serial = -1;
    if (active && index >= 0) {
        int64_t want = (int64_t)(time_ms < 0 ? 0 : time_ms) * SR / 1000;
        if (serial != sync_serial || movie_state_index != index || movie_pos < 0) {
            movie_pos = want;
            sync_serial = serial;
            movie_state_index = index;
        } else if (movie_clip_index == index && movie_clip.pcm &&
                   (movie_pos > want + SR / 10 || movie_pos + SR / 10 < want)) {
            movie_pos = want;
        }
        movie_active = 1;
        movie_paused = paused;
    } else {
        movie_active = 0;
        movie_paused = 0;
        sync_serial = -1;
        movie_state_index = -1;
    }
    SDL_UnlockAudioDevice(dev);
}

void audio_preview(int song) {
    static int want = -1;
    if (!dev || song == want) return;
    want = song;
    SDL_LockMutex(req.lock);
    req.preview = song;
    req.preview_serial++;
    SDL_LockAudioDevice(dev);
    previews[0].target = previews[1].target = 0;
    SDL_UnlockAudioDevice(dev);
    SDL_CondSignal(req.wake);
    SDL_UnlockMutex(req.lock);
}

void audio_sfx(uint32_t id, float level) {
    if (!dev || id >= (uint32_t)n_sfx) return;
    SDL_LockAudioDevice(dev);
    if (sfx[id].pcm) {
        int slot = 0; // a free voice, else the one that has played longest
        for (int i = 0; i < VOICES; i++) {
            if (!voices[i].clip) { slot = i; break; }
            if (voices[i].pos > voices[slot].pos) slot = i;
        }
        voices[slot] = (Voice){ &sfx[id], 0, level };
    }
    SDL_UnlockAudioDevice(dev);
}

void audio_shutdown(void) {
    if (!dev) return;
    SDL_LockMutex(req.lock);
    req.quit = 1;
    SDL_CondSignal(req.wake);
    SDL_UnlockMutex(req.lock);
    SDL_WaitThread(req.thread, NULL);
    SDL_CloseAudioDevice(dev);
    dev = 0;
    SDL_DestroyCond(req.wake);
    SDL_DestroyMutex(req.lock);
    for (int s = 0; s < STEMS; s++) free(stems[s].pcm);
    for (int i = 0; i < 2; i++) free(previews[i].clip.pcm);
    for (int i = 0; i < n_sfx; i++) free(sfx[i].pcm);
    free(menu_clip.pcm);
    free(movie_clip.pcm);
    for (int i = 0; i < n_songs; i++) SDL_free(song_names[i]);
    for (int i = 0; i < n_sfx; i++) SDL_free(sfx_names[i]);
    for (int i = 0; i < n_menu; i++) SDL_free(menu_names[i]);
}
