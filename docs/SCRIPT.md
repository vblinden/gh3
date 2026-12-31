# Scripts

## Decision

**Run the original presentation scripts in a Blood interpreter. Keep the rules in Blood.** (Phase 3, 2026-12-30.)

- Menus, HUD, cameras, light shows: interpret the disc's QB. The interpreter's time and memory are small.
- `GuitarFuncs`, judging, scoring, the highway: hand-written Blood, as now (`play.blood`, `highway.blood`).
- `hud.blood` stays until something draws the screen elements and more of the HUD scripts run.

The interpreter is the small part. The work is the engine the scripts talk to.

## What runs today

The disc's `setup_hud` (`cripts/guitar/guitar_hud.qb.q`) builds the single-player HUD from its bytecode:
86 screen elements through `create_2d_hud_elements`, `displayText`, `reset_hud_text` and
`get_num_players_by_gamemode`. Then `move_2d_elements_to_default`, `morph_2d_hud_elements` and
`morph_gamertags` slide the rock meter and score into place over time, through a port of the original's
morphing. `update_score_fast` now also runs the gameplay HUD update from player state: its C callees
(`UpdateScoreFastInit`, `UpdateScoreFastPerFrame`, `GetCurrentMultiplierFast`, `animate_bulbs_up`,
`UpdateNixie`, `KillPulsateStarPowerBulbs`) and the scripts it spawns (`hud_move_note_scorebar`,
`hud_flip_note_streak_num`, `hud_show_note_streak_combo`, red-face flash, star-power activation flash) are
ported in `port/src/hud_gameplay.blood`. `port/src/hud_script.blood` draws the sprites and text those
elements use; `tools/hud_preview.sh textured gameplay` runs the state through it and writes a frame (BMP,
looked at as PNG). Nothing in the game calls `gh3.qb` or `gh3.hudscript` yet, and nothing was compared with
a PS2 or an emulator. Details: `docs/HUDSCRIPT.md`.

The disc's main menu creation script `create_main_menu` (`cripts/guitar/guitar_menu.qb.q`) now runs too:
`setup_user_option_tags` fills the global tags, the menu script reads them, builds 43 elements (the main
menu backdrop, five eye glows, seven title texts, the menu and its focus items, highlight sprites and the
two user-control helper pills) and launches the focus event that highlights CAREER. `port/src/menu_script.blood`
draws it and `tools/menu_preview.sh textured` writes a frame. `port/src/menu_script_tests.blood` covers the
element tree, the focus event, the glow threads and drawing, with the highlight bar, bookends and pill
sprites now drawn from `art.bin`. Details and gaps: `docs/MENUSCRIPT.md`.

The disc's options menu creation script `create_options_menu` (`cripts/guitar/menu/menu_options.qb.q`) now
runs too: it creates 40 elements (backdrop, poster, highlight bar, floating monster, two OPTIONS titles, nine
menu rows, three tapes with shadows and three helper pills), launches focus on `om_text_1` so
`options_menu_hilight` moves the highlight bar and focuses the row, and spawns `anim_float` through
`RunScriptOnScreenElement`. `port/src/options_script.blood` builds it and `tools/options_preview.sh textured`
writes a frame. The game calls it in a second VM (`MenuState.options_vm`) when OPTIONS is chosen; Up/Down run
`options_change_index` through `pad_up`/`pad_down` LaunchEvents, and Back returns to the main menu without
touching its VM or focus (`docs/MENUFLOW.md`). The fonts `text_a5` and `text_A11_Large` the script asks for do
not exist on the disc; the original's `CTextElement::SetFont` 0x13d730 falls back to its script global
`missing_font = text_a4`, and the port's `normalize_font` does the same, so the 11 texts draw in `text_a4`. The
options script's `options_change_index` does `LaunchEvent target = <id>` before `gettags`, so `launch_event_command`
now implements `Obj::LaunchEvent`'s fallback to the calling script's bound object when the target does not
resolve. Details, the `gettags` command and missing-parameter rule, art mappings, the font fallback and gaps:
`docs/OPTIONS.md`.

The nine options category sub-screens (AUDIO, VIDEO, CONTROLLER, MANAGE BAND,
SAVE / LOAD, VIDEOS, THE STORE, TOP ROCKERS and CHEATS, plus the three
calibration screens opened from VIDEO/CONTROLLER) build and run in a third VM
(`MenuState.sub_vm`) on Enter; their focus/unfocus/volume/toggle handlers, the
video list's pad_up/pad_down scroll handlers and the calibration input steps
run through LaunchEvents and
`menu_step_sub`/`options_sub.blood`/`options_videos.blood`/`options_calib.blood`.
The store, manage-band, TOP ROCKERS, CHEATS and calibration helpers are
described below and in `docs/OPTIONS.md`.
`screen.blood` gained `layout_menu` (CBaseMenu::reposition),
`set_event_handlers` per-event `replace_handlers`, `SetScreenElementLock`
state and `focusable`; `qb.blood` gained the menu selected-child/focused rules
of CBaseMenu::PassTargetedEvent, bare-name script flags,
`GetScreenElementPosition`, `SetScreenElementLock`, `GetLanguage`,
`SetStereoSound`, `SetScreen`, `SetProgressive`, `IsGuitarController`, `IsPAL`,
`English`, `GetPlatform`, `GetUpperCaseString` and string-content `=`/`!=`. `menu_script.blood` maps all sub-screen, calibration and store texture desc
names art.bin has and draws untextured sprites through the white image.
What each screen does and what remains a hint is in `docs/OPTIONS.md`.

