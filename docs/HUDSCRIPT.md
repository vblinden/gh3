# The HUD script, drawn and driven by game state

The disc's HUD-creation and gameplay-update scripts run through `gh3.qb`, the
elements they leave are drawn by `gh3.hudscript`, and `update_score_fast` now
updates them from player state. Code: `port/src/qb.blood`, `port/src/screen.blood`,
`port/src/hud_gameplay.blood`, `port/src/hud_script.blood`; preview:
`tools/hud_preview.blood`, `tools/hud_preview.sh`. The game does not call this
module yet.

## What runs

`port/assets/qb.bin` is built from `setup_hud` (`cripts/guitar/guitar_hud.qb.q`)
and the gameplay HUD scripts, with their callees, the globals they read and the
string `p1` as `port_player_text_p1`. 25 scripts, 3,975 instructions, 252
constants, 2,977 struct fields/array items, 27 globals; 83,562 bytes.

| Script | When it runs |
|---|---|
| `setup_hud` | host, with `player=1`, `player_status=player1_status`, `player_text=$port_player_text_p1` |
| `get_num_players_by_gamemode` | called by `setup_hud`; one player in `p1_career` |
| `create_2d_hud_elements` | called by `setup_hud`; `g_hud_2d_struct_used = career_hud_2d_elements` |
| `displayText` | called by `create_2d_hud_elements` for the score text and four counter digits |
| `reset_hud_text` | called by `setup_hud`; hides the labels |
| `move_2d_elements_to_default` | preview's `slide_in`, with `morph_time = 1.0` |
| `morph_2d_hud_elements` | called by the slide |
| `morph_gamertags` | called by the slide (no gamertag elements exist, so it does nothing) |
| `net_setup_solo_hud` | compiled because `setup_hud` can call it; **not reached** here |
| `update_score_fast` | host/tests with `player_status = player1_status`; `UpdateScoreFastInit` once, then `wait_for_correct_frame`, `WaitOneGameFrame`, `GetSongTimeMs`, `UpdateScoreFastPerFrame` |
| `wait_for_correct_frame` | called by `update_score_fast`; needs `playing_song_for_real = 1` to wait |
| `hud_move_note_scorebar` | spawned by `GetCurrentMultiplierFast` when the run first reaches 25; slides `HUD2D_note_container` in |
| `hud_flip_note_streak_num` | spawned by `GetCurrentMultiplierFast` every 10 run at 25+; flips one counter digit |
| `hud_show_note_streak_combo` | spawned at run 50, 150, 250…; creates the `%d Note Streak!` text container |
| `GH_SFX_Note_Streak_SinglePlayer`, `SoundEvent` | spawned by the streak message; `SoundEventFast` records the event key in the VM (no audio) |
| `isSinglePlayerGame`, `destroy_menu`, `destroy_generic_backdrop` | called by the streak message |
| `hud_flash_red_bg_p1`, `hud_flash_red_bg_p2`, `hud_flash_red_bg_kill` | spawned/killed by `UpdateScoreFastPerFrame` below the rock meter's red threshold |
| `hud_activated_star_power` | spawned by the game when star power starts; calls `hud_activated_star_power_spawned` |
| `hud_activated_star_power_spawned` | waits a frame, spawns `kill_pulsate_star_power_bulbs`, morphs `HUD2D_score_flash`, calls `UpdateNixie` |
| `kill_pulsate_star_power_bulbs` | kills pulsate scripts and calls `KillPulsateStarPowerBulbs` |

`spawnscriptnow` and `KillSpawnedScript` are now ported, so the spawns from C
and from scripts work. Spawned scripts not in the blob stop the VM with
`ERR_NO_SCRIPT`.

## Engine commands ported for gameplay

Names and addresses are from `decomp/gh3.s`.

