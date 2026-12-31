# Inventory

Measured on 2026-12-30 from the ISO, unless a line says otherwise.

| | |
|---|---|
| Disc | PS2, PAL, `SLES_549.62`, `VER = 1.01`, volume `GH3C`, mastered 2007-09-18 |
| ISO | 4,337,729,536 bytes, MD5 `e51e79bf3ca4b49be51656e0fdc912e1` |
| Executable | 2,625,280 bytes, SHA-1 `03a6d76d2f6a90869a5f2ae866437155c8ecb430`, MIPS III (R5900), stripped, GCC, built 2007-09-18 |
| Engine | Neversoft's (Tony Hawk series). Source paths say `c:/nxcommon_gh3c/code/...`. Nothing in common with the Harmonix engine of GH2 |

## The three finds that matter most

1. **Every function has its original name.** `localf.bin` in the WAD is the symbol table of *this*
   executable: 11,456 symbols, 9,836 of them in `.text`, covering all but 32 KB of it. Of 5,693 addresses
   that `jal` instructions call in its range, 5,681 are the start of a symbol (`tools/symbols.py match`).
2. **Most of the game is script, and all of it decompiles.** 1,902 script files (1,417 different) with
   9,821 scripts turn into text with no failures. The debug files on the disc give the original names.
3. **Charts are plain data.** Times are already in milliseconds, so no MIDI or tempo map is needed.

`gh3c.bin` and `skate7.bin` are symbol tables too, but of *other* builds: their addresses do not match
(112 and 149 of 5,654). Use them only as extra hints.

## Files on the disc

| Path | Files | Bytes | What |
|---|---:|---:|---|
| `MUSIC/?/*.IMF` | 89 | 2,280,652,800 | Songs: guitar, song and rhythm, each stereo, 33,075 Hz |
| `*.MSV` | 461 | 1,123,611,408 | 453 practice files in `MUSIC/{125,150,200}` (mono, 11,025 Hz, guitar and rhythm), 8 in `STREAMS/OTHER/ENCBLD` |
| `*.ISF` | 110 | 112,984,064 | 73 song previews in `MUSIC`; intros, encores, menu music and boss voices in `STREAMS` |
| `DATAP.WAD` (+ `.HED`) | 1 | 428,419,072 | All other game data, 5,982 files |
| `MOVIES/*.PSS` | 25 | 331,546,724 | MPEG-2, 640x448 |
| `SOUNDS/SFX.WAD` | 1 | 31,817,728 | 642 sounds |
| `IOP/*` | 15 | 892,385 | Sound, pad and memory card drivers |
| `DATAPD.HDP`, `DATAPF.HDP` | 2 | 152,540 | Second index of the WAD; not decoded, not needed |

## Inside the WAD

| Folder | Files | What |
|---|---:|---|
| `anims` | 3,465 | Band 3,259, crowd 102, venues 40, test drum 27, rig 22, ped 13, 2 key tables |
| `images` | 927 | Menus 444, highway 112, photos 90, credits 81, HUD 63, training 50, battle 34 and others |
| `models` | 650 | Guitars 218, guitarists 164, basses 58, props 57, HUD 51, crowd 36 and others |
| `pak` | 558 | 335 model packs, 208 menu screens (`flow_state`), the main scripts (`qb`), names (`dbg`) |
| `songs` | 270 | 90 real packs; the 180 `_gfx` and `_sfx` files are 47-byte placeholders |
| `zones` | 66 | 8 venues, plus `global`, credits, sound check, viewer and `z_world` |
| `skeletons` | 25 | Characters, guitars, crowd |

All `.pak` files together hold these records:

| Type | Count | Type | Count | Type | Count |
|---|---:|---|---:|---|---:|
| `.ska` animation | 3,356 | `.sqb` script | 595 | `.nqb` script | 84 |
| `.img` image | 2,148 | `.stex` textures | 326 | `.shd` | 76 |
| `.qb` script | 1,000 | `.skin` skinned mesh | 298 | `.ske` skeleton | 50 |
| `.dbg` names | 734 | `.mqb` charts, scripts | 223 | `.pimg` | 36 |
| `.mdl` model | 29 | `.tex` textures | 26 | `.geom` venue mesh | 25 |
| `fdc939b7` (unknown) | 10 | `.pfx` particles | 6 | | |

