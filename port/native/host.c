#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "gh3.h"
#include "host.h"

static SDL_Window *win;
static SDL_Renderer *ren;
static SDL_Texture *tex;
static SDL_GameController *pads[2];
// Fallback for PS2-style USB adapters that SDL does not know as a game
// controller: their devices are read with the standard layout indices
// (a documented guess, like the web fallback for mapping "").
static SDL_Joystick *joys[2];

enum { FRET, STRUM_DOWN = 5, STRUM_UP, STAR, PAUSE, UP, DOWN, LEFT, RIGHT, ACCEPT, BACK };
#define B(n) (1u << (n))
// qb.blood INPUT_GUITAR: the active pad identifies itself as a guitar.
#define IN_GUITAR B(27)

static const struct { const char *name; SDL_Scancode code; uint32_t bits; } keys[] = {
    { "A", SDL_SCANCODE_A, B(0) }, { "S", SDL_SCANCODE_S, B(1) }, { "D", SDL_SCANCODE_D, B(2) },
    { "F", SDL_SCANCODE_F, B(3) }, { "G", SDL_SCANCODE_G, B(4) },
    { "SPACE", SDL_SCANCODE_SPACE, B(STRUM_DOWN) },
    { "SHIFT", SDL_SCANCODE_LSHIFT, B(STRUM_UP) }, { "RSHIFT", SDL_SCANCODE_RSHIFT, B(STRUM_UP) },
    { "X", SDL_SCANCODE_X, B(STAR) }, { "ESC", SDL_SCANCODE_ESCAPE, B(PAUSE) | B(BACK) },
    { "UP", SDL_SCANCODE_UP, B(UP) }, { "DOWN", SDL_SCANCODE_DOWN, B(DOWN) },
    { "LEFT", SDL_SCANCODE_LEFT, B(LEFT) }, { "RIGHT", SDL_SCANCODE_RIGHT, B(RIGHT) },
    { "ENTER", SDL_SCANCODE_RETURN, B(ACCEPT) },
    // Quickplay setlist tabs: Tab = pad_option (BONUS), Backspace/DEL = pad_option2 (SETLIST).
    { "TAB", SDL_SCANCODE_TAB, B(15) }, { "DEL", SDL_SCANCODE_BACKSPACE, B(16) },
};
#define KEYS (int)(sizeof keys / sizeof keys[0])

// Player 2 keyboard: H J K L ; frets, N/M strum, P star; I/K/J/L/U/O menus.
static const struct { const char *name; SDL_Scancode code; uint32_t bits; } keys2[] = {
    { "H", SDL_SCANCODE_H, B(0) }, { "J", SDL_SCANCODE_J, B(1) | B(LEFT) },
    { "K", SDL_SCANCODE_K, B(2) | B(DOWN) }, { "L", SDL_SCANCODE_L, B(3) | B(RIGHT) },
    { "SEMI", SDL_SCANCODE_SEMICOLON, B(4) },
    { "N", SDL_SCANCODE_N, B(STRUM_DOWN) }, { "M", SDL_SCANCODE_M, B(STRUM_UP) },
    { "P", SDL_SCANCODE_P, B(STAR) }, { "I", SDL_SCANCODE_I, B(UP) },
    { "U", SDL_SCANCODE_U, B(ACCEPT) }, { "O", SDL_SCANCODE_O, B(BACK) },
};
#define KEYS2 (int)(sizeof keys2 / sizeof keys2[0])