| Command | Original | State |
|---|---|---|
| `UpdateScoreFastInit` | `GuitarFuncs::ScriptUpdateScoreFastInit` 0x2b04b0 | ported for `player1_status`/`player2_status`; resolves all element ids into `HudGame` and resets the per-player caches; the face-off extra-element branch stops with `ERR_UNSUPPORTED` |
| `UpdateScoreFastPerFrame` | `GuitarFuncs::ScriptUpdateScoreFastPerFrame` 0x2b2a48 | ported; see below |
| `UpdateNixie` | `GuitarFuncs::ScriptUpdateNixie` 0x2c9c18 | ported: sets the player's cached run and multiplier to -1 so the next frame refreshes the nixie |
| `wait_for_correct_frame_cfunc` | `GuitarFuncs::Scriptwait_for_correct_frame_cfunc` 0x2cf5d0 | ported: true when `(player == 1) == (current_frame_toggle == 1)` |
| `GetScreenElementProps` | `Front::ScriptGetScreenElementProps` 0x1478f8 | **partly**: only `pos` (the element's current x,y) is returned; using any other property is `ERR_NO_PARAM` |
| `obj:gettags` | `Obj::CObject::MembFunc_GetTags` 0x1cf778 | ported: all tags become script parameters |
| `obj:getsingletag <name>` | `Obj::CObject::MembFunc_GetSingleTag` 0x1cf818 | ported |
| `spawnscriptnow` | `CFuncs::ScriptSpawnScriptNow` 0x25acf8, `Script::SpawnScript` 0x28d2a8 | ported for a script name, `params`, `id`; callback/permanent/net flags are ignored, not stored |
| `KillSpawnedScript` | `CFuncs::ScriptKillSpawnedScript` 0x25b170 | ported by `name` and/or `id` |
| `SoundEventFast` | `CFuncs::ScriptSoundEventFast` 0x253d88 | **records** the event QbKey in `Vm.last_sound` and counts it; no audio is played |
| `KillPulsateStarPowerBulbs` | `GuitarFuncs::ScriptKillPulsateStarPowerBulbs` 0x2c9c80 | ported: restores each tube/full alpha from the `old_alpha` tag (1 if absent) and sets the rock glow alpha to 0 |
| `FormatText textname` | `CFuncs::ScriptFormatText` 0x2592f8 | added beside `checksumname`: `%d`/`%i` of a number into the VM's 64-byte format buffer |

The C helpers called by `UpdateScoreFastPerFrame` are ported inside
`port/src/hud_gameplay.blood`:

- **`GetCurrentMultiplierFast`** (0x2b17b0): multiplier 1/2/3/4 from
  `current_run` under 10/20/30, doubled when `star_power_used = 1`; co-op sums
  both players' runs. Spawns `hud_move_note_scorebar` at 25, `hud_flip_note_streak_num`
  with `dial_num` 4/3/2/1 at multiples of 1000/100/10/other, and
  `hud_show_note_streak_combo` at 50 and each 100 after 50. Skips the combo
  message in `p2_battle`, boss battles, attract mode and end credits. Updates
  the four note-counter digit texts and hides the counter drum icon at 1000+
  notes, only if the counter has been moved in.
- **`animate_bulbs_up`** (0x2b2440): threshold per tube 100/6 = 16.6667 star
  power; each tube's fill child scales to `(small_bulb_scale × 0.8, 3 × share)`
  and the full child's alpha is the share (1 when full), in order 1..6. Writes
  the `old_alpha` tag on the full child when rising and `old_animate_bulbs_star_power_p1/2`
  in the script globals. Returns early in `p2_battle`/boss battles. The
  original's `old_animate` check and missing-tube return are kept.
- **`UpdateTimeInLead`** (0x2b2018): returns immediately when
  `current_num_players = 1`; any other player count stops with `ERR_UNSUPPORTED`.
- **`UpdateCurrentSectionName`** (0x2b1e28): only does work in `training`;
  every other mode returns immediately, and `training` stops with
  `ERR_UNSUPPORTED`.

Element arrays that the original keeps as `GuitarFuncs::gHUD*` globals of C++
pointers are `HudGame` fields holding screen element ids (0 when absent). The
per-player caches (`last_score`, `last_star`, `last_health`, `last_run`,
`last_mult`, `counter_moved`) are the same fields the C wrote in `0x3731e8…`.
The original's cached game-mode / flags are read from their script globals
living in `qb.bin` (`game_mode`, `boss_battle`, `is_attract_mode`,
`end_credits`, `current_num_players`, `health_scale`).

### Exact behaviour kept (including quirks)

Read from the decompiled branches and asserted in tests:

- Score text is `%d` of the truncated score; co-op shows the sum of both
  players. If the digit string is longer than 5 (co-op: 6), the score text's
  scale becomes `(score_frame_width / measured width, 1.0)`. `score_frame_width`
  comes from `g_hud_2d_struct_used` (175 in `career_hud_2d_elements`).
- The rock needle angle is `(health_scale - current_health) / health_scale × -84 + 42`
  (co-op: average × -148 + 74). For a positive angle, green background alpha is
  `angle/14` clamped to 1, yellow background is 1; green lights on at `angle > 14`,
  yellow lights below. For a negative angle, yellow background is
  `abs((angle + 14) / -14)` above -14, none below; yellow lights above -14, red
  lights at or below -14; red flash flag at or below -31.5.
- The five score lights are cleared only when fewer than 2 are lit; otherwise
  only the newly lit ones are turned on (the original logic). Their textures
  change with multiplier: 3 = green, 4 = purple, any star power = blue.
- Six nixie positions map to multipliers 1,2,3,4,6,8. A matching index turns
  the A texture on when star power is off (the original does **not** turn B off
  in that branch) or B on and A off when star power is on; a non-matching index
  turns B off except indices 0 and 2, and A off except 4 and 5. `UpdateNixie`
  is what makes star-power on/off take effect without a run change.
- Red flash scripts start at `g_flash_red_going_pN = 0` below the threshold and
  are killed through `hud_flash_red_bg_kill` when above it.
- `SoundEventFast` is an I/O boundary: the VM stores the event QbKey for the
  host, but nothing plays audio.

## Screen state added for gameplay

- **Runtime text**: `Screen.text_store` is 4,096 bytes (16 bytes per element).
  A text element whose text came from `FormatText textname` or from a gameplay
  command (`%d` score, counter digits) carries `TEXT_RUNTIME = 11` and an offset
  into that store; `text_of` reads it like blob text. `Value` kind `RSTRING`
  holds a formatted string in `Vm.format_buf` until copied to an element.
- **Text dims** are measured when text/font/spacing changes, using the same
  `art_meta` glyph metrics `hud_script.blood` draws with (`num_a7`, `num_a9`,
  `text_a4`). Other fonts measure 0; `text_a6` labels are still not in
  `art.bin`.
- **Extra textures** registered for the score lights: all nine `blue`,
  `green` and `purple` variants in `art.bin` are now in `hud_script.blood`'s
  texture table, so a multiplier-3 preview draws its green lights.
- **Position forms**: a struct with an anonymous pair and `relative` flag
  (`{ <ease_off> relative }`, used by `hud_move_note_scorebar`) is now read, as
  well as `pos = pair` and `{pos = pair relative}`.
- Threads remember the script QbKey and spawn id so `KillSpawnedScript` can
  find them by name or id.

## Preview with gameplay state

```sh
python3 tools/build_qb.py          # and tools/build_art.py if port/assets/art.bin is missing
tools/hud_preview.sh textured gameplay
sips -s format png tmp/hudpreview/hud.bmp --out tmp/hudpreview/hud.png   # macOS
```

Without `gameplay` the preview renders the 86-element HUD after the 1 s
slide-in, as before. With it, the preview feeds `player1_status` this state:
score 4304, 27-note run (multiplier 3), health 0.8 of 2, 50 star power,
`star_power_used = 0`, `playing_song_for_real = 0`, then spawns
`update_score_fast` and runs 240 more updates (4 s at 60 updates/s). The last
textured frame (`tmp/hudpreview/hud.png`, looked at) shows:

- score **4304** in `num_a9`, with the `HUD2D_score_body` frame;
- multiplier **3** in green `HUD_SCORE_NIXIE_3A`, with the score box's left
  column showing **three full green lights and one half green light** (7 lights
  from a 27 run);
- the note counter slid in under the score box with the drum icon and digits
  **0**, **2**, **7** (the hidden thousands 0 is behind the icon, as the
  element's z 26 sits over the digit z 25);
- the rock meter with its needle at **-8.4°**, yellow background alpha **0.4**,
  yellow lights (green background/red lights off) and the three small star
  tubes lit orange, the three big tubes still at `initial_pos` inside the body.

Text, sound effects and particle effects are not drawn: `SoundEventFast`
records the event only, and the big star-power tubes only rise when
`show_star_power_ready` / `rock_meter_star_power_on` run, which is not ported
yet. `art.bin` has no `text_a6`, so the separate `setup_sprites` labels
(including `star_power_ready_text`) are neither created here nor drawable.

Positions and sizes still match `docs/HIGHWAY.md` and `port/src/hud.blood`;
the differences now are the state-dependent ones that `hud.blood` also models,
except:

- `hud.blood` draws the large tubes out when star power >= 50; the script
  frame leaves them at `initial_pos` until the unported star-power-ready script
  moves them.
- `hud.blood` draws the score lights/streak arcs with its own tier table; the
  script frame updates textures and alpha through the original C.
- `hud.blood`'s fill element width is 64 × bulb scale; the decompiled
  `animate_bulbs_up` scales the `tube` child x by `small_bulb_scale × 0.8`
  (0.56), so the script's glow fill is narrower. This was read from 0x2b262c
  and 0x2b27f0, not yet compared with PS2 footage.

## Tests

`blood check`, `BLOOD_NO_VERDICT_CACHE=1 blood test`: **96 tests, all pass**
(`tools/verify_port.sh` also builds web and native). New in
`port/src/hud_script_tests.blood` plus the existing `qb.blood` tests:

- `update_score_fast` from `qb.bin` after `setup_hud` and the slide: score
  digits, four counter digits, counter container position (1610 → 810), needle
  angle, rock background/lights alphas, nixie alpha/texture, score lights
  textures/alphas, star tube full alpha and scale.
- transitions: six-digit score shrinks to `175` wide and scale y 1; star
  power on swaps to blue `B` nixie/lights and fills six tubes; red flash starts
  and kills; run 50 creates `HUD_Note_Streak_Combo1` with text
  `50 Note Streak!` and records `UI_SFX_50_Note_Streak_SinglePlayer`;
  `hud_activated_star_power` flashes, kills pulsate scripts and forces the
  star nixie (`8b`) through `UpdateNixie`.
- `spawnscriptnow` of a script not in the blob stops with `ERR_NO_SCRIPT`.

## Not done

- **Star-power ready**: `show_star_power_ready`, `rock_meter_star_power_on`
  (with its stateful `*_CFunc_*`), `rock_back_and_forth_star_meter`,
  `rock_meter_star_power_off` (its QB also hits the known two-values parser
  refusal), `pulsate_*` (`getsingletag` is ported), `hud_glowburst_alert`,
  `hud_lightning_alert`. The big tubes therefore do not rise yet.
- `setup_sprites` and its labels (`star_power_ready_text` etc.); fonts
  `text_a6`, `text_a5`, `text_a10`, `text_a1` are not in `art.bin`.
- Co-op/battle/face-off branches of `UpdateScoreFastInit`/`PerFrame` beyond
  what the decompiled code says; face-off extra lookups, training
  `UpdateCurrentSectionName`, multi-player `UpdateTimeInLead` stop with
  `ERR_UNSUPPORTED`.
- `GetScreenElementProps` beyond `pos`; `GetTags` beyond six tags; `{id child}`
  ids, shear, child anchor, text blocks, menus, events, focus, blur, sprite
  UV frames/tiling/scroll, proportional/absolute positions.
- The C side of the HUD is not called by the game yet; the hosts do not ship
  `qb.bin`/`art.bin`. Not compared with PS2 or emulator footage.
