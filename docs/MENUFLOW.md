# The start of the game: the script main menu and what is behind it

The game boots into the disc's own main menu. `port/assets/qb.bin` is loaded
as a slice by both hosts and passed to `gh_tick`; on the first frame in phase
0 the game runs `setup_user_option_tags` and `create_main_menu` through
`gh3.menuscript`, keeps the VM in `Game`, animates it every menu frame and
draws the 43 script elements with `gh3.menuscript.draw`. Up/Down move focus by
launching the items' own `focus`/`unfocus` handlers, CAREER opens the
single-player career flow VM (`docs/CAREER.md`; the disc's difficulty,
setlist, result and reward scripts through the real flow manager), QUICKPLAY
opens the original quickplay flow VM (difficulty select, `GH3_General_Songs`
setlist + bonus tab, song start, newspaper/detailed stats/top rockers/autosave
and fail flow; `docs/QUICKPLAY.md`), OPTIONS opens the disc's own options menu
(`create_options_menu` in a separate VM), and Back returns to the main menu
with its focus intact.

Enter on any of the nine options categories opens its sub-screen in a third
VM, `MenuState.sub_vm`: AUDIO, VIDEO, CONTROLLER, MANAGE BAND, SAVE / LOAD,
VIDEOS, THE STORE, TOP ROCKERS and CHEATS run their disc create scripts. Back
returns to the options menu with its focus intact. MANAGE BAND runs choose
band, new band name entry (onscreen character cycling), rename, delete
confirmation with alert popups; THE STORE first runs the choose-band picker and
then the hub and seven category screens with the 3D soundcheck scene behind
them; VIDEOS scrolls the video list, plays the unlocked movies and opens the
CREDITS screen; CHEATS toggles the cheat rows and Enter Cheat runs the zoomed
guitar code entry.
Calibrate Lag (VIDEO) and Calibrate Whammy / Star Power (CONTROLLER) run their
disc calibration scripts. SAVE / LOAD writes and reads the port's save file
(`docs/PERSISTENCE.md`), not a PS2 memory card; DATA SAVE / LOAD run the disc's
PS2 CHECKING/SAVING/LOADING/SUCCESS dialog scripts in a dedicated modal VM
(`port/src/save_dialog.blood`) over the host persistence, and autosave uses the
same dialog. Menu music and 11 UI sound events
are decoded and mixed (`docs/SETTINGSAUDIO.md`). With no `qb.bin` slice the
old plain song-list menu still runs. The details, limits and what is a hint are
in `docs/OPTIONS.md`, `docs/CAREER.md`, `docs/STORE3D.md`,
`docs/PERSISTENCE.md`, `docs/SETTINGSAUDIO.md` and below.

The parts are `port/src/menu_game.blood` (menu state, build, focus, actions,
the options VM and its navigation), `port/src/options_sub.blood` (the
sub-screen build, focus, action dispatch, hints and tag copying),
`port/src/options_videos.blood` (the VIDEOS list's pad handlers, tag check,
credits and movie row entry), `port/src/movie.blood`/`movie_cmds.blood` (the
movie clock and commands, `docs/MOVIES.md`),
`port/src/options_store.blood` and `port/src/options_store_cmds.blood` (the
store screens, tags and engine commands),
`port/src/game.blood` (phase 0, quickplay list, drawing, start),
`port/src/options_band.blood` (MANAGE BAND's band tags and choose/manage
actions), `port/src/game.blood` (phase 0, quickplay list, drawing, start),
`port/src/state.blood` (`Game.menu` and `Game.loading`), `port/src/loading.blood`
(the loading screen lifecycle) and the hosts/`tools/capture.sh`.
`docs/MENUSCRIPT.md` describes the script side, `docs/SCRIPT.md` the VM and
`docs/OPTIONS.md` the options and sub-screen scripts, what runs and what is a
hint.

## What runs on a menu frame

`Game` gains `menu: gh3.qb.MenuState` with the main menu's `Vm`, a second
`options_vm` and a third `sub_vm` (about 408 KB each, plus the menu fields),
so `gh_size()` is 5,508,928 bytes (5.25 MiB) instead of about 4.1 MiB (the
growth from this pass is the runtime string table and 64-byte element text
slots). All three VMs live in `Game` as required; `qb.bin` itself is
never copied. Leaving
`options_vm` and a third `sub_vm` (about 385 KB each, plus the menu fields),
so `gh_size()` is 5,479,744 bytes (5.23 MiB) instead of about 4.1 MiB. All
three VMs live in `Game` as required; `qb.bin` itself is never copied. The VMs
grew with the 64-byte runtime text slots (16 KB store), 128-byte format buffer
and textblock fields (docs/SCRIPT.md). Leaving
so `gh_size()` is 6,154,680 bytes (5.87 MiB) instead of about 4.1 MiB. All
three VMs live in `Game` as required; `qb.bin` itself is never copied. Leaving
options keeps the options VM memory in `Game` but drops its built state; the
next OPTIONS choice reinitializes and rebuilds it from `create_options_menu`.
The sub-screen VM is reinitialized and rebuilt from its create script on
every entry.

On each `gh_tick` in phase 0 (`MENU`), before drawing:

1. If the menu is not built yet and `qb.len != 0`, `menu_ensure_built` calls
   `gh3.menuscript.build`: `gh3.qb.init`, the eight menu textures from
   `art.bin`, `root_window`, `isMenuMusicOn = 1`, `setup_user_option_tags`,
   then `create_main_menu`. `create_main_menu` ends with
   `LaunchEvent {type = focus target = vmenu_main_menu}`, which focuses the
   first focusable item, CAREER (`vm.events == 2`). The build is attempted
   once; a malformed blob falls back to the plain menu.