int host_init(void) {
    SDL_SetMainReady();
    SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, "linear");
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMECONTROLLER) != 0) {
        fprintf(stderr, "SDL_Init: %s\n", SDL_GetError());
        return 0;
    }
    int w = SCR_W, h = SCR_H;
    SDL_Rect area;
    if (SDL_GetDisplayUsableBounds(0, &area) == 0) { // the largest 16:9 window with some desktop around it
        int wide = area.w * 9 / 10, tall = area.h * 9 / 10 * SCR_W / SCR_H;
        int fit = wide < tall ? wide : tall;
        if (fit > SCR_W) { w = fit; h = fit * SCR_H / SCR_W; }
    }
    win = SDL_CreateWindow("Guitar Hero III", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, w, h,
                           SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI);
    if (!win) { fprintf(stderr, "window: %s\n", SDL_GetError()); return 0; }
    ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC);
    if (!ren) ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_SOFTWARE);
    if (!ren) { fprintf(stderr, "renderer: %s\n", SDL_GetError()); return 0; }
    SDL_RenderSetLogicalSize(ren, SCR_W, SCR_H);
    tex = SDL_CreateTexture(ren, SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STREAMING, SCR_W, SCR_H);
    if (!tex) { fprintf(stderr, "texture: %s\n", SDL_GetError()); return 0; }
    return 1;
}

// GH3_SCRIPT / GH3_SCRIPT2="frame:KEY,..." presses KEY for two frames, or
// for n with KEY*n.
static uint32_t scripted(const char *s, int frame) {
    uint32_t bits = 0;
    while (s && *s) {
        int at = 0, len = 0, hold = 2;
        char name[16];
        if (sscanf(s, "%d:%15[A-Z]%n", &at, name, &len) == 2) {
            if (s[len] == '*') hold = atoi(s + len + 1);
            if (frame >= at && frame < at + hold)
                for (int i = 0; i < KEYS; i++)
                    if (!strcmp(keys[i].name, name)) bits |= keys[i].bits;
        }
        s = strchr(s, ',');
        if (s) s++;
    }
    return bits;
}

static uint32_t scripted2(int frame) {
    const char *s = getenv("GH3_SCRIPT2");
    uint32_t bits = 0;
    while (s && *s) {
        int at = 0, len = 0, hold = 2;
        char name[16];
        if (sscanf(s, "%d:%15[A-Z]%n", &at, name, &len) == 2) {
            if (s[len] == '*') hold = atoi(s + len + 1);
            if (frame >= at && frame < at + hold) {
                if (!strcmp(name, "UP")) bits |= B(UP);
                else if (!strcmp(name, "DOWN")) bits |= B(DOWN);
                else if (!strcmp(name, "LEFT")) bits |= B(LEFT);
                else if (!strcmp(name, "RIGHT")) bits |= B(RIGHT);
                else if (!strcmp(name, "ENTER") || !strcmp(name, "ACCEPT")) bits |= B(ACCEPT);
                else if (!strcmp(name, "ESC") || !strcmp(name, "BACK")) bits |= B(BACK);
            }
        }
        s = strchr(s, ',');
        if (s) s++;
    }
    return bits;
}

static void refresh_pad(int slot) {
    if (pads[slot] && !SDL_GameControllerGetAttached(pads[slot])) {
        SDL_GameControllerClose(pads[slot]);
        pads[slot] = NULL;
    }
    if (joys[slot] && !SDL_JoystickGetAttached(joys[slot])) {
        SDL_JoystickClose(joys[slot]);
        joys[slot] = NULL;
    }
}

static void open_pads(void) {
    refresh_pad(0);
    refresh_pad(1);
    int nc = 0, nj = 0, ci = 0, ji = 0;
    for (int i = 0; i < SDL_NumJoysticks(); i++) {
        if (SDL_IsGameController(i)) {
            if (ci < 2 && !pads[ci]) pads[ci] = SDL_GameControllerOpen(i);
            ci++;
            nc++;
        } else {
            if (ji < 2 && !joys[ji]) joys[ji] = SDL_JoystickOpen(i);
            ji++;
            nj++;
        }
    }
    (void)nc; (void)nj;
}

static int has_word_ci(const char *s, const char *word) {
    if (!s) return 0;
    size_t n = strlen(word);
    for (const char *p = s; *p; p++) {
        size_t i = 0;
        while (i < n && p[i] &&
               (p[i] == word[i] || (p[i] >= 'A' && p[i] <= 'Z' ? p[i] + 32 : p[i]) ==
                                      (word[i] >= 'A' && word[i] <= 'Z' ? word[i] + 32 : word[i])))
            i++;
        if (i == n) return 1;
    }
    return 0;
}

