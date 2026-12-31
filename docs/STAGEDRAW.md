# The venue behind the highway

`port/src/stage_draw.blood` (namespace `gh3.stage_draw`) draws a venue from `port/assets/stage.bin`
(docs/SCENE.md) behind the highway, using `gh3.raster` and `gh3.stage`. `port/src/game.blood` calls it
from `draw_song` for a song in play; the menu, the waiting screen and `BLIND` runs do not draw it.
When the host passes an empty stage slice or no usable camera exists, the old dark gradient backdrop is
drawn instead. Since the band/lighting/particles change, `game.blood` uses `bandgame.scene_for`,
`stage_draw.draw_pass_scene` (per-vertex snapshot lighting), `bandgame.draw_scene` and
`stage_draw.draw_beams`; the older `view_at`/`draw_pass`/`bandgame.draw_view` entry points remain for tests,
the store and callers without lighting. `port/src/band_game.blood` (`docs/BANDGAME.md`) draws the band character between the
venue's opaque and blended passes with the same camera and depth buffer; `game.blood` uses `view_at`,
`begin` and `draw_pass(..., blended)` directly so the band fits between the passes. The older
`render`/`draw` entry points still do both passes themselves.

Hosts pass `stage.bin` into every `gh_tick` next to `charts.bin` and `art.bin` (port/CONTRACT.md), so
nothing is copied into `Game`: native slurps `assets/stage.bin` (an absent file is an empty slice),
the web host fetches `data/stage.bin` (an empty `Uint8Array` if it is missing), and `build-web.sh` copies
the file when it exists.

## Which venue

The original scripts keep the venue in `$current_level` (a `load_z_*` key)
and `$g_last_venue_selected`. The port reads those globals through
`gh3.venue` (`port/src/venue.blood`):

- Career and co-op venue select (`create_select_venue_menu`,
  `venue_focus`, `select_venue_choose_venue`, `venue_go_back`) set
  `sub_vm`'s `current_level`/`g_last_venue_selected`; the career/co-op bridges
  copy the chosen key into `MenuState.level` and into the main VM's globals so
  it survives leaving the mode. `CareerState.level` and `CoopState.level`
  still hold the per-mode values.
- Quickplay reads `$current_level`, else `$g_last_venue_selected`, from the
  active script VM (`menu_setlist`'s `setlist_choose_song` sets
  `current_level = $g_last_venue_selected`; a quickplay start script may
  override it with its chosen venue). A fresh flow VM is seeded with the
  remembered last selected venue so `$g_last_venue_selected` is not `none`.
  The old plain quickplay list uses the same remembered value.
- A fresh `Vm` starts with the shell defaults `current_level = load_z_artdeco`
  and `g_last_venue_selected = none`; that pair is treated as "nothing
  selected", while an explicit artdeco choice (which also sets
  `g_last_venue_selected`) is accepted.
- `start_song_request` copies the active selection into `Game.level`. The
  renderer calls `view_at(stage, song, level, song_key, ms)`; a level naming
  one of the eight packed venues selects that venue's geometry, cameras,
  groups and waypoints. `venue_of(song)` remains the fallback when `level` is
  0, is not a packed venue (`load_z_credits`, `load_z_soundcheck`, ...) or
  the loaded `stage.bin` has no such venue: it finds the song in the career
  tiers of `gh3.songs` and returns that tier's venue (`TIER_ZONES` order is
  the `stage.bin` venue order: `z_party`, `z_dive`, `z_video`, `z_artdeco`,
  `z_prison`, `z_wikker`, `z_budokan`, `z_hell`); bonus songs, tutorials and
  any song not in a tier use `z_party`.
- `gh_set_venue(g, venue)` is a test/capture entry that sets `Game.level` for
  the next song; `tools/capture.sh -v z_dive` uses it.

`stage.bin` stores camera lists per venue and camera notes/downbeats per song
(`<song>_cameras_notes` and `lightshow_notes` note 58), not a per-venue copy
of the notes. Every venue has usable world cameras of the four base types
(closeup, mid, longshot, stage) and every playable song has camera notes
(`tools/build_stage.py check` enforces both), so every venue × playable-song
pair is covered, including Slow Ride at `z_dive`/`z_party`, all eight career
venue-select venues, and co-op tier 1 at `z_dive`. Camera groups with no
usable world camera fall back to the base `cameras` list in `choose`.

## Which camera

The original logic was read from `guitar_cameras.q` (`expanded/q/pak/qb/cripts/guitar/`):

