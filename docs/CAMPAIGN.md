# Career, store, characters and saves

`tools/build_campaign.py` reads the scripts in `expanded/pak/qb.pak.ps2` and writes `port/src/campaign_meta.blood`
(namespace `gh3.campaign`). The output holds numbers and internal identifiers only. Titles, descriptions, style and
finish names and other display text stay on the disc.

```sh
python3 tools/build_campaign.py     # after tools/extract_all.sh; needs nothing else
```

The build stops if a table has a field or flag it does not know, if the progression graph disagrees with the tier
flags, if a script rule listed under "Rules taken from code" is no longer there, or if `qb.pak` and `qb_b.pak` differ
in anything but text in the tables used. (They do differ in text: `qb_b` stores it as wide strings.) Which of the two
the game loads is still not known.

A song is its index in `gh3.songs` (the record in `charts.bin`). All other references are indices into the tables here.
`NONE` is `0xFFFFFFFF`. Script paths below are under `expanded/q/pak/qb/cripts/guitar/`.

## Tables

### Setlists and tiers

| Constant | Source | Meaning |
|---|---|---|
| `SETLIST_CAREER` | `guitar_progression` `GH3_Career_Songs` | 8 tiers, one player |
| `SETLIST_COOP` | `guitar_coop` `GH3_CoopCareer_Songs` | 6 tiers and a 7th list of further songs |
| `SETLIST_QUICKPLAY` | `guitar_progression` `GH3_General_Songs` | 8 tiers |
| `SETLIST_VERSUS` | `GH3_GeneralP2_Songs` | 8 tiers |
| `SETLIST_VERSUS_COOP` | `GH3_GeneralP2_Songs_Coop` | 8 tiers |
| `SETLIST_BONUS` | `store_data` `GH3_Bonus_Songs` | one tier of 25 songs |

40 tiers in all. `SETLIST_START[s]..SETLIST_START[s+1]` are the tiers of setlist `s`; per tier:

| Table | Meaning |
|---|---|
| `TIER_SONG_START`, `TIER_SONGS` | the songs, in order; boss and encores are the last ones |
| `TIER_FLAGS` | 1 `encorep1`, 2 `encorep2`, 4 `boss`, 8 `nocash` |
| `TIER_VENUE` | index into `VENUE_ID` |
| `TIER_DEFAULT_UNLOCKED` | songs open from the start (`defaultunlocked`), else 0 |
| `TIER_MOVIE` | movie played after the tier, or `NONE` |

`tier_regular_count`, `tier_encore_slot` and `tier_boss_slot` follow `Progression_GetNumTierSong`,
`Progression_GetEncoreSong` (type any) and `Progression_GetBossSong`.

There is **one song order for all four difficulties**. The difficulty only changes how many songs open the next step.

`VENUE_ID`, `VENUE_ZONE`: `guitar` `LevelZoneArray` and `LevelZones`, 11 entries, of which `viewer`, the credits and
the soundcheck are not concert venues. `MOVIE_ID`: the 20 non-empty ids of `menu/menu_bonus_videos` `bv_text_array`.

### Progression

| Constant | Source |
|---|---|
| `SONGS_TO_PROGRESS` | `GH3_Career_NumSongToProgress`, `GH3_COOPCareer_NumSongToProgress`; both 3, 3, 4, 4 |
| `PASS_STARS` = 3 | `Progression_CheckSongComplete`, `...EncoreComplete`, `...BossComplete` (more than 2 stars) |
| `BOSS_SONG` | `bossslash`, `bosstom`, `bossdevil`, the order of `boss_character` in `guitar_events` |
| `BEAT_GAME_SONG` | bonus song 25, opened by `Progression_TierComplete` when the career is beaten |
| `REWARD_*` (16) | `GH3_Career_Progression` and `GH3_CoopCareer_Progression`, the `Progression_UnlockGuitar` atoms |

How a career tier runs, from the atom lists (`GH3_Career_Progression`, `GH3_CoopCareer_Progression`):

