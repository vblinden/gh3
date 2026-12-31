# Quickplay

Main menu **QUICKPLAY** runs the disc's original quickplay scripts through the
QB interpreter in the quickplay flow VM (`MenuState.sub_vm`,
`SUB_QUICKPLAY = 19`) and the real `start_flow_manager` /
`ui_flow_manager_respond_to_action` state machine, the same flow machinery
career and co-op use (`port/src/career_script.blood`,
`port/src/quickplay_script.blood`). The rules and tags are in
`port/src/quickplay.blood`. Only when no `qb.bin` slice is loaded does the old
plain Blood song list (`MENU_SONGS`, `game.blood` `draw_menu`/`step_quickplay`)
run.

## Flow and screens that run

Entering QUICKPLAY calls `menu_enter_quickplay_flow`, seeds the new-save
quickplay tags, builds `sub_vm` with `game_mode = p1_quickplay` and starts
`quickplay_select_difficulty_fs`. The main menu VM keeps its screen, focus and
highlight; the quickplay VM is the same `sub_vm` as career/co-op/options, and
its tags are copied back to the main VM after every step/tick. Going Back to
the main menu closes the quickplay flow and leaves the main menu VM untouched
with QUICKPLAY still focused (it does not ask the flow manager to rebuild
`main_menu_fs` inside `sub_vm`).

