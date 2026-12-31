# The selected guitarist and instrument in the venue
# The band, instruments, crowd and lights in the venue

`port/src/band_game.blood` (namespace `gh3.bandgame`) places and draws the selected `band.bin` character
(`docs/BAND.md`, `docs/BANDDRAW.md`) behind the highway in the venue from `stage.bin` (`docs/SCENE.md`,
`docs/STAGEDRAW.md`). `port/src/game.blood` calls it from `draw_song` after the venue's opaque pass and
before its blended pass. Only the song's play/pause/end screens draw it; the menu, waiting screen, `BLIND`
runs and old files without `band.bin` behave as before (an old band without the GH3G section falls back to
the main Axel blob). Hosts pass `band.bin` as a slice next to `stage.bin` (`port/CONTRACT.md`): native
reads `assets/band.bin` (absent file is an empty slice), web fetches `data/band.bin` (empty `Uint8Array`
if missing), and `build-web.sh` copies it when present. An empty or malformed slice makes the draw return
without touching the frame.
`port/src/band_game.blood` (namespace `gh3.bandgame`) places and draws the four band roles
(`docs/BAND.md`, `docs/BANDDRAW.md`), their instruments/microphones, crowd peds and stage peds behind the
highway in the venue from `stage.bin` (`docs/SCENE.md`, `docs/STAGEDRAW.md`). `port/src/game.blood`
calls `bandgame.scene_for` and, between the venue's lit opaque pass and lit blended pass, `bandgame.draw_scene`,
then `stage_draw.draw_beams` after the blended pass. The player, waiting screen, `BLIND` runs and captures
without `band.bin` keep the old dark backdrop; the P1 guitarist is still the main band.bin blob (Axel) with the
Explorer guitar, and the selected-character hook is deliberately left at the `draw_view(stage, band, view,
ms, held, hit_ms)` signature for the incoming character-selection work (a `scene_for`/`draw_scene` signature
adds the health/held/hit timing and a `Scene`).

## Selection from the original tags

The game calls `gh3.bandgame.selection(g.menu.vm, qb, player)` for player 1, and player 2 in co-op, and
`gh3.bandgame.neck_image(sel)` for the highway. It reads the main VM's global tags written by career,
co-op and store select (`career_script.blood`, `coop_career_script.blood`, `options_store.blood`):

- Profile: `player<p>_character_params.character_id` (name QbKey), else `player<p>_status.character_id`,
  else `axel`.
- Outfit/style: `character_<profile>_player_<p>_guitar_tags.current_outfit/current_style` and
  `player<p>_character_params.outfit/style` (the two are mirrors after a selection; a changed non-1 value
  wins), else `player<p>_status`, else 1.
- Instrument: the character guitar tags' `current_instrument` picks `current_selected_guitar` or
  `current_selected_bass` (as `do_character_hub_dirty` and `menu_guitar_select.qb.q` do); else
  `player<p>_character_params.instrument_id`; else `player<p>_status.instrument_id`; else
  `ITEM_ID[DEFAULT_GUITAR]` = `Instrument_Les_Paul_Black`. `none` is treated as unset. An explicit
  non-default selection wins over the default guitar. On a fresh save seeded by `store_init_tags`, the
  per-profile `current_selected_guitar` (Axel `Instrument_Explorer_White`) therefore wins once those tags
  exist; a VM with no tags (direct `gh_start` captures/tests) uses the default guitar.
- The guitar tags section QbKey is built with the same CRC as `FormatText checksumname
  'character_%c_player_%p_guitar_tags'` (`profile_name` covers all 13 guitarist profiles). P2 uses
  `player2_character_params` and `character_<profile>_player_2_guitar_tags`.

The 13 profiles and their scales/outfits/styles are those already packed in the GH3D store section: the 8
base profiles (Axel, Casey, Izzy, Judy, Johnny, Lars, Midori, Xavier), each 2 outfits x 4 styles, plus
Slash, Morello, Satan (2 outfits), Fowlvis and Robot. Unknown or missing variants fall back in
`storedraw.find_char` (same outfit, then any variant of the profile), and an unknown profile falls back to
the main Axel blob. Character select/outfit/style/guitar select and the store remain the source of truth;
no new tags or assets are invented.

## Packed gameplay data

