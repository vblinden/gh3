# The main menu script, run and drawn

The disc's `create_main_menu` (`cripts/guitar/guitar_menu.qb.q`, called from `menu/main_menu_flow.qb.q`) runs
through `gh3.qb` and builds the main menu's screen elements. `gh3.menuscript` (`port/src/menu_script.blood`) sets
it up and draws it; `tools/menu_preview.sh textured` runs it against `port/assets/art.bin` and writes a frame.
The game calls this module for both the main menu and the options menu (`docs/MENUFLOW.md`, `docs/OPTIONS.md`).

## What runs

`port/assets/qb.bin` now holds 287 scripts (including the menu, options, sub-screen and store scripts; `docs/SCRIPT.md`
has the build and measurements). The roots added for the menu are:

- `create_main_menu`: the menu itself, plus `create_main_menu_backdrop`, `new_menu`, `create_menu_backdrop`,
  `displaySprite`, `fit_text_in_rectangle`, `add_user_control_helper`, `user_control_build_pills`,
  `user_control_cleanup_pills`, `align_user_control_with_pill`, `align_user_control_with_x`, `fastscreenelementpos`,
  `set_focus_color`, `set_unfocus_color`, `menu_audio_settings_update_*`, `menu_audio_settings_get_buss_volume`,
  `UpdateBackgroundVolume`, `safe_create_gh3_pause_menu`/`create_gh3_pause_menu`, `kill_start_key_binding`,
  `UnPauseGame`, `disable_pause`, `setup_user_option_tags`;
- `glow_menu_element`: spawned by `RunScriptOnScreenElement` for `main_menu_bg2` and the five eyes;
- `Menu_Music_On`: spawned by `create_main_menu`; the preview sets global `isMenuMusicOn = 1`, which is its
  first check on the PS2 branch, so it returns after `SetSpawnInstanceLimits` and `IsPS2`; sound is not played;
- `retail_menu_focus`, `retail_menu_unfocus`, `guitar_menu_highlighter`: handlers named in the menu items'
  `event_handlers`.

`tools/build_qb.py` compiles 287 scripts with 2,089 constants, 43,619 struct fields/array items and 591 globals;
the 14 unported commands left in that blob are in branches these paths do not take (sound, pak manager, debug,
atom helpers); none was reached by the menu, options or store paths.

## Compiler and VM gaps this needed

- **Negative literal after a value** (`Script::Evaluate` 0x286c30 / 0x286c94): `( <old_height> -24 )` compiles to
  a parameter followed by the float `-24.0` with no operator; the evaluator inserts a subtraction of the positive
  number. `tools/build_qb.py` now emits that, which also settles `check_for_star_power_fast` and
  `rock_meter_star_power_off`; `cripts/guitar` compiles 1,913 of 1,915 scripts now.
- **Structs in array literals**: the array bytecode uses an anonymous item opcode that the VM was treating as an
  `ARG_ANON` struct spread, which merged the fields of `{ posL = .. }` into the array. A distinct `ARRAY_ITEM`
  opcode (36, the unused slot is not reused) keeps each struct an item. `gm_hlInfoList` exposed this.
- **`pair.(x, y)`**: the dot operator returns `x*x' + y*y'` for two pairs (`execute_operation` 0x28ec70), used by
  `guitar_menu_highlighter` and `fit_text_in_rectangle`; the VM only allowed a name after `.`.
- **`change`**: `ScriptChangeSymbolValue` 0x24beb8 writes the named field of a global struct (copying the blob
  struct into the pool on first write); the `globalname`/`newvalue` form writes the runtime-named global (used by
  the store scripts).
- **Properties on creation**: a structured `pos` (`{ pair relative }`) is resolved by `SetMorph`'s `resolve_pos`
  (0x13c6e0), not by `CScreenElementProps::SetFromCComponent` (0x13a8c0); applying it in both had moved the menu
  twice. Empty structs passed for optional properties (`dims = {}`, `scale = {}`, `blend = {}`, `internal_just = {}`)
  are ignored as the original's `Get*FromComponent` does.
