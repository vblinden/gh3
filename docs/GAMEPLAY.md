# Gameplay rules (single-player and co-op)

What `port/src/play.blood` does, and where each rule was read. Addresses are in the executable
(`GuitarFuncs::` unless noted); values are from `guitar_tweaks`, `guitar_score` and `guitar_crowd`.
Times are in seconds or milliseconds of song time.

## Hit window
`ScriptGuitarInputLogicInit` 0x2b8600, `ScriptGuitarInputLogicPerFrame` 0x2b8fa8.

- A note can be hit from 116 ms before its time to 100 ms after it, then it is missed. Easy Expert doubles
  these to 232/200 ms; Precision Mode halves them to 58/50 ms (the scripts set `check_time_early`/`_late`, and
  `Play.apply_cheats` takes the values in ms).
- The late side shrinks to half the gap to the next note (`split_late_percent`), as does the late side of the
  hammer-on window.
- With several notes open, the first one that matches the input is hit and those before it are missed.
- One note (plus any skipped) is judged per frame.
- The disc also shifts judging by `ps2_input_offset` (-41 ms) and drawing by `ps2_gem_offset` (-41 ms), for the
  console's lag. The port applies the song's own `input_offset`; `game.begin` resets `input_offset_ms` then
  subtracts `user_options.lag_calibration` in ms (the script's `gem_scroller` comment:
  `input_offset = time_input_offset - user_options.lag_calibration`), and a host can add the -41 through
  `Play.input_offset_ms`. The lag calibration screen measures it as the positive ms by which the player's
  strums arrive late, averaged from at least three hits after dropping the min and max, clamped 0..200.

## Strumming and frets
`GetStrumPattern` 0x2af768, `strip_lower_notes` 0x2b48b0, `strip_single_note_strum` 0x2b48e0.

- A strum takes every different fret combination held in the last 25 ms (`form_before_strumming`).
- A strum that matches nothing while a note is open waits 34 ms (`strum_before_forming`); frets formed in that time
  still count. A second strum while one is waiting costs a miss (`disallow_tolerance_strums`); the note stays open.
- Single note: only the highest fret held has to match, so lower frets may stay down. Chord: exactly its frets.
- A strum with no note open is an overstrum: streak and multiplier are lost, health drops as for a miss, the guitar
  is muted, running sustains are dropped, and if the previous note was a star note its phrase is lost
  (`note_unnecessary` 0x2b83d8, `unnecessary_note` 0x2b8158).

## Hammer-ons and pull-offs
`FillInputArray` 0x2c08b8, `Scriptfretbar_update_hammer_on_tolerance_CFunc` 0x2cb530.

- A note is one if it is single, differs from the note before, and follows it within
  `beat / hammer_on_measure_scale * (denominator / 4)`. The scale is 2.95 unless the song says otherwise.
- Chart mask bit 32 flips the result, in both directions.
- It can only be hammered after a successful hit, when the highest held fret changes to the note's, between 83 ms
  before and 83 ms after its time. It can always be strummed instead.
- After a hammer-on, a strum of the same fret is forgiven until that note's window ends or the next one opens.
- `ignore_strums_after_hammers` (0.05) is defined on the disc but nothing refers to it.

## Points and multiplier
`hit_note` 0x2b4f00, `GetCurrentMultiplierFast` 0x2b17b0.

- 50 points per gem (a chord of three is 150), times the multiplier.
- Multiplier 1, then 2 from the 10th note of a streak, 3 from the 20th, 4 from the 30th. Star power doubles it.
- A chord counts as one note for the streak.

## Sustains
`get_current_whammy_length` 0x2b7210, `ScriptCheckNoteHoldPerFrame` 0x2c8cd0, `hold_note` 0x2c8a00,
`ScriptCalcSongScoreInfo` 0x2b3b98.

- A note is a sustain if longer than half a beat. The playable length is its length less a quarter beat.
  In play both use the song's first beat; the base score uses the beat at the note.
- 25 points per beat per note (not per gem), times the multiplier at that moment, paid two or more at a time; a
  completed sustain is topped up to its exact total.
