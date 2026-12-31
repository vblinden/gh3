# Movies and credits

`OPTIONS -> VIDEOS` now plays the disc's movies and opens the CREDITS screen.
The disc's own `menu_bonus_videos_play_video`, `PlayMovieAndWait`,
`pre_movie_cleanup`, `post_movie_reset`, `PauseFullScreenMovie`,
`UnPauseFullScreenMovie` and `create_credits_menu` scripts run in
`MenuState.sub_vm`; only the decoding and presentation are in the hosts.

## From the disc

`disc/MOVIES/` has 25 PSS files (331,546,724 bytes) with MPEG-2 video
(640x448, 29.97 fps, 4:3 display, 814 s in total) and a private stream 0xBD
holding an `SShd`/`SSbd` header and PS2 SPU2 ADPCM audio (codec 0x10,
22,050 Hz stereo, 32-byte interleave; `DEFAULT.PSS` is 48,000 Hz). ffmpeg's
MPEG-PS demuxer does not see that audio stream, so `tools/build_movies.py`
demuxes the PES packets and decodes each channel with ffmpeg's VAG decoder
(`-f vag`, the same PS2 ADPCM), then encodes Ogg Vorbis with `oggenc`.

Movie names in the scripts map to the 8.3 PSS files:

| Script name (`movie =`) | File | Script name | File |
|---|---|---|---|
| `sexpistols` | `SEXPISTO.PSS` | `singleplayer_06` | `SINGL_06.PSS` |
| `brettmichaels` | `BRETTMIC.PSS` | `singleplayer_07` | `SINGL_07.PSS` |
| `slash` | `SLASH.PSS` | `singleplayer_08` | `SINGL_08.PSS` |
| `tommorello` | `TOMMOREL.PSS` | `singleplayer_end` | `SING_END.PSS` |
| `intro` | `INTRO.PSS` | `coop_01`..`coop_06` | `COOP_01.PSS`..`COOP_06.PSS` |
| `singleplayer_01`..`05` | `SINGL_01.PSS`..`SINGL_05.PSS` | `atvi`, `ro_logo`, `ns_logo`, `budcat` | `ATVI`, `RO_LOGO`, `NS_LOGO`, `BUDCAT` |
| | | `default` | `DEFAULT.PSS` |

The first 20 names are `$bv_text_array[1..20].id` (with `slash` lower-case
for playback) and the same order as `gh3.campaign.MOVIE_ID`; the last five
are the boot movies (`bootup_menu_flow.qb.q`). `save`/`unlock` tags use the
same QbKeys, so `PlayMovieAndWait {movie = <name>}` is the hook for career
completion and end-credit movies later.

## Building the movie assets

```sh
python3 tools/build_movies.py          # --only name,name, --force, --jobs N
```

This writes (all gitignored, like the other generated media):

- `port/web/data/movies/<name>.ghm` — GH3M container: 320x240 baseline JPEG
  frames at 12 fps (`ffmpeg -c:v mjpeg -q:v 6`, Lanczos scale), little-endian
  header: `0 "GH3M"`, `4 u16 width`, `6 u16 height`, `8 u16 fps_num`,
  `10 u16 fps_den`, `12 u32 frame_count`, `16 u32 flags`, `20 u32
  offsets_offset (=24)`, then `frame_count+1` u32 absolute frame offsets
  followed by the JPEG frames. 72.7 MB for all 25 titles.
- `port/web/data/movies/<name>.ogg` — stereo Vorbis at the source rate,
  `oggenc -q 2` (about 2.2 MB in total).
- `port/web/data/movies.json` — name/video/audio manifest for the browser.
- `port/src/movies_meta.blood` and `port/native/movies_meta.h` — names and
  durations (committed; regenerated deterministically by the script).