TOP ROCKERS runs the disc's `create_top_rockers_menu {for_options = 1}` in
`sub_vm` (entered by `menu_enter_sub` through `options_rockers.blood`). It
builds the poster, song line, five score rows and BACK helper from the seeded
default top-score tags. That needed a fixed runtime string table in `Vm` (160
slots of 64 bytes; `RSTRING` is now a slot and length), 64-byte per-element
text slots (`Screen.text_store` 16 KB), general `FormatText` placeholders
(`%x` names an argument by one-character QbKey; int/float/string/RSTRING/
pair/vector; `usecommas`, `integer_width`, `decimalplaces`), string `+` and
`=`, `GetUpperCaseString`, `StringToCharArray`, and recursive struct/global
reference field lookup for `$gh3_songlist_props`. `docs/OPTIONS.md` lists the
screen, tags and gaps.
The cheats screen (`create_cheats_menu`) runs too, on CHEATS (row 8) in the
same third VM: 43 elements (the poster, two tapes with shadows, the warning
container and textblock, `guitar_sprite`, the highlight bar, the scrolling
menu with seven cheat rows and `enter cheat`, and three helper pills). The
seven cheat rows run the script's `toggle_cheat` / `toggle_hyperspeed`
`pad_choose` handlers when unlocked; a fresh tag store leaves them `locked`.
Enter on `enter cheat` now runs the disc's Enter Cheat zoom and strum-code
flow (`cheats_zoomin_guitar`, `create_cheat_guitar_strum`, `unlock_cheat`,
`updateUnlockedCheats`, `cheat_award_text`) through `options_cheats.blood`
and the new guitar CFuncs (`GetHeldPattern`, `GuitarGetAnalogueInfo`,
`ControllerMake`, `CasttoInteger`, `obj_getid`, `KeyOffAllSfx`). `unlock_cheat`
sets the cheat global and `user_options.unlock_Cheat_*`, including the
`Unlock`/`UnlockAllEverything` bonus codes that run `GlobalTags_UnlockAll`;
`show_cheat_warning`'s bare checksum comparisons resolve to globals, so the
warning pill becomes visible when No Fail or Easy Expert is ON. Gameplay
reads the resulting `CheatState` (hit windows, No Fail, Hyperspeed travel,
Large Gems gem/sustain sizes, Performance Mode HUD/star/streak suppression,
Air Guitar flag). Details and gaps: `docs/OPTIONS.md` and `docs/GAMEPLAY.md`.
The three calibration screens (`create_calibrate_lag_menu`,
`create_whammy_bar_calibration_menu`,
`create_star_power_trigger_calibration_menu`) run in `sub_vm` through
`options_calib.blood`; VIDEO's Calibrate Lag row and CONTROLLER's Calibrate
Whammy row open them, and Right on the whammy row opens star-power trigger
calibration (no original menu row). The lag screen creates 15 moving circles
and averages the middle hits into `user_options.lag_calibration`, which
`game.begin` subtracts from `Play.input_offset_ms`; manual adjust/reset and
the whammy/star axis sampling with the documented keyboard/pad fallbacks are
wired. `Song_Summary_Circle_2p` is not in `art.bin` yet, so the lag countdown
circle draws untextured. Details: `docs/OPTIONS.md`.
MANAGE BAND's `create_choose_band_menu` and `create_manage_band_menu`
run in the same third VM on Enter. `qb.blood` gained
`CFuncs::ScriptGetRandomValue` 0x257ca8 (`integer` a..b inclusive via
`Mth::Rnd`, or a float with `resolution`), a general `FormatText`
(`CFuncs::sFormatText` 0x258ef8): single-character `%name` components shown by
the original (`%i`/`%d` numbers, `%g`/`%n` strings; `\%` and `%%` literal),
plus `GetGlobalTags`-backed band tags seeded by `gh3.qb.seed_band_tags`.
`screen.blood`'s `layout_menu` (CBaseMenu::reposition) now centres a
vertical menu's children on its `dims_x` with `internal_just_x` (and the
horizontal equivalent on `dims_y`), which is what puts choose band's rows at
x 725 under its 650-wide menu. Details and the manage-band layout gap are in
`docs/OPTIONS.md`.

`port/src/qb_tests.blood` checks:

- the slide-in with one player: the position at every other update of the main slide, and at chosen updates of the two
  overshoot morphs, worked out from the structs the script reads and the morph formulas; the update it settles at;
- face-off takes the other branches; a boss battle's `spawnscriptnow` of an uncompiled script stops with
  `ERR_NO_SCRIPT`;
- a negative literal straight after a value subtracts it (as in `( <x> -24 )`), a `.` between two pairs is their dot
  product, a struct inside an array stays a struct, and `change structurename` writes a field of a global struct;
- a missing parameter reads as NONE, and bare `gettags` copies the bound element's `id` and tags into an event
  handler script; `options_sub_tests.blood` checks the sub-screen scripts built on the new commands, per-event
  handler replacement, bare script flags, row layout and untextured sprite drawing;