2. `gh3.qb.update(vm, qb, song_ms, dt / 1000)` runs every phase-0 frame (main
   menu and quickplay list) so the six glow threads and any morphs advance.
   While the options screen or a sub-screen is open, `gh3.qb.update(options_vm,
   qb, song_ms, dt / 1000)` runs too, advancing `anim_float` (and any option
   morphs). While a sub-screen is open, `gh3.qb.update(sub_vm, ...)` runs as
   well (audio ping/belly threads, pointer moves, highlight/data morphs, and
   the store's layout refresh via `Vm.store_shift`/`store_menu`), and
   `gh3.qb.menu_sync_sub_tags` copies the sub-screen VM's script global tags
   into the main VM each frame so changed user options survive Back and
   re-entry (the tag store is per VM, while the original's is process-global).
   On CHEATS the sync also carries the 15 cheat/tune script globals
   (`docs/OPTIONS.md`). None of the VMs run while a song is in play.
   into the main VM each frame so changed user options and store purchases
   survive Back and re-entry (the tag store is per VM, while the original's
   is process-global).
   None of the VMs run while a song is in play.
3. Input is handled according to the internal sub-screen:
   - **Main menu** (`MENU_MAIN`): Up/Down move focus with wrap-around.
     Moving calls `menu_focus_to`, which launches `unfocus` on the old item
     and `focus` on the new one through the VM's `LaunchEvent` path. The
     item handlers in `create_main_menu` run `retail_menu_focus` /
     `retail_menu_unfocus` (red focus colour, orange unfocus colour),
     `SetScreenElementProps` (shadow off on focus, back on unfocus) and
     `guitar_menu_highlighter` (moves and resizes the highlight bar and
     bookends). Accept chooses the focused item (table below). A scroll sound
     and the UI select sound are queued as before.
   - **Quickplay** (`MENU_SONGS`): the existing `draw_menu` list (tiers, song
     titles, artists, difficulty) and the old `step_songlist` logic: Up/Down
     select the song and update `g.song`/preview, Left/Right choose the
     difficulty, accept/start shows the loading screen in WAIT and enters PLAY
     through `gh_audio_ready` and the loading scripts. Back
     returns to the main menu with the QUICKPLAY item still focused. The
     stage venue comes from the remembered selected venue (`MenuState.level`/
     main VM `g_last_venue_selected`, e.g. the last career/co-op pick) or, when
     none, the song's tier venue (docs/STAGEDRAW.md); a script-driven quickplay
     flow sets `$current_level`/`$g_last_venue_selected` in its active VM and
     `gh3.venue.menu_level` reads it the same way.
   - **Options** (`MENU_OPTIONS`): `menu_enter_options` builds
     `create_options_menu` in `options_vm` with `gh3.optionsscript.build`,
     which starts focused on `om_text_1` (AUDIO) with
     `menu_options_current_index = 1`. Up/Down launch `pad_up`/`pad_down` on
     the focused row in `options_vm`; the script's `options_change_index`
     runs, wraps the global index 1..9, launches `unfocus` on the old row and
     `focus` on the new one. `options_menu_hilight` reads the row's `bg_pos` /
     `bg_dims` tags and moves `om_black_bg` there; `retail_menu_focus` /
     `retail_menu_unfocus` recolour the rows; `generic_menu_up_or_down_sound`
     records the scroll sound events. Enter (accept) clears the hint and the
     game calls `menu_enter_sub` for AUDIO (0), VIDEO (1), CONTROLLER (2),
     SAVE / LOAD (4) and VIDEOS (5); MANAGE BAND (3), THE STORE (6), TOP
     ROCKERS (7) and CHEATS (8) set the 1.5 s "Not yet ported" hint. Back leaves
     game calls `menu_enter_sub` for AUDIO (0), VIDEO (1), CONTROLLER (2),
     SAVE / LOAD (4) and TOP ROCKERS (7); MANAGE BAND (3), VIDEOS (5), THE
     STORE (6) and CHEATS (8) set the 1.5 s "Not yet ported" hint. Back leaves
     game calls `menu_enter_sub` for AUDIO (0), VIDEO (1), CONTROLLER (2),
     SAVE / LOAD (4) and CHEATS (8); MANAGE BAND (3), VIDEOS (5), THE STORE (6)
     and TOP ROCKERS (7) set the 1.5 s "Not yet ported" hint. Back leaves
     game calls `menu_enter_sub` for AUDIO (0), VIDEO (1), CONTROLLER (2),
     MANAGE BAND (3) and SAVE / LOAD (4); VIDEOS (5), THE STORE (6), TOP
     ROCKERS (7) and CHEATS (8) set the 1.5 s "Not yet ported" hint. Back leaves
     game calls `menu_enter_sub` for AUDIO (0), VIDEO (1), CONTROLLER (2),
     SAVE / LOAD (4) and THE STORE (6); MANAGE BAND (3), VIDEOS (5), TOP
     ROCKERS (7) and CHEATS (8) set the 1.5 s "Not yet ported" hint. Back leaves
     options and returns to the main menu with OPTIONS still focused and its
     highlight unchanged; choosing OPTIONS again rebuilds options from AUDIO.
     The flow manager is still not run.
   - **Options sub-screen** (`MENU_OPTION_SUB`): `menu_enter_sub` builds the
     category's real create script in `sub_vm`, copies the user option tags
     from the main VM, runs `gh3.qb.layout_menu` on its vmenu (CBaseMenu row
     layout) and launches `focus` on the vmenu to highlight the first
     focusable row through the script's own handler. Up/Down move focus by
     launching `unfocus`/`focus` on the vmenu's focusable children (wrapping
     like the scripts' un-no_wrap menus), and Enter launches the focused
     row's `pad_choose` handler for ported actions or shows the hint for
     calibration / memcard flow actions. On VIDEOS Up/Down launch the script's
     `pad_up`/`pad_down` handlers on `mbv_vmenu` (`bonus_videos_scroll_up/down`,
     which scroll the five visible lines, move the highlight and toggle the
     arrows); Enter on a locked row does nothing, on CREDITS opens the real
     credits screen (`SUB_CREDITS`, `create_credits_menu`) and on an unlocked
     video launches `menu_bonus_videos_play_video` -> `PlayMovieAndWait`.
     While a movie plays, menu input is ignored so Start/A skips the movie
     through the script's NotHeld loop; the videos screen stays built and
     regains focus. Back returns to options (for locked audio it first runs
     `menu_audio_settings_press_back` to unlock). The movie player and
     credits are in `docs/MOVIES.md`; the script handlers and each screen's
     actions are in `docs/OPTIONS.md`.
     calibration / memcard flow actions. Back returns to options (for locked
     audio it first runs `menu_audio_settings_press_back` to unlock). For
     TOP ROCKERS `menu_enter_sub` instead calls `rockers_enter`
     (`options_rockers.blood`): it seeds the current song's default top
     score tags, sets `game_mode = p1_quickplay`, and spawns
     `create_top_rockers_menu` with `for_options = 1`; the screen has no
     focusable rows, only Back (to options). The script handlers and each
     screen's actions are in `docs/OPTIONS.md`.
     calibration / memcard flow actions. On CHEATS the seven cheat rows launch
     the script's `toggle_cheat`/`toggle_hyperspeed` handlers (locked rows stay
     `locked`; unlocked ones flip the global and row text) and Enter on Enter
     Cheat shows the hint (the guitar-strum code entry is not ported). Back
     returns to options (for locked audio it first runs
     `menu_audio_settings_press_back` to unlock). The script handlers and each
     screen's actions are in `docs/OPTIONS.md`.
     audio it first runs `menu_audio_settings_press_back` to unlock). MANAGE
     BAND builds choose band (`SUB_CHOOSE_BAND`); Enter on an existing band
     builds manage band (`SUB_MANAGE_BAND`) in `sub_vm`, Back on manage
     rebuilds choose band, Enter on a new slot / Rename / Delete shows the
     hint, and Back on choose returns to options. The script handlers and each
     screen's actions are in `docs/OPTIONS.md`.
4. Unless `BLIND` is set, the frame is drawn: the main menu clears the
   framebuffer and calls `gh3.menuscript.draw(mut g.fb, vm, qb, art, false)`;
   options clears the framebuffer, calls `gh3.menuscript.draw(mut g.fb,
   options_vm, qb, art, false)` and shows its hint; a sub-screen clears the
   framebuffer, calls `gh3.menuscript.draw(mut g.fb, sub_vm, qb, art,
   false)` and shows its "Not yet ported" hint when one is set; quickplay
   draws the old list; the built main
   menu shows a "Not yet ported" hint for 1.5 s after choosing an unported
   item.

Menu item order comes from the seven focusable text children of
`vmenu_main_menu` the script creates (no count guess): CAREER (0), CO-OP CAREER
(1), QUICKPLAY (2), MULTIPLAYER (3), TRAINING (4), OPTIONS (5), DEBUG MENU (6,
because `enable_button_cheats = 1` in the blob; there is no ONLINE item on
PS2). The actions are the ones `main_menu_flow.qb.q` names:

| Item | Action |
|---|---|
| CAREER | open `SUB_CAREER`: the disc's career flow VM at `career_select_difficulty_fs`, then `career_setlist_fs` and reward screens; Back returns to the menu (`docs/CAREER.md`) |
| CO-OP CAREER | open `SUB_COOP_CAREER`: the disc's co-op career flow VM at `coop_career_select_difficulty_fs` with two difficulty menus, setlist and reward screens; Back returns to the menu (`docs/CAREER.md`) |
| MULTIPLAYER, TRAINING, DEBUG MENU | show "Not yet ported" hint, stay on the menu |
| QUICKPLAY | open the original quickplay flow VM (`SUB_QUICKPLAY`, `docs/QUICKPLAY.md`); no-qb fallback is the old plain list |
| OPTIONS | enter the script options menu (`MENU_OPTIONS`) |

## Loading screen

Every song start enters phase 1 `WAIT` (Quickplay, career setlist/retry/boss,
co-op two-player start, devil restart and direct `gh_start` entries). Instead
of the old `LOADING_BACKGROUND` + song title, `Game.loading`
(`gh3.loading.State`, `port/src/loading.blood`) runs the disc's own
`create_loading_screen` / `destroy_loading_screen`
(`cripts/guitar/menu/loading_screen.qb.q`, compiled into `qb.bin`) in
`MenuState.sub_vm`; its `create_loading_screen` calls
`$loading_screen_tips` (40 entries from `localize_ps2_strings.qb.q`: tips
01..04 twice each, then 05..33, 35, 36, 37), replaces tip 03 with tip 38 when
`$game_mode = p2_career`, and forces tip 39 for
`thrufireandflames` on `expert`. Fresh VMs seed `game_mode`, `current_song`
and `current_difficulty` (and vary the seed per load) so those script rules and
`GetRandomValue` select the tip. The scripts build:

| Element | Layout |
|---|---|
| `loading_screen_container` | container under `root_window`, z from children |
| `loading_text` (art) | `LOADING_TEXT` at (241, 80), drawn 412×206, z 4500 |
| `loading_background` | `LOADING_BACKGROUND` at (640, 360), drawn 1280×720, z 4000 |
| `loading_tip_text` | `textblockelement` id `loading_tip_text`, `text_a4`, scale 1.1, just center, dims (350, 500), pos (910, 250), white with `(5,5)` black shadow, z 4999 |

`create_loading_screen` waits `{5 gameframes}` (6 updates) and calls
`DisplayLoadingScreen`; `destroy_loading_screen` destroys the tip, starts a
0.3 s fade of the container (`destroy_loading_screen_spawned`, `OnExitRun`
`destroy_loading_screen_finish`) and calls `hideloadingscreen`. Career/co-op
flow transitions already created that container in `sub_vm` before `WAIT`
(`setlist_choose_song`, warning/restart, co-op choose part); `loading.ensure`
picks up that flow screen and `wait_tick` freezes its VM while the host is
still decoding audio so the flow's fade cannot finish early. Quickplay and
direct/boss starts run the same scripts fresh in `sub_vm` (a stale flow VM is
replaced; the next result/pause enters it again through `enter_state`).
`gh_audio_ready` now only records readiness; `gh_tick` enters `PLAY` once the
scripts have finished their 5-gameframe wait and the host is ready. The
destroy fade then updates and draws as a 0.3 s overlay over the first frames
of `PLAY` (the hosts start the song clock/audio at that transition). The no-qb
fallback keeps the old `LOADING_BACKGROUND` + song title. `Vm` gained
`loading_display` / `loading_hide` counters incremented by the
`DisplayLoadingScreen`/`hideloadingscreen` CFUNCs (ids 211/212, no new CFUNC
ids). Text block drawing wraps at `dims_x / internal_scale` (docs/SCRIPT.md)
and applies `shadow` to `textblockelement`. The loading tip's wrap has not been
compared with PS2 footage.