The script probes every PSS duration and writes the two metadata files even
with `--only`; existing media is kept unless `--force`. It needs `ffmpeg`,
`ffprobe` and `oggenc` (the same tools as `build_songs.py`) and takes about
half a minute for all 25 titles on the M4 Pro here. Without the generated
files the movie scripts still run their clock and finish, but the hosts draw
black and play no sound.

## Blood side

- `port/src/movie.blood` (`gh3.movie.State`, inside every `Vm`): active
  movie, slot, name QbKey/index, elapsed ms, duration, paused, aborted,
  looping, serial and the preload fields. `gh3.qb.update` advances it by the
  update's `dt` while active and not paused, so the movie clock is driven by
  the same frames as the scripts (60 Hz in the menus).
- `port/src/movie_cmds.blood` implements the CFuncs PlayMovie, KillMovie,
  IsMoviePlaying, PauseMovie, ResumeMovie, GetButtonsPressed (`startanda` =
  held Start/A bits 8/13; the script's NotHeld logic asks for a release before
  a second press skips), bare `domorph` (bound element, blocking until the
  morph completes as `Front::CScreenElement::CallMemberFunction` does),
  MathFloor, PreLoadMovie/StartPreLoadedMovie/isMoviePreLoaded, WasMovieAborted,
  SeekMovie and StopLoopingAndFinishMovie. Push/PopAssetContext,
  StartRendering_C/StopRendering_C, ClearSceneGraph, ResetPulseEvents,
  setsoundbusseffects, Open/CloseContentFolder/GetContentFolderState, notcd,
  GetDisplaySettings, GetHeapSize, the memory/heap and pak-map calls,
  MemPush/PopContext, Push/PopMemProfile and TerminateObjectsScripts are
  state-only/no-ops where the movie and credits scripts call them.
- `PlayMovieAndWait` runs the disc's script: pre_movie_cleanup (the port's
  `start_flow_manager`/`shut_down_flow_manager` are no-op stubs because there
  is no script flow manager; `PendingPakManLoads` reports nothing pending and
  `GetPakManCurrent` names `z_soundcheck`), PlayMovie, post_movie_reset, wait
  2 game frames, the IsMoviePlaying/GetButtonsPressed loop (KillMovie on
  Start/A), wait 2 game frames, fadetoblack off, mark_safe. The video screen
  is not torn down; when the handler returns it spawns `Menu_Music_On` and
  refocuses `mbv_vmenu`.
- `menu_bonus_videos_play_video` is launched as the focused row's `pad_choose`
  handler (row child of `mbv_vmenu`); `menu_step_sub` no longer handles Enter
  itself. Locked rows do nothing (the script's own `bv_should_gray_out_selection`
  test), CREDITS returns `SUB_STEP_OPEN_CREDITS`, and the game builds
  `SUB_CREDITS`. While a slot-0 movie is active (or was at the start of the
  tick), menu input is ignored so the skip press cannot also activate a
  menu item; after the movie ends the videos screen remains in `sub_vm` with
  its scroll position.
- `PauseFullScreenMovie` / `UnPauseFullScreenMovie` route through
  IsMoviePlaying / PauseMovie / ResumeMovie and are tested on the same VM.
- `gh_stat` adds 27 movie active (slot 0), 28 movie index (0..24, -1 none),
  29 movie time ms, 30 paused, 31 serial (incremented by every PlayMovie);
  `menu_music_active` turns the menu stream off while a movie plays.

## Credits (`create_credits_menu`)

