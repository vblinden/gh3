# Settings and menu audio in the game

The options scripts write their settings into the `user_options` global tag section (and store tabs into item /
band tags). The engine calls behind them were state-only before this pass. `port/src/settings.blood`
(`gh3.settings`) turns the tags into gains and flags, `port/src/game.blood` applies them to gameplay, the hosts
apply them to the mixer / presentation, and `port/src/menu_audio.blood` (`gh3.menuaudio`) turns script sound events
and decoded menu music into sound. Tests are `port/src/settings_audio_tests.blood` and `tools/test_mixer.mjs`.

## Audio volumes

The audio menu (`cript/guitar/menu/menu_audio_settings.qb.q`) keeps three integer tags, each 0..11, default 11:
`band_volume`, `guitar_volume`, `sfx_volume`. `menu_audio_settings_get_buss_volume` maps the integer to a bus
volume in dB:

| volume | 11 | 10 | 9 | 8 | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dB | 0 | -1.2 | -2.4 | -3.7 | -4.9 | -6.2 | -8 | -10 | -13 | -17 | -21 | -100 |

The engine converts dB with `Sfx::CSoundManager::sConvertVolumeDBtoPercent` (0x26a790):
`100 * exp(0.115525 * dB)` percent, capped at 400%, and **0** at -100 dB or below. The port uses the linear
amplitude of that (`min(exp(0.115525 * dB), 4)`, `0` at -100 dB) as the user gain. 11 -> 1.0, 5 -> 0.3968..., 0 -> 0.

The script applies the three tags to the `User_Band`, `User_Guitar` and `User_Sfx` buses. The bus tree
(`game/audio/sound_buss.qb.q`) puts:

- `User_Guitar` above `Guitar_Balance` -> `First_Player_Lead_Playback`, `Second_Player_Lead_Playback`,
  `Second_Player_Rhythm_Playback`; the port's **guitar stem** (`gh_stat` 9) is multiplied by the guitar volume gain.
- `User_Band` above `Band_Balance` -> `Band_Playback`, `Single_Player_Rhythm_Playback`, `music_frontend`,
  `Music_Setlist`, `Countoffs`; the port's **song and rhythm stems** (`gh_stat` 10 and 11) are multiplied by the
  band volume gain.
- `User_Sfx` above `ui` (Front_End, UI_Star_Power, Wrong_Notes_*...) and Crowd -> every queued game and script
  sound (`gh_sfx_gain`) is multiplied by the sfx volume gain. (The original routes `Countoffs` through
  `User_Band`; this port's count-in clicks go through the sfx test — a small difference, documented here.)

The gain is applied **after** the song's chart balance and `gh_stat` reduction, so changing the tag while playing
changes the next host sync without restarting the song. `Play` still stores the base stem gains in
`Game.guitar_gain` / `Game.band_gain`; the `gh_stat` values 9..11 include the user gain. Baseline gains:

- `gh_stat` 9 guitar: chart `guitar_playback_volume` - 1.5 dB + master -2.5 dB; 0 while muted after a miss.
- `gh_stat` 10/11 song/rhythm: chart `band_playback_volume` - 1.5 dB + master -2.5 dB.
- `gh_stat` 12 pitch: 1000 normal, lowered by whammy and during the failed-song sink.

### Menu music volume and previews

`menu_audio_settings_update_band_volume` calls `SetMenuMusicVolume vol = <band_volume>` and sets the script global
`Preview_Master_Volume = vol / 11`. `CFuncs::ScriptSetMenuMusicVolume` (0x2567b8) divides by 11 and
`BCSND::SetMenuMusicVolume` (0x2ea810) multiplies by 0.89 before converting to its linear channel volume. The port
therefore gives menu music gain `min((band_volume / 11) * 0.89, 1)` (`gh_stat` 20 = gain * 1000), independent of the
sfx setting. The preview stream follows the band setting (`gh_stat` 25 = band bus gain * 1000); the original also
passes `Preview_Master_Volume` to the stream and plays it on `Music_Setlist` under `User_Band`, so the exact
combined preview level is uncertain — this is a documented approximation.

### Stereo / mono

`PS2_Stereo_Sound` (default 1, label `STEREO` at knob line 4, 0 flips to `MONO`) calls `SetStereoSound {1}`/`{0}`.
The engine's `BCSND::SetStereoSound` 0x2ea7f8 stores `arg ^ 1` and `SetMenuMusicVolume` reads that flag (the two
branches set the channel volumes differently); the port uses the tag semantically: tag 1 = stereo, tag 0 = mono.
When mono, both hosts downmix the final mix `(L+R)/2` to both channels: song stems, previews, menu music and SFX.
The tag is exposed as `gh_stat` 18 and synced to the mixer (`audio_stereo` / `gains.stereo`). The option screen's
`VM.stereo_sound` state is still recorded by `qb.blood`.