- It ends if the frets stop matching (lower frets are fine under a single note) or on an overstrum.
- Dropped with more than 10 % left (35 % for sustains under 750 ms): the guitar is muted. With less: it counts as
  completed for health. Completing a sustain adds health once more.

## Star power
`star_power_hit_note` 0x2b69b8, `increase_star_power` 0x2b5ec0, `Scriptcheck_for_star_power_CFunc` 0x2ce108,
scripts `star_power_whammy` and `star_power_activate_and_drain`.

- Hitting every note of a phrase adds 25 (of 100). A miss or overstrum loses the phrase.
- Whammy on a sustain in a phrase adds 3.3333 per beat while the bar keeps moving (changes over 3 % of its travel,
  remembered for five frames).
- From 50 it can be used by the star-power button, or by tilting the controller up past the calibrated
  `user_options.star_power_position_device_0` threshold (`GuitarGetAnalogueInfo.righty <= threshold`; default -1 =
  full right-stick-Y tilt, and keyboard Up/Star as the fallback). Tilt arms once per crossing so holding it does not
  re-trigger after a drain; it must release below the threshold first. Both hosts send the right-stick Y axis
  (12 % deadzone) through `gh_tick`'s `tilt`; see `docs/OPTIONS.md` for the pad mapping, and no hardware pad or gyro
  was tested.
- It drains 12.5 per measure; nothing can be gained while it runs.

## Health
`ScriptCrowdReset` 0x2c5880, `CrowdIncrease` 0x2c5a40, `CrowdDecrease` 0x2c60c0.

Health runs 0 to 2 and starts at 1. The song fails at 0.

| | easy | medium | hard | expert |
|---|---|---|---|---|
| per note hit | +0.029 | +0.0145 | +0.0135 | +0.012 |
| per miss or overstrum | -0.053 | -0.0267 | -0.0374 | -0.048 |

