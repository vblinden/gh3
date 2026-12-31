# Highway and HUD

What `port/src/highway.blood`, `hud.blood` and `text.blood` draw, and where the numbers come from. Scripts are in
`expanded/q/pak/qb/cripts/guitar/` (`guitar_highway`, `guitar_hud_2d`, `guitar_tweaks`, `guitar_gems`); the
perspective is from the executable. Coordinates are the original's 1280x720, drawn at 960x540 (x 0.75).

## Shape

- Playline y 655, highway height 350, so the top is y 305. Half width 80 at the top, 256 at the bottom.
- Lane l (0-4) runs from x 576 + 32 l at the top to 435.2 + 102.4 l at the bottom.
- Time from top to playline: easy 2.5 s, medium 2, hard 1.75, expert 1.5.
- Perspective: a table of 1024 rows, each row's depth step 1.00089^1.00154 times the one before, scaled to 0-1.
- The neck texture repeats 1.5 times over the length and moves with the notes. The top 30 units fade in.

## Layers, back to front

| What | Size and place |
|---|---|
| star power glow | 32x128 picture x 4 (x 4.4 high), 55 out and 55 down from the side bar, in its rotated frame |
| neck, fret bars, strings | strings 1.3 x 1.6, grey 200 |
| side bars | 0.6 x 2 at x 336 and 944, y 742.5, turned along the edge |
| star power lightning | 8 frames of 80 ms, 0.25 x 0.45, along the side bars, added |
| sustains | width 20 + 36 f; the round end takes the first 32 rows, V 40 % to 75 %; whammy waves 1 to 2 x wide |
| buttons | mid (z 3.6), neck (3.7), head (3.8), lip (3.9). The head rises 20 units on a hit and sinks in 0.1 s |
| gems | scale 0.5 at the top to 1.6; star gems x 1.3 with a 4x4 sheet of frames |
| hit flames | 4x4 sheet, 96x192, 15 frames, added |

A raised button is drawn over the gems. Held and raised shows the cap lit, held shows the pressed head.

## HUD

Containers have scale 0.7: rock meter at (1260, 692), score at (300, 650), note counter at (330, 810) and up to its
place when shown. Children of `HUD2D_rock_body` inherit its scale 2: their offsets and sizes double.

- Rock needle: at (136, 170) in the body, 16x128, pivot (0.5, 0.8).
- Star power tubes rise when star power is ready and drop one by one when it is used up.
- Multiplier lights: 10 for a streak over 30, else the streak within the current ten. Their colour follows the
  multiplier; blue in star power.
- Counter digits at x 222 - 37 i, y 70, for i 1 to 4. Score right-aligned at (222, 80), font `num_a9`.
- **Co-op HUD** (`coop_career_hud_2d_elements`): scale 0.75, score body at (730, 13) with score text at
  (226, 95), frame width 200; rock meter at (730, 440), note counter at (750, 73) sliding from above
  (`offscreen_note_streak_bar_off = (0, -600)`). The rock body and needle use `HUD_2P_C_*`/`HUD_2P_NEEDLE`
  textures; the five streak lights and multiplier nixies are children of the rock container (light containers
  at (128,128), rotations 223/202/181/160/139, bulbs at (0,-80), rot 90, 32x32; nixies at (70,70), scale 0.9).
  One shared HUD shows the combined score, average health (needle ±74 degrees, green above 24.67, red below
  -24.67, flashing red at <= -55.5) and the sum of both streaks.

## Pictures

`.img` and `.pimg` files hold the bottom row first; `tools/img.py` turns them. Fonts are the right way up.

## Boss battles

`port/src/boss_hud.blood`, `highway.draw_boss` and the boss branch of `highway.draw` use the battle layout from
`guitar_hud_2d_battle.qb.q` / `guitar_tweaks.qb.q`:

- Player 1 highway is shifted by -235 and player 2 by +235 1280-units (`x_offset_p2 = 235`); both use the
  2-player travel time (`boss.travel_ms`, 0.8 scroll factor). Player 2 uses Slash/Morello/Lou's neck texture and
  its rhythm chart; only pending notes are drawn (the boss hits/misses at the playline).
- Two rock meters at battle_hud positions (280,100)/(1180,100), scaled 0.75, each with the 2P battle frame,
  lights and needle. Card hands sit at the `card_1_off + card_2_off/3_off` slots with the `icon_attack_*` icons;
  default empty slots use `icon_attack_default2`; cards fly in/move over 0.3 s from the script positions.
- The alert frame/fill/star/icon composition from `guitar_battle_hud_icons.qb.q` (DIFFICULTY/DOUBLE/LEFTY text
  and icon tint colours) replaces the old status lines. `attack_ready_text` with its Lefty alternate name,
  `attack_bolt` (BIG_LIGHNING01 sheet), death icon pulse/death meter and whammy/arrow prompts are drawn as
  described in `docs/GAMEPLAY.md`.
- Left/Broken/Whammy/Double/Lightning states change the drawing as described in `docs/GAMEPLAY.md` (mirrored
  lanes, missing strings, bar prompt, double-lane gems, per-gem `LaunchGemEvent` flicker tags, highway
  hammer/±8 shake offsets). The original HUD score and streak counter are not drawn in battle mode.
- Lefty input is visual only; the chart lane bits are unchanged. The bridge uses the same single-player `held`
  mask filtered by the broken-string mask, plus `Play.judged_pattern` for Double Notes.

## Not the same yet

- The backdrop is plain until the stage is in.
- The highway neck now follows the selected profile (`docs/BANDGAME.md`): Axel, Casey, Izzy, Judy, Johnny,
  Lars, Midori, Xavier map to `highway_<name>_fm_01` in `art.bin`, and the secret guitarists to their own
  assets (Slash, Fowlvis, Robot, Lou/Satan -> `highway_devil_fm_01`, Morello -> `highway_tomm_fm_01`).
  The script material name includes outfit/style, but every variant model script of a profile loads the
  same image, so there is no separate finish neck texture. Boss battles still use the three boss faces'
  neck textures on the opponent's highway.
- Boss attack presentation uses packed art with the approximations listed in `docs/GAMEPLAY.md` (text_a4
  fallback fonts, alert alpha morphs not interpolated, BIG_LIGHNING01 stand-in for the bolt material, simplified
  death pulse/text). The steal hand/card animation is implemented even though PowerUpSteal is not in the boss
  cards.

## Song intro

From `guitar_intro.qb`, `guitar_transitions.qb` and `guitar_character.qb`, in song time (ms). The song clock starts at
the transition's length before 0:

| Transition | When | Length | Cameras | Stream (`STREAMS/OTHER`) |
|---|---|---|---|---|
| intro | from a menu | 8000 | `cameras_intro` | `INTRO/<venue>` |
| encore | career and co-op encore | 5000 | `cameras_encore` | `ENCORE/<venue>` |
| boss | Tom Morello, Slash | 8000 | `cameras_boss` | `INTRO/TOM`, `INTRO/SLASH` |
| fast | retry, and the devil | 3000 | `cameras_fastintro` | none |

All but the fast one play the band's `intro` stance once (`play_intro_anims`), then idle.

| When | What |
|---|---|
| -6500 (or at once) | title, "by" / "as made famous by" and artist at (255, 75), fading over 700 |
| -2000 | the highway rises from below the screen (`move_highway_2d`) |
| -1500 | highway rise sound |
| -800 to -300 | ripple sound, then the five buttons rise 100 ms apart |
| -400 to -200 | HUD slides in, then the kick |

Guesses and gaps: which of the intro clips plays is picked by the song number; the devil's intro stream (`LOU`) and the
pre-encore and pre-boss scenes after the previous song are not ported.