| Flow state / script | What runs | Input and transitions |
|---|---|---|
| `quickplay_select_difficulty_fs` / `create_select_difficulty_menu` | the real EASY / MEDIUM / HARD / EXPERT screen (`Difficulty_1p_BG`, `difficulty_title_en`, tape sprites, orange `sd_white_p1` highlight, SELECT / BACK / UP-DOWN pills). `sd_highlight_menuitem` moves the highlight and updates `menu_select_difficulty_p1_difficulty_index`. | Up/Down move the vmenu focus and run the script's focus handlers; Enter/Accept launches `pad_choose` on the focused title (`selected_difficulty`), which changes `current_difficulty`/`current_difficulty2` and lets the flow manager enter `quickplay_setlist_fs`. Back returns to the main menu (`CF_BACK_MAIN`). Re-entering after setlist Back starts on the selected difficulty. |
| `quickplay_setlist_fs` / `create_setlist_menu` | the real setlist from `get_progression_globals` for `p1_quickplay`: `GH3_General_Songs` (8 tiers, 6+6+6+6+6+6+5+4 songs = 45 with saboteur/sabotage etc.) and the BONUS tab (`GH3_Bonus_Songs`, 25 songs). `get_quickplay_song_stars`/`get_quickplay_song_score` read `<song>_<difficulty>`; stars, gold stars, score, artist, tier headers, helper pills, highlight and scroll use the original `setlist_scroll`/`change_tab`/`create_sl_assets` scripts. `setlist_choose_song` sets `current_song`, `Progression.current_tier/current_song_count`, `current_level = $g_last_venue_selected`. | Up/Down launch the script's `pad_up`/`pad_down` (`setlist_scroll` with wrap/no-wrap as the script defines); Accept runs `setlist_choose_song` with tier/song_count; Back runs `setlist_go_back` to difficulty select; Tab/pad_option switches to BONUS (`change_tab tab=tab_bonus`), Backspace/pad_option2 switches back to SETLIST (`tab_setlist`). |
| `quickplay_play_song_fs` / `quickplay_start_song` | the flow action `continue` runs the real `quickplay_start_song`: random character (validated profile), random guitar (Bonus_Guitars plus unlocked Secret_Guitars), random valid venue (`get_total_num_venues`/`get_valid_venue_index`), `player1_status` changes, `current_level`, then `start_song` (a no-op in the menu VM). The loading screen transition (`default_loading_screen`/`create_loading_screen`) is real; the bridge waits out its five game frames (`pending_start`) and maps the resulting state to `CF_START_SONG`, which starts the song through the existing WAIT/PLAY path with `g.song`/`g.difficulty` from the quickplay state. | Song key/level/character chosen are captured into `QuickplayState`; `quickplay.in_song` is set for the game phase routing. |
| `quickplay_win_song_fs` / `create_newspaper_menu` | after a WON song: the real Backwater Rocker newspaper with current song, character photo, stars, score, difficulty, note streak and options. `menu_newspaper` calls `menu_top_rockers_check_for_new_top_score {nowrite=1}` (writes `bestscore`/`beststars` and decides `show_replay`/`replay_flow_params`). With a top-five score it lists CONTINUE and MORE STATS; otherwise CONTINUE, RETRY SONG and MORE STATS (action `try_again`, or `save_and_try_again` when a new best score was set). | Up/Down run `np_scroll_up`/`np_scroll_down`; Accept launches the focused row's own `pad_choose` handler. Actions run the real flow manager: CONTINUE -> `quickplay_toprockers_fs`, MORE STATS -> `quickplay_detailed_stats_fs`, RETRY SONG -> loading screen -> `quickplay_play_song_fs` (`CF_RETRY_SONG` after `pending_restart`), SAVE AND TRY AGAIN -> `quickplay_tryagainautosave_fs` (shared autosave shell) -> restart. |
| `quickplay_detailed_stats_fs` / `create_detailed_stats_menu` | the real DETAILED BREAKDOWN sheet with NOTES HIT, SP PHRASES, AVG MULTIPLIER, per-section percentages from `<song>_markers` and `p1_last_song_detailed_stats[_max]` (P2 zeros), green 100% / red lowest, BACK / CONTINUE / UP-DOWN pills and scrolling. | Up/Down launch the `continue_text` pad handlers (`menu_detailed_stats_move_screen_up/down`); Back returns to the newspaper; Accept continues to `quickplay_toprockers_fs`. |
| `quickplay_toprockers_fs` / `create_top_rockers_menu` (`for_options = 0`) | the real TOP ROCKERS new-score screen: `menu_top_rockers_check_for_new_top_score` (new_score + shifted/written score/name/stars arrays + bestscore/beststars), `menu_top_rockers_create_poster`/`_paper`, highlighted row with skull, and when `new_score != -1`, `menu_top_rockers_init_band_name_creation` adds the `menu_tr_*` initials entry handlers to `score_name<N>` and shows SELECT / DELETE / UP-DOWN / ACCEPT pills. With no new score the script builds its BACK helper (`menu_top_rockers_create_continue_button`) and Back continues. | New-score mode: Up/Down run `menu_tr_change_character` (via `pad_up`/`pad_down` with device_num; on a non-guitar controller Up is `menu_tr_change_character_up`, Down `_down`), Right is `pad_choose` (`menu_tr_band_advance_pointer`), Back is `pad_back` (`menu_tr_band_retreat_pointer`), Enter/Accept is `pad_start` (`menu_tr_confirm_band_name`, writes `name<N>` after `StringRemoveTrailingWhitespace` and responds continue). No-new-score mode: Back on `continue_text` responds continue. |
| `quickplay_autosave_fs` / `quickplay_tryagainautosave_fs` | the original autosave flow states call `memcard_sequence_begin_autosave` and `memcard_sequence_cleanup_generic`. They use the same shared replacement/hook as career/options (`tools/build_qb.py` currently spawns `waitandfinishautosave`; `waitandfinishautosave` responds `memcard_sequence_save_success` after one game frame). Successful save -> `quickplay_setlist_fs` (or restart through loading for try-again). | No quickplay-specific dialog is drawn. The CHECKING/SAVING dialog work belongs to the generic memcard flow; replacing the shared `memcard_sequence_begin_autosave`/`waitandfinishautosave` shell (or wiring its host hook) is the integration point for both quickplay and career. On return to the setlist the main VM tag hash changes; the existing host autosave/save-request path persists the main VM's tags. |
| `quickplay_fail_song_fs` / `create_fail_song_menu` | after FAILED: the original SONG FAILED overlay (song title, difficulty, completion percent from `failed_song_time`, RETRY SONG / NEW SONG / QUIT, helper pill) over the paused song. The port feeds the real chart length into `get_song_end_time` via `$practice_end_time` (`quickplay.last_song_end_ms` read from `charts.bin` in `game.begin`) instead of the stale 2 fallback. | Up/Down focus; Accept launches the row handler: RETRY SONG -> `quickplay_play_song_fs` (`CF_RETRY_SONG`), NEW SONG -> `quickplay_setlist_fs` (`CF_OPEN_MENU` -> phase 0 setlist), QUIT -> `CF_BACK_MAIN` (main menu). |
| `quickplay_song_ended_fs` / `create_song_ended_menu` | the original SONG ENDED overlay has a bridge step handler (RETRY / NEW SONG / MAIN MENU) but the quickplay pause flow that would reach it is not wired yet; see gaps. | — |