## Lefty flip

Read from the scripts and the decompiled engine:

- `user_options.lefty_flip_p1/p2` is copied to `player_status.lefthanded_gems` and
  `lefthanded_button_ups` (`guitar_gems.qb.q`, `guitar_input.qb.q`, `career_menu_flow.qb.q`).
- `highway_2d.qb.q` `generate_pos_table` defines both geometry tables; `lefthanded_gems` uses
  `left_start_x/left_end_x/left_angle` and swaps colours across lanes:
  green<->orange, red<->blue, yellow unchanged. `guitar_events.qb.q` /
  `guitar_highway.qb.q` use `left_pos_2d` for the button-up models when `lefthanded_button_ups`.
- The input handler (`GuitarFuncs::GetHeldPattern` 0x2af580) still reports physical button colours; lefty does
  **not** swap the fret-bit pattern. It mirrors the highway geometry and button models instead.
- Menus swap Up/Down for the guitar pad (`ps2_guitar_flip` swaps `up pad_down`, `down pad_up`;
  `pad_event_up_inversion` is set from `lefty_flip_p1`).

What this port does: `gh3.settings.map_frets` swaps the low five fret bits (green<->orange, red<->blue, yellow
unchanged) in `game.blood` `step_song` for player 1 when `lefty_flip_p1` is on (the bot's own input is not
remapped). Strum, star power and start bits are untouched. This is a **port deviation** because
`port/src/highway.blood` was owned by another part and is not edited here: the original swaps highway geometry
rather than the fret bits. The highway will look unmirrored while this input swap is active. A follow-up in
`highway.blood` (lane position/facing from the tag) should replace the input swap with the original geometry
mirror; `lefty_flip_p2` is saved and exposed (`gh_stat` 23) but the port has no two-player highway/input to apply it
to, and keyboard/pad menu Up/Down is not inverted. The tags are persisted; `port/src/settings_audio_tests.blood`
tests `map_frets` and the tag read.

## Lag calibration

`user_options.lag_calibration` is milliseconds, default 0, written by `menu_calibrate_lag.qb.q` (clamped 0..200).
The original `guitar_gems.qb.q`:

```
time_input_offset = ps2_input_offset + song.input_offset   (ps2_input_offset = -41, guitar_tweaks.qb.q)
input_offset = time_input_offset * speedfactor - lag_calibration
```

`play.blood`'s `Play.input_offset_ms` is the port's judging clock offset; `play.start` adds the song's own
`input_offset`. `game.blood` `begin` sets it to `-41 - lag_calibration` before `play.start` (the 41 ms PS2 input
offset is now applied by default, matching the disc's PS2 build; `gh3.settings.input_offset` is
`PS2_INPUT_OFFSET_MS - lag_ms`). `gh3.play` itself is unchanged and its unit tests (which start `Play` directly with
offset 0) still pass; `tools/check_songs.sh 59 59 3` still finishes the song with the -41 ms offset. The original
also shifts gem drawing by `ps2_gem_offset = -41`; the port's highway draws at `song_ms` without a gem offset (only
the judging clock uses the input offset), so the visual lag compensation is not replicated. The calibration
screen itself is still an options hint (`docs/OPTIONS.md`), but any saved `lag_calibration` tag (from a save file)
is applied.