- **Limits**: `MAX_PARAMS` is 96 (frame locals), `MAX_DEPTH` 12, `MAX_THREADS` 12, `MAX_GLOBALS` 1,600 (the
  career flow, marker arrays and reward scripts added globals), `MAX_TAG_FIELDS`/`MAX_PUSHED_TAGS` 2,048 (career +
  co-op + character/venue tags reach 1,670), `MAX_ELEMENTS` 512 (the full setlist). See `docs/SCRIPT.md` and
  `docs/CONTRACT.md`.

## Commands reached

Names and addresses are from `decomp/gh3.s`. The full table is in `docs/SCRIPT.md`; these are the new ones on this
path:

| Command | Original | What it does here |
|---|---|---|
| `GetGlobalTags`, `SetGlobalTags` | `GuitarFuncs::ScriptGetGlobalTags` 0x2bd620, `ScriptSetGlobalTags` 0x2bd430 | flat tag store in `Vm.global_tags`; `setup_user_option_tags` fills `user_options` (guitar/band/sfx volumes 11), `create_main_menu` reads them into its parameters |
| `SetMenuAutoRepeatTimes` | `Game::ScriptSetMenuAutoRepeatTimes` 0x1c7838 | `(0.3, 0.05)` stored as 300 and 50 ms in `Vm` |
| `IsPS2`, `IsPS3`, `IsXenon` | `CFuncs::ScriptIsPS2` 0x262d20, `ScriptIsPS3` 0x262d58, `ScriptIsXENON` 0x262d90 | true / false / false: no ONLINE/leaderboards item is created on PS2, and the debug item is (the global `enable_button_cheats` is 1) |
| `SetSoundBussParams`, `SoundBussUnlock`, `SoundBussLock` | `CFuncs::ScriptSetSoundBussParams` 0x2534f0, `ScriptSoundBussLock`/`UnLock` 0x2534e0/0x2534e8 | bus volumes recorded (`Crowd`, `User_Guitar`, `User_Band`, `User_Sfx`), the lock/unlock commands do nothing (original returns 0); no audio |
| `SetMenuMusicVolume`, `SetSoundParams` | `CFuncs::ScriptSetMenuMusicVolume` 0x2567b8, `ScriptSetSoundParams` 0x254ee8 | `menu_music_volume = 1.0` for vol 11; `UpdateBackgroundVolume` sets `Backgrounds_Master_Volume` and `SetSoundParams default vol = 50.0` is recorded; no audio |
| `c_UnPauseGame` | `CFuncs::ScriptUnPauseGame` 0x2a3340 | `Vm.paused = false` |
| `SetSpawnInstanceLimits` | `CFuncs::ScriptSetSpawnInstanceLimits` 0x25aea8 | counts this script's live threads; `Menu_Music_On` is within `max = 1`; only `ignore_spawn_request` is ported when over |
| `RunScriptOnScreenElement` | `Front::ScriptRunScriptOnScreenElement` 0x147160 | spawns `glow_menu_element` with `params` and binds the thread to the element id; six threads run the fade loop |
| `LaunchEvent` | `Obj::ScriptLaunchEvent` 0x1dc168, `Obj::LaunchEvent` 0x1dbd48, `Front::CBaseMenu::PassTargetedEvent` 0x1486f8 | runs handlers matching the event; focus on a menu element focuses its first focusable child; a menu repositions on every event |
| `RegisterAtoms`, `DeRegisterAtoms` | `GuitarFuncs::ScriptRegisterAtoms` 0x2bd098, `ScriptDeRegisterAtoms` 0x2bcef8 | keeps the atom group name (`achievement`), clears on deregister; progression not simulated |

Properties added to `port/src/screen.blood`, from `Front::CScreenElementProps::SetFromCComponent` 0x13a8c0,
`Obj::CObject::SetProperties` 0x1cf540, `CBaseMenu::SetProperties` 0x1485a0 and `CTextElement::SetProperties`
0x13d3e0: `event_handlers` (stored as an array, replaced with `replace_handlers`), `internal_just`,
`exclusive_device`, `blend`, `spacing_between`, `padding_scale`, `regular_space_amount`, wrap and pad-handling
flags, `not_focusable`/`focusable`, and `buttonsxenon` → `buttonsps2` font mapping (0x13f3e8) with `\bN` button
glyphs. `LaunchEvent` handler entries are read as ordered components (event, handler, `params`) as
`CEventHandlerTable::add_from_script` 0x1d9250 does; handler scripts run in their own threads, and
`SetScreenElementProps` is the one CFunc handler ported. Handler data is merged before the handler's `params`.