- While star power runs, a hit gives +0.058 on every difficulty.
- In the red (0.6666 and below) both gains and losses are times 1.35; in the green (1.3333 and above), times 0.85.
- On easy for the first 20 % of the song, and on medium for the first 10 %, nothing is lost at 0.5 or below.
- No Fail (`CrowdDecrease` 0x2c60c0, quickplay early return) skips the health loss entirely, so the meter never
  reaches 0 and the song cannot fail. The decompiled function also bypasses No Fail in career/battle/co-op (the
  scripts' warning says some cheats do not work in career modes). Normal songs here still honour the cheat as
  before; co-op career ignores No Fail (`Game.begin_coop` calls `apply_cheats(..., false)`), and **boss battles
  ignore it** because they are career mode.


## Boss battles
`port/src/boss.blood`, `port/src/boss_hud.blood`; scripts `guitar_boss.qb.q`, `guitar_battle.qb.q`,
`guitar_events.qb.q`, `guitar_gems.qb.q`; engine functions `CrowdIncrease` 0x2c5a40, `CrowdDecrease` 0x2c60c0,
`ScriptApplyBossBattleGemMisses` 0x2bf308, `bossbattle_ai_control` 0x2ce040, `ScriptCheckButtonsBoss` 0x2d3678,
`FillInputArray` 0x2c08b8.

- **Songs and charts.** The three career boss songs (`bossslash`, `bosstom`, `bossdevil`) play the player 1 guitar
  chart `{song}_song_<d>` against the boss rhythm chart `{song}_song_rhythm_<d>`. Their phrase markers are
  `{d}_starbattlemode` / `rhythm_{d}_starbattlemode`, not the empty star arrays. `charts.bin` records the guitar
  battle phrases in the normal phrase slot and appends the boss block (docs/CONTRACT.md).
- **Two-player scroll.** `difficulty_setup` uses `p2_scroll_time_factor = 0.8` because `current_num_players = 2`,
  then Hyperspeed; note travel is `(scroll_time - destroy_time) * 1000`, with `destroy_time = 1 s`. Thus without
  Hyperspeed the travel is 1800 / 1400 / 1200 / 1000 ms for easy..expert, and both highways are shifted by
  `x_offset_p2 = 235` (1280-unit coordinates).
- **Battle phrases and cards.** Star power is disabled (`increase_star_power` returns in `boss_battle`/`p2_battle`).
  The card is chosen when the **first star gem of a phrase is created** in `Create2DGem` (0x2bb080), not at phrase
  completion: `battlemode_creation_selection` starts at -1, `bossbattle_select`/`battlemode_select` runs once, the
  chosen index is stored on every star gem of the phrase (`battle_gem` tag) and the tag of the completing note is
  passed to `bossbattle_ready`; a non-star gem creation and `bossbattle_ready` reset the selection to -1. The hand
  holds 3; when full `bossbattle_ready` destroys the newest existing card and appends the new one. The next
  selection gives `weight_low = 0` to the previous selection and to the newest queued card, `weight = 10` to every
  other enabled card, and Expert excludes `DifficultyUp` for the target. The enemy's powerup list is:
  Morello `[Lightning, DifficultyUp, DoubleNotes, WhammyAttack]`;
  Slash `[Lightning, DifficultyUp, DoubleNotes, BrokenString, WhammyAttack]`;
  Lou `[Lightning, DifficultyUp, DoubleNotes, LeftyNotes, BrokenString, WhammyAttack]`.
  Selection and miss rolls use the original **Mth::Rnd** (0x10c050, `InitialRand` 0x10c010, seed `0x06683303` at
  0x238608) through the shared `gh3.qb.Rng` generator; tests cover the disassembly vectors
  `Rnd(4)=0, Rnd(4)=0, Rnd(0x7ff9)=10261, Rnd(2)=0` and the first bossbattle_select call. In the full game other
  scripts (camera, particles) also draw from that single global generator; those scripts are not running in this
  port, so the battle rules match a run whose draws come only from the battle scripts. Draw order/count for
  `LaunchGemEvent` is modelled (head gems, whammy movers and fretbar movers in swap-removed array order); the
  fretbar mover lifetime is the one estimated formula in this section.
- **Activation and boss AI.** Player 1 triggers the newest card with the star button/tilt edge
  (`check_for_star_power` in boss mode ignores the 50-point gate). The boss AI (`bossbattle_ai_control`, one call a
  frame) keeps `boss_powerup_delay`: with 0 cards it sets the delay to 100; with 1 card it decrements the delay and
  fires at 0; with 2 or more cards it fires immediately. Each frame fires at most one card.
- **Health.** Both start at 1, range 0..2, and the boss battle applies the red/green meter scale (1.35 below
  0.6666, 0.85 above 1.3333) to **both** players' changes, as read from `CrowdIncrease`/`CrowdDecrease`.
  Player 1 hit/miss uses `health_change_good_boss_*` / `health_change_bad_boss_*`:
  +0.029/-0.04, +0.02/-0.02, +0.0175/-0.0267, +0.015/-0.0374. The boss hit gain is `gainpernote * 0.02`, and a
  miss is `-losspernote * 0.02` (`gainpernote`: Morello 0.8/0.7/0.55/0.4, Slash same, Lou 0.75/0.65/0.35/0.35;
  `losspernote`: Morello 5.25/3/2.75/2.25, Slash 5/2.75/2.5/2, Lou 5/3/2.25/2). For player 2 (the boss) the branch has no meter scale. Player 1 at 0 fails; boss at 0 broadcasts `song_wonp2` and ends the battle as a win.
  The health tables use the song's base difficulty (`CrowdIncrease`/`CrowdDecrease` read `current_difficulty` /
  `current_difficulty2`), which a DifficultyUp chart switch does not change.
