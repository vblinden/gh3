# Career and co-op career

Main menu **CAREER** runs the original disc career/reward scripts through the
QB interpreter in a separate career VM (`MenuState.sub_vm`, `SUB_CAREER`) and
the original `start_flow_manager` / `ui_flow_manager_respond_to_action` state
machine. The career rules, progression updates, best scores, stars, cash and
tags stay in Blood (`port/src/career.blood`), taken from
`guitar_progression.qb.q`, `guitar_globaltags.qb.q`, `guitar_events.qb.q`,
`guitar_achievements.qb.q` and `menu_store.qb.q` through
`port/src/campaign_meta.blood` (docs/CAMPAIGN.md).

The bridge is `port/src/career_script.blood`; the engine commands the flow
screens need are in `port/src/career_cmds.blood`. The old Blood-drawn career
screens (`career_screen.blood`) are gone. The career flow also now enters the
choose-band / band-name screens, the OPTIONS-style store VM from the hub, the
original pause menu and options/calibration screens, and the practice/tutorial
warning/setup scripts; those are described below.

The main VM stays the canonical tag store. Opening a career screen, a result
or a warning copies the main VM's tags into a freshly initialized `sub_vm`;
each input step and every `career_flow_tick` copies the tags back to the main
VM and mirrors `player1_status` (`character_id`, `instrument_id`, `outfit`,
`style`) into the mainstream's `player1_character_params` tag section. The
character/guitar/outfit selections therefore persist through the same tags,
save files and store screens as before. The selected band slot (`current_band`
global and `Progression.current_band` tag), band name/unique id and band cash
are kept in the same tags; naming or choosing a band persists them back to the
main VM. `user_options.autosave` is no longer forced to 0: the original flow
manager reads the real user option. On a fresh save the main-menu CAREER path
runs `career_enter_band_name_fs`; once any band has a name it runs
`career_choose_band_fs` (the same check as `main_menu_career_flow_state_func`).

## Screens and flow

Every screen below is created and animated by the original script, with its
own text, layout, focus handlers, delayed animations and art from `art.bin`.
No career drawing code remains in Blood. Menu-internal transitions are run by
the real flow manager; `menu_flow_locked` is used only where an original
action would enter gameplay, the unported memory-card sequence or the host's
song start path.