`python3 tools/build_band.py` keeps the original main Axel blob first (unchanged layout), appends a GH3G
gameplay rig section (519,328 bytes; `docs/BAND.md`) and keeps the GH3D store section last
(`docs/STORE3D.md`). Each of the 13 profiles has a GH3B rig blob with its skeleton, 5 gameplay clips
(slow/medium/fast body idle from `Stance_A.idle.good`, med strum from `<strum_anims>_Strums`, bar-1 chord
from `guitarist_finger_anims_*`) and its 2 IK chains (`Hero_Ik_params`, or `Satan_IK_Params`). No meshes or
textures are duplicated in the rig blobs: body meshes/textures come from the 76 GH3D character variants and
the instrument mesh from the 112 GH3D guitar/bass blobs (all 117 `musician_instrument` entries with a mesh,
including basses and the default Les Paul). `band.bin` is 115,879,264 bytes after the rebuild (the store
section stays 114,129,888 bytes).

The highway neck images are already in `art.bin` (all 16 `highway/*.img.ps2` in the highway folder):
`HIGHWAY_{AXEL,CASEY,IZZY,JUDY,JOHNNY,LARS,MIDORI,XAVIER,SLASH,FOWLVIS,ROBOT}_FM_01`; Lou/Satan
uses `HIGHWAY_DEVIL_FM_01` and Morello `HIGHWAY_TOMM_FM_01` (their model scripts load those two).
`build_art.py` needed no change.

## Placement

- Single player: waypoint 0 of `stage.bin`, `guitarist_start` (`stage_meta.GUITARIST_START`), as
  `get_start_node_id` in `guitar_character.qb.q` picks when `$current_num_players = 1`.
- Co-op: P1 uses `guitarist_player1_start` (index 4) and P2 uses `guitarist_player2_start` (index 5).
  In the original the lead part's character is `Guitarist` and the rhythm part's is `bassist`; both use
  `create_guitarist`, and the start-node function puts P1 at player1 and P2 at player2 in both cases.
- Position and scale: the waypoint is already in venue units (metres). The profile scale from
  `Musician_Profiles` (`storedraw.char_rec`): Judy is 0.9, the others 1.0; `model_matrix_scaled` applies it
  about the waypoint. The neutral character is about 1.9 m tall and the authored cameras are metres away.
- Orientation: the neutral character faces +z (toes/face toward +z, guitar held toward +x).
  `Obj::CWaypointManager::sAddWaypoint` (0x2dd4b0) reads only `angles.y`, computes `sin`/`cos` and stores
  the waypoint direction `(sin(y), 0, cos(y))`; the model matrix translates to the waypoint and rotates
  about +y by `angle_y`. `angle_x`/`angle_z` are zero for band start waypoints. **Guess:** that the
  neutral `band.bin` +z is the waypoint's "dir" axis (same as before; front cameras see the face).
- The camera is the same `stage_draw.view_at` shot/pose used for the venue, with the same
  `stage_draw.projection` (horizontal FOV scaled as 4:3, 16:9 frame) and near plane 0.1.

## Pose

- Uses the profile's GH3G rig blob for `banddraw.pose`: `CLIP_IDLE_MEDIUM` looped over its own duration at
  song time (during the count-in negative time loops backwards); chord layer while any fret is held
  (`play.held != 0`); strum layer starting at the last `EV_HIT` (`Game.hit_ms`) for the clip's 0.8 s
  duration; arms IK strength 1.0. Choosing medium idle and one chord/strum clip per profile is still a
  guess/simplification; the original chooses slow/med/fast by stance/tempo and many hand clips per fret
  pattern.
- The selected store character variant's meshes/textures are posed with `banddraw.moves(body, world)`;
  the rig skeleton and variant skeleton are the same profile skeleton (bone order/rest transforms match).
- The selected guitar/bass is the matching GH3D store blob, drawn with the same clip matrix as the body
  and a `moves` vector filled with the character's `bone_guitar_body` move (bone 66 of every 72-bone
  guitarist skeleton). Every instrument mesh is weighted to one socket bone (66/74/79 in the store's
  80-bone `gh3_guitar` skeleton), so filling all 80 moves with the character's guitar-body move attaches
  it to the hands/guitar bone. Its 0.8/1.25 store-display scale and y offsets are display-only and not
  applied in gameplay. If the instrument has no packed blob, the body still draws without it.
- In co-op each player draws with their own pose/held/hit state (P1 `g.play`, P2 `g.play2`) and
  selection at their own waypoint.

## Neck texture