1. Pass enough songs of the tier.
2. With `boss`: the boss song opens; pass it.
3. With an encore: the encore opens; pass it.
4. The tier is complete; the next tier and its venue open (`Progression_UnlockTier`, `Progression_UnlockVenue`).

Career tier 8 has a boss and no encore. In co-op, completing tier 6 finishes the game and also opens list 7.

Rewards put an instrument **up for sale**; it still has to be bought. One career gives guitars, co-op career gives
basses. For each difficulty there is one for finishing the career (`REWARD_FIVE_STARS` 0) and one for five stars on
every song except boss songs, encores included (`Progression_CheckSong5Star`). In co-op the difficulty is the lower of
the two players' (`progression_getdifficulty`), and the five-star check also covers list 7.

### Stars and cash

`song_stars`: 5 from 2.8 times the base score, 4 from 2 times, otherwise 3 (`Progression_SongWon`). It does the same
`f32` comparison as `gh3.play.stars`.

`cash_reward` and `CASH_*`: the 24 rows of `Cash_System_rules` (difficulty, stars before, stars now, amount). From
`Progression_SongWon` and `Progression_AwardCash`:

- Paid only when the best stars of a song go up, only on the career setlist tab, and not for a `nocash` tier.
- A won boss song is set to 5 stars before this, so it pays the 5-star row.
- In co-op career the stars are `(player1 + player1) / 2`: the script uses player 1 twice.

### Store

`ITEM_*`, 203 items. `ITEM_PRICE` is in the game's cash. `ITEM_OWNED` and `ITEM_FOR_SALE` are the state of a new save.

| `ITEM_KIND` | Count | Source (`store_data`) | `ITEM_REF` | New save |
|---|---|---|---|---|
| song | 24 | `store_song_data` | song | for sale |
| video | 4 | `Bonus_videos` | movie | for sale |
| guitar | 27 | `Bonus_Guitars` | instrument | for sale |
| guitar finish | 49 | `Bonus_Guitar_Finishes` | instrument | for sale |
| bass | 5 | `Bonus_Basses` | instrument | for sale |
| bass finish | 6 | `Bonus_Bass_Finishes` | instrument | for sale |
| secret guitar | 13 | `Secret_Guitars` | instrument | not for sale |
| secret bass | 8 | `Secret_Basses` | instrument | not for sale |
| character | 5 | `Secret_Characters` | body | the first three not for sale |
| outfit | 8 | `Bonus_Outfits` | body | for sale |
| style | 54 | `Bonus_Styles` | body | every 6th owned |

- `FREE_GUITAR`, `FREE_BASS`: `Free_Guitars`, `Free_Basses`.
- The first three characters go up for sale when their boss song is won: `BOSS_SONG[k]` opens the k-th character
  item (`guitar_events`).
- Buying a character also gives its profile's default instrument (`menu/menu_store` `store_buy_character`). This is
  how the five secret guitars without a career reward are obtained.
- Which styles start owned comes from `setup_unlocks`: list index divisible by 6.
- `store_song_data` has no price for the 25th bonus song; it is `BEAT_GAME_SONG`.
- In the port, `gh3.qb.store_init_tags` (`port/src/options_store.blood`) fills
  the store's global tags from `ITEM_ID`/`ITEM_KIND`/`ITEM_OWNED`/`ITEM_FOR_SALE`
  (`unlocked`, `unlocked_for_purchase`), the five band sections'
  `cash = START_CASH`, `name = ''`, `first_play = 1`, zero achievement
  counters, and the default `player1/2_character_params` (`axel`,
  `ITEM_ID[DEFAULT_GUITAR]`, style 1, outfit 1). The store scripts run on
  those tags in `MenuState.sub_vm` and sync changes back to the main VM;
  career earnings, progression unlocks and memory-card saves are not run.

### Characters and instruments

