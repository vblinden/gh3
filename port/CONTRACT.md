# How the parts of the port fit together

Blood package `gh3` in `port/`. Each part owns its files; change another part's file only through its owner.

| Part | Files |
|---|---|
| Songs | `tools/build_songs.py`, `port/src/songs_meta.blood` (generated), `port/assets/charts.bin`, `port/web/data/audio/`, `port/web/data/sfx/` |
| Art | `tools/img.py`, `tools/build_art.py`, `port/src/art_meta.blood` (generated), `port/assets/art.bin` |
| Rules | `port/src/play.blood` (`gh3.play`), `port/src/boss.blood` (`gh3.boss`), `docs/GAMEPLAY.md` |
| Highway and HUD | `port/src/highway.blood`, `port/src/hud.blood`, `port/src/boss_hud.blood`, `docs/HIGHWAY.md` |
| Hosts | `port/native/`, `port/web/`, `port/build-*.sh`, `tools/verify_port.sh`, `tools/capture.sh` |
| Stage and models | `tools/scene.py`, `tools/build_stage.py`, `tools/qbtext.py`, `port/src/stage.blood`, `port/src/stage_meta.blood`, `port/src/stage_draw.blood`, `port/src/band_game.blood`, `docs/SCENE.md`, `docs/STAGEDRAW.md`, `docs/BANDGAME.md` |
| Band character data and store 3D | `tools/chars.py`, `tools/build_band.py`, `tools/build_guitars.py`, `port/src/band.blood`, `port/src/band_draw.blood`, `port/src/band_meta.blood`, `port/src/store_draw.blood`, `port/src/store_meta.blood`, `docs/BAND.md`, `docs/BANDDRAW.md`, `docs/STORE3D.md` |
| Glue | `port/src/state.blood`, `port/src/draw.blood`, `port/src/venue.blood`, `port/src/game.blood` |
| Scripts, menus, options and store | `port/src/qb.blood`, `port/src/screen.blood`, `port/src/menu_game.blood`, `port/src/menu_script.blood`, `port/src/loading.blood`, `port/src/options_sub.blood`, `port/src/options_store.blood`, `port/src/options_store_cmds.blood`, `port/src/career_script.blood`, `port/src/career_cmds.blood`, `port/src/coop_career.blood`, `port/src/coop_career_script.blood`, `port/src/quickplay_script.blood`, `port/src/save.blood`, `port/src/save_dialog.blood`, `tools/build_qb.py`, `docs/SCRIPT.md`, `docs/MENUSCRIPT.md`, `docs/OPTIONS.md`, `docs/MENUFLOW.md`, `docs/CAREER.md`, `docs/QUICKPLAY.md`, `docs/PERSISTENCE.md` |

Big data (`charts.bin`, `art.bin`, `stage.bin`, `band.bin`, `qb.bin`) is **passed into every tick as a slice**
and never copied into `Game`, so `Game` stays small (about 6.9 MiB with the boss state, the main, options,
sub-screen and save-dialog VMs in `MenuState`/`Game.save_ui`, two `Play`/`Highway` pairs and 2P state;
docs/MENUFLOW.md, docs/CAREER.md). `MenuState` is about 1.93 MB, one `Vm` about 643 KB, and the save dialog
adds one `Vm` (`Game.save_ui`); `Game` is about 6.9 MB with the current scripts.
Everything is little endian. Times are milliseconds, `i32`. An empty `stage` slice (missing `stage.bin`) keeps
the dark backdrop behind the highway (docs/STAGEDRAW.md); an empty or invalid `band` slice (missing `band.bin`)
omits the guitarist; an empty `qb` slice (missing `qb.bin`) keeps the plain song-list menu. `qb.bin` is built
by `tools/build_qb.py` and holds the compiled menu, options sub-screen, store, movie/credits and HUD scripts
(docs/SCRIPT.md, docs/MENUFLOW.md, docs/MOVIES.md). The movies and credits add the movie state (`gh3.movie.State`
in every `Vm`), `port/src/movie_cmds.blood`, the `SUB_CREDITS` screen and the 79 end-credits images appended to
`art.bin`; the boss HUD adds 34 `battle/` images after the credits, and the save dialog appends
`BOOT_BRICK_TEXTBOX` (the original `brick_textbox_bg`) last. In total `art.bin` has 781 images (about
132 MB decoded) and `qb.bin` has 917 current menu/options/store/movie/career/co-op/PS2-dialog scripts
(2,190,166 bytes; see the build output).

## charts.bin

`u32 "GH3C"`, `u32 songs`, then one 128-byte record per song, in the order of `gh3_songlist` without the lag tests:

| Offset | |
|---|---|
| 0 | `u32` QbKey, `i32` end ms (`get_song_end_time`: last expert note, guitar or rhythm), `i32` gem_offset, `i32` input_offset |
| 16 | `f32` guitar volume dB, `f32` band volume dB, `f32` hammer_on_measure_scale (the default if the song has none), `u32` flags (1 boss, 2 tutorial, 4 has rhythm track, 8 has co-op note tracks) |
| 32 | 4 × (`u32` offset, `u32` count): notes easy, medium, hard, expert; item `i32 time, i32 length, u32 mask` |
| 64 | 4 × (offset, count): star phrases (normal songs) or the guitar `starbattlemode` battle phrases (boss songs); item `i32 time, i32 length, u32 notes` |
| 96 | (offset, count): fret bars; item `i32 time` |
| 104 | (offset, count): time signatures; item `i32 time, u32 numerator, u32 denominator` |
| 112 | (offset, count): sections; item `i32 time, u32 QbKey, u32 name offset, u32 name length` |
| 120 | `u32` boss block offset, `u32` magic `"GH3B"` for the three boss songs; zero for every other song |