- made-up scripts (`tools/qb_tests_data.py`, assembled to QB bytes by `tools/qb_asm.py`, compiled like the disc's):
  arrays, `return`, `switch`, counted `repeat`, structs, `<...>`, globals by name, commands by name, the `Random`
  family, collecting the pool, and the screen element commands.

`port/src/hud_script_tests.blood` checks the added commands and properties (`change`, `GetArraySize`,
`AddParams`, `StructureContains`, `FormatText`, `GetScreenElementDims`, `SetTags`, parents, scales, turns,
dims, shadow and text spacing), pixel checks of a sprite and a text element, that the disc's `setup_hud`
creates all 86 elements and the slide takes its containers to their final positions, and the gameplay HUD:
running `update_score_fast` from player state (score digits and scaling, nixie, score lights, needle,
rock background/lights, star tubes, counter digits/position), star-power activation (`UpdateNixie`, flash),
red-flash start/kill, and the 50-note streak message with its sound event.

## How it works

`tools/build_qb.py` compiles the listed scripts, the scripts they call and the globals they read into
`port/assets/qb.bin` (game data, not committed), and the test scripts into `port/assets/qb_test.bin`. It refuses what
it does not know. Its parse of `if`, `elseif`, `else` and `endif` is checked against the jump offsets stored in the
bytecode. The jumps of `switch` and `case` are **not** checked against it.

An array literal element uses its own opcode (`ARRAY_ITEM`), not `ARG_ANON`: an anonymous command argument that is a
struct is spread into named arguments, while an array of structs keeps each struct as one item. The
`tools/qb_tests_data.py` `arrays`/`structs` scripts do not cover structs in arrays; `list_dot` and the menu tests do.

`port/src/qb.blood` (namespace `gh3.qb`) runs it: `init`, `add_element`, `set_global`, `arg` + `spawn`, then `update`
once per game frame with the song clock. Hosts also name texture sizes with `add_texture`. A script reads the clock
as it starts, so `update` must have run with the current time before `spawn`. `port/src/screen.blood` holds the screen
elements. The blob is passed in and never copied. `Vm` has a fixed size and running allocates nothing.

Blob, little endian `u32` unless said: `"GHQB"`, counts of scripts, instructions, constants, struct fields and
globals; scripts (name, first instruction, constant of the defaults struct); instructions (opcode, operand);
constants (kind, a, b); struct fields and array items (name, kind, a, b); globals (the same); string bytes. The
machine is a stack machine; the opcodes are listed at the top of `build_qb.py`.

Structs and arrays built while running live in a pool of two halves of 2,048 fields. When the half in use is full,
what can still be reached is copied to the other. Values are copied, never changed in place.

A global that `qb.pak` does not have compiles; reading it is an error (`ERR_NO_GLOBAL`).

## Coverage

`tools/build_qb.py --coverage` compiles each script of `qb.pak` on its own. Compiling is **not** running: an unported
command compiles into an instruction that raises.

| Scripts | Total | Compiled at the decision | Compile now |
|---|---:|---:|---:|
| all | 3,436 | 1,499 | 3,423 |
| `cripts/guitar` | 1,915 | 781 | 1,913 |
| `guitar_hud*`, `guitar_menu*`, `menu/` files | 1,279 | 538 | 1,274 |

`create_main_menu` compiles now; the 53 two-values refusals were settled from
`Script::Evaluate` (0x286b38): a negative number token directly after a value is an implied subtraction of the
positive number (0x286c30 for ints, 0x286c94 for floats), as in `( <old_height> -24 )`. `check_for_star_power_fast`
and `rock_meter_star_power_off` in `cripts/guitar` compile too (the remaining two refusals there are
`add_text_to_column` and `guitarist_idle`).

The compiled `qb.bin` (386 scripts, 42,982 instructions, 2,881 constants,
45,032 struct fields and array items, 677 globals; 1,236,462 bytes) names 11
engine commands that are not ported: `CloseContentFolder`,
`GetContentFolderState`, `GetNodeFlag`, `GetUniqueCompositeObjectID`,
`MemPopContext`, `MemPushContext`, `OpenContentFolder`, `RotateVector`,
`StopStream`, `TerminateObjectsScripts` and `printscriptinfo`. None is taken
on the menu, HUD, store, calibration or Enter Cheat paths that run.
`GetNextArrayElement` is reached by a store helper only if called and stops
with `ERR_UNSUPPORTED`. `LoadCheatSFX` is compiled from the global zone's
`.sqb` in `zones/global/global.pak.ps2` because it is not in `qb.pak`; the
blob builder reads that one `.sqb` file too. The Enter Cheat paths also added
CFuncs ids 136..145 (`GetHeldPattern`, `GuitarGetAnalogueInfo`,
`ControllerMake`, `CasttoInteger`, `KeyOffAllSfx`, `obj_getid`,
`SetActiveCamera`, the save/load HACK stubs and `MenuMusicUniqueId`), local
array-parameter lookup in `GetArraySize`, `Script::Resolve` bare-name
comparisons, complex `{id child=n}` element ids and `kill_bound_threads` on
element destruction; see `docs/OPTIONS.md`. `MAX_RUN` is 500,000 and the tag
store holds 1,536 fields for the UnlockAllEverything code.

Still refused, all 13:

| Count (`cripts/guitar`) | Refusal | Why |
|---:|---|---|
| 7 (1) | a statement starting with `{` | A struct on a line of its own, mostly defaults not stored as `0x4A`. |
| 4 (1) | `0x16` expected, found `(` | A parenthesised expression where a member name or argument name stands. |
| 1 (0) | a `switch` label not understood | |
| 1 (0) | a statement starting with `[` | |

`--coverage` lists all 13.

Assigning to a field or an array item (`<a>.b = x`) is not supported either; no refusal above comes from it.

## Engine commands

| Command | Original | Here |
|---|---|---|
| `GetSongTimeMs` | `CFuncs::ScriptGetSongTimeMs` 0x260b28 | ported |
| `ExtendCrc` | `CFuncs::ScriptExtendCrc` 0x259320 | ported, for a name and a string |
| `GotParam` | `CFuncs::ScriptGotParam` 0x258a00 | ported |
| `wait` | `CFuncs::ScriptWait` 0x256a20 | ms, seconds, frames, game frames; no slow motion, other flags are errors |
| `WaitOneGameFrame` | `CFuncs::ScriptWaitOneGameFrame` 0x256c50 | ported |
| `ScreenElementExists` | `Front::ScriptScreenElementExists` 0x1478a8 | ported for a name as `id` |
| `CreateScreenElement` | `Front::ScriptCreateScreenElement` 0x146fe0 | state only; see below |
| `DestroyScreenElement` | `Front::ScriptDestroyScreenElement` 0x1470a8 | with `dont_recurse` and `preserve_parent` |
| `SetScreenElementProps` | `Front::ScriptSetScreenElementProps` 0x1473a8 | the properties below |
| `DoScreenElementMorph` | `Front::ScriptDoScreenElementMorph` 0x147450 | tweened; see below |
| `obj:SetProps`, `obj:DoMorph`, `obj:Die` | `CScreenElement::CallMemberFunction` 0x13b608 | ported; `DoMorph` waits for the morph |
| `change` | `CFuncs::ScriptChangeSymbolValue` 0x24beb8 | globals; `structurename` as before; `globalname = <name> newvalue = <value>` writes a compiled global by name (`build_qb.py` EXTRA_GLOBALS lists the cheat flags). The combined `structurename` + `globalname` form stays refused |
| `change` | `CFuncs::ScriptChangeSymbolValue` 0x24beb8 | globals; `structurename` field; `globalname`/`newvalue` runtime global; missing structs/globals report `ERR_NO_FIELD`/`ERR_NO_GLOBAL` |
| `GetArraySize` | `CFuncs::ScriptGetArraySize` 0x2572a0, `sGetLocalArrayParam` 0x256918 | whole array; `{name}` first checks a local array parameter, else the global array |
| `AddParams` | `CFuncs::ScriptAddParams` 0x257790 | ported |
| `StructureContains` | `CFuncs::ScriptStructureContains` 0x259848 | field or flag |
| `FormatText` | `CFuncs::ScriptFormatText` 0x2592f8, `sFormatText` 0x258ef8 | general: `%x` looks up the argument whose QbKey is the one-character name x (letters case-folded by the CRC), `\%`/`%%` are literal `%`; int (`usecommas` thousands, `integer_width`), float (`decimalplaces`, default 3), blob/runtime string, pair `(x,y)`, vector `(x,y,z)`; `textname` stores a run-time string (a slot in `Vm.rstr_buf`), `checksumname` hashes the formatted bytes (`addtostringlookup` ignored). Name/struct/array values are refused |
| `GetUpperCaseString` | `CFuncs::ScriptGetUpperCaseString` 0x259ac8 | uppercases the first string argument into `uppercasestring` as a run-time string |
| `StringToCharArray` | `CFuncs::ScriptStringToCharArray` 0x25a5a8 | `char_array` in the pool: one single-character run-time string per byte of `string` |
| `FormatText` | `CFuncs::ScriptFormatText` 0x2592f8 | `checksumname` with `%d` / `%i` of a non-negative int; `textname` with any `%<letter>` named argument (numbers, `%a`/`%b`/`%c` strings, a previous `RSTRING`, `%%`) into an `RSTRING` slot |
| `FormatText` | `CFuncs::ScriptFormatText` 0x2592f8 | `checksumname` and `textname` with single-character `%name` components (numbers and strings); `checksumname` outputs a NAME, `textname` an RSTRING in the VM format buffer |
| `GetRandomValue` | `CFuncs::ScriptGetRandomValue` 0x257ca8 | `name = param`, `integer` a..b inclusive, or float a..b with `resolution` (default 1000), from `Mth::Rnd` |
| `FormatText` | `CFuncs::ScriptFormatText` 0x2592f8 | `checksumname` with `%d` / `%i` of a non-negative int; `textname` with `%d` / `%i` of any number; runtime results are copied into `Vm.str_buf` (`alloc_rstring`) so they survive later formatting |
| `GetScreenElementDims` | `Front::ScriptGetScreenElementDims` 0x1475e0 | dims × the element's own scale, cut to ints |
| `obj:SetTags` | `Obj::CObject::SetTagsFromScript` 0x1cf0d0 | numbers, names, pairs, arrays, structs, strings, wstrings and globalrefs, up to 7 fields per element |
| `obj:gettags`, `obj:getsingletag` | `Obj::CObject::MembFunc_GetTags` 0x1cf778, `MembFunc_GetSingleTag` 0x1cf818 | ported |
| `GetScreenElementProps` | `Front::ScriptGetScreenElementProps` 0x1478f8 | `pos`, `rot_angle`, `alpha` and `scale` of the current element |
| `spawnscriptnow` | `CFuncs::ScriptSpawnScriptNow` 0x25acf8, `Script::SpawnScript` 0x28d2a8 | script name, `params` struct and `id`; other flags ignored |
| `KillSpawnedScript` | `CFuncs::ScriptKillSpawnedScript` 0x25b170 | by `name` and/or `id` |
| `SoundEventFast` | `CFuncs::ScriptSoundEventFast` 0x253d88 | records the event key in `Vm.last_sound`; no audio |
| `UpdateScoreFastInit`, `UpdateScoreFastPerFrame` | `GuitarFuncs::ScriptUpdateScoreFastInit` 0x2b04b0, `ScriptUpdateScoreFastPerFrame` 0x2b2a48 | ported for the career HUD; see `docs/HUDSCRIPT.md` |
| `UpdateNixie` | `GuitarFuncs::ScriptUpdateNixie` 0x2c9c18 | ported |
| `wait_for_correct_frame_cfunc` | `GuitarFuncs::Scriptwait_for_correct_frame_cfunc` 0x2cf5d0 | ported |
| `KillPulsateStarPowerBulbs` | `GuitarFuncs::ScriptKillPulsateStarPowerBulbs` 0x2c9c80 | ported |
| `GetGlobalTags`, `SetGlobalTags` | `GuitarFuncs::ScriptGetGlobalTags` 0x2bd620, `ScriptSetGlobalTags` 0x2bd430 | **ported** as a flat tag store (`Vm.global_tags`, up to 1280 fields): `{section}` copies fields or `param = name` one; array/struct/string/globalref values are kept and copied (needed by the store's item arrays and progression tags) |
| `GetGlobalTags`, `SetGlobalTags` | `GuitarFuncs::ScriptGetGlobalTags` 0x2bd620, `ScriptSetGlobalTags` 0x2bd430 | **ported** as a flat tag store (`Vm.global_tags`, up to 2048 fields): `{section}` copies fields or `param = name` one; array/struct/string/globalref values are kept and copied (needed by the store's item arrays and progression tags); scalar `SetGlobalTags` adds new tags up to the cap |
| `SetMenuAutoRepeatTimes` | `Game::ScriptSetMenuAutoRepeatTimes` 0x1c7838 | **ported** to `Vm.menu_repeat_first_ms`/`second_ms` (the two `CGame` fields); repeat input itself is not |
| `SetSoundBussParams`, `SoundBussUnlock`, `SoundBussLock`, `SetMenuMusicVolume`, `SetSoundParams` | `CFuncs::ScriptSetSoundBussParams` 0x2534f0, `ScriptSoundBussLock/UnLock` 0x2534e0/0x2534e8, `ScriptSetMenuMusicVolume` 0x2567b8, `ScriptSetSoundParams` 0x254ee8 | **state only**: bus `vol`/`vol_percent` in `Vm.buss_keys`/`buss_vol`, `menu_music_volume = vol/11`, last sound key/vol; no audio. The lock/unlock commands return 0 and change nothing, as the originals do |
| `c_UnPauseGame` | `CFuncs::ScriptUnPauseGame` 0x2a3340 | **state only** (`Vm.paused = false`); pausing is not |
| `IsPS2`, `IsPS3`, `IsXenon` | `CFuncs::ScriptIsPS2` 0x262d20, `ScriptIsPS3` 0x262d58, `ScriptIsXENON` 0x262d90 | true, false, false for the PS2 build (the originals read the platform word) |
| `SetSpawnInstanceLimits` | `CFuncs::ScriptSetSpawnInstanceLimits` 0x25aea8 | **partly**: counts live threads of the same script; only `ignore_spawn_request` does anything (stops the caller), other management names are `ERR_UNSUPPORTED` when the limit is passed |
| `RunScriptOnScreenElement` | `Front::ScriptRunScriptOnScreenElement` 0x147160 | **ported** for a script name, `id` and `params`; binds the thread to the element (`Thread.object_id`); `callback`/`callback_params` are refused |
| `LaunchEvent` | `Obj::ScriptLaunchEvent` 0x1dc168 | **partly**: records the event; runs matching script/`SetScreenElementProps` handlers on the target, for `focus` on a menu element focuses its first focusable child, and repositions a menu element on every event (`CBaseMenu::PassTargetedEvent` 0x1486f8, `CBaseMenu::reposition` 0x1490b8). When `target` does not resolve it falls back to the calling script's bound object (`Obj::LaunchEvent` 0x1dbd48). Pad events, broadcast and other CFunc handlers are not |
| `RegisterAtoms`, `DeRegisterAtoms` | `GuitarFuncs::ScriptRegisterAtoms` 0x2bd098, `ScriptDeRegisterAtoms` 0x2bcef8 | **state only**: atom group names kept (`Vm.atoms`, 8 at most), progression/atoms not simulated |
| `gettags` | `Obj::CObject::MembFunc_GetTags` 0x1cf778 via `Script::CScript::run_member_function` 0x28ae10 | **ported for the bare command**: reads the script's bound object (a handler thread is bound to the target element by `pass_event` 0x1d9cb0) and copies its `id` and tags into the script's parameters; `obj:gettags` is the same copy. The `structure` parameter is not ported |
| `GetScreenElementPosition` | `Front::ScriptGetScreenElementPosition` 0x1476b8 | **ported**: `absolute` (summed upper-left, `GetAbsX/Y` 0x139580/0x139588), `local` (local anchor), otherwise local upper-left; result in `screenelementpos` |
| `SetScreenElementLock` | `Front::ScriptSetScreenElementLock` 0x1474c8 | **state only**: sets `Elem.child_lock` (`off` clears it); no child layout depends on it in this port |
| `GetLanguage` | `CFuncs::ScriptGetLanguage` 0x24a648 | returns `language_english` |
| `SetStereoSound` | `CFuncs::ScriptSetStereoSound` 0x254be0 -> `BCSND::SetStereoSound` | **state only**: `Vm.stereo_sound` |
| `SetScreen` | `CFuncs::ScriptSetScreen` 0x250830 | **state only**: aspect, angle, letterbox, hardware_letterbox, widescreen on `Vm`; no video mode applied |
| `SetProgressive` | `CFuncs::ScriptSetProgressive` 0x24ec30 -> `Config::SetProgressive` | **state only**: `Vm.progressive` |
| `IsGuitarController` | `GuitarFuncs::ScriptIsGuitarController` 0x2af530 -> `guitar_controller` 0x2af508 | controller >= 2 true; controller 0/1 true only when the host sets input bit 27 (`INPUT_GUITAR`, a pad whose id/name says Guitar) |
| `IsPAL` | `CFuncs::ScriptIsPal` 0x2617c8 | true for `SLES_549.62` (the PAL disc) |
| `English` | `CFuncs::ScriptEnglish` 0x24a6f8 | true: the build's language is `language_english` |
| `GetPlatform` | `CFuncs::ScriptGetPlatform` 0x262dc0 | adds `platform = ps2` (the PS2 switch case 0x262dfc) |
| `GetUpperCaseString` | `CFuncs::ScriptGetUpperCaseString` 0x259ac8 | **ported** for a `STRING`/`RSTRING` argument: upper-cases ASCII into `Vm.format_buf` as the local `uppercasestring` (`RSTRING`, 64 bytes max). Used by the VIDEOS scroll handlers |
| `GetPlatform` | `CFuncs::ScriptGetPlatform` 0x262dc0 | `platform = ps2` (the PS2 checksum) |
| `LoadSound` | `CFuncs::ScriptLoadSound` 0x254388 | **no-op that succeeds**: there is no SFX bank; `LoadCheatSFX` calls it for 17 sounds |
| `PushGlobalTags`, `PopGlobalTags` | `GuitarFuncs::ScriptPushGlobalTags`/`PopGlobalTags` | **ported**: saves sections in `Vm.pushed_tags` (1024 entries), clears on push and restores on pop; used by `progression_push_current`/`pop_current` during song purchases |
| `PushGlobalTags`, `PopGlobalTags` | `GuitarFuncs::ScriptPushGlobalTags`/`PopGlobalTags` | **ported**: saves sections in `Vm.pushed_tags` (2048 entries), clears on push and restores on pop; used by `progression_push_current`/`pop_current` during song purchases |
| `AddArrayElement`, `RemoveArrayElement`, `SetArrayElement`, `ArrayContains`, `GetRandomArrayElement`, `mod`, `GetUpperCaseString`, `GetPlatform`, `GetRandomValue`, `English`..`Italian`, `GlobalExists`, `ScriptExists`, `CheckSumEquals`, `GetStartTime`, `StringRemove`, `AppendSuffixToChecksum`, `GetScreenElementChildren` | `CFuncs::Script*` / `Front::Script*` | **ported** for the forms the store scripts call; `GetNextArrayElement` stays `ERR_UNSUPPORTED` |
| `store_prune_guitar_finishes` | `GuitarFuncs::Scriptstore_prune_guitar_finishes` 0x2d4ce0 | **ported**: filters finishes to instrument families the player owns |
| `GetTrueStartTime` | `CFuncs::ScriptGetTrueStartTime` 0x2609e0 | `starttime` = `Vm.game_ms` (for `Tmr::GetTime`) |
| `StringRemoveTrailingWhitespace` | `CFuncs::ScriptStringRemoveTrailingWhitespace` 0x25bb78 | strips trailing 0x20 spaces of `string` into `new_string`; false if not a string |
| `CasttoInteger` | `CFuncs::ScriptCastToInteger` 0x256c78 | truncates the named float local to int in place |
| `GetLocalSystemTime` | `CFuncs::ScriptGetLocalSystemTime` 0x260bd0 | `localsystemtime` struct; no host clock, so the disc's no-clock Mth::Rnd fallback (year 2050, month 0..11, day 1..28), dayofweek 0: documented deviation |
| `NetSessionFunc` | network session dispatch | state only: records `func` in `Vm.last_net_func`, returns true; no network |
| `printscriptinfo` | `CFuncs::ScriptPrintScriptInfo` 0x259800 | returns true (no console output) |
| Store scene/pak/audio commands | `CFuncs::Script*`, `Nx::PakMan::*`, `GuitarFuncs::*` | **state-only/no-op**: viewport/camera/composite/light/waypoint/pak-manager/scene/achievement and sound/stream calls reached by `menu_store.qb.q` are documented in `docs/OPTIONS.md`; none draws or plays anything |

| `GetHeldPattern` | `GuitarFuncs::ScriptGetHeldPattern` 0x2af668, 0x2af580 | maps input bits 0..4 (green..orange) to 0x10000, 0x1000, 0x100, 0x10, 0x1 in `hold_pattern` (signed 16-bit in the original); no broken strings |
| `GuitarGetAnalogueInfo` | `GuitarFuncs::ScriptGuitarGetAnalogueInfo` 0x2af9b8 | controller 0/1: `rightx = -0.76 + max(whammy_input/1000, DOWN bit10)` clamped 0..1; `righty = 1 - 2*max(tilt_input/1000, UP bit9/STAR bit7)`; `verticaldist = 128 + 127*tilt`; other axes 0 |
| `ControllerMake` | `CFuncs::ScriptControllerMake` 0x263898 | button name (`up`, `down`, `x`, `left`, `right`, `accept`, `start`, `back`) from `Vm.input_bits` into the thread flag |
| `CasttoInteger` | `CFuncs::ScriptCastToInteger` 0x256c78 | converts the named float parameter in place toward zero (int unchanged) |
| `obj_getid` | `Obj::CObject` member | bound element id as `<objid>` |
| `KeyOffAllSfx`, `SetActiveCamera`, HACK save/load stubs, `MenuMusicUniqueId` | `CFuncs::*` | state-only/no-op; `MenuMusicUniqueId` is the alias for `Menu_Music_On`'s truncated 0x00cd6205 call and returns a harmless `menu_music_id` name |
Every other command or method stops the VM with `ERR_UNSUPPORTED` and its QbKey. There are no silent stubs.
`=`/`!=` compare `STRING` and `RSTRING` by content (not by offset), as the VIDEOS scroll handlers need
when they pass the upper-cased runtime string to `bv_should_gray_out_selection`; `Switch`'s string compare is still
offset-based. `gh3.qb.global_array_member` (for hosts and tests) reads a field of one item of a global array of
structs, which the videos driver uses to get `$bv_text_array[row].id`.
`docs/HUDSCRIPT.md` has the properties, drawing rules and what `setup_hud` reaches; `docs/MENUSCRIPT.md` has
the menu's commands, properties and preview.

## Screen elements

### Read from the executable

- **A morph** (`CScreenElement::SetMorph` 0x13b2c8) starts from where the element is now. What is not named keeps the
  target it had. `motion` stays from the morph before. A morph of no time moves the element at once.
- **The curve** (`CStandardMorphTimer::calculate_percent_from_elapsed_time` 0x1e2920), with `p` = elapsed / duration
  in whole ms: linear `p`, smooth `3p² − 2p³`, ease in `p²`, ease out `2p − p²`.
- **What moves** (`calculate_local_props` 0x13ba48): position, scale, rotation (kept in radians), alpha and each
  colour channel (cut to a whole number), each `start + (target − start) × share`. An element whose time is up is
  finished at the update after.
- **The setters** (`SetPos` 0x1395d8, `SetScale` 0x139ae8, `SetRotate` 0x139c18, `SetAlpha`, `SetRGBA`): a changed
  target takes the present value as its start. `SetScreenElementProps` moves at once.
- **Colours** are halved as they are read (128 is full); elements start white, alpha 1, scale 1.
- **Creating** (`CScreenElementManager::CreateElement` 0x144c30) sets the properties, then morphs with the same
  arguments. A `pos` given as a struct (`{ pair relative }`, proportional/absolute) is not read by
  `CScreenElementProps::SetFromCComponent` (0x13a8c0); only `SetMorph`'s `resolve_pos` (0x13c6e0) resolves it, so
  creation positions are relative to 0 and not applied twice. Relative morphs add the element's target position.
  A plain `pos` after a relative one in the same argument list nudges the relative pair: the song-ended title's
  `pos = { <song_ended_off> relative }` then `pos = (0, -10)` lands at (643, 202). A child added to a
  vmenu/hmenu re-runs `layout_menu` on its parent, as the original does when children are added (the battle-helper
  `bullet_spacer` and the fail/song-ended completion hmenu never receive a menu event).
- **Menus and events**: `event_handlers = [ { event handler params = {..} } ]` is kept on the element.
  `replace_handlers` replaces handlers **per event name** (`Obj::CObject::SetEventHandlers` 0x1ceeb8 ->
  `CScript::SetEventHandlers` 0x28dd00 -> `CEventHandlerTable::add_from_script` 0x1d9250): handlers of other
  events stay, which the audio settings rows depend on. Without it new handlers are appended.
  `internal_just`, `exclusive_device`, `blend`, `spacing_between`, `padding_scale`,
  `regular_space_amount`, focus flags and the `CBaseMenu` layout fields are read.
  `LaunchEvent` runs handlers on the menu, then a vmenu/hmenu keeps the selected child and a focused flag
  (`CBaseMenu::PassTargetedEvent` 0x1486f8): `focus` focuses the selected (or first focusable) child once, `unfocus`
  forwards to it, and a focus on a menu with no focusable child does not mark it focused. A focus on a child
  records it as its parent menu's selected child. `gh3.qb.layout_menu` ports `CBaseMenu::reposition` 0x1490b8 for
  the vertical/horizontal rows (`spacing_between`, `padding_scale`, `internal_just`, child dims × scale; container
  rows on DATA are left/top). Handler entries are ordered components (`event`, `handler`, `params`), as
  `CEventHandlerTable::add_from_script` 0x1d9250 reads them. A bare name passed to a script (`new_menu ...
  text_left`) becomes a flag parameter (`key` = name, value 1) so `GotParam {text_left}` finds it.
  `call_script` runs a named script bound to an element as an event handler would.
- **Text blocks** (`CTextBlockElement`, 0x13ec98–0x140478): `allow_expansion`
  is a flag; `dims` width is the wrap width and the height is the wrapped
  line count × line height; `GetScreenElementDims` reads the block's own
  dims × scale (`Front::ScriptGetScreenElementDims` 0x1475e0). `internal_scale`
  scales the wrapped text: wrap width `dims_x / internal_scale` in font units, whatever the element's scale
  (`read_in_text_line` 0x13ffe8), line height
  and drawn glyphs scale by it (boss-help bullets use 0.8); `line_spacing`
  scales line height; `shadow` / `shadow_offs` / `shadow_rgba` now apply to
  text blocks too (the loading tip). The cheats warning is one line of `text_a4` at width
  1400 (height 40); `menu_script` draws the wrap width/just like a text block.
  Per-line rotation and window children are not ported.
- **Fonts**: `CTextElement::SetFont` 0x13d730 maps `buttonsxenon` and 0x0a77f6ae to `buttonsps2`; a font that is
  not loaded falls back to the script symbol `missing_font` (defined as `text_a4` in `guitar.qb.q:206`) and then
  to the literal `text_a4` checksum; `normalize_font` in `screen.blood` does the same. The `\bN` meta characters
  pick glyphs from the font's button table. `screen.blood` measures and `menu_script.blood` draws
  `fontgrid_title_gh3`, `text_a4`, `buttonsps2`, `num_a7` and `num_a9`.
- **`.` on pairs**: `pair.(x,y)` is the dot product (`CExpressionEvaluator::execute_operation` 0x28ec70), used by
  the menus for `pair.(1,0)` and `pair.(0,1)`.

### Assumed, not checked

- An update runs the scripts, then moves the elements (`UpdateProperties`). The order in the original's frame was not
  traced; the other order would shift morphs by one update.
- The game clock is the sum of the `dt` passed to `update`, in whole ms. `usesystemtimer` and pausing are not ported.
- Ids generated for elements created without one are ours, not the original's.
- Operators of mixed ints/floats/pairs and struct/array values follow the obvious rules; the original's type errors
  on odd combinations were only read where a menu or HUD script hits them.

### Not ported

- `just`, `dims`, `z_priority` and placement work in drawing (`port/src/hud_script.blood`,
  `port/src/menu_script.blood`), for sprites, single-line text and wrapped text blocks; see
  `docs/HUDSCRIPT.md`, `docs/MENUSCRIPT.md` and `docs/OPTIONS.md` for the limits.
- `{id child}` ids, `ResolveComplexID`; positions given as `{proportional}` or `{absolute}` structs; `skew`;
  `child_anchor`; `focusable_child`; horizontal menus' scrolling and layout; blur; most `CBaseMenu` fields;
  event handler groups, `exception`/`cfunc` flags, broadcast and waiting for events; `event_handlers` appended
  to an element that already has them (without `replace_handlers`) is an error. Missing parameters read as
  NONE (the options script passes `<red>` before defining it); missing struct fields still stop the script.
  `layout_menu`'s `regular_space_amount` fixed-interval mode is not implemented (no script on these paths sets
  it); menus are auto-sized from their children on every call.
- `change` with `globalname`/`newvalue` is understood and writes the named global (missing global gives
  `ERR_NO_GLOBAL`); `change structurename` writes one field of a global struct.
- `GetGlobalTags`/`SetGlobalTags` copy whole sections and keep array/struct/string/globalref values;
  `GetGlobalTags`'s `params` names one field, an array of fields or a struct of fields; their
  `debug`/noassert flags are ignored.
- An element's text is a blob string or runtime text in `Screen.text_store` (64 bytes per element slot, 32768
  bytes; longer strings as `TEXT_REF`), not an arbitrary engine string.
- Window elements clip their descendants while drawing, matching the store's scrolled text window; a
  `KIND_WINDOW` defaults to a 640×448 box (constructor 0x1482c8) with `just [-1 -1]`.

## Behaviour of the language read from the executable

- **Waits** (`Script::CWait`, 0x2897b0 and 0x289820): a counter of `n` lets the script go on at update `n + 1`, so
  `WaitOneGameFrame` resumes at the second update after it. A timed wait never ends at the first update; it ends at
  one that finds less than a frame left. This assumes `Script::UpdateSpawnedScripts` runs once per frame.
- **Precedence** (table at 0x32e2a0, read by `Script::sSameOrLowerPrecedence`): `.` `[` over `* /` over `+ -` over
  shifts over `< <= > >=` over `= !=` over `and`, `xor`, `or`.
- **`return`** (`execute_return` 0x28c018): its arguments become parameters of the caller; a script is true to an
  `if` only if it returned `true`.
- **`switch`** (`execute_switch` 0x28ba70): cases are tried in order, `default` matches where it stands, a case with no
  lines shares the next one's. Whether an int case matches a float was not established: here it does not.
- **`repeat n`** (`execute_repeat` 0x28be78): `n` is read at the end of the first turn. A count below 1 is an error
  here.
- **Negative literals after a value** (`Script::Evaluate` 0x286c30 and 0x286c94): a negative int or float token
  directly after a value is an implied subtraction of the positive number, as in `( <old_height> -24 )`. A negative
  literal where a value is expected stays negative. The other two-value forms are not accepted.
- **Missing parameters**: `Script::Evaluate` reads a missing parameter through
  `CStruct::FindNamedComponentRecurse` (0x27b008), which returns null; the original then dereferences it. Here
  an unset parameter evaluates to NONE. The disc's `menu_options.qb.q` relies on this for `<red>` and for the
  optional `id` of `displaySprite`/`displayText`.
- **Handler object**: event handler scripts run with their bound object set to the event target
  (`Obj::CEventHandlerTable::pass_event` 0x1d9cb0 -> `SetObject` 0x289ee0), so bare `gettags` in
  `options_menu_hilight` and `retail_menu_focus` reads that element. Nested script calls inherit the bound
  object.
- **`.` on a struct or pair** (`execute_operation` 0x28ec70): `.` with a name is a field; `.` with a pair is the dot
  product, giving a float. Vector dot is not represented yet.
- **Struct field lookup** (`CStruct::FindNamedComponentRecurse` 0x27b008):
  a direct field first, then anonymous struct and global-reference fields,
  so `$gh3_songlist_props.<song>.name` finds the song in
  `permanent_songlist_props`.
- **Strings** (`RSTRING`): a formatted or joined run-time string is a fixed
  slot (208 bytes) and length in `Vm.rstr_buf` (160 slots); identical strings
  share a slot. `+` joins two strings, `=`/`!=` compare string bytes.
  Element text lives in `Screen.text_store` at 64 bytes per element; a runtime
  string longer than 64 bytes is stored as a `TEXT_REF` offset into the blob.
- **Random** (`ExecuteRandomsOrJumps` 0x285d60): `Random` and `Random2` go by weight, on two generators;
  `RandomNoRepeat` picks evenly, not the last one; `RandomPermute` deals a shuffled order, starting at its second
  place. The generator is `Mth::Rnd` 0x10c050 with the start-up seed `0x06683303`; the game draws from it for much
  else, so the sequence here will not match a PS2's. `RandomRange` (0x283c28) gives an int if both ends are whole.
- The arithmetic of mixed ints, floats and pairs is the obvious one; `CExpressionEvaluator::execute_operation`
  (0x28ec70) was **not** read. Pair times pair and arithmetic on vectors are refused. `.` between two pairs or vectors
  (a dot product) compiles but is an error when run.

Stricter than the original may be: a parameter or struct field that does not exist is an error.

## Limits

16 threads, 12 calls deep, 128 parameters (the menu script alone has about 100 locals; parameters are its
locals), 64 arguments being put together, 128 elements, 1,024 globals, a pool half of 2,048 fields, 512 named
textures, 1,536 global tag fields, 1,536 saved push-tag sections, 8 sound busses, 8 atom groups, 6 stored random
blocks of up to 16 alternatives, 160 run-time strings of 208 bytes per VM and 64-byte runtime text slots per
element (longer strings as `TEXT_REF`). A single thread may run 500,000 instructions without waiting (for the
UnlockAllEverything tag loops). Going over a limit is `ERR_FULL` (or `ERR_RUNAWAY`); a script may not wait in the
middle of putting arguments together.
16 threads, 12 calls deep, 128 parameters (the menu script alone has about 100 locals; parameters are its locals),
64 arguments being put together, 256 elements, 1,024 globals, a pool half of 2,048 fields, 512 named textures, 512
global tag fields, 512 saved push-tag sections, 8 sound busses, 8 atom groups, 6 stored random blocks of up to 16
alternatives, 4,096 runtime-string bytes. Going over any is `ERR_FULL`. A script may not wait in the middle of
putting arguments together. `Screen.block_text` (256 bytes) holds a text block whose `text` is an array of
strings (joined with newlines; `TEXT_BLOCK = 12`); the per-element text slots stay 64 bytes. `push_global_tags`
records nothing for a section with no tags. `SetGlobalTags` accepts `RSTRING` values and `copy_tag_store`
re-interns them when tags cross VMs.

## Measurements

Apple M4 Pro, macOS 27.3.1, Blood 0.0.28, plain `blood build` for macos-arm64. `tools/bench_qb.sh` builds
`tools/qb_bench.blood` with copies of `qb.blood` and `screen.blood` and prints these. Ranges are over four runs, on a
machine that was not otherwise idle. WebAssembly was **not** built or timed for this version.

| What | At the decision | Menu scripts (timed on the earlier 71-script blob) |
|---|---:|---:|
| Whole slide-in (76 updates) | 44 to 46 µs, 5,540 instructions | 51 µs, 6,047 instructions |
| Average update | 0.58 to 0.60 µs | 0.67 µs |
| Longest update of a slide-in, median of 2,000 | 2.5 to 2.6 µs | 3.0 µs |
| Longest single update seen in any run | 998 µs once | 50 µs |
| `morph_2d_hud_elements` + `morph_gamertags` | 1.08 to 1.12 µs | 1.3 µs (156 instructions) |
| Update with 4 threads that only wait | 0.14 µs | 0.012 µs |
| Update of 128 elements, 126 morphing | | 0.32 µs |
| `init` | 0.12 to 0.15 µs | 12.1 µs |

The options menu scripts were added after these timings; the in-game menu and options tick costs were measured
afterwards and are in `docs/MENUFLOW.md` (both VMs together about 0.01 ms a frame with `BLIND`; the
drawing/software renderer dominates). The interpreter table above was not re-run after the options scripts were
added.

Commands, one run with the menu scripts in `qb.bin`: `GetSongTimeMs` 7.5 ns, `ExtendCrc` 15 ns,
`ScreenElementExists` 4.8 ns, `DoScreenElementMorph` 29 ns, `WaitOneGameFrame` 2 ns, `wait` 8 ns.

| Memory | Bytes |
|---|---:|
| `Vm`: 16 threads of 12,960, 160 elements, 4,096-byte runtime text store, 512 textures, 512 globals, 256 tag fields, the pool | 384,832 at the decision; grew with the menu/sub-screen fields (not re-measured; `gh_size()` is 5,439,616 with three VMs) |
| `qb.bin`: 135 scripts, 18,911 instructions, 1,381 constants, 13,178 struct fields and array items, 348 globals | 426,873 |
| `Vm`: 16 threads of 12,960, 160 elements, 16,384-byte runtime text store, 10,240-byte runtime string table, 512 textures, 512 globals, 256 tag fields, the pool | 384,832 at the decision; grew with the menu/sub-screen fields and the string table (not re-measured; `gh_size()` is 5,508,928 with three VMs) |
| `qb.bin`: 141 scripts, 19,324 instructions, 1,416 constants, 13,094 struct fields and array items, 351 globals | 428,444 |
| `Vm`: 16 threads, 160 elements, 16,384-byte runtime text store (64-byte slots), 128-byte format buffer, 512 textures, 512 globals, 256 tag fields, the pool | 384,832 at the decision; grew with the menu/sub-screen fields and text slots (`gh_size()` is 5,479,744 with three VMs) |
| `qb.bin`: 141 scripts, 19,414 instructions, 1,452 constants, 13,272 struct fields and array items, 369 globals | 432,887 |
| `Vm`: 16 threads of 12,960, 160 elements, 8,192-byte runtime text store (32 bytes per slot), 512 textures, 1,024 globals, 512 tag fields, 512 pushed-tag sections, the pool | 384,832 at the decision; grew with the menu/sub-screen/store fields (not re-measured; `gh_size()` is 6,154,680 with three VMs) |
| `qb.bin`: 287 scripts, 31,279 instructions, 2,089 constants, 43,619 struct fields and array items, 591 globals | 1,105,869 |
| `Vm`: 12 threads of 10 frames (96 params each), 512 elements, 32,768-byte element text store (64-byte slots; longer strings as `TEXT_REF`), 33,280-byte runtime string table (160 × 208), 1,536 tag fields + 1,536 pushed tags, 1,280 globals, 512 textures, pool | current `gh_size()` is 6,173,720 bytes (5.89 MiB) with three VMs in `MenuState`, two `Play`/`Highway` pairs and co-op state |
| `qb.bin`: 386 scripts, 42,982 instructions, 2,881 constants, 45,032 struct fields and array items, 677 globals | 1,236,462 |
| `Vm`: 12 threads of 10 frames (96 params each), 512 elements, 32,768-byte element text store, 160 × 208 runtime string table, 1,536 tag fields + 1,536 pushed tags, 1,280 globals, 512 textures, the pool | `gh_size()` is 6,173,720 bytes (5.89 MiB) with three VMs in `MenuState`, two `Play`/`Highway` pairs and co-op state |
| `qb.bin`: 756 scripts, 91,481 instructions, 5,892 constants, 57,909 struct fields and array items, 1,179 globals | 1,895,219 |
| `Vm`: 12 threads of 12 frames (96 params each), 512 elements (with 256-entry shared element tag pool), 32,768-byte element text store, 160 × 136 runtime string table (strings can span slots to 512 bytes), 1,536 tag fields + 1,536 pushed tags, 1,600 globals, 512 textures | 607,688; `MenuState` 1,823,696; `Elem` 284; `Screen` 183,568; `Game` 6,094,040 (5.81 MiB) with the main, options and career VMs |
| `qb.bin`: 860 scripts, 112,720 instructions, 6,555 constants, 61,132 struct fields and array items, 1,326 globals | 2,133,309 |
| Heap allocations in 20,000 slide-ins | 0 |

`Vm` grew for 512 globals and 128 parameters per frame (the menu script has more than 64 locals, the original's
limit is not known), the menu state, the runtime string table and the 64-byte text slots; `init` grew with the
globals. `Vm` is large for a local on a small
stack; a host should keep it inside its own state. `tools/bench_qb.sh` copies `qb.blood`, `screen.blood`,
`hud_gameplay.blood` and `art_meta.blood` and passes the menu+HUD `qb.bin` (now 141 scripts). The browser is not timed.
`hud_gameplay.blood` and `art_meta.blood` and passes the menu+HUD `qb.bin` (not re-timed after the calibration/cheat additions; the browser is not timed).

## Career and reward scripts

`docs/CAREER.md` describes the career flow; the interpreter side is:

- `tools/build_qb.py` adds the career/reward/flow scripts to `qb.bin` (see
  its build output for the current script/instruction/constant/field/global
  counts), the 42 `<song>_markers` arrays from the song paks, and the CFUNCS
  below. It maps every compiled call to the script `PlayMovieAndWait` onto the
  CFUNC of that name (index 25), which now drives the real slot-0 movie player
  (`docs/MOVIES.md`). The career roots now also include the band-name/choose
  band/no-band screens, the pause menu and its option/warning handlers,
  fail-song row handlers, practice warn/setup and calibration warning scripts.
- CFUNCS 151..177 (`port/src/career_cmds.blood`, `docs/CAREER.md`): `PlayMovie`,
  `IsMoviePlaying` (queries the movie player), `PauseMovie`/`KillMovie`/
  `ResumeMovie` (drive the player), `StringLength`, `PermuteArray`,
  `StopSoundsByBuss`, `GameIsPaused`, `c_PauseGame`, `GetDisplaySettings`,
  `GetButtonsPressed`, `RequireParams`, `notcd` (false: retail disc),
  `updateatoms` (true), `GetGameProfileSetting` (0/false),
  `GetLowerCaseString`, `MangleChecksums`, `MathPow`, `Atan2` (`ERR_UNSUPPORTED`,
  not reached), `StopStream`/`SetPakManCurrentBlock` (true),
  `GetProgressionGlobals` (false), `ResolveScreenElementID` (including nested
  `{ parent child = { index child = local_id } }` descriptors), `domorph` on
  the thread's bound element, `PlayMovieAndWait` (starts the movie and waits
  until it ends), `MathMin`. CFUNCS 188..221 add guitar brand/finish/index
  selection, progression difficulty/loading shells, `getsingletag`, 3D
  camera/light no-ops and deferred `OnExitRun`: the callback attaches to the
  calling script frame (`Frame.on_exit`/`Thread.on_exit_params`) and runs from
  `leave` when that script returns, never immediately. `DisplayLoadingScreen`
  and `hideloadingscreen` (id 23/24 in `career_cmds.blood`) increment
  `Vm.loading_display` / `Vm.loading_hide`; `port/src/loading.blood` uses them
  to show the disc's original loading screen scripts in `sub_vm` during WAIT
  and fade them over PLAY (`docs/MENUFLOW.md`).