### Game integration

`port/src/game.blood` routes a quickplay song through the existing WAIT/PLAY
path: `apply_quickplay_step` sets `g.song`, `g.difficulty`/`difficulty2`,
resets `coop_song`/boss and calls `start_song_request`; `finish_won`/
`finish_failed` record the performance and quickplay tags, and `gh_tick` runs
the quickplay flow VM in phase 0 (difficulty/setlist and returned setlist) and
in WON/FAILED overlays (newspaper/detailed stats/top rockers/autosave/fail).
When a result flow reaches `quickplay_setlist_fs` again,
`quickplay_phase_to_menu` returns to phase 0 with the same flow VM (like
career does). `gh_stat(16)` returns the preview song + 1 only while the
quickplay setlist screen is active (0 on the difficulty screen and results, so
menu music does not overlap the preview); the selected quickplay song is kept
in sync. In phase WAIT Back now enters the
quickplay setlist through `quickplay_flow_enter_setlist` instead of dropping
to the old list. Direct `gh_start`/harness tests still bypass the menu.

### Pause gap

Pressing Start during a quickplay song enters the port's existing phase-3
pause fallback (Resume/Quit), not the disc's `quickplay_pause_fs` ->
`quickplay_pause_options_fs` -> audio/calibration/lefty/restart/quit warning
screens. The quickplay flow states and scripts are compiled, the bridge has
the `quickplay_song_ended_fs` handler ready, but `career_flow_on_pause`-style
wiring for quickplay pause is left for a follow-up. All other requested
quickplay states (difficulty, setlist, start, win, fail, detailed stats, top
rockers, save) run the original scripts.

## Tags

The main VM's global tag store is canonical; tags are copied into `sub_vm`
when the quickplay flow is rebuilt, and back to the main VM after each
step/tick. The original new-save tag layout is seeded sparsely by
`gh3.quickplay.ensure_tags` (only missing tags are written, so a loaded save
and career/store changes win):

- `general_tier1..8.unlocked`: 1 for tiers 1 and 2 (`defaultunlocked = 4`),
  0 otherwise; `general_song<i>_tier<t>.unlocked`: first four songs of tier 1
  and tier 2 are 1 (`GH3_General_Songs`), the rest 0.
- `bonustier1.unlocked = 1`; `bonus_song<i>_tier1.unlocked = 0` (25);
  each bonus song's own `<song>.unlocked = 0` (the store's purchase writes
  that same section's `unlocked` tag, so bought bonus songs appear in the
  BONUS tab without extra code).
- `venue_<zone>.unlocked`: `venue_z_party` 1, the other 10 zones 0
  (`setup_generalvenuetags`/`setup_venuetags` default).
- `Secret_Guitars` items `unlocked_for_purchase = 0` (the
  `setup_unlocks` state `quickplay_start_song` checks before adding secret
  guitars to its random list).
- Career progression mirrors its unlocks into quickplay: `career.blood`'s
  `unlock_song_tag` calls `gh3.quickplay.unlock_in_quickplay`, which finds the
  same song in `GH3_General_Songs` and sets `general_song<i>_tier<t>.unlocked`
  and `general_tier<t>.unlocked = 1` (matching `Progression_UnlockTier`'s
  `get_progression_globals {game_mode = p1_quickplay}; Progression_UnlockSong`).

Song-difficulty result sections are `<song prefix>_<easy|medium|hard|expert>`
with the original fields from `default_songtagswithdifficulty` plus
`default_topscores_*` (`name1..5`, `stars1..5`, `bestscore`, `beststars`,
`achievement_gold_star`, `failedtimes`, `percent100`, `score1..5`). Because
the fixed tag array holds 2048 fields, `qb.blood`'s `GetGlobalTags` synthesises
those new-save defaults on demand (`song_diff_section_index` +
`seed_song_tag_defaults`) and then overlays any stored tags; `SetGlobalTags`
writes only the fields the scripts change. `port/src/options_rockers_tests`
still works because the same defaults are returned for any song section.
`tests` assert the quickplay tags stay inside 2048 fields alongside career and
co-op seeding.