- **Attack table** (`battlemode_powerups`): drain times Lightning 7500 ms and every other card 5000 ms; immediate
  attacks are Lightning, BrokenString and WhammyAttack. Non-immediate attacks schedule their boss miss window at
  `now + travel_ms + 1000` (one full scroll_time, matching when response entries are filled); BrokenString uses a
  60 s window and `BrokenStringMissedNote`, all others use `PowerUpMissedNote`; WhammyAttack has
  `no_ai_damage`. `ScriptApplyBossBattleGemMisses` (0x2bf308) counts positive lane fields of the response entries
  in the window, carries the fractional count (`gem_fraction`), draws `total - done` ranks with `Mth::Rnd` and
  marks each chosen lane -1; the port applies the same pass, fraction carry and RNG order over the rhythm chart
  entries (DoubleNotes lanes included).
  - Lightning: 7500 ms flicker (2/2/3/3 movers' count from the victim's base difficulty). `flicker_gems` runs
    `LaunchGemEvent` immediately and then every 3 game frames; every active mover of the victim burns three
    `Mth::Rnd` draws (`Rnd(10000)` and two `Rnd(N)`s) before the type switch, even for `flicker_off`. A gem's
    `flicker` tag starts 0: an initialization call only sets it to `+(N+Rnd(N))` when `Rnd(10000)/10000 > 0.5` or
    `-(N+Rnd(N))` otherwise (nothing is hidden that call). Positive tags decrement each call while hidden and
    become `-r21` at 0; negative tags increment while visible and become `+fp` at 0; `flicker_off` shows all
    movers without resetting tags. Whammy and fretbar movers always show. The port stores the tag and hidden flag
    on each gem mover and draws with it; the old deterministic subset formula is gone. `hammer_highway` pushes the
    victim's container (`(-70,50)` P1, `(70,50)` P2) out and back over 0.2 s; `shake_highway` then moves the
    container ±8 y in 0.05 s morphs with a 3-frame wait and one extra frame, and restores it at expiry. Both are
    applied to the highway geometry offset.
  - DifficultyUp: Expert target falls back to DoubleNotes; otherwise it sets `diffup_notes = time + drain_time`
    and waits until integer song time > `hold_difficulty_up` (set to note time + playable sustain length by
    `Create2DGem` whenever a sustain gem is created, initially 0), then broadcasts `change_difficulty` up one
    difficulty and overwrites `diffup_notes` to the switch time + 5 s; at expiry it broadcasts the original
    difficulty and sets `diffup_notes = -1`. Attacking while `diffup_notes != -1` only adds 5 s to it; for a
    pending (hold-waiting) attack that extension is discarded when the switch overwrites the timer, for an active
    one it extends the 5 s. Each broadcast triggers the `gem_array_events` stream switch: the port keeps the old
    chart's notes before `switch_time + scroll_time` (full 2-player scroll = travel + 1 s), appends the new
    difficulty's notes at/after that boundary in the same virtual stream (also for the boss rhythm stream), and
    keeps active sustains, judging cursor, hit/miss state and score/health. `Play.switch_difficulty` now takes that
    boundary and builds segment references instead of reloading the chart; P2 uses the same splice in
    `splice_rhythm`. The chart's hammer-on flags, DoubleNotes and `judged_pattern` use the base difficulty/time
    and are recomputed for the appended suffix.
  - DoubleNotes: FillInputArray adds lanes to notes whose response entry is filled during the 5 s window, i.e.
    note times `[attack_time + scroll_time, expiry + scroll_time)`, using `current_difficulty` (base difficulty).
    Lanes: green→+red, red→+yellow, yellow→+red (easy +blue), blue→+yellow on hard/expert (+orange otherwise),
    orange→+yellow; chords: red+blue→+orange (hard/expert +yellow), yellow+orange→+red, blue+orange→+yellow,
    yellow+blue→+orange (hard/expert +red), red+orange→+blue, red+yellow→+green on easy else +blue,
    green+yellow→+red (easy +blue), green+blue→+red, green+red→+yellow; unlisted chords unchanged. The doubled
    pattern is also used to count/mark boss misses on P2, and hammer-on flags are off for notes filled during the
    window.
  - LeftyNotes: gems flip left/right for 5 s, buttons flip from `now + travel - 500` until
    `expiry + travel - 500`; input lane meaning is unchanged. Port draws the mirrored lanes and buttons.
  - BrokenString: picks a non-broken string among the first 3/4/5 lanes (random first N if all broken), adds
    6/8/10/12 presses, sets its mask bit; player 1 repairs by pressing that fret's rising edge. The boss pulses the
    broken mask every `BrokenStringSpeed` (Morello 1200/950/700/450, Slash 11500/850/650/400 — the 11500 is the
    script literal, Lou 1100/950/600/350) and decrements in the loop. Broken lanes are filtered from input.
  - WhammyAttack: sets 3/4/5/6 repair counts and all five broken bits (blocks all input); every rising crossing
    of 0.5 on the whammy axis repairs one count. The boss auto-whammies every `WhammySpeed` (Morello
    1100/800/500/350, Slash 1150/900/500/350, Lou 1050/800/500/350). Clearing restores only lanes whose broken
    count is 0.
  - PowerUpSteal: not in any boss powerup list, but the shared table's scripted hand/card animation and card
    transfer are ported (`advance_steal`: open hand 0.5 s, card and closed hand 0.5 s, 0.4 s hold, 0.1 s fade;
    victim's top card removed at 0.5 s, added to attacker at 1.5 s).
- **Boss rhythm (player 2).** `CheckButtonsBoss` 0x2d3678 fires once per response entry at
  `note_time - check_time_early` (116 ms) minus the input offset: it reads `get_strum_pattern` from
  `bossresponse_arrayp2` (lanes marked -1 by attacks are absent) and the hammer field from FillInputArray
  (base single-note hammer tolerance XOR chart mask bit 32; length*bit32 normalised, length always >0), takes the
  note length = max of the five lane values, reads `boss_hammer_try_strum = 4`, and keeps
  `boss_hammer_count`: a hammer note increments the count and does not strum while count < 4; on the 4th hammer
  (count == 4) it resets the count and strums, and a non-hammer note resets the count and strums. It writes
  `boss_pattern`, `boss_strum` and the cutoff timer `1.0` for length < 61 ms or `1.0 + length*0.001` otherwise.
  `script_callback_script` sends `SetInput(boss_controller, boss_pattern, boss_strum)` once and clears the strum;
  the cutoff subtracts `current_deltatime` and zeroes `boss_pattern` when it reaches <=0. Player 2 then runs the
  same input logic as a human (early/late windows, 34 ms pending strum, 25 ms formed history, single-note hammer
  between 83 ms before/after, hammer forgiveness, overstrum penalty) against the **input array** chart pattern
  (with DoubleNotes), not the reduced bossresponse pattern: if any lane of a note was marked missed, the
  synthesized pattern cannot match the full note and it is missed. Phrase progress, card awards and boss
  health/loss happen on those judged notes; P2's 0.1 s cutoff loop runs even after the last note. P2 sustain
  hold scoring is not modelled separately.
- **Death Drain.** The song script event `boss_battle_begin_deathlick` fires at 195155 ms (`bosstom`), 226504 ms
  (`bossslash`) or 321466 ms (`bossdevil`), while the HUD death meter uses its hardcoded end times
  197733/226504/321466. It calls `battle_death_lick` with `death_speed = 0.1` (drain_time 5000 used for sound)
  and applies one `CrowdDecrease` to player 1 immediately and every 100 ms until health reaches 0; the drain stops
  if the boss is KO'd first. Surviving to the end of the boss song is practically unreachable because of this.
- **Boss 1/2/3 and the devil finish.** `bossslash` unlocks Slash (`Secret_Characters[0]`), `bosstom` Morello
  (`[1]`), `bossdevil` Lou (`[2]`). A won boss song is forced to 5 stars by `career.song_won` only on the final
  win. On the first `bossdevil` win the game does not write career progress: it shows "Now Finish Him!" for 3 s,
  preserves the player's score/health/run, resets the boss half and restarts at marker 37 (`336682 ms`, no Death
  Drain). Completing that final solo wins, records the career result, unlocks Lou and completes tier 8 (bonus song
  25, "YOU'RE A / ROCK LEGEND!"). Restart/retry from a failure resets the two-stage state.