`bandgame.neck_image(sel)` maps the profile to its `art.bin` highway image: each outfit/style model
script loads `images/highway/Highway_<profile>_fm_01.img`, so the image depends on the profile and is the
same for every outfit/style (the script material name `Highway_Guitarist_<name>_Outfit<o>_Style<s>` has no
separate finish/instrument image). Morello's script uses `Highway_TomM_fm_01`, Satan/Lou uses
`Highway_Devil_fm_01`; unknown profiles fall back to Axel. In `game.draw_song`: single-player/P1 uses
`neck1`; co-op P1/P2 use their own `neck1`/`neck2`; boss battles still draw the opponent's highway through
`highway.draw_boss` with the three boss neck textures (Slash/Tom/Devil), never the player's selection.

## Drawing

- `gh3.stage_draw.view_at` chooses the selected venue
(`$current_level`, `Game.level`; docs/STAGEDRAW.md) or the song's tier venue
and camera once per frame; `game.draw_song` clears,
calls `stage_draw.draw_pass(..., false)` for opaque leaves, draws the selected
character(s) into the same framebuffer and **same depth buffer** (`Game.depth`),
then calls `stage_draw.draw_pass(..., true)` for blended leaves. Opaque venue
geometry hides them and they hide it; blended venue surfaces behind them fail
the depth test, and those in front blend over them.
- Raster state is `raster.state()` (`TCC`, no culling, white tint) with
`AFFINE_COLOUR` added as for stage leaves. No alpha test or blending is enabled.
Normal-bearing vertices are drawn full white and colour vertices in their colour:
no lighting or shadows (see gaps).
- `Game.hit_ms` (reset to a sentinel on `gh_init` and `begin`) records the last
hit's song time for the strum layer. It changes `Game` size; hosts use `gh_size`.

## Captures

Assets rebuilt with `tools/build_qb.py`, `build_art.py`, `build_stage.py`, `build_songs.py` and
`build_band.py` (all ignored). Real captures:

- **Default direct capture (`tools/capture.sh -s 59 -d 3 -o ../tmp/cap_chargear -t 5000,15000,30000`,
  slowride expert z_party):** at 5 s Axel is on stage with a black Les Paul (default guitar) visible
  behind/right of the highway; the neck texture is Axel's brown highway. At 15 s the back of Axel and his
  guitar neck show above the highway. 30 s is the wall camera (0 triangles as before). This proves the
  instrument mesh now draws and the default selection works with no tags.
- **Selected-character captures (temporary uncommitted preview harness linking the built core and
  injecting tags into `g.menu.vm` after `gh_init`, same draw path/asset build; cfg cases):**
  - `case1` Judy outfit 2 style 3 + `Instrument_SG_Worn_Red`, 5 s: Judy's orange hair and outfit render,
    her guitar body/neck shows to the right of the highway, and the highway neck texture is Judy's
    pink/purple pattern.
  - `case2` Lars outfit 2 style 4 + bass `Instrument_LP_VBRST`, 5 s: Lars's horned outfit and the bass
    headstock render, highway neck is Lars's black/white pattern.
  - `case3` Xavier outfit 1 style 4 + `Instrument_ES335_Red`, 5 s: Xavier's afro/outfit and the white
    guitar headstock render, highway neck is Xavier's brown/red pattern.
  - `case4` Midori outfit 2 style 1 + bass `Instrument_LP_VBRST`, 5 s: Midori's green hair/outfit and
    the bass headstock render, highway neck is Midori's green/white pattern.
  - **Co-op (`-c 3,3,0,1`) P1 Judy outfit2 style3 / P2 Casey outfit1 style2:** at 5 s and 15 s both
    highways show their own necks (left pink Judy pattern, right dark/green Casey pattern); the visible
    stage guitarist is the one framed by the camera (P2 Casey at 15 s) and P1 draws at the player-1
    waypoint. P2's selection also drives the P2 highway.
- Compare with reference frames `tmp/yt_ref/full/v_390.png`, `v_450.png` (read-only): they show a
  character with an instrument on stage and the player's per-character highway neck; the port now follows
  the same data mapping (character profile/outfit/style + instrument mesh + profile highway texture).
  No side-by-side pixel comparison was done.

## Speed

Apple M4 Pro, native, dummy SDL video/audio, three runs each:
`GH3_SONG=slowride GH3_BOT=1 GH3_PERF=1 GH3_QUIT_FRAME=600 ./gh3-native` (599 measured
frames, about the first 8 s of play), whole `gh_tick` including venue, highway, HUD,
selection lookup, character + guitar and band (moving `assets/band.bin` out for the
"no band" runs and restoring it):

| | tick avg | tick max |
|---|---:|---:|
| with band slice | 8.90–9.28 ms | 18.24–25.46 ms |
| no band slice | 7.98–8.25 ms | 11.20–22.19 ms |

