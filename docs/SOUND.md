# Sound

What the game plays, and how loud. The samples are `port/web/data/sfx/<name>.ogg` (`gh3.sfx` in `sfx_meta.blood`).
Script paths are under `expanded/q/pak/qb/cripts/`. Event, sample, volume and bus come from
`game/audio/global_sound_events` (read from `qb.pak`).

## Units

- A sound's `vol` and `pitch` are percentages; 100 if the event gives none. `vol` scales the amplitude
  (`Sfx::sVolume::PercentageAdjustment`), and may be over 100. Two numbers or more with `/`: one is picked at random.
- A bus has a volume in dB (`Default_BussSet`, `game/audio/sound_buss`). The engine converts with
  `100 * exp(0.115525 * dB)` percent, at most 400 (`sConvertVolumeDBtoPercent`): +6 dB doubles.
- Buses form a tree (`BussTree`, same file), and by assumption (**not checked**) the gains multiply down it:
  `master` is -2.5 dB, `Crowd` -1 dB. The tables give only the dB of the event's own bus.

## Events

| When | Event | Sample and volume % (p = pitch %) | Bus and its dB | Called from |
|---|---|---|---|---|
| Wrong strum, one player, lead or rhythm guitar | `Single_Player_Bad_Note_Guitar` | bad_note1 93, bad_note2 56 p95, bad_note3 87, bad_note4 87 p105, bad_note5 81, bad_note6 77 | Wrong_Notes_Player1 -3.5 | decomp `GuitarWrongNoteSoundLogic` |
| Wrong strum, one player, bass | `Single_Player_Bad_Note_Bass` | bad_note_bass1 135, bad_note_bass2 145, bad_note_bass4 115, bad_note_bass6 110 | Wrong_Notes_Player1 -3.5 | decomp `GuitarWrongNoteSoundLogic` |
| Wrong strum, player 1 guitar | `First_Player_Bad_Note_Guitar` | bad_note1 75, bad_note2 45 p95, bad_note3 70, bad_note4 70 p105, bad_note5 65, bad_note6 62 | Wrong_Notes_Player1 -3.5 | decomp `GuitarWrongNoteSoundLogic` |
| Wrong strum, player 1 bass | `First_Player_Bad_Note_Bass` | bad_note_bass1 135, bad_note_bass2 145, bad_note_bass4 115, bad_note_bass6 110 | Wrong_Notes_Player1 -3.5 | decomp `GuitarWrongNoteSoundLogic` |
| Wrong strum, player 2 guitar | `Second_Player_Bad_Note_Guitar` | bad_note1 75, bad_note2 45 p95, bad_note3 70, bad_note4 70 p105, bad_note5 65, bad_note6 62 | Wrong_Notes_Player2 -3.5 | decomp `GuitarWrongNoteSoundLogic` |
| Wrong strum, player 2 bass | `Second_Player_Bad_Note_Bass` | bad_note_bass1 135, bad_note_bass2 145, bad_note_bass4 115, bad_note_bass6 110 | Wrong_Notes_Player2 -3.5 | decomp `GuitarWrongNoteSoundLogic` |
| Star power phrase completed | `Star_Power_Awarded_SFX` | sp_awarded1 130 | UI_Star_Power -6 | guitar/guitar_events, `GuitarEvent_StarSequenceBonus` |
| Star power can be used | `Star_Power_Ready_SFX` | sp_available1 55 | UI_Star_Power -6 | guitar/guitar_starpower, `show_star_power_ready` |
| Star power deployed | `Star_Power_Deployed_SFX` | sp_deployed 30 | UI_Star_Power -6 | game/audio/global_sound_logic, `GH_Star_Power_Verb_On` |
| Same, not in tutorials | `Star_Power_Deployed_Cheer_SFX` | sp_cheer1 75, sp_cheer2 75 | Crowd_Star_Power 0 | game/audio/global_sound_logic, `GH_Star_Power_Verb_On` |
| 50 note streak | `UI_SFX_50_Note_Streak_SinglePlayer` | ui_sfx_50_note_streak 90 | Front_End -6 | game/audio/global_sound_logic, `GH_SFX_Note_Streak_SinglePlayer` |
| 100 note streak and more | `UI_SFX_100_Note_Streak_SinglePlayer` | ui_sfx_100_note_streak 90 | Front_End -6 | game/audio/global_sound_logic, `GH_SFX_Note_Streak_SinglePlayer` |
| Multiplier 2x lost | `UI_SFX_Lose_Multiplier_2X` | ui_lose_multiplier 38 p110 | Front_End -6 | guitar/guitar_events |
| Multiplier 3x lost | `UI_SFX_Lose_Multiplier_3X` | ui_lose_multiplier 57 p105 | Front_End -6 | guitar/guitar_events |
| Multiplier 4x lost | `UI_SFX_Lose_Multiplier_4X` | ui_lose_multiplier 75 p100 | Front_End -6 | guitar/guitar_events |
| Multiplier 4x lost, crowd | `Lose_Multiplier_Crowd` | no sound | Crowd_One_Shots -7.58 | guitar/guitar_events |
| Song failed (played twice, around the transition) | `Crowd_Fail_Song_SFX` | crowd_fail_song 90 | Crowd_Boos -6 | guitar/guitar_events |
| Song failed | `GH_SFX_You_Lose_Single_Player` | gh3_sudden_death 75 | UI_Battle_Mode 0 | guitar/guitar_events |
| Song won | `You_Rock_End_SFX` | you_rock 100 | Front_End -6 | guitar/guitar_events, `GuitarEvent_SongWon_Spawned` |
| Song won, 2.75 s later (not in Hell) | `Crowd_Fast_Surge_Cheer` | crowd_surge_fast_01 50 | Crowd_Cheers -6 | game/audio/global_sound_logic, `You_Rock_Waiting_Crowd_SFX` |
| Song won, 2.75 s later (Hell) | `Hell_Crowd_Fast_Surge_Cheer` | hell_crowd_swell 50 | Crowd_Cheers -6 | game/audio/global_sound_logic, `You_Rock_Waiting_Crowd_SFX` |
| Menu up or down | `ui_sfx_scroll` | scroll 100 | Front_End -6 | game/menu/gamemenu_helpers, `generic_menu_up_or_down_sound` |
| Menu up or down, second sound | `ui_sfx_scroll_add` | ui_scroll_add2 62 | Front_End -6 | game/menu/gamemenu_helpers, `generic_menu_up_or_down_sound` |
| Menu select | `ui_sfx_select` | ui_sound_01 100, ui_sound_05 150, ui_sound_06 150 | Front_End -6 | game/menu/gamemenu_helpers, `generic_menu_pad_choose_sound` |
| Leaving pause | `Generic_menu_pad_back_SFX` | no sound | - | game/menu/gamemenu_helpers, `generic_pause_exit_sound` |
| Highway rises | `Song_Intro_Highway_Up` | highway_rise 115 | Front_End -6 | game/audio/global_sound_logic, `Song_Intro_Highway_Up_SFX_Waiting` |
| Buttons ripple up | `Notes_Ripple_Up_SFX` | notes_ripple_up_01 65 | Front_End -6 | guitar/guitar_intro, `intro_buttonup_ripple` |
| Intro kick | `Song_Intro_Kick_SFX` | ui_song_intro_kick 120 | Front_End -6 | game/audio/global_sound_logic, `Song_Intro_Kick_SFX_Waiting` |
| Crowd claps on the beat | `Crowd_Individual_Clap_To_Beat` | crowd_group_clap_01 100, crowd_group_clap_02 100, crowd_group_clap_03 100, crowd_group_clap_04 100, crowd_group_clap_05 100, crowd_group_clap_06 100 | Crowd_Star_Power 0 | guitar/guitar_events, `GuitarEvent_PreFretbar` |