| Table | Source | Columns |
|---|---|---|
| `BODY_*` (87) | `guitar_band_profile_data` `musician_body` | `desc_id`; `asset_context`, empty if the record has none |
| `INSTRUMENT_*` (117) | `musician_instrument` | `desc_id`; type 0 guitar, 1 bass, 2 none given (drum kits and such); `guitar` (the model family, may be empty); file name of `pak` |
| `PROFILE_*` (23) | `guitar_band_profile` `Musician_Profiles` | `name`; `type`; default body and instrument, or `NONE`; styles per outfit |

The `download_*` lists are empty on the disc. Mesh paths, skeletons, animation sets and the rest of a profile are not
in the tables.

### A new save

`guitar_globaltags` (`default_bandtags`, `default_characterguitartags`, `default_topscores_*`) and `guitar`
(`num_career_bands`): `CAREER_BANDS` 5, `START_CASH` 0, `DEFAULT_GUITAR`, `DEFAULT_BASS`, and `DEFAULT_TOP_SCORES`
(5 per difficulty, easy first). The names that go with the top scores are not copied. User options
(`setup_user_option_tags`) and training tags are not in the tables.

## Rules taken from code

These are not tables. The builder checks that the script still says so: the star thresholds, the pass mark, no cash
without more stars, the last career song opening bonus song 25, the new-save state of secret and bonus items and of
the first three characters, every 6th style, the character's instrument, and the tag set name `initial_v43`.

## PS2 save file

Read from `Mc::CSaveMgr::sSaveFileToCard` 0x1e3c30, `sLoadFileFromCard` 0x1e4198, `sGetFixedFileSize` 0x1e33a8,
`Mc::CProgressionSave::GenerateDataFromGame` 0x2dd878 and `ApplyDataToGame` 0x2dd8e0, and
`guitar_memcard` `memcard_file_types_PS2`. No save file from a console has been checked against this.

Little endian. A header of 28 bytes, two serialised script structs, fill.

| Offset | |
|---|---|
| 0 | `u32` CRC of bytes 0 to `[20]`, with this field zero |
| 4 | `u32` CRC of the first block |
| 8 | `u32` length of the first block |
| 12 | `u32` CRC of an extra blob, 0 if there is none |
| 16 | `u32` length of the extra blob |
| 20 | `u32` 28 + both blocks |
| 24 | `u32` version, 54 (`SAVE_VERSION`) |
| 28 | first block: a summary struct, with `filename` added |
| 28 + `[8]` | second block: the data struct, with `saveinvalidduetoleethacker` and `globaltags` |
| `[20]` | the extra blob, then `0x69` up to the file size |

- The CRC is the usual CRC-32 table (0xEDB88320, checked against `Crc::CRCTable`), start `0xFFFFFFFF`, no final xor,
  case kept.
- File size: 262144 + 28, rounded up to 1024: 263168 bytes.
- Loading rejects a wrong header CRC, `[20]` over 500000, or another version. Progress is applied only if the saved
  `globaltag_checksum` equals the running one.
- Progress is the set of all "global tags": named structs for every song and difficulty, setlist entry, tier, band,
  instrument, character, video and option (`guitar_globaltags` `setup_globaltags` lists them).

Decoded in 2026-12-30 (`docs/PERSISTENCE.md#ps2-progress-file-decoded`, implemented and tested by
`port/src/ps2save.blood` / `ps2save_tests.blood`): the two blocks are `Script::WriteToBuffer`/`ReadFromBuffer`
serialized `CStruct`s (type byte + 4-byte QbKey name + payload, nested structs ending in a 0 byte; the
`writetobuffer_compressionlookuptable_8/_16` script globals are empty so names are raw). The summary block is one
string field `filename` (`GH3Progress`); the data block is the checksum field `saveinvalidduetoleethacker = false`
plus a `globaltags` structure of section QbKeys -> structure of key QbKeys -> values. The file is
`263168` bytes (`round_up(262144 + 28, 1024)`), with version 54 and the case-sensitive CRC-32 (poly `0xEDB88320`,
start `0xFFFFFFFF`, no final xor) over bytes `0..[20]` and over each block. Integer/float values use compact type
bytes (0 no payload, 1/2/13/14/15/16/17/18/19, nested 10, array 12, pair 5, vector 6, globalref 26); fill after the
used bytes is `0x69`.
`globaltag_checksum` is built by `setup_globaltags` in `guitar_globaltags.qb.q`: starting from
`initial_v43 = 0xeeb9ac8a` it adds QbKeys for songs/difficulties, setlists, bands, options, training, store,
character/guitar, online, character and achievement tags and stores the sum in section/key `globaltag_checksum`;
`ApplyDataToGame` reads that saved checksum and compares it with the running one. The port does not compute or gate
on it yet.