- **Hosts.** `gh_stat(41)` is the clock start position in ms (-3000 normally, 336682 on the devil restart);
  native `audio_rewind` and web `rewind` take that signed position, and `tools/check_songs.c`/`capture.c` follow
  the same restart.
- **HUD/visuals.** `boss_hud.blood` draws the two rock meters, the card hands with 0.3 s linear fly-in/move
  animations from the shoulder-button position (last hit note colour, lefty layout) to the 1/2/3-card slots,
  `attack_ready_text` at (347,224) left-bottom / (941,224) right-bottom after 0.3 s for 3 s then 0.3 s fade (with
  the Lefty `Righty Flip` name rules), the alert frame/fill/star/icon layout from `guitar_battle_hud_icons.qb.q`
  (MEDIUM/HARD/EXPERT + DOUBLE + LEFTY/RIGHTY, icon tint colours and offsets), the 8-frame `attack_bolt` for
  cards with `fire_bolt`, the death icon pulse and death meter/marker/wings, the whammy bar pulse/lift, and
  `battle_hud_arrow` + PUSH broken-string prompts. `highway.draw_boss` draws the right highway with the boss neck
  (`HIGHWAY_SLASH/TOMM/DEVIL_FM_01`), the spliced rhythm stream and per-gem flicker hiding; the left highway
  uses the spliced P1 stream and per-gem hiding too. The single-player score/streak HUD is not drawn in boss
  battles, matching `create_2d_hud_elements`.
  - Captures inspected with `tools/capture.sh -s 7 -d 3 -o tmp/cap -t
    10750,11000,11500,13000,18000,23000,34000,40000,66000`: bolt at 10750, `Amp Overload` ready text with
    flickering P2 gems/shifted highway at 11000-13000, empty flickered P2 highway at 18000, `DOUBLE` alert on P2
    with doubled gem lanes at 23000-66000, P2 broken-string arrows/PUSH at 34000/40000/66000, and P1 ready text
    for Broken String/Whammy. The 12 boss song×difficulty runs pass with the bot after the P2 pattern and bot
    change (`./tools/check_songs.sh 7 9 0 1 2 3`).
