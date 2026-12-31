# Saves and persistent settings

The port keeps the main menu VM's **global tag store** across restarts in both hosts: native writes
`port/gh3_save.bin` (run the game from `port/`), the browser writes `localStorage["gh3-save"]`. The store is the same
one the original engine keeps in `GuitarFuncs::sGlobalTags` (`GuitarFuncs::ScriptGetGlobalTags` 0x2bd620,
`ScriptSetGlobalTags` 0x2bd430): flat `(section, key) -> value` fields with no hash buckets.

The format is a **port format**, not a PS2 memory-card file. The PS2 progress file format has also been decoded
from the executable (header, CRCs and the two `Script::WriteToBuffer` CStruct blocks); `port/src/ps2save.blood`
(`gh3.ps2save`) is a faithful reader/writer for it and `port/src/ps2save_tests.blood` tests it. The hosts still use
the port format; there is no PS2 card folder/icon writer or host import/export UI. See
[PS2 progress file](#ps2-progress-file-decoded) below and [`CAMPAIGN.md`](CAMPAIGN.md#ps2-save-file). Version 1
and the port CRC are not the PS2 header.

The port save code is `port/src/save.blood` (`gh3.save`) and the PS2 memory-card dialog state
machine is `port/src/save_dialog.blood` (same `gh3.save` namespace), wired in
`port/src/game.blood`, `port/native/main.c`, `port/native/capture.c` and `port/web/main.js`.
Tests are `port/src/save_tests.blood`.

## What is saved

Every field currently in the main VM's `global_tags` store is serialized (`vm.global_tags[0..tag_count)`):

- `user_options`: volumes, stereo, widescreen, lefty flips, lag calibration, whammy/star-power resting positions,
  gamma, online options, autosave, all `unlock_Cheat_*` tags, etc. (whatever `setup_user_option_tags` and the options
  screens put there);
- store item tags (`<store item id>.unlocked`, `unlocked_for_purchase`), `achievement_info` counters, the five
  `band1..5_info_p1_career` (and `p2_career`) sections including `cash`, `name`, `first_play`, and
  `player1/2_character_params` (`character_id`, `instrument_id`, `style`, `outfit`);
- `Progression` tags (`current_band`, `current_difficulty`, `current_gamemode`) and any top-score / song / venue /
  training / video-unlock tags that exist in the store (for example TOP ROCKERS' seeded score tags);
- calibration tags (`lag_calibration`, whammy/star-power positions).

The save is a snapshot of what exists at that moment. The full career progression rules are not implemented yet, so
only the progression tags actually present are saved. Cheat **unlock** tags are tags and are saved; the cheat
ON/OFF flags (`Cheat_NoFail`, `Cheat_AirGuitar`, ...) are script globals, not tags, and are not persisted. Store
item tags only exist after `store_init_tags` has run (entering THE STORE once); a save made before that has only the
boot tags. After loading any save the host calls `gh3.qb.menu_after_load`, which runs `store_init_tags` in
fill-missing mode (existing tags win, so loaded purchases/cash/progress are never overwritten) and then
`career.after_load` / `coopcareer.after_load` / `quickplay.ensure_tags`. It marks `store_tags = true`, so a save
from an older build that lacks newer defaults, such as the per-profile `character_*_player_*_guitar_tags`
`current_outfit`/`current_style` fields, is migrated on load instead of leaving the career character screens in a
broken state.

## Format (version 1)

Little endian. Header 32 bytes:

| Offset | | |
|---|---|---|
| 0 | `u8[4]` | `"GH3S"` |
| 4 | `u32` | version = 1 |
| 8 | `u32` | tag count (at most 2048, the VM's `global_tags` capacity) |
| 12 | `u32` | payload length in bytes |
| 16 | `u32` | CRC-32 of the payload (polynomial `0xEDB88320`, start `0xFFFFFFFF`, final xor `0xFFFFFFFF`; zlib/IEEE) |
| 20 | `u32` | 0 |
| 24 | `u32` | 0 |
| 28 | `u32` | 0 |

Payload: `tag count` records, each:

| Offset | | |
|---|---|---|
| 0 | `u32` | section QbKey |
| 4 | `u32` | key QbKey |
| 8 | `u32` | kind (`Value.kind` of `qb.blood`, normalized) |
| 12 | `u32` | `a` (length for kind 4; raw value word otherwise) |
| 16 | `u32` | `b` (raw value word; 0 for kind 4) |
| 20 | | for kind 4: `a` bytes, then zero padding to a 4-byte boundary |

Kinds:

| Kind | Value | On disk |
|---|---|---|
| 0 | NONE | `a`, `b` |
| 1 | INT | `a` (sign bit pattern), `b` |
| 2 | FLOAT | `a` (f32 bits), `b` |
| 3 | NAME | `a` (QbKey), `b` |
| 4 | STRING or RSTRING | `a` = byte length, bytes, pad to 4 |
| 5 | PAIR | `a` = x f32 bits, `b` = y f32 bits |
| 9 | WSTRING | `a` = offset into the qb.bin string table, `b` = UTF-16 byte length (raw; no current tag uses WSTRING and it is tied to the same qb.bin) |
| 10 | GLOBALREF | `a` = global QbKey, `b` |

Complex values (STRUCT, ARRAY, VECTOR) are refused: `gh_save_size`/`gh_save_write` return 0 rather than drop them;
current game tags are all scalars or strings.

A saved string is resolved on load with `gh3.qb.string_const` against the qb.bin string table; if it is a runtime
string (e.g. a band name typed by the player) not present as a constant, it is copied into a main-VM runtime-string
slot (`alloc_rstring`, up to 128 bytes; the VM has 160 slots, so a save with more than 160 new strings cannot be
loaded and returns `UNSUPPORTED`). Loading validates magic, version, CRC, record bounds, kinds, string length
(<= 1024) and tag count (at most 2048) before clearing the store; a malformed file leaves the current tags untouched. Loading
**replaces** the tag store with the saved set (the boot defaults are in every save, so a load really returns to the
saved state and removes tags added later).

## Host exports

All in `port/src/game.blood`, signatures follow the other slice exports (`const uint8_t *ptr, size_t len`):

| Export | |
|---|---|
| `gh_save_size(g) -> u32` | bytes `gh_save_write` needs (0 when the main menu VM is not built or a tag is unsupported) |
| `gh_save_write(g, qb, qb_len, out, out_len) -> u32` | serializes the main VM tags into `out`; returns bytes written or 0 |
| `gh_save_restore(g, qb, qb_len, data, data_len) -> u32` | returns `OK` (0), `BAD_FORMAT` (1), `NOT_READY` (2: main menu VM not built yet; retry), `UNSUPPORTED` (3). On OK updates `MenuState.store_tags`, cached settings and the autosave baseline |
| `gh_save_request(g) -> u32` | 1 while the dialog is in SAVING... and wants the host to write a save (until `gh_save_ack`) |
| `gh_save_ack(g, ok)` | host reports write success/failure; the SAVING... screen stays until its display time, then SAVE SUCCESSFUL or the ERROR/RETRY/CONTINUE dialog is shown |
| `gh_load_request(g) -> u32` | 1 while the dialog is in LOADING... and wants the host to read a save (until `gh_load_ack`) |
| `gh_load_ack(g, ok)` | host reports load success/failure; success shows LOAD SUCCESSFUL and refreshes the open DATA screen after the dialog closes |
| `gh_save_autosave(g) -> u32` | 1 when the `user_options.autosave` tag is on (for the hosts' save-on-quit) |

`gh_stat` id 24 also returns the autosave tag. Flow code (quickplay results, career, co-op)
asks for the dialog through the public Blood functions in `port/src/save_dialog.blood`:

- `gh3.save.request_autosave(mut g)` or `gh3.save.request_save(mut g, autosave)`: show
  CHECKING... / SAVING... (`Autosaving data...` when `autosave` is true, `Saving data...` otherwise) /
  SAVE SUCCESSFUL or ERROR;
- `gh3.save.request_load(mut g)`: CHECKING... / LOADING... / LOAD SUCCESSFUL or ERROR;
- `gh3.save.busy(g)`: true while the modal dialog owns input. The existing `g.save_req` / `g.load_req`
  flags still work for flows that set them directly (`save_req` defaults to the autosave wording);
  resetting `save_req_autosave` after consumption keeps direct uses compatible.

The host writes or reads during the SAVING... / LOADING... screen, and the state machine waits for
`gh_save_ack` / `gh_load_ack` (and its own minimum screen time) before showing the result. The default handlers
in `main.c`, `capture.c` and `web/main.js` are already synchronized writes/reads followed by the ack call.

### Dialog presentation and timing (`port/src/save_dialog.blood`)

The modal dialog runs the original disc scripts in a dedicated fourth VM (`Game.save_ui.vm`):
`create_ps2_saveload_screen`, `create_ps2_trc_text` and `get_string_ps2` from `ps2_trcs_menu.qb.q` and
`localize_ps2_strings.qb.q` for CHECKING..., SAVING..., LOADING..., SAVE SUCCESSFUL and LOAD SUCCESSFUL;
`create_ps2_trc_menu` for the ERROR screen with RETRY / CONTINUE (save) or CANCEL / RETRY (load), the
`Dialog_Highlight` focus handlers and the SELECT / UP-DOWN helper pills. `Menu_Music_Off`/`Menu_Music_On` are
not run (`isMenuMusicOn = 0`, `restartMenuMusic = 0`); the screen only draws the script elements. The backdrop
is the original `brick_textbox_bg` image (`menuscreens/boot_brick_textbox.img.ps2`, appended to `art.bin` as
`BOOT_BRICK_TEXTBOX`); `menu_script.blood` maps it in the 527-entry texture table and strips the `^` highlight
markers used by the localized strings when measuring/drawing text.

The state machine is `gh3.save.Dialog` (`Game.save_ui`, `active`, `phase`, `kind`, `autosave`, `timer_ms`,
`host_pending`, `acked`, `option`, `leave_frames`, `screen`):

| Phase | Screen | Duration / transition |
|---|---|---|
| `CHECKING` | CHECKING... / `check_memcard` | save: 2000 ms (reference video 707.43 -> 709.43 s; the script waits 5 game frames plus the PS2 card check); load: 3000 ms (the script's `ps2_memcard_load_check_status` `wait {3 seconds}`). Then SAVING / LOADING and the host request flag is raised |
| `WRITING` | SAVING... / `autosaving` or `saving`; LOADING... / `loading` | Set `host_pending`; waits for the matching ack and at least 3300 ms (reference video 709.43 -> 712.73 s; script waits 5 game frames plus card I/O). A longer host operation keeps the screen up until ack; a fast host still shows the screen for 3300 ms. Load uses the same visible length (a guess; no load clip was supplied) |
| `SUCCESS` | SAVE SUCCESSFUL / `save_successful`; LOAD SUCCESSFUL / `load_successful` | waits 1000 ms (`ps2_memcard_saveload_complete` `wait {1 second}`) |
| `LEAVING` | same success screen | waits 5 game frames (`ps2_leave_saveload_flow` `wait {5 gameframe}`), then closes and returns to the underlying screen (a successful load rebuilds DATA) |
| `FAILED` | ERROR / `save_failed` or `load_failed`, helper pills and two options | waits for input; Up/Down move the focus/highlight, Enter/Start accepts, Back closes. Save: RETRY (option 0) restarts CHECKING, CONTINUE closes. Load: CANCEL closes, RETRY restarts CHECKING. RETRY raises a new host request after CHECKING |

While any phase is active the dialog is drawn over the frame, blocks the underlying menu/gameplay pad input,
and updates its VM every tick. The script strings are the PAL localization from this SLES_549.62 disc
(`Memory Card (8MB) (for PlayStation®2)` with spaces); the reference video is NTSC (`memory card (8MB)(for
PlayStation®2)`), so wording/capitalization differs while the layout, art, fonts and timing match. The
overwrite / lose-progress confirmation screens from the PS2 flow (`ps2_memcard_overwrite_warning_ingame_fs`,
`ps2_memcard_load_lose_progress_ingame_fs`) are not shown: DATA SAVE / LOAD keeps its port behavior of
starting the write/read immediately, then shows CHECKING/SAVING/SUCCESS or the ERROR dialog. Boot restore is
still silent (no boot CHECKING screen).

The old 2-second green/red `Game saved` / `Save failed` / `Game loaded` / `Load failed` overlay
(`Game.save_msg`, `Game.save_msg_ms`) is removed.

### Native (`port/native/main.c`, `capture.c`)

- Path: `port/gh3_save.bin` (relative to the working directory; run from `port/`). The `GH3_SAVE` environment
  variable overrides the path for tests and captures.
- At startup the file is read into memory and `gh_save_restore` is called after each tick until it returns
  something other than `NOT_READY` (the menu VM is built on the first tick).
- After every tick: if `gh_save_request`, serialize into a buffer of `gh_save_size`, write the file with
  `fopen(..., "wb")` (direct write, not atomic), and call `gh_save_ack` with the result; if `gh_load_request`, read
  the file, call `gh_save_restore`, and `gh_load_ack(ok)`. A missing or malformed file is `Load failed` and
  enters the ERROR/CANCEL/RETRY dialog. The request is only raised during the SAVING/LOADING screen; the ack is
  recorded while that screen remains up for its display time.
- On exit (normal quit), if autosave is on and the menu VM is built, the current tag store is written once more.
- `capture.c` has the same request handling and boot load so captures can show the dialog screens (use
  `-f` frames during CHECKING/SAVING/SUCCESS; `GH3_SAVE` pointing at an unwritable/missing path captures the
  ERROR dialogs).

### Browser (`port/web/main.js`)

- `localStorage["gh3-save"]` holds the file bytes as base64 (loading/serialization errors are caught and treated as
  no save/failed write). It is read at startup into a pending buffer and restored after the first tick that builds
  the menu VM (retry on `NOT_READY`).
- After `sync()` each frame `syncSave()` handles restore, save request (write base64, ack) and load request (read,
  restore, ack). `beforeunload` and `pagehide` save when autosave is on.
- The wasm side is the same `gh_save_*` exports; a fixed 1 MiB scratch buffer (`SAVE_CAP = 1 << 20`, raised from
  64 KiB with the 2048-tag capacity so full stores with strings fit) is allocated once with `blood_alloc`.

### When the game requests a save

- DATA SAVE GAME / DATA LOAD GAME: the rows are containers with auto ids; `game.blood` uses public
  `gh3.qb` screen queries to see whether the focused `cds_vmenu` child contains `ds_savegame` or `ds_loadgame`, so
  `options_sub.blood` is unchanged. SAVE sets `save_req`, LOAD sets `load_req`; the script's generic
  "not yet ported" hint is cleared and the select event is played.
- Autosave: the SAVING... dialog appears only where the menu flow asks for it (`memcard_sequence_begin_autosave`
  states and the result flows). The original has no autosave on leaving options, the store or a character, outfit or
  guitar menu. Every menu tick still hashes the main VM tags (`gh3.save.tags_hash`); on a change with
  `user_options.autosave = 1` the game sets `save_silent`, and the host writes the file with no dialog.
- On quit the hosts call `gh_save_autosave`/`gh_save_size` and write once if autosave is on.

### Feedback

`gh_save_ack` / `gh_load_ack` feed the `gh3.save.Dialog` state machine; the original PS2
CHECKING/SAVING/SAVE SUCCESSFUL (and LOADING/LOAD SUCCESSFUL/ERROR with RETRY/CONTINUE/CANCEL) screens
above are the only feedback. There is no `Game.save_msg` overlay. DATA SAVE starts the manual SAVING
text, DATA LOAD starts LOADING, the autosave paths (quickplay results
through `gh3.save.request_autosave`) start the autosave wording, and `gh_save_autosave` still controls
save-on-quit. Captures were looked at beside the reference video end frames (`checking`, `saving`,
`save successful`) and for the manual save/load and ERROR paths; the load also rebuilds the DATA
sub-screen with the loaded tags (the autosave checkbox reflects the save).

## PS2 progress file (decoded)

Decoded from `Mc::CSaveMgr::sSaveFileToCard` 0x1e3c30, `sLoadFileFromCard` 0x1e4198, `sGetFixedFileSize`
0x1e33a8, `Script::WriteToBuffer` 0x27fb98 / `ReadFromBuffer` 0x27ff58 and the per-type writers
0x27f4e0..0x27fb98, `Crc::GenerateCChecksumCaseSensitive` 0x114ad0, `Mc::CProgressionSave::GenerateDataFromGame`
0x2dd878 / `ApplyDataToGame` 0x2dd8e0, and `GuitarFuncs::FillInStructFromGlobalTags` 0x2bdda0. Little endian.
No save from a real PS2 card has been checked against this.

File size is fixed at **263168 bytes**: `sGetFixedFileSize` rounds `262144 + 28` up to the 1024-byte card block
size (`0x400`), i.e. `ceil((262144+28)/1024)*1024 = 263168`. Loading also requires exactly that size.

Header, 28 bytes:

| Offset | | |
|---|---|---|
| 0 | `u32` | CRC-32 of bytes `0..[20]` with this field zero |
| 4 | `u32` | CRC-32 of the summary block |
| 8 | `u32` | summary block length in bytes, including its NUL terminator |
| 12 | `u32` | CRC-32 of the extra blob, 0 if none |
| 16 | `u32` | extra blob length, 0 for a progress save |
| 20 | `u32` | used size = 28 + summary length + data length + extra length (loading rejects > 500000) |
| 24 | `u32` | version 54 |

The CRC is the table CRC-32 0xEDB88320, start `0xFFFFFFFF`, **no final xor**, case-sensitive (`Crc::CRCTable`).
This is not the port save's zlib CRC.

At offset 28 is the **summary** block, a serialized `Script::CStruct`: a sequence of fields, ended by one `0x00`
byte. A field is a type byte, a 4-byte name QbKey, then a payload unless the name is compressed. The original's
`writetobuffer_compressionlookuptable_8`/`_16` script globals are initialised to empty arrays and never filled, so
retail writes raw 4-byte names; the `0x80`/`0x40` index forms are rejected by the port reader. The summary has the
field `filename` (type 3 string, the script's `GH3Progress`) and a struct terminator; its size is 18 bytes for that
name. Immediately after the summary is the **data** block, another serialized CStruct, with fields:

- `saveinvalidduetoleethacker`: type 13 checksum, value `false` (`0xd43297cf`; `CStruct::AddBoolean` stores the
  checksum of `true`/`false` as a checksum component; the executable's flag global is 0 here).
- `globaltags`: type 10 structure, written by `FillInStructFromGlobalTags`. Its fields are section QbKeys (one per
  `sGlobalTags` hash entry) and each value is another type 10 structure whose fields are the section's key QbKeys
  with the tag values. The tag store is flat `(section, key) -> value`, so the port writer groups by section in
  first-occurrence order and the reader reloads the flat tags.

Component type bytes and payloads (`Script::WriteToBuffer`, with `>> 9 & 0x7f` of the internal component type):

| Type | Payload |
|---|---|
| 1 integer | `i32` (only used when no compact form fits) |
| 2 float | `f32` |
| 3 string | NUL-terminated bytes |
| 5 pair | 2 × `f32` |
| 6 vector | 3 × `f32` (port tags do not represent vectors; rejected) |
| 10 structure | nested fields, then `0x00` |
| 12 array | `u8` element type, `u16` count, elements (port tags have no arrays; rejected) |
| 13 checksum | `u32` QbKey |
| 14 / 15 | signed 8 / 16-bit integer (2's complement) |
| 16 / 17 | unsigned 8 / 16-bit integer |
| 18 / 19 | integer 0 / float 0, no payload |
| 26 global reference | `u32` QbKey |

`sIntegerWriteToBuffer` picks 18 for 0, 16 for 1..255, 17 for 256..65535, 14 for -128..-1, 15 for -32768..-129 and
1 otherwise; `sFloatWriteToBuffer` picks 19 when `|v| < 0.0001` and 2 otherwise. After the data block comes the
extra blob (none) and `0x69` fill bytes up to 263168. The header CRC is computed over the used bytes only.

`ApplyDataToGame` reads the saved `globaltag_checksum` field from the `globaltags` structure and compares it with the
running tag (section `globaltag_checksum`, key `globaltag_checksum`), applying only when equal. The script
`setup_globaltags` builds that value by adding QbKeys (`initial_v43 = 0xeeb9ac8a`, song/difficulty prefixes, setlist,
band, option, store, character, online and achievement names) into that section; the port does not seed or compute
it, so the reader does not gate on it (an imported original save's value loads as an ordinary tag). No
`Script::WriteToBuffer`/compression tables were observed being populated; if a save uses compressed names it fails
validation in the port reader rather than guessing a table.

`port/src/ps2save.blood`:

- `write(vm, blob, out) -> u32`: writes a 263168-byte progress file for `vm`'s global tag store; returns the size
  or 0 if `out` is smaller, the store exceeds 2048 tags, a value kind is not representable (vector/struct/array/
  WSTRING/NONE) or the blocks would exceed the file.
- `read_into(mut vm, blob, data) -> u32`: validates size, version, header/summary CRCs, summary block, data block,
  `globaltags` structure and tag count before clearing the store; returns `OK` (0), `BAD_FORMAT` (1) or
  `UNSUPPORTED` (3, extra blob, >2048 tags, unsupported component/array) on a bad file without changing the VM.
- `port/src/ps2save_tests.blood` round-trips the tag kinds (ints 0/1/255/256/65535/65536 and negatives through
  -32769, floats including zero, checksums, a runtime-string band name, 2048 tags), checks the header fields,
  summary/filename field, false boolean, 0x69 fill, the compact integer type bytes, and rejects wrong size, version,
  CRC, payload corruption and unsupported values. Not checked: a save written by a real PS2 or loaded into one, the
  exact `filename` suffix on a card, `saveinvalidduetoleethacker` being true, extra blobs, compressed names or
  arrays, card folder/icon files, and host import/export UI (the codec is a library used by tests only).

## Tests and what was checked

- `port/src/save_tests.blood` round-trips all the tag kinds used by the game (user options volumes/stereo/widescreen/
  lefty/lag/autosave/cheat unlocks, store item tags, band cash/name including a runtime-string band name, character
  params, progression) into a fresh VM built from the disc scripts and checks every value; checks bad magic, bad CRC
  and truncated files are rejected without changing the target VM; checks a 1200-tag store and the full 2048-tag
  store round-trip (above the old 512/256 limits) and that 1537 tags are refused.
- `port/src/save_tests.blood` also covers the dialog state machine in pure `gh3.save.Dialog` tests: the
  CHECKING/SAVING/SUCCESS sequence with the original script strings in the VM, the 2000/3000/3300/1000 ms
  timings and 5 leave frames, waiting for the host ack, manual "Saving data..." vs "Autosaving data...",
  save and load ERROR screens with RETRY/CONTINUE/CANCEL focus/highlight and retry loops, and drawing every
  dialog sprite/text with a white atlas (`no_font 0`, `no_texture 0`). Native `capture` runs showed manual
  SAVE (CHECKING -> SAVING -> SAVE SUCCESSFUL -> DATA), silent writes from the tag watcher
  (Autosaving data -> SAVE SUCCESSFUL), manual LOAD (CHECKING -> LOADING -> LOAD SUCCESSFUL -> DATA) with a
  valid GH3S file, and the ERROR screens with `GH3_SAVE=/no/such/dir/...`; the written files were 1612-byte
  GH3S files and the ERROR RETRY/CANCEL focus moved with Down and accepted with Enter.
- `port/src/ps2save_tests.blood` covers the decoded PS2 progress file described above.
- `tools/verify_port.sh` runs `blood check`, the uncached test suite, the web wasm build and the native app build.
- Native headless (SDL dummy audio/video) runs were made with `GH3_SAVE` in `tmp/`. Scripted navigation to
  OPTIONS -> AUDIO changed BAND volume 11 -> 10 and asked to save on leaving options; the written file was parsed as
  `GH3S`, valid CRC, `user_options.band_volume = 10`. Another run changed the volume to 9, went to
  SAVE / LOAD, selected LOAD GAME with a save holding 10, and `gh_save_restore`/`gh_load_ack` restored
  `band_volume = 10`; the captured frames showed CHECKING.../LOADING.../LOAD SUCCESSFUL and the rebuilt DATA
  screen. A SAVE GAME run wrote the file and captured CHECKING.../SAVING.../SAVE SUCCESSFUL.
- Not checked: a real browser localStorage round-trip (only `node --check` and the wasm build were run; no browser
  was launched), a power-loss/crash during direct native writes, PS2 memory-card compatibility (the format codec
  has no real-card test), career progression tags not yet produced by the port, and the NTSC wording of the
  reference video (the disc is PAL).
- Cheat ON/OFF flags (`Cheat_*` globals) are still not persisted; only their `unlock_Cheat_*` tags are.