`no sound` means the event has no sample. Samples "not in SFX.WAD" have no `AddSfxHeader` in `sfxheader`; whether
the PS2 game is silent there is **not checked**. The menu back button of most menus plays nothing
(`generic_menu_pad_back_sound` is empty in `game/menu/gamemenu_helpers`).

### Which wrong note

From `GuitarFuncs::GuitarWrongNoteSoundLogic` (`decomp/gh3.s`, 0x2d0370). `rhythm_track` is the song's value in
`guitar/songlist` (flag 4 in `charts.bin`).

- One player: bass if the player's part is rhythm and `rhythm_track` is not 1, else guitar.
- Two players, player 1: the same rule with the `First_Player` events.
- Two players, player 2: always guitar in a boss battle; else bass if the part is rhythm and `rhythm_track` is not 1.

A missed note has flags `silent_miss` and `bum_note` that the caller reads before it plays anything
(**not decoded**).

## Crowd

| When | Event | Sample and volume % (p = pitch %) | Bus and its dB | Called from |
|---|---|---|---|---|
| Small venue, bad to med | `Small_Crowd_Bad_To_Med_SFX` | small_crowd_bad_to_med_sfx 120 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Small venue, med to good | `Small_Crowd_Med_To_Good_SFX` | small_crowd_med_to_good 65 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Small venue, good to med | `Small_Crowd_Good_To_Med_SFX` | small_crowd_good_to_med 50 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Small venue, med to bad | `Small_Crowd_Med_To_Bad_SFX` | small_crowd_med_to_bad 60 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Medium venue, bad to med | `Medium_Crowd_Bad_To_Med_SFX` | medium_crowd_bad_to_medium 130 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Medium venue, med to good | `Medium_Crowd_Med_To_Good_SFX` | medium_crowd_medium_to_good 90 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Medium venue, good to med | `Medium_Crowd_Good_To_Med_SFX` | medium_crowd_good_to_medium 100 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Medium venue, med to bad | `Medium_Crowd_Med_To_Bad_SFX` | medium_crowd_medium_to_bad 100 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Large venue, med to good | `Crowd_Med_To_Good_SFX` | crowd_med_to_good 60 | Crowd_Cheers -6 | game/audio/global_sound_logic |
| Large venue, good to med | `Crowd_Good_To_Med_SFX` | Crowd_Good_To_Medium (not in SFX.WAD) 75 | Crowd_Nuetral -6 | game/audio/global_sound_logic |
| Large venue, med to bad | `Crowd_Med_To_Bad_SFX` | crowd_med_to_bad 70 | Crowd_Boos -6 | game/audio/global_sound_logic |
| Hell venue, bad to med | `Hell_Crowd_Bad_To_Med_SFX` | hell_crowd_bad_neutral_fx 40 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Hell venue, med to good | `Hell_Crowd_Med_To_Good_SFX` | hell_neutral_good_sfx 40 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Hell venue, good to med | `Hell_Crowd_Good_To_Med_SFX` | hell_crowd_good_neutral_fx 45 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Hell venue, med to bad | `Hell_Crowd_Med_To_Bad_SFX` | hell_crowd_neutral_bad 50 | Crowd_Transitions -8 | game/audio/global_sound_logic |
| Small Crowd Applause SE | `Small_Crowd_Applause_SE` | Small_Crowd_Applause (not in SFX.WAD) 100 | default -4 | game/audio/global_sound_logic |
| Medium Crowd Applause | `Medium_Crowd_Applause` | medium_crowd_applause_02 25 | Crowd_Applause 0 | game/audio/global_sound_logic |
| Large Crowd Applause SFX | `Large_Crowd_Applause_SFX` | Large_Crowd_Applause (not in SFX.WAD) 100 | default -4 | game/audio/global_sound_logic |
| Small Crowd Swell | `Small_Crowd_Swell` | small_crowd_swell 40 | Crowd_Cheers -6 | game/audio/global_sound_logic |
| Medium Crowd Swell | `Medium_Crowd_Swell` | medium_crowd_swell_02 60, medium_crowd_swell_03 60 | Crowd_Cheers -6 | game/audio/global_sound_logic |
| Hell Crowd Swell | `Hell_Crowd_Swell` | hell_crowd_swell 30 | Crowd_Cheers -6 | game/audio/global_sound_logic |
| Crowd OneShots Cheer Close | `Crowd_OneShots_Cheer_Close` | crowd_cheer_sm_08 75/85, crowd_cheer_sm_00 90/105, crowd_cheer_sm_01 75/100, crowd_cheer_sm_02 75/100, crowd_cheer_sm_03 80/95, crowd_cheer_sm_04 75/100, crowd_cheer_sm_05 75/100, crowd_cheer_sm_06 150/178, crowd_cheer_sm_07 140/180 | Crowd_One_Shots -7.58 | game/audio/global_sound_logic |
| Crowd OneShots Boo Close | `Crowd_OneShots_Boo_Close` | crowd_boo_sm_03 170/190, crowd_boo_sm_04 170/190, crowd_boo_sm_05 170/190, crowd_boo_sm_06 170/190, crowd_boo_sm_07 170/190, crowd_boo_sm_08 170/190, crowd_boo_sm_09 170/190, crowd_boo_sm_10 170/190, crowd_boo_sm_01 170/190, crowd_boo_sm_02 170/190 | Crowd_One_Shots -7.58 | game/audio/global_sound_logic |