`port/src/loading_tests.blood` checks the 5 elements/textures/fonts/layout,
the tip list and p2_career/expert-tip rules, the 5-gameframe + 0.3 s timing,
the deferred `OnExitRun` teardown, drawing counts/pixels, and the flow-screen
reuse freeze. `tools/verify_port.sh` passes: check + 272 tests + web wasm +
native macOS build; `tools/check_songs.sh 59 59 3` prints `1 runs, 0 failures`.
Captures with `tools/capture.sh -m -o ../tmp/captures -f 20,26,30,40,50 -i
"5:DOWN,10:DOWN,15:ENTER,25:ENTER"` show the Quickplay list at frame 20 and
the full loading screen at frames 26–50; `tools/capture.sh -s 0 -d 3 -o
../tmp/captures -t -3000,-2983,-2950,-2900,-2800,-2500` shows the full screen
and the 0.3 s fade over the gameplay opening. Both were looked at next to the
loading frames extracted from `tmp/yt_ref/gameplay.webm` (t=379–384): the
arm/LOADING artwork, background and tip position/line breaks match (the tip
text shadow uses the script's 5,5 offset).

## Launching events without a wrapper script

The blob has no script named `LaunchEvent` (it is a CFunc command), so
`gh3.menuscript.focus_menu`'s `spawn("LaunchEvent")` would stop the VM with
`ERR_NO_SCRIPT`. `menu_game.blood` is in `namespace gh3.qb` (the same
namespace as `qb.blood`/`screen.blood`) and calls the VM's private
`launch_event` directly with the event name and target item, using event
data `{}`. That runs the same handler path `Obj::ScriptLaunchEvent` does.
The script thread argument is an inactive thread with depth 1 during the
call, restored afterwards, because the CFunc handler path reads one. This is
a workaround for the unported CFunc-call API; a future `gh3.qb` export would
let `menu_game.blood` move back to its own namespace. `menu_game_tests.blood`
checks that the handlers really change colour, shadow and highlight
positions, both on the main menu and in the options menu.

The options navigation calls `options_change_index` through a `pad_up` /
`pad_down` event on the focused row. That script does `LaunchEvent type =
unfocus target = <id>` before its `gettags`, so `<id>` is NONE there. The
original's `Obj::LaunchEvent` 0x1dbd48 falls back to the calling script's
bound object when `target` does not resolve; `qb.blood`'s `launch_event_command`
now does the same, so the unfocus reaches the old row. The options menu's
`pad_choose` (flow manager) and `pad_back` handlers are not run: Accept opens
the ported sub-screen or sets the hint, and Back exits options in
`menu_game.blood`. On the sub-screens, Enter is launched as `pad_choose` on
the focused row only for ported actions; Back is handled in Blood, except
that locked AUDIO Back launches the row's own `pad_back`
(`menu_audio_settings_press_back`) to unlock first.

## Inputs

The contract bits are unchanged: Up 9, Down 10, Left 11, Right 12, Accept
13, Back 14, Start/Pause 8. Hosts use edge detection from held input, so a
held key moves focus once. The hosts also treat Space (which is strum down,
bit 5) as Accept in phase 0 only, before the pad adds strum down with its
d-pad; on screen Space therefore selects like Enter. Escape carries both
Back and Start: Back is checked first in sub-screens and Start-with-Back is
not accept, so Escape backs out. A pure Start bit (bit 8) still acts as
accept in the main menu and quickplay list as in the old plain menu. `?song=`
and `GH3_SONG` still call `gh_start` and enter phase 1 directly. `gh_stat` 16
returns the selected song + 1 only on the song-list screens that play previews
(the old list, the career/co-op setlist, the quickplay setlist, store songs)
and 0 everywhere else, so the host preview stops while `Menu_Music_On` music
(or a movie) plays on the main menu, difficulty, character, hub and result
screens. Career setlists now stop menu music like the original setlist script
(`Menu_Music_Off`), and career/co-op difficulty or result screens keep menu
music, so the two never play over each other.

## Hosts and tools

- `port/native/main.c` slurps `assets/qb.bin` and passes it on every
  `gh_tick`; `port/web/main.js` fetches `data/qb.bin` and keeps it in wasm
  memory as a slice. `build-web.sh` copies `qb.bin` with the other assets.
- `gh_tick` gains `qb: [u8]` after `band: [u8]` in `gh3.h`, `CONTRACT.md`,
  `capture.c` and `tools/check_songs.c`.
- `port/native/capture.c` gains a menu mode: `capture -m [-o dir] [-f
  frame,...] [-i "frame:KEY,..."]`, 60 Hz, no window or sound. Keys are UP,
  DOWN, LEFT, RIGHT, ENTER, ESC, START, SPACE (capture maps SPACE to strum
  down + accept). `tools/capture.sh` passes the flags through; `tmp_menu`
  output directories are temporary and not committed.
- Sound data is unchanged: the menu still only queues the existing UI sounds;
  `Menu_Music_On` returns via `isMenuMusicOn = 1`, so there is still no menu
  music (what needs ears is the same as before plus these queued clicks).

## Verification

Commands run in the branch worktree, from the repository root unless noted:

```sh
python3 tools/build_qb.py
blood check
BLOOD_NO_VERDICT_CACHE=1 blood test
tools/verify_port.sh                 # check, tests, web wasm, native app
tools/check_songs.sh 59 59 3         # 1 run, 0 failures
# OPTIONS: 5 Downs from CAREER, Enter, then Down on the row and Escape back.
# -o is relative to port/; ../tmp/cap is inside the worktree's ignored tmp/.
tools/capture.sh -m -o ../tmp/cap -f 5,36,42,48,56,63 \
  -i "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,40:DOWN,46:ESC,50:ENTER,58:DOWN,61:ESC"
# OPTIONS -> VIDEOS: Enter at 62; scroll down, accept unlocked, up, Back.
tools/capture.sh -m -o ../tmp/cap_videos \
  -f 5,36,60,70,80,88,112,120,130,148,156,164 \
  -i "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,40:DOWN,44:DOWN,48:DOWN,52:DOWN,56:DOWN,62:ENTER,76:DOWN,84:DOWN,92:DOWN,100:DOWN,108:DOWN,116:ENTER,126:DOWN,136:UP,144:UP,150:ENTER,152:ESC,160:ESC"
# OPTIONS -> AUDIO: Enter at 36; lock BAND at 54, volume down at 60,
# Escape unlocks at 74, Escape leaves at 84.
tools/capture.sh -m -o ../tmp/cap_audio -f 5,36,40,50,58,70,80,88 \
  -i "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,36:ENTER,44:DOWN,50:UP,54:ENTER,60:DOWN,74:ESC,84:ESC"
```

- `blood check` passes; `BLOOD_NO_VERDICT_CACHE=1 blood test`: **129 tests,
- `blood check` passes; `BLOOD_NO_VERDICT_CACHE=1 blood test`: **128 tests,
- `blood check` passes; `BLOOD_NO_VERDICT_CACHE=1 blood test`: **130 tests,
- `blood check` passes; `BLOOD_NO_VERDICT_CACHE=1 blood test`: **129 tests,
  all pass**. `port/src/menu_game_tests.blood` covers building both VMs and
- `blood check` passes; `BLOOD_NO_VERDICT_CACHE=1 blood test`: **134 tests,
  all pass** (including the nine store tests). `port/src/menu_game_tests.blood` covers building both VMs and
  moving through the options menu in its own VM: entering OPTIONS builds 40
  elements in `options_vm` (main menu focus stays on OPTIONS); Down runs
  `options_change_index` (`menu_options_current_index` 1 → 2), moves
  `om_black_bg` from (507, 206)/(182, 38) to (504, 250)/(184, 47), swaps
  focused/unfocused colours and records the two scroll sound events; Up wraps
  to CHEATS (index 9, bar (488, 555)/(184, 36)); Down wraps back to AUDIO;
  Enter on AUDIO leaves the hint clear for its sub-screen and Enter on MANAGE
  BAND selects choose band with no hint; Back returns with the main menu's focus, colour,
  highlight and event count unchanged; entering again rebuilds at AUDIO;
  `anim_float` advances over 20 updates. `port/src/options_script_tests.blood`
  checks the font fallback (all 17 texts in `text_a4`, `no_font == 0`).
  `port/src/options_sub_tests.blood` covers the four settings sub-screens: element
  counts (57 audio, 28 video, 42 controller, 38 data), layout, initial focus
  through each script's focus handler, focus movement and wrapping, the audio
  lock/volume/stereo/unlock path with tags and buses, video widescreen toggle
  and Calibrate Lag hint, controller lefty flips and whammy not-focusable,
  data autosave toggle with its delayed morphs, save/load hints, Back,
  re-entry from persisted tags, the four wired settings categories vs the
  MANAGE BAND hint, and drawing with a white atlas (`no_font 0`,
  `no_texture 0`). `port/src/options_videos_tests.blood` covers VIDEOS:
  `option_sub_kind(5)`, `setup_store_tags` boot tags, the 59 elements and
  texture counts, the five list lines and locked/unlocked colours, 21 rows and
  helper labels, script scrolling/highlight/arrows/sound, Enter on CREDITS
  (credits script, scrolling items and Back), locked and unlocked rows, movie
  start/pause/resume/skip, Back, re-entry, tag sync and drawing with the
  white atlas (`no_font 0`, `no_texture 0`, 11 texts, 19 sprites).
  `port/src/movie_tests.blood` covers the movie clock and credits drawing.
- `tools/verify_port.sh` passes: check + 129 tests + web wasm + native macOS
  re-entry from persisted tags, the four wired categories vs the MANAGE BAND
  hint, and drawing with a white atlas (`no_font 0`, `no_texture 0`).
- `tools/verify_port.sh` passes: check + 128 tests + web wasm + native macOS
  `port/src/options_sub_tests.blood` covers the five sub-screens: element
  counts (57 audio, 28 video, 42 controller, 38 data, 43 cheats), layout,
  initial focus through each script's focus handler, focus movement and
  wrapping, the audio lock/volume/stereo/unlock path with tags and buses,
  video widescreen toggle and Calibrate Lag hint, controller lefty flips and
  whammy not-focusable, data autosave toggle with its delayed morphs,
  save/load hints, Back, re-entry from persisted tags, the five wired
  categories vs the MANAGE BAND hint, and drawing with a white atlas
  (`no_font 0`, `no_texture 0`). `port/src/options_cheats_tests.blood` (5
  tests) covers CHEATS: 43 elements, 8 focusable rows, locked texts and
  positions, highlight target/dims and focus moves with wrap, Enter Cheat
  hint, Back and re-entry, unlocked toggles for all seven cheats (global
  flips, row texts, check-time/gem-scale changes and restores, warning
  staying alpha 0), cheat-global persistence, and drawing (17 sprites, 15
  texts, 4 unseen, all 319 art entries matched).
- `tools/verify_port.sh` passes: check + 130 tests + web wasm + native macOS
  re-entry from persisted tags, the five wired categories vs the unwired
  categories' hint, and drawing with a white atlas (`no_font 0`,
  `no_texture 0`).