## Widescreen (`ps2_widescreen`)

`menu_video_settings_select_widescreen` toggles `user_options.ps2_widescreen` 0/1 and calls
`SetScreen {widescreen = 0/1}`. `CFuncs::ScriptSetScreen` 0x250830 stores that flag at 0x36cba0 (with
`SetScreen {aspect = ...}` storing `Nx::CViewportManager`'s screen aspect; the scripts never pass `aspect`).
The flag is read only by `Nx::CSprite::GetGlobalScaleX` 0x15e178 and `GetGlobalOffsetX` 0x15e1a0:

| flag | global scale X | global scale Y (constant) | global offset X |
|---|---:|---:|---:|
| 0 (default 4:3) | 0.5 | 0.6222222 (`0x3f1f49f5`) | 0 |
| 1 (widescreen) | 0.6222222 | 0.6222222 | -128.0 |

`Nx::CEngine::sStartEngine` sets the screen aspect to 1.33333 (4:3); the flag itself does not change the 3D camera
aspect. So the original option changes the 2D global X scale and offset (a ratio of `0.5/0.6222 = 0.80357`, plus
the -128 shift), affecting sprites, text, HUD and highway geometry drawn through `SDraw2D`.

The port's framebuffer is fixed at 960x540 (16:9) and its 2D layout is authored uniformly at 1280x720 -> 960x540.
There is no 4:3 layout or 4:3 camera. What is implemented, honestly:

- `gh3.settings.widescreen` reads the tag (default false) and `gh_stat` 21 exposes it.
- Native `host_present` and the browser canvas present the 16:9 framebuffer full-screen when widescreen is 1, and
  squeeze it into a centred **4:3** area with black bars left and right when it is 0 (the PS2 default): 720x540 of
  the 960x540 window. That gives the real 4:3-vs-16:9 presentation difference (with the 4:3 squeeze approximating
  the original's non-uniform X scale), without pretending to redraw the authored 16:9 menus in a 4:3 layout.
- Captures (`port/native/capture.c`) save the raw framebuffer and are not affected by the host presentation choice.

This is an approximation of the original's 2D scale constants, not a pixel-exact PS2 4:3 mode; no PS2 capture was
compared.

## Menu and store audio

### Menu music streams

`Menu_Music_Array` (`game/audio/global_sound_logic.qb.q`) lists six streams under
`OTHER\MENMUSIC\`: `MENPAINT`, `MENBULLS`, `MENJUNGL`, `MENFRGET`, `MENEVENF`, `MENMONST` (the PS2 branch of
`Menu_Music_On` uses `PreLoadSoundStream` / `StartPreloadedStream` with `SetMenuMusicVolume`; the non-PS2 branch
uses the `Menu_Music_SE` sound event whose six sounds are named `Menu_Music_Stones`, `Menu_Music_Rage`,
`Menu_Music_GNR`, `Menu_Music_BeforeIForget`, `Menu_Music_EvenFlow`, `Menu_Music_Monsters`). The `STREAMS/OTHER`
folder has no other menu/store/result music; `MUSIC/` holds the song streams/previews already converted by
`tools/build_songs.py`.

`tools/build_streams.py` decodes the six stereo 22050 Hz `.ISF` files (via `tools/audio_split.py` +
`tools/build_songs.py`'s VAG decode and OGG encoder) into

- `port/web/data/menu/{menpaint,menbulls,menjungl,menfrget,menevenf,menmonst}.ogg` (gitignored),
- `port/web/data/menu.json` (track manifest: index, name, file `menu/<name>.ogg`, title),
- `port/src/menu_audio_meta.blood` (committed constants: track names/files/titles and the sound-event table).

Lengths: 109.2, 91.3, 100.9, 132.6, 129.6, 92.1 seconds.

Hosts decode one track at a time (native `stb_vorbis` in the loader thread; web `decodeAudioData` on an
`OfflineAudioContext` at 22050 Hz then transfers the two channel arrays to the AudioWorklet), choose a random track
different from the previous one, and when a track ends choose the next (the host implementations are independent
of the track list constant; they read `menu.json`/`menu_names`). Menu music is active while the game is in phase 0
on the main menu, options and option sub-screens, and THE STORE hub/category screens **except** the quickplay song
list (`MENU_SONGS`, which plays song previews) and the store Songs screen (the script's `create_store_songs_menu`
calls `Menu_Music_Off`; the store script's preview monitor is still not run, so that screen is currently silent).
It is off during gameplay, pause and the result screens (phase != 0), matching `Menu_Music_Off` on starting a song
and the requirement to stop during gameplay/results. `gh_stat` 19 is the on/off flag; `gh_stat` 20 is the gain
(band volume through `SetMenuMusicVolume`, 0..890 per 1000). Hosts fade the gain with the same 4 ms smoother as
other gains; menu on/off switches the track.

### Script UI / store SFX

`game/audio/global_sound_events.qb.q` defines named events (`*_container` with `sounds = { Sound1 = {sample vol}
... }` and `*_struct` with `default_buss`). `tools/build_streams.py` reads eleven menu/options/store events from the
compiled globals and resolves each sound to its `sfx.json` index (the `AddSfxHeader` order of `SOUNDS/SFX.WAD`):

| Event | choices (volume %) | bus dB (with master -2.5) |
|---|---|---|
| `ui_sfx_scroll` | scroll 100 | -8.5 (Front_End -6) |
| `ui_sfx_scroll_add` | ui_scroll_add2 62 | -8.5 |
| `ui_sfx_select` | ui_sound_01 100, ui_sound_05 150, ui_sound_06 150 | -8.5 |
| `Generic_menu_back_SFX` | ui_sound_09 270, ui_sound_10 130 | -8.5 |
| `Cash_Sound` | cash 60 | -8.5 |
| `Checkbox_SFX` | checkbox_sfx 80 | -8.5 (UI_Star_Power -6) |
| `CheckBox_Check_SFX` | checkbox_check_sfx 80 | -8.5 (UI_Star_Power -6) |
| `ui_sfx_bandvol` | bandvol 45 | -2.5 (Band_Playback 0) |
| `ui_sfx_guitvol` | guitvol 55 | -2.5 (First_Player_Lead_Playback 0) |
| `ui_sfx_crowdvol` | crowdvol 45 | -2.5 (Encore_Events 0) |
| `Box_Check_SFX` | checkbox_check_sfx 80, checkbox_sfx 80 | -8.5 |

The table is `gh3.menu_sfx` in `menu_audio_meta.blood`. The scripts' `SoundEvent {event = <name>}` call compiles to
`SoundEventFast`, which records only `Vm.last_sound` and increments `Vm.sound_events` (the VM does not keep a
queue; `qb.blood` is untouched). After each menu tick `game.blood` drains the main, options and sub VMs:
`gh3.menuaudio.drain` compares the stored seen count with `vm.sound_events` (a reinitialized VM resets it to 0),
plays `last_sound` (random choice among the event's sounds using a queue-local PRNG, at `percent * amp(bus dB)`),
and special-cases the one multi-event sequence the menus emit: `generic_menu_up_or_down_sound` calls SoundEvent
twice (`ui_sfx_scroll` then `ui_sfx_scroll_add`), so a delta >= 2 ending in `ui_sfx_scroll_add` queues both. The raw
gain is stored like the game's own `sound()`; `gh_sfx_gain` then multiplies it by the User_Sfx volume setting, and
the hosts play it through the same SFX mixer voice pool as game-queued sounds.

**No double playing:** `game.blood` still has explicit fallback queues for UI sounds where no script handler plays
one (main menu focus/accept, old quickplay list, sub-screens whose focus handlers are visual-only, etc.). Before
each action it records the active VM's `sound_events`; if the script emitted an event during that action the
fallback is skipped and the drain plays the script event instead. Store/Videos scroll handlers emit `ui_sfx_scroll`
+ `ui_sfx_scroll_add`, options row focus moves do the same, audio lock/stereo emits `ui_sfx_select`, audio volume
changes emit `ui_sfx_bandvol`/`ui_sfx_guitvol`/`ui_sfx_crowdvol`, controller toggles emit checkbox events, Data
autosave emits back/select, and store purchases emit `Cash_Sound`; all play through the table. Unknown/other events
(e.g. cheat strum notes, which are not reached) are ignored by the table lookup.

### Gameplay sound effects and music

Gameplay event sounds (`game.blood` `events`, count-in, etc.) still use the existing `songs_meta` / `game.blood`
sound list; `gh_sfx_gain` now includes the User_Sfx volume setting. Existing song preview behaviour is unchanged
except its gain follows `gh_stat` 25. `Music_Setlist`/menu music volume no longer stays only as `Vm` state:
`SetMenuMusicVolume` and `SetSoundBussParams` are still recorded by `qb.blood`, while the port derives the same
numbers from the persisted tags each tick so a restart/save load reproduces them even before the scripts run.

## Verification

- `port/src/settings_audio_tests.blood`: the full 12-entry volume table, dB conversion/cap, stereo/widescreen/
  lefty/lag/autosave tag reads and clamps, `map_frets`/`input_offset`, and 15-choice sound-event lookup, routing,
  multi-event scroll drain, VM reset handling and gain values.
- `tools/test_mixer.mjs` (`node tools/test_mixer.mjs`): loads `port/web/mixer.js` in Node with a mocked
  `AudioWorkletProcessor`, checks menu music gain changes, stereo->mono downmix, preview gain, SFX gain and the
  `menuEnded` message.
- `tools/verify_port.sh`, `blood check`, `BLOOD_NO_VERDICT_CACHE=1 blood test` (154 tests at the time of writing),
  `tools/check_songs.sh 59 59 3` (1 run, 0 failures) all pass.
- Native headless with `SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy` ran the scripted options and DATA saves
  without crashing; the menu-music loader decoded the decoded OGG tracks (no error output). Sound was not heard:
  no ears checked the output and no audible comparison was made. The browser build compiled; the browser mixer
  was only exercised in Node, not in a real browser.
- Captured BMPs (`tools/capture.sh -m`) of DATA SAVE / LOAD show the PS2
  CHECKING/SAVING/LOADING/SAVE SUCCESSFUL/LOAD SUCCESSFUL dialogs and the
  ERROR screen with RETRY/CONTINUE (or CANCEL/RETRY) and SELECT/UP-DOWN pills
  (`docs/PERSISTENCE.md`); the native host's 4:3/16:9 presentation was not
  captured (capture saves the raw 960x540 framebuffer).

## Gaps and needed shared changes

- `port/src/highway.blood` (owned by another part): mirror highway lane geometry/buttons for `lefty_flip_p1`
  (green<->orange, red<->blue) and replace the port's fret-bit swap; menu Up/Down inversion for lefty is not
  applied.
- Store Songs previews (`setlist_songpreview_monitor`) are not run; the screen is silent with menu music off.
- Results/menu transitions do not have a separate result music stream on the disc (`STREAMS/OTHER` has INTRO,
  ENCORE, WLA and MENMUSIC only); gameplay/result screens stop menu music and use the existing win/fail sounds.
- `SetMenuMusicVolume`/`SetSoundBussParams` state in `Vm` is still recorded; the port reads tags rather than VM
  state for mixing. A script that sets a bus for a non-menu moment (e.g. practice mode's band mute) will not
  change host gains yet.
- The original preview stream level is a product of `Preview_Master_Volume` and `User_Band`/`Music_Setlist`; this
  port approximates it with the band bus gain.
- No browser localStorage/audio run with a real browser; no PS2 footage/audio comparison for widescreen or sound.