## Executable

Size of the code per C++ namespace (first ones), from the symbol table:

| Namespace | Functions | Bytes | What (from the names) |
|---|---:|---:|---|
| `Nx` | 1,687 | 339,620 | Renderer |
| `Obj` | 1,409 | 284,100 | Game objects and components |
| `NxPs2` | 429 | 164,048 | PS2 half of the renderer |
| **`GuitarFuncs`** | **299** | **158,032** | **The guitar game: input, hits, score, star power, gems** |
| `CFuncs` | 738 | 144,212 | Commands that scripts call |
| `Script` | 459 | 117,768 | Script interpreter |
| `Gfx` | 422 | 104,412 | Animation blending, model building |
| `Front` | 227 | 73,032 | Menu elements |
| `Anm` | 196 | 55,940 | Animation |
| `Net`, `GameNet` | 489 | 63,116 | Online play |
| `Sfx`, `Pcm` | 296 | 58,812 | Sound |

GH2 had 11,489 functions, none with a name. Here there are 9,836, all named.

## Rules already found in the scripts

From `guitar/guitar_tweaks` and `guitar/guitar_score` in the decompiled `pak/qb`. The names are the game's. How the
code combines them is **not** checked yet; read `GuitarFuncs` for that.

| Name | Value |
|---|---|
| `check_time_early` / `check_time_late` | 0.116 / 0.1 |
| `hammer_time_early` / `hammer_time_late` | 0.083 / 0.083 |
| `default_hammer_on_measure_scale` | 2.95 |
| `strum_before_forming` / `form_before_strumming` | 0.034 / 0.025 |
| `ignore_strums_after_hammers` | 0.05 |
| `ps2_gem_offset` / `ps2_input_offset` | -41 / -41 |
| `points_per_note_per_beat` | 25 on every difficulty |
| `star_power_drain_rate` / `_coop` | 12.5 / 16.6666 |
| `star_power_whammy_add` / `_coop` | 3.3333 / 2.5 |
| `star_power_sequence_bonus` | 25 |
| `health_change_good_*` easy, medium, hard, expert | 0.029, 0.0145, 0.0135, 0.012 |
| `health_change_bad_*` easy, medium, hard, expert | -0.053, -0.0267, -0.0374, -0.048 |

## Career

| Tier | Venue | Songs |
|---|---|---|
| 1. Starting out small | Backyard Bash (`z_party`) | slowride, talkdirtytome, hitmewithyourbestshot, storyofmylife, rocknrollallnite |
| 2. Your first real gig | Mitch's Moose Lounge (`z_dive`) | mississippiqueen, schoolsout, sunshineofyourlove, barracuda, bosstom, bullsonparade |
| 3. Making the video | Video Shoot (`z_video`) | whenyouwereyoung, missmurder, theseeker, laydown, paintitblack |
| 4. European Invasion | Ye olde Royal Odeon (`z_artdeco`) | paranoid, anarchyintheuk, koolthing, mynameisjonas, evenflow |
| 5. Bighouse blues | Shanker's Island (`z_prison`) | holidayincambodia, rockulikeahurricane, sameoldsonganddance, lagrange, bossslash, welcometothejungle |
| 6. The Hottest band on Earth | Desert Rock Festival (`z_wikker`) | blackmagicwoman, cherubrock, blacksunshine, themetal, pridenjoy |
| 7. Live in Japan | Kaiju Megadome (`z_budokan`) | beforeiforget, stricken, threesandsevens, knightsofcydonia, cultofpersonality |
| 8. Battle for your soul | Lou's Inferno (`z_hell`) | rainingblood, cliffsofdover, numberofthebeast, one, bossdevil |

Co-op career has 6 tiers of 5 songs plus "Unlocked Songs", and 6 songs that single player does not have:
sabotage, reptilia, suckmykiss, citiesonflame, helicopter, monsters. The store sells 25 bonus songs.

Guitarists in `models/guitarists`: axel, casey, izzy, johnny, judy, lars, midori, xavier; also robot,
fowlvis, satan, slash and morello.

Not in GH2 and new work: boss battles, battle mode with attacks, co-op career, online play, movies.

## Songs

73 songs (3 of them boss battles), 3 lag tests and 13 tutorials. The audio key is the file name in `MUSIC`. The
length is that of the audio file, which is padded to whole blocks, so the song is a little shorter. Through The Fire
And Flames and One also have a separate co-op audio file.