The band (selected character plus instrument mesh) costs about 0.8–1.0 ms on
average; the worst frame is 18–25 ms with band and 11–22 ms without (single
scheduler outliers). Web `./build-web.sh` compiles the same core; browser
timing was not re-measured.

## New gameplay path (all roles, crowd, lighting)

- **Roles.** `scene_for(stage, band, song, key, ms, health, held, hit_ms)` poses the four band members to
  build `TargetFrame`s (chest/head/pelvis/guitar-neck/guitar-body world positions and root orientation) for
  camera lockto/lookat, selects the lightshow snapshot (`stage_draw.scene_at_targets`) and returns a
  `Scene`. `draw_scene(fb, z, stage, band, scene, ms, held, hit_ms)` then draws:
  - guitarist: main band.bin blob at `guitarist_start`, medium idle + chord/strum layers, lit by snapshot
    band/alt_band lights (group 1), plus the Explorer guitar (`ROLE_INSTRUMENT_EXPLORER_WHITE`) attached by
    the guitarist's `moves[bone_guitar_body]` (raw instrument vertices live in the musician bind space;
    verified against the idle IK hand targets);
  - bassist: `ROLE_BASSIST` at `bassist_start`, clip 0 (med idle) + its strum/chord clips 1/2, IK arms 1.0,
    lit group 1, plus `ROLE_INSTRUMENT_ELP01` attached the same way;
  - singer: `singer_role(scene.singer)` from `stage.bin`'s song extra (`male`/`female`/`Bret`; `none` skips
    vocalist) at `vocalist_start`, singing clip 0 (non-singing clip 1 during the count-in), plus the matching
    mic blob (`ROLE_MIC_ATM610` / `_FEM`), lit group 1; the mic mesh is skinned to the singer skeleton's
    bones 65/66 and animates with the same clip;
  - drummer + `ROLE_DRUM_SET001` at `drummer_start` with `gh3_drummer_med_idle_02`, lit group 1;
  - crowd: up to the nearest 8 visible `Crowd_Billboard` markers (frustum-culled with a 1 m sphere,
    sorted by view depth), roles chosen by venue from `guitar_crowd.qb.q`'s crowd model lists, regular/good
    clip by mood/performance, hash phase offset, lit by Crowd group 2; plus created-at-start peds from the
    venue extra (gogo/devilgirl group 3, others Crowd 2);
  - one draw call per role/mesh uses `gh3.banddraw.draw_lit_with` with the lightshow's weighted top-4
    directional lights and ambient scalar; `scene.crowd_off` (the camera's CrowdOff flag) skips all crowd
    and peds.
- **Instrument/role placement.** Same waypoint yaw rule as below (`angles.y` about +y, metres, scale 1).
  Waypoints `bassist_start`, `vocalist_start`, `drummer_start` from `stage_meta` (get_start_node_id in
  `guitar_character.qb.q`). Clips are selected from the packed lists by name in `tools/build_band.py`;
  tempo/random clip choice from `guitar_animation_data_*.qb.q` is not reproduced (medium idle, one
  chord/strum, one crowd regular/good clip).
- **Lighting/beams/stage shading** are described in `docs/STAGEDRAW.md`; lightshow snapshots, per-snapshot
  light/housing states, the venue mapping table, crowd markers/peds, normals and full song
  `lightshow_notes` live in the `GH3L` section of `stage.bin` (`docs/SCENE.md`).
- **Compatibility wrappers.** `draw_view` and `draw` keep their old signatures: they construct an unlit
  `Scene` (`light_found` false, singer male) and call `draw_scene`; tests that pass an empty band still get
  0. `placement`, `model_matrix`, `idle_seconds`, `layers` are unchanged.

## Captures and speed (this change)

`python3 tools/build_band.py`, `python3 tools/build_stage.py`, then `tools/capture.sh -s 37 -d 3 -o ../tmp/cap...
-t 5000,15000,30000` (z_dive) and `-s 59` (z_party). Looked at BMP→PNG frames with and without the highway:
- z_dive 5 s (long shot, camera 20): lit dive room, singer/bassist/guitarist/drummer on stage, mics and
  guitars visible, animated crowd across the floor, subtle blue/red light cones and flares. The crowd is
  denser than the reference video frame `v_387` (which has a different camera/hash and sparse foreground
  figures) and the stage lights/beams are flat polygons rather than photographic flares.
- z_dive 15 s (close-up, camera 4): the white Explorer guitar is in Axel's hands (badly large only because
  the camera's 54° close-up looks at his chest from 2 m), fireplace/drummer/amps behind; the highway covers
  the lower half. z_dive 30 s (stage rear, camera 31): Axel's back, foreground crowd facing the stage, neon
  signs, wide blue light volumes. z_dive 5 s crowd texture/normal mapping is now correct after the
  `img.decode_tex` unswizzle per DMA record.
- z_party 10 s (stage front): singer (male, mic) and guitarist with guitar on the deck, crowd at bottom
  left, backyard house/tree/lanterns; 45 s (closeup): drummer/drum kit and singer behind the highway, the
  Explorer correctly textured, yellow/green snapshot lighting and light cones; 25 s (closeup): singer torso
  and mic, orange snapshot/beams. z_party's early capture at 5 s shows blue override lighting (lightshow
  colour-override note).