Still unknown/unimplemented: a save written/loaded by a real PS2 (no console file was checked), the exact `filename`
suffix used on a card, the card folder and icon files (`s_make_ps2_dir_and_icons`), what a nonzero extra blob holds,
and whether any path populates the compression tables. The port has the codec but hosts still write the port save
(`docs/PERSISTENCE.md`) and have no PS2 import/export UI. That 54 (the PS2 list) and not 48 (the other list) is the
version used is inferred from the platform.

## Differences with songs_meta

None: the career tiers, encore and boss flags and bonus songs are the same, and a test says so.

## Oddities on the disc

- Co-op list 7 names a second venue, `level2 = load_z_wikka`, which is not in `LevelZones`. It is not exported.
- `store_buy_character` has a special case for a second Satan outfit that is in no store list.
- Quickplay tiers 7 and 8 have fewer encores than the others, and no quickplay or versus tier has a boss song.

## Not covered

The scripts define these, but they are not exported: the achievement list (`guitar_achievements`), cheats, the
demo and download setlists, and the menus themselves. Boss battle settings (`guitar_boss` `Boss_*_Props`) are in
`port/src/boss.blood` and the boss chart block in `songs_meta.blood` (docs/GAMEPLAY.md). In
`port`, `gh3.campaign` is used by the store's initial tags and tests, the single-player career
(`port/src/career.blood`) and the co-op career (`port/src/coop_career.blood`), documented in `docs/CAREER.md`:
difficulty select, both setlists, stars/cash rewards, tier, encore, boss, list 7, bonus song and reward unlocks
and the original global tag names. `build_campaign.py` also checks the co-op progression atoms, the co-op
`SONGS_TO_PROGRESS` row and the `REWARD_COOP` rows. The store's initial tags, the career rules and the
store/career cash flow use `gh3.campaign`; the PS2 save file format is still not implemented (the port has its own
save, `docs/PERSISTENCE.md`).
rules and the store/career cash flow use `gh3.campaign`; the PS2 save format has a tested library codec
(`port/src/ps2save.blood`) but is not wired into the hosts or card UI, and the port save remains
`docs/PERSISTENCE.md`.

## Band names and the store picker in the port (2026-12-30)

`gh3.menuscript.build` seeds the band info `name` tags (empty) for
`band1..band6_info_p1_career` and `_p2_career`, the `Progression` tags and
the default `player1/2_character_params` (`gh3.qb.seed_band_tags`, missing
fields only). `gh3.qb.store_init_tags` now fills only missing tags, so band
names written by MANAGE BAND (and cash set by a save) survive the first
store entry; it still seeds the item `unlocked`/`unlocked_for_purchase`
tags, achievement counters, and the five bands' `cash`/`first_play` when
absent. Store screens read and write the chosen band through
`get_current_band_info` -> `band<N>_info_p1_career` using the script global
`$current_band`; the band picker (`options_choose_band_for_store_fs`) sets
it before `create_store_menu`. The delete confirm's original
`menu_confirm_band_delete_select_yes` resets both careers' info sections to
`$default_bandtags`; the per-band song/tier progress stacks it pushes/popped
are not represented in the port yet (the push of empty sections records
nothing). Details and input in `docs/OPTIONS.md`, `docs/MENUFLOW.md`.