Offsets count from the start of the file.

After the 128-byte records the file has an optional extension: `"GH3X"`, `u32 song count`, then a 192-byte
directory per song (`3 parts × 4 difficulties × 2 arrays × 8 bytes`; array is `u32 offset, u32 count` in
bytes from file start), then the note/phrase arrays. Parts are 0 rhythm, 1 co-op guitar, 2 co-op rhythm; each
difficulty has notes/stars arrays with the same item layout as the base record. The footer is `u32` extension
offset then `"GH3X"`. `gh3.songs.coop_notes(song)` / `rhythm_track(song)` are the record flag bits 8 / 4;
`Play.start_part` part 0..3 selects base guitar / rhythm / co-op guitar / co-op rhythm, falling back to the base
record when an extension array is absent or empty. The extension also carries rhythm arrays for songs whose
`rhythm_track` display flag is 0 (73 songs have rhythm data; 2 songs have co-op arrays: `one` and
`thrufireandflames`).

### Boss block
For `bossslash` (kind 1), `bosstom` (2) and `bossdevil` (3) an aligned block follows the ordinary blobs (and
before the GH3X extension). Header 32 bytes: `u32 magic "GH3B"`, `u32 kind`, `i32 death_time` (the song scripts'
`boss_battle_begin_deathlick` event), `i32 meter_end` (the HUD `update_battle_death_meter` hardcoded time),
`i32 devil_start` (marker 37 time, else -1), three zero `u32`. Then 4 × 16 bytes for easy..expert:
`u32 rhythm_notes_offset, count` (`song_rhythm_<d>`, item `i32 time, i32 length, u32 mask`) and
`u32 rhythm_phrases_offset, count` (`rhythm_<d>_starbattlemode`, item `i32 time, i32 length, u32 notes`).
Record bytes 120..127 hold the block offset and `"GH3B"` (zero otherwise). `songs_meta.blood` also generates
`boss_kind`, `boss_death_time`, `boss_meter_end` and `boss_devil_start`.
## art.bin

`u32 "GH3A"`, `u32 images`, then per image 16 bytes: `u32` QbKey of the name, `u16` width, `u16` height, `u32` offset,
`u32` zero. Pixels are RGBA, 8 bits each, alpha 0..255, top row first. `art_meta.blood` has one constant per image:
`pub const HUD_ROCK_BODY: u32 = <index>`. The table is append-only: indices 0..311 are the original loose images,
312..316 the five font atlases, and `tools/build_art.py` appends after them: 317..460 the options, store, top-rockers,
calibration and career/reward images, 461..550 the 90 newspaper character photos (`Mag_Photo_Guitarist_*`), the
21 career flow-state pak images, the 79 end-credits images, `BEAT_GAME_BG`, and finally 34 battle/boss images at
the end (cards `ICON_ATTACK_*`, `BATTLE_HUD_WHAMMY_BAR`, `BATTLE_DEATH_METER*`, `BATTLE_ALERT_*`). In total
`art.bin` has 781 images (about 132 MB decoded).

## band.bin

`tools/build_band.py` packs one character (Axel) for the renderer: header of 64 bytes (`"GH3B"`, version 1, counts and
table offsets), bones (36 bytes: name, parent, translation, conjugated rotation), meshes (20 bytes), vertices
(32 bytes: position, uv, normal or colour, four bone indices and weights of 32), triangles (`u16[3]`), textures
(name, size, RGBA offset) and clips with key tracks. Exact layout, counts and the clip names are in `docs/BAND.md`.
`gh3.bandgame.draw_view` (docs/BANDGAME.md) places Axel at the venue's `guitarist_start` waypoint with the stage
camera and draws him into the shared depth buffer between the venue's opaque and blended passes.