- `:getprops` returns the element's current `pos`, `rot_angle`, `alpha`,
  `scale`, `width`, `height`; material creation properties (`material`,
  `materialprops`, `use_animated_uvs`, `num_uv_frames`, `frame_length`) are
  accepted and ignored; `text` given a NAME resolves a global/runtime string;
  `font_spacing` accepts a non-negative number rounded; `z` aliases
  `z_priority`; `func` and `preserve_flip` are ignored.
- `FormatText` resolves NAME components that name globals and accepts empty
  strings for `uppercase`/`GetUpperCaseString`; `$<non-name>` yields its value
  (`cs_check_if_new_page` passes a numeric icon index); `index()` supports
  pair/vector indexing; runtime strings can span consecutive 136-byte slots
  up to 512 bytes.
- `MAX_GLOBALS` grew to 1,600, `MAX_DEPTH` to 12, `MAX_THREADS` to 12,
  `MAX_TAG_FIELDS`/`MAX_PUSHED_TAGS` to **2,048**, and `MAX_TEXTURES` to 521
  (the pause/audio texture table grew to 521 entries). Element tags moved to a
  shared 256-entry `Screen.tag_pool` (`Elem.tag_head`), keeping three `Vm`s
  in `MenuState` on the test stack (one `Vm` is 642,568 bytes, `MenuState`
  1,928,528 bytes).