| Flow state / script | What runs | Input and transitions |
|---|---|---|
| `career_enter_band_name_fs` / `create_enter_band_name_menu` | the original ticket band-name keyboard (`A`..`Z`, digits, punctuation, space; `enter_band_name_big_vals`/`small_vals` layout, blinking marker, `create_alert_popup` for empty/duplicate names) | Right is NEXT (`band_advance_pointer`), Up/Down change the flashing character, Accept/Start runs `confirm_band_name`, Back removes a character or runs `band_retreat_pointer`; the flow manager goes to `career_select_difficulty_fs` on a valid name. `career_enter_band_name_flow_state_func` goes to `main_menu_fs` while `first_play = 1` (Back returns `CF_BACK_MAIN`) or `career_choose_band_fs` otherwise. A valid name writes `band<N>_info_p1_career.name` and `band_unique_id`, then enters difficulty select |
| `career_choose_band_fs` / `create_choose_band_menu` | the original CHOOSE BAND ticket with the five band slots (`- NEW BAND -` or the saved name), highlight bar and helpers | Up/Down use the script's focus handlers; Enter runs `menu_choose_band_make_selection`, which sets `current_band` and emits `select_new_band` (empty slot -> `career_enter_band_name_fs`) or `select_existing_band` (named slot -> `career_select_difficulty_fs`); the selected band and its cash/name tags carry into the career/store/co-op tag paths. Back returns to the main menu (`CF_BACK_MAIN`) |
| `career_no_band_fs` / `create_no_band_menu` | the original ENTER A BAND NAME dialog (`create_no_band_menu`) with the random nag message and CONTINUE | Accept/Enter responds continue and Back responds go_back; both return to `career_enter_band_name_fs`. This state exists in `career_enter_band_name_fs` actions (`enter_no_band`) though no current input path emits that action, so it is tested through the flow response |
| `career_select_difficulty_fs` / `create_select_difficulty_menu` | EASY..EXPERT from the script, counts from `get_diff_completion_text` | Up/Down launch the vmenu's own handlers; Enter launches the focused item's `pad_choose` and the real flow manager chooses the next state: a fresh band (`first_play = 1`) opens `career_select_character_fs`, an existing band opens `career_character_hub_fs`. Back returns to `career_choose_band_fs` via the flow manager (choose band Back returns `CF_BACK_MAIN`) |
| `career_select_character_fs` / `create_character_select_menu` | the real character-select page icon grid, highlight rotation, name/blurb panels and profile selection | Up/Down scroll pages and icons (`cs_scroll_up_or_down` / `cs_check_if_new_page`); Enter runs `character_select_choose`, writes `player1_status.character_id`, sets `generic_select_monitor_p1_changed` and enters `career_character_hub_fs`; Back runs `cs_go_back` to difficulty select |
| `career_character_hub_fs` / `create_character_hub_menu` | the real single-player hub menu PLAY SHOW / CHANGE CHARACTER / CHANGE OUTFIT / CHANGE GUITAR / VISIT STORE with its highlight bookends | Up/Down move the children; PLAY SHOW enters `career_select_venue_fs`; CHANGE CHARACTER runs `character_hub_go_back` to character select; CHANGE OUTFIT/GUITAR enter their select screens; VISIT STORE runs the `select_the_store` bridge (`set_store_came_from_p1_career` + `store_fs`) in the options store VM with the selected band/difficulty. Store Back returns to the career hub (`career_flow_open_hub` rebuilds `career_character_hub_fs`). Back returns to character select |
| `career_select_outfit_fs` and the style submenu / `create_select_outfit_menu`, `select_outfit_create_style_menu` | outfits and per-outfit styles from the profile tables, with the original locked-outfit behavior (a locked outfit 2 auto-opens style selection as in the script) | Up/Down/Enter use the outfit vmenu or style children; choosing a style writes `player1_status.outfit/style` and the character's `character_<profile>_player_1_guitar_tags` tags, then enters the hub; Back from styles returns to outfit select (or the hub when the script's locked-outfit branch calls `select_outfit_go_back`); Back from outfit restores the old outfit/style and returns to the hub |
| `career_select_guitar_fs` and the finish submenu / `create_select_guitar_menu`, `select_guitar_create_finish_menu` | guitar brands, finishes, instrument name/logo and blurb window from `musician_instrument`, driven by the native brand/finish/index commands | Up/Down scroll brands; Enter on the selected brand opens the finish submenu after the script's 1 s transition (or auto-picks when the brand has one finish). Choosing a finish writes `player1_status.instrument_id` and the character guitar tags, then returns to the hub; Back from finish waits 1.1 s and returns to guitar select; Back from guitar restores the old instrument and returns to the hub |
| `career_select_venue_fs` / `create_select_venue_menu` | the original vertically scrolling venue poster list, unlocked by the career band/venue tags; the first visit plays the band's `singleplayer_01` venue movie | Up/Down call the poster focus/scroll handlers around `g_venue_index`; Enter calls `select_venue_choose_venue`, writes `g_last_venue_selected` and enters `career_setlist_fs`; Back restores `current_level` to `g_last_venue_selected` and returns to the hub. The chosen venue is kept in `CareerState.level`, `MenuState.level` and the main VM globals, and `Game.level` at song start; the stage renderer draws it (docs/STAGEDRAW.md) |
| `career_setlist_fs` / `create_setlist_menu` | all eight tiers, song rows, stars, scores, ENCORE/BOSS labels, locked rows, tier headers, cash, selected-song preview globals | Up/Down launch the vmenu handlers; Back runs `setlist_go_back` to venue select; Enter runs `setlist_choose_song` with `tier`/`song_count` args. A normal song is mapped to Blood `CF_START_SONG`; a boss song lets the real flow manager enter `career_battle_help_fs` |
| `career_battle_help_fs` / `career_battle_help_boss_confirmation_fs` / `create_battle_helper_menu` | the original five-bullet boss help screen (Morello/Slash/Satan text, gem bullets, "Ready to Rock?" after the wait) | Enter maps to `CF_START_SONG` on the unlocked boss or confirmation slot; Back returns to the setlist through the flow manager. The won-song boss path starts at `career_autosave_boss_confirmation_fs` and reaches this screen after the autosave shell |
| `career_song_ended_fs` / `create_song_ended_menu` | the original SONG ENDED overlay over the paused song | Up/Down use its vmenu focus handlers; Retry maps to `CF_RETRY_SONG`; New Song runs the original `career_autosave_or_setlist` and enters autosave, venue select or setlist; Main Menu/Back closes career (`CF_BACK_MAIN`) |
| `career_fail_song_fs` / `create_fail_song_menu` | after a failed song, with completion/score details | Up/Down, Retry (`CF_RETRY_SONG`), New Song runs the original `career_autosave_or_setlist`; Practice/Tutorial rows run their own `fail_song_menu_select_*` handlers into `career_practice_warning_fs`; Quit closes career (`CF_BACK_MAIN`) |
| `career_practice_warning_fs` / `create_practice_warning_menu` | the original warning popup ("...lost if you exit to Practice/Tutorial now.Exit?") with CANCEL / PRACTICE (or TUTORIAL on a boss song) | Cancel/Back runs the script's `go_back` (use_last_flow_state, back to the fail/pause screen). Confirm runs the real `career_go_to_practice_setup` / `career_go_to_tutorial_setup` script (sets `came_to_practice_from=career`, `came_to_practice_difficulty`, `game_mode=training` or `tutorial`, `select_battle_tutorial=1` for tutorial) then maps to the existing Blood song start (`CF_START_SONG`). Full practice section/speed/tutorial gameplay is not ported; see gaps |
| `career_pause_fs` / `create_pause_menu` | the original paused-game screen over the paused song: ghost bunny flame, `GH3_Pause_*` frame, banner and RESUME / RESTART / PRACTICE / OPTIONS / QUIT (and DEBUG MENU with `enable_button_cheats`) | Up/Down move focus through the script's handlers; RESUME runs `select_resume` and maps to `CF_RESUME`; RESTART/PRACTICE/OPTIONS/QUIT open their states below; DEBUG MENU is not ported (no-op) |
| `career_pause_options_fs` / `create_pause_menu {for_options = 1}` | the original OPTIONS pause frame: SET AUDIO, CALIBRATE LAG, (CALIBRATE WHAMMY on guitar pads), LEFTY FLIP | Up/Down move focus; SET AUDIO opens `career_audio_settings_fs`, CALIBRATE LAG opens `career_calibrate_lag_warning`, LEFTY FLIP opens `career_lefty_flip_warning`; Back responds go_back to `career_pause_fs` |
| `career_audio_settings_fs` / `create_audio_settings_menu {popup = 1}` | the original popup volume screen (BAND / GUITAR / FX) with knobs, values, yeller circles and lock/unlock | Up/Down focus; Accept locks a row, Up/Down then changes volume (tags copied to main), Back unlocks, Back again responds go_back to `career_pause_options_fs` |
| `career_lefty_flip_warning` / `create_lefty_flip_warning_menu` | original CANCEL / RESTART popup | Cancel runs go_back to `career_pause_options_fs` (`CF_BACK_TO_PAUSE`); RESTART runs `menu_lefty_flip_warning_select_yes` (flips `user_options.lefty_flip_p1`) and maps to `CF_RETRY_SONG` |
| `career_calibrate_lag_warning` / `career_calibrate_lag_fs` / `create_calibrate_lag_warning_menu`, `create_calibrate_lag_menu` | original warning and in-game lag calibration screen (three rows, manual adjust, moving circles, global user-option lag tag) | Warning Cancel returns to `career_pause_options_fs`; CALIBRATE enters the lag menu. Up/Down/Accept/Back use the calibration script handlers; Back from the menu maps to `CF_RETRY_SONG` (original leaves by restarting the song) |
| `career_quit_warning_fs` / `career_restart_warning_fs` / `create_quit_warning_menu`, `create_restart_warning_menu` | the real popup warning menu with CANCEL / QUIT or CANCEL / RESTART, textblocks and focus handlers (including nested `ResolveScreenElementID` paths) | Back or CANCEL runs the original `menu_flow_go_back` to `career_pause_fs` and returns `CF_BACK_TO_PAUSE` (the flow VM stays on the pause screen, not Blood-drawn choices); QUIT runs the original handler and flow transition to `career_song_ended_fs`; RESTART runs the original warning handler and maps to `CF_RETRY_SONG` |
| `career_newspaper_fs` / `create_newspaper_menu` | song summary magazine with the player's character photo (`Mag_Photo_Guitarist_<name>_Outfit<o>_Style<s>`), score, stars, difficulty, streak, cash/score panels and CONTINUE / RETRY SONG / MORE STATS | Up/Down call the script's newspaper handlers; CONTINUE runs the real `career_find_newspaper_successor` (unlock screens, sponsor, cash reward, autosave or setlist); RETRY SONG is mapped to `CF_RETRY_SONG`; MORE STATS runs the real transition to `career_detailed_stats_fs` |
| `career_detailed_stats_fs` / `create_detailed_stats_menu` | the original detailed stats paper with basic stats and per-section percentages from `p1_last_song_detailed_stats[_max]` and `<song>_markers` | Up/Down scroll the stats paper; Back returns to the newspaper; CONTINUE runs `career_find_newspaper_successor`. The marker arrays are compiled from the song paks by `tools/build_qb.py`; `Play` records section marker times from `charts.bin` and per-note hit/max counts |
| `career_cash_reward_fs` / `create_cash_reward_menu` | the original gig-money sheet | CONTINUE runs `career_autosave_or_setlist`: removes result menus, plays a completion movie through the real player when one is due, sets its unlock tag, then enters autosave/venue/setlist according to the real user autosave option and `progression_unlock_tier_last_song` |
| `career_unlock_1_fs` / `career_unlock_2_fs` / `create_unlock_menu` | the original guitar unlock celebration (`CONGRATULATIONS!`, padlock, starburst, hover/twinkle animations) for each `item1`/`item2` reward | After the script's 2 s wait, CONTINUE runs `find_career_unlock_successor`, consuming each unlocked guitar in turn and moving to unlock 2, sponsor, cash, autosave or setlist |
| `career_sponsored_fs` / `create_sponsored_menu` | the tier sponsor sheet, product/logo/text art and cash payout (the lower-level script adds the sponsor cash to the band and folds `new_cash` into the displayed total) | CONTINUE enters `career_movie_fs`; `delayed_continue_or_some_crap` spawns the next continue, which runs `career_autosave_or_setlist` and the completion movie/autosave/setlist path |
| `career_movie_fs` | original `delayed_continue_or_some_crap` state | Spawns `ui_flow_manager_respond_to_action continue`, then `career_autosave_or_setlist` handles the real `PlayMovieAndWait` completion movie |
| `career_autosave_fs` / `career_autosave_boss_confirmation_fs` | original autosave flow states; `memcard_sequence_begin_autosave` is replaced by a shell that runs `waitandfinishautosave` while the hosts own persistence, and the tag watcher shows the PS2 CHECKING/SAVING/SAVE SUCCESSFUL dialog (`save_dialog.blood`) over the next screen | With `user_options.autosave = 1`, the flow manager reports save success on the next frame and continues to venue select or setlist (or the boss confirmation screen); with `autosave = 0`, the predecessor state skips autosave. The flow VM itself is not blocked; the tag-change autosave request opens the dialog (`docs/PERSISTENCE.md`) |
| `career_beat_game_fs` / `create_beat_game_menu` | plays `singleplayer_end` through the real `PlayMovieAndWait`, then the original YOU BEAT GUITAR HERO III band/difficulty/motivation/cheat screen and scrolling band name | CONTINUE enters `career_newspaper_fs`; input is ignored while the movie is active |
| `career_encore_confirmation_fs` / `create_encore_confirmation_menu` | encore stars, score, cash and PLAY ENCORE / LEAVE | Up/Down use the script vmenu; PLAY ENCORE locks the flow around the handler, maps to `CF_START_SONG` on the next `Progression.next_tier/next_song_count` slot and starts that song through Blood; Back/LEAVE runs the original quit handler to `career_newspaper_fs` |

The real flow manager owns every screen's lifecycle and every transition that
does not enter gameplay or the host's loading path: band name/choose band to
difficulty select, difficulty to character select/hub, character
select/hub/outfit/guitar round trips, venue to setlist and back, setlist boss
help, newspaper to unlock/sponsor/cash/detailed stats,
unlock/sponsor/movie/autosave chains, beat game to newspaper, pause to
options/audio/lefty/calibration and back, quit warning to song ended, and
song-ended/fail New Song to autosave/venue/setlist. The bridge maps only the
chosen song, retry/restart/lefty/calibration/restart-mapped actions to Blood's
`CF_START_SONG`/`CF_RETRY_SONG`, resume to `CF_RESUME`, practice/tutorial setup
to `CF_START_SONG`, pause-warning cancels to `CF_BACK_TO_PAUSE`, and the
VISIT STORE switch to the options store VM (Back uses `SUB_STEP_BACK_CAREER`
and rebuilds the career hub). Sound events the scripts queue are drained into
the menu SFX queue.