- `port/src/options_band_tests.blood` covers MANAGE BAND: the seeded band tags
  and section keys, choose band (35 elements, positions, five rows, focus
  colours/bar slices, wrap, new-band hint, Back), manage band for an existing
  band (34 elements, quoted name, focus colours and both bar positions,
  Rename/Delete hints leaving the tag unchanged, Back to choose then options),
  and both screens drawn with a white atlas (15/12/1 and 15/10/2
  sprites/texts/unseen, no missing font or texture).
- `tools/verify_port.sh` passes: check + 129 tests + web wasm + native macOS
  `port/src/options_store_tests.blood` covers the store hub, all seven
  category screens, navigation/price/title/blurb updates, buying with band
  cash (prices, tags, SOLD) and failed purchases.
- `tools/verify_port.sh` passes: check + 134 tests + web wasm + native macOS
  build. `tools/check_songs.sh 59 59 3` prints `1 runs, 0 failures`.
- A temporary C harness (not committed) played the full phase flow with the
  real assets: phase 0 menu; QUICKPLAY list stays phase 0; Back stays main
  menu; accept in the list enters phase 1 WAIT with song 59 and preview 0;
  `gh_audio_ready` goes to phase 2 PLAY (now after the original loading screen
  scripts' 5 gameframes in WAIT); a PLAY tick stays in PLAY; start
  pauses (phase 3), pause Quit returns to phase 0 with preview 60; Options
  open/move/Back stay in phase 0.
- Frames captured with `tools/capture.sh -m` from the actual game core (BMP
  converted to PNG with `sips` and looked at, with `art.bin` built by
  `tools/build_art.py`):
  - frame 5: the real collage background, GH3 logo, five eyes, the seven
    title texts in `fontgrid_title_gh3`, CAREER dark red (focused), the
    highlight bar/bookends and the helper pill boxes (now in `art.bin`).
  - frame 36 (Enter on OPTIONS at frame 30): the real options screen — the
    `Venue_BG` poster wall, the tilted `options_main_poster`, the `OPTIONS`
    title and nine row labels in the `text_a4` fallback, the dark red
    `om_black_bg` highlight over AUDIO and the monster on the right; SELECT /
    BACK / UP-DOWN helper pills at the bottom. The monster moved from its
    creation position through `anim_float`.
  - frame 42 (Down at frame 40): the highlight bar has moved to VIDEO
    ((504, 250)/(184, 47)), VIDEO is light (focused) and AUDIO is back to
    black (unfocused); the monster has floated further.
  - frame 48 (Escape/Back at frame 46): the main menu again, with OPTIONS
    dark red/focused and its highlight bar/bookends in place.
  - frame 56 (Enter at frame 50, re-entered OPTIONS): byte-identical to frame
    36 — the rebuilt options menu starts at AUDIO again.
  - frame 63 (Back at frame 61): byte-identical to frame 48.
  - AUDIO (Enter on AUDIO at frame 36): frame 40 shows the real audio screen
    — `Venue_BG`, the audio poster, four knobs with their lines, BAND/GUITAR/
    FX/STEREO/MONO labels, the pointer hand at the first knob, volumes 11 and
    the helper pills; BAND is yellow/focused. Frame 58 (Enter lock at 54)
    shows the orange `as_highlight_sprite` over BAND; frame 70 (Down at 60)
    shows BAND 10 and the first knob line turned to 10/11; frame 80 (Escape at
    74) is unlocked again with the highlight gone and BAND focused; frame 88
    (Escape at 84) is the options menu with AUDIO still focused.
  - VIDEO (options Down to VIDEO, Enter at 40): frame 42 shows the checkered
    `options_video_poster`, Calibrate Lag focused (white) and Widescreen
    (pink), the X check mark, `video options` and the helper pills; frame 52
    (Down at 46) swaps focus and moves `vom_hilite` to Widescreen; frame 60
    (Enter at 56) shows the tick (`options_video_on`); frame 66 shows it off
    again; frame 74 focuses Calibrate Lag; frame 80 (Enter at 78) shows the
    "Not yet ported" hint; frame 88 is options again with VIDEO focused;
    frame 94 is the main menu with OPTIONS focused.
  - CONTROLLER (options Down twice, Enter at 44): frame 52 shows the
    Controller poster, `Options`, P1/P2 Lefty Flip, grey Calibrate Whammy,
    the two check boxes with X marks, the green highlight at index 0 and the
    helper pills; frame 68 (Down at 56, Enter at 60 and 64) shows P2 focused
    with the highlight at index 1 and its check box toggled to
    `Options_Controller_Check` then back to X.
  - DATA (options Down four times, Enter at 52; frames 56/68/84/100/108):
    frame 56 shows the data poster, SAVE GAME focused under the dark red
    `ds_hilite`, LOAD GAME, Autosave: with the green checkmark, DATA
    SETTINGS and the helper pills; frame 68 (Down down twice) has Autosave:
    focused with `ds_hilite` at (630, 225); frame 84 (Enter at 72) shows the
    delayed toggle to the orange `data_settings_xmark`; frame 100 (Enter at
    88) is the green checkmark again; frame 108 (Escape at 104) is the
    options menu with SAVE / LOAD still focused.
  - VIDEOS (options Down five times, Enter at 62): frame 70 shows the real
    bonus videos screen — the `Venue_BG` poster wall, the tilted
    `options_videos_poster` with the white red-tinted sheet, the tape sprites
    at both sides, the green highlight bar over CREDITS, the five visible
    lines (`CREDITS` white, `SEX PISTOLS` / `BRET MICHAELS` / `SLASH` /
    `TOM MORELLO` grey), the up/down arrow sprites and the SELECT / BACK /
    UP-DOWN pills. Frame 80 (Down at 76) moves the bar to SEX PISTOLS. Frame
    88 (Down at 84) has it on BRET MICHAELS. Frame 112 (Down at
    76/84/92/100/108, five downs past the bottom of the window) has the lines
    scrolled (SEX PISTOLS..TOM MORELLO from the top, INTRO at the bottom
    white) and the bar on the bottom line with the up arrow showing. Enter on
    unlocked INTRO starts its movie (captured frames and credits captures are
    in `docs/MOVIES.md`). Frame 130 (Down at 126) focuses CAREER 01
    (locked, grey); frame 148 (Up at 136/144) focuses TOM MORELLO; Enter at
    150 on that locked row shows no hint. Frame 156 (Escape at 152) is the
    options screen with VIDEOS focused (the monster has floated on); frame 164
    (Escape at 160) is the main menu with OPTIONS focused.
  - TOP ROCKERS: `tools/capture.sh -m -o ../tmp/cap_rockers -f
    5,36,68,72,82,94 -i
    "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,40:DOWN,44:DOWN,48:DOWN,52:DOWN,56:DOWN,60:DOWN,64:DOWN,70:ENTER,90:ESC"`
    was run and frames 68, 72 and 94 were converted to PNG and looked at.
    Frame 68 is the options screen with TOP ROCKERS in the dark red
    highlight; frame 72 (Enter at 70) is the real TOP ROCKERS screen:
    `toprockers_bg` backdrop, the tilted `toprockers_poster` with the black
    `TOP ROCKERS` title on its pink band, the black `WELCOME TO THE JUNGLE...
    EASY` line at the top of the paper, the two paper tapes, five rows with
    purple bars (`Toprockers_Bar_1`/`_2`), numbers 1-5, comma scores
    19,737 / 18,164 / 17,809 / 15,500 / 15,434 and names D. Stowater,
    Ginkel, Bunny, BMarvs, CVance, and the **BACK** helper pill with its red
    button glyph at the bottom. Frame 82 is identical to the BMP of frame 72
    (the screen is static). Frame 94 (Escape at 90) is the options screen
    again with TOP ROCKERS still focused; it differs from frame 68 only in
    the floating monster position.
  - MANAGE BAND (OPTIONS with Down three times, Enter at frame 52): frames
    54, 60 and 68 show the real choose-band screen: Venue_BG poster backdrop,
    the ticket with its overlay, the random band graphic (`band_name_graphic01`
    here) and vault logo, the CHOOSE BAND title, five `- NEW BAND -` rows in
    the fallback `text_a4`, the pink highlight slice behind row 0 and then row
    1 after Down at 58, and the three helper pills. Enter at 64 on an empty
    slot shows the "Not yet ported" hint at frame 68. Escape at 70 returns to
    the options menu (frame 74, MANAGE BAND still highlighted) and Escape at
    78 to the main menu (frame 82, OPTIONS focused). A temporary build with a
    band name tag seeded showed the same choose screen with the tag name and
    Enter at 58 built the real manage-band screen (MANAGE BAND title, Venue
    Overlay, ticket, RENAME/DELETE rows, bars, pills; Down/Enter/Up/Enter and
    Back); the code was then reverted. The manage-band geometry discrepancy
    (labels 68 units above the hardcoded bar positions) is noted in
    docs/OPTIONS.md.
  - The controller and data captures used:
    `tools/capture.sh -m -o ../tmp/cap_ctrl -f 5,42,52,60,68 -i
    "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,36:DOWN,40:DOWN,44:ENTER,56:DOWN,60:ENTER,64:ENTER"`
    and `tools/capture.sh -m -o ../tmp/cap_data -f 5,56,62,68,84,100,108 -i
    "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,36:DOWN,40:DOWN,44:DOWN,48:DOWN,52:ENTER,58:DOWN,64:DOWN,72:ENTER,88:ENTER,104:ESC"`.
  - CHEATS (`tools/capture.sh -m -o ../tmp/cap_cheats -f
    5,36,78,86,94,102,130,138,156,170 -i
    "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,40:DOWN,44:DOWN,48:DOWN,52:DOWN,56:DOWN,60:DOWN,64:DOWN,68:DOWN,74:ENTER,82:DOWN,90:DOWN,98:UP,106:DOWN,110:DOWN,114:DOWN,118:DOWN,122:DOWN,126:DOWN,134:ENTER,150:ESC,164:ESC"`):
    frame 78 is the real cheats screen — the `Venue_BG` poster wall, the tilted
    blue guitar `options_video_poster` with its navy slope, `tape_H_03` at
    top left rotated −50° and `tape_H_04` at right rotated −120°, the seven
    `locked` rows and `enter cheat` in `text_a4` fallback, the `CHEATS` title
    at right, and the SELECT / BACK / UP-DOWN pills. The highlight bar behind
    No Fail is dark blue [20 30 55] after halving and sits over the navy
    poster slope, so it is subtle; pixels at (350, 217) show it on row 0, and
    frames 86 and 94 show it moved to Air Guitar (350, 244) and Hyperspeed
    (350, 270), frame 102 back to Air Guitar and frame 130 on `enter cheat`
    (wider bar from its measured width). Frame 138 shows the "Not yet ported"
    hint after Enter on Enter Cheat, frame 156 the options menu with CHEATS
    focused and its dark red bar, and frame 170 the main menu with OPTIONS
    focused. The warning pill is in the scene but alpha 0 (its script
    condition compares bare checksum names to 1; see docs/OPTIONS.md).
  - The VIDEO and CONTROLLER highlight sprite positions follow the scripts'
    hardcoded `hilite_pos`/`cs_highlighter_positions` tags; the rows sit at
    the CBaseMenu layout positions, so the bar is a little lower than the
    row's text on those two screens (the script tags and the scripted layout
    disagree by about 20 units; kept as the scripts give them, not tuned).
  - **Store** captures used the menu input sequence
    `5:DOWN*1,7:DOWN*1,9:DOWN*1,11:DOWN*1,13:DOWN*1,15:ENTER*1,20:DOWN*1,22:DOWN*1,24:DOWN*1,26:DOWN*1,28:DOWN*1,30:DOWN*1,32:ENTER*1`
    at frame 40 for the hub and then two Down/Enter events for each category
    frame 100 (looked at 960×540). The hub shows the seven rows, GUITARS on
    its highlight bar at `hilite_pos`, the window frame, cash `$0` and the
    helper controls; the kicked-out captures show the 2D category panels:
    songs with album cover/artist/title/blurb and `$500`, guitars `FOCUS` /
    `KRAMER` with `$200`, finishes `X-PLORER`/`GIBSON`/`EBONY` with `$500`,
    characters `Metalhead` in the name bar with `$10000`, outfits, styles
    `Axel Steel`/`Stonewashed` with `$250`, and videos with `$1500`. The hub
    was compared with PS2 store frames extracted under `port/tmp/` (not
    committed): the PS2 highlight bar overlaps the GUITARS text at the same
    place; no PS2 capture of the category screens was compared, so their
    exact text placement/artwork is script-only. At the time of those captures
    store 3D, menu music and autosave were not drawn/played; store 3D,
    lighting and autosave are now described in `docs/STORE3D.md` and
    `docs/OPTIONS.md`.
        do not draw.