`tools/build_band.py` also calls `tools/build_guitars.py` and appends the store 3D data after the Axel blob (layout
and meaning: `docs/STORE3D.md`). Header words 52 and 56 (previously zero) hold the absolute offset and length of the
`"GH3D"` store section, and word 48 now holds the whole-file length so `gh3.band.valid(band)` still passes for the
game. The GH3D section has 48-byte header, a 40-byte character record table (76 standalone GH3B blobs: all
`musician_body` guitarist variants, 8 base profiles outfit 1/2 x 4 styles, Fowlvis/Robot x 4, Slash/Morello x 1,
Satan x 2, each 72 bones with all of its profile's `stance_frontend.idle` clips), a 32-byte guitar record table
(112 standalone GH3B blobs: every `musician_instrument` mesh with `gh3_guitar.ske`'s 80 bones and no clips), a
32-byte light record table (16 directional lights of the three store groups from z_soundcheck_gfx.qb.q; header
words 32/36 hold count/offset) and a one-venue `GH3S` stage blob for z_soundcheck (177 leaves, 67 textures, 2
waypoints). `band.bin` is 115,359,936 bytes. `store_meta.blood` is generated with the counts, sizes and waypoint
QbKeys. Hosts need no change: they already pass the `band` slice. `gh_tick` calls `gh3.storedraw.draw_scene`
before `gh3.menuscript.draw_depth` when the open sub-screen is `SUB_STORE`; `Game` grew by the new store `Vm` fields
and per-element `z3d` fields (docs/STORE3D.md).

## stage.bin

`port/assets/stage.bin` is generated by `tools/build_stage.py` from `expanded/` (never commit it). Full field
notes, verified facts and guesses are in `docs/SCENE.md`; `port/src/stage.blood` is the bounds-checked reader
(`gh3.stage.venue`, `leaf`, `vertex`, `triangle`, `texture`, `texel`, `camera`, `camera_key`, `group`,
`waypoint`, `song`, `note`, `beat`, `find_venue`, `find_song`, `valid`). All offsets are absolute file offsets.
`port/src/stage_meta.blood` has venue, camera-group, band-waypoint and camera-control QbKey constants.

Header 20 bytes: `u8[4] "GH3S"`, `u32` version 1, `u32` venue count (8), `u32` song count (90), `u32` song
table offset. The venue table at offset 20 is 64 bytes per venue: 16 × `u32` (venue QbKey; leaves offset/count;
vertices offset/count; triangles offset/count; texture table offset/count; cameras offset/count; groups
offset/count; waypoints offset/count; zero).

- Leaf, 48 bytes: `4f` bounding sphere; `u32` first vertex, count, first triangle, count; `u32` texture (or
  0xFFFFFFFF), flags, name QbKey, `ref = aref | fix << 8 | method << 16`. Flags: low 4 bits blend mode 0..6;
  0x10 CLAMP_U; 0x20 CLAMP_V; 0x40 ALPHA_TEST; 0x80 NO_ZTEST; 0x100 BILLBOARD; 0x200 TCC; 0x400 DYNAMIC
  (node not created at start). Triangle indices are local to the leaf.
- Vertex, 24 bytes: `f32 x,y,z,u,v` and `u8 r,g,b,a`. Billboard leaf positions are local corner offsets from
  the leaf sphere centre.
- Triangle, 8 bytes: `u16 a,b,c,0`.
- Texture table entry, 16 bytes: `u32 pixels offset`, `u32 palette offset` (0xFFFFFFFF for direct RGBA),
  `u16 width`, `u16 height`, `u32 levels` (bit 31 set = RGBA8888 pixels, bit 31 clear = 8-bit palette indices).
  Indexed palette is 1024 bytes RGBA (256 entries); direct levels are RGBA8888. Level k size is
  `max(1,width>>k) * max(1,height>>k)` texels, levels stored consecutively from the pixels offset.
- Camera, 272 bytes: `u32 kind, u32 control QbKey, u32 flags, u32 key_count | key_flags << 8`; 8 × `f32`
  orbit angle, step time, step number, final rot time, step dir x,y,z, gpu; 4 keys of 56 bytes: 10 × `f32`
  (pos xyz, quat xyzw, horizontal fov degrees, screenoffset xy) and 4 × `u32` (lockto target, locktobone,
  lookat target, lookatbone). Key flags: bit 0 has lookat, bit 1 has screenoffset. Targets world 0,
  guitarist 1, bassist 2, vocalist 3, drummer 4; bones none 0, chest 1, head 2, pelvis 3, neck 4, body 5.
  Unused key slots are zero.
- Group, 8 bytes: `u32 first camera index`, `u32 count`. 29 single-player camera groups per venue in
  `stage_meta.GROUPS` order; `_2p` lists are not packed.
- Waypoint, 32 bytes: `u32 name QbKey`, `f32 pos x,y,z`, `f32 angles x,y,z`, `u32 zero`. The six band start
  waypoints are first; other waypoint nodes follow sorted by QbKey.
- Song, 24 bytes: `u32 song QbKey`; notes offset/count; beats offset/count; zero. Note: `3i` time ms, MIDI
  note, length ms (`<song>_cameras_notes`). Beat: `i32` ms of `lightshow_notes` note 58 (downbeat).

All 90 songs have a record (16 tutorials/synctests have empty arrays). `python3 tools/build_stage.py check` validates offsets,
bounds, enum values and zero padding, and requires every venue's base camera group to contain world cameras of the
closeup, mid, longshot and stage types; `build_stage.py` also rejects a playable song with no camera notes. Every venue
therefore has camera data and every playable song has notes/downbeats, covering every venue × song pair.

`gh3.stage_draw.render` / `draw` / `view_at` (docs/STAGEDRAW.md) draw the venue selected by the scripts'
`$current_level`/`$g_last_venue_selected` through `gh3.venue`/`MenuState.level`/`Game.level` (career, co-op and quickplay),
falling back to the song's career-tier venue (`venue_of`) when nothing valid is selected. They follow the song's camera notes
and downbeat cuts, aim look-at keys at band waypoints, load level-0 texture data and draw the static leaves into
`Game.fb`/`Game.depth` with `gh3.raster` ahead of the highway. `Game.depth` (`f32[518400]`) and `Game.verts`
(`ClipVertex[4096]`) are scratch; `Game` stays about 6.25 MiB (`gh_size()` is 6,252,808 bytes).

## Career and global tags

`port/src/career.blood` (namespace `gh3.career`) holds the single-player career
rules, original global tag names and per-difficulty snapshots.
`port/src/career_script.blood` bridges `MenuState.sub_vm` to the disc's career
flow VM (`SUB_CAREER`): it seeds the script globals/tags from `CareerState`
and the main VM tags, runs the real `start_flow_manager` /
`ui_flow_manager_respond_to_action`, dispatches pad edges to the scripts' own
handlers and maps the transitions that would enter gameplay or unported
screens (`CF_START_SONG`, `CF_RETRY_SONG`, `CF_OPEN_MENU`, `CF_BACK_MAIN`).
`port/src/career_cmds.blood` implements CFUNCS 151..177 (movie hook, string
and array commands, screen ID resolution, etc.). The screens themselves
(difficulty, setlist, song ended, newspaper, cash reward, encore confirmation,
fail, boss help) are the original disc scripts drawn by `menu_script.blood`
from `art.bin` (docs/CAREER.md). `CareerState` also carries the last song's
`last_score`, `last_base_score`, `last_notes_hit`, `last_notes_total`,
`last_best_run`, `last_health` and `flow_focus` for the reward screens.

The main menu CAREER item opens `SUB_CAREER`; a fresh save enters the disc's
`career_enter_band_name_fs` (band-name keyboard) and a save with any named
band enters `career_choose_band_fs`, then difficulty select. The chosen band
slot persists in the `current_band` global and `Progression.current_band` tag
and in `band<N>_info_p1_career` name/unique-id/cash tags. A career song runs
the existing WAIT/PLAY/WON/FAILED flow and calls `gh3.career.song_won` on a
win, which updates `career_song*_tier*`, `careertier*`,
`band*_info_p1_career.cash`, `achievement_info`, reward item
`unlocked_for_purchase` tags and the venue/movie/bonus song tags. A difficulty's
progress is mirrored in compact `career_saved_<difficulty>` tags in the main
VM's global tag store; the selected difficulty is always in the original
`career_*` tags. Save code loads into the same tag store and calls
`gh3.qb.menu_after_load(mut s)`. The save serializer allows 2,048 tags
(`save.blood` `MAX_TAGS`) to cover the career and store tags.

The hub's VISIT STORE action bridges to the options store VM with
`store_came_from = p1_career` and the selected band/difficulty; Back returns
through `SUB_STEP_BACK_CAREER` and rebuilds `career_character_hub_fs`. During a
career song Pause opens the original `career_pause_fs` menu over the paused
song; Resume maps to `CF_RESUME`, Restart/Quit/Practice warnings run their
original scripts and map restart/retry to `CF_RETRY_SONG`, practice/tutorial
setup runs the original `career_go_to_practice_setup` /
`career_go_to_tutorial_setup` and maps to the existing song start, and cancel
returns through the flow manager (`CF_BACK_TO_PAUSE` keeps the real pause
screen). Co-op pause is unchanged (Resume/Quit choices). `OnExitRun` attaches
its callback to the calling script frame and runs it when that script returns
(`Frame.on_exit`/`Thread.on_exit_params`).

CO-OP CAREER is the parallel `gh3.coopcareer` state (`CoopState` in
`MenuState.coop`), flow VM kind `SUB_COOP_CAREER=18` and bridge
`port/src/coop_career_script.blood`; `menu_enter_coop_career_flow` opens the
disc's `coop_career_select_difficulty_fs`. It has its own `coopcareer_*` root
tags, effective-difficulty snapshots in `coopcareer_saved_<d>`, and
`gh3.coopcareer.song_won` updates co-op stars (`(p1_stars+p1_stars)/2`), score
`p1+p2`, minimum-difficulty cash in `band<N>_info_p1_career.cash`, tier/list 7
unlocks, movie request, co-op reward basses and `beaten_coop_*` tags. The
original co-op scripts (two difficulty menus, setlist, newspaper, cash,
encore, fail, song-ended, beat-game, setlist completion movie) run in
`sub_vm`; character/part/venue/sponsor/unlock/autosave states are skipped
(`docs/CAREER.md`). The skipped choose-part screen defaults to P1 lead/guitar
and P2 rhythm/bass.

Shared limits: `MAX_TAG_FIELDS = 2048`, `MAX_PUSHED_TAGS = 2048`,
`MAX_GLOBALS = 1600`, `MAX_TEXTURES = 527`, `MAX_PARAMS = 96`, `MAX_DEPTH = 12`,
`MAX_THREADS = 12`, `MAX_ELEMENTS = 512` (the full career setlist at 5 stars
needs over 400 elements), `TEXT_STORE_SIZE = 32768` (64-byte slots),
`RSTRING_SLOT = 208` with 160 runtime-string slots per VM (the beat-game
message is 193 bytes; longer formatted strings still fail `ERR_FULL`).
`gh_size()` is about 6.9 MiB (`Game` plus the three `MenuState` VMs and the save-dialog VM with co-op,
loading and boss state); tests keep one `MenuState` per test function because two exceed the
test stack. `qb.bin` holds the current scripts (see `tools/build_qb.py` output).
`gh3.movie.State` in every `Vm` and `port/src/movie_cmds.blood` implement the real movie commands;
`PlayMovieAndWait` is the disc script and drives them (docs/MOVIES.md).

## Rules: gh3.play and gh3.boss

Pure logic without drawing or files. `Play` is the state; `start(mut p, charts, song, difficulty)`;
`step(mut p, charts, now_ms: i32, dt_ms: f32, held: u32, strum: bool, whammy: f32, star: bool)` once per frame.
Public fields the drawing needs: `score`, `streak`, `multiplier`, `health` (0..2 as in the original), `star_power`
(0..100), `star_active`, `note_state` per note (pending, hit, missed, holding, dropped), `held`, `notes_hit`,
`notes_total`, `hopo` per note, `in_star` per note, plus an event queue for effects and sounds.
`apply_cheats(mut p, early_ms, late_ms, no_fail)` sets the cheat hit windows and No Fail; `input_offset_ms`
starts at the song's own offset and `game.begin` subtracts `user_options.lag_calibration` from it. Tests read
`early_ms`, `late_ms`, `no_fail` and drive `apply_cheats` directly. `start_part(mut p, charts, song, difficulty, part)`
starts one of parts 0..3 (see `charts.bin`); co-op fields are `coop`, `part`, `gain_out`, with
`increase_star_power` accumulating `gain_out`, `add_mirrored_power` adding to the partner,
`coop_step_failed(p1, p2)` testing average health <= 0 and `fail_coop` marking failure. Co-op uses
`drain_per_measure = 16.6666` and `whammy_add = 2.5`; single-player keeps 12.5 / 3.3333. Boss battles use
`boss_mode`, `start_at`, `switch_difficulty` (DifficultyUp splice: old stream before the boundary + new suffix,
segments in `Play.segs`), `set_boss_scroll`, `apply_double_window` and `judged_pattern`; `gh3.boss.Boss`
(`start`, `update_before`, `update_after`, property/selection helpers in `boss.blood`) owns the boss rhythm
chart (also spliced in `rhythm_segs`), cards, attacks, health, Death Drain, the Mth::Rnd battle state, gem mover
array, CheckButtonsBoss/input check and devil phase. `docs/GAMEPLAY.md` lists the decoded values and the
remaining approximations.

## Exports to the hosts

`Game` starts with the framebuffer: 960 × 540 `u32` RGBA. The native and web hosts load
`assets/stage.bin` / `data/stage.bin`, `assets/band.bin` / `data/band.bin` and `assets/qb.bin` / `data/qb.bin`
alongside the charts and art and pass them on every tick.

- `gh_size() -> u32`, `gh_init(g)`
- `gh_tick(g, charts: [u8], art: [u8], stage: [u8], band: [u8], qb: [u8], song_ms: i32, dt_us: u32, input: u32, whammy: u32 /* 0..1000 */, tilt: u32 /* 0 rest .. 1000 up */, input2: u32, whammy2: u32, tilt2: u32) -> u32 phase`: the first three input values are P1; `input2`/`whammy2`/`tilt2` are P2 (used in co-op career and ignored otherwise).
- `gh_start(g, song, difficulty)`: test entry, past the menu into phase 1 (`GH3_SONG`, `?song=`)
- `gh_start_coop(g, song, d1, d2, part1, part2)`: test entry for a co-op career song past the menu; `part` 0 lead/guitar, 1 rhythm/bass
- `gh_set_venue(g, venue)`: test/capture entry after `gh_start`/`gh_start_coop`: set the selected venue by `stage_meta` index (`z_party`=0 .. `z_hell`=7) for the song instead of the tier fallback; normal play takes it from the active script's `$current_level`/`$g_last_venue_selected` (docs/STAGEDRAW.md)
- `gh_audio_ready(g)`: the host has the requested song decoded; the game then starts it. `gh_stat(g, 41)` is the
  clock start position in ms (-3000 normally, 336682 on the devil-finish restart); both hosts pass it to their
  signed rewind (`audio_rewind(pos_ms)` / `rewind(posMs)`), so the restart uses the same path.
- `gh_stat(g, id) -> i32`: 0 phase, 1 song, 2 song running, 3 score (P1), 4 streak (P1), 5 multiplier, 6
  health*500 (P1), 7 star_power*10, 8 star active, 9 guitar gain, 10/11 band gains, 12 whammy/fail, 13 difficulty,
  14 notes hit, 15 notes total, 16 preview song+1, 17 count-in ms, 18 stereo, 19 menu music active, 20 menu gain,
  21 widescreen, 22/23 lefty P1/P2, 24 autosave, 25 preview gain, 26 input offset ms, 27..31 movie state,
  32 co-op notes audio active (1 when song has `coop_notes`), 33 P2 score, 34 P2 health*500, 35 P2 notes hit,
  36 P2 star_power*10, 37 P2 star active, 38 co-op song active, 41 start position ms, 42..49 boss battle
  inspection (active, kind, boss health*1000, p1 cards, p2 cards, death started, boss dead, rhythm difficulty).
- `gh_sfx_count(g) -> u32`, `gh_sfx_id(g, i) -> u32`, `gh_sfx_gain(g, i) -> u32` (1000 = as recorded), `gh_sfx_drain(g, n)`: sounds to play, by index in `songs_meta`/`sfx.json`. `gh_sfx_gain` already includes the `user_options.sfx_volume` setting (docs/SETTINGSAUDIO.md); gameplay gains 9..11 include the guitar/band settings.
- `gh_save_size(g)`, `gh_save_write(g, qb, qb_len, out, out_len)`, `gh_save_restore(g, qb, qb_len, data, data_len)` (0 OK, 1 bad format, 2 menu VM not ready, 3 unsupported), `gh_save_request(g)`, `gh_save_ack(g, ok)`, `gh_load_request(g)`, `gh_load_ack(g, ok)`, `gh_save_autosave(g)`: the port save format and host requests (docs/PERSISTENCE.md). Native default path `port/gh3_save.bin` (`GH3_SAVE` overrides), web `localStorage["gh3-save"]` base64.

Input bits: 0-4 frets green..orange, 5 strum down, 6 strum up, 7 star power, 8 start/pause, 9 up, 10 down, 11 left,
12 right, 13 accept, 14 back, 15 pad_option (quickplay BONUS tab; Tab/Backspace), 16 pad_option2 (quickplay
SETLIST tab; Backspace), 27 guitar-mapped pad (sets `IsGuitarController` true for controller 0/1; hosts set it
when a standard pad's id/name says "Guitar"), 31 bot (let the game play itself; for tests). Held state; the game
finds the edges. The hosts also send accept for Space (which is strum down) while phase is 0, and set both back and
start for Escape. Tab and Backspace are keyboard-only additions for the setlist tabs (pad_option/pad_option2).

Controller axes in both hosts (`docs/OPTIONS.md`): standard gamepad mapping A/B/X/Y/LB are frets green..orange,
right shoulder strum down, d-pad down/up strum/Down/Up, Back or right-stick click star power, Start pause.
`whammy` 0..1000 is right stick X (either direction) or either trigger (deadzone 12 % of travel); `tilt` 0..1000 is
right stick Y pushed up (deadzone 12 %). Keyboard fallbacks stay: DOWN whammies, UP/STAR tilts fully, and the
keyboard strum/fret/menu keys are unchanged. P2 (co-op) keys are H J K L ; frets, N/M strum, P star power and
I/K/J/L/U/O menus; a second SDL controller / browser gamepad feeds `input2`. The tilt feeds `GuitarGetAnalogueInfo.righty` (+1 rest .. -1 up),
whammy feeds `rightx` (-0.76 rest .. +0.24 full), and gameplay arms star power when righty crosses the calibrated
`user_options.star_power_position_device_0` threshold (default -1; release/untilt to rearm). No gyro/accelerometer
sensor is read (web Gamepad API does not expose motion; SDL sensor use would be unverified hardware).

Phases: 0 menu, 1 waiting for audio, 2 playing, 3 paused, 4 song won, 5 song failed, 6 devil "Now Finish Him!" hold (3 s before phase 1 restart at `gh_stat(41)` = 336682), 7 final devil "ROCK LEGEND!" hold (3 s before the career result). In phase 3 a single-player career song shows the original `career_pause_fs` flow screen and its options/audio/warnings; co-op keeps the two-choice Resume/Quit pause. In phase 0 the real disc main
menu is built from `qb.bin` on the first tick (`gh3.menuscript.build`); Up/Down move focus through the script's
focus/unfocus handlers; Enter/Start/Space on CAREER opens the disc's career flow VM at the band-name entry
(fresh save) or choose-band screen (existing band names), then difficulty select (`SUB_CAREER`, docs/CAREER.md),
on CO-OP CAREER opens the co-op flow VM at the two-player difficulty screen (`SUB_COOP_CAREER`, `docs/CAREER.md`), on QUICKPLAY opens its song list. OPTIONS builds `create_options_menu` in a
second VM in `Game.menu` (Up/Down run the script's `options_change_index` and highlight handlers); Enter on AUDIO,
VIDEO, CONTROLLER, SAVE / LOAD or VIDEOS builds the disc's own sub-screen script in a third VM (`sub_vm`) and Back
returns to the options menu with its focus intact. MANAGE BAND, THE STORE, TOP ROCKERS and CHEATS still show the
not-yet-ported hint. The sub-screens move
focus, toggle the settings whose script handlers are ported (audio volumes/stereo, widescreen, lefty flips, autosave),
scroll the VIDEOS list through the script's pad handlers with locked/unlocked tag colours, open the credits screen and play the unlocked movies (docs/MOVIES.md), and show the hint for actions that need the flow manager or calibration screens; missing fonts fall back to
`text_a4` as the original does (docs/MENUFLOW.md, docs/OPTIONS.md). With no `qb` slice, phase 0 is the plain song list that
VIDEO, CONTROLLER or SAVE / LOAD builds the disc's own sub-screen script in a third VM (`sub_vm`) and Back returns to
the options menu with its focus intact. Enter on TOP ROCKERS runs the disc's `create_top_rockers_menu {for_options =
1}` in `sub_vm` with seeded default top-score tags, and Back returns to the options menu (the preceding difficulty
and setlist screens are not run). The other four categories still show the not-yet-ported hint. The sub-screens move
focus, toggle the settings whose script handlers are ported (audio volumes/stereo, widescreen, lefty flips, autosave)
and show the hint for actions that need the flow manager or calibration screens; missing fonts fall back to `text_a4`
as the original does (docs/MENUFLOW.md, docs/OPTIONS.md). With no `qb` slice, phase 0 is the plain song list that
VIDEO, CONTROLLER, SAVE / LOAD or CHEATS builds the disc's own sub-screen script in a third VM (`sub_vm`) and Back
returns to the options menu with its focus intact. MANAGE BAND, THE STORE and TOP ROCKERS still show the
not-yet-ported hint; VIDEOS plays movies and opens credits (docs/MOVIES.md). The sub-screens move focus, run the settings/cheat handlers that are ported (audio
volumes/stereo, widescreen, lefty flips, autosave, cheat toggles; the cheats rows stay `locked` on a fresh tag store
and Enter Cheat is a hint) and show the hint for actions that need the flow manager, calibration, memcard or guitar
code entry; missing fonts fall back to `text_a4` as the original does (docs/MENUFLOW.md, docs/OPTIONS.md). With no `qb` slice, phase 0 is the plain song list that
starts a song directly.
menu is built from `qb.bin` on the first tick (`gh3.menuscript.build`, which also seeds the band name tags); Up/Down
move focus through the script's focus/unfocus handlers and Enter/Start/Space opens QUICKPLAY's song list. OPTIONS
builds `create_options_menu` in a second VM in `Game.menu` (Up/Down run the script's `options_change_index` and
highlight handlers); Enter on AUDIO, VIDEO, CONTROLLER, MANAGE BAND or SAVE / LOAD builds the disc's own sub-screen
script in a third VM (`sub_vm`) and Back returns to the options menu with its focus intact. MANAGE BAND runs choose
band (`create_choose_band_menu`) and, for an existing band name tag, manage band (`create_manage_band_menu`), whose
Back returns to choose band and then options. The other categories still show the not-yet-ported hint. The
sub-screens move focus, toggle the settings whose script handlers are ported (audio volumes/stereo, widescreen, lefty
flips, autosave) and show the hint for actions that need the flow manager, calibration screens, band name entry or a
memcard; missing fonts fall back to `text_a4` as the original does (docs/MENUFLOW.md, docs/OPTIONS.md). With no `qb`
slice, phase 0 is the plain song list that starts a song directly.
the options menu with its focus intact. THE STORE (row 6) runs the disc's store hub and seven category screens in the
same `sub_vm`, with starting tags from `gh3.campaign`, real buy/navigation script handlers and 2D art over the drawn
z_soundcheck shop, rotating guitar and character previews from `band.bin` (docs/STORE3D.md, docs/OPTIONS.md);
the band picker runs before the store from OPTIONS, the store also opens from the career hub, and the hosts provide
menu music and save persistence. The other categories (MANAGE BAND,
TOP ROCKERS, CHEATS) still show the not-yet-ported hint; VIDEOS plays movies and credits (docs/MOVIES.md). The sub-screens move focus, toggle the settings whose script
handlers are ported (audio volumes/stereo, widescreen, lefty flips, autosave) and show the hint for actions that need
the flow manager or calibration screens; missing fonts fall back to `text_a4` as the original does (docs/MENUFLOW.md,
docs/OPTIONS.md). With no `qb` slice, phase 0 is the plain song list that starts a song directly.
highlight handlers); Enter on any of the nine categories builds the disc's own sub-screen script in a third VM
(`sub_vm`) and Back returns to the options menu with its focus intact: AUDIO, VIDEO, CONTROLLER, MANAGE BAND (choose
band / manage band), SAVE / LOAD, VIDEOS, THE STORE (hub and seven categories), TOP ROCKERS and CHEATS. VIDEO's
Calibrate Lag, CONTROLLER's Calibrate Whammy and (via Right on that row) star-power trigger calibration spawn the
disc's calibration scripts in `sub_vm`; the Enter Cheat screen runs the disc strum-code flow and unlocks rows. The
sub-screens move focus, run the ported settings/cheat handlers, copy their script tags and cheat globals between the
per-VM tag stores each frame, and show a hint for actions still needing the flow manager, memcard or
band-name entry; missing fonts fall back to `text_a4` as the original does. Gameplay reads `MenuState.cheats` for
the seven cheat effects and the calibration lag offset. The hooks/input bits are also passed to the menu VMs
(`input_bits`, `whammy_input`, `tilt_input`) so calibration and Enter Cheat read live input (`docs/MENUFLOW.md`,
`docs/OPTIONS.md`, `docs/GAMEPLAY.md`). With no `qb` slice, phase 0 is the plain song list that starts a song
directly.

`song_ms` is the host's song clock: negative during the count-in, interpolated between audio buffers.
The host rewinds it to `gh_stat(g, 41)` ms each time it answers phase 1 with `gh_audio_ready` (normally -3000 = minus
the count-in; 336682 on the devil-finish restart), so a restart goes through phase 1. It stands still while
`gh_stat` 2 is 0 and runs on past the end of the audio. The hosts play stats 9-12
and 16 and drain the effects every frame. Down is also the whammy while playing (`whammy` 1000).

| `gh_stat` | |
|---|---|
| 0 phase | 1 song index the host must load |
| 2 1 while the song must run | 3 score |
| 4 streak | 5 multiplier (with star power) |
| 6 health, 0..1000 | 7 star power, 0..1000 |
| 8 star power active | 9 guitar volume, 0..1000 |
| 10 song volume | 11 rhythm volume |
| 12 guitar pitch, 1000 = normal | 13 difficulty |
| 14 notes hit | 15 notes in the song |
| 16 song to preview + 1 in the menu, or 0 | 17 count-in length ms |
| 18 stereo (1 stereo, 0 mono) | 19 menu music active (phase 0 menu/options/store, not quickplay list/store songs) |
| 20 menu music gain x1000 | 21 widescreen (1 full 16:9, 0 4:3 present; docs/SETTINGSAUDIO.md) |
| 22 lefty_flip_p1 | 23 lefty_flip_p2 |
| 24 autosave tag | 25 preview gain x1000 |
| 26 Play input offset ms | 27 movie active (slot 0) |
| 28 movie index 0..24 (`gh3.movies.NAMES`), -1 none | 29 movie time ms |
| 30 movie paused | 31 movie serial (increments on every PlayMovie) |
| 32 clock start position ms (-3000 or 336682) | 33 boss active |
| 34 boss kind (0 none, 1 Slash, 2 Morello, 3 Lou) | 35 boss health x1000 |
| 36 player 1 cards | 37 player 2 cards |
| 38 Death Drain started | 39 boss KO |
| 40 boss rhythm difficulty | |

Audio files: `web/data/audio/<song>_{guitar,song,rhythm,preview}.ogg`, `web/data/sfx/<name>.ogg`, `web/data/songs.json`,
`web/data/sfx.json`, `web/data/menu/<name>.ogg` (six `Menu_Music_Array` streams) and `web/data/menu.json`, plus the
movie assets `web/data/movies/<name>.ghm` (GH3M MJPEG frames) and `<name>.ogg`, listed in `web/data/movies.json`
(built by `tools/build_movies.py`, gitignored; docs/MOVIES.md).
`songs.json` is a list of `{"id": "<song>"}` in `charts.bin` order; `sfx.json` is a list of `"<name>"` in the order of
the effect indices; `menu.json` is a list of `{"index", "name", "file", "title"}` in `Menu_Music_Array` order. Either may
be the list itself or the only list in an object. A missing file plays silent. The menu streams and the menu sound
event table are built by `tools/build_streams.py` (writes `port/src/menu_audio_meta.blood` and the gitignored menu OGGs;
docs/SETTINGSAUDIO.md).

## Persistence, settings and menu audio

`port/src/save.blood` serializes the main VM's global tag store in a documented port format (`GH3S`, version 1;
docs/PERSISTENCE.md) — all `user_options`, store ownership/cash/band name, character params and any progression tags
present — and restores it on boot or DATA LOAD GAME. Its header/record capacity is 2048 tags, matching the VM store.
`port/src/ps2save.blood` is the separately specified, faithful PS2 progress-file codec (header, CRCs, uncompressed
CStruct blocks, v54, 263168-byte fixed file) with tests (`ps2save_tests.blood`); hosts still use the port save and
have no PS2 card/import UI (docs/PERSISTENCE.md). DATA SAVE/LOAD GAME are dispatched in `game.blood` through
public screen queries (the script rows' `ds_savegame`/`ds_loadgame` children), so `options_sub.blood` is unchanged.
Autosave watches a hash of the main VM tags, leaving options/store and hosts save on quit; the original
PS2 CHECKING/SAVING/SAVE SUCCESSFUL (and LOADING/ERROR) dialogs are drawn by `save_dialog.blood` in a fourth
modal VM (`Game.save_ui`), and flows trigger them through `gh3.save.request_save`/`request_autosave`/`request_load`.
Hosts load at boot, retry while the menu VM is not built, handle `gh_save_request`/`gh_load_request`,
and native `GH3_SAVE` / web `localStorage` are documented in `docs/PERSISTENCE.md` (web scratch buffer 1 MiB).

`port/src/settings.blood` reads the live `user_options` tags each menu tick: the audio volume table and dB conversion
multiply the guitar/band stems and SFX, stereo downmixes in the host mixers, menu music gain follows
`SetMenuMusicVolume`, lag calibration becomes `Play.input_offset_ms` (PS2 -41 ms default plus `-lag_calibration`),
and `ps2_widescreen` selects the hosts' full 16:9 vs centred 4:3 presentation. `lefty_flip_p1` currently swaps the
input fret bits in `game.blood` (port deviation; original mirrors the highway geometry, which needs a follow-up in
`highway.blood`; docs/SETTINGSAUDIO.md). Script `SoundEvent` records are drained by `port/src/menu_audio.blood` into
the SFX queue (11 menu events / 15 choices parsed from `global_sound_events.qb.q`) without double playing the
game's fallback UI sounds, and both hosts play/loop the decoded menu music streams with menu gain while in phase 0
menus/store and stop them during gameplay/results. Native and web hosts changed together (`audio.c`, `mixer.js`,
`main.c`, `main.js`, `host.c`; native `host_present` takes the widescreen flag). `tools/test_mixer.mjs` checks the
worklet mixer in Node; `port/src/settings_audio_tests.blood` and `save_tests.blood` cover the tag/gain/event/save
logic.
the effect indices. Either may be the list itself or the only list in an object. A missing file plays silent.

Phase 0 band flows: OPTIONS -> MANAGE BAND builds `create_choose_band_menu` in
`sub_vm`; an empty slot opens `create_enter_band_name_menu` (on-screen
keyboard: Up/Down character, Right commits/NEXT, Accept/Start confirms, Back
removes/leaves), an existing name opens `create_manage_band_menu`, whose
Rename opens the entry again (the original starts empty) and Delete opens
`create_confirm_band_delete_menu` (YES resets `bandN_info_p1_career` and
`_p2_career` to `default_bandtags`). OPTIONS -> THE STORE first shows the same
choose band screen as a picker (`options_choose_band_for_store_fs`); choosing a
named band or naming a new one opens `create_store_menu` with that
`current_band`, whose cash/purchases use `band<N>_info_p1_career`; the store
hub's Back returns to the picker and the picker's Back to options. Global
tags are per `Vm`; `options_sub.blood` copies them main <-> sub (re-interning
`RSTRING` values) on every update, before a sub-screen rebuild and on exit.
`Game` size is returned by `gh_size()` (about 6.9 MiB with the three `MenuState` VMs, the save-dialog VM,
the movie state, the loading state, the selected level and the boss state). Save/load requests and
acknowledgements use the PS2 dialog state machine in `save_dialog.blood` (docs/PERSISTENCE.md):
`gh_save_request`/`gh_load_request` fire during SAVING.../LOADING..., `gh_save_ack`/`gh_load_ack` report the
host result, and flows call `gh3.save.request_save`/`request_autosave`/`request_load`.
Details and captures: docs/OPTIONS.md, docs/MENUFLOW.md.