## The element tree

`create_main_menu` creates 43 elements. Ids in the table are QbKeys; `0x8000000n` are the VM's generated ids
(the original's are its own). Positions are after the final `LaunchEvent focus` at the end of the script, in
1280×720 screen units; the children of `0x00d40671` inherit its position (730, 90) and scale 0.8.

| Element | Kind / parent | Position and size | Notes |
|---|---|---|---|
| `root_window` | container | — | engine element added by the host |
| `menu_backdrop_container`, `menu_backdrop` | container, sprite | center (640, 360), 1280×720 | texture `GH3_Main_Menu_BG` → `MENU_MAIN_BG` |
| `0x00d40671` | container / root | (730, 90), scale 0.8 | the menu text container |
| `main_menu_bg_container`, `main_menu_bg2` | container, sprite / root | bg2 at (335, 0), 720×720 | `main_menu_bg2` → `MENU_MAIN_BG_2`; glows |
| `0x80000001` | sprite / bg container | (0, 0), 1280×720, z 2 | `main_menu_illustrations` → `MENU_MAIN_ILLUSTRATIONS` |
| `eyes_BL`, `eyes_BR`, `eyes_C`, `eyes_TL`, `eyes_TR` | sprite / bg container | (93, 676), (1176, 659), (406, 398), (271, 215), (995, 71), 128×64 | each glow thread morphs alpha 1 ↔ 0 |
| `Pause_Menu` | container / root | (0, 0) | made by `safe_create_gh3_pause_menu` → `create_gh3_pause_menu` |
| `main_menu_scrolling_menu` | vscrollingmenu / root | (730, 90), dims (400, 480) | from `new_menu` |
| `vmenu_main_menu` | vmenu / scrolling | (730, 90) | `internal_just [center top]`, `exclusive_device 0`; seven empty focusable text items `0x80000005`–`0x8000000b` (42 px high, z −1) |
| `main_menu_career_text` | text / 0x00d40671 | (706, 90), 191.8×65.0, z 60 | `CAREER`, `fontgrid_title_gh3`, scale (2.0667, 1.9333); focused: rgba (125, 0, 0, 255) halved, shadow off |
| `main_menu_coop_career_text` | text | (730, 150), 185.2×40.3 | `CO-OP CAREER`, scale (1.0667, 1.2), shadow |
| `main_menu_quickplay_text` | text | (702, 174), 286.9×69.4 | `QUICKPLAY`, scale (2.2, 2.0667) |
| `main_menu_multiplayer_text` | text | (670, 236.4), 263.7×49.3 | `MULTIPLAYER`, font spacing 1, scale (1.6, 1.4667) |
| `main_menu_training_text` | text | (718, 270), 227.2×67.2 | `TRAINING`, scale (2, 2) |
| `main_menu_options_text` | text | (702, 331.6), 163.8×49.3 | `OPTIONS`, scale (1.6, 1.4667) |
| `main_menu_debug_menu_text` | text | (694, 498), 175.8×35.8 | `DEBUG MENU`, scale 1.0667, because `enable_button_cheats = 1` |
| `0x80000002`, `0x80000003` | sprite / 0x00d40671 | (677.8, 121.3), (906.0, 121.3), 32.4×32.4, z 50 | highlight bookends (`character_hub_hilite_bookend`), placed by `guitar_menu_highlighter`, right one flipped |
| `0x80000004` | sprite / 0x00d40671 | (697.2, 111.6), 212.0×50.2, z 50 | highlight bar (`white`), placed by `guitar_menu_highlighter` |
| `user_control_container` | container / root | (0, 0) | helper pill container |
| `uc_button_0`, `uc_button_1` | text | (471, 650), (664, 650) | `\b4`, `\bb` in `buttonsps2` (mapped from `buttonsxenon`) |
| `uc_text_0`, `uc_text_1` | text | (507, 653), (718, 653) | `SELECT`, `UP/DOWN` in `text_a4` |
| `uc_pill_0`/`_l_0`/`_r_0`, `uc_pill_1`/`_l_1`/`_r_1` | sprites | from (447, 644.7) and (664, 644.7), 169×45 body and 30×45 ends | `Control_pill_body` / `Control_pill_end`; aligned by `user_control_build_pills` |

Global changes made by the script are visible too: `default_menu_focus_color` = (125, 0, 0, 255),
`default_menu_unfocus_color` = `menu_text_color`, `current_song` = `welcometothejungle`,
`player1_status`/`player2_status` `character_id` = `axel`, `check_for_unplugged_controllers = 1`,
`invite_controller = -1`, `setlist_previous_tier = 1`, `current_num_players = 1`, and the `player1_status.controller`
field. `vm.events` is 2: the first focus from `new_menu` (before any item exists), the second after the items
are created; the second calls `retail_menu_focus`, `SetScreenElementProps no_shadow` and
`guitar_menu_highlighter` on the first item.

## Preview

```sh
python3 tools/build_qb.py          # and tools/build_art.py if port/assets/art.bin is missing
tools/menu_preview.sh              # outlines only
tools/menu_preview.sh textured     # the elements themselves
sips -s format png tmp/menupreview/menu.bmp --out tmp/menupreview/menu.png   # macOS
```

`tools/menu_preview.blood` builds a `Vm`, sets `isMenuMusicOn = 1`, runs `setup_user_option_tags` and
`create_main_menu`, prints the 43-element tree as text (`report.txt`) and writes `menu.bmp`. `menu_script.blood`
maps the menu texture names to `art.bin` images (`GH3_Main_Menu_BG` is `MENU_MAIN_BG` = `menu_main_bg.img`,
`main_menu_bg2` is `MENU_MAIN_BG_2`, `main_menu_illustrations` is `MENU_MAIN_ILLUSTRATIONS`, the five
`main_menu_eyes*` are `MENU_MAIN_EYES_*`, `white` is `WHITE` = `panelsprites/white.img`,
`character_hub_hilite_bookend` is `CHARACTER_HUB_HILITE_BOOKEND`,
`Control_pill_body`/`Control_pill_end` are `HELPER_PILL_BODY`/`HELPER_PILL_END`, and the options-menu names are
in the same table; `docs/OPTIONS.md` lists every desc-to-file mapping). It measures
`fontgrid_title_gh3`/`text_a4`/`buttonsps2` from `art_meta`, and draws sprites and text with the same
z-order/parent transforms as `hud_script.blood`.

The textured frame was looked at (960×540). What it shows:

- the real main menu collage: `MENU_MAIN_BG` stretched to 1280×720, the 720×720 `MENU_MAIN_BG_2` at x 335, the
  illustrations, and the five eyes at their scripted corners;
- the seven title strings on the right in `fontgrid_title_gh3`, with shadows, the ragged sizes from their
  scales: dark red **CAREER** first (focused), then orange **CO-OP CAREER**, **QUICKPLAY**, **MULTIPLAYER**,
  **TRAINING**, **OPTIONS** and the small **DEBUG MENU** near the bottom;
- the highlight: a light bar behind CAREER with a bookend at each end (the left one upright, the right one
  flipped), placed by `guitar_menu_highlighter`;
- at the bottom, **SELECT** and **UP/DOWN** in `text_a4`, preceded by the two green/strum button glyphs from
  `buttonsps2` (`\b4`, `\bb`) over the dark rounded pill body and end caps.

What is wrong or missing:

- `art.bin` now holds all 17 main menu sprites' textures (the artwork is 256×512 or smaller stretched by the
  script's `dims`) and the preview reports `no texture 0`, 17 sprites and 11 texts.
- `buttonsxenon` is mapped to `buttonsps2` as the executable does; the green button and strum-bar glyphs are
  drawn from `buttonsps2`'s `\bN` table.
- The menu text and the background are from the scripts with no layout guesses. The font space advance and
  glyph rectangles come from `art_meta` (`FONT_FONTGRID_TITLE_GH3_*`, `FONT_TEXT_A4_*`, `FONT_BUTTONSPS2_*`);
  `guitar_menu_highlighter` uses those measured widths (the highlight bar is 212 wide for career).
- Nothing was compared with PS2 or emulator footage yet, so the exact artwork scaling (the three menu images are
  512×512 stretched by the script's `dims`) and the dark red focus colour are from the script and the data, not
  eye-checked against a capture.
- Compared with the current plain menu in `port/src/game.blood` `draw_menu` (a flat song list over a dim
  loading background with `gh3.text`), this preview is the real main-menu screen with its backdrop, title
  artwork, tooltip text and highlight state, minus the textures above.

## Tests

`blood check` and `BLOOD_NO_VERDICT_CACHE=1 blood test`: **134 tests, all pass** (including the options
sub-screen and store tests; `tools/menu_preview.sh` is separate). New in `port/src/menu_script_tests.blood`:

- `create_main_menu` from `assets/qb.bin` with no art textures: 43 elements, 6 glow threads, the tag store values
  from `setup_user_option_tags`, `SetMenuAutoRepeatTimes` 300/50 ms, music volume 1.0, bus/sound-param recording,
  the atom group, the container and title positions/scale, the focused CAREER colour/shadow/dims, the
  CO-OP/QUICKPLAY/DEBUG positions, 2 events and the three highlight sprites at z 50, the helper pill positions
  and `buttonsps2` mapping, then 360 updates where an eye alpha leaves 1 without error;
- drawing with a white 256×512 atlas for all 317 images: outlines and textured counts (17 sprites, 11 texts,
  0 missing textures, 7 unseen empty menu items, no missing font) and pixels drawn.

`port/src/qb_tests.blood` adds a made-up script for the negative literal subtraction, pair dot product, structs
in arrays, and a `change structurename` field write (plus the error for a missing struct). It also checks that a
missing parameter reads as NONE and that bare `gettags` copies the bound element's `id` and tags into a handler.
The `change globalname/newvalue` form reports `ERR_NO_GLOBAL` for a missing global in `hud_script_tests.blood`.

## Save/load dialog notes

The memory-card dialog scripts are compiled too (`create_ps2_saveload_screen`,
`create_ps2_trc_menu`, `get_string_ps2`, ...). `menu_script.blood` draws their
`Dialog_Title_BG` halves with `flip_v` as a left-right mirror and `flip_h` as
a top-bottom mirror (flag names are by axis, not direction), draws a text
element's shadow when its fill alpha is zero (the header's second pass), and
skips `^` highlight markers in `text_a4` text with no advance; `screen.blood`
does the same in width/line measurement. The `brick_textbox_bg` backdrop is
the appended `BOOT_BRICK_TEXTBOX` image and the 527-entry texture table maps
it in place of the unused `Encore_Arm_01` alias. Inspect dialog frames with
`tools/capture.sh -m`; details and timings are in `docs/PERSISTENCE.md`.

## Not done

- **Menu input**: focus/unfocus on pad events, `vmenu` layout (`reposition`, `find_focusable_item`), activation
  (`pad_choose` handlers and `ui_flow_manager_respond_to_action`), `LaunchEvent broadcast`, handler groups and
  `exception`/`cfunc` flags, waiting for events. `guitar_menu_highlighter` and `retail_menu_focus`/`unfocus`
  run through `LaunchEvent focus` here; `layout_menu` is used by the options and store screens.
- **Other menus and sounds**: besides the main menu, the options menu creation/scripts are compiled and run in the
  game (`docs/OPTIONS.md`); the AUDIO, VIDEO, CONTROLLER and SAVE / LOAD sub-screens and THE STORE's hub and
  category screens run too, while the flow manager, MANAGE BAND/VIDEOS/TOP ROCKERS/CHEATS, character menus,
  music streams and sound effects are not. `Menu_Music_On` is compiled and returns via the host's `isMenuMusicOn = 1`;
  `EnableMenuMusic`/`EnableUserMusic`/stream commands remain unsupported and would error if reached.
- **Host integration**: the game now loads `gh3.menuscript` and draws the main and options menus from `Game`;
  `hud.blood`/`draw_menu` remain for the quickplay list and no-qb fallback. Text block layout now wraps at
  `dims_x / (scale × internal_scale)` and `shadow` applies to text blocks (needed for the loading screen tip;
  `docs/MENUFLOW.md`). No browser timing and no HS/PS2 comparison.