## Cost

The cost table was measured before the sub-screens were added (two VMs).
With the third VM and its runtime string table, `Game` is 5,508,928 bytes and the menu/sub-screen tick
With the third VM, `Game` is 6,154,680 bytes and the menu/sub-screen tick
costs were not re-measured; drawing a sub-screen is the same
`gh3.menuscript.draw` path as options with between 28 and 57 elements.
With the third VM and the larger text store/textblock fields, `Game` is
5,479,744 bytes and the menu/sub-screen tick costs were not re-measured after
CHEATS; drawing a sub-screen is the same `gh3.menuscript.draw` path as options
with between 28 and 57 elements (43 for cheats).
`gh3.menuscript.draw` path as options with between 28 and 57 elements. The
store's element counts (37–44 per category, 39 hub) and per-update layout
refresh were not benchmarked.

Measured on Apple M4 Pro (macOS 27.3.1, Blood 0.0.28) with a temporary
fixed-step C harness linked to `native/libgh3.a` (not committed), calling
`gh_tick` once per 16,667 us from `port/` with the real `art.bin` and
`qb.bin` (charts/stage/band empty; phase 0 does not use them), three runs
(four for the first figure):

| Tick (1800 frames, input every 60) | avg | p95 | p99 | max |
|---|---:|---:|---:|---:|
| Main menu, drawing, focus moves | 10.36–10.53 ms | 10.83–10.99 ms | 11.07–13.31 ms | 11.86–38.25 ms |
| Main menu, `BLIND` (build + VM update only) | 0.01 ms | 0.01 ms | 0.01 ms | 0.02–0.04 ms |
| Options, drawing + `anim_float` + Up/Down moves | 7.03–7.49 ms | 7.29–7.85 ms | 7.48–20.40 ms | 8.42–90.52 ms |
| Options, `BLIND` (both VMs update only) | 0.01 ms | 0.01 ms | 0.01 ms | 0.02–0.05 ms |