- `cameracuts_iterator` waits for each `<song>_cameras_notes` entry at its time and runs its
  `CameraCuts_NoteMapping` action. `CameraCuts_NoteMapping` (all 117 entries were read) chooses a camera
  list prefix (`cameras`, `cameras_solo`, `cameras_singer`, `cameras_orbit`, …) and, for notes 84–87
  (`closeup`, `mid`, `LongShot`, `stage`), a camera type; notes 81 and 90 also pick the normal-guitar
  type (`selectguitartype`). The mapping in `mapping(note)` is that table.
- `CameraCuts_StartCallback` picks a random camera from the current list: with a forced type it keeps
  only that type; otherwise it excludes the previous camera's type, with a second try without the
  exclusion when that leaves no camera.
- `CameraCuts_CalcTime` picks `RandomRange(3, 8)` seconds, then `CameraCuts_GetNextDownbeat` moves the end
  to the first `lightshow_notes` note 58 **strictly after** that time (the beats in `stage.bin`).
- A camera note cuts the shot immediately when its time is reached, and the next shot starts there with
  the new list/type.

`shot(d, v, song_key, ms)` reproduces that timeline for one time. It does not run the original RNG: a
small hash of the song key and shot index replaces it, so a capture is reproducible. This is a guess;
the original picks different cameras. Also not reproduced:

- Notes 115/116 (`cameras_boss_closeup`, `cameras_player_closeup`) have only `_2p` arrays in the disc
  data and no group in `stage.bin`; they are ignored, so the current shot runs on.
- Camera names are not in `stage.bin`, so `name = dolly_stagefront` (note 82) and
  `name = dolly_stagerear` (note 110) fall back to any camera of the dolly list. Notes 77/78/83/79/80
  do not occur in the packed song note arrays; 79/80 are mapped anyway.
- `view_at`/`shot` still skip cameras whose keys lock to a band member (about 114 keys).
  The gameplay path uses `shot_any`/`scene_at_targets` instead: every camera is a
  candidate, and `pose_targets` applies `lockto`/`locktobone` against the posed band
  skeletons (waypoint root frame, or the requested bone frame) and `lookat` against the
  posed chest/head/pelvis/guitar-neck/guitar-body bones (falling back to the old
  waypoint + height guess when a target is missing). Lookat keys aim the camera with
  `aim_quat`; other keys compose the key quaternion with the target frame. This is a
  reading of the camera data, not of the engine's `ccam` code, so it is a guess.

`pose(d, v, camera, k)` / `pose_targets` interpolate the camera's keys linearly in position, FOV and normalized quaternion
(the shorter arc). `screenoffset`, DoF, hand-cam drift and camera control scripts (`TwoCam`, `Orbit`, spline/zoom
motion) are still not applied. The original `ccam_domorph` motion curve and linear/smooth flag were not read; linear
is a guess. A key with `KEY_LOOKAT` is aimed at its target: the target's band waypoint (guitarist,
bassist, vocalist or drummer start, in the order `stage_meta` defines) plus a guessed bone height:
chest/other 1.28 m, head 1.62 m, guitar body 0.45 m. Those heights are near the neutral skeletons in
`expanded/skeletons` (chest 1.22–1.47, head 1.47–1.70, guitar body 0.42), reduced to one value because the
band is not posed or animated yet. Without this aim, the close-up and stage cameras look at the wrong
thing (their stored quats are not the final view). `screenoffset`, look-at lateral offsets, `looktobone`
(the code only uses look-at bones), DoF, gpu load, crowd-off, shadow flags and the control script
(`TwoCam`, `HandCam`, `Orbit`, …: only the two-key deadline morph is played) are not applied.

`view_matrix` maps the camera's rotated +z to forward, +y up and -x to screen right (right-handed
quaternion, positive w from the data; this matches the camera positions looking at the stage).
The stored FOV is the horizontal angle already scaled by `RefreshFromStructure` (docs/SCENE.md). The
renderer treats it as framing a 4:3 picture and keeps the vertical angle for the 16:9 960x540 frame, so
the picture is wider without stretching vertically. That aspect rule is a guess (not compared to PS2
footage).

## What is drawn

For the chosen venue and pose, `draw`:

1. Clears colour to `0xff000000` opacity and depth to 0 (1/w; larger is nearer) and builds the
   view/projection matrix with near 0.1.
2. Visits opaque leaves (`flags & 15 == 0`) first and blended leaves (modes 1–6) second. Within a pass
   the file order is kept; blended leaves are **not** depth sorted.