Which size a venue has (`Change_Crowd_Looping_SFX_*` in `game/audio/global_sound_logic`): small `z_dive`,
`z_party`; medium `z_artdeco`, `z_video`, `z_prison`; large `z_budokan`, `z_wikker`; and `z_hell`. The loop follows
the crowd's state (bad, neutral, good; always good in battle and face-off). Loops, from
`game/audio/backgrounds_structs`, on the bus `Crowd_Beds` (-7 dB):

| Loop | Sample | Volume % |
|---|---|---:|
| `Crowd_Stadium_Good` | heavy_crowd_loop_good_02 | 40 |
| `Crowd_Stadium_Nuetral` | heavy_crowd_loop_nuetral_02 | 160 |
| `Crowd_Stadium_Bad` | heavy_crowd_loop_bad_01 | 135 |
| `Crowd_Medium_Good1` | medium_crowd_loop_good_02 | 70 |
| `Crowd_Medium_Neutral` | medium_crowd_loop_neutral_01 | 100 |
| `Crowd_Medium_Bad` | medium_crowd_loop_bad_01 | 140 |
| `Crowd_Small_Bad` | small_crowd_loop_bad | 60 |
| `Crowd_Small_Good` | small_crowd_loop_good | 88 |
| `Crowd_Small_Neutral` | small_crowd_loop_neutral | 16 |
| `Crowd_Hell_Bad` | hell_crowd_loop_bad | 250 |
| `Crowd_Hell_Neutral` | hell_crowd_loop_neutral | 150 |
| `Crowd_Hell_Good` | hell_crowd_loop_good | 150 |
| `Crowd_Outdoor_Neutral` | outdoor_crowd_loop_neutral | 150 |
| `Crowd_Outdoor_Good` | outdoor_crowd_loop_good | 250 |
| `Crowd_Outdoor_Bad` | outdoor_crowd_loop_bad | 300 |