The maximum figures include OS scheduling outliers (one run each); the
steady worst frame is 11.86 ms for the menu and 8.42 ms for options. Both
screens are dominated by `gh3.menuscript.draw` in the software renderer; the
main menu draws a full-screen collage plus 17 sprites and 11 texts, options
draws `Venue_BG` plus the poster, monster, tapes and 17 texts. The two VMs'
updates together are about 0.01 ms a frame (`options_vm` adds `anim_float` and
the focus/unfocus handlers only on input frames). The earlier song tick was
7.63–7.78 ms avg (docs/PERF.md after-stage baseline) and does not run either
menu VM. The wasm menu and a real browser were not timed.

## Gaps and guesses

- **Menu music and sounds**: no menu music; the menu queues the existing
  scroll/select SFX IDs, which hosts play if the SFX files are present; the
  options script's own `generic_menu_up_or_down_sound` records
  `ui_sfx_scroll` / `ui_sfx_scroll_add` through `SoundEventFast` but no audio
  is mixed. `Menu_Music_On` only runs its early return.
- **Unported items**: MULTIPLAYER, TRAINING and DEBUG MENU only show the
  hint; CAREER and CO-OP CAREER run their flow VMs in `docs/CAREER.md`. The options menu and the AUDIO, VIDEO, CONTROLLER,
  SAVE / LOAD and VIDEOS sub-screens are real and navigable (focus, ported
  setting handlers, the video list's script scrolling, locked/unlocked tag
  colours and persistence of the in-memory tags); MANAGE BAND, THE STORE, TOP
  ROCKERS and CHEATS only show the hint. On the sub-screens Calibrate Lag,
  Calibrate Whammy, SAVE GAME and LOAD GAME only show the hint (flow
  manager/calibration/memcard not ported). VIDEOS plays the transcoded movies
  and opens the credits screen (`docs/MOVIES.md`); locked videos do nothing as
  the script's `menu_bonus_videos_play_video` does. `destroy_*` (including
  `destroy_bonus_videos_menu`), `bonus_videos_go_back`,
  `options_select_manage_band` and `destroy_options_menu` do not run. The
  MENU only show the hint. The options menu, the AUDIO, VIDEO, CONTROLLER and
  SAVE / LOAD sub-screens and TOP ROCKERS are real and navigable (focus,
  ported setting handlers and persistence of the in-memory tags); MANAGE
  BAND, VIDEOS, THE STORE and CHEATS only show the hint. TOP ROCKERS skips
  the original flow's difficulty-select and setlist screens that came before
  it (its Back returns to options rather than to the setlist), and it only
  builds the `for_options = 1` score table, not the new-score band-name
  entry; on the sub-screens Calibrate Lag, Calibrate Whammy, SAVE GAME and
  LOAD GAME only show the hint
  (flow manager/calibration/memcard not ported), and `destroy_*` /
  MENU only show the hint. The options menu and the AUDIO, VIDEO, CONTROLLER,
  SAVE / LOAD and CHEATS sub-screens are real and navigable (focus, ported
  setting/cheat handlers and persistence of the in-memory tags and cheat
  globals); MANAGE BAND, VIDEOS, THE STORE and TOP ROCKERS only show the
  hint. On the sub-screens Calibrate Lag, Calibrate Whammy, SAVE GAME, LOAD
  GAME and Enter Cheat only show the hint (flow manager/calibration/memcard/
  guitar-code entry not ported), and `destroy_*` /
  `options_select_manage_band` / `destroy_options_menu` do not run. The
  MENU only show the hint. The options menu and the AUDIO, VIDEO, CONTROLLER,
  MANAGE BAND and SAVE / LOAD sub-screens are real and navigable (focus,
  ported setting handlers and persistence of the in-memory tags); MANAGE BAND
  reaches choose band and, for an existing band name tag, manage band. VIDEOS,
  THE STORE, TOP ROCKERS and CHEATS only show the hint. On the sub-screens
  Calibrate Lag, Calibrate Whammy, SAVE GAME, LOAD GAME, New Band, Rename Band
  and Delete Band only show the hint (flow manager/calibration/memcard/band
  name entry not ported), and `destroy_*` / `options_select_manage_band` /
  `destroy_options_menu` / the manage-band handlers do not run. Band saves
  are not loaded or written, so a fresh start has only empty slots. The
  global tag store is copied between VMs in Blood (main <-> sub) because
  `Vm` owns its tags; the original has one process-global store.
  MENU only show the hint. The options menu, the AUDIO, VIDEO, CONTROLLER and
  SAVE / LOAD sub-screens, and THE STORE's hub and seven category screens are
  real and navigable (focus, ported setting handlers, purchases from the
  starting campaign tags, and persistence of the in-memory tags for the
  session); MANAGE BAND, VIDEOS, TOP ROCKERS and CHEATS only show the hint.
  On the sub-screens Calibrate Lag, Calibrate Whammy, SAVE GAME and LOAD GAME
  only show the hint (flow manager/calibration/memcard not ported), and
  `destroy_*` / `options_select_manage_band` / `destroy_options_menu` do not
  run. The global tag store is copied between VMs in Blood (main <-> sub)
  because `Vm` owns its tags; the original has one process-global store.
  The store's band picker (`create_choose_band_menu`) is skipped, using
  `band1_info_p1_career` with `START_CASH` 0 and no named band; purchases
  update session tags only (no career/save/card), the 3D store viewport, band
  and guitar models are not drawn (black background, script viewport flags
  set), and menu music, streams and sound effects are not played.
  `LoadPak`/`UnLoadPak` and scene/achievement commands are state-only or
  no-ops (see `docs/OPTIONS.md`). The store rows are shifted half a row down
  by an empirical port adjustment to line up with the scripts' `hilite_pos`
  and the PS2 hub capture; the cause in `CBaseMenu::reposition` is not
  proven. Store captures were looked at; PS2 category footage was not
  compared.