Result writes:

- On WON `gh3.quickplay.record_win` (the port equivalent of
  `Progression_SongWon`'s quickplay branch) computes stars with
  `campaign.song_stars`, sets `<song>_<diff>.percent100 = 1` and
  `achievement_gold_star = 1` on a 100% note run, and records the performance
  for the result screens (`last_score/base/stars/notes/best_run/health/sp
  phrases/section hits+max/failed ms`).
- The newspaper's `menu_top_rockers_check_for_new_top_score {nowrite=1}` writes
  `bestscore`/`beststars`; TOP ROCKERS `menu_top_rockers_check_for_new_top_score`
  shifts the five score/name/stars arrays and writes `score1..5`,
  `stars1..5`, `bestscore`/`beststars`; `menu_tr_confirm_band_name` writes
  `name<N>` (RSTRING, trailing spaces removed). All are copied back to the main
  VM and included in the port save (`gh_save_write`), so high scores, stars,
  stars per entry and initials persist.
- `Progression.current_tier` / `current_song_count` are written by the real
  `setlist_choose_song`; `game_mode` is the script's `p1_quickplay` (not a
  tag), and `current_level`/`g_last_venue_selected` are seeded as the original
  flow expects.

## Build and hosts

- `tools/build_qb.py` adds roots for `quickplay_start_song`,
  `quickplay_song_select_quit`, `quickplay_go_to_practice_setup`,
  `get_total_num_venues`, `get_valid_venue_index`, all `menu_top_rockers_*`
  scripts and `menu_tr_*` initials handlers; quickplay flow state globals in
  `EXTRA_GLOBALS`; marker arrays for every song in `GH3_General_Songs` and
  `GH3_Bonus_Songs` in `marker_globals` (so detailed stats has section names
  for quickplay/bonus songs too, not just the career list); and a
  `get_song_end_time` replacement using `$practice_end_time` (the chart's real
  length, seeded by the port) with the old `2` fallback. No new CFUNC id was
  added (still 222 ids 0..221), and no new art image was needed: the existing
  art.bin mappings already hold the difficulty, setlist, newspaper, detailed
  stats, top rockers, fail and pause images (tests draw every quickplay screen
  with no missing texture/font).
- Input bits 15 and 16 (`pad_option` / `pad_option2`) were added to both hosts
  and capture for the BONUS/SETLIST tabs: native `TAB` / `DEL` (Backspace),
  web `Tab` / `Backspace`, capture script keys `TAB` / `DEL`. Other quickplay
  input uses the existing Up/Down/Left/Right/Accept/Back/Start bits; hosts
  unchanged for those. Top rockers initials: Right advances, Enter/Accept
  confirms (same convention as the options band-name keyboard; the original
  green = SELECT/advance, Start = ACCEPT), Back deletes. See
  `port/CONTRACT.md`.
- `gh_size()` is 6,253,304 bytes (5.96 MiB), 19,320 bytes more than before
  (the `QuickplayState` plus `MenuState` field).

## Verification and captures

Run from the worktree root:

```sh
export PATH="$HOME/.blood/bin:$PATH"
export TMPDIR="$(pwd)/tmp"
python3 tools/build_qb.py
python3 tools/build_art.py
cd port
blood check
BLOOD_NO_VERDICT_CACHE=1 blood test
cd ..
./tools/verify_port.sh
./tools/check_songs.sh 59 59 3
```

`port/src/quickplay_tests.blood` adds 9 tests: fresh-save tags for the
general/bonus lists, bonus song unlocks, venue and Secret_Guitars tags; main
menu QUICKPLAY opening the difficulty script, script highlight movement and
Back to the main menu; difficulty -> setlist song list/count/selection and
drawing; all 8 tiers (45 songs) plus the BONUS tab with a bought song and
pad_option/pad_option2 switching; setlist accept -> `quickplay_start_song`
(loading transition, random character/instrument/venue, `current_level`,
`Progression` tags) -> `CF_START_SONG`; win -> newspaper tags/options ->
detailed stats (section arrays from markers) -> TOP ROCKERS new-score mode
(score shift, initials entry Up/Down/Right/Back/Enter, tag saved) -> shared
autosave shell -> setlist with stars/score; no-new-score BACK view; fail
screen rows and Retry/New Song; setlist Back to difficulty, Retry Song
through autosave, and the 2048-field tag budget with career/co-op tags
seeded. The full suite passed 278 tests at this commit (see final log).