3. Skips `DYNAMIC` leaves (the 14 or so nodes whose scripts create them later; e.g. `Z_Party_buildingLights*`, `Z_Party_WindowGlow*` and the
   encore cop cars and helicopter; their spawn scripts are not run) and leaves whose bounding sphere is outside the
   view (with the 16:9 frustum planes).
4. Builds `raster.State` from the leaf flags and reference (`leaf_state`), adds `AFFINE_COLOUR` because
   the PS2 GS interpolates vertex colour linearly on screen (a hardware guess from `docs/RASTER.md`),
   and adds `NO_ZWRITE` to blended leaves (a guess: the original blend state's depth mask is not in
   `stage.bin`). `CLAMP_U/V`, `ALPHA_TEST` + `aref`, `NO_ZTEST`, `TCC` and the blend mode go straight
   through. No face culling is done because triangle winding is not checked (docs/SCENE.md).
5. Samples the mip level 0 of each leaf texture: 8-bit palette index + 1024-byte palette, or direct
   RGBA8888 for the one `z_hell` PSMCT16 texture. Sampling is nearest; bilinear filtering and the mip
   chain are not used (the rasterizer has no mip selection).
6. Draws billboard leaves as camera-facing quads through `raster.billboard` (the simplified billboard
   guess in docs/SCENE.md) and other leaves through `raster.triangle` with their local triangle indices.

No fog, vertex/UV wobble, shadows, particles or dynamic leaves are drawn. (The player's selected
guitarist and instrument are drawn separately by `gh3.bandgame`, with the second co-op guitarist at the
player-2 waypoint; the other band members are not.)

## Lighting, crowd, beams and stage shading (version 2 extra)