| Song | Title | Artist | Audio key | Length | Notes easy / medium / hard / expert |
|---|---|---|---|---:|---|
| `anarchyintheuk` | Anarchy in the U.K. | The Sex Pistols | A86A21FF | 3:48 | 368 / 679 / 691 / 792 |
| `avalancha` | Avalancha | Heroes del Silencio | C88D7504 | 6:28 | 561 / 671 / 881 / 969 |
| `barracuda` | Barracuda | Heart | AEE0DC58 | 4:37 | 401 / 646 / 838 / 858 |
| `beforeiforget` | Before I Forget | Slipknot | E8AB11E2 | 4:37 | 536 / 752 / 1078 / 1091 |
| `bellyofashark` | In The Belly Of A Shark | Gallows | 0F590888 | 3:00 | 251 / 420 / 583 / 738 |
| `blackmagicwoman` | Black Magic Woman | Santana | 00D5E836 | 5:32 | 370 / 479 / 673 / 728 |
| `blacksunshine` | Black Sunshine | White Zombie | A9F17F64 | 4:37 | 367 / 501 / 782 / 994 |
| `bossslash` | Guitar Battle vs. Slash | Slash | F372F551 | 4:02 | 264 / 385 / 568 / 886 |
| `bosstom` | Guitar Battle vs. Tom Morello | Tom Morello | C27EFFAE | 3:41 | 178 / 228 / 355 / 496 |
| `bossdevil` | Guitar Battle vs. Lou | The Charlie Daniels Band | F2937A7E | 6:42 | 727 / 1286 / 2150 / 2398 |
| `bullsonparade` | Bulls on Parade | Rage Against the Machine | B3AE1B7A | 4:09 | 320 / 529 / 743 / 743 |
| `cantbesaved` | Can't Be Saved | Senses Fail | A401F325 | 3:28 | 303 / 461 / 706 / 723 |
| `cherubrock` | Cherub Rock | The Smashing Pumpkins | 8CF2B87A | 5:12 | 440 / 720 / 891 / 1163 |
| `citiesonflame` | Cities On Flame with Rock & Roll | Blue Oyster Cult | 2D77BC7D | 4:16 | 353 / 483 / 689 / 910 |
| `cliffsofdover` | Cliffs Of Dover | Eric Johnson | CE75E130 | 4:23 | 381 / 631 / 929 / 1240 |
| `closer` | Closer | Lacuna Coil | 0FEC074A | 3:21 | 285 / 423 / 467 / 467 |
| `cultofpersonality` | Cult Of Personality | Living Colour | 23FC5B5F | 5:05 | 508 / 724 / 997 / 1278 |
| `dontholdback` | Don't Hold Back | The Sleeping | 2FCD2D86 | 4:44 | 514 / 710 / 851 / 945 |
| `downndirty` | Down 'N Dirty | LA Slum Lords | 17221CBD | 5:39 | 520 / 766 / 1103 / 1278 |
| `evenflow` | Even Flow | Pearl Jam | 80D135F1 | 5:12 | 403 / 516 / 811 / 1047 |
| `fcpremix` | F.C.P.R.E.M.I.X. | The Fall of Troy | 1821171E | 4:09 | 485 / 903 / 1198 / 1362 |
| `generationrock` | Generation Rock | Revolverheld | 725509F3 | 2:53 | 270 / 479 / 658 / 734 |
| `gothatfar` | Go That Far | Bret Michaels Band | 1A075876 | 3:07 | 284 / 504 / 751 / 835 |
| `helicopter` | Helicopter | Bloc Party | 5A9FD9AE | 3:55 | 418 / 544 / 694 / 871 |
| `hitmewithyourbestshot` | Hit Me With Your Best Shot | Pat Benatar | 68E8ACF5 | 3:14 | 242 / 401 / 454 / 491 |
| `hierkommtalex` | Hier Kommt Alex | Die Toten Hosen | C3189706 | 4:16 | 468 / 829 / 836 / 982 |
| `holidayincambodia` | Holiday In Cambodia | The Dead Kennedys | F6A3347D | 4:51 | 406 / 678 / 1144 / 1361 |
| `imintheband` | I'm In The Band | Hellacopters | 6A9010DD | 3:34 | 320 / 389 / 593 / 717 |
| `impulse` | Impulse | An Endless Sporadic | 15E308F4 | 4:37 | 365 / 551 / 825 / 1054 |
| `inlove` | In Love | Scouts of St. Sebastian | 310246E3 | 4:09 | 292 / 529 / 770 / 910 |
| `koolthing` | Kool Thing | Sonic Youth | 51AD6E8C | 4:16 | 408 / 608 / 895 / 1032 |
| `knightsofcydonia` | Knights of Cydonia | Muse | 335A5A9F | 6:00 | 587 / 959 / 1596 / 1917 |
| `lagrange` | La Grange | ZZ Top | 700C4085 | 3:55 | 444 / 560 / 690 / 815 |
| `laydown` | Lay Down | Priestess | 24541776 | 3:21 | 361 / 697 / 762 / 767 |
| `mauvaisgarcon` | Mauvais Garçon | NAAST | 55D68BD3 | 3:07 | 279 / 453 / 545 / 780 |
| `metalheavylady` | Metal Heavy Lady | Lions | 10172F4D | 2:39 | 291 / 384 / 489 / 601 |
| `minuscelsius` | Minus Celsius | Backyard Babies | 55E6D8D4 | 3:48 | 287 / 416 / 605 / 613 |
| `mississippiqueen` | Mississippi Queen | Mountain | B2BA98AD | 2:46 | 179 / 324 / 337 / 376 |
| `missmurder` | Miss Murder | AFI | 9AC28451 | 3:48 | 263 / 409 / 735 / 739 |
| `monsters` | Monsters | Matchbook Romance | 5E055837 | 4:23 | 405 / 628 / 937 / 1091 |
| `mycurse` | My Curse | Killswitch Engage | 48130F42 | 4:23 | 460 / 766 / 908 / 1399 |
| `mynameisjonas` | My Name Is Jonas | Weezer | DDEBC0CE | 3:41 | 455 / 596 / 709 / 843 |
| `nothingformehere` | Nothing For Me Here | Dope | 17C2BF3D | 3:07 | 308 / 555 / 681 / 947 |
| `numberofthebeast` | The Number of the Beast | Iron Maiden | 4EE17225 | 4:37 | 573 / 671 / 1233 / 1515 |
| `one` | One | Metallica | 8593790E | 7:44 | 600 / 1310 / 2025 / 2207 |
| `paintitblack` | Paint It Black | The Rolling Stones | 614910AE | 4:02 | 393 / 601 / 706 / 942 |
| `paranoid` | Paranoid | Black Sabbath | 9F667DE2 | 3:00 | 264 / 395 / 662 / 685 |
| `prayeroftherefugee` | Prayer Of The Refugee | Rise Against | B7F75EAB | 3:41 | 327 / 520 / 692 / 745 |
| `pridenjoy` | Pride and Joy | Stevie Ray Vaughan | 8EBC7218 | 3:55 | 437 / 544 / 845 / 982 |
| `radiosong` | Radio Song | Superbus | 822B4762 | 2:32 | 319 / 365 / 495 / 519 |
| `rainingblood` | Raining Blood | Slayer | 1CBD9BE7 | 4:30 | 546 / 695 / 1043 / 1247 |
| `reptilia` | Reptilia | The Strokes | 233F951A | 3:48 | 367 / 571 / 818 / 829 |
| `rocknrollallnite` | Rock and Roll All Nite | Kiss | DA21ECBA | 3:48 | 239 / 344 / 398 / 515 |
| `rockulikeahurricane` | Rock You Like A Hurricane | Scorpions | 2B3B8EC0 | 4:30 | 333 / 599 / 739 / 843 |
| `ruby` | Ruby | The Kaiser Chiefs | 33A522F2 | 3:41 | 257 / 330 / 433 / 463 |
| `sabotage` | Sabotage | Beastie Boys | 71B14112 | 3:21 | 279 / 401 / 640 / 651 |
| `sameoldsonganddance` | Same Old Song and Dance | Aerosmith | 4771DA76 | 3:21 | 288 / 422 / 474 / 626 |
| `schoolsout` | School's Out | Alice Cooper | 80540F4B | 3:41 | 265 / 318 / 424 / 441 |
| `shebangsadrum` | She Bangs The Drums | The Stone Roses | 468C655D | 4:09 | 327 / 406 / 628 / 684 |
| `slowride` | Slow Ride | Foghat | FC3DB2E8 | 4:23 | 287 / 477 / 517 / 551 |
| `stricken` | Stricken | Disturbed | AD7C54BA | 4:23 | 549 / 903 / 1026 / 1080 |
| `storyofmylife` | Story Of My Life | Social Distortion | 24E5E579 | 6:00 | 510 / 708 / 927 / 935 |
| `suckmykiss` | Suck My Kiss | Red Hot Chili Peppers | 4A7D84EB | 3:48 | 284 / 479 / 617 / 703 |
| `sunshineofyourlove` | Sunshine of Your Love | Cream | 9CBFE5E3 | 4:37 | 395 / 501 / 596 / 701 |
| `talkdirtytome` | Talk Dirty to Me | Poison | D10828C8 | 4:02 | 380 / 460 / 750 / 772 |
| `takethislife` | Take This Life | In Flames | 348C4908 | 3:48 | 450 / 800 / 1368 / 1608 |
| `themetal` | The Metal | Tenacious D | 54E72043 | 3:00 | 353 / 460 / 653 / 882 |
| `theseeker` | The Seeker | The Who | 5CA68A94 | 3:41 | 345 / 451 / 648 / 760 |
| `thewayitends` | The Way It Ends | Prototype | 2A49D730 | 5:32 | 523 / 614 / 1250 / 1883 |
| `threesandsevens` | 3's & 7's | Queens of the Stone Age | 52F25C10 | 3:48 | 435 / 550 / 939 / 961 |
| `thrufireandflames` | Through The Fire And Flames | Dragonforce | 40797ADD | 7:30 | 1102 / 1823 / 2723 / 3722 |
| `welcometothejungle` | Welcome To The Jungle | Guns N Roses | 3ADA655D | 4:44 | 425 / 587 / 748 / 937 |
| `whenyouwereyoung` | When You Were Young | The Killers | E8BAF4E5 | 3:55 | 285 / 485 / 549 / 564 |
| `synctest` | DEBUG - VISUAL LAG TEST | NS | D4A5E1BA | 0:00 | 70 / 70 / 70 / 70 |
| `synctestplaytoaudio` | DEBUG - AUDIO LAG TEST | NS | BB44DE63 | 0:00 | 64 / 64 / 64 / 64 |
| `synctestaudioandvisual` | DEBUG - COMBINED AUDIO/VISUAL TEST | NS | EBED68EB | 1:02 | 70 / 70 / 70 / 70 |
| `tutorial_1b` | Tutorial_1B |  | EDC8E6ED | 0:48 | 23 / 23 / 23 / 23 |
| `tutorial_1c` | Tutorial_1C |  | 9ACFD67B | 0:55 | 21 / 21 / 21 / 21 |
| `tutorial_1d` | Tutorial_1D |  | 04AB43D8 | 0:55 | 20 / 20 / 20 / 20 |
| `tutorial_1e` | Tutorial_1E |  | 73AC734E | 0:55 | 21 / 21 / 21 / 21 |
| `tutorial_2a` | Tutorial_2A |  | 5FECE494 | 0:55 | 21 / 21 / 21 / 21 |
| `tutorial_2b` | Tutorial_2B |  | C6E5B52E | 0:55 | 20 / 20 / 20 / 20 |
| `tutorial_2c` | Tutorial_2C |  | B1E285B8 | 0:55 | 21 / 21 / 21 / 21 |
| `tutorial_3a` | Tutorial_3A |  | 46F7D5D5 | 0:34 | 17 / 17 / 17 / 17 |
| `tutorial_3b` | Tutorial_3B |  | DFFE846F | 0:41 | 20 / 20 / 20 / 20 |
| `tutorial_3c` | Tutorial_3C |  | A8F9B4F9 | 0:34 | 33 / 33 / 33 / 33 |
| `tutorial_3d` | Tutorial_3D |  | 369D215A | 0:41 | 20 / 20 / 20 / 20 |
| `tutorial_4c` | Tutorial_4C |  | E7B8223E | 0:34 | 20 / 20 / 20 / 20 |
| `tutorial_4e` | Tutorial_4E |  | 0EDB870B | 0:41 | 20 / 20 / 20 / 20 |