- `save.blood`'s tag-count limit is 2,048 to match the tag store.
- The PS2 memory-card dialogs add roots `create_ps2_saveload_screen`,
  `destroy_ps2_saveload_screen`, `create_ps2_trc_menu`, `destroy_ps2_trc_menu`,
  `menu_ps2_trc_highlight_yes`, `menu_ps2_trc_highlight_no` and `get_string_ps2`
  (`ps2_trcs_menu.qb.q`/`localize_ps2_strings.qb.q`), and extra globals
  `string_ps2_{CHECKING,SAVING,SAVE_SUCCESSFUL,LOADING,LOAD_SUCCESSFUL,MEMORY_CARD_ERROR,RETRY,CONTINUE,CANCEL}`.
  `save_dialog.blood` runs them in `Game.save_ui.vm` and strips the `^` highlight markers
  in `menu_script.blood`/`screen.blood` text measurement and drawing (they have zero width).
  Sprite flags follow the scripts' axis naming: `flip_v` mirrors left-right (about the vertical
  axis) and `flip_h` mirrors top-bottom (about the horizontal axis), which is what the
  `Dialog_Title_BG` left halves and `Dialog_Highlight` `hi_left` expect. As in
  `CScreenElement::SetProperties` (0x13a564), a later property change that repeats neither
  flip clears both unless it says `preserve_flip`; the setlist relies on this for its paper head. The title's second
  transparent-fill text pass draws its shadow only.