`stage_draw.scene_at` / `scene_at_targets` choose the lightshow state from the song's
packed `lightshow_notes` (`LightShow_NoteMapping` in `fx/lightshow.qb.q`: notes 76–70
set mood intro/verse/chorus/solo/blackout/flare/strobe, 58/57 cycle the snapshot in the
mood's list, 61–69 colour override, 63 off), the venue's `*_lightshow_mapping` table
(9 moods × poor/medium/good) and `get_skill_level` thresholds from `game.play.health`
(<0.66 poor, >1.33 good, else medium). The camera flag `CrowdOff` sets `scene.crowd_off`.
Not implemented: snapshot cross-fade time, strobe toggle timing, light time-scale
notes, colour override exclusions for housings (the light states carry the exclusion
bit; housings use the volume colour when not excluded), spot projectors, DoF, flare
material/bloom and the lightshow's pyro/particle scripts. Mood changes restart the
snapshot list at index 0 and each snapshot-change note increments modulo the list
length (a guess for `LightShow_CycleNextSnapshot`, which is not decoded).

`draw_pass_scene` draws the venue like `draw_pass` but multiplies every leaf's vertex colours, opaque,
blended and billboard alike, by the tint of its light group (below). The venue geometry is not lit per
vertex: none of its leaves has the node flag "lit".

### Venue light groups

Read from `Nx::CLightManager::sUpdateEngine` (0x154a88), `sGetOptimumSceneLights` (0x1553e0),
`sAddLevelLight` (0x155858) and `NxPs2::CGeomNode::RenderScene`/`RenderObject` (they take the group's
colour as the node's modulate colour, 128 = unchanged). A node's `lightgroup` names its group; lights
with the same name light it. Per group, with light colours at half their script values (0..127.5):

1. `base` = `LightShow_AmbientDefault` + the highest-priority ambient light (colour x intensity, at most
   128) x `LightShow_AmbientLightFactor`, at most 128.
2. Of the four highest-priority directional and spot lights (priority = intensity x luminance x the light's
   `lightshow_customweights` factor, 1 if unlisted), average
   the directional ones' colour x intensity, weighted by priority, at most 128. Spots (type `spot` and
   `lightshow_spotlights`) take a place but add nothing; point lights are not used at all.
3. With `L` the length of that RGB vector: `lamp = L + (avg - L) x LightShow_SectorColorSaturate`.
4. tint = `base + lamp`, at most 255.

The three settings come from `LightShow_TweakParams` and are packed per venue. Guesses: a node without
`lightgroup` is in group `none` (the engine's default name is set at run time and was not read); a light
not in `lightshow_customweights` has factor 1; and `z_party`'s sky, the one drawn node whose group no light
joins, is left as packed (the engine's code writes black for such a group). Not compared with PS2
footage.

`lightshow_groupremap` gives the `band` lights to `alt_band` and `Ped_Dancer` as well.

### Characters

From the same function's per-group block, for band, crowd and peds:

- the same four lights, in priority order, each with colour x intensity x `LightShow_CharacterLightWeights[rank]`
  (at most 255; 128 = 1.0), spots included;
- ambient = the group's `base` x `LightShow_CharacterAmbientWeight`;
- the guitarist is in `alt_band` and the other musicians in `band` (`create_band_member`), crowd figures in
  `Crowd`, stage peds in their profile's `lightgroup` (`profile_ped.qb.q`).

A vertex is ambient plus each light times `max(0, N.L)`, in stage space. That last step is the VU1
microcode's job and was not read: it is the usual form, a guess.

`draw_beams` draws additive, depth-tested, no-depth-write untextured geometry for the
active snapshot's housing states with `volumedensity > 0.02`: a camera-facing flare
quad at the housing and, for cone impostors with range/end radius, a 6-sided cone from
start radius to end radius along the packed beam direction (colours overridden unless
excluded). Alpha is deliberately low (2–11/128 for cones, up to 30 for flares) so the
software rasterizer's flat polygons read as translucent haze; cones whose packed range
is over 6 m (the artdeco spotlights throw 10–15 m) are skipped after drawing their
flare because flat additive polygons cover the frame. This is an approximation of the
original cone impostor/flare material, not its texture or falloff.

`bandgame.scene_for` builds posed target frames for the four band members, selects a
camera with `shot_any`, then returns a `Scene`. `bandgame.draw_scene` draws the guitarist
(main blob + Explorer guitar attached via the owner's `bone_guitar_body` move), bassist
+ bass, singer (male/female/Bret by song `singer`) + microphone, drummer + drum kit,
up to the nearest 64 crowd markers in view per frame (3D peds by venue crowd model, cycling
`Crowd_Billboard` anchors with hash phases; clip 1 when chorus/solo or good
performance) and the venue's created-at-start peds. Their lighting is described under Venue light groups. Crowd is skipped when `scene.crowd_off` is set. Still missing:
animated venue props (artdeco knights/dragon, hell hammer/puppet, prison gas), the
visible guitar/bass instrument is fixed to Axel's Explorer and the default bass (the
P1 character/instrument selection hook is left for the incoming selected-character
change), facial clips, hand finger clips beyond one chord/strum, crowd hand
accessories/lighters, particles/pyro and shadows.

## Checks

`cd port && blood check`, `BLOOD_NO_VERDICT_CACHE=1 blood test src/stage_draw.blood src/venue.blood` (7 stage_draw tests with synthetic stages: tier venue mapping,
camera-note mapping, drawing/empty slice/dynamic skip, look-at aim, texture
slicing, selected venue vs tier fallback; and the venue level-key mapping).
`python3 tools/build_stage.py check` covers the file itself. Career/co-op
tests check that venue selection reaches `MenuState.level` and the main VM
globals; `menu_game_tests.blood` checks VM-level selection mirroring.
`cd port && blood check`, `BLOOD_NO_VERDICT_CACHE=1 blood test src/stage_draw.blood` (5 tests with a
synthetic stage: tier venue mapping, camera-note mapping, drawing/empty slice/dynamic skip, look-at aim,
texture slicing). `src/stage_band_tests.blood` (3 tests with the generated assets) covers the GH3L/roles data
and draws a real venue frame with band, instruments, crowd and beams. `python3 tools/build_stage.py check`
and `python3 tools/check_band.py` cover the packed files.

Captures with `tools/capture.sh -s <song> -d 3 [-v <venue>] -t <ms,...>`
(slowride = 59; `-v z_dive` / `-v z_party`; without `-v` the tier venue is
used; other venues: 37 `z_dive`, 30 `z_artdeco`) and viewed as PNGs:

- Slow Ride at `z_dive` (matching the reference video's Mitch's Moose Lounge
  setting; `-v z_dive` at 1 s, 5 s, 15 s, 30 s): dark bar interior with the
  red devil wall, drums, moose sign, arcade cabinet and neon "PINBALL" wall
  at 15 s are recognisable; the reference video frame `v_390.png`/`v_400.png`
  shows the same bar room (band, lighting and camera cuts differ: the
  renderer has no lighting/band beyond Axel and uses its own camera hash).
- Slow Ride at `z_party` (`-v z_party`): the backyard house/garage/lantern
  backdrop as before; the frame is different from `z_dive` for the same song
  and time.

Existing venue captures (without `-v`):

- `z_party` (Backyard Bash): the house, garage, roofs, windows, stone walls, fence, deck, hedge,
  palm trees, string lights and lanterns are upright and recognisable; the night sky is the venue's
  dome (dark teal/blue), not the clear colour. Lanterns/billboards face the camera. The highway and
  HUD sit on top. Close-up cameras show the shed/tree/lantern backdrop instead of the missing band.
- `z_dive` (Mitch's Moose Lounge): dark wooden rafters, posters, pool table/drums and red exit sign
  read correctly.
- `z_artdeco` (Ye olde Royal Odeon): the big moon/space screen, red banners with the emblem, organ
  pipes, crown, crowd silhouettes and lights read correctly.

What still looks wrong or is unverified: nearest level-0 textures are blocky up close and will shimmer
at distance (30 s close-up of the sky screen shows large texels); blended leaves can layer wrongly
because they are unsorted, and the no-depth-write rule is a guess; no dynamic venue lights/cars/plumes;
no fog or glow; no backface culling; frame comparisons are against the decoded data and self-consistency,
not side-by-side PS2 footage. Close-up/stage shots frame the guitarist waypoint: with `band.bin` present
the selected character is drawn there (`docs/BANDGAME.md`), otherwise they show only backdrop.

## Speed

Apple M4 Pro (macOS 27.3.1, Blood 0.0.28), single thread. `docs/PERF.md` has the full before/after tables,
profiling samples, exact commands and the temporary harnesses (not committed).

After the raster fast paths in this change (`docs/RASTER.md`), the fixed-step native harness
(no window/audio, one `gh_tick` per 16.667 ms, `IN_BOT`, `stage.bin` + `band.bin`, 5 runs for 59 and 4 for 30):

| Song / venue | frames | tick avg | p95 | p99 | tick max |
|---|---:|---:|---:|---:|---:|
| 59 `slowride` / `z_party` before | 600 | 11.6 ms | 12.5 ms | 13.0 ms | 13-27 ms |
| 59 `slowride` / `z_party` after | 600 | 7.8 ms | 8.5 ms | 9.3 ms | 9.7-19.8 ms |
| 30 / `z_artdeco` before | 1800 | 11.5 ms | 18.1 ms | 18.9 ms | 19-28 ms |
| 30 / `z_artdeco` after | 1800 | 7.4 ms | 10.7 ms | 11.1 ms | 11.2-12.5 ms |

Without the band slice the same harness gives 7.1 ms (song 59) and 7.0 ms (song 30); with the stage slice
empty (highway + HUD only) 1.7 ms and 2.0 ms. The stage slice costs about 5.5-6 ms average now (was 8.5-9.4 ms).

Native app (`SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy GH3_SONG=slowride GH3_BOT=1 GH3_PERF=1
GH3_QUIT_FRAME=600 ./gh3-native`, 599 frames, three runs): tick avg **7.3-7.4 ms** (was 11.6-11.8 ms), tick
max 13.9-18.9 ms with occasional host outliers, frame avg 16.65 ms (60 Hz), frame max 16.8-19.1 ms (one
outlier; typical worst frame 16.9 ms).

Web wasm (`./build-web.sh`, Node 26.15.1, temporary `tmp/bench.mjs`, fixed 16.667 ms steps, same slices):

| Song | frames | before avg / p95 / p99 / max | after avg / p95 / p99 / max |
|---|---:|---|---|
| 59 `slowride` with band | 600 | 20.2 / 21.6 / 22.0 / 27-28 ms | 10.3-10.7 / 11.1-11.7 / 11.5-14.5 / 20.7-29.7 ms |
| 30 `z_artdeco` with band | 1800 | 18.8 / 30.0 / 31.3 / 31.9 ms | 9.8-9.9 / 14.1-14.3 / 14.6-14.7 / 21.7-24.2 ms |

Without the band slice the wasm tick is 9.5 ms / 9.2 ms; with the stage empty 2.3 ms / 2.7 ms. Average and p95
are now under one 16.7 ms frame in Node on both songs, though occasional 20-24 ms spikes still show in max;
the browser compositing and audio worklet are not included in these tick times and a real browser was not
timed. The remaining stage cost is dominated by per-pixel texture gather and alpha blending in `fast_fill`
(about 72% of native samples); HUD drawing and the highway take about 22% together and are outside this part.
Bilinear filtering and mip selection are still off, so they would add cost. Row-band parallel drawing was not
needed now and is not implemented.