// Standard pad layout, which guitar controllers follow: A B X Y LB are the
// frets, the d-pad is the strum bar and the menu arrows, Back is star power.
// Analog axes (docs/OPTIONS.md, docs/GAMEPLAY.md): whammy is right stick X
// (either direction) or either trigger; star-power tilt is right stick Y
// pushed up. Deadzone 4000 of 32767. A pad whose SDL name contains "guitar"
// sets INPUT_GUITAR so IsGuitarController answers true for controller 0/1.
static uint32_t pad_bits(int slot, int phase, uint32_t *whammy, uint32_t *tilt) {
    *whammy = 0;
    *tilt = 0;
    // Pick up controllers that appeared since the last frame.
    if (slot == 0) open_pads();
    SDL_GameController *pad = pads[slot];
    SDL_Joystick *joy = joys[slot];
    if (!pad && !joy) return 0;
    static const struct { int button; uint32_t bits, menu; } map[] = {
        { 0, B(0), B(ACCEPT) }, { 1, B(1), B(BACK) }, { 2, B(2), 0 }, { 3, B(3), 0 }, { 4, B(4), 0 },
        { 5, B(STRUM_DOWN), 0 }, { 13, B(STRUM_DOWN) | B(DOWN), 0 }, { 12, B(STRUM_UP) | B(UP), 0 },
        { 14, B(LEFT), 0 }, { 15, B(RIGHT), 0 }, { 8, B(STAR), 0 }, { 11, B(STAR), 0 }, { 9, B(PAUSE), 0 },
    };
    uint32_t bits = 0;
    int x = 0, y = 0, tl = 0, tr = 0;
    if (pad) {
        for (size_t i = 0; i < sizeof map / sizeof map[0]; i++)
            if (SDL_GameControllerGetButton(pad, map[i].button))
                bits |= map[i].bits | (phase == 2 ? 0 : map[i].menu);
        if (has_word_ci(SDL_GameControllerName(pad), "guitar")) bits |= IN_GUITAR;
        x = SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_RIGHTX);
        y = SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_RIGHTY);
        tl = SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_TRIGGERLEFT);
        tr = SDL_GameControllerGetAxis(pad, SDL_CONTROLLER_AXIS_TRIGGERRIGHT);
    } else {
        for (size_t i = 0; i < sizeof map / sizeof map[0]; i++)
            if (map[i].button < SDL_JoystickNumButtons(joy) && SDL_JoystickGetButton(joy, map[i].button))
                bits |= map[i].bits | (phase == 2 ? 0 : map[i].menu);
        if (has_word_ci(SDL_JoystickName(joy), "guitar")) bits |= IN_GUITAR;
        int n = SDL_JoystickNumAxes(joy);
        if (n > 2) x = SDL_JoystickGetAxis(joy, 2);
        if (n > 3) y = SDL_JoystickGetAxis(joy, 3);
        if (6 < SDL_JoystickNumButtons(joy) && SDL_JoystickGetButton(joy, 6)) tl = 32767;
        if (7 < SDL_JoystickNumButtons(joy) && SDL_JoystickGetButton(joy, 7)) tr = 32767;
    }
    int bend = abs(x);
    if (tl > bend) bend = tl;
    if (tr > bend) bend = tr;
    *whammy = bend > 4000 ? (uint32_t)((bend - 4000) * 1000 / (32767 - 4000)) : 0;
    if (*whammy > 1000) *whammy = 1000;
    int up = -y;
    *tilt = up > 4000 ? (uint32_t)((up - 4000) * 1000 / (32767 - 4000)) : 0;
    if (*tilt > 1000) *tilt = 1000;
    return bits;
}