- `MAX_TEXTURES` is 527 (the 527-entry table; the unused `Encore_Arm_01` alias was replaced by
  `brick_textbox_bg`).
- Compiler (`build_qb.py`): `NAME [array]` without `=` passes the array as the
  named value (`shadow_rgba [0 0 0 255]`), and a negative literal inside an
  array literal is a separate item; leading defaults struct support;
  `SetArrayElement` checks a local array parameter before a global array;
  `structure = <name>` in `StructureContains` resolves a local parameter
  before a global.

## Next steps

1. The star-power-ready scripts for the ported HUD: `show_star_power_ready`,
   `rock_meter_star_power_on`'s CFunc state machine, `rock_back_and_forth_star_meter`,
   `rock_meter_star_power_off`, `pulsate_*` and `setup_sprites`' labels.
2. The flow manager (`ui_flow_manager_respond_to_action`, `menu_flow_go_back`) so
   options sub-screens, calibration returns, store category transitions, save/load,
   credits and movie playback run the disc's transition states instead of the port's
   direct spawns; the memcard save/load screens; the remaining 11 unported commands
   and `GetNextArrayElement`.
3. Fonts the scripts name but the disc lacks (`text_a5`, `text_a6`, `text_a10`,
   `text_a11`, `text_A11_Large`, `text_a3`) keep falling back to `text_a4`;
   `Song_Summary_Circle_2p` is still missing from `art.bin`. Pack that image and
   revisit the PS2 font metrics when available.
4. Call the remaining script modules from the game, time the new calibration/cheat
   paths in the browser, and replace any remaining `hud.blood`/old menu drawing with
   the scripted elements.
5. Intern names when compiling if lookups show up in a profile.
6. Find out whether the game loads `qb.pak` or `qb_b.pak`, and check the wait cadence
   against PS2 footage.