- **Not ported here.** Face-off/co-op battle mode and tutorial 3 use the same engine pieces but not these career
  boss rules. The boss helper/confirmation menus are the original scripts handled by `career_script.blood`.
- **Approximations left in boss battles.**
  - Only battle-script `Mth::Rnd` draws are simulated; camera/particle/other script draws from the same global
    generator are not.
  - The active mover list includes head/star gems and whammy movers at their creation and judgement lifetimes;
    fretbar movers use the same wrap+11-frame removal estimate and chord lane stagger uses the original cycling
    0..3-frame delay. Whammy dead/held movers after a miss are not replaced exactly.
  - Alert icon/fill/star alpha morphs (0.3 s) are drawn at their target alpha rather than interpolated; the
    script fonts `text_a6` (battle alert) and `text_a10`/`text_a1` (death text) fall back to the packed `text_a4`;
    `attack_bolt` uses the packed `BIG_LIGHNING01` 8-frame sheet as the `sys_Big_Bolt01` stand-in. Card fly-in
    starts from the highest lane of the hit pattern as `last_hit_note` (the engine's exact gem colour on chords
    was not traced). P2 sustain hold health is not modelled; broken/whammy boss repair keeps the earlier
    periodic-decrement approximation instead of the script's synthesized-pattern repair loop.
  - Death text layout/pulse uses the script coordinates but simplified wing/scale morph interpolation. Alert
    fill/icon/title scale and alpha morphs (0.3 s) are drawn at their target sizes/alphas; the script's per-icon
    title scale (0.5/0.45/0.4 x, 0.75 y) is approximated with the x scale only.

## Cheats