Input host_input(int phase, int frame) {
    Input in = {0};
    in.bits = scripted(getenv("GH3_SCRIPT"), frame);
    in.bits2 = scripted2(frame);
    SDL_Event e;
    while (SDL_PollEvent(&e)) {
        if (e.type == SDL_QUIT) in.quit = 1;
        if (e.type == SDL_KEYDOWN) { // a tap shorter than a frame still counts
            for (int i = 0; i < KEYS; i++)
                if (e.key.keysym.scancode == keys[i].code) in.bits |= keys[i].bits;
            for (int i = 0; i < KEYS2; i++)
                if (e.key.keysym.scancode == keys2[i].code) in.bits2 |= keys2[i].bits;
        }
    }
    const Uint8 *down = SDL_GetKeyboardState(NULL);
    for (int i = 0; i < KEYS; i++)
        if (down[keys[i].code]) in.bits |= keys[i].bits;
    for (int i = 0; i < KEYS2; i++)
        if (down[keys2[i].code]) in.bits2 |= keys2[i].bits;
    // Space (strum down on a keyboard) accepts in the menu only, before the
    // pad adds strum down with its d-pad down.
    if (phase == 0 && (in.bits & B(STRUM_DOWN)) != 0) in.bits |= B(ACCEPT);
    int arrow_down = (in.bits & B(DOWN)) != 0; // taken before the pad: its d-pad strums
    int arrow_down2 = (in.bits2 & B(DOWN)) != 0;
    in.bits |= pad_bits(0, phase, &in.whammy, &in.tilt);
    in.bits2 |= pad_bits(1, phase, &in.whammy2, &in.tilt2);
    if (phase == 2 && arrow_down) in.whammy = 1000;
    if (phase == 2 && arrow_down2) in.whammy2 = 1000;
    return in;
}

void host_present(const uint32_t *fb, int widescreen) {
    SDL_UpdateTexture(tex, NULL, fb, SCR_W * 4);
    SDL_RenderClear(ren);
    // ps2_widescreen: the original toggle changes the PS2 2D global X scale
    // (0.5 -> 0.622222, offset -128) between 4:3 and 16:9. The port's
    // framebuffer is 16:9, so widescreen=1 fills it and widescreen=0 (the PS2
    // default) presents it squeezed into a centred 4:3 area, matching the
    // original's horizontal 4:3 scale as closely as the fixed fb allows.
    // docs/SETTINGSAUDIO.md has the measurements.
    SDL_Rect dst;
    if (widescreen) {
        dst = (SDL_Rect){0, 0, SCR_W, SCR_H};
    } else {
        int w = SCR_H * 4 / 3;
        dst = (SDL_Rect){(SCR_W - w) / 2, 0, w, SCR_H};
    }
    SDL_RenderCopy(ren, tex, NULL, &dst);
    SDL_RenderPresent(ren);
    // Presenting waits for the screen, except for a hidden window or a driver
    // without vsync. Hold those to roughly the screen's rate.
    static double last;
    SDL_DisplayMode mode;
    int display = SDL_GetWindowDisplayIndex(win);
    double hz = SDL_GetCurrentDisplayMode(display < 0 ? 0 : display, &mode) == 0 && mode.refresh_rate > 0
                    ? mode.refresh_rate : 60.0;
    double per_ms = (double)SDL_GetPerformanceFrequency() / 1000.0;
    double left = last + 800.0 / hz - (double)SDL_GetPerformanceCounter() / per_ms;
    if (left >= 1.0 && left < 100.0) SDL_Delay((Uint32)left);
    last = (double)SDL_GetPerformanceCounter() / per_ms;
}

void host_shutdown(void) {
    for (int i = 0; i < 2; i++) {
        if (pads[i]) SDL_GameControllerClose(pads[i]);
        if (joys[i]) SDL_JoystickClose(joys[i]);
        pads[i] = NULL;
        joys[i] = NULL;
    }
    if (tex) SDL_DestroyTexture(tex);
    if (ren) SDL_DestroyRenderer(ren);
    if (win) SDL_DestroyWindow(win);
    SDL_Quit();
}