- Female singer/venue checks: song 30 (koolthing, z_artdeco, female singer) uses `ROLE_SINGER_FEMALE` and
  the female mic (not manually inspected beyond the packed/logic tests); the other six venues use the same
  roles/crowd models/marker path and have peds packed where the scripts created them at start (artdeco
  stagediver; prison security + caged; wikker/budokan stagediver; hell devil girls). Animated venue props
  (artdeco knights/dragon, hell hammer/puppet, prison gas) are not packed, so those peds/props stay absent.
- Not done: face clips, hand finger animations beyond one chord, guitar/bass P1 selection, drum hit
  procedural arms, exact camera RNG, light volume textures/bloom, shadows, particles/pyro, crowd hand
  accessories, mip/bilinear filtering.

## Speed (native fixed-step harness, docs/PERF.md method)

| Song/venue | before this change (documented) | now (3 runs, fixed-step native) |
|---|---:|---:|
| 59 slowride / z_party, 600 frames | 7.8 ms avg, 8.5 p95, 9.7-19.8 max | 12.0-12.2 ms avg, 14.2-14.4 p95, max 16.6-22.8 |
| 37 mississippiqueen / z_dive, 600 frames | n/a (new song) | 10.0-10.2 ms avg, 11.0-11.2 p95, max 17.2-25.1 |
| 30 koolthing / z_artdeco, 600 frames | 7.4 ms avg, 10.7 p95, 11.2-12.5 max | 11.5-11.8 ms avg, 14.1-14.5 p95, max 14.2-30.3 |
| wasm (Node), 59 / 37 / 30 | 10.3 / n.a. / 9.8 ms avg | 15.7 / 13.8 / 16.6 ms avg, p95 18.9 / 14.5 / 21.8 |

The cost of the new content is mainly the 8 crowd peds (poses + skinned triangles) and per-vertex stage
shading + beams; `docs/PERF.md` has the exact numbers and breakdowns.

## Checked and unverified

- `blood check`, `BLOOD_NO_VERDICT_CACHE=1 blood test` (275 tests including the new selection, neck map,
  profile/rig and guitar-blob tests), both builds, `tools/check_songs.sh 59 59 3`.
- Guesses/simplifications remaining: idle clip choice/tempo, single bar-1 chord and med strum per
  profile, no lighting/shadow/facial or per-note finger clips, guitar attach assumes every instrument is
  one rigid socket on `bone_guitar_body` (the store display skeleton differs and is not used for pose),
  co-op waypoints use player1/player2 directly without the original part/encore edge cases, boss opponent
  model still not drawn in the venue (only its boss highway texture), camera look-at still uses the fixed
  waypoint bone heights of `docs/STAGEDRAW.md`, and no side-by-side PS2 comparison was made.
- `blood check`, `BLOOD_NO_VERDICT_CACHE=1 blood test` (includes placement/yaw/loop tests and the new
  `stage_band_tests.blood` real-asset tests), `./build-web.sh`, `./build-native-macos.sh`.
  `python3 tools/build_stage.py check` and `python3 tools/check_band.py` validate the packed data.
- Guesses/simplifications: idle clip choice/loop speed, chord clip single bar-1 choice,
  strum clip timing/held-last-key, no instrument mesh, no lighting/shadow/facial/finger
  clips, camera look-at still uses the fixed waypoint bone heights of `docs/STAGEDRAW.md`
  rather than the posed skeleton, and no side-by-side PS2 comparison was made.

## Rendering guesses

- The crowd cards round a venue (`*_G_Crowd_periph*`) get their textures enlarged 4x with bilinear filtering in `tools/build_stage.py`, standing in for the PS2 filter. From some cameras they still darken much of the view; whether the PS2 culls or hides them there is not known.
- Light flares are a disc fading to nothing; the original flare texture is not converted.