The seven cheat globals are read by `gh3.qb.CheatState` (`port/src/options_cheats.blood`); `Game.begin` reads
them from the menu VM and calls `Play.apply_cheats`, and `Game.events`/`draw_song`/`Highway` read the rest each
frame. The values come from `toggle_cheat`/`toggle_hyperspeed` and `guitar_difficulty.qb.q`; the port's effects:

- **No Fail**: `Play.no_fail` makes `crowd_decrease` return before health changes; no failure.
- **Easy Expert**: `check_time_early`/`check_time_late` = 232/200 ms (doubles the hit window). Turning it on turns
  Precision Mode off.
- **Precision Mode**: 58/50 ms (halves the window). Turning it on turns Easy Expert off. The two scripts are
  mutually exclusive; `CheatState` reflects the globals the script wrote.
- **Hyperspeed** levels 1..5: `guitar_difficulty.qb.q` factors 0.88, 0.83, 0.78, 0.73, 0.68; `Highway.travel_for`
  multiplies the difficulty's travel time (2500 ms easy, 2000 medium, 1750 hard, 1500 expert, times the factor).
  The port shortens highway travel time; `guitar_difficulty` also scales `game_speed`, which the port does not
  simulate separately.
- **Large Gems**: the code sets `gem_start_scale1` from 0.5 to 1.0, `gem_end_scale1` from 0.8 to 1.6,
  `gem_start_scale2` 0.54 to 1.08, `gem_end_scale2` 0.8 to 1.6, `whammy_top_width1` from 10 to 20 and `_2` from
  9.2 to 18.4 (1280-unit script values). `generate_pos_table` recomputes `gem_end_scale = gem_start_scale +
  gem_start_scale * widthoffsetfactor`; `Highway.draw` draws gems at `gem_scale = gem_start + gem_start *
  width_offset * f` (width offset 2.2) and sustains at half-width `sustain_half_width = (whammy_top +
  whammy_top * whammy_offset * f) * 0.75` in 960-pixel screen units (`whammy_offset` 1.8; f 0 at top, 1 at the
  playline).
- **Performance Mode**: removes the whammy glow in `Highway.draw`, skips the HUD slide-in
  (`morph_2d_hud_elements`), the star-power-ready callout and the 50/100-note streak message; the other original
  effects (raise-axe HUD animation, intro highway move, etc.) live in unported HUD/intro scripts and are not
  simulated.
- **Air Guitar**: `Cheat_AirGuitar` makes the character script set `instrument_id = none`; the port has no
  instrument mesh, so only `CheatState.air_guitar` is exposed and nothing visible changes yet.

The two bonus Enter Cheat codes (`Unlock` and `UnlockAllEverything`) do not enable a cheat global; they write
song/instrument/video tags through `GlobalTags_UnlockAll` (see `docs/OPTIONS.md`). `Play` tests cover the hit
windows, No Fail and the lag offset; `options_cheats_tests.blood` covers the state reads and the highway/gem
helpers.

## Result
`ScriptCalcSongScoreInfo` 0x2b3b98, script `Progression_SongWon`.

Base score is every gem at 50 plus every sustain's points, without multipliers. A won song gets 5 stars from 2.8
times the base score, 4 from 2 times, otherwise 3.

## Quickplay
Quickplay uses the same hit, score, sustain, star power, health, star and
result rules; its menu/result flow and tag names are in `docs/QUICKPLAY.md`.
`Progression_SongWon`'s quickplay tags (`<song>_<difficulty>.percent100`,
`achievement_gold_star`) and the top-five/news stars tags are written by
`gh3.quickplay.record_win` and the original quickplay result scripts.

## Co-op career

`coop_career.blood` and `Game.begin_coop`/`step_song_coop` add two-player co-op career (rules and flow:
`docs/CAREER.md`). Each player has a `Play` with their own difficulty, chart part, score, streak and health;
`Play.start_part` selects part 0 guitar, 1 rhythm, 2 co-op guitar or 3 co-op rhythm (the `GH3X` chart extension).

- **Difficulty**: progression, cash and snapshots use `min(difficulty1, difficulty2)`. The passing requirement is
  3/3/4/4 passed songs in the tier (the co-op row of `SONGS_TO_PROGRESS`).