## Count-in

Each song has `countoff` in `guitar/songlist` (`sticks_normal` if not). The clicks are the notes 70 in the chart's
`<song>_drums_notes` (`Countoff_NoteMap`, `guitar/guitar_notemaps`), so they are part of song time. The fourth number
of a note is its velocity, 100 if absent: over 99 `Hard`, over 74 `Med`, else `Soft`
(`GH_SFX_Countoff_Logic`). The event is `Countoff_SFX_<countoff>_<level>` on the bus `Countoffs` (-7 dB).
`gh3.songs.countoff_count`, `countoff_time` and `countoff_sfx` give all of this per song.

| `countoff` | Sample | Volume % at Soft / Med / Hard |
|---|---|---|
| `sticks_normal` | stickclickmed | 35-42 / 50-65 / 70-76 |
| `sticks_huge` | stickclicklarge | 70-76 |
| `sticks_tiny` | stickclicksmall | 85-95 |
| `HiHat01` | hihatclosed01 | 90-100 |
| `HiHat02` | HiHatOpen02, not in SFX.WAD | 105-115 |
| `HiHat03` | HiHatPedal02, not in SFX.WAD | 110-130 |

Each click also has a random pitch of 95 to 103 %. `gh3.songs.countoff_sfx` returns `NO_SOUND` for the two samples
that are missing.

## The three music tracks

The OGG files are the stems as on the disc: no level change, no normalisation, all three of a song equally long.

From `guitar/guitar_song`:

| Stem | Bus | Under |
|---|---|---|
| guitar | `First_Player_Lead_Playback` | `Guitar_Balance` |
| song | `Band_Playback` | `Band_Balance` |
| rhythm (one player) | `Single_Player_Rhythm_Playback` | `Band_Balance` |
| rhythm (second player) | `Second_Player_Rhythm_Playback` | `Guitar_Balance` |

- `Guitar_Balance` is set to `guitar_playback_volume - 1.5` dB, `Band_Balance` to `band_playback_volume - 1.5` dB.
  A song without a value counts as 0. `charts.bin` holds the song's value **without** the -1.5; `game.blood` subtracts it.
- One player on the rhythm part, in a song of version `gh3`: the rhythm stem is the player's and the guitar stem
  plays as the backing.
- In `p2_career`, `p2_coop` and rhythm training, songs with `use_coop_notetracks` use the `_coop` files. `tools/build_songs.py` converts `one` and `thrufireandflames` to `<song>_coop_{guitar,song,rhythm}.ogg`; the hosts load them when `gh_stat` 32 is 1 (the co-op chart/audio flag).

The player's stem has its own volume, `guitar_volume` (`gh_stat` 9), 100 or 0:

- A miss sets it to 0 (`GuitarWrongNoteSoundLogic`'s caller, the missed-note function at 0x2d0770; also wrong strums).
- A hit sets it back to 100 (`GuitarEvent_HitNotes` calls `update_guitar_volume_cfunc`), and so does a strum in the
  window of the first note (`check_first_note_formed`, `guitar/guitar_events`).
- When a song fails, both balances go to -20 dB and pitch -8 over 3 s (`guitar/guitar_song`).
- Star power adds an echo and a reverb to the guitar (`GH_Star_Power_Verb_On`); the whammy shifts its pitch
  (`set_whammy_pitchshift`). Neither effect is worked out here.
