# The options menu script, run and drawn

The disc's `create_options_menu` (`cripts/guitar/menu/menu_options.qb.q`, the
options screen's `create` in `options_menu_flow.qb.q`) runs through `gh3.qb`
and builds the options menu's screen elements. `gh3.optionsscript`
(`port/src/options_script.blood`) sets it up. `tools/options_preview.sh
textured` runs it against `port/assets/art.bin` and writes a frame.

The game now calls it: choosing OPTIONS first focuses OPTIONS in the script
main menu, then `gh3.qb.menu_enter_options` builds `create_options_menu` in a
separate `MenuState.options_vm` (its own VM inside `Game`). The main menu's
VM, focus and highlight are untouched. While the options screen is open,
`gh_tick` runs `gh3.qb.update` on `options_vm` (so `anim_float` moves the
monster) and draws it with `gh3.menuscript.draw`. Up/Down launch `pad_up` /
`pad_down` on the focused row, running the script's own `options_change_index`
and focus handlers. Enter builds the chosen category in a third VM,
`MenuState.sub_vm`: AUDIO, VIDEO, CONTROLLER, MANAGE BAND, SAVE / LOAD,
VIDEOS, THE STORE, TOP ROCKERS and CHEATS all run their disc create scripts
(see [Category sub-screens](#category-sub-screens)). Back returns to the main
menu with its focus and highlight intact. Choosing OPTIONS again rebuilds the
options VM, starting again at AUDIO. `docs/MENUFLOW.md` has the game flow and
captures.

## What runs

`port/assets/qb.bin` holds 386 scripts (264,694 bytes of QB -> 42,982
instructions, 2,881 constants, 45,032 struct fields and array items, 677
globals; 1,236,462 bytes). `tools/build_qb.py`'s `ROOTS` lists the explicit
entry points and the compiler follows script calls transitively. They cover
the main menu, options and all category screens (audio, video, controller,
data, videos, manage/choose band, store, top rockers, cheats), the
calibration screens, and the Enter Cheat flow including `unlock_cheat` and
`GlobalTags_UnlockAll` (the latter pulled in from `guitar_globaltags.qb.q`).
`create_cheats_menu` calls `LoadCheatSFX`, which lives in the global zone's
`.sqb` (`zones/global/global.pak.ps2`), so `build_qb.py` reads that one `.sqb`
file as well.

The calibration roots are `create_calibrate_lag_menu`,
`destroy_calibrate_lag_menu`, `calibrate_lag_fill_options`,
`calibrate_lag_update_text`, `menu_calibrate_focus`, `menu_calibrate_unfocus`,
`menu_calibrate_lag_create_circles`, `menu_calibrate_go_back`,
`menu_calibrate_lag_destroy_circles`, `do_calibration_update`,
`cl_fade_circle`, `cl_do_ping`, `menu_calibrate_lag_do_guitar_check_choose`,
`menu_calibrate_lag_do_guitar_check_up_down`,
`menu_calibrate_lag_say_lines_are_even`, `kill_off_and_finish_calibration`,
`get_closest_circle_above_line`, `menu_calibrate_lag_finish_up_calibration`,
`menu_calibrate_lag_reset_lag`, `menu_calibrate_lag_manual_choose`,
`menu_calibrate_lag_manual_back`, `menu_calibrate_lag_manual_up`,
`menu_calibrate_lag_manual_down`, `menu_calibrate_lag_adjust`,
`create_whammy_bar_calibration_menu`, `destroy_whammy_bar_calibration_menu`,
`menu_whammy_bar_calibration_enter_sample`,
`menu_whammy_bar_update_resting_message`,
`menu_whammy_bar_do_poster_morph`,
`create_star_power_trigger_calibration_menu`,
`destroy_star_power_trigger_calibration_menu`,
`menu_star_power_trigger_pow_check`, `menu_star_power_trigger_enter_position`.
The Enter Cheat roots add `cheats_zoomin_guitar`, `cheats_zoomout_guitar`,
`create_cheat_guitar_strum`, `stop_guitar_strum`, `cheats_watch_buttons`,
`cheats_create_pressed_notes`, `cheats_destroy_pressed_notes`, `unlock_cheat`,
`updateUnlockedCheats`, `cheat_award_text`, `hide_pressed_notes` and
`show_pressed_note`. The store, band and TOP ROCKERS roots are summarized in
their sections below; the exact list is `tools/build_qb.py`'s `ROOTS`.

The commands not implemented (error if reached) are `GetNodeFlag`,
`GetUniqueCompositeObjectID`, `RotateVector`, `StopStream` and bare `die`;
none is called on the options, calibration, Enter Cheat, videos, credits or
menu paths that run. The movie and credits roots (`menu_bonus_videos_play_video`,
`PlayMovieAndWait`, `pre_movie_cleanup`, `post_movie_reset`,
`PauseFullScreenMovie`, `UnPauseFullScreenMovie`, `create_credits_menu`,
`destroy_credits_menu`, the `scrolling_list_*` scripts, `fade_in_credit_item`,
`start_team_photos`, `fadein_team_photos`, `fadetoblack_wait_and_die`) are in
`tools/build_qb.py` and documented in `docs/MOVIES.md`. The VM's
`MAX_RUN` is 500,000 instructions per thread per update because
`GlobalTags_UnlockAll` (the UnlockAllEverything cheat code) runs long tag
loops in one update; the global tag store holds 1536 fields because that code
writes 1,115 tags.

### Engine support added

- **`gettags` as a bare command**: the disc's `menu_options.qb.q` calls
  `gettags` (not `obj:gettags`) in `options_menu_hilight`, and
  `retail_menu_focus` does too. Decompiled, this is a member function of the
  script's bound object: `Script::CScript::run_member_function` (0x28ae10)
  with the object set by `Obj::CEventHandlerTable::pass_event` (0x1d9cb0) and
  `Script::CScript::SetObject` (0x289ee0), reached through
  `Obj::CObject::MembFunc_GetTags` (0x1cf778) /
  `Obj::CObject::CopyTagsToScriptStruct` (0x1cf1f0). Handler threads now keep
  the target element's id as their bound object (`Thread.object_id`), and
  `gettags` copies that element's `id` and tags into the script's parameters.
  The `structure` parameter of `MembFunc_GetTags` is not ported; the options
  script does not pass it.
- **Missing parameters read as NONE**: `create_options_menu` has
  `set_unfocus_color rgba = <red>` while `red` is not a parameter (only
  `bluish` is defined). The disc's evaluator calls
  `CStruct::FindNamedComponentRecurse` (0x27b008), which returns null for a
  missing name; the original then reads a component through that null pointer
  (undefined on PS2). Here an unset parameter evaluates to NONE, so
  `set_unfocus_color` stores NONE in `menu_unfocus_color`; the next
  `set_unfocus_color {rgba = [0 0 0 255]}` overwrites it before it is used.
  This is a deliberate difference from the earlier strict error and is the
  only place on this path that relies on it. `displaySprite` and `displayText`
  also use a missing optional `id` before `CreateScreenElement` returns the
  generated one; that reads NONE as well.
- The menu texture names now resolve to the new `art.bin` images (below), and
  `gettags` works for both bare calls and `obj:gettags`.
- **`LaunchEvent` target fallback** (`Obj::LaunchEvent` 0x1dbd48): when
  `target` does not resolve, the original falls back to the calling script's
  bound object (then the system target). `options_change_index` does
  `LaunchEvent type = unfocus target = <id>` before it calls `gettags`, so
  `<id>` is NONE there; the fallback makes the unfocus reach the old row (the
  bound object of the `pad_up`/`pad_down` handler). `launch_event_command` in
  `port/src/qb.blood` now does the same fallback. Without it the old row
  stayed focused-coloured.
- **Missing font fallback** (`Front::CTextElement::SetFont` 0x13d730): see
  [Fonts](#fonts) below. The original falls back to `text_a4`; the port does
  too, at element creation in `screen.blood` (`normalize_font`), so the labels
  and titles draw and `GetScreenElementDims` / `fit_text_in_rectangle` see
  real `text_a4` metrics.
- **`replace_handlers`** (`Obj::CObject::SetEventHandlers` 0x1ceeb8 ->
  `CScript::SetEventHandlers` 0x28dd00 -> `CEventHandlerTable::add_from_script`
  0x1d9250): with `replace_handlers`, only existing handlers of the event
  names in the new array are removed; other event handlers stay. The audio
  rows rely on this: locking replaces `pad_up`/`pad_down` and keeps
  `focus`/`unfocus`/`pad_choose`/`pad_back`; unlocking replaces them with
  `null_script`. `qb.blood` now merges handlers that way (`K_EVENT_HANDLERS`).
- **Bare flag parameters to scripts**: `new_menu ... text_left` passes a bare
  name; `enter` in `qb.blood` stores a bare name argument as a flag parameter
  (key = name, value `1`) so `GotParam {text_left}` finds it. Without this the
  sub-screen menus ignored `text_left` and left `internal_just` at centre.
- **`GetScreenElementPosition`** (`Front::ScriptGetScreenElementPosition`
  0x1476b8): `absolute` uses the summed upper-left (`GetAbsX/Y`), `local` the
  local anchor, otherwise the local upper-left. Used by
  `menu_audio_settings_highlight_item`.
- **`SetScreenElementLock`** (`Front::ScriptSetScreenElementLock` 0x1474c8):
  sets `Elem.child_lock` (`off` clears it); the data settings script locks and
  unlocks `ds_autosave`. The original also sends a child-lock event; this
  layout does not depend on it.
- **`GetLanguage`** (`CFuncs::ScriptGetLanguage` 0x24a648): returns
  `language_english`. **`SetStereoSound`** (0x254be0), **`SetScreen`**
  (0x250830) and **`SetProgressive`** (0x24ec30): recorded on `Vm`
  (`stereo_sound`, `screen_widescreen`, `screen_aspect`, `screen_angle`,
  `screen_letterbox`, `screen_hardware_letterbox`, `progressive`); the port
  has no TV mode or sound hardware to apply them to.
- **`IsGuitarController`** (`GuitarFuncs::ScriptIsGuitarController` 0x2af530):
  `guitar_controller` 0x2af508 answers true for controller indexes 2 and up,
  and `qb.blood` also answers true for controller 0/1 when the host sets input
  bit 27 (`INPUT_GUITAR`) because its active pad's SDL/browser id or name
  says "Guitar" (a heuristic; a standard pad stays false so guitar-specific
  menu inversion and the lag guitar check do not change for ordinary pads).
  `create_controller_settings_menu` marks Calibrate Whammy not-focusable when
  that check is false; `menu_enter_sub` (and `calib_back` when it rebuilds the
  CONTROLLER screen) still makes that row focusable and restores its unfocused
  colour so calibration is reachable from any pad or the keyboard (see
  [Calibration screens](#calibration-screens)). **`IsPAL`**
  (`CFuncs::ScriptIsPal` 0x2617c8): true, the disc is `SLES_549.62`; this is
  why VIDEO has no Progressive Scan row.
- **`English`** (`CFuncs::ScriptEnglish` 0x24a6f8): true, matching
  `GetLanguage`'s `language_english`. `GetPlatform` (`CFuncs::ScriptGetPlatform`
  0x262dc0) adds `platform = ps2` (`ScriptGetPlatform`'s PS2 case 0x262dfc).
  `GetUpperCaseString` (`CFuncs::ScriptGetUpperCaseString` 0x259ac8) copies its
  first argument upper-cased into the VM's 64-byte runtime string buffer as
  `uppercasestring`; `bonus_videos_scroll_up/down` pass it to
  `SetScreenElementProps text` and to their grey test. `=`/`!=` in `qb.blood`
  now compares `STRING`/`RSTRING` bytes rather than only kind and offset, so
  the upper-cased runtime string matches the UTF-8 name strings in
  `$bv_text_array` (`bv_should_gray_out_selection` relies on it while
  scrolling).
- **`CBaseMenu` focus/unfocus** (`Front::CBaseMenu::PassTargetedEvent`
  0x1486f8): a menu keeps a selected child and a focused flag; focus on
  `vmenu` focuses its selected (or first focusable) child, unfocus forwards
  to that child, and a focus on an empty menu does not mark it focused.
  `launch_event` implements this so `new_menu`'s focus (before rows exist)
  followed by the port's focus after creation works.
- **`CBaseMenu::reposition`** 0x1490b8 (`gh3.qb.layout_menu` in
  `screen.blood`): vertical/horizontal layout of the vmenu's directly
  parented children, `spacing_between` from `new_menu`'s `spacing`,
  `padding_scale`, `internal_just` axis, child dims × scale; container rows
  (DATA) get left/top alignment so their pos-0 labels sit on the row.
- **Untextured sprites**: `as_highlight_sprite` has no texture; drawing uses
  the `white` image when `art.bin` has it (inferred from the pause/menu
  solid backgrounds; the PS2 default material was not checked).
- **Runtime strings** (`RSTRING`, `FormatText`, `GetUpperCaseString`,
  `StringToCharArray`): the old single 64-byte `format_buf` could not hold
  the several formatted strings TOP ROCKERS keeps at once (score, name,
  number, truncated song line, character array). `Vm` now has a fixed table
  of 160 runtime strings of 208 bytes each (`rstr_buf`, `rstr_len`,
  `rstr_count`); an `RSTRING` value is a slot index and length, and
  `rstr_commit` reuses an identical earlier slot. `Screen.text_store` grew
  from 16 to 64 bytes per element (16 KB) so the 29-character song line is
  not cut. `FormatText` is now the general `CFuncs::sFormatText` 0x258ef8:
  `%x` looks up the argument whose QbKey is the one-character name x
  (case-insensitive through the CRC), `\%`/`%%` are literal `%`, and the
  value's type decides the format: int (with `usecommas` thousands and
  `integer_width` zero padding), float (`decimalplaces`, default 3), blob
  string, run-time string, pair `(x,y)` and vector `(x,y,z)` at 3 decimals.
  `checksumname` hashes the same formatted bytes; `addtostringlookup` is
  ignored (no checksum-to-string table). Name/struct/array values are
  refused. String `+` joins two strings into a run-time string, and `=`/`!=`
  compare strings by bytes.
- **`GetUpperCaseString`** (`CFuncs::ScriptGetUpperCaseString` 0x259ac8):
  uppercases the first string argument into `uppercasestring` as an
  `RSTRING`. **`StringToCharArray`** (`CFuncs::ScriptStringToCharArray`
  0x25a5a8): builds `char_array` in the pool with one single-character
  `RSTRING` per byte of `string`. These and the recursive field lookup below
  are what `menu_top_rockers_create_paper` uses for the 20-character song
  title truncation and the `...` suffix.
- **Recursive struct fields** (`Script::CStruct::FindNamedComponentRecurse`
  0x27b008): `field_of` searches direct fields first, then anonymous struct
  and global-reference components, because `$gh3_songlist_props` is
  `{$download_songlist_props $permanent_songlist_props}`. `get_song_title`
  and `get_song_prefix` therefore find the song record.
- **TOP ROCKERS data**: the main VM only runs `setup_user_option_tags`, not
  the new-save `setup_globaltags`. Before spawning `create_top_rockers_menu`,
  `rockers_enter` seeds the current song's `<prefix>_<difficulty>` tag
  sections for all four difficulties: `score1..5` from
  `gh3.campaign.DEFAULT_TOP_SCORES` (easy first; the same numbers as
  `default_topscores_*` in `guitar_globaltags.qb.q`) and the rest
  (`name1..5`, `stars1..5`, `bestscore`, `beststars`,
  `achievement_gold_star`, `failedtimes`, `percent100`) copied from the
  compiled disc global `default_songtagswithdifficulty` (the real default
  names D. Stowater, Ginkel, Bunny, BMarvs, CVance; no names are invented).
  The section keys are the CRC of the real `gh3_songlist_props.<song>.name`
  prefix and `easy`/`medium`/`hard`/`expert`. `game_mode` is set to
  `p1_quickplay` as `options_prepare_for_top_rockers` does.
- **Cheats screen support**: `GetPlatform` (`CFuncs::ScriptGetPlatform`
  0x262dc0) returns the PS2 checksum in `platform` (`ps2`, so the script picks
  the PS2 warning text); `LoadSound` (`CFuncs::ScriptLoadSound` 0x254388) is a
  no-op that succeeds (there is no SPU sound bank; `LoadCheatSFX` calls it 17
  times and sets its `CheatSFXLoaded` global). `change globalname = <name>
  newvalue = <value>` (`ScriptChangeSymbolValue` 0x24beb8) now writes a
  compiled global by name; `build_qb.py`'s `EXTRA_GLOBALS` names the seven
  cheat flags (`Cheat_AirGuitar`, `cheat_performancemode`, `Cheat_Hyperspeed`,
  `cheat_nofail`, `cheat_easyexpert`, `Cheat_PrecisionMode`,
  `Cheat_LargeGems`) because `toggle_cheat` reaches them through `<cheat>`.
  The combined `structurename` + `globalname` form stays
  `ERR_UNSUPPORTED`, as the existing test requires. `FormatText textname`
  now substitutes any `%<letter>` named argument: integers/floats, strings
  (`%a %b` warning, `%c` cheat names) and a previous formatted `RSTRING`
  (`%c, %d` for Hyperspeed), plus `%%`; the format buffer is 128 bytes. The
  `textblockelement` kind is measured and drawn: `allow_expansion` is
  accepted, its `dims` width is the wrap width, and its height is the
  wrapped line count × line height, so `GetScreenElementDims` on the cheats
  warning gives 1400 × 40 (text_a4, one line) and `cheats_warning` gets dims
  1400 × 80. Runtime text slots are 64 bytes (16 KB `text_store`) so the
  warning and the 22-character `performance mode : OFF` fit. Note the
  shipped `qb.pak` bytecode spells the strings `'%c : ON'`, `'%c : OFF'` and
  `'WARNING: Some active cheats do not work in career modes.'` (spaces around
  the colon and after `WARNING:`); the extracted `.qb.q` text differs in
  those spaces, and the port follows the bytecode.

- **Calibration and Enter Cheat support**: CFuncs ids 136..145 add
  `GetHeldPattern` (`GuitarFuncs::ScriptGetHeldPattern` 0x2af668 / 0x2af580:
  five fret buttons as 1<<(4n)), `GuitarGetAnalogueInfo`
  (0x2af9b8: the standard controller fields; documented fallbacks below),
  `ControllerMake` (0x263898: up/down/x/left/right/accept/start/back from
  `Vm.input_bits`), `CasttoInteger` (0x256c78), `KeyOffAllSfx` (0x256758),
  `obj_getid`, `SetActiveCamera` (0x253290), and no-op save/load and menu
  music stubs. `Menu_Music_On`'s truncated 0x00cd6205 call aliases to
  `MenuMusicUniqueId`. The VM resolves a bare NAME operand that names a
  global to its value in binary comparisons (`Script::Resolve` 0x282338),
  which makes `show_cheat_warning`'s `cheat_nofail = 1` and `unlock_cheat`'s
  `<cheat> > 0` work; `GetArraySize {pattern_array}` first looks up a local
  array parameter (`CFuncs::sGetLocalArrayParam` 0x256918); `GetScreenElementProps`
  takes the blob for complex ids; element ids parse `{id child=n}`; destroying
  an element also stops waiting handler threads bound to it
  (`kill_bound_threads`). `FormatText` strings longer than 64 bytes are
  `TEXT_REF` entries; `rstr_buf` holds 160 × 208 bytes; global tag fields
  cap at 1536. `MaxElements` in `Screen` is 128 to keep `MenuState` stack use
  within test limits.

## Textures and mappings

`LoadAsset` calls in `global_scripts.qb.q` and the flow-state scripts map
script desc names to files; art.bin keeps constants derived from the file
stems. The mappings this needed (all pass `img.py` and are packed by
`build_art.py`; existing 255 image entries keep their indices and pixels):

| Script desc name | File (`expanded/images/...`) | `art_meta` constant |
|---|---|---|
| `white` | `panelsprites/white.img.ps2` | `WHITE` |
| `black` | `panelsprites/black.img.ps2` | `BLACK` |
| `Control_pill_body` | `helper_pill_body.img.ps2` | `HELPER_PILL_BODY` |
| `Control_pill_end` | `helper_pill_end.img.ps2` | `HELPER_PILL_END` |
| `Control_Pill_Fill` | `pill_128_fill.img.ps2` | `PILL_128_FILL` |
| `character_hub_hilite_bookend` | `menuscreens/hub/character_hub_hilite_bookend.img.ps2` | `CHARACTER_HUB_HILITE_BOOKEND` |
| `Venue_BG` | `menuscreens/venue/menu_venue_bg.img.ps2` | `MENU_VENUE_BG` |
| `options_main_poster` | `menuscreens/options/options_main_poster.img.ps2` | `OPTIONS_MAIN_POSTER` |
| `options_main_highlight` | `menuscreens/options/options_main_highlight.img.ps2` | `OPTIONS_MAIN_HIGHLIGHT` |
| `options_main_monster` | `menuscreens/options/options_main_monster.img.ps2` | `OPTIONS_MAIN_MONSTER` |
| `tape_H_03` | `menuscreens/options/tape_h_03.img.ps2` | `TAPE_H_03` |
| `tape_H_04` | `menuscreens/options/tape_h_04.img.ps2` | `TAPE_H_04` |
| `tape_V_02` | `menuscreens/training/tape_v_02.img.ps2` | `TAPE_V_02` |
| `options_videos_poster` | `menuscreens/options/bonus_videos/options_videos_poster.img.ps2` | `OPTIONS_VIDEOS_POSTER` |
| `Toprockers_Tape_1` | `menuscreens/toprockers/tape_01.img.ps2` | `TAPE_01` |
| `Toprockers_Tape_2` | `menuscreens/toprockers/tape_02.img.ps2` | `TAPE_02` |
| `controller_2p_arrow` | `menuscreens/controllerselect/controller_2p_arrow.img.ps2` | `CONTROLLER_2P_ARROW` |

The first six are in `global_scripts.qb.q` (`load_permanent_sprites`, plus
`white`/`black`); `character_hub_hilite_bookend` is in `main_menu_fs` and other
flow states; `Venue_BG`, `options_main_highlight`, the two tapes and the two
main options images are in `options_select_option_fs` (which also maps
`tape_V_02` to `menuScreens/training/tape_V_02.img`).

MANAGE BAND appends six images after the existing images and font atlases, so
existing image indices 0..311 and font atlas indices 312..316 stay the same
(`art_meta` constants too). `tools/build_art.py`'s `EXTRA_FOLDERS` /
`EXTRA_FILES` append them at indices 317..322:

| Script desc name | File (`expanded/images/...`) | Index / `art_meta` constant |
|---|---|---|
| `band_name_graphic01` | `menuscreens/band_name/band_name_graphic01.img.ps2` | 317 `BAND_NAME_GRAPHIC01` |
| `band_name_graphic02` | `menuscreens/band_name/band_name_graphic02.img.ps2` | 318 `BAND_NAME_GRAPHIC02` |
| `band_name_graphic03` | `menuscreens/band_name/band_name_graphic03.img.ps2` | 319 `BAND_NAME_GRAPHIC03` |
| `band_name_ticket` | `menuscreens/band_name/band_name_ticket.img.ps2` | 320 `BAND_NAME_TICKET` |
| `band_name_ticket_bar_overlay` | `menuscreens/band_name/band_name_ticket_bar_overlay.img.ps2` | 321 `BAND_NAME_TICKET_BAR_OVERLAY` |
| `Venue_Overlay` | `menuscreens/venue/menu_venue_overlay.img.ps2` | 322 `MENU_VENUE_OVERLAY` |

`setlist_icon_generic` (the vault logo on both screens) was already packed from
`menuscreens/setlist/song_icons/` as index 231 `SETLIST_ICON_GENERIC` and is
now in `menu_script.blood`'s `TEXTURES` table too. `art.bin` has 318 loose
images plus the 5 font atlases (323 entries, 48.8 MB).

All 53 images under `expanded/images/menuscreens/options/**` are also packed,
including every file in `audio/`, `bonus_videos/`, `calibrate/`,
`calibrate_starpower/`, `controller/`, `data/`, `video/` and `whammy/`, with
constants from their file stems:

- `audio/`: `OPTIONS_AUDIO_BATS`, `OPTIONS_AUDIO_BELLYSTRINGS`,
  `OPTIONS_AUDIO_BG`, `OPTIONS_AUDIO_KNOB`, `OPTIONS_AUDIO_KNOB_LINE`,
  `OPTIONS_AUDIO_PING`, `OPTIONS_AUDIO_POINTER`, `OPTIONS_AUDIO_POINTER_V2`,
  `OPTIONS_AUDIO_POSTER`, `OPTIONS_AUDIO_POSTER_PS2`, `OPTIONS_AUDIO_SONAR_1`,
  `OPTIONS_AUDIO_SONAR_2`, `TAPE_H_01`, `TAPE_V_01`;
- `bonus_videos/`: `OPTIONS_VIDEOS_POSTER`;
- `calibrate/`: `OPTIONS_CALIBRATE_BG`, `OPTIONS_CALIBRATE_HIGHLIGHT`,
  `OPTIONS_CALIBRATE_NOTE`, `OPTIONS_CALIBRATE_PAPER`,
  `OPTIONS_CALIBRATE_POSTER`, `OPTIONS_CALIBRATE_TARGET`,
  `XB_ONLINE_ARROW`;
- `calibrate_starpower/`: `OPTIONS_CALIBRATE_STARPOWER_BG`,
  `OPTIONS_CALIBRATE_STARPOWER_BG2`, `OPTIONS_CALIBRATE_STARPOWER_BG3`,
  `OPTIONS_CALIBRATE_STARPOWER_POSTERWALL`,
  `OPTIONS_CALIBRATE_STARPOWER_POW`, `OPTIONS_CALIBRATE_STARPOWER_POW_DE`,
  `OPTIONS_CALIBRATE_STARPOWER_POW_FR`, `OPTIONS_CALIBRATE_STARPOWER_POW_IT`,
  `OPTIONS_CALIBRATE_STARPOWER_POW_SP`;
- `controller/`: `OPTIONS_CONTROLLER_CHECK`, `OPTIONS_CONTROLLER_CHECKBG`,
  `OPTIONS_CONTROLLER_HIGHLIGHT`, `OPTIONS_CONTROLLER_POSTER`,
  `OPTIONS_CONTROLLER_POSTER2`, `OPTIONS_CONTROLLER_X`;
- `data/`: `DATA_SETTINGS_CHECKMARK`, `DATA_SETTINGS_HILITE`,
  `DATA_SETTINGS_POSTER`, `DATA_SETTINGS_XMARK`;
- top level: `OPTIONS_MAIN_HIGHLIGHT`, `OPTIONS_MAIN_MONSTER`,
  `OPTIONS_MAIN_POSTER`, `TAPE_H_03`, `TAPE_H_04`;
- `video/`: `CHECKMARK_PS2`, `OPTIONS_VIDEO_OFF`, `OPTIONS_VIDEO_ON`,
  `OPTIONS_VIDEO_POSTER`, `OPTIONS_VIDEO_POSTER_PS2`;
- `whammy/`: `OPTIONS_WHAMMY_POSTER_1`, `OPTIONS_WHAMMY_POSTER_2`.

`tools/build_art.py` now packs 320 entries: the same 312 image entries and
five font atlases (indices 0–316 keep their old values, including
`FONT_TEXT_A4_IMAGE` 312 … `FONT_BUTTONSPS2_IMAGE` 316), then the three images
the bonus videos menu needs that live outside the packed folders, appended
after the fonts: `TAPE_01` 317, `TAPE_02` 318, `CONTROLLER_2P_ARROW` 319
(`IMAGE_COUNT` 320). Appending after the fonts keeps every existing art_meta
constant unchanged.

`menu_script.blood`'s shared `TEXTURES` table now has 115 entries and maps
the main-menu, options, sub-screen, store, top-rockers, bonus-video and cheats
desc names to `gh3.art` constants: the 8 main-menu names, the settings-screen
names (`Options_Audio_Poster` → `OPTIONS_AUDIO_POSTER`, `Options_Audio_Knob` →
`OPTIONS_AUDIO_KNOB`, `Options_Audio_Knob_Line` → `OPTIONS_AUDIO_KNOB_LINE`,
`Options_Audio_Pointer_V2` → `OPTIONS_AUDIO_POINTER_V2`,
`Options_Audio_Bellystrings` → `OPTIONS_AUDIO_BELLYSTRINGS`,
`Options_Audio_Ping` → `OPTIONS_AUDIO_PING`, `Tape_H_01`/`Tape_V_01`,
`options_video_poster`/`_on`/`_off`, `Options_Controller_Poster`/`_Poster2`/
`_CheckBG`/`_X`/`_Check`/`_Highlight`, `data_settings_poster`/`_hilite`/
`_xmark`/`_checkmark`, `options_videos_poster`, `Toprockers_Tape_1`/`_2`,
`controller_2p_arrow`, `training_guitar`, `training_guitar_button_down`) and
the calibration and Enter Cheat names added for this work:

| Script desc name | `menu_script.blood` maps to |
|---|---|
| `Options_Calibrate_BG` | `gh3.art.OPTIONS_CALIBRATE_BG` |
| `Options_Calibrate_Hilite` | `gh3.art.OPTIONS_CALIBRATE_HIGHLIGHT` |
| `Options_Calibrate_Note` | `gh3.art.OPTIONS_CALIBRATE_NOTE` |
| `Options_Calibrate_Paper` | `gh3.art.OPTIONS_CALIBRATE_PAPER` |
| `Options_Calibrate_Poster` | `gh3.art.OPTIONS_CALIBRATE_POSTER` |
| `Options_Calibrate_Target` | `gh3.art.OPTIONS_CALIBRATE_TARGET` |
| `Options_Calibrate_Starpower_BG` | `gh3.art.OPTIONS_CALIBRATE_STARPOWER_BG` |
| `Options_Calibrate_Starpower_BG2` | `gh3.art.OPTIONS_CALIBRATE_STARPOWER_BG2` |
| `Options_Calibrate_Starpower_BG3` | `gh3.art.OPTIONS_CALIBRATE_STARPOWER_BG3` |
| `Options_Calibrate_Starpower_Posterwall` | `gh3.art.OPTIONS_CALIBRATE_STARPOWER_POSTERWALL` |
| `Options_Calibrate_Starpower_Pow` | `gh3.art.OPTIONS_CALIBRATE_STARPOWER_POW` |
| `Options_Calibrate_Starpower_Pow_DE/FR/IT/SP` | the language `*_DE/FR/IT/SP` constants |
| `Options_Whammy_Poster_1/2` | `gh3.art.OPTIONS_WHAMMY_POSTER_1/2` |
| `Online_Arrow` | `gh3.art.XB_ONLINE_ARROW` |

`Song_Summary_Circle_2p` (used by `create_calibrate_lag_menu`'s countdown
circle and `menu_newspaper.qb.q`) is **not** in `art_meta.blood`/`art.bin`:
`tools/build_art.py` does not pack `menuscreens/songsummary2p` and that file
is outside this pass's owned edits. The lag countdown circle therefore draws
with no texture until the image is packed; the rest of the lag screen uses the
packed `Options_Calibrate_*` images. `tape_H_02` (used by
`create_controller_settings_menu` and `create_data_settings_menu`) is
`menuscreens/training/tape_h_02.img.ps2` on the disc and is packed as
`TAPE_H_02`; `black` and `Control_Pill_Fill` are mapped though no script on
this path names them yet.

### Fonts

The options script asks for two fonts that are not on the disc:
`options_menu_font = text_a5` (9 menu item texts) and `text_A11_Large` (the
two OPTIONS title texts). Only five `.fnc` fonts exist in `global.pak`:
`text_a4`, `fontgrid_title_gh3`, `num_a7`, `num_a9`, `buttonsps2` (see
`docs/FORMATS.md`).

The original does have a fallback. `Front::CTextElement::SetFont` 0x13d730:

1. maps `buttonsxenon` and `0x0a77f6ae` to `buttonsps2`;
2. loads the font with `Nx::CFontManager::sGetFont` and tests it with
   `sTestFontLoaded`;
3. when the font is not loaded, looks up the script symbol `missing_font`
   with `Script::GetChecksum` 0x2760d8 (the key is the checksum of the string
   `missing_font`, 0x8751015e). `cripts/guitar/guitar.qb.q:206` defines
   `missing_font = text_a4`. If that symbol is not defined (lookup returns 0),
   it uses the literal `text_a4` checksum 0x35c0114b at 0x13d7b8.
4. calls `sGetFont` and `sTestFontLoaded` again for the fallback; a still
   missing font leaves the font pointer null and draws no glyphs.

So the original draws both `text_a5` and `text_A11_Large` in `text_a4` when
those fonts are not loaded, not blank. The port does the same:
`screen.blood`'s `normalize_font` maps unknown font names (except no font
property = 0) to `text_a4`, so element creation measures and draws with
`text_a4` metrics. No glyphs are invented. The 11 texts now report the
fallback font (`text_a4`), are drawn, and `no_font` is 0.

The cheats screen also names `text_a3` (its cheats rows and title) and `text_a6`
(the warning textblock); neither is on the disc, so both use the same
`missing_font = text_a4` fallback.

With `text_a4` widths the nine `if ( <width> > 190 )` /
`fit_text_in_rectangle` checks in `create_options_menu` are all evaluated and
all false (their conditions are 190, 180, 180, 180, 190, 185, 190, 185):
VIDEO 98, CONTROLLER 152, MANAGE BAND 165, SAVE / LOAD 155, VIDEOS 116,
THE STORE 118, TOP ROCKERS 168, CHEATS 84 (measured width after each row's
own scale). So no row is rescaled or repositioned. AUDIO has no check.

## The element tree

`create_options_menu` creates 39 elements after the host's `root_window`
(40 total). Positions below are local (`place`d values in parentheses) in
1280×720 screen units, after the script's `LaunchEvent focus` on `om_text_1`.
Children of `om_container` inherit its position (-20, -20) and scale 1.1.

| Element | Kind / parent | Position and size | Notes |
|---|---|---|---|
| `root_window` | container | — | engine element added by the host |
| `menu_backdrop_container` | container / root | (0, 0) | made by `create_menu_backdrop` |
| `menu_backdrop` | sprite / backdrop | (640, 360), dims 1280×720 | texture `Venue_BG` → `MENU_VENUE_BG` |
| `om_container` | container / root | (-20, -20), scale 1.1 | options menu container |
| generated | sprite / om_container | (640, 340), 600×600, rot 3° | `options_main_poster`; placed (684, 354) |
| `om_black_bg` | sprite / om_container | (507, 206), dims 182×38, rot 3°, z 9 | `options_main_highlight`; created as (500, 210), 180×30; moved by `options_menu_hilight` to the focused item's `bg_pos`/`bg_dims`; rgba [50 0 0 255] |
| generated ×2 | text / om_container | (700, 110) and (695, 115), scale 1.9, rot 0° and 1°, z 10 and 9 | both `OPTIONS`, font `text_A11_Large` → fallback `text_a4` (154×40 own dims), colors [50 0 0 255] and [160 130 105 255] |
| `options_monster` | sprite / om_container | (735, 320), 256×512, rot 3°, z 15 | `options_main_monster`; placed (788.5, 332); `anim_float` moves it (relative +20 ease_in 0.5 s, target y 340 at creation; then ±40 loop) |
| `om_text_1` | text / om_container | (504, 207), scale 0.76, rot 3°, z 10 | `AUDIO`, font `text_a5` → fallback `text_a4` (115×40 own dims), tags `bg_pos=(507,206)`, `bg_dims=(182,38)`; focused: rgba [220 220 220 255]; placed (534.4, 207.7) |
| `om_text_2` | text | (502, 250), scale 0.9 | `VIDEO`, fallback `text_a4` (109×40), tags `(504,250)` / `(184,47)` |
| `om_text_3` | text | (499, 295), scale 0.65 | `CONTROLLER`, fallback `text_a4` (234×40), tags `(500,292)` / `(180,35)` |
| `om_text_4` | text | (498, 339), scale 0.6 | `MANAGE BAND`, fallback `text_a4` (275×40), tags `(501,335)` / `(186,52)` |
| `om_text_5` | text | (497, 383), scale 0.65 | `SAVE / LOAD`, fallback `text_a4` (238×40), tags `(496,381)` / `(184,46)`; `enable_saving = 1`, so `saveload_props` is empty |
| `om_text_6` | text | (490, 427), scale 0.9 | `VIDEOS`, fallback `text_a4` (129×40), tags `(495,425)` / `(184,48)` |
| `om_text_7` | text | (490, 471), scale 0.6 | `THE STORE`, fallback `text_a4` (197×40), tags `(492,469)` / `(180,38)` |
| `om_text_8` | text | (490, 516), scale 0.68 | `TOP ROCKERS`, fallback `text_a4` (247×40), tags `(490,513)` / `(184,48)` |
| `om_text_9` | text | (482, 556), scale 0.6 | `CHEATS`, fallback `text_a4` (140×40), tags `(488,555)` / `(184,36)` |
| generated ×3 | sprites / om_container | tape_H_03 (420,590), tape_H_04 (325,100, rot -20°), tape_V_02 (840,380), scale 0.5, z 20 | each has a child shadow sprite at (5,5), z 19, rgba [0 0 0 128] (alpha halved to 64) |
| `user_control_container` | container / root | (0, 0) | three helper pills from `add_user_control_helper` |
| 3 labels, 3 buttons | text / helpers | y 650/653 | `SELECT`, `BACK`, `UP/DOWN` in `text_a4`; `\b4`, `\b5`, `\bb` in `buttonsps2` |
| 9 pill sprites | sprites / helpers | y 644.7 | 3 `Control_pill_body` + 6 `Control_pill_end` |

Global changes visible after the script: `options_for_manage_band = 0`,
`current_num_players = 1`, `options_menu_index = 1`,
`menu_options_current_index = 1`, `menu_focus_color` = [220 220 220 255],
`menu_unfocus_color` = [0 0 0 255]. `vm.events` is 1: the script's own focus
on `om_text_1`.

## Category sub-screens

`port/src/options_sub.blood` (namespace `gh3.qb`) owns the sub-screen flow;
`MenuState.sub_vm` is the separate VM. All nine options categories are wired:
`option_sub_kind` maps AUDIO 0, VIDEO 1, CONTROLLER 2, MANAGE BAND 3, SAVE /
LOAD 4, VIDEOS 5, THE STORE 6, TOP ROCKERS 7 and CHEATS 8. The videos screen's
handlers live in `port/src/options_videos.blood`, MANAGE BAND's in
`port/src/options_band.blood`, TOP ROCKERS in `port/src/options_rockers.blood`,
the store in `port/src/options_store*.blood`, calibration helpers and the
guitar CFuncs in `port/src/options_calib.blood`, and the Enter Cheat flow and
`CheatState` in `port/src/options_cheats.blood`. `menu_enter_sub` dispatches on
`sub_kind` and `SUB_CALIB_LAG/WHAMMY/STAR` keep the calibration returns in
`MenuState.calib_return`.

- **Build**: `gh3.qb.init` on `sub_vm`, copy the main VM's global tag store
  into `sub_vm` (the tag store is per `Vm`; `setup_user_option_tags` ran in
  the main VM), sync the cheat script globals for CHEATS, add the shared 115
  texture names, add `root_window`, spawn the category's create script. When
  the script has finished, lay out its vmenu (`gh3.qb.layout_menu`) and
  launch `focus` on that vmenu, because `new_menu` launches focus before the
  rows exist. `LaunchEvent` now also repositions a menu on every event it
  receives, as the original's `CBaseMenu::PassTargetedEvent` does. The focus
  event runs the first focusable row's own focus handler (BAND, Calibrate Lag,
  P1 Lefty Flip, SAVE GAME). Failure leaves options untouched.
  category's create script. When the script has finished, lay out its vmenu
  (`gh3.qb.layout_menu`) and launch `focus` on that vmenu, because
  `new_menu` launches focus before the rows exist. `LaunchEvent` now also
  repositions a menu on every event it receives, as the original's
  `CBaseMenu::PassTargetedEvent` does. The focus event runs the
  first focusable row's own focus handler (BAND, Calibrate Lag, P1 Lefty
  Flip, SAVE GAME). Failure leaves options untouched.
- **Tags**: after every sub-screen update and before leaving, the sub VM's
  tags are copied back to the main VM, so volumes/toggles persist across
  Back, re-entry and rebuilding. `MenuState.sub_vm` is reinitialized on each
  entry, hence a fresh element tree and threads; options_vm stays built and
  its focus/highlight are unchanged while the sub-screen is open.
- **Input**: Back returns to options (except locked AUDIO, see below);
  Up/Down move focus through the vmenu's focusable children with wrap,
  launching `unfocus` on the old row and `focus` on the new one, so each
  screen's own focus handler recolours/relocates its highlight. Enter
  launches `pad_choose` on the focused row for ported actions; Left/Right are
  not handled by any of these four scripts' rows and do nothing. All hunks
  are driven by launch events, not by a flow manager.
- **Audio** (`create_audio_settings_menu`, 57 elements): focus handlers move
  the pointer thread and set knob/label colours, update
  `audio_settings_editing` and `as_pointer_index`; BAND/GUITAR/FX Enter runs
  `menu_audio_settings_lock_selection` (waits a game frame, replaces
  pad_up/pad_down handlers, creates `as_highlight_sprite` and sets
  `audio_settings_locked = 1`). While locked Up/Down run the row's
  `pad_up`/`pad_down` handler: `ChangeSpinalTapVolume` clamps 0..11, writes
  `user_options.{band,guitar,sfx}_volume`, updates the value text and knob
  line, calls `SetSoundBussParams`/`SetMenuMusicVolume`/`UpdateBackgroundVolume`
  (state in the VM), plays the volume sound event and spawns
  `aom_spawn_ping` on `aom_ping_N` (ping/belly morphs). Back while locked
  runs `menu_audio_settings_press_back` as `pad_back`: unfocus/refocus,
  null pad handlers, destroy the highlight and clear the lock; Back again
  leaves. STEREO Enter runs `menu_audio_settings_toggle_stereo` directly:
  flips `user_options.PS2_Stereo_Sound`, colours, knob angle, `SetStereoSound`
  state, menu music volume and `ui_sfx_select`. Enter while locked does
  nothing (the script installed no pad_choose there).
- **Video** (`create_video_settings_menu`, 28 elements): on PAL there are two
  rows, Calibrate Lag and Widescreen (the Progressive Scan row is inside
  `if not IsPAL` and is not created). Focus handlers recolour rows and move
  `vom_hilite` to each row's `hilite_pos`/`hilite_dims` tags. Widescreen
  Enter runs `menu_video_settings_select_widescreen`: toggles
  `user_options.ps2_widescreen`, swaps `widescrn_check` between
  `options_video_off`/`options_video_on`, sets `SetScreen` widescreen state.
  Calibrate Lag Enter runs `calib_open(s, blob, SUB_VIDEO, SUB_CALIB_LAG)`: it
  destroys the video settings screen, spawns the disc's
  `create_calibrate_lag_menu` in `sub_vm`, sets `sub_kind = SUB_CALIB_LAG` and
  draws it while the VM keeps updating (see [Calibration
  screens](#calibration-screens)).
- **Controller** (`create_controller_settings_menu`, 42 elements): P1/P2
  Lefty Flip rows are focusable. The script marks `Calibrate Whammy`
  `not_focusable` when `IsGuitarController($primary_controller)` is false
  (keyboard and ordinary pads; a pad whose name/id says Guitar sets
  `INPUT_GUITAR` and reports true); `menu_enter_sub` (and `calib_back`) makes
  the `cs_calibrate_whammy_menu_item` row focusable and calls
  `retail_menu_unfocus` on it so it draws in the regular unfocused colour
  (3 focusable rows) regardless. This is a port addition documented under
  [Calibration screens](#calibration-screens). Focus moves the `Options_Controller_Highlight`
  sprite through `cs_highlighter_positions`. Enter on a lefty-flip row runs
  `controller_settings_menu_choose_lefty_flip_p1/p2`: toggles
  `user_options.lefty_flip_p1/p2`, swaps `cs_check_1/2` between
  `Options_Controller_X`/`Options_Controller_Check`, plays the checkbox sound
  event and (P1) changes `pad_event_up_inversion`. Enter on Calibrate Whammy
  runs `create_whammy_bar_calibration_menu` (`SUB_CALIB_WHAMMY`). The disc
  menu has no row for the star-power trigger calibration screen, so its
  Right button on the `cs_calibrate_whammy_menu_item` row opens
  `create_star_power_trigger_calibration_menu` (`SUB_CALIB_STAR`) as a port
  addition (see [Calibration screens](#calibration-screens)).
- **Data** (`create_data_settings_menu`, 38 elements): three container rows
  (SAVE GAME, LOAD GAME, Autosave:) with child labels; focus handlers
  recolour the label, toggle its shadow and morph `ds_hilite` to
  `data_settings_hilite_pos.{save,load,auto}` over 0.05 s. Autosave Enter
  runs `menu_data_settings_toggle_autosave`: flips `user_options.autosave`,
  plays the back/select sound event, morphs `ds_autosave_tex` alpha out,
  swaps `data_settings_xmark`/`data_settings_checkmark` and morphs alpha in;
  the handler waits for both 75 ms morphs, so the tag is written about
  0.15 s later (the game's per-frame tag sync carries it back). SAVE GAME and
  LOAD GAME start the PS2 memory-card CHECKING/SAVING/SAVE SUCCESSFUL (or
  CHECKING/LOADING/LOAD SUCCESSFUL / ERROR) dialog in `save_dialog.blood`
  (docs/PERSISTENCE.md); the underlying DATA screen returns after the dialog
  and is rebuilt from the loaded tags after a successful load.
- **Videos** (`create_bonus_videos_menu`, 59 elements): the script builds the
  `Venue_BG` backdrop, the tilted `options_videos_poster` at (640, 320) 850×850
  rot 3°, a white 700×700 red-tinted sheet, `bv_hilite` (white, 700×42, rot 4°,
  rgba [105 130 85], at `$bv_hilite_array[$bv_id_index]`), four tape sprites
  with two shadow sprites, four `controller_2p_arrow` sprites (`venue_up_arrow`,
  `venue_up_arrow2`, `venue_down_arrow`, `venue_down_arrow2`), five visible
  text lines `bv_text_0`..`bv_text_4` on `bv_container` (font `text_a3` →
  `text_a4` fallback, scale 1.16 after `fit_text_in_rectangle`, rot 4°),
  `mbv_scroll`/`mbv_vmenu` with 21 empty focusable vmenu rows (21 items in
  `$bv_text_array`: CREDITS and 20 videos), and the three helper pills. It
  unlocks INTRO (`bv_text_array[5].id`) with `SetGlobalTags {unlocked = 1}`
  and, when built after `setup_store_tags` in `gh3.menuscript.build`, the
  initial tags (`unlocked = 0`) come across in the tag copy. Its own grey test
  `bv_should_gray_out_selection` reads `GetGlobalTags <id> {unlocked}`; at
  creation CREDITS is white and the four locked store videos are
  [140 55 60] (`SEX PISTOLS`..`TOM MORELLO`), while scrolling to INTRO shows
  it in [255 245 225]. `MenuState.sub_focus` tracks `$bv_index`.
  Up/Down launch `pad_up`/`pad_down` on `mbv_vmenu`, running the script's
  `bonus_videos_scroll_up`/`down`: they move `bv_hilite` through the five
  y positions (203, 243, 283, 323, 363), scroll the five `bv_text_N` lines
  (with `GetUpperCaseString`), recolour locked rows, toggle the arrows at the
  first/last row, and call `generic_menu_up_or_down_sound`
  (`ui_sfx_scroll`/`ui_sfx_scroll_add` in `Vm.last_sound`). Enter reads the
  focused row's `$bv_text_array[row].id` tag: locked rows do nothing as in
  `menu_bonus_videos_play_video`; row 0 (CREDITS, no id) returns
  `SUB_STEP_OPEN_CREDITS` and the game builds the real `create_credits_menu`
  in `SUB_CREDITS` (its `$credits` list, scrolling text, backdrop and BACK
  helper; Back returns to VIDEOS row 0). An unlocked video launches the row's
  `pad_choose` handler `menu_bonus_videos_play_video`, which runs
  `PlayMovieAndWait`: the movie clock (gh_stat 27..31), Start/A skip, pause and
  resume are in `docs/MOVIES.md`; the videos menu is restored afterwards. Back
  returns to options with VIDEOS focused. The script's
  `bonus_videos_go_back` is not compiled or called (it goes through the
  unported flow manager); the screen exits in Blood like the other
  sub-screens.
- **TOP ROCKERS** (`create_top_rockers_menu {for_options = 1}`,
  `SUB_ROCKERS`, 38 elements): the options flow's real route is in
  `options_menu_flow.qb.q`:
  `options_select_option_fs` action `select_top_rockers` →
  `options_prepare_for_top_rockers` (`game_mode = p1_quickplay`) →
  `options_top_rockers_difficulty_select_fs` (`create_select_difficulty_menu`)
  → `options_toprockers_setlist_fs` (`create_setlist_menu`) →
  `options_toprockers_fs` (`create_top_rockers_menu {for_options = 1}`), and
  its Back (the `continue` action on the continue button's `pad_back`) goes
  back to the setlist. The port does not run the difficulty-select and
  setlist screens yet: Enter on TOP ROCKERS goes straight to
  `options_toprockers_fs` for the blob's current song and difficulty
  (`current_song = welcometothejungle`, `current_difficulty = easy`), and
  Back leaves the screen for the options menu instead of the setlist. The
  screen seeds its default top-score tags as described under Engine support.
  `create_top_rockers_menu` skips `menu_top_rockers_check_for_new_top_score`
  because `for_options = 1`, so `new_score = -1` and no score entry or band
  name editing runs; it builds the poster (`toprockers_bg`,
  `toprockers_poster` at (740, 30) 620×620 rotated -3°, the black
  `TOP ROCKERS` title at (465, 585) rotated -4° fitted to 380×100), the paper
  (`tr_paper_container` at (630, 90), the uppercase
  `WELCOME TO THE JUNGLE... EASY` line at (435, 65) rotated -3° fitted to
  380×100, the two tapes and five rows at y 80, 130, 180, 230, 280: bar
  sprites 800×45 `Toprockers_Bar_1`/`_2` with the script's random flips,
  numbers 1-5, comma-formatted scores and the five names), the empty
  `continue_button`/`continue_text` pair with the `pad_back` handler (the
  script gives them no text, so they draw nothing) and one helper pill
  `BACK` with the red button glyph (`\b5`). `LaunchEvent focus
  continue_text` runs at creation (`vm.events == 1`). Up/Down/Enter have no
  handler; only Back returns. Drawing with the real art shows the poster,
  title, song line, tapes, rows and BACK pill (captures in
  `docs/MENUFLOW.md`). The unused `menu_tr_*` band-name editing scripts in
  the blob need `SetArrayElement`, `CasttoInteger`,
  `StringRemoveTrailingWhitespace` and `GetScreenElementProps` beyond `pos`;
  they are not run.
- **Manage band** (`SUB_CHOOSE_BAND` 5 and `SUB_MANAGE_BAND` 6):
  `port/src/options_band.blood`. Enter on MANAGE BAND builds the disc's
  `create_choose_band_menu` in `sub_vm` (35 elements: Venue_BG backdrop,
  ticket and overlay, random band graphic, vault logo, CHOOSE BAND title, five
  band name rows, highlight bar and three helper pills). Tags and
  `current_band` are copied; Up/Down move focus and the `cb_hlBarID` slice
  with wrap; Back leaves to options. Rows read
  `bandN_info_p1_career.name`; the port seeds those tags for
  `band1..band(CAREER_BANDS+1)` of both careers with an empty string at main
  menu build because `setup_bandtags`/`push_bandtags` are not run. Empty slots
  draw `- NEW BAND -`; a non-empty tag draws the band name. Enter on an
  existing band sets `current_band` and builds `create_manage_band_menu` in
  the same `sub_vm` (34 elements); focus selects RENAME BAND (bar at
  (408,382)) or DELETE BAND ((408,438)), and Back rebuilds choose band. Enter
  on RENAME BAND, DELETE BAND or a `- NEW BAND -` slot only shows the 1.5 s
  hint: band name entry, the confirm-delete popup and the flow manager are
  not ported, so nothing is renamed or deleted. The manage-band label
  container sits at the menu top while the script's highlight bars are
  hardcoded 68 units lower (as the current CBaseMenu port gives it; not
  tuned). `options_for_manage_band` stays 0. `text_a3`/`text_a10_Large` fall
  back to `text_a4` through the original's missing-font rule.
- **Hints**: the same 1.5 s "Not yet ported" overlay as the other menus. The
  actions that still show it are MANAGE BAND's New Band / Rename Band / Delete
  Band actions; SAVE GAME and LOAD GAME run the PS2 save/load dialog state
  machine (below). All nine categories open their real screens; VIDEOS now
  plays movies and opens the credits screen (`docs/MOVIES.md`); calibration
  and Enter Cheat are wired below.

### Calibration screens

The disc's calibration scripts run in `MenuState.sub_vm` through
`port/src/options_calib.blood`; the three sub kinds are `SUB_CALIB_LAG` 11,
`SUB_CALIB_WHAMMY` 12 and `SUB_CALIB_STAR` 13, and `MenuState.calib_return`
remembers whether VIDEO or CONTROLLER opened the screen. `calib_open` spawns
the parent's destroy script, runs the calibration create script (passing
`from_in_game = 0` to the lag screen as `options_calibrate_lag_fs` does),
sets the sub kind and leaves the shared `sub_vm` running. `calib_back` spawns
the calibration destroy script, copies `user_options` tags back to the main
VM, spawns the parent's create script again (VIDEO/CONTROLLER), lays out and
focuses its menu, and returns `sub_kind` to the parent. The scripts' viewport,
music and sound commands are state-only; there is no guitar hardware driver.

- **VIDEO → Calibrate Lag** (`create_calibrate_lag_menu`): builds
  `cl_container` with the `Options_Calibrate_*` art (`Options_Calibrate_BG`,
  `Poster`, `Paper`, `Target`, `Hilite`, `Note`), title `HDTV LAG`, two
  helper textblocks, the three-row menu CALIBRATE / RESET / MANUAL and the
  offset label `lag_offset_text` (`0 ms` initially from
  `user_options.lag_calibration`). Up/Down run the script's
  `menu_calibrate_focus`/`unfocus` handlers and move `calibrate_lag_hilite`
  to (678,425), (678,475) or (678,525); Enter on CALIBRATE runs
  `menu_calibrate_lag_create_circles`: it hides the menu, creates 15 circles
  (`circle0`..`circle14`) at x 420 with the script's 300 px/s velocity and
  0.5 s separation timing, runs a 3-beat countdown and "GO!", waits 1 s total
  then sets `cl_ready_for_input = 1`. `do_calibration_update` moves each
  circle 5 px per game frame (one game frame is two updates), marks the near
  target purple, and watches `ControllerMake x/up/down` for the strum; the
  `say_lines_are_even` handler accepts a hit when the offset in ms between
  `existence` and `time_requirement` is within `calibrate_lag_early_window`
  -100 and `calibrate_lag_late_window` 400, stores it in
  `calibrate_lag_results[circle_index]`, hides the closest circle and
  increments the index. After all circles are gone (or index 15),
  `kill_off_and_finish_calibration` runs
  `menu_calibrate_lag_finish_up_calibration`: with at least 3 hits it drops
  the minimum and maximum and averages the rest, clamps 0..`calibrate_lag_cap`
  200, writes `user_options.lag_calibration`, waits 30 game frames, destroys
  and recreates the menu, and sets `calibrate_lag_dirty = 1` if the integer
  average differs from the old tag. **Port fallbacks**: `IsGuitarController`
  is false for controller 0, so the non-guitar `choose` path is the one that
  calls `say_lines_are_even`; `ControllerMake x` accepts the host ACCEPT/strum
  bits (Enter, Space, pad A/strum), not the up/down handlers that need a
  guitar controller. Tests hit three circles about 100 ms late and check the
  stored median and tag.
- **Manual adjustment and Reset**: Enter on MANUAL runs
  `menu_calibrate_lag_manual_choose`, creates `cl_manual_adjust_handler`,
  blocks the menu and focuses the handler; Up/Down call
  `menu_calibrate_lag_adjust` ±1 (clamped 0..200), write the tag, update
  `lag_offset_text` (`%d ms`) and set dirty; Enter/Back call
  `menu_calibrate_lag_manual_back`. Enter on RESET runs
  `menu_calibrate_lag_reset_lag`: a zero tag returns; otherwise sets the tag
  to 0, updates the text and sets dirty. `calib_step_lag` routes Up/Down/Enter
  to the script's own handlers or the handler element; Back on the menu runs
  `calib_back` (the script's `menu_calibrate_go_back` would respond
  `continue` when dirty, `go_back` otherwise through the unported flow
  manager). **Missing art**: `cl_countdown_circle` uses
  `Song_Summary_Circle_2p`, which is not packed in `art.bin` (see
  [Textures and mappings](#textures-and-mappings)); it draws with no texture.
- **CONTROLLER → Calibrate Whammy** (`create_whammy_bar_calibration_menu`):
  the `cs_calibrate_whammy_menu_item` row is made focusable by
  `menu_enter_sub` (and `calib_back` after returning from calibration, see
  above); Enter calls `calib_open` and builds `wbc_container`,
  `wbc_poster_1/2` (`Options_Whammy_Poster_1/2`), `resting_message` and the
  helper UI. Both hosts send real analog axes through `gh_tick`: `whammy`
  0..1000 from right stick X (either direction) or either trigger, deadzone
  12 % of travel (native SDL deadzone 4000/32767; web 0.12); keyboard DOWN
  (bit 10) is still full whammy. `GuitarGetAnalogueInfo` fills the standard
  controller fields with `rightx = -0.76 + max(whammy_input/1000, down)`
  (-0.76 rest to +0.24 full), `righty = 1 - 2*tilt` (+1 rest to -1 full), and
  `verticaldist = 128 + 127*tilt` (128 at rest, 255 full); left axes, lengths,
  triggers and l2raw/r2raw stay 0. The script compares `rightx` with the
  stored `resting_whammy_position_device_0` (default -0.76), hides
  `resting_message` while deflected, morphs poster alpha
  (`menu_whammy_bar_do_poster_morph`) and plays a sound event; Accept
  launches `pad_choose` on `resting_message` (`menu_whammy_bar_calibration_
  enter_sample`) which stores the current axis in the tag and sets
  `SHOULD_WE_PLAY_WHAMMY_SOUND`. Tests check rest, hold DOWN, half-axis
  `whammy_input` sample (-0.26), sample and Back with the tag copied to the
  main VM.
- **CONTROLLER → Calibrate Star Power trigger** (port addition): the disc's
  controller menu has no row for `create_star_power_trigger_calibration_menu`
  although the flow action exists; Right on the focused
  `cs_calibrate_whammy_menu_item` row opens it. It builds `spc_container`,
  `star_calibration_text`, `spc_pow`, `spc_rotating_bg_lines/planes`
  (`Options_Calibrate_Starpower_BG2/BG3`) and the `Options_Calibrate_
  Starpower_*` art. Both hosts send `tilt` 0..1000 from right stick Y pushed
  up (12 % deadzone); keyboard UP (bit 9) / STAR (bit 7) still tilt fully.
  `GuitarGetAnalogueInfo.righty` is +1 at rest and -1 fully tilted (or while
  UP/STAR is held); the script clamps positive values to 0, compares
  `v_dist` with `star_power_position_device_0` (default -1), shows `spc_pow`
  when the tilt reaches the threshold, rotates the background lines by
  `25 - 30 * righty` (planes 5 less) and accepts/samples via the screen's
  `pad_choose` handler, storing `star_power_position_device_0` (tests see
  -1 at full tilt/UP and 0 at rest or half tilt). Back runs `calib_back` to
  CONTROLLER.


## Cheats sub-screen

CHEATS is options row 8 (`om_text_9`, `select_cheats` in
`options_menu_flow.qb.q` → `options_cheats_fs` create `create_cheats_menu`).
`option_sub_kind(8)` returns `SUB_CHEATS`; the same `sub_vm` framework
builds it. The create script builds 43 elements when `$entering_cheat = 0`:

- `cheats_container`; `create_menu_backdrop` (`Venue_BG`, 2 elements); the
  tilted `options_video_poster` (820×530 at (640, 200), rot 1°); the `CHEATS`
  title at (910, 402), right/centre, scale 1.5, `text_a5` → `text_a4`, no
  shadow; `tape_H_03` at (270, 185) rot −50° and `tape_H_04` at (930, 380)
  rot −120°, scale 0.5, each with a (5, 5) shadow at alpha 128;
- `cheats_warning_container` at (640, 540), scale 0.5, alpha 0; inside it
  `cheats_warning` (`Control_pill_body`, dims 1400×80, rgba [96 0 0 255]),
  `first_warning` (`textblockelement`, font `text_a6` → `text_a4`, scale 1,
  rgba [186 105 0 255], dims 1400×40, PS2 warning text `WARNING: Some active
  cheats do not work in career modes. `), and two `Control_pill_end` ends at
  x ±700 with `flip_v` on the left one; `cheats_create_guitar` adds
  `guitar_sprite` (`training_guitar`, pos (1300, 545), scale 4, off screen);
- `cheats_hilite` (`white`, rgba [40 60 110 255], rot 1.75°, initial
  (349, 382), 100×28, z 2);
- `new_menu`: `cheats_scroll` (vscrollingmenu, pos (360, 203), 400×480) and
  `cheats_vmenu` (vmenu, left/top, rot 1°, spacing −3); eight text rows in
  creation order: `Cheat_NoFail_Text`, `Cheat_AirGuitar_Text`,
  `Cheat_Hyperspeed_Text`, `Cheat_PerformanceMode_Text`,
  `Cheat_EasyExpert_Text`, `Cheat_PrecisionMode_Text`,
  `Cheat_LargeGems_Text` (scale 0.73, font `text_a5` → `text_a4`, rgba
  [255 245 225 255], z 50) and `Cheat_EnterCheat_Text` (`enter cheat`,
  scale 0.9, `text_a3` → `text_a4`). With the default tag store all seven
  cheat rows read `locked`;
- three helper pills `SELECT` (green `\b4`), `BACK` (red `\b5`) and
  `UP/DOWN` (strumbar `\bb`): 3 labels + 3 button texts + 9 pill sprites.

`gh3.qb.layout_menu` positions the rows at x 360, first centre y 217.6
(rotated 1° about the menu), then roughly every 26.2 units, and Enter Cheat at
404.4. All eight fit the 480-high scroll menu, so no scrolling occurs. The
focus event runs `cheats_morph_hilite` on the first row: `GetScreenElementDims`
is the row's measured width × 0.73, and the highlight is resized to width + 22
by 30 and morphed to the script's hard-coded focus position `(350, 217)` over
0.025 s. Focus up/down launch unfocus/focus on the rows with wrap; the
script's focus handler moves the highlight to (350, 244), (350, 270),
(349, 296), (349, 321), (349, 348), (349, 377) and (349, 404) (the hard-coded
positions differ by a few units from the laid-out row centres; the script's
numbers win). The highlight's rgba is halved like every element's, so it is a
subtle dark blue [20 30 55] over the poster.

### Cheat rows and toggles

`GetGlobalTags {user_options}` supplies `unlock_Cheat_*`, all 0 from
`setup_user_option_tags`. A locked row has text `locked` and its `pad_choose`
is still `toggle_cheat`; running it on a locked row only rewrites `locked` and
calls `show_cheat_warning`. With an unlock tag > 0 (set by entering its code
below; tests also set it directly) the row is built as `<name> : OFF`
(or `hyperspeed : OFF`), turning the globals from −1 to 2 (Hyperspeed to 0).
`toggle_cheat` (used by No Fail, Air Guitar, Performance Mode, Easy Expert,
Precision Mode, Large Gems) then flips the cheat global between 1 (ON) and 2
(OFF) through `change globalname = <cheat>`, formats the new row text
(`%c : ON` / `%c : OFF`) and sets it with `SetScreenElementProps`.
`toggle_hyperspeed` counts 0 → 1 → … → 5 → 0, formats `hyperspeed : ON, N`
(two `FormatText` calls, the second taking the first's `RSTRING`), then
`hyperspeed : OFF`. Easy Expert sets `check_time_early`/`check_time_late` to
2 × `original_check_time_*`, Precision Mode sets them to ½ and switches Easy
Expert off (updating `Cheat_EasyExpert_Text`); turning either off restores
`original_check_time_*`. Large Gems sets `gem_start_scale1/2`,
`gem_end_scale1/2` and `whammy_top_width1/2` to their `_normal` values ×
`large_gem_scale`, and restores the normals when turned off. `show_cheat_
warning` is called at creation and after every toggle; its bare-name
condition `if ( cheat_nofail = 1 or cheat_easyexpert = 1 )` now resolves the
names to their globals through `Script::Resolve`, so `cheats_warning_container`
morphs to alpha 1 (0.1 s) when No Fail or Easy Expert is ON and back to 0
otherwise. The draw counts change from `17 sprites / 15 texts / 4 unseen` to
`20 sprites / 16 texts / 0 unseen` when the warning is visible; the cheats
warning pill and textblock are therefore not dead code.

### Enter Cheat

Enter on `Cheat_EnterCheat_Text` runs `enter_new_cheat` (sets `entering_cheat
= 1` and asks the flow manager for `enter_new_cheat`); the port's
`cheats_enter_zoom` then spawns `destroy_cheats_menu` (which keeps
`cheats_container` because `entering_cheat = 1`) and `cheats_zoomin_guitar`.
That creates `menu_new_cheat`/`vmenu_new_cheat` with `pad_up`/`pad_down`
handlers calling `create_cheat_guitar_strum` and a `pad_start` handler
responding `new_cheat_finished`, shows the helpers `FINISH ENTERING CHEAT` and
`UP/DOWN TO STRUM`, moves the guitar sprite to x 140 over 0.75 s, turns menu
music off and spawns `cheats_watch_buttons`, which after 0.75 s creates the
five pressed-note sprites and loops on `GetHeldPattern`. While
`vmenu_new_cheat` exists `cheats_step_zoom` handles input: strum down/up
(host Space/Shift, pad d-pad/right shoulder) launches `pad_down`/`pad_up` on
`vmenu_new_cheat`; Start spawns `cheats_zoomout_guitar` then
`create_cheats_menu`, rebuilding the screen with the newly unlocked rows,
focus on No Fail and the current tags. Strums held frets through
`create_cheat_guitar_strum`'s 2-game-frame wait and then reads
`GetHeldPattern`: the port maps the five fret input bits 0..4 (A/S/D/F/G or
pad A/B/X/Y/LB) to the disc's `0x10000, 0x1000, 0x100, 0x10, 0x1` (G..O).
The script compares the held pattern against
`guitar_hero_cheats[index].unlock_pattern[completed]` for all nine entries,
records progress in `guitar_hero_cheats_completed`, and when a pattern
completes calls `unlock_cheat` with the entry's `var` and resets progress.
`unlock_cheat` sets the cheat global to 2 (Hyperspeed's script path also
sets 2; the menu's bytecode shows `hyperspeed : ON, 2` after unlock until it
is cycled to 0), calls `updateUnlockedCheats` to store the
`user_options.unlock_Cheat_*` tag and spawns `cheat_award_text` (e.g. `no
fail` plus `unlocked`, or `air guitar`; the award text fades after 1.5 s).
The seven cheat rows' codes come from the disc's own pattern arrays (No Fail
has 13 patterns, Easy Expert 8, Precision Mode 19, Large Gems 27, Hyperspeed
8, Air Guitar 18, Performance Mode 8); a wrong pattern for the next step
does not unlock anything or resets progress. The two bonus entries are
`Unlock` (`Cheat_UnlockAll`, 21 patterns) and `UnlockAllEverything`
(`Cheat_UnlockAll_Everything`, 13 patterns): `unlock_cheat` runs
`GlobalTags_UnlockAll` over the three song lists (and for Everything over all
instruments, outfits, styles, videos and songs), writes their tags and
spawns the award text (`unlocked all songs` / `unlocked everything`), then
returns without changing a cheat global. That tag loop writes 1,115 tags
(hence `MAX_TAG_FIELDS` 1,536) and runs about 150k VM instructions in one
update (hence `MAX_RUN` 500,000); tests enter both bonus codes and check the
drawn tags and copied tag store.

`destroy_cheats_menu` is now actually run on leaving Enter Cheat; it cleans
the helpers, destroys `cheats_scroll`, `cheats_hilite`, the container and
warning container when `entering_cheat = 0` and removes the pressed-note
sprites. `KillSpawnedScript` stops `cheats_watch_buttons`/`cheat_award_text`.
`tools/capture.c` only scripts UP/DOWN/LEFT/RIGHT/ENTER/ESC/START/SPACE, so
captures can navigate to the Enter Cheat screen but cannot hold A/S/D/F/G
frets to enter a code; the native app and browser can (their key maps include
A/S/D/F/G, Shift, X, Space). Tests drive the same `input_bits` and the disc's
pattern arrays directly.

### Per-VM cheat state and gameplay

The cheats screen's state lives in the script VM: the seven `Cheat_*`/
`cheat_*` globals and the tune globals `toggle_cheat` writes
(`check_time_early`, `check_time_late`, `gem_start_scale1/2`,
`gem_end_scale1/2`, `whammy_top_width1/2` — 15 globals). `options_sub.blood`
copies these main → sub before `create_cheats_menu` and back after every
update and on exit, the same way it copies the tag store. `CheatState`
(`port/src/options_cheats.blood`) reads them into flags/values; `MenuState.
cheats` is refreshed at menu build, each `gh_tick`, on tag sync and sub exit.
`Game.begin` applies `early_ms`/`late_ms`/`no_fail` to `Play` and subtracts
`user_options.lag_calibration` from `play.input_offset_ms`; `game.blood`,
`play.blood` and `highway.blood` read the remaining cheats (Hyperspeed travel,
Large Gems gem/sustain sizes, Performance Mode HUD/star-ready/streak
suppression, No Fail health, Air Guitar flag). `docs/GAMEPLAY.md` has the
rules, values and tests. The tag store is still the only thing the script
itself persists for unlocks; there is no disk save yet.

## Store sub-screen

`port/src/options_store.blood` and `port/src/options_store_cmds.blood`
(namespace `gh3.qb`) run the real `menu_store.qb.q` scripts in `sub_vm`; THE
STORE is row 6, `option_sub_kind(6) = SUB_STORE`, `sub_kind == SUB_STORE`.
`options_sub.blood` initialises the VM, sets the two 3D camera flags and
`game_mode = p1_career`, runs `progression_pop_current`, and enters
`create_store_menu` through the same `sub_vm` framework as the other
sub-screens.

- **Tags**: `store_init_tags` (once on the main VM, then copied by
  `menu_enter_sub` and back after every update/accept/exit) builds the store's
  starting global tags from `gh3.campaign`: every one of the 203 `ITEM_ID`
  records gets `unlocked = ITEM_OWNED` and the instruments/characters also
  `unlocked_for_purchase = ITEM_FOR_SALE`; `achievement_info` counters are
  zero; `band1..5_info_p1_career` get `cash = START_CASH` (0), empty `name`
  and `first_play = 1`; `player1/2_character_params` get `axel`,
  `ITEM_ID[DEFAULT_GUITAR]`, style 1 and outfit 1, matching `guitar.qb.q`.
  `PushGlobalTags`/`PopGlobalTags` are a real per-section stack on `Vm`, so
  song purchases' `progression_push_current`/`progression_pop_current` save
  and restore the tags; after entry `progression_pop_count` is 1.
- **Hub** (`create_store_menu`, 39 elements): its `ms_vmenu` holds the seven
  rows GUITARS, FINISHES, SONGS, CHARACTERS, OUTFITS, STYLES, VIDEOS with the
  script's focus colour, `store_hilite_container` at the script's
  `hilite_pos` bars, the window frame, album/title/price/cash elements and the
  SELECT / BACK / UP/DOWN helper controls. Up/Down move focus with wrap and
  run the rows' focus/unfocus handlers (moving the highlight bar); Enter
  opens the category, Back returns to options.
- **Categories** (`store_start_screen` runs the previous screen's destroy
  script, then the category's create script; Back in a category destroys it
  and rebuilds the hub):
  - **Songs** (`store_songs_menu_holder`): `pad_left` calls `store_songs_right`
    (+1), `pad_right` `store_songs_left` (-1); Up/Down also move. It shows the
    bonus song's artist, title, album art, blurb (after the script's 1.5 s
    fade), price and SOLD state. Buying costs 500, subtracts band cash, sets
    the song's `unlocked` and `bonus_song1_tier1.unlocked` through the
    progression push/pop, updates the price tag to SOLD and records the
    purchase sound.
  - **Videos** (`store_videos_menu_holder`): same movement direction as songs
    (`pad_left` +1, `pad_right` -1), title/artist/blurb/price; buying costs
    1500 and sets the video's `unlocked` tag.
  - **Guitars** (`store_guitar_name_container`): `pad_right`/`pad_down` next,
    `pad_left`/`pad_up` previous; shows name, brand, finish name, blurb and
    price; buying costs the item's price (first guitar 200), credits the
    band, sets `unlocked = 1` and updates the price tag.
  - **Finishes** (`store_guitar_name_container`): same handlers over the
    finish array that `store_prune_guitar_finishes` (a Blood CFunc) filters
    to instruments whose families the player owns (free instruments and
    unlocked bonus guitars/basses); buying costs 500 for the first finish and
    sets its `unlocked` tag.
  - **Characters / Outfits / Styles** (`character_name_text`): the state is
    kept in the text element's `goal_character` tag and the scripts'
    `current_character` monitor; `pad_right`/`down` call `store_next_character`
    and `pad_left`/`up` `store_previous_character`, skipping items with
    `unlocked_for_purchase = 0`. Characters cost per item (first displayed
    10000), buying sets the character's `unlocked`, credits cash and unlocks
    its profile's default instrument (`store_buy_character`); outfits cost
    2000 and styles 250, with styles initially owned every sixth item.
- **Layout**: store screens use the scripts' vmenus. `store_layout_screen`
  runs `layout_menu` and shifts the first row children down half a scaled row
  height (`shift_first_child_half_y`); `Vm.store_shift`/`store_menu` make
  `gh3.qb.update` repeat that layout for the open store screen after scripts
  change text (character/style names, song titles) or scale. The half-row
  shift is an **empirical port adjustment**: `layout_menu` alone puts the
  store rows half a row above the script's `hilite_pos` bars and the PS2
  store capture; with the shift the captured hub and category screens line up
  (title in the name bar, GUITARS on its highlight bar). The exact reason in
  `CBaseMenu::reposition` is not reconciled; other menus keep the unshifted
  layout. `LaunchEvent` now repositions a menu on every event, as
  `CBaseMenu::PassTargetedEvent` 0x1486f8 does.
- **Other commands** (`options_store_cmds.blood`): array helpers
  (`AddArrayElement`, `RemoveArrayElement`, `SetArrayElement`, `ArrayContains`,
  `GetRandomArrayElement`), `mod`, `GetUpperCaseString`, `GetPlatform`,
  `GetRandomValue`, language predicates, `GlobalExists`, `ScriptExists`,
  `CheckSumEquals`, `GetStartTime`, `StringRemove`,
  `AppendSuffixToChecksum`, `GetScreenElementChildren`, `Push/PopGlobalTags`,
  `store_prune_guitar_finishes`; `GetScreenElementProps` now returns `pos`,
  `rot_angle`, `alpha` and `scale`. Scene/pak/audio commands reached by the
  store scripts are **state-only or no-op**: `ViewportExists`/`PrepassViewportExists`
  false, `CompositeObjectExists` false, `GetPakManCurrentName` returns
  `z_soundcheck`, `LoadPak`/`UnLoadPak` report success and run the load
  callback with `result = 0`, camera/light/composite/scene member calls are
  no-ops returning the origin, and sound/stream/achievement calls record
  their names or do nothing.

### Store deviations and what is not done

- **3D store drawn from `band.bin`**: the z_soundcheck shop background, 76
  character variants (112 guitar/bass models in all) and the rotating guitar in
  GUITARS/FINISHES and character in CHARACTERS/OUTFITS/STYLES are drawn behind
  the 2D UI by `port/src/store_draw.blood` (`docs/STORE3D.md`). The entry flags
  `store_view_cam_created = 1`, `store_view_cam_created1 = 1` and
  `isMenuMusicOn = 1` stay set so `create_store_menu` keeps taking its early
  exits (`setup_bg_viewport`, `unload_band`, `PlayIGCCam` and the
  composite-object scripts are not run; the 3D view reads the script globals
  `target_store_camera_prop`, `store_goal_index` and `player1_status`).
  `PlayIGCCam`, `KillCamAnim`, `ccam_domorph`, `CreateCompositeObject`,
  `RotateGuitar`, `store_show_character`/guitar mesh objects and all `obj_*`
  scene member methods remain state-only/no-ops. All 76 character variants and
  their packed idle clips render with 0.2 s clip blending, directional lighting
  from the zone rigs (with the scripts' `EnableLightGroup`/`DisableLightGroup`
  state), bilinear object textures, the killed `Z_SoundCheck_G_RMM_Kill_me`
  mannequin skip, and depth-tested `z3d` price tags; cast shadows, mip
  selection and the original random/tempo idle choice are still missing.
  The same selected tags and GH3G gameplay rigs now drive the chosen character,
  guitar/bass and highway neck in gameplay (`docs/BANDGAME.md`); the store
  category screens still only preview/unlock, and `store_init_tags` seeds the
  profile `current_selected_guitar` tags that gameplay reads.
  (`docs/STORE3D.md` lists the gaps).
- **Band picker and bands**: THE STORE enters through
  `options_choose_band_for_store_fs` / `create_choose_band_menu`; the chosen
  band's `current_band` tag and its `cash` drive the store. New band entry,
  rename, delete confirmation and alerts run their disc scripts
  (`options_band.blood`). Name entry uses the original onscreen character
  cycling with Up/Down/Right/Enter; direct letter typing is not implemented
  (the original keyboard row is not interpreted), and the date falls back to
  "APRIL 1, 2050" because `GetLocalSystemTime` has no clock. The delete
  confirm's per-band progression push/pop is not represented.
- **Menu music, previews and SFX**: six menu-music streams and 11 UI sound
  events are decoded and mixed (`docs/SETTINGSAUDIO.md`), and the volume,
  stereo/mono and music settings change the gains. No song previews are
  streamed for store/song items. Nobody has listened to the output yet; it was
  checked by Node mixer tests and a native harness, not by ear or a real
  browser audio context.
- **Career and save**: the store reads and writes the chosen band's cash and
  item tags shared with the single-player career (`docs/CAREER.md`): playing
  career songs earns cash, sets achievement counters, puts reward instruments
  and boss characters up for sale, and the store debits that cash for
  purchases. `store_ensure_tags` fills only missing tags, so names, cash and
  saves survive the first store entry. Autosave, DATA SAVE / LOAD and settings
  persist in `port/gh3_save.bin` (native) or web localStorage
  (`docs/PERSISTENCE.md`); this is the port's own `GH3S` v1 tag-store file, not
  the PS2 memory-card format. Browser localStorage/audio were only checked by
  Node tests, not interactively in a browser.
- **No pak manager**: `LoadPak`/`UnLoadPak` are no-ops and the 2D art comes
  from `art.bin`; the store's pak audio callbacks do not run.
  `GetNextArrayElement` is unsupported if reached; `ScriptAssert` stops the VM
  with `ERR_UNSUPPORTED`.
- **Fonts**: the store's `fontgrid_title_gh3` is the real packed font; the
  blurb font `text_a5` is not on the disc and falls back to `text_a4`, as the
  original's `missing_font` does.
- **Purchases**: every category's pad_choose runs the real `store_*_buy_*`
  script. With enough cash the script debits the current band's `cash`, sets
  item tags (`unlocked`, sometimes `bonus_song1_tier1`), unlocks the
  character's default instrument, updates the price tag to SOLD and calls the
  achievement check; insufficient cash leaves tags and price unchanged.
  Verified by tests and captured frames, not against a PS2 purchase sequence.

### Shared changes made for the store

- `store_draw.blood` / `store_meta.blood` (generated by `tools/build_band.py`
  with `tools/build_guitars.py`): store 3D reader and scene draw; `band.bin`
  gains the append-only GH3D section (z_soundcheck stage blob, 76 character
  variants with all frontend idle clips, 112 guitars, 16 directional light
  records; `band.bin` 115,359,936 bytes). `qb.blood` adds the store scene
  fields to `Vm` and `global_field`, and records `EnableLightGroup`/
  `DisableLightGroup`; `game.blood`'s `draw_script_sub` calls `storedraw` and
  `menuscript.draw_depth` for `SUB_STORE`. No host changed (the `band` slice
  already carries the data).
- `qb.blood`: `MAX_GLOBALS` 1024, `MAX_TAG_FIELDS` 512, `MAX_DEPTH` 12;
- `qb.blood`: `MAX_GLOBALS` 1024, `MAX_TAG_FIELDS` 1536 (512 before the Enter Cheat bonus codes), `MAX_DEPTH` 12;
  global tag values may be arrays/structs/strings/wstrings/globalrefs;
  `PushedTag` stack (512 saved sections) with `push_global_tags`/
  `pop_global_tags`; runtime-string allocator (`str_buf`/`alloc_rstring`) so
  `FormatText` results survive; `RSTRING` text slots; content equality for
  string checks (`ArrayContains`, `CheckSumEquals`); `change globalname`/
  `newvalue`; recursive struct field lookup, member calls used by the store
  (`getparentid`, array/struct access, `ScriptExists`/`GlobalExists` helpers),
  and CFunc ids 51+ dispatched to `store_command` (`store_prune_guitar_finishes`,
  push/pop tags, array/string/platform/random/language commands, scene/pak/
  audio state-only commands). `launch_event` repositions a menu on every
  event; `update` re-lays the active store menu while `store_shift` is set.
- `screen.blood`: tag values of any component kind; text slots 64 bytes /
  `TEXT_STORE_SIZE` 16384 (long strings as `TEXT_REF`); `internal_just`, `line_spacing`, `allow_expansion`,
  `z3d` (stored on the element and depth-tested in `menuscript.draw_depth`),
  `no_shadow` (recognised; `noshadow` remains ignored as the original does),
  `KIND_WINDOW` default 640×448 box, `layout_menu` auto-sizes on every
  call and sets child just/pos (containers with height get left/top so
  DATA-style labels sit on their rows), `shift_children_y`/
  `shift_first_child_half_y`, textblock height measurement and window clip
  geometry helpers. `layout_menu`'s regular-space mode is still not used by
  any script on this path.
- `menu_script.blood` / `draw.blood`: 79 texture names (36 added for the
  store, album covers, frame/window/price-tag art, `Char_Select_*`); text
  block drawing with word wrap, optional shadow/outline and `internal_just`;
  `Sprite.clip` scissor rectangle, with ancestor `KIND_WINDOW` clipping for
  scrolled store descriptions.
- `menu_game.blood`: `SUB_STORE`, `store_tags`, `store_screen` in `MenuState`.
- `options_sub.blood`: `SUB_STORE` setup, `store_shift`, tag copy and `sub_vm`
  routing to `menu_step_store`; `store_layout_hub` for the hub.
- `tools/build_qb.py`: 73 store scripts and helpers, extra globals (287
  scripts, 591 globals, 1,105,869 bytes).
- `tools/build_art.py`: append-only store art after the existing images and
  fonts: 45 new images (indices 317..361, total 362; indices 0..316 unchanged,
  fonts stay 312..316), from `menuscreens/store/**`, the 24 album covers and
  `Char_Select_Frame_BG`/`Char_Select_Hilite1` from `store_songs_fs.pak.ps2`.

## Preview

```sh
python3 tools/build_qb.py
python3 tools/build_art.py
tools/options_preview.sh              # outlines only
tools/options_preview.sh textured     # the options art and text
sips -s format png tmp/optionspreview/options.bmp --out tmp/optionspreview/options.png
```

The preview runs `gh3.optionsscript.build`, which adds `root_window`, names
the textures art.bin has, and spawns `create_options_menu`. Its report says
`finished true error 0 elements 40 threads 1`, `events 1 last_event 2638198038
target 1420834724` (`focus` on `om_text_1`), and draws:
`sprites 19 texts 17 unseen 0 no texture 0 no font 0`.

The textured frame was looked at (960×540): the full-screen `Venue_BG`
poster-wall backdrop; the paper poster tilted 3° over it with the `OPTIONS`
highlight bar (dark red, 182×38) over the first row; the two `OPTIONS` titles
and all nine menu labels in the `text_a4` fallback; the monster cut-out to its
right, tapes at the bottom-left, top-left (rotated -20°) and right; and at the
bottom three rounded helper pills with **SELECT**, **BACK** and **UP/DOWN**
and their green, red and strum glyphs. `tools/capture.sh -m` in the actual
game shows the same screen (see `docs/MENUFLOW.md` for the captured frames and
navigation).

### Captures (records of this pass)

With the rebuilt native core and `art.bin`, `tools/capture.sh -m` frames were
converted with `sips` and looked at (all under the ignored `tmp/`):

- `tools/capture.sh -m -o ../tmp/cap_lag -f 5,36,52,62,76,150,330,480 -i
  "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,40:DOWN,46:ENTER,54:ENTER,68:ENTER"`:
  frame 36 options with AUDIO highlighted; frame 52 VIDEO settings with
  `Calibrate Lag` focused and `Widescreen` below; frame 62 the real lag
  calibration screen (poster art, paper, instructions, CALIBRATE highlighted,
  RESET, `0 ms`, SELECT/BACK/UP-DOWN pills); frame 76 the countdown `3` on the
  target; frame 150 the countdown `GO!`/circles setup; frames 330 and 480
  moving note circles and the purple target while `STRUM` is the only helper.
  The countdown circle itself is the missing `Song_Summary_Circle_2p` sprite;
  the visible purple ring is `Options_Calibrate_Target` and the `3` text is
  `cl_countdown_text`.
- `tools/capture.sh -m -o ../tmp/cap_whammy -f 5,58,80,110 -i
  "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,40:DOWN,44:DOWN,50:ENTER,60:DOWN,64:DOWN,70:ENTER,100:DOWN*12"`:
  frame 58 CONTROLLER with P1 Lefty Flip highlighted and Calibrate Whammy
  visible as a focusable row; frame 80 the whammy screen at rest (poster 1,
  resting message, SELECT/BACK); frame 110 while DOWN is held (resting message
  hidden and the poster morphed toward poster 2).
- `tools/capture.sh -m -o ../tmp/cap_star -f 5,58,80,108 -i
  "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,40:DOWN,44:DOWN,50:ENTER,60:DOWN,64:DOWN,70:RIGHT,100:UP*12"`:
  frame 80 the star-power trigger screen at rest (poster background, prompt,
  no POW); frame 108 with UP held shows the script's `spc_pow` / POW graphic
  and the rotated background lines.
- `tools/capture.sh -m -o ../tmp/cap_cheats -f 5,78,90,104,140,170 -i
  "10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,40:DOWN,44:DOWN,48:DOWN,52:DOWN,56:DOWN,60:DOWN,64:DOWN,68:DOWN,74:ENTER,86:UP,92:ENTER"`:
  frame 78 CHEATS with seven `locked`
  rows and `enter cheat`; frame 90 `enter cheat` focused with the wider
  highlight; frame 104 the Enter Cheat zoom after the menu container was
  destroyed (`FINISH ENTERING CHEAT` / `UP/DOWN TO STRUM` helpers, guitar
  sliding in from the right); frame 140 the guitar at x 140 and the five
  pressed-note sprites created by `cheats_watch_buttons`. The warning/
  unlocked state cannot be captured with `tools/capture.c` because its key
  map has no fret keys; tests cover that state and its drawing counts.

## Tests

`blood check` and `BLOOD_NO_VERDICT_CACHE=1 blood test`: **129 tests, all
pass** (118 before the sub-screen tests, 125 before the videos tests). `port/src/options_script_tests.blood` covers:
`blood check` and `BLOOD_NO_VERDICT_CACHE=1 blood test`: **128 tests, all
pass** (118 before the sub-screen tests; 125 before TOP ROCKERS).
`port/src/options_rockers_tests.blood` covers TOP ROCKERS: the options config
(Down x7, Enter), the 38-element tree and its positions/colours/texts
(poster, title, song line `WELCOME TO THE JUNGLE... EASY`, tapes, five rows
with the comma scores and default names, continue button/text, BACK helper),
the seeded tags for all four difficulties, `game_mode = p1_quickplay`, focus
on `continue_text`, Back to options with its focus intact, re-entry without
tag duplication and drawing with a white atlas (`no_font 0`, `no_texture 0`,
12 sprites, 19 texts, 2 empty continue texts unseen).
`port/src/options_script_tests.blood` covers:
`blood check` and `BLOOD_NO_VERDICT_CACHE=1 blood test`: **130 tests, all
pass** (118 before the sub-screen tests; 125 before the cheats tests).
`port/src/options_script_tests.blood` covers:
`blood check` and `BLOOD_NO_VERDICT_CACHE=1 blood test`: **129 tests, all
pass** (125 before the MANAGE BAND tests). `port/src/options_script_tests.blood` covers:
`blood check` and `BLOOD_NO_VERDICT_CACHE=1 blood test`: **155 tests, all
pass** (134 store UI tests and 5 store 3D tests in `store_draw_tests.blood`;
run `python3 tools/build_band.py` first so `assets/band.bin` has the GH3D
section; docs/STORE3D.md lists the 3D tests and captures). `port/src/options_script_tests.blood` covers:
`blood check` and `BLOOD_NO_VERDICT_CACHE=1 blood test`: **163 tests, all
pass**. The options/sub-screen tests are:

- `port/src/options_script_tests.blood`: `create_options_menu` from
  `assets/qb.bin`, its 40 elements, globals, focus/anim_float and drawing.
- `port/src/menu_game_tests.blood`: entering options in `options_vm`, focus
  changes/highlight/colours, sub-screen entry vs hints, Back preserving the
  main menu, and `anim_float`.
- `port/src/options_sub_tests.blood`: AUDIO, VIDEO, CONTROLLER, DATA and the
  wired category matrix, focus/colours/tags/persistence and drawing with a
  white atlas. (VIDEO now opens the calibration screen; CONTROLLER's whammy
  row is focusable and opens calibration; the remaining rows behave as
  before.)
- `port/src/options_videos_tests.blood`: VIDEOS tags, 59 elements, scrolling,
  locked rows, credits/movie entry, pause/resume/skip, tag sync and drawing.
- `port/src/movie_tests.blood`: movie metadata and State clock/pause/seek/kill/
  preload, and the credits screen building and drawing with a white atlas.
- `port/src/options_band_tests.blood`: MANAGE BAND choose/manage screens,
  seeded band tags, focus/bars/hints, Back and drawing.
- `port/src/options_rockers_tests.blood`: TOP ROCKERS tags/screen/focus/Back
  and drawing.
- `port/src/options_store_tests.blood`: store hub and all seven categories,
  input, buying/cash/tags/SOLD, progression push/pop and drawing.
- `port/src/options_calib_tests.blood` (new): VIDEO Calibrate Lag opens the
  disc screen, the three focus rows and manual adjustment/reset/Back; starting
  the circles leaves `cl_vmenu` and keeps the VM alive; a full run hits three
  circles about 100 ms late, runs `finish_up_calibration`, checks the stored
  median and tag, 30-frame recreate, dirty flag and label text, then Back to
  VIDEO and tag sync to the main VM; whammy calibration opens from the made-
  focusable row, reads rest/DOWN axis values, poster alpha/message, samples
  the tag and returns to CONTROLLER; star-power calibration opens by Right on
  the whammy row, measures rest/UP tilt, shows `spc_pow` at the stored
  threshold, rotates the BG lines/planes, samples the tag and returns; all
  three draw with a white atlas (`no_font 0`, `no_texture 0`; the initial lag
  menu has no `Song_Summary_Circle_2p` because it is only created after
  starting circles).
- `port/src/options_cheats_tests.blood`: build/focus/locked rows, all toggles
  and warning visibility, Enter Cheat layout/zoom/Back, the real disc No Fail
  strum code (wrong pattern ignored, 13 patterns unlock, tag/global 2, award
  text, START rebuild, toggle ON/OFF and warning), `Unlock` and
  `UnlockAllEverything` bonus codes (tags >10 and 1,115, awards, tag sync),
  `CheatState` reads and gameplay helper values (hit windows, Hyperspeed
  factors, Large Gems gem/sustain scales, Performance Mode whammy glow),
  lag-calibration tag helper and drawing counts for locked/visible warning.
- `port/src/play.blood` new tests: Easy Expert/Precision hit windows on early
  and late edges, No Fail keeping health and preventing failure, and lag
  offset shifting the judging clock.
- `port/src/qb_tests.blood`, `hud_script_tests.blood` and the remaining
  tests cover the VM/command changes and the rest of the port.

## Not done and unverified

- **Controller axes**: both hosts read a standard gamepad's analog axes
  (right stick X or triggers for whammy, right stick Y pushed up for
  star-power tilt; 12 % deadzone) and pass them as `whammy`/`tilt` through
  `gh_tick` to `GuitarGetAnalogueInfo`, the calibration screens and gameplay;
  keyboard fallbacks remain (DOWN whammies, UP/STAR tilts). No gyro or
  accelerometer is used: the web Gamepad API exposes no motion sensor, and an
  SDL sensor path was not tested on hardware. No physical pad or guitar
  controller was available, so real axis ranges, polarity and rest values
  are unverified; the mapping uses the documented rubber-band endpoints
  (`rightx` -0.76..+0.24, `righty` +1..-1). PS2-style USB adapters that do
  not report SDL/Gamepad standard mapping are accepted with the standard
  layout indices on a documented guess: in the browser, mapping `""` pads
  with 4 axes and 16 buttons, and in native, the first non-SDL-GameController
  joystick (axes 2/3 right stick, buttons 0..15, triggers 6/7 binary).
  Guitar-named pads set `INPUT_GUITAR` so `IsGuitarController` answers true
  for controller 0/1 (ordinary pads stay false, so the lag screen's
  accept/x path and normal menu buttons are unchanged). The whammy row is
  still force-made focusable and the star-power screen is reached by Right on
  that row (port addition; the bytecode has no menu row for it).
- **Calibration art and audio**: `Song_Summary_Circle_2p` is now packed in
  `art.bin` (constant `SONG_SUMMARY_CIRCLE_2P`, index 386; 387 images) and
  mapped in `menu_script.blood`; the calibration screens' ping/hit sounds are
  state-only (`SoundEventFast`), not mixed.
- **Enter Cheat in captures**: `tools/capture.c` has no A/S/D/F/G/Shift/X
  keys, so scripted captures show the zoomed Enter Cheat screen but cannot
  hold frets to complete a code; the app/browser key maps have them, and tests
  drive the same `input_bits` and pattern arrays. No hardware guitar strum
  timing was measured. Hyperspeed unlock shows the script's `hyperspeed : ON,
  2` quirk until cycled; all seven codes were verified by the disc's pattern
  arrays in tests (No Fail end-to-end, bonus codes end-to-end), not each by a
  capture.
- **Gameplay cheats**: single-player career keeps the existing No Fail
  behavior, co-op career bypasses No Fail in `CrowdDecrease`, and battle is
  not ported; the port
  applies the quickplay early return. Air Guitar has no band instrument mesh
  to hide yet, so only `CheatState.air_guitar` is exposed; Performance Mode
  suppresses the ported HUD slide, star-ready callout and streak message
  (other original effects live in unported HUD/intro scripts). Large Gems
  scales gems and sustains through `highway` helpers; Hyperspeed changes the
  port's highway travel time; Easy Expert/Precision change `Play` hit windows
  and lag calibration shifts `input_offset_ms`. The original note/gem scripts
  are not the port's gameplay implementation; values were read from the script
  and decompiled constants. No PS2 footage comparison exists for these
  effects.
- **Options flow manager**: `ui_flow_manager_respond_to_action`,
  `menu_flow_go_back` and the `destroy_*` options scripts are mostly not run in
  their original flow; the port spawns the disc create/destroy scripts directly
  and copies tags between VMs. VIDEO/CONTROLLER/calibration Back rebuilds the
  parent rather than replaying the original transitions;
  `options_select_manage_band` and `destroy_options_menu` are compiled but not
  run; leaving options drops the built VM state and re-entry rebuilds it.
  `SetScreen`, `SetStereoSound`, `SetProgressive` and `SetScreenElementLock`
  record state that the settings reader applies to audio/widescreen; there is
  no real TV mode switch.
- **SAVE / LOAD and VIDEOS**: SAVE/LOAD now write/read the port's own save
  (`docs/PERSISTENCE.md`), not a PS2 memory card, and `career.after_load` is
  the reload hook. The original PS2 dialog scripts display CHECKING.../SAVING...
  (or LOADING...)/SAVE SUCCESSFUL (or LOAD SUCCESSFUL), and the ERROR screen
  with RETRY/CONTINUE/CANCEL plus SELECT/UP-DOWN helper pills, in a dedicated
  dialog VM (`save_dialog.blood`); the 2000/3000/3300/1000 ms timings and
  `^` highlight marker stripping are documented in `docs/PERSISTENCE.md`.
  VIDEOS plays the transcoded movies (`tools/build_movies.py`)
  and opens the real credits screen; locked videos do nothing. The movie
  assets and audio sync are described in `docs/MOVIES.md` (the generated media
  is not committed; without it the movies run black/silent).
- **Tags and seeds**: the tag store is per VM and copied main <-> sub
  (`options_sub.blood`), not process-global like the original. The first menu
  create seeds user options, store tags, band names, Progression and default
  character params; other `setup_globaltags` sections are not seeded. Video
  unlock tags therefore come from saves/store/career progress.
- **Fonts**: `text_a3`, `text_a10_Large`, `text_a5`, `text_A11_Large` and
  `text_a6` are not on the disc; all use the original missing-font `text_a4`
  fallback (`normalize_font`). `fit_text_in_rectangle` shrink branches for
  those fonts are therefore not exercised.
- **Store and 3D gaps**: see [Store deviations and what is not done](#store-deviations-and-what-is-not-done)
  and `docs/STORE3D.md`: all 76 variants and idle clips render with 0.2 s clip
  blending, directional light rigs/light groups, bilinear object textures and
  depth-tested z3d tags, but cast shadows, mip selection, the original random
  idle choice, material colours/specular and menu music previews for items
  remain missing, and no PS2 footage comparison was made.
- **Career gaps**: career, co-op career (including choose-part, character/hub/
  outfit/guitar/bass, venue, detailed stats, unlock/sponsor, autosave shell
  and co-op pause/options/warnings) and the reward/newspaper screens run the
  disc scripts through the flow VMs (`docs/CAREER.md`, `docs/GAMEPLAY.md`);
  career boss battles include cards, attacks, Death Drain and the two-stage
  devil finish; remaining gaps are the band-name entry path, practice/tutorial
  setup, co-op select-controller/video/controller settings states, the 3D
  character preview models on the 2D career screens, some mapped gameplay
  transitions and the PS2 memory-card format in the hosts (codec in
  `docs/PERSISTENCE.md`).
- **Manage-band geometry**: the manage-band label container sits 68 units
  above the highlight bar's hardcoded positions; the original's
  scroll-container update (`CBaseScrollingMenu::update`) is not run, and no
  PS2 footage was checked for this or other screens. The newer band screens
  are drawn with the original textures but are not compared with PS2 footage.
- **Sound and real browser**: menu music and UI SFX are mixed and tested by
  Node and a native harness, but not heard by ear and not yet checked in a
  real browser; no screenshot-to-PS2 comparison was made for the options,
  store, calibration or cheat screens.
- **Runtime limits**: `GetNextArrayElement` can error if reached; the 11
  commands listed under [What runs](#what-runs) error if reached. Runtime
  strings are 208 bytes × 160 slots per VM; `FormatText` refuses
  name/struct/array values. `gettags`'s `structure` parameter and other Obj
  tag member functions are not ported beyond what these menus call.
- **Memory**: `MenuState` holds three VMs; the global tag store has 1,536
  fields and `Screen` has 128 elements; `gh_size()` was reported around
  6.0-6.2 MiB in the individual passes. No browser profiling was done for
  calibration/cheat screens.

## Band management and the store band picker

The band flows after MANAGE BAND and THE STORE run the disc's own scripts.
`port/src/options_band.blood` owns the flows, `port/src/options_sub.blood`
builds the screens in `MenuState.sub_vm`, and `port/src/game.blood` maps the
step codes to the next screen.

### Scripts compiled and run

Added roots in `tools/build_qb.py` (322 -> 356 scripts, 1,167,336 ->
1,196,507 bytes of `qb.bin`):

- band name entry: `create_enter_band_name_menu`,
  `destroy_enter_band_name_menu`, `enter_band_name_reset_variables`,
  `enter_band_name_reset_user_control_helpers`, `blinker`,
  `enter_band_name_change_character`, `change_character_up`,
  `change_character_down`, `band_advance_pointer`, `band_retreat_pointer`,
  `confirm_band_name`, `enter_band_name_remove_focus`,
  `enter_band_name_refocus`, `ebn_take_away_blinker`, `ebn_put_back_blinker`,
  `menu_ebn_get_band_name_text`, `menu_ebn_refresh_band_name`,
  `menu_ebn_update_marker` (plus `fastscreenelementpos`, already compiled);
- delete confirm and alert popup: `create_confirm_band_delete_menu`,
  `destroy_confirm_band_delete_menu`,
  `create_confirm_band_delete_warning_text`,
  `create_confirm_band_delete_warning_menu_options`,
  `menu_confirm_band_delete_highlight_no`,
  `menu_confirm_band_delete_highlight_yes`,
  `menu_confirm_band_delete_select_no`, `menu_confirm_band_delete_select_yes`,
  `create_alert_popup`, `destroy_alert_popup`;
- store picker hooks: `set_store_came_from_options`, `get_current_band_info`.

`create_enter_band_name_menu` runs at entry: `NetSessionFunc {func =
stats_init}`, `GetLocalSystemTime`, the ticket elements, two `blinker`
threads on `ebn_marker` and `band_name_entry_char`, `RunScriptOnScreenElement`,
`LaunchEvent focus ebn_marker`, `menu_ebn_update_marker` and the four helper
pills (NEXT, BACK, UP/DOWN, ACCEPT). `confirm_band_name` validates the name
(not empty/all spaces, unique among the other slots read from the
`band<I>_info_p1_career.name` tags), trims trailing spaces, writes
`name` (a run-time string copied into the tag store) and `band_unique_id`
(a NAME checksum of `band%i_info_%g_%d` with the start time) via
`SetGlobalTags`. On an invalid or duplicate name it plays
`Menu_Warning_SFX`, resets the variables, and `create_alert_popup` shows the
message with its `Autosave_Poster` frame; accept runs
`destroy_alert_popup` (pad_choose on `ap_popup_vmenu`), which restores the
name screen's helpers.

`create_confirm_band_delete_menu` builds the pause-menu frame, the
`Dialog_*` sprites, the `WARNING` text and the three-line text block (an
array of strings joined with newlines into `Screen.block_text`), and NO/YES
rows whose focus handlers move the `hi_left`/`hi_right` joiners. YES runs the
disc's `menu_confirm_band_delete_select_yes`: it pushes/pops the band tags
for both careers and all four difficulties and resets
`band<N>_info_p1_career` and `band<N>_info_p2_career` to `$default_bandtags`
(name '', cash 0, first_play 1, band_unique_id non_existent_checksum,
hendrix achievements -1, ...). NO and Back return to the manage band screen.

Each band screen sets `menu_flow_locked = 1` in `sub_vm`, so the scripts'
`ui_flow_manager_respond_to_action` calls return at their first check and
`options_band.blood` maps the action to a `SUB_STEP_*` constant that
`game.blood` turns into the next `menu_enter_sub` call (the flow-manager
create/destroy functions are still not run).

### Lifecycle and tags

- `seed_band_tags` seeds the `name` tag (empty string) for
  `band1..band6_info_p1_career` and `_p2_career`, the `Progression`
  current_band/current_difficulty/current_gamemode tags and the
  `player1/2_character_params` defaults (axel, default guitar, style 1,
  outfit 1). The rest of `default_bandtags` is not seeded: the store fills
  cash/first_play and the delete confirm writes the full default struct when
  it deletes a band. Seeding is missing-only.
- `store_init_tags` now fills only missing tags as well, so opening THE
  STORE after naming bands no longer clears their names or cash; purchased
  item tags and achievement counters are still seeded on the first store
  entry.
- Global tags live per `Vm`. `options_sub.blood` copies them main <-> sub on
  every sub-screen update, before an old sub-screen is replaced by
  `menu_enter_sub`, and on exit. `RSTRING` tag values (band names) are
  re-interned into the destination VM's string table by `copy_tag_store`.
  `SetGlobalTags` now accepts `RSTRING` values.
- `push_global_tags` saves no entry for a section with no tags (its pop
  clears nothing); the delete script's push/pop of the per-band song tiers
  therefore fits the 512-entry stack without growing `Vm`. Per-band song
  progress itself is not modelled yet; another agent's save code can use the
  same global tags.

### Screen flow and input

- MANAGE BAND (options row 3) opens `create_choose_band_menu` (mode MANAGE,
  `options_for_manage_band = 1`). Empty slot (name tag empty) -> band name
  entry (new band, mode MANAGE); accept confirms and returns to choose band
  (`options_choose_band_fs`), where the slot now shows the name and is
  selectable. Existing name -> manage band. Rename ->
  `create_enter_band_name_menu` (mode RENAME); **the original
  `create_enter_band_name_menu` calls `enter_band_name_reset_variables` and
  has no prefill for Rename**, so the port's Rename entry also starts empty
  (not invented). Confirm returns to manage band; Back at pointer 0 returns
  to manage band (after the script sets `ebn_transitioning_back`).
  Delete -> `create_confirm_band_delete_menu`; YES resets the slot and
  returns to choose band; NO/Back returns to manage band. Back from manage
  returns to choose band; Back from choose returns to options with its row 3
  focus intact.
- THE STORE (options row 6) opens `create_choose_band_menu` first
  (`store_picker_enter`, mode STORE, `options_for_manage_band = 0`,
  `store_picker_enter` is what `game.blood` calls instead of
  `menu_enter_sub(SUB_STORE)`). Back from this picker returns to options.
  Picking an existing named band sets `current_band` and opens the store
  (the `SUB_STORE` entry performs the `set_store_came_from_options` effects:
  `game_mode = p1_career`, `store_came_from = options`,
  `progression_pop_current`). Picking an empty slot opens band name entry
  (mode STORE, `options_for_manage_band = 0`); confirm -> store. Back from
  the store hub returns to the picker when entered through it
  (`store_from_picker`), as `go_back_to_where_you_came_from` says; a direct
  `menu_enter_sub(SUB_STORE)` (tests) still returns to options.
- Store screens use `$current_band` through `get_current_band_info`, so
  `store_update_band_cash` displays the chosen band's cash and every buy
  handler deducts from `band<N>_info_p1_career.cash`. `menu_enter_sub`
  writes `current_band` into both VMs. A unit test chooses band 2 with cash
  1000, checks the hub shows `$1,000`, buys a $500 song, and checks band 2's
  cash is 500 while band 1's stays 7777, synced back to the main VM.
- Enter band name input (CONTRACT bits: Up 9, Down 10, Right 12, Accept 13,
  Back 14, Start 8): Up/Down launch `pad_up`/`pad_down` on `ebn_marker`
  with a `{device_num = 0}` data struct so `enter_band_name_change_character`
  cycles `default_band_characters` (device 0 is not a guitar controller, so
  Up/Down are not swapped). The original binds green/`pad_choose` to NEXT
  (`band_advance_pointer`) and Start/`pad_start` to ACCEPT
  (`confirm_band_name`). Keyboard hosts send accept (13) for Enter/Space
  and have no key that sends start (8) alone, so the port maps
  **Accept (13) or Start (8, without Back) -> `pad_start` (confirm)** and
  **Right (12) -> `pad_choose` (NEXT: commits the flashing character,
  advances the pointer)**. Back (14) -> `pad_back` (removes the last
  character; at pointer 0 it leaves to the previous screen). On the alert
  popup, accept runs `pad_choose` on `ap_popup_vmenu`. Left is unused. This
  is a documented input deviation from the original green/Start split; the
  helpers still read NEXT / BACK / UP-DOWN / ACCEPT. The script's own check
  `(new_band_index + 1) < max_band_characters (19)` means 18 characters can
  be committed and the blinker is hidden at index 18; Back restores it.
  Direct letter typing (a host text hook) is not implemented: a keyboard
  host would need a key for input bit 8 (Start) or a host text-entry event
  to use the original mapping; the hosts were not changed.

### Engine additions

- `GetTrueStartTime` (`CFuncs::ScriptGetTrueStartTime` 0x2609e0): sets
  `starttime` to `Vm.game_ms` (the port's game clock, for `Tmr::GetTime`).
- `StringRemoveTrailingWhitespace` (`CFuncs::ScriptStringRemoveTrailingWhitespace`
  0x25bb78): strips trailing 0x20 spaces of `string` into `new_string`; false
  if `string` is not a string. (Only the space byte, as the code checks
  0x20.)
- `CasttoInteger` (`CFuncs::ScriptCastToInteger` 0x256c78): truncates the
  float local named by its bare name argument to an int in place.
- `GetLocalSystemTime` (`CFuncs::ScriptGetLocalSystemTime` 0x260bd0): builds
  `localsystemtime` { minute, year, second, month, dayofweek, dayofmonth,
  hour, millisecond }. **Deviation/guess**: the game core has no host wall
  clock (the hosts pass no wall time and the browser build has no clock
  service), so this follows the disc's own no-clock fallback branch
  (`Nx::CEngine::sGetLocalSystemTime` 0x1825c8: year 2050 and `Mth::Rnd`
  0x10c050 for the other fields), keeping month in 0..11 (the CFunc's own
  -1 from the 1-based RTC month) and day in 1..28 and leaving dayofweek 0
  (unused). Captures show e.g. "APRIL 1, 2050".
- `NetSessionFunc`: state only; records the `func` name in
  `Vm.last_net_func` and returns true (no network layer; only
  `stats_init` is called here).
- `printscriptinfo` (`CFuncs::ScriptPrintScriptInfo` 0x259800): returns true
  (the original also prints a debug line; no console here).
- `Screen.block_text` (256 bytes) and `TEXT_BLOCK`: a text block whose `text`
  is an array of strings is joined with `\n` there (one at a time; only the
  delete warning uses it; per-element slots stay 64 bytes).
- Drawing order (`menu_script.blood`'s `order`): at equal `z_priority`
  sprites are drawn before text. This puts the manage band name above the
  dark underline sprite created after it at the same z 3. **The original's
  tie-break at equal z was not read from the executable**; the rule is a
  guess needed to make the name visible.
- New art appended after all earlier entries (indices 379..385, 386 images
  in all): `BAND_NAME_UNDERLINE`, `AUTOSAVE_POSTER`, `AUTOSAVE_UNDERLINE`,
  `DIALOG_MENU_BG`, `DIALOG_TITLE_BG`, `DIALOG_FRAME_JOINER`,
  `DIALOG_MENU_HILIGHT`. `menu_script.blood` maps the script names
  `band_name_underline`, `Autosave_Poster`, `Autosave_Underline`, `Dialog_BG`,
  `Dialog_Title_BG`, `Dialog_Frame_Joiner`, `Dialog_Highlight` and
  `GH3_Pause_Frame_01/02` (already packed as `MENU_PAUSE_FRAME_1/2`).
  Existing image and font indices are unchanged.

### Tests and captures

`port/src/options_band_tests.blood` (10 tests, 6 new) covers: seeded names and
keys; choose band; manage band; drawing; new band name entry (element tree,
`NetSessionFunc` record, character cycling/wrap, commit, refresh, retreat,
confirm, `name`/`band_unique_id` tags, RSTRING tag sync, rebuilt choose
band); Start confirm; empty and duplicate alerts and `destroy_alert_popup`
and Back; Rename (starts empty, empty confirm shows the alert not success,
confirm replaces the name, Back to manage); Delete confirm (pause frame,
NO/YES rows, highlight joiners, 3-line text block content 144 bytes, NO
leaves tags, YES resets both careers to `default_bandtags` including cash,
first_play, band_unique_id and hendrix achievement, back to a reset choose
band); the store picker (Back to options, existing band 2 with cash
`$1,000`, buy song deducts only band 2, hub Back to picker, New Band entry
and confirm into store with band 3, names kept through `store_init_tags`);
and drawing both new screens with a white atlas (no missing font/texture).

`BLOOD_NO_VERDICT_CACHE=1 blood test`: 190 tests, all pass.
`tools/capture.sh -m` frames looked at (PNG) with the real `art.bin`:
- MANAGE BAND flow: options (5 Downs, Enter), choose band, New Band entry
  (Up/Right typing) showing the ticket, "ENTER BAND NAME", date "APRIL 1,
  2050", sponsor vault logo, character graphic, blinking 'A' and the four
  helper pills; choose band after confirm showing `BB`; manage band showing
  `''BB''` above the dark bar and RENAME/DELETE rows; rename entry empty;
  manage band showing `''C''`; delete confirm popup with the `Dialog_*`
  frame, WARNING and all three wrapped lines and NO/YES; choose band after
  YES showing `- NEW BAND -` again. Input sequence used:
  `10,14,18,22,26:DOWN; 30:ENTER; 40,44,48:DOWN; 52:ENTER; 64:ENTER;
  80:UP; 86:RIGHT; 92:UP; 98:RIGHT; 106:ENTER; 120:ENTER; 134:ENTER;
  146:UP; 150:UP; 156:RIGHT; 162:ENTER; 176:DOWN; 182:ENTER; 194:DOWN;
  202:ENTER`.
- THE STORE picker: THE STORE Enter opens the choose band screen; New Band
  enters the band name screen in store mode (typed `B`); confirm opens the
  store hub (`$0`, GUITARS focused); Escape from the hub returns to the
  picker now showing `B`; Escape from the picker returns to options with THE
  STORE focused. Input: `10..26:DOWN; 30:ENTER; 40..60:DOWN; 66:ENTER;
  80:ENTER; 92:UP; 98:RIGHT; 104:ENTER; 120:ESC; 136:ESC`.
- The screens were not compared with PS2 footage; the `text_a3`/
  `text_a10_Large` fallback to `text_a4` and the fallback date are as above.
  audio output changes. Store 3D viewport/menu music/band picker and
  career/save persistence remain undone (see [Store sub-screen](#store-sub-screen)).
  Band New/Rename/Delete and SAVE/LOAD still show the hint. VIDEOS' credits
  and movie playback run (`docs/MOVIES.md`); the later band screen notes are
  historical.
- **Store/other pre-existing limits**: menu music, previews, persistence and
  some store/career integration are not done; single-player and co-op career
  progression/cash are in `docs/CAREER.md`; the store buys and writes tags
  for the session. `GetNextArrayElement` can error if reached;
  the 11 blob commands listed under [What runs](#what-runs) error if reached.
  `fit_text_in_rectangle` is evaluated with the fallback `text_a4` metrics
  (no `text_a5`/`text_A11_Large`/`text_a3`/`text_a6` fonts on the disc).
  Runtime strings are 208 bytes × 160 slots per VM; longer formatted strings
  fail `ERR_FULL`, and `FormatText` refuses name/struct/array values.
  `gettags`'s `structure` parameter and other Obj tag member functions are
  not ported. Manage-band label/bar geometry is untuned and no PS2 footage was
  compared for any screen. Sound events are recorded (`last_sound`, etc.) but
  no audio was heard; a host with ears still needs to check calibration pings,
  cheat notes and menu sounds.
- **Memory**: `MenuState` holds three VMs and grew with the 1,536-field tag
  store and 208-byte runtime string slots; `gh_size()` is 6,173,720 bytes
  (5.89 MiB) with three VMs in `Game`, and `Screen` has 128 elements. Tests
  keep one `MenuState` per test function because two exceed the native test
  stack. No profiling was done in the browser for calibration/cheat screens.


## Quickplay TOP ROCKERS note (2026-12-31)

The `menu_tr_*` initials scripts described above are now compiled and run by
the main-menu QUICKPLAY new-score TOP ROCKERS flow (`docs/QUICKPLAY.md`).
The options TOP ROCKERS row still opens only the `for_options = 1` view.