- **Fonts**: `text_a5` and `text_A11_Large` are not on the disc; the options
  rows and title draw in `text_a4` via the original's `missing_font =
  text_a4` fallback (`docs/OPTIONS.md`). That is what the original does when
  a font is not loaded, not an invented layout. TOP ROCKERS uses
  `fontgrid_title_gh3`, `buttonsps2` (`buttonsxenon` mapped) and `text_a4`.
  `Vm` owns its tags; the original has one process-global store. All cheat
  rows are locked on a fresh tag store (no memcard); the warning pill's
  script condition is always false, and the cheat globals are not consumed by
  the Blood gameplay rules yet.
- **Fonts**: `text_a5`, `text_A11_Large`, `text_a3` and `text_a6` are not on
  the disc; the options/cheats rows, titles and warning textblock draw in
  `text_a4` via the original's `missing_font = text_a4` fallback
  (`docs/OPTIONS.md`). That is what the original does when
  a font is not loaded, not an invented layout.
- **Quickplay** previews the selected song as the setlist moves (and the
  career preview plays only on the setlist); the main menu and career
  non-list screens play menu music instead. The original's
  `PreloadRandomMenuSong` stream selection is approximated by the host's
  random menu track.
- **LaunchEvent** is called through a thin private-API helper in
  `menu_game.blood`; the proper public event call in `gh3.qb` is still
  missing (and `gh3.menuscript.focus_menu` has the dead `spawn("LaunchEvent")`
  bug). The `LaunchEvent` CFunc used by the scripts now falls back to the
  calling script's bound object when `target` does not resolve (needed by
  options_change_index); event auto-repeat, `pad_choose`/`pad_back` script
  handlers and the flow manager are still not interpreted, so the Blood menu
  maps the seven items and options Accept/Back itself.
- **Menu item order** relies on the script's creation order and the PS2
  `enable_button_cheats = 1`; if another subagent changes titles/highlight
  tables, re-run `menu_game_tests`. Focus movement uses `LaunchEvent` so the
  script's own labels/highlight table still win for the visuals.
- **No reset/destroy**: the main menu is built once and kept for the lifetime
  of `Game`; going into a song stops its VM updates and returning shows its
  retained state. The options VM is rebuilt on every OPTIONS entry (matching
  the original create/destroy flow) but its memory stays in `Game`; there is
  no graceful teardown of the pause menu created by `create_main_menu`.
- **Not compared with PS2 footage**; only the captured frames were looked
  at.

## Save/load memory-card dialogs (2026-12-31)

DATA SAVE / LOAD GAME and autosave run the original disc PS2 dialog scripts in
a dedicated fourth VM (`Game.save_ui`, `port/src/save_dialog.blood`, namespace
`gh3.save`): CHECKING... -> SAVING... -> SAVE SUCCESSFUL (or LOADING... ->
LOAD SUCCESSFUL), with ERROR / RETRY / CONTINUE (save) or CANCEL / RETRY
(load), Dialog_Highlight focus and SELECT / UP-DOWN helper pills. The host
persistence is unchanged (`GH3S` file / localStorage; hosts write/read on
`gh_save_request`/`gh_load_request` during SAVING.../LOADING... and ack with
`gh_save_ack`/`gh_load_ack`). Timings: checking 2000 ms for save (video) and
3000 ms for load (script), saving/loading 3300 ms (video; load is a guess),
success 1000 ms plus 5 game frames; ERROR waits for input. The dialog draws
above the current phase and blocks its input until closed; a successful load
rebuilds DATA. Flow API: `gh3.save.request_save(mut g, autosave)`,
`gh3.save.request_autosave(mut g)`, `gh3.save.request_load(mut g)`,
`gh3.save.busy(g)`; existing `g.save_req`/`g.load_req` use still works.
The overlay `Game.save_msg`/`draw_save_feedback` was removed. The dialog
art/font mapping added `BOOT_BRICK_TEXTBOX` to `art.bin` (index 781, 132 MB)
and replaced the unused `Encore_Arm_01` texture alias to keep the 527-entry
table. See `docs/PERSISTENCE.md` for the state machine, PAL-vs-NTSC wording
difference, captures and tests. `gh_size()` is 6,895,480 bytes (6.58 MiB).

## Band management and store picker (2026-12-30)

MANAGE BAND (options row 3) now runs the full band flow:
`create_choose_band_menu` -> `create_enter_band_name_menu` (new band) ->
back to choose band with the name shown -> `create_manage_band_menu` ->
`create_enter_band_name_menu` (Rename, which the original resets empty) or
`create_confirm_band_delete_menu` (Delete; NO/Back to manage, YES resets the
band tags and returns to choose band). THE STORE (options row 6) opens
`create_choose_band_menu` as its band picker first
(`options_choose_band_for_store_fs`); choosing a named band or naming a new
one opens `create_store_menu` with that band's `current_band`, and the store
hub's Back returns to the picker (`go_back_to_where_you_came_from`), whose
Back returns to options. `MenuState` gains `band_mode` and
`store_from_picker`; `sub_vm` kinds `SUB_ENTER_BAND_NAME` and
`SUB_CONFIRM_DELETE`; step codes 6..15 for the band transitions (see
`options_sub.blood`/`options_band.blood`). The scripts' flow-manager calls
are stopped by `menu_flow_locked = 1` in `sub_vm`.

Input for band name entry: Up/Down cycle the character, Right adds it
(NEXT), Accept/Enter or Start confirms (ACCEPT), Back removes the last
character or leaves at the first. The original binds green/accept to NEXT
and Start to ACCEPT; the port maps accept to the Start ACCEPT action and
Right to NEXT because keyboard hosts have no key for input bit 8. Direct
letter keys are not implemented (a host text hook or Start key is the
minimal missing piece; hosts were not changed).

`tools/build_qb.py` now compiles 356 scripts (1,196,507 bytes, 38,877
instructions, 2,617 constants, 44,866 struct fields, 648 globals); the 34
new scripts and six new commands (`GetTrueStartTime`,
`StringRemoveTrailingWhitespace`, `CasttoInteger`, `GetLocalSystemTime`,
`NetSessionFunc`, `printscriptinfo`) are listed in `docs/OPTIONS.md`.
`tools/build_art.py` appends seven dialog/autosave/underline images after
the store art (indices 379..385; 386 images in all, earlier indices
unchanged). `gh_size()` was 6,233,984 bytes (5.95 MiB) with the three VMs
at that point; the save dialog's fourth VM brings it to 6,895,480 bytes
(6.58 MiB) and `art.bin` to 781 images (132 MB).

Verification in this worktree: `python3 tools/build_qb.py`,
`python3 tools/build_art.py`, `blood check`,
`BLOOD_NO_VERDICT_CACHE=1 blood test` (190 tests, all pass)
`tools/verify_port.sh` (web wasm and native build) and
`tools/check_songs.sh 59 59 3`. Captures with `tools/capture.sh -m -o
../tmp/cap_band3` (MANAGE BAND new/rename/delete) and `../tmp/cap_storepick`
(THE STORE picker new band -> store -> picker -> options) were converted to
PNG and looked at; they show the screens and text described in
`docs/OPTIONS.md`. Not compared with PS2 footage; no PS2 band-entry or
delete capture was available. The manage band name is drawn above its dark
underline because `menu_script.blood` now draws text after sprites at equal
z_priority (a guess at the original's tie-break; see docs/OPTIONS.md).


## Quickplay (2026-12-31)

Main menu QUICKPLAY now runs the disc's quickplay scripts through the quickplay
flow VM (`SUB_QUICKPLAY = 19`) instead of the plain Blood song list:
`quickplay_select_difficulty_fs` (`create_select_difficulty_menu`) ->
`quickplay_setlist_fs` (`create_setlist_menu` on `GH3_General_Songs`, 8 tiers,
plus the BONUS tab on `GH3_Bonus_Songs`) -> `quickplay_start_song` ->
existing WAIT/PLAY song start. After the song the original
`quickplay_win_song_fs` newspaper, `quickplay_detailed_stats_fs`,
`quickplay_toprockers_fs` new-score initials entry, `quickplay_autosave_fs`
(shared memcard stub) and `quickplay_fail_song_fs` screens run in the flow
manager. The old plain list is kept only for the no-`qb.bin` fallback. Input
bits 15/16 (`pad_option`/`pad_option2`) were added to both hosts and capture
(Tab/Backspace) for the BONUS/SETLIST tabs. `gh_size()` is 6,253,304 bytes.
Details, tags, tests, captures, comparisons and the pause gap are in
`docs/QUICKPLAY.md`.