`create_boss_confirmation_screen` (`menu_boss_confirmation.qb.q`) is still
compiled and tested standalone (its PLAY BOSS BATTLE? / YES / NO text and menu
draw), but no career flow state references it on this disc;
`career_battle_help_*` is the live boss confirmation/help path.

Not run on this path: the defined but unreferenced
`career_video_settings_fs` / `career_controller_settings_fs` states (no action
in `career_menu_flow.qb.q` leads to them), the pause DEBUG MENU (ignored),
full practice/tutorial gameplay after the warning/setup scripts, and the
``career_controller_settings_calibrate_lag_warning`` state. Career boss
battles and co-op career have their own sections above. OPTIONS MANAGE BAND
and the store picker are documented in docs/OPTIONS.md.

### Movies

`port/src/movie.blood` and `port/src/movie_cmds.blood` provide the real
slot-0 movie player (`docs/MOVIES.md`). The career scripts call the disc's
`PlayMovieAndWait`, so:
- `create_select_venue_menu` plays `singleplayer_01` on the band's first venue
  visit (and sets `first_venue_movie_played`);
- `career_autosave_or_setlist` / `create_setlist_menu` play the tier completion
  movie (`singleplayer_02`..`singleplayer_08`) and set the movie tag unlocked;
- `create_beat_game_menu` plays `singleplayer_end`;
- the guest `PlayMovieAndWait` command is a CFUNC hook and starts the same
  movie player when a script calls it directly.

The host draws the active movie over the frame; career input is gated while
`sub_vm.movie.active` is true, and tests advance/kill the movie state
deterministically. `pre_movie_cleanup` and `post_movie_reset` remain no-op
build replacements because the port movie player has no pak/scene heaps and
the flow manager stays real. The career movie/transition tests still run the
real `PlayMovieAndWait` state changes and the slot-0 movie clock; the host's
PSS decode timing/audio sync was not remeasured (browser timing not measured).

## Original tags written and read

The active difficulty lives in the original global-tag names, so the store
scripts and any script-side reader see the same sections/keys:

| Section | Keys |
|---|---|
| `career_song<i>_tier<t>` (`i` = slot+1, `t` = tier 1..8) | `unlocked` (0/1), `stars` (0..5), `score` (best), `percent100` (0/1) |
| `careertier<t>` | `unlocked`, `complete`, `encore_unlocked`, `boss_unlocked`, `num_songs_to_progress` |
| `career_<easy\|medium\|hard\|expert>` | `complete` (career finished on that difficulty) |
| `Progression` | `current_band`, `current_difficulty` (name `easy`...), `current_gamemode` (`p1_career`), `current_tier`, `current_song_count`, `boss_song`, `encore_song`, `next_tier`, `next_song_count` |
| `band<1..5>_info_p1_career` | `cash`, `name`, `first_play`, `first_battle_play`, `first_venue_movie_played`, `hendrix_achievement_<difficulty>` |
| `achievement_info` | `total_cash_in_career_mode`, `total_notes_in_career_mode`, `total_points_in_career_mode`, `total_points_in_career_mode_<difficulty>` (plus the store's initialised counters) |
| `<item id>` (`ITEM_ID`) | `unlocked`, `unlocked_for_purchase` (the store's tags; rewards/characters set `unlocked_for_purchase = 1`) |
| `bonus_song25_tier1`, `thrufireandflames` | `unlocked = 1` when tier 8 is finished |
| `venue_<zone>` and `p1_career_band<band>_<difficulty><zone>` | `unlocked = 1` when a tier/venue opens |
| `<movie id>` | `unlocked = 1` when a tier's completion movie is earned; the reward chain then plays it through the real movie player |
| `<song>_<difficulty>` | `achievement_gold_star = 1` on a 100% note run (as `Progression_SongWon`) |

New-save values match `setup_setlisttags` / `setup_tiertags`: tier 1 is
unlocked with `defaultunlocked = 4` (songs 1..4 unlocked, the encore locked),
all other tiers locked, `stars`/`score`/`percent100` 0,
`num_songs_to_progress = 4` until the first check writes the difficulty's
required 3/3/4/4 minus passed songs; `venue_z_party` and the band's
`...easy`/current difficulty tier-1 venue tag are unlocked. Band info and
`achievement_info` fields are seeded as in `setup_bandtags` /
`setup_achievement_tags` (the store's `store_init_tags` seeds the item tags,
cash, name, `first_play`, counters and player params).

### Per-difficulty snapshots

The original keeps separate career progress per band/difficulty in engine
`PushGlobalTags` stacks. Here each difficulty also has a compact set of
ordinary global tags in the main VM, so it survives difficulty switches and is
part of the tags a save writes:

- section `career_saved_<0..3>`:
  - `ready = 1`, `meta` (bit 0: career complete);
  - `tier<t>` packed: bit 0 unlocked, bit 1 complete, bit 2 encore_unlocked,
    bit 3 boss_unlocked, bits 8..15 `num_songs_to_progress`;
  - `s<n>` packed for the 42 career songs in setlist order: bits 0..2 stars,
    bit 3 unlocked, bit 4 percent100, bits 5..31 best score.

`set_difficulty` saves the root tags into the old difficulty's snapshot and
loads the new one into the root tags; every won song saves the snapshot. The
root `career_*` tags always mirror the selected difficulty.

### Persistence hooks

The tags live in `MenuState.vm.global_tags` (main VM), which is the existing
global tag store. Nothing is written to a memory card here. When a save
implementation applies loaded tags to the main VM, call
`gh3.qb.menu_after_load(mut s)` (or `gh3.career.after_load(mut s.vm)`): it
first runs `store_init_tags` to fill any store/career defaults missing from an
older save (existing tags win), mirrors the active difficulty from its
snapshot, and marks the store tags as already seeded. Both the native/web
boot restore and the in-game LOAD path go through `gh_save_restore`, which
now calls `menu_after_load`. This also repairs older saves whose
`character_<profile>_player_<p>_guitar_tags` sections lack
`current_outfit`/`current_style`; without those fields the original
`do_character_hub_dirty` script's `change structurename = <player_status>
outfit = <current_outfit>` has no value and the career VM stopped with a
black screen. `menu_enter_career` / `career.ensure_tags` seed only missing
state and never overwrite an existing save's tags. The career flow step now
also drops back to the main menu if the VM reports a script error instead of
leaving the black footer-only screen up.

## Rules

- **Stars**: `Progression_SongWon`: 5 from `score >= base_score * 2.8`, 4 from
  `>= base_score * 2`, otherwise 3 (`campaign.song_stars`, same float compare
  as `gh3.play.stars`). A won **boss** song is forced to 5 stars before the
  comparison and before cash, as in `Progression_SongWon`.
- **Pass**: a song passes with **more than 2 stars** (`stars > 2`, so 3+).
  `SONGS_TO_PROGRESS` is 3 on easy/medium and 4 on hard/expert (career row).
  `Progression_CheckSongComplete` counts every song of the tier with >2 stars
  and writes `num_songs_to_progress` to the tier tag.
- **Order in a tier**: enough passed songs -> boss song opens (if the tier has
  boss, slots: boss before encore) -> pass boss -> encore opens (if any) ->
  pass encore -> tier complete -> next tier and its venue open. Tier 8 has a
  boss (`bossdevil`) and no encore. The graph is the atom order of
  `GH3_Career_Progression`.
- **Cash**: only when best stars of the song increase, only on the career
  setlist, not on a `nocash` tier (no career tier has the flag on the disc, the
  rule is still checked). The 24 rows of `Cash_System_rules` are
  `campaign.CASH_*`; a boss win pays the 0 -> 5 row. Cash is added to
  `band<band>_info_p1_career.cash`, which THE STORE reads and debits.
- **Score/percent**: best score only rises; 100% notes sets `percent100 = 1`
  and `<song>_<difficulty>.achievement_gold_star = 1`.
- **Achievements**: every won career song adds notes, score and the cash
  awarded to the `achievement_info` counters (and score to the difficulty's
  counter), and updates the band's per-difficulty Hendrix lefty tag as
  `Achievements_SongWon`. Finishing a career sets
  `hendrix_achievement_lefty_off/on` when that band tag is 0/1, as
  `Progression_TierComplete`.
- **Boss characters**: winning `bossslash`, `bosstom` or `bossdevil` sets
  `unlocked_for_purchase = 1` on the matching first three `Secret_Characters`
  items (Slash, Morello, Satan) and reports it on the result screen. The
  boss battle itself (two charts, battle cards, attacks, Death Drain) is in
  `docs/GAMEPLAY.md`; the game calls `career.song_won` only on a final boss
  win. On the first `bossdevil` win the result is not recorded: the game
  shows "Now Finish Him!" for 3 s and restarts bossdevil at marker 37
  (`336682 ms`) with the player's score/health kept and the boss reset; the
  second win runs the normal career result, unlocking Lou, completing tier 8
  and unlocking bonus song 25. Failing/retrying during that phase starts a
  fresh song (both stages again).
- **Tier complete**: sets `careertier<t>.complete = 1` and unlocks all regular
  songs of the next tier, `careertier<t+1>.unlocked = 1`, the next venue tags,
  and (for encore tiers) the completion movie's `unlocked` tag. Tier 8
  (`finished_game`): sets `career_<difficulty>.complete = 1` and unlocks bonus
  song 25 (`bonus_song25_tier1` and `thrufireandflames`).
- **Rewards**: the 16 `REWARD_*` rows (`REWARD_COOP = 0` is career; all eight
  are secret guitars). Finishing tier 8 on difficulty `d` unlocks the
  `REWARD_FIVE_STARS = 0` item; `Progression_CheckSong5Star` (all tiers
  unlocked and every non-boss song, encores included, at 5 stars) unlocks the
  `REWARD_FIVE_STARS = 1` item for `d`. Both only set
  `<item>.unlocked_for_purchase = 1` (the item is **for sale**, not owned).

## Store integration

`store_init_tags` seeds the store; `store_ensure_tags` now leaves an existing
band cash tag alone so entering the store after a career (or after a load)
cannot reset earned cash or purchases. `menu_enter_career` seeds the store
first, then the career state. Tests buy a store guitar with cash earned by a
career song, buy a store song with career tags present (the script's
`progression_push_current`/`pop_current` round trip keeps the career root tags
and updates `bonus_song1_tier1` and the song's `unlocked`), and check that a
career reward instrument is `unlocked_for_purchase` and affordable. The
captured store hub after one 5-star easy song shows `$300`.

## Co-op career

Main menu **CO-OP CAREER** (index 1) opens `gh3.coopcareer` rules and a
second flow VM (`MenuState.sub_vm`, `SUB_COOP_CAREER`) running the disc's
`coop_career_*` scripts. Rules and tags are in `port/src/coop_career.blood`;
the bridge is `port/src/coop_career_script.blood`. Single-player career state
and the `career_*` tags are untouched.

### Screens that run

The original flow manager and these scripts run in a persistent co-op flow VM
(the VM is kept across menu-internal transitions; only external entries and
fallbacks build a fresh VM). `ui_flow_manager_state[0]` and `[1]` let both
players drive the split character-select and hub flows at the same time.
`CoopState.flow_focus`/`flow_focus2` and `flow_ui`/`flow_ui2` hold each
player's cursor and inline submenu; `coop_sync_state`/`coop_sync_tags` copy
tags back to the main VM after each step and tick.

| Flow state / script | What runs |
|---|---|
| `coop_career_select_difficulty_fs` / `create_select_difficulty_menu` | both `vmenu_select_difficulty` (P1) and `vmenu_select_difficulty2` (P2). Up/Down on either pad move its own cursor and `g_sd_p1_ready`/`g_sd_p2_ready` accept independently; when both are ready the script's 0.5 s wait calls `coop_career_select_difficulty_flow_state_func`, which splits into character select (first play) or the hub |
| `coop_career_character_select_fs` / `create_character_select_menu` | one menu per player (`vmenu_character_select_p1`/`p2`); P1 or P2 can accept first and enter their own hub while the other stays on character select; moves write `player1_character_params` / `player2_character_params` (`character_id`, outfit/style defaults) |
| `coop_career_character_hub_fs` / `create_character_hub_menu` | P1/P2 hubs with PLAY SHOW, CHANGE CHARACTER, CHANGE OUTFIT, CHANGE GUITAR, CHANGE BASS (and BACK); both players must press PLAY SHOW (`p1_ready`/`p2_ready`); the script waits one second and enters venue select |
| `coop_career_select_outfit_fs` / `create_select_outfit_menu` | outfit list and the inline style submenu (`vmenu_outfit_style_menu_p1/p2`); choosing persists `outfit`/`style` and the character tags |
| `coop_career_select_guitar_fs`, `coop_career_select_bass_fs` / `create_select_guitar_menu`, `create_select_bass_menu` | guitar/bass brand select plus the inline finish submenu (`vmenu_guitar_finish_menu_p1/p2`); choosing persists `instrument_id`, `current_instrument` and the selected guitar/bass tags. Free brands have one finish, so the script auto-selects it; tests unlock a second finish to exercise the submenu |
| `coop_career_select_venue_fs` / `create_select_venue_menu` | venue posters, Up/Down scrolling, Back; on the first visit the script plays the initial `coop_01` movie through the real movie player, unlocks it and marks `first_venue_movie_played`; accepting opens the setlist. The chosen venue (`current_level`, co-op tier 1 = `load_z_dive`) reaches `CoopState.level`/`MenuState.level`/main VM globals and drives the gameplay stage (`Game.level`) |
| `coop_career_setlist_fs` / `create_setlist_menu` | all 7 co-op tiers and their rows, stars, scores, cash, ENCORE labels and locked rows; Up/Down launch `pad_up`/`pad_down`, Enter runs `setlist_choose_song` and opens choose-part; Back returns to the venue screen. The completion movie is played by the reward flow below |
| `coop_career_choose_part_fs` / `create_choose_part_menu` | both `si_vmenu_p1` and `si_vmenu_p2`; P1 accepting guitar moves P2 off the same index to rhythm and locks P2's cursor; both ready on different parts continues through `default_loading_screen` and reads `player1_status.part` / `player2_status.part` into `CoopState.p1_part`/`p2_part` (`CF_START_SONG`) |
| `coop_career_play_song_fs` | gameplay is Blood's PLAY phase; the menu VM stays in this state so pause and results use the real flow actions |
| `coop_career_pause_fs`, `coop_career_pause_options_fs`, `coop_career_audio_settings_fs`, `coop_career_calibrate_lag_fs`, `coop_career_lefty_flip_warning` | original pause frame, bunny flame, pause menu, options menu (SET AUDIO, CALIBRATE LAG, CALIBRATE WHAMMY/STAR POWER rows when the script creates them, LEFTY FLIP, BACK), audio settings (band/guitar/sfx volume, stereo, lock), lag calibration and lefty warning. Resume maps to the flow's `select_resume` (`CF_RESUME`); Restart/Quit open the real warning sets and confirm into `CF_RETRY_SONG` or song-ended; cancels use `go_back` |
| `coop_career_newspaper_fs`, `detailed_stats_fs`, `cash_reward_fs`, `sponsored_fs`, `movie_fs`, `unlock_1_fs`/`unlock_2_fs` | `create_newspaper_menu` with both players' summaries and CONTINUE / RETRY SONG / MORE STATS; `create_detailed_stats_menu` with both players' star-power and section-note arrays (Back returns to the newspaper, Continue follows the successor); `create_cash_reward_menu`; `create_sponsored_menu`; `create_unlock_menu` (two-item queue); the delayed `coop_career_movie_fs` / `coop_career_autosave_or_setlist` pair plays the tier completion movie through the real movie player and unlocks its tag; `coop_career_autosave_fs` runs the original autosave shell |
| `coop_career_encore_confirmation_fs` / `create_encore_confirmation_menu` | after the third regular song passes: stars, cash, crowd and PLAY ENCORE / LEAVE. The script has its own multi-second intro before `g_encore_ready`; PLAY ENCORE advances the Progression `current_tier`/`current_song_count`/`current_transition = encore` tags and starts the encore slot (`CF_START_SONG`); LEAVE goes to the newspaper |
| `coop_career_fail_song_fs` / `create_fail_song_menu` | Up/Down, RETRY SONG (`CF_RETRY_SONG`), PRACTICE/TUTORIAL mapped to the setlist (`CF_OPEN_MENU`; setup not ported), NEW SONG runs autosave/setlist, QUIT closes the co-op flow |
| `coop_career_song_ended_fs` / `create_song_ended_menu` | Pause -> Quit opens the authored screen over the paused song: RETRY SONG, NEW SONG (autosave/setlist) or QUIT (`CF_BACK_MAIN`); Back returns to the co-op pause overlay |
| `coop_career_beat_game_fs` / `create_beat_game_menu` | shown after tier 6 is complete; the script calls `PlayMovieAndWait singleplayer_end` itself, then draws the band name, difficulty and cheat hint from `Beat_Game_BG` (art index 651); CONTINUE goes to the newspaper |
| `coop_career_unlock_1_fs`, `coop_career_unlock_2_fs`, `coop_career_sponsored_fs` | the original unlock/sponsor chain: each unlock screen consumes one `progression_unlocked_guitar` item and moves the next one forward; CONTINUE selects unlock 2 when another item is queued, otherwise sponsored, cash, autosave or setlist |

Ordering rules kept from the scripts: a tier-completing win is sponsored
(`Progression_TierEncoreComplete`), so the newspaper successor is
`unlock* -> sponsored -> movie_fs -> autosave -> venue select`; cash is not
shown on a tier-completing win. `coop_career_beat_game_fs` plays
`singleplayer_end` and clears `progression_play_completion_movie`, so the
following newspaper does not replay it. `coop_career_movie_fs` is a real
flow state whose `create` schedules a delayed continue; `coop_career_autosave_or_setlist`
plays the completion movie (`PlayMovieAndWait`), unlocks the movie tag and
clears the flag before choosing autosave or setlist.

Workarounds/host boundaries:
- `start_song`, `start_encore`, `restart_song` and `career_restart_song` are
  no-ops in the menu VM (Blood owns the song load/restart). The bridge sees
  the flow enter `coop_career_play_song_fs` and returns `CF_START_SONG`,
  `CF_RETRY_SONG` or `CF_RESUME`; `start_encore`'s Progression tag updates and
  `current_transition = encore` are applied there from the script's
  `next_tier`/`next_song_count` tags. The choose-part and warning loading
  screens run as the flow's `transition_screen`, and `Game.loading`
  (`loading.blood`) reuses the resulting `loading_screen_container` in
  `sub_vm` during WAIT (freezing its VM until audio is ready, then letting the
  flow's 0.3 s destroy fade play over PLAY); `start_encore`'s own loading
  screen and `restart_gem_scroller` belong to the gameplay host.
- Pause RESUME's authored handler is `gh3_start_pressed`, which expects the
  engine's `GameIsPaused` state; the bridge directly sends the flow action
  `select_resume`. `coop_career_song_ended_fs`'s authored Back points at
  single-player `career_pause_fs`; the bridge rebuilds the co-op pause state
  in the same VM (documented workaround).
- The 2-player branch creates the outfit-style and guitar-finish rows with
  `hide`; `screen.blood::show_hidden_menu_children` reveals them when the
  submenu has no focusable rows. `generic_select_monitor_p1_changed` /
  `p2_changed` are cleared after each co-op tick/step so the hub's Play Show
  does not hang in `generic_select_monitor_finish`.
- `create_guitarist` is a success no-op (no composite 3D preview model), so
  the split character/hub/outfit/guitar screens show the original 2D menus and
  backgrounds over black rather than the 3D guitarist; camera/ControlScripts
  are state-only. The co-op choose-part poster and highlight art was appended
  to `art.bin` (`menuscreens/instrumentselect`) so its screen draws with no
  missing textures.
- `memcard_sequence_begin_autosave` is stubbed to schedule
  `waitandfinishautosave` in the autosave shell; no physical memory-card UI is
  shown and the host keeps persistence through the main VM's tags.
- Not ported/reachable yet: select controllers, choose/enter band name,
  practice/tutorial setup from co-op fail (mapped to the setlist), the debug
  menu row (it appears because button cheats are on in the test VM), and the
  unreachable video/controller settings flow states. The bridge handles the
  global `calibrate_whammy_bar_fs` / `calibrate_star_power_trigger_fs` states,
  but the pause options screen only creates those rows for a guitar controller
  (`IsGuitarController` is false for pads/keyboard here), so those paths are
  not exercised.

### Rules

- **Setlist**: 7 co-op tiers (`SETLIST_COOP`): 6 progression tiers of 4
  regular songs + one `encorep2` song (no bosses), and tier 7 (`nocash`) with
  14 songs unlocked when tier 6 completes; 44 songs total.
- **Difficulty**: progression, cash and snapshots use the **minimum** of the
  two difficulties (`progression_getdifficulty`, `get_minimum_difficulty`).
  Passing needs `SONGS_TO_PROGRESS` = 3/3/4/4 songs of the tier with >2
  stars (co-op row).
- **Stars/score**: `Progression_SongWon`'s `p2_career` branch stores
  `new_stars = (player1_status.stars + player1_status.stars) / 2` (P1's stars
  twice), and `new_score = p1_score + p2_score`. The port computes P1 stars
  and P2 stars only for the summary, stores P1's stars, and stores the sum.
  `percent100` and `achievement_gold_star` use only P1's notes (the gold star
  tag is only set for p1_quickplay/p1_career, so not here).
- **Cash**: only when stars improve and the tier is not `nocash`; the row is
  `CASH_*` at the minimum difficulty, old stars -> new stars. `get_current_band_info`
  is hard-coded to `p1_career` in the script, so co-op credits
  `band<N>_info_p1_career.cash` and sets its `first_play = 0`, even though
  the mode is `p2_career`; the store reads that band's cash. `p2_career`
  does not update the career achievement totals in `Achievements_SongWon`.
- **Co-op achievements**: `beaten_coop_as_lead`/`beaten_coop_as_rhythm` is
  set on the song's plain `<song>` section from P1's part (P1 is the primary
  controller; the other branch chooses P2's part when P2 has the primary
  controller).
- **Tier complete**: sets `coopcareertier<t>.complete = 1`, unlocks the next
  tier and its regular songs, opens the next venue with
  `venue_<zone>` and `p2_career_band<band>_<p1diff><zone>`, and sets
  `Progression_TierEncoreComplete`'s sponsored/movie flags. Tier 6
  (`finished_game`): sets `coopcareer_<p1diff>.complete = 1` (P1 difficulty),
  opens tier 7 (`coopcareertier7.unlocked/complete = 1`) with all 14 songs
  unlocked, and records the `singleplayer_end` request handled by the
  beat-game screen. Co-op does **not** unlock `bonus_song25_tier1`,
  `thrufireandflames`, or the Hendrix lefty tags (the script guards those on
  `p1_career`).
- **Rewards**: co-op's `Progression_UnlockGuitar` atoms use
  `REWARD_COOP` rows: finishing tier 6 on the minimum difficulty unlocks that
  difficulty's `for_difficulty` bass, and all 44 co-op songs at 5 stars
  unlocks its `for_stars` bass, each as `unlocked_for_purchase = 1` (for
  sale, not owned).
- **Movies**: the movie tag is unlocked by `create_setlist_menu` after
  `PlayMovieAndWait`, not at win time.

### Tags

| Section | Keys |
|---|---|
| `coopcareer_song<i>_tier<t>` (`i` 1.., `t` 1..7) | `unlocked`, `stars` (0..5), `score` (best = p1+p2), `percent100` |
| `coopcareertier<t>` | `unlocked`, `complete`, `encore_unlocked`, `num_songs_to_progress` |
| `coopcareer_<easy\|medium\|hard\|expert>` | `complete` (tier 6 finished, P1 difficulty) |
| `Progression` | `current_band`, `current_difficulty` (P1), `current_difficulty2` (P2), `current_gamemode` (`p2_career`), `current_tier`, `current_song_count`, `encore_song`, `next_tier`, `next_song_count` |
| `band<N>_info_p1_career` | `cash` and `first_play` (co-op writes P1's band info; `band<N>_info_p2_career` is seeded only) |
| `p2_career_band<band>_<p1diff><zone>` and `venue_<zone>` | `unlocked = 1` |
| `<movie id>` | `unlocked = 1` after the completion movie plays |
| `<item id>` | `unlocked_for_purchase = 1` for co-op reward basses |
| `<song>` | `beaten_coop_as_lead` or `beaten_coop_as_rhythm` |

New tags are seeded like `setup_setlisttags`/`setup_tiertags`/`setup_bandtags`
for `p2_career`: tier 1 unlocked with 4 regular songs, others locked, venue
`venue_z_dive` and `p2_career_band1_easyz_dive` open, P2 band info cash 0 /
name empty / `first_play = 1`. The shared store/career seeds are the same as
single player.

### Per-effective-difficulty snapshots

Like the career snapshots, each effective difficulty (0..3 = min of P1/P2)
keeps compact tags in `coopcareer_saved_<d>`: `ready`, `meta` (bit 0 career
complete), `tier<t>` packed (`unlocked`, `complete`, `encore_unlocked`,
`num_songs_to_progress`), and `s<n>` packed for the 44 co-op songs in setlist
order (`stars` 0..2, `unlocked`, `percent100`, best `score` in bits 5..31).
Switching to a different difficulty pair saves the current root tags and
loads the snapshot for the new minimum, so P1 easy/P2 expert and P1 easy/P2
medium share the easy snapshot; P1 medium/P2 hard uses medium's.

### Two-player gameplay

`Game.begin_coop` starts two `gh3.play.Play` instances and two
`gh3.highway.Highway` views with each player's difficulty and chart part.
`Play.start_part` selects the chart arrays: part 0 guitar (base record), 1
rhythm, 2 co-op guitar, 3 co-op rhythm (`charts.bin` extension, see
`CONTRACT.md`); when a song has `coop_notes` (`one` and `thrufireandflames`
on this disc), lead/rhythm map to co-op guitar/rhythm, otherwise lead/rhythm
map to the regular guitar/rhythm arrays. The extension also carries rhythm
arrays for 73 songs; `rhythm_track` is only the song-list display flag (six
songs).

- Both players have separate score, streak, multiplier, notes and health.
  `CrowdDecrease` in co-op lets each player's health go below zero and fails
  the song only when `(health1 + health2) / 2 <= 0`; both Health meters start
  at 1, No Fail is bypassed in co-op career, and a failed song enters the
  co-op fail screen.
- Star power gains are **shared**: increase is added to the player's meter
  and mirrored to the partner (`gain_out`/`add_mirrored_power`); drain is
  16.6666 per measure and whammy adds 2.5 per beat while in co-op
  (`star_power_drain_rate_coop` / `star_power_whammy_add_coop`). Star power
  activation remains per player.
- The shared co-op HUD follows `coop_career_hud_2d_elements` (scale 0.75,
  score body at (730,13), rock at (730,440), note counter at (750,73),
  lights/nixies around the rock meter, `HUD_2P_C_*` textures and needle
  range ±74 degrees) and shows the combined score, average health and the
  sum of both streaks (`hud_gameplay.blood`'s `UpdateScoreFastPerFrame`
  co-op branches).
- Two highways: P2 side offset +235 (P1 -235), 2P height/profile
  (docs/HIGHWAY.md), each player's own chart and gems.
- Inputs: P1 is the existing host input; P2 has its own `input2`/`whammy2`/
  `tilt2` in `gh_tick`. Keyboard: P1 unchanged; P2 `H J K L ;` frets, `N/M`
  strum, `P` star power, `I/K/J/L/U/O` menus. A second controller is read on
  both hosts (`docs/OPTIONS.md`); the same pads/keys are used for menus
  (P2 accepts its difficulty and both pads can be used on the co-op screens
  only where the scripts read the second device).
- Co-op songs with `coop_notes` use the `_coop` audio stems
  (`<song>_coop_{guitar,song,rhythm}.ogg`, built by `tools/build_songs.py`);
  other songs use the normal stems.

Not compared yet with PS2 co-op footage; the two-highway geometry and the
split character/hub/outfit/guitar screens (which lack the 3D preview model)
are the main visual/behavioural things to check by ear and eye. The
choose-part screen now lets P1/P2 pick lead/rhythm or guitar/bass. Still not
ported: practice/tutorial setup from co-op fail (mapped to the setlist),
select controllers/choose band/enter band name and the unreachable video/
controller settings states; autosave uses the original shell with a stubbed
memory-card sequence. The completion/new-song/beat-game movies are visibly
played by the shared movie player; no PS2 movie timing was compared.

## Quickplay unlock mirror

Career tier/song unlocks also open the same songs in the quickplay
`GH3_General_Songs` list (`gh3.quickplay.unlock_in_quickplay` from
`unlock_song_tag`, matching `Progression_UnlockTier`'s quickplay
`Progression_UnlockSong` call). Quickplay itself is described in
`docs/QUICKPLAY.md`; its saves use the same main VM tag store.

## Shared changes


- `port/src/venue.blood` (new): `gh3.venue` maps the scripts' `load_z_*`
  level keys to `stage_meta` venue indices and reads/writes
  `$current_level`/`$g_last_venue_selected` across the active VM,
  `MenuState.level` and the main VM (fresh-VM shell default artdeco rejected);
  `seed_active_vm` gives a fresh flow VM the last selected venue.
- `port/src/stage_draw.blood`: `view_at`/`render` take the selected level and
  use that venue (falling back to `venue_of(song)`); `band_game.draw` and
  `game.draw_song` pass it; tests cover selected venue vs tier fallback.
- `port/src/state.blood`, `game.blood`: `Game.level` (selected `load_z_*`),
  captured in `start_song_request` from `MenuState`/active VM; menu ticks
  seed/refresh the selection; `gh_set_venue(g, venue)` test/capture export.
- `port/src/menu_game.blood`: `MenuState.level`.
- `port/src/career_script.blood`, `coop_career_script.blood`: sync the chosen
  venue into `MenuState.level` and the main VM globals.
- `port/native/capture.c`, `gh3.h`, `tools/capture.sh`: `-v <venue>` option
  (uses `gh_set_venue`).
- `tools/build_stage.py`: validates every venue's base camera group has
  usable world cameras of the closeup/mid/longshot/stage types and rejects a
  playable song without camera notes; all 8 venues/playable songs pass.
- `port/src/career.blood`: unchanged career rules/tags; added `last_score`,
  `last_base_score`, `last_notes_hit`, `last_notes_total`, `last_best_run`,
  `last_health` and `flow_focus` on `CareerState` to feed the reward scripts'
  `player1_status` and UI cursor. `last_*` values are filled on WON/FAILED.
- `port/src/career_script.blood` (new): seeds `sub_vm` globals/tags
  (`seed_career_vm`, `replace_vm`, `status_set`), starts the real flow
  manager, lays out/focuses screen menus, dispatches pad edges
  (`career_flow_step`), enters flow states (`career_flow_on_won`,
  `career_flow_on_failed`, `career_flow_on_song_ended`,
  `career_flow_enter_setlist`), steps the VM (`career_flow_tick`) and maps
  results (`CF_NONE`, `CF_BACK_MAIN`, `CF_START_SONG`, `CF_RETRY_SONG`,
  `CF_OPEN_MENU`).
- `port/src/career_cmds.blood` (new): CFUNC 151..177 implementations and movie
  state.
- `port/src/qb.blood`: `MAX_PARAMS` 96, `MAX_DEPTH` 12, `MAX_THREADS` 12,
  `MAX_GLOBALS` 1600, `MAX_TAG_FIELDS` 2048, `MAX_PUSHED_TAGS` 2048;
  `RSTRING_SLOT` 208 (the beat-game message is 193 bytes), `Vm` fields
  `last_movie`/`movie_plays`; `array_item`; `:getprops`;
  `GetGlobalTags` params; `structure_contains` local-name lookup; the
  relative-`pos` pair nudge in `arg()`; `PlayMovieAndWait` is the disc
  script and drives the real movie player (docs/MOVIES.md).
- `port/src/screen.blood`: `MAX_ELEMENTS` 512 (setlist rows with stars/scores),
  `TEXT_STORE_SIZE` 32768, child auto-layout on menu add, `K_TEXT` name global
  strings, `set_rstring_text`, `morph` dims rules for textblocks, textblock
  `internal_scale` wrapping/height, non-negative font spacing, material
  properties ignored, extra element fields.
- `port/src/menu_script.blood`: texture table 254 -> 344 entries (career art
  and 90 character photos); textblock `internal_scale` drawing.
- `port/src/menu_game.blood`: `SUB_CAREER=17`, `SUB_COOP_CAREER=18`,
  `ACT_COOP_CAREER=5`, `MENU_CAREER_RESULT=6`, `menu_enter_career_flow`,
  `menu_enter_coop_career_flow`, `MenuState.coop`.

- `port/src/career.blood`: career rules/tags; added `CareerState.level`,
  `flow_state`, `flow_ui`, `last_sp_phrases_hit/total`,
  `last_section_count`, `last_section_hits/max`, and `venue_level(tier)`.
- `port/src/career_script.blood`: seeds every script global and tag from
  `CareerState`/main VM, drives the real flow manager, dispatches pad edges,
  syncs tags and `player1_character_params` back to the main VM, maps only
  song start/retry/restart/pause-cancel results and enters result/warning
  states (`career_flow_on_won`, `career_flow_on_failed`,
  `career_flow_on_quit_warning`, `career_flow_on_restart_warning`,
  `career_flow_on_song_ended`, `career_flow_enter_setlist`).
- `port/src/career_cmds.blood`: CFUNCS 188..221 (222 entries): guitar
  brand/finish/index native commands, progression
  difficulty/loading shells, `OnExitRun` (now deferred on the calling script
  frame and run when that script returns), `getsingletag`, and 3D
  camera/shadow state no-ops. Nested `ResolveScreenElementID` accepts
  `{ base child = { index child = local_id } }`.
- `port/src/qb.blood`: `MAX_GLOBALS` 1600 (career markers/flow state),
  `MAX_DEPTH` 12, `MAX_THREADS` 12, `MAX_TAG_FIELDS`/`MAX_PUSHED_TAGS`
  **2048**, `MAX_TEXTURES` 521; `Frame.on_exit`/`Thread.on_exit_params` for
  `OnExitRun`; runtime strings can span consecutive `RSTRING_SLOT`s up to 512 bytes
  (long beat-game messages); `FormatText` resolves name components naming
  globals; `$<non-name>` yields the value; pair/vector indexing; `$`/var
  defaults; `set_global_int_array`.
- `port/src/screen.blood`: element tags moved to a shared 256-entry pool
  (`Elem.tag_head`, `Screen.tag_pool`), shrinking every `Vm` by ~43 KB;
  `z` alias for `z_priority`; ignored properties `func`, `preserve_flip`;
  generic focus/handler lookup and `has_handlers`; `ResolveComplexID`
  nested child paths; integer divide-by-zero guard for the empty-band-name
  beat-game scroll (see guesses).
- `port/src/options_store.blood`: seeds `character_<profile>_player_<p>_guitar_tags`
  defaults and career band venue tags; `store_init_tags` also seeds all
  item unlock tags used by the career/store screens.
- `port/src/options_store_cmds.blood`: PlayIGCCam runs the guitar-select
  camera morph and exit morph ControlScripts so the 2D menu locks release;
  GetUpperCaseString accepts empty strings.
- `port/src/menu_script.blood`: texture table 510 -> 521 entries, including
  the pause menu (`GH3_Pause_bunny`, its 7 flames, `menu_pause_frame_banner`,
  `HUD_score_nixie_2a`) and `newspaper_circle`; the earlier career art mappings
  include character-select/Hub/outfit/guitar/venue/stats/unlock/sponsor art and
  `Char_Select_Hilite2`.
- `port/src/play.blood`: section marker times loaded from `charts.bin`,
  per-note section hit/max counts and `sp_phrases_total`; test chart padding
  updated to the four section words.
- `port/src/game.blood`: CAREER opens the flow VM; WON/FAILED/PAUSE/WAIT
  route through `career_flow_*`, result VM tick/draw, `apply_career_step`, and
  fill `last_*` performance fields; `CF_OPEN_MENU` updates `g.song`. CO-OP
  CAREER uses the parallel routing, dual `Play`/`Highway`, co-op HUD update
  and `gh_start_coop`; `gh_tick` now takes P2 input/whammy/tilt.
- `port/src/save.blood`: `MAX_TAGS` 512 -> 2048 for the career/store tags.
- `tools/build_qb.py`: career and co-op roots and flow globals, `load_songqpak`
  and `get_song_rhythm_track_cfunc` CFUNCS, compiler fixes (`NAME [array]`,
  negative values inside array literals).
- `tools/build_art.py`: career art, pak images, character photos and
  `Beat_Game_BG` appended after the credits (index 651).
- `tools/build_songs.py`: rhythm/co-op chart arrays in the `GH3X` extension,
  `coop_notes`/`rhythm_track` metadata and `_coop` stems.
- `port/src/coop_career.blood` (new), `port/src/coop_career_script.blood`
  (new), `port/src/coop_career_tests.blood` (new): co-op rules/tags and the
  persistent-VM flow bridge; `CoopState` adds P1/P2 phrase/section stats,
  flow cursors/submenu flags, pause device, flow states, level, pending
  transition code and difficulty sync. Tests cover difficulty -> split
  character select/hub -> outfit/style -> guitar/bass/finish -> Play Show ->
  venue `coop_01` -> setlist -> choose-part -> start -> pause/options/audio/
  calibration/lefty/quit/song-ended/retry/new song, newspaper/detailed stats/
  cash/autosave, tier completion sponsor/movie/autosave/venue/next tier, beat
  game/unlock 1+2/sponsor, fail retry and drawing.
- `port/src/qb.blood`: `MAX_TEXTURES` 512 -> 520 (co-op choose-part art);
  garbage collection traces global and pushed tag values; `set_global_int_array`
  leaves an empty array without heap when `n = 0`, and the bridge only seeds
  the four 97-entry detailed-stats arrays when MORE STATS opens the stats
  screen and clears them before leaving it (otherwise the persistent co-op
  VM ran out of its 2048-field heap at the tier-7 setlist).
  `screen.blood` clears freed element-tag values so the pool reclaims old
  menu arrays, and adds `show_hidden_menu_children` for the script's hidden
  2-player submenu rows.
- `tools/build_qb.py`: co-op flow roots, missing fail-song handlers,
  no-op gameplay/restart actions (`start_song`, `start_encore`, `restart_song`,
  `career_restart_song`) and the autosave shell stub (`memcard_sequence_begin_autosave`
  schedules `waitandfinishautosave`).
- `tools/build_art.py` and `port/src/menu_script.blood`: appended the
  `menuscreens/instrumentselect` poster/highlight images and mapped the six
  `Instrument_2p_*` texture names (texture table 510 -> 516, 780 images,
  `art.bin` 131.0 MB); earlier indices unchanged.
- `tools/career_preview.blood`: added the `coop-*` cases (difficulty,
  characters, hub, outfit/style, guitar/finish, bass, venue, setlist,
  choose-part, pause, detailed stats) so captures use the real `qb.bin`/
  `art.bin` and can be compared visually.
- `port/src/play.blood`, `port/src/highway.blood`, `port/src/hud.blood`,
  `port/src/state.blood`: `start_part`, co-op chart/fail/star mirror, 2P
  highway geometry, co-op HUD, `Game.play2`/`hw2`.
- `port/native/*`, `port/web/main.js`: P2 input, `gh_tick` P2 arguments,
  `-i2` capture script, co-op stems.
- `port/src/career_screen.blood`: removed.
- `port/src/options_sub.blood`, `options_store.blood`: store entry can now
  run from the career hub with `store_from_career` / `store_came_from =
  p1_career`; `SUB_STEP_BACK_CAREER` rebuilds the career hub. `menu_game.blood`
  gained `store_from_career`; `game.blood` got `CF_RESUME` and the
  `career_pause_fs` / store-back / practice-start paths.
- `tools/career_preview.blood` and `tools/career_preview.sh` (new): build one
  career screen or flow scenario from the generated `qb.bin`/`art.bin` and
  write `tmp/careerpreview/report.txt` and `career.bmp` (used for the captures
  below); not part of the game.
  fill `last_*`/section performance fields; in a career song PAUSE opens the
  real `career_pause_fs` flow screen (Resume/Options/Restart/Quit and its
  warnings); non-overlay flow results switch back to the menu phase; movies
  gate input. Co-op pause keeps its two Resume/Quit choices.
- `port/src/save.blood`: `MAX_TAGS` 2,048 for the career/store tags.
- `tools/build_qb.py`: current build output is 892 scripts, 1,347 globals,
  2,173,038 bytes; career roots/globals, markers from song paks, CFUNCS
  188..221, replacement scripts
  (`create_guitarist`, `setup_character_hub`, `kill_gem_scroller`,
  `memcard_sequence_begin_autosave`, fail sound cleanup), leading defaults
  struct support (`literal_token`), `NAME [array]`, negative array literals.
- `tools/build_art.py`: 780 images (`art.bin` 131.0 MB), art_meta constants
  including career state paks/loose images and character-select/hub/guitar
  art (`Char_Select_Hilite2` included).
- `port/src/career_tests.blood`: expanded flow tests for every screen,
  transitions, warnings, movies, detailed stats, unlock/sponsor, autosave,
  venue scrolling, character selection and drawing.
- `tools/career_preview.blood`, `tools/career_preview.sh`: build one career
  screen/flow scenario from generated `qb.bin`/`art.bin` and write
  `tmp/careerpreview/report.txt` and `career.bmp`.

## Verification

```sh
git status                       # generated assets ignored, not committed
python3 tools/build_qb.py
python3 tools/build_art.py
cd port
blood check
BLOOD_NO_VERDICT_CACHE=1 blood test
```

`port/src/career_tests.blood` has 33 tests covering the career rules/tags,
store integration, band-name entry/choose-band/no-band screens, the store
from the hub with Back to the hub, all real flow screens, character
select/hub/outfit/guitar/venue, detailed stats arrays and drawing, the
pause/options/audio/lefty/calibration and quit/restart warnings, the
practice/tutorial warning and setup scripts, unlock and sponsor chains,
autosave on/off, tier-unlock venue selection, boss help,
encore/fail/song-ended states, movies (`singleplayer_01`, `singleplayer_02`,
`singleplayer_end`) and the beat-game screen. `qb_tests.blood` has the
`OnExitRun` deferral tests. Full test results are recorded with the final
verification below.

Script-screen captures through `tools/career_preview.sh` and real native
captures use the generated `qb.bin`/`art.bin` (ignored); the screens are
original script output, not Blood drawing.

## Gaps and guesses

- **Skipped/unreachable states**: `career_video_settings_fs` and
  `career_controller_settings_fs` are defined in `career_menu_flow.qb.q` but
  no action in `career_pause_options_fs` reaches them; the pause DEBUG MENU
  row exists and is a no-op; `career_controller_settings_calibrate_lag_warning`
  is likewise unreferenced. Full practice/tutorial gameplay (section/speed
  chooser, practice/tutorial charts, tutorial scripts) remains separate work;
  boss battles and co-op career have their own sections above. Co-op career
  runs the original choose-part, character/hub/outfit/guitar/bass/venue,
  detailed stats, unlock/sponsor, autosave shell and pause/options/warning
  screens. `select_practice`/`select_tutorial` on the fail screen map to the
  setlist after the original warning/setup scripts; pause Restart/Quit map
  through the real warning screens.
- **Mapped actions**: `start_song`/`start_encore`/`start_boss`/
  `restart_song`/`kill_gem_scroller` do not run in the flow VM; Blood starts
  songs through the existing WAIT/PLAY path. `CF_RESUME` closes the pause VM
  back to PLAY. Practice/Tutorial confirmation runs the original
  `career_go_to_practice_setup`/`career_go_to_tutorial_setup` globals and then
  starts the current song through the existing Blood song start (not a
  practice section or tutorial mode); `CF_BACK_TO_PAUSE` cancels pause
  warnings back to the real career pause/options screen. The real flow
  manager performs every menu-internal transition it can. Calibration from
  the pause options runs the real lag menu/circles; leaving it maps to
  `CF_RETRY_SONG` (the original restarts the song). The whammy/star
  calibration states are wired for guitar-pad rows but not exercised by the
  test suite because the default pad has no whammy row; their Back uses the
  same flow-manager `go_back`.
- **Autosave/memcard**: `memcard_sequence_begin_autosave` is replaced with
  `SpawnScriptLater { waitandfinishautosave }` in all autosave states, so the
  original flow branch always reports save success but never shows a fake
  memory-card screen; the hosts persist the main VM's tags through the
  existing save request/ack hooks. `user_options.autosave` is respected by the
  flow scripts; host `settings.autosave` reads the same tags.
- **Band name / divide-by-zero guess**: main menu CAREER now enters band-name
  entry on a fresh save (or choose-band when any `band<N>_info_p1_career.name`
  is non-empty), so a new band normally has a name. `create_beat_game_menu`'s
  `scroll_band_name` divides 1280 by the empty text width if an existing save
  still has an empty band name; integer division by zero is undefined on PS2
  and the port returns 1 (one finite loop turn) instead of trapping. A named
  band scrolls the name. Band selection updates `current_band` and
  `Progression.current_band`; career progression snapshots are still per
  difficulty, not per band (a limitation of the port's rules layer).
- **3D hub/character/guitar**: `gh3.storedraw.draw_hub` draws z_soundcheck, the selected guitarist and guitar
  behind the hub, character, outfit and guitar menus from `ch_view_cam` and `default_character_hub_pos`, with the
  `stance_frontend_guitar` clips (kinds 3..5 in the store character blobs) and the neck close-up of
  `guitar_select_camera_morph` while `using_guitar_select_camera` is 1. Approximations: the depth of field is a box
  blur of the backdrop, the stencil shadow a flat projection at y = 0.05 along the steepest store light, and the
  yaw is read off captures. Boss characters have no guitar-select clips. Co-op shows player 1 only.
  In the VM, `create_guitarist` returns success without a
  composite object; `setup_character_hub` only sets `g_hub_created=1`; camera
  commands/ControlScripts (including guitar-select camera morphs),
  ScreenFX/DOF/shadow/light commands and loading screen switches are
  state-only in this 2D script VM. `OnExitRun` now attaches the callback to
  the calling script frame and runs it when that script returns (tested with
  a tail callback and a nested script); the loading screen itself now runs
  (`port/src/loading.blood`, `docs/MENUFLOW.md`) and its deferred
  `destroy_loading_screen_finish` callback removes the 0.3 s-faded container. The 2D menus, tags, character selections,
  band entry/choose screens, pause/options/audio and blurb panels are real
  script output. Those character/outfit/style/guitar tags now select the
  character, instrument and highway neck drawn in gameplay (`docs/BANDGAME.md`);
  the career screens themselves still do not draw a 3D preview model.
- **Movies**: playback is real in the slot-0 movie player for co-op career
  (tier completion and beat-game) and VIDEOS/CREDITS; tests kill/drive movies
  directly rather than decoding PSS frames. `pre_movie_cleanup`/`post_movie_reset`
  remain no-op replacements. The host still needs a pair of eyes for movie
  timing and audio sync.
- **Boss gem icons**: the five `material`-named gem sprites in the boss help
  screen have no 2D texture and are not drawn; the rest of the screen draws.
- **Orphan screen**: `create_boss_confirmation_screen` is not referenced by a
  flow state; it compiles, runs and draws in a test only.
- **Limits for the test stack**: `MAX_TAG_FIELDS`/`MAX_PUSHED_TAGS` are
  **2048** (career + co-op + character/venue seeding reaches 1670 tags),
- **Limits for the test stack**: `Vm` is about 642 KB, `MenuState` 1.93 MB,
  `Game` 6.23 MB; `MAX_GLOBALS` 1600, `MAX_TEXTURES` 527, `MAX_PARAMS` 96 /
  `MAX_DEPTH` 12 / `MAX_THREADS` 12 and the 256-entry element tag pool keep
  `MenuState` on the test stack. The runtime struct/array heap is 2048 fields
  per VM; the full co-op career chain (tier 6 completion through beat-game,
  unlock, sponsor, venue and tier-7 setlist) fits only with the detailed-stats
  arrays seeded lazily (see above). If more scripts/locals/screens are added,
  recheck `ERR_FULL` and stack limits.
- **Photo mapping guess**: the loose `magphotos/photo_*` files are matched to
  `Mag_Photo_Guitarist_<profile>_Outfit<o>_Style<s>` by the profile names and
  outfit/style indices (style 1 no suffix, 2..4 `_color2..4`; Fowlvis uses
  `elroy`). The internal `.img` QbKeys do not equal the script names; this
  mapping comes from the filenames and profile data. `ripper`/`rockgod` have
  files but no profile in `guitar_band_profile.qb.q`; they are packed under
  their guessed keys unused.
- **Save file**: the save serializer allows 2,048 tags (career snapshots are
  tags); save format/hooks unchanged (docs/PERSISTENCE.md).
- **Fonts**: `text_a3`, `text_a5`, `text_a6`, `text_a10`, `text_a11` fall back
  to `text_a4` as before (fail/help/stats screens use these names).
- **Not timed in the browser**: the career flow VM and reward screens were
  tested natively only. The browser host builds with the same core, but its
  timing was not measured.
- **Snapshot encoding** (`career_saved_<d>`, packed bits) remains a port
  design, not a disc format.