Entering CREDITS from VIDEOS builds the disc's `create_credits_menu` in the
same `sub_vm` (`SUB_CREDITS`, with `menu_flow_locked = 1`). It creates the
`credits_backdrop` (`endcredits_BG`), `mc_scroll`/`mc_vmenu`, the BACK helper
and spawns `scrolling_list_begin`. The compiled list scripts
(`scrolling_list_init_credits`, `scrolling_list_add_item`,
`scrolling_list_queue_next_item`, `fade_in_credit_item`, `start_team_photos`,
`fadein_team_photos`) run from the disc bytecode and the `$credits` array
(about 900 entries of headings, body, small and title lines, empty spaces,
rate changes and photo texture arrays). `scrolling_list_move_item` is the one
port replacement: the disc script blocks in the bare `domorph` member call for
the whole 14 s scroll, which leaves about 24 items (and their threads) alive
and overflows the VM's 16 threads. The port's version (assembled in
`tools/build_qb.py`) starts the same morph with the non-blocking
`DoScreenElementMorph`, and `gh3.qb.update` calls
`gh3.screen.destroy_finished_credits_items` after the morph completes to do
the `DestroyScreenElement` the disc script did after `domorph` returned.
Bare `domorph` itself is still implemented as a blocking command for other
scripts. `fade_in_credit_item` raises alpha; `queue_next` adds the next entry
once the current one enters; `MathFloor` handles rate changes. The text block's
`internal_scale` (credits scales 1.0/0.8/0.7/0.65 in options, 0.8/0.65/0.55/0.6
for end credits) now affects wrapping, measured height and glyph size in
`screen.blood`/`menuscript`.

The art is appended after every earlier image in `art.bin`:
`ENDCREDITS_BG` plus `ENDCREDITS_PHOTO_01..78` from
`expanded/images/endcredits/` (the two motorcycle images are not named by the
credits script and are not packed). `art.bin` grows to 466 entries / 70.2 MB;
`menu_script.blood`'s `TEXTURES` maps `endcredits_BG` and
`endcredits_photo_01..78` to them. Back returns to VIDEOS on CREDITS row 0;
when `credits_list_container` is destroyed at `endoflist`, the same Back
step is taken (the flow-manager call is ignored because of the lock).

## Hosts

Native (`port/native/movie.c`, `audio.c`, `main.c`; `capture.c` too):

- `movie_render(g, fb)` reads gh_stat 27..31, loads
  `web/data/movies/<name>.ghm` (or `$GH3_MOVIES_DIR`), decodes the current
  JPEG frame to RGBA with `stb_image.h` (v2.34, public domain/MIT, compiled
  with `STBI_ONLY_JPEG` in `stb_image_impl.c`) and bilinear-scales it into
  the 960x540 framebuffer. Missing files draw black.
- `audio_movie(index, active, paused, time_ms, serial)` requests a background
  `stb_vorbis` decode of `web/data/movies/<name>.ogg` on the existing loader
  thread, mixes the clip into the SDL callback, seeks to the movie clock at
  start/after a drift >100 ms and pauses when paused. Menu music fades off
  (stat 19) while a movie plays.
- `main.c` calls `movie_render` and `sync_audio` (which calls `audio_movie`)
  every frame; `capture.c` calls `movie_render` so captured menu frames show
  the movie. The native build scripts compile and link `movie.c` and
  `stb_image_impl.c`.

Web (`port/web/main.js`, `mixer.js`):

- `syncMovie()` sends movieSync messages to the mixer every active frame
  (and on state changes), fetches the `.ghm` and decodes only the current
  frame with `createImageBitmap(blob)` (Image fallback), and draws the bitmap
  over the frame using the same widescreen/4:3 presentation as the menu
  framebuffer. It fetches the `ogg` once per movie serial, `decodeAudioData`s
  it and sends the stereo clip to the worklet.
- `mixer.js` mixes the movie clip from the movie position, applies
  pause/resume, corrects drift >120 ms and starts clips at the requested time.
  `data/movies.json` is loaded with the other name lists; a missing file
  leaves the movie black/silent.

## Verified here