- **Stars and score**: `Progression_SongWon`'s `p2_career` branch computes `new_stars` from
  `(player1_status.stars + player1_status.stars) / 2` (P1's stars twice) and `new_score = p1_score + p2_score`.
  Stored stars therefore depend on P1; `score` and the newspaper use both.
- **Cash**: minimum-difficulty row of `CASH_*`, only when stars improve and the tier is not `nocash`; credited to
  `band<current_band>_info_p1_career.cash` because `get_current_band_info` is hard-coded to `p1_career`.
- **Health and failure**: both health meters run 0..2 (`CrowdIncrease`/`CrowdDecrease` as above). In co-op,
  `crowd_decrease` lets a player's health go below zero without failing immediately; `coop_step_failed` fails the
  song when `(health1 + health2) / 2 <= 0`, and `fail_coop` marks both players failed. No Fail is bypassed.
- **Star power**: each player's gains are mirrored to the partner (`increase_star_power` adds to `gain_out`,
  `Game` mirrors it with `add_mirrored_power`); a player who is using star power does not receive the mirror.
  Co-op uses `drain_per_measure = 16.6666` and `whammy_add = 2.5` (the original's co-op constants); single-player
  keeps 12.5 and 3.3333. Activation is still per player after 50.
- **Highway/HUD**: P2 has a second highway at `+X_OFFSET_P2` (P1 at `-X_OFFSET_P2`), travel factor 0.8, height 270,
  top 385, half widths 85/198.05, fade 25 (docs/HIGHWAY.md). The shared co-op HUD shows combined score, average
  health and sum of both streaks, with `HUD_2P_C_*` textures and the co-op needle range ±74 degrees.
- **Parts**: the co-op choose-part screen runs from the disc script: P1 and P2 pick different parts (P1
  lead/guitar, P2 rhythm/bass when P1 readies first), and the chosen parts feed `CoopState.p1_part`/`p2_part`.
  Both players' charts come from `charts.bin` (co-op arrays when `coop_notes`, otherwise regular/rhythm);
  `rhythm_track` is only the song-list display flag. On `one` (co-op guitar/rhythm arrays) and every song with
  rhythm arrays this can be played; songs without rhythm data fall back to the base record in `start_part`.
- **Audio**: hosts load `<song>_coop_{guitar,song,rhythm}.ogg` when the song has `coop_notes`, normal stems
  otherwise (`docs/SETTINGSAUDIO.md`/`docs/SONGS.md`).

## Not confirmed
- A wrong strum while a note is open seems to cost nothing by itself once its 34 ms pass: no code acting on the
  expiry was found. Worth comparing with the original running.
- The hammer-on tolerance is taken from the beat playing when the note appears (one scroll time before it); that
  this is when `FillInputArray` runs for each note is inferred.
- The window's flag for hammer-ons is read from the first open note only, also when a later one is matched.
- The whammy's five frames are counted at 60 Hz; this disc is PAL, where 50 Hz would make them 100 ms.
- `ScriptCheckNoteHoldWait` was not fully read: sustain points are counted from the moment of the hit.
- The original star power activation CFunc also has battle/powerup and guitar-hardware states; the port uses its
  50-point threshold, the button, and the calibrated tilt threshold described above.
- Encores start at 1.6666 health (`crowd_reset`); the port always starts at 1.
- Not ported: battle (face-off/co-op), face-off, practice and tutorial rules, and co-op practice/tutorial setup
  (the fail-screen option maps to the setlist). The co-op choose-part/character/hub/outfit/guitar/bass/venue/
  reward/sponsor/detailed-stats/pause screens now run the disc flow scripts (see `docs/CAREER.md`); the 3D
  character/guitar preview model is still absent on those 2D screens. Career boss battles are ported above with
  the listed approximations; cheats are ported as above. Co-op two-player geometry, co-op HUD and audio were
  checked with a scripted bot and captures, not side by side with PS2 footage, and no two-player audio was
  listened to.