Temporary native harnesses (not committed; built against `native/libgh3.a`)
also drove real `Game` frames with the real assets:
- Menu frames through main menu -> QUICKPLAY -> difficulty (MEDIUM) -> setlist
  (Talk Dirty to Me) -> loading screen -> WAIT (song 64, difficulty 1), then
  `gh_audio_ready` and the bot played Talk Dirty to Me on MEDIUM to WON with
  score 127,703. Result input flow captured newspaper -> detailed stats ->
  Back -> TOP ROCKERS new score with `A` initials -> Accept -> autosave ->
  phase 0 setlist showing 5 gold stars and 127,703.
- A failed run with no input (Hit Me With Your Best Shot, EASY) entered the
  real SONG FAILED overlay at 40,217 ms showing `COMPLETED 23% ON EASY`, and
  Down+Accept on NEW SONG returned to phase 0 setlist.
- `tools/capture.sh -m` captures were converted with `sips` to PNG and looked
  at: main menu QUICKPLAY highlighted (frame 18), difficulty EASY frame 22 and
  MEDIUM highlight frame 32, setlist frame 42/50 and scrolled Talk Dirty frame
  60, loading screen frame 70, WAIT title frame 80; BONUS tab frame 58
  (`BONUS SONGS` paper, SETLIST pill) from a separate run with Tab.
- Compared with `tmp/yt_ref` (`v_152.png` main menu, `v_154.png`/video
  difficulty screen, `v_160.png`/`v_156.png`/`v_165.png` setlist, `v_372.png`
  detailed stats, `v_680.png`/`end.jpg` TOP ROCKERS and CHECKING/SAVING
  frames): the difficulty screen layout, orange highlight, tape sprites and
  pills match; the setlist paper, tiers, song/artist rows, scroll and helper
  pills match the setlist frames; detailed stats has the same paper, basic
  stats and per-section percentage rows (green 100%/red lowest); TOP ROCKERS
  has the same poster, tilted title, song-difficulty header, five rows with
  skull highlighted row, gold initials, purple bars and pills. Differences:
  the video was on EXPERT/Slow Ride (our e2e capture MEDIUM/Talk Dirty to Me
  from the scripted menu path), the CHECKING/SAVING dialogs are the shared
  memcard stub owned by another pass (not drawn here), and the port's setlist
  clip icon area still shows the existing art mapping (the loose/PAK
  `setlist_icon` art is the same one career uses, not a quickplay change).
  The newspaper is not in the provided reference frames.

## Gaps and boundaries

- Quickplay pause/warning/audio/calibration/in-game song-ended flow states are
  compiled but not wired to game PAUSE; old Resume/Quit fallback remains (see
  above).
- Practice/tutorial setup from quickplay fail is not reachable (the quickplay
  fail menu on PS2 has no PRACTICE row for quickplay; `quickplay_practice_warning_fs`
  script is compiled via `quickplay_go_to_practice_setup` root but not run).
- CHECKING/SAVING memory-card dialogs are the generic stub (`waitandfinishautosave`);
  quickplay calls those same flow states and does not draw its own dialogs.
- The `get_song_end_time` replacement uses the port's chart end time in
  `practice_end_time`; the original loads the song's expert chart arrays into
  the menu VM. Other modes still get the old fallback 2 when no value is
  seeded.
- The existing host preview (`gh_stat(16)` + hosts) is kept in sync with the
  selected quickplay song and plays only on the quickplay setlist; the
  difficulty screen uses the host menu music, matching the original
  `Menu_Music_On` / `Menu_Music_Off` split.
- The three quickplay menu screens and result screens were drawn with the
  real art.bin and compared visually to the extracted video frames; timing of
  the five-frame loading transition was exercised in flow/e2e tests only, not
  frame-compared to the video.