- `BLOOD_NO_VERDICT_CACHE=1 blood test`: 193 tests pass. New/changed:
  `port/src/movie_tests.blood` checks movie metadata, the State clock /
  pause / seek / kill / preload path, builds/draws the credits screen with a
  white atlas (no missing font/texture) and scrolls it for 25 s (1500
  updates) with at most 16 live threads, reaping finished items;
  `options_videos_tests.blood`
  checks Enter on CREDITS builds `create_credits_menu` with the backdrop,
  menu, BACK helper, scrolling item fade/move, Back to VIDEOS, locked rows
  doing nothing, INTRO launching `menu_bonus_videos_play_video` ->
  PlayMovieAndWait with the movie active, pause/resume commands, release then
  Start/A skipping the movie via KillMovie, and the videos menu still intact.
- `node tools/test_mixer.mjs`: menu tests plus a second mixer checking the
  movie clip starts at the requested time, pauses, resumes, seeks and stops.
- `tools/capture.sh -m ...` looked at as PNG:
  - VIDEOS screen (existing list, INTRO row 5 highlighted after 5 Downs);
  - CREDITS at frames 200 and 380 after Enter: the `endcredits_BG` artwork
    (clouds/motorcycles) and the first title `Developed by Budcat Creations`
    fading in and scrolling up, with the BACK pill;
  - INTRO movie frames at 300/600 after Enter: real decoded 320x240 MJPEG
    frames of the intro (dream/sea and the devil figure), stretched to the
    logical 960x540 framebuffer;
  - after release then Enter at frame 160: frame 190 shows the VIDEOS screen
    again with INTRO highlighted and no leftover movie frame.
- Native headless run (`SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`, menu
  script to INTRO, skip, `GH3_QUIT_FRAME`) exits 0 with the movie audio
  loader/mixer active. The native build and the wasm build pass
  `tools/verify_port.sh`; `tools/check_songs.sh 59 59 3` passes.
- Browser (wasm) in headless Google Chrome: navigating the main menu to
  OPTIONS -> VIDEOS -> INTRO started `PlayMovieAndWait`; `gh_stat` 27..31 were
  active/index 4 with time advancing, `window.__gh.movie.bitmap` was a
  320-wide ImageBitmap, `intro.ghm` and `intro.ogg` were fetched from the
  server, the AudioContext was running, and the canvas showed the decoded
  intro frame in the 4:3 presentation; then Enter skipped the movie and the
  canvas returned to the VIDEOS screen. A second browser run opened CREDITS
  and its screenshot showed the `endcredits_BG` art and scrolling
  `Developed by Budcat Creations` with the BACK pill.
- `node tools/test_mixer.mjs` also runs (`menu` and movie mixer checks).

## Not verified / limits

- No PS2 footage comparison of the movie picture or credits layout; the port
  stretches the 4:3 source over the logical 16:9 framebuffer so the existing
  4:3 host presentation (default `ps2_widescreen = 0`) shows the source
  aspect and widescreen fills 16:9. The original hardware letterbox/overscan
  was not measured.
- Movie audio was decoded and mixed by code, fetched and decoded in the
  browser and exercised headlessly, but was not listened to by ear in either
  host; audio/video sync was not measured with an instrument.
- Only slot 0 fullscreen presentation is drawn/played; a second simultaneous
  movie slot (slot 1 end-credits background) is tracked as state but not
  presented. `PreLoadMovie`/`StartPreLoadedMovie` are simple bookkeeping and
  the custom slot-1 `Fret_Flames` movie is not in the 25 PSS files.
- The options CREDITS screen (`$end_credits = 0`) is implemented and tested;
  the end-credits mode (`$end_credits = 1`, used by the career end credits
  and its z_credits venue) is the same script but was not exercised here, and
  the career/reward flow that starts it is another pass. Team photos appear
  only where the credits script's texture arrays occur; they were not reached
  in the captures above (the photo textures are packed and mapped).
- `create_credits_menu`'s small text/font metrics use the port's `text_a4`
  glyphs and internal scale; no PS2 capture comparison was made. Extra
  commands (`PreLoadSoundStream`, etc.) and a second movie are not ported.
