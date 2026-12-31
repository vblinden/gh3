# The 3D store: z_soundcheck, the rotating guitar and the character

OPTIONS -> THE STORE now draws its 3D scene behind the 2D store UI: the
z_soundcheck music shop, the rotating guitar in GUITARS and FINISHES, and the
character in CHARACTERS, OUTFITS and STYLES. The data is packed into the
existing `band.bin` slice (no host change). `port/src/store_draw.blood`
(namespace `gh3.storedraw`) reads it and draws through `gh3.raster` /
`gh3.banddraw` / `gh3.stage_draw`; `port/src/game.blood`'s
`draw_script_sub` calls it before `gh3.menuscript.draw_depth` (or
`gh3.menuscript.draw` outside the store) when the open sub-screen is
`SUB_STORE`.

## What the original store does

Read from `expanded/q/pak/qb/cripts/guitar/menu/menu_store.qb.q`,
`guitar_character.qb.q`, `guitar_highway.qb.q` and
`expanded/q/zones/z_soundcheck/z_soundcheck/ones/z_soundcheck/*.qb.q`:

- **Background.** `create_store_menu` calls `unload_band`, `destroy_bg_viewport`,
  `setup_bg_viewport` (a full-frame `bg_viewport` window behind the UI) and
  `setup_store_hub` sets the zone pak to `z_soundcheck` with `block_scripts = 1`.
  `PlayIGCCam {name = store_view_cam viewport = bg_viewport ControlScript =
  store_camera_script play_hold = 1}` starts the camera. The z_soundcheck zone
  has 177 static `.geom` leaves (22,344 vertices, 14,219 triangles, 67
  textures), a Guitar Center style shop room, and two waypoints:
  `Z_SoundCheck_TRG_Waypoint_Character_Start` at (26.1568, -0.705037, 7.02189)
  yaw 1.39495 and `Z_SoundCheck_TRG_Waypoint_Guitar_Start` at (28.5113, 0.935269,
  1.90578). The zone scripts are blocked, so only the static geometry is
  present. The white mannequin by the character waypoint is the static node
  `Z_SoundCheck_G_RMM_Kill_me`: `create_store_characters_menu`,
  `create_store_outfits_menu` and `create_store_styles_menu` call
  `kill {name = Z_SoundCheck_G_RMM_Kill_me}` and their destroy scripts create
  it again, so it is hidden only in those three menus.
- **Cameras.** `$store_camera_props` in `menu_store.qb.q` (pos, x/y/z quat, fov):

  | prop | pos | quat (x, y, z; w = +sqrt(1 - x^2 - y^2 - z^2)) | fov |
  |---|---|---|---:|
  | `main_store_menu` | (27.3906, 0.374346, 10.1011) | (-0.002189, 0.997191, 0.032329) | 72 |
  | `guitar_selection` | (28.8652, 1.26863, 3.73618) | (-0.00025, 0.998045, 0.062374) | 90 |
  | `song_selection` | (27.1474, 0.596627, 8.34775) | (-0.000703, 0.874146, 0.001266) | 72 |
  | `outfits_selection` | (29.3345, 0.157199, 7.96001) | (-0.00127, -0.864339, -0.002179) | 72 |

  `store_camera_script` sets `current_store_camera_prop = main_store_menu` and
  loops: when `target_store_camera_prop` differs it sets
  `store_camera_changing = 1`, waits 0.5 s, calls `ccam_domorph { <target>
  time = 1 motion = smooth }`, then sets `current = target` and changing = 0.
  Category scripts set the target before creating their window: GUITARS and
  FINISHES `guitar_selection`, SONGS and VIDEOS `song_selection`, CHARACTERS,
  OUTFITS and STYLES `outfits_selection`; the hub sets `main_store_menu`.
- **Guitar.** GUITARS (`create_store_guitars_menu`) and FINISHES
  (`create_store_guitar_finishes_menu`) show the instrument selected by
  `store_show_guitar` -> global `store_goal_index` (an index into the
  `musician_instrument` array; `find_guitar_index_by_id`). The script's monitor
  runs `store_do_guitar_load`: `GetWaypointPos {name =
  Z_SoundCheck_TRG_Waypoint_Guitar_Start}`, clears `models\\` from the mesh
  name, creates `store_display_guitar` with components skeleton
  `GH3_Guitarist_Axel`, `setdisplaymatrix` and model `<meshname>` (lightgroup
  `Guitar_Center`), scale 1.25 (0.8 and y +0.15 for
  `Instrument_Guitar_Demonik`, y -0.1 for `Instrument_Pend`), and spawns
  `RotateGuitar`. `RotateGuitar` starts `rotation = -75` and every game frame:
  `pos = guitar_pos + (0, -0.14, 0.2)`, `vrotate = (0, 0, 0.53) * (scale /
  1.25)`, `RotateVector vector = vrotate ry = (90 - rotation)`,
  `obj_setorientation z = -90 x = rotation`, `obj_setposition = pos +
  result_vector`, `rotation += 1`, wrap to `rotation - 360` when `> 360`.
  The first instrument shown is `Instrument_focus01` (`Bonus_Guitars[0]`).
- **Character.** CHARACTERS (`create_store_characters_menu`), OUTFITS
  (`create_store_outfits_menu`) and STYLES (`create_store_styles_menu`) set
  `player1_status.character_id` to the profile-name checksum (`Store_Update_
  Player_Status` receives `character_id`, `outfit`, `style` from
  `store_show_character`), `stance_frontend`, `current_anim = idle`,
  `cycle_anim = true`, and spawn `generic_select_monitor` with
  `node_name = Z_SoundCheck_TRG_Waypoint_Character_Start`. `create_guitarist`
  disables both arm IK chains in `stance_frontend` (`arms_disabled = 2`) and
  the profile's animation data gives the frontend idle clips (for Axel
  `GH3_Guit_Axel_A_Fst_Break4` / `_Break5`, etc.). The style id is
  `Guitarist_<profile>_Outfit<1|2>_Style<1..4>` (`Bonus_Styles` sells styles
  2..4; `store_prune_styles_array` removes every sixth entry and locked
  outfits/styles). `create_band_member` puts the character in light group
  `Guitar_Center_Band` while `soundcheck_in_store = 1`; OUTFITS and STYLES call
  `EnableLightGroup Guitar_Center_Band`, while CHARACTERS spawns
  `monitor_store_shadow_character`, which disables that group while
  `store_shadow_character = 1` (locked character) and enables it when bought.
- **2D price tag.** `store_show_price_tag` gives the `store_price_tag` sprite
  and `store_price_tag_text` a `z3d` depth (tag z3d and text z3d - 0.1):
  default 1, GUITARS/FINISHES/SONGS pass 2, `store_hide_already_owned` uses 2
  for instrument/song tags and 5 for character tags, `store_show_already_owned`
  (SOLD) uses 1 / 0.9.
- **Songs/videos.** SONGS and VIDEOS create no character or guitar; they only
  show the shop with the `song_selection` camera. The hub has neither object
  either: its left side is the static shop (including the white mannequin in
  z_soundcheck). VIDEOS still uses the static shop, only the price tag is 2D.

## What is packed

`python3 tools/build_band.py` calls `tools/build_guitars.py` after writing
the original Axel blob. `band.bin` grows from 1,230,036 bytes (the first blob
is unchanged and `band_meta.blood` is unchanged) to 115,879,264 bytes (about
110 MiB; ~5 s to build): the 519,328-byte GH3G gameplay rig section
(`docs/BAND.md`) comes next, then the 114,129,888-byte GH3D store section last.
Header word at 48 is the whole-file length (so `gh3.band.valid(band)` still
holds for the game), word at 52 is the absolute offset of the GH3D store
section and word at 56 its byte length; store header words 40/44 hold the
GH3G offset/length (0 in old files).

Every extra character/guitar object is a standalone GH3B blob with offsets
relative to its own start, so `band[at..at+len]` is a valid `gh3.band` buffer.
The GH3G rigs are also standalone GH3B blobs (skeleton, clips, IK, no meshes
or textures).

| Part | Count | Contents |
|---|---:|---|
| Characters | 76 | Every guitarist variant of `musician_body` in table order: 8 base profiles (Axel, Casey, Izzy, Judy, Johnny, Lars, Midori, Xavier) x 2 outfits x 4 styles = 64; Fowlvis x 4; Robot x 4; Slash x 1; Morello x 1; Satan x 2 (outfits 1 and 2, style 1). Each record's mesh comes from its `musician_body.mesh` (`axel_1`, `axel_1_color2`..`color4`, `axel_2`..`axel_2_color4`, `fowlvis_color2`.. ; `robot_1`..`robot_4`; `satan`/`satanpuppet`), `.skin` and `.tex` from `models/guitarists`. Each blob has its profile's skeleton (72 bones: base profiles, Fowlvis uses Lars's skeleton, Robot uses Axel's, Satan its own) with the outfit's skin meshes and textures (316,802 vertices and 372,642 triangles over the 76 skin files) and every unique clip of the profile's `stance_frontend.idle` arrays from `guitar_animation_data_*.qb.q` (slow/med/fast across good/normal/bad; 39 unique clips over the 13 profiles; 236 clip entries over the 76 blobs because each variant blob repeats its profile's clips): 2 each for Axel/Casey/Izzy/Johnny/Judy/Midori/Slash/Morello/Robot/Satan, 5 for Xavier, 7 for Lars, 7 for Fowlvis (Elroy's data). No IK chains. Scale from the profile (Judy 0.9, others 1). |
| Guitars/basses | 112 | Every `musician_instrument` entry with a mesh (`Instrument_ES335_Red` .. `Instrument_Eyeball`; drums and microphones have no mesh): skin meshes, textures, the 80-bone `gh3_guitar.ske` skeleton, no clips. One mesh of `guitar_skin_firebird_sburst` has an empty material (texture key 0) and gets a 1x1 white texture. 0.8 scale/+0.15 y for Demonik and -0.1 y for Pend are stored per record. |
| Lights | 16 | All directional `class = levellight` nodes of `z_soundcheck_gfx.qb.q` in the three store groups: 6 `Guitar_Center`, 4 `Guitar_Center_Band`, 6 `Guitar_Center_Guitar` (the last has two negative-intensity lights and is not used by the store script; kept for completeness). Each record stores group id, unit direction **toward** the light, linear RGB, intensity. The node's quaternion rotates local -y along the rays (checked against the GC_Spot positions pointing at the guitar/character), so toward-light is its local +y. |
| Background | 1 | z_soundcheck as a one-venue stage-format blob (`GH3S`, one venue, 0 songs/cameras/groups): all 177 leaves, 22,344 vertices, 14,219 triangles, 67 indexed textures, 2 waypoints. `gh3.stage.valid` accepts it; `stage_draw` draws it with venue index 0. The `Z_SoundCheck_G_RMM_Kill_me` leaves (the white mannequin) stay in the blob and are skipped at draw time in the character/outfit/style menus. |

`GH3D` header (48 bytes at store offset):

| Offset | Field |
|---:|---|
| 0 | `u32` `"GH3D"` (`0x44334847`) |
| 4 | `u32` version 1 |
| 8 / 12 | `u32` character count (76) / guitar count (112) |
| 16 / 20 | absolute offset of character table / guitar table |
| 24 / 28 | absolute offset / length of the stage blob |
| 32 / 36 | `u32` light count (16) / absolute offset of light table (0/0 in old files: no lights) |
| 40 / 44 | absolute offset / length of the GH3G gameplay rig section (`docs/BAND.md`); 0 in old files |

Character record, 40 bytes:

| Offset | Field |
|---:|---|
| 0 | body id QbKey (`Guitarist_Axel_Outfit1_Style1`, ...) |
| 4 | profile name QbKey (`axel`, the value `player1_status.character_id` holds) |
| 8 / 12 | outfit / style (1-based) |
| 16 / 20 | absolute offset / length of its GH3B blob |
| 24 | frontend clip index (0; the blob's clip count is in its GH3B header) |
| 28 | zero |
| 32 | `f32` profile scale |
| 36 | zero |

Guitar record, 32 bytes:

| Offset | Field |
|---:|---|
| 0 | `musician_instrument` array index |
| 4 | `desc_id` QbKey (`Instrument_focus01`) |
| 8 / 12 | absolute offset / length of its GH3B blob |
| 16 | `f32` object scale (1.25, or 0.8 for Demonik) |
| 20 | `f32` y offset (0, +0.15 Demonik, -0.1 Pend) |
| 24 / 28 | zero |

Light record, 32 bytes:

| Offset | Field |
|---:|---|
| 0 | `u32` group: 0 `Guitar_Center`, 1 `Guitar_Center_Band`, 2 `Guitar_Center_Guitar` |
| 4..15 | `f32[3]` unit direction toward the light (world space) |
| 16..27 | `f32[3]` linear RGB colour |
| 28 | `f32` intensity (signed) |

`port/src/store_meta.blood` is generated with the counts, sizes, light count
and waypoint QbKeys (`WAYPOINT_Z_SOUNDCHECK_TRG_WAYPOINT_CHARACTER_START`,
`..._GUITAR_START`).

## Drawing and integration

`gh3.storedraw.draw_scene(fb, z, scratch, band, mut sub_vm, qb_blob,
store_screen)` draws the whole 960x540 frame before the 2D UI:

1. Reads the GH3D header and the stage slice. Missing or malformed data clears
   the frame and depth to black and returns `scene = false` (the 2D UI still
   draws, as before).
2. Target camera: reads the script global `target_store_camera_prop` from
   `sub_vm` (`guitar_selection`, `song_selection`, `outfits_selection`, else
   `main_store_menu`), falling back to the screen's camera when unset. The
   transition state is kept in `Vm` fields (`store_cam_from`,
   `store_cam_to`, `store_cam_ms`): when the target changes, the old target
   becomes `from`, the new one `to`, and the pose interpolates with the
   script's 0.5 s hold + 1 s smooth curve (`p*p*(3 - 2*p)`) on `vm.game_ms`.
   FOV is scaled by 0.75 and projected as in `stage_draw` (4:3 framing kept
   for 16:9). The camera transform was checked against the camera table and
   the waypoint/character matrices; no error was found. The 0.75 FOV scale
   is still the stage-camera convention, not checked in the executable.
3. `stage_draw.begin` clears colour/depth, `draw_pass_skip` opaque draws
   z_soundcheck with the store pose, skipping `Z_SoundCheck_G_RMM_Kill_me`
   in CHARACTERS/OUTFITS/STYLES (the scripts' `kill`). DYNAMIC leaves are
   skipped as in `stage_draw`. No fog, lighting, UV/VC wobble, shadows or mip
   selection for the static room (same limits as the venue renderer).
4. GUITARS / FINISHES: reads global `store_goal_index` (else
   `player1_status.instrument_id`), finds the packed guitar, remembers the
   selected index in `vm.store_guitar`/`vm.store_guitar_ms` (resetting the
   angle on change), computes `rotation = -75 + floor(elapsed_ms * 60 / 1000)`
   with the script's one-time 360 wrap, and draws the static skin with
   `banddraw.draw_lit_with` and the model matrix derived from `RotateGuitar`:
   `T(waypoint + (0,-0.14,0.2) + Ry(90 - rotation) * (0,0,0.53*s/1.25)) *
   Rz(90) * Rx(-rotation) * S(s)`. The script's `obj_setorientation` angles
   are treated as clockwise (negated for standard right-handed matrices) and
   `RotateVector ry` as a standard +y rotation; those sign conventions remain
   a guess validated only by geometry tests/captures. Vertex colours/normals
   are used; the 6 `Guitar_Center` lights (group bit 0) shade normal vertices
   with Lambert diffuse if that group is enabled.
5. CHARACTERS / OUTFITS / STYLES: reads `player1_status.character_id`
   (profile QbKey), `outfit` and `style` through `gh3.qb.global_field`; finds
   the exact packed variant (fallback: same outfit, then any variant of the
   profile), checks `vm.store_char`/`vm.store_char_ms` to reset on a variant
   change, and plays the blob's idle clips in packed order, cycling at the
   sum of their durations. `char_clip_at` returns the clip and local time; the
   first 0.2 s of a new clip (except at t=0) cross-fades from the previous
   clip's last frame with `banddraw.pose_blend` (linear weights), otherwise
   `pose` plays the clip with `arms = 0` (the scripts disable arm IK in
   `stance_frontend`). Draws at the Character_Start waypoint with yaw
   `angles.y`, profile scale and the 4 `Guitar_Center_Band` lights (group bit
   1) when enabled.
6. Lighting model (`banddraw.draw_lit_with`): for vertices packed with a
   normal, the normal is skinned by the bone rotation part of `moves`, turned
   by the model matrix's rotation, normalized, and lit by
   `ambient + sum(intensity * rgb * max(0, N.L))` (ambient 0.30, a guess),
   written as a PS2 vertex colour (128 = 1.0, clipped to 255). Vertices packed
   with a colour stay unlit. Material colours are not decoded from `.skin`;
   there is no specular, fog, fade or alpha test. `object_state()` sets
   `TCC | AFFINE_COLOUR | BILINEAR`, so character/guitar textures are filtered
   bilinearly by the generic raster path; the static room stays nearest.
   `EnableLightGroup`/`DisableLightGroup` now track a 3-bit mask in
   `vm.store_lights` (default 7; `options_store_cmds.blood`); the scripts'
   `monitor_store_shadow_character` disables bit 1 for a locked character in
   CHARACTERS, while OUTFITS/STYLES call `EnableLightGroup` so bit 1 is on.
   There are no cast shadows; "shadow" here is the script's light-group
   toggle only.
7. `draw_pass` blended draws the venue's blended leaves over the object, then
   `game.blood` calls `gh3.menuscript.draw_depth` with the 3D depth buffer over
   the whole frame (2D window frames, rows, price tags, helper pills). The
   price tag's script `z3d` is parsed into `Element.has_z3d`/`z3d`; for
   elements with `z3d` the 2D sprite/text rasterizer tests each pixel against
   the 3D `1/w` depth buffer, using `depth = 1/z3d` (so larger z3d is
   farther). This hides the active tag behind the character/guitar/mannequin
   where they overlap (character tag z3d 5 is behind the character at about
   3.2 m; SOLD tag z3d 1 is in front) and keeps the text 0.1 nearer than its
   tag. The `1/z3d` mapping is inferred from the executable's
   `CScreenElement::SetProperties` z3d path (it calls
   `CViewport::TransformToScreenCoord`), `CSpriteElement`/`CTextElement::update`
   (`SetZValue`) and the script values against the camera distances; it was
   not compared with PS2 output. Outside the store `draw` passes an empty
   depth slice, so z3d is inert there.

The original scripts still take their early exits: `options_sub.blood` sets
`isMenuMusicOn = 1`, `store_view_cam_created = 1` and
`store_view_cam_created1 = 1`, so `unload_band`, `setup_bg_viewport`,
`PlayIGCCam` and `CreateCompositeObject` are not run (the zone/viewport
helpers are not in `qb.bin`). The 3D view is driven by the state those scripts
do leave in `sub_vm`: `target_store_camera_prop`, `store_goal_index` and
`player1_status` (`character_id`, `outfit`, `style`, `instrument_id`).
`PlayIGCCam`, `ccam_domorph`, `CreateCompositeObject`, `obj_setposition`/
`obj_setorientation`, `RotateGuitar` and the scene member calls remain
state-only/no-ops in `options_store_cmds.blood`; only the script state they
would have manipulated (plus light-group commands) is read above. No host
file changed: both hosts already pass `band.bin` on every tick.

New shared state: `gh3.qb.Vm` gained store scene fields (`store_cam_from/to/ms`,
`store_guitar`, `store_guitar_ms`, `store_char`, `store_char_ms`,
`store_lights`), reset by `gh3.qb.init` on every store entry; `gh3.qb.global_field`
exposes a dereferenced field of a global struct. `screen.blood` stores the
`z3d` property on elements (`has_z3d`, `z3d`); `menu_script.blood` has
`draw_depth` and `draw.blood` has `draw_depth`/`Sprite.depth_test`;
`band_draw.blood` has `Light`, `draw_lit_with` and `pose_blend`. `Game` grows
with those `Vm` fields and the per-element z3d fields (`gh_size()` was not
re-measured after the last additions; it was 6,233,984 bytes before).

## Captures and checks

Run from the worktree root after building assets (`tools/build_art.py`,
`build_qb.py`, `build_band.py`; the store now opens through the band picker
from OPTIONS -> THE STORE):

```sh
# P: main menu OPTIONS -> options THE STORE -> picker NEW BAND -> name "A" -> store hub
P="10:DOWN,14:DOWN,18:DOWN,22:DOWN,26:DOWN,30:ENTER,34:DOWN,38:DOWN,42:DOWN,46:DOWN,50:DOWN,54:DOWN,58:ENTER,74:ENTER,86:RIGHT,96:ENTER"
# The confirming Enter also chooses the hub's first row GUITARS; Back returns to the hub.
tools/capture.sh -m -o ../tmp/cap_hub  -f 300 -i "$P,130:ESC"
tools/capture.sh --no-build -m -o ../tmp/cap_guitars -f 230,310,360 \
  -i "$P,250:DOWN,290:RIGHT"
tools/capture.sh --no-build -m -o ../tmp/cap_chars -f 270,380 \
  -i "$P,130:ESC,150:DOWN,154:DOWN,158:DOWN,162:ENTER,300:RIGHT"
tools/capture.sh --no-build -m -o ../tmp/cap_outfits -f 270,380 \
  -i "$P,130:ESC,150:DOWN,154:DOWN,158:DOWN,162:DOWN,166:ENTER,300:RIGHT"
tools/capture.sh --no-build -m -o ../tmp/cap_styles -f 280,340,420 \
  -i "$P,130:ESC,150:DOWN,154:DOWN,158:DOWN,162:DOWN,166:DOWN,170:ENTER,310:RIGHT,350:RIGHT,390:RIGHT"
```

Frames were converted to PNG (`sips -s format png`) and looked at:

- **Hub (300):** the Guitar Center shop room: wood ceiling, "Guitar
  Center" sign, wall of guitars, amps, glass counter and the white mannequin;
  the 2D window frame on the right with GUITARS/FINISHES/SONGS/CHARACTERS/
  OUTFITS/STYLES/VIDEOS, GUITARS highlighted, `$0` and SELECT/BACK/UP-DOWN
  pills. (The first confirming Enter opens GUITARS before the hub capture;
  the Back at 130 returns and the camera morph finishes by 300.)
- **GUITARS (230, 310, 360):** the camera zooms/pans to the guitar wall
  (`guitar_selection`), the price tag `$200` and `FOCUS / KRAMER / FATBOY`
  draw over it, and the Focus guitar in the middle turns; Down changes to the
  next item. FINISHES uses the same camera/holder with
  `Instrument_Explorer_Black`.
- **CHARACTERS (270, 380):** the camera goes to the Character_Start corner;
  Metalhead (Robot) stands there with the white mannequin removed (the
  `Kill_me` node), the 2D name/blurb panel on the right, and the `$10000`
  price tag behind the character with its digits visible. Down/Right changes
  to Elroy Budvis (Fowlvis); his textures and idle pose differ.
- **OUTFITS (270, 380):** Axel in the Shorts outfit (`$2000`), mannequin
  removed, lit by `Guitar_Center_Band`; next item another outfit. **STYLES**
  shows Axel Steel's Stonewashed then Red Leather (different jacket
  texture/mesh; the style names are from the scripts), then later Casey's
  Camo — the new packed style variants render, not a fallback. Price `$250`.
- **SONGS/VIDEOS:** the `song_selection` view of the shop without character
  or guitar (tested, not recaptured after this change; previous captures
  showed the aisle, bins, counter and `$1500` on the video card).
- No PS2 footage was compared side by side; the look, camera framing, object
  placement, lighting and z3d occlusion are from the scripts, data and
  disassembly only.

Tests: `port/src/store_draw_tests.blood` (7 tests), `band_draw_tests.blood`
(9), `draw.blood` (16) and the full suite with
`BLOOD_NO_VERDICT_CACHE=1 blood test` (276 tests, all pass): store section
header, z_soundcheck stage validity/waypoints and mannequin skip key; all 76
character blobs valid (72 bones, meshes, all idle clips decodable/non-difference),
every outfit/style variant and fallback, clip counts per profile; all 112
guitar records/blobs valid (80 bones), Demonik/Pend scale/y and desc
fallback; 16 light records, group counts and GC spot directions/intensity;
camera props against the script table, quaternion w, 3/4 fov, transition
wait and smooth curve, screen fallback targets; RotateGuitar rotation/wrap,
orbit cancellation, neck up, Demonik scale/y, character yaw and scale;
hub/guitar/character/finish scene draws through the real scripts, camera
transitions, `store_goal_index`, rotation reset/advance, character change and
idle motion, lighting group state from Enable/DisableLightGroup in the real
scripts, z3d tag values (2/1.9, 5/4.9) parsed from the store scripts,
`char_clip_at` cycling/wrap, `pose_blend` endpoints/midpoint, a lit-frame
luminance increase over ambient-only and `BILINEAR`/`AFFINE_COLOUR` in
`object_state()`, the unit depth-test sprite pixel test, and missing/malformed
band data clearing the frame. `blood check` passes.

## Speed

The previous native measurements (hub ~6 ms, guitars ~8.5 ms, characters
~7.5 ms average) were taken before the lighting, bilinear filtering and extra
character/clip data and with the smaller 43 MB `band.bin`; **not re-measured
after this change**. Bilinear filtering uses the generic raster fill (the
fast affine path is nearest-only), so object pixels cost more; the store
background still dominates the frame. Web wasm store frames were not timed.

## Gaps and guesses

- **Lighting is approximate**: the 16 directional light rigs are real data
  from z_soundcheck_gfx.qb.q, but the shader is a simple skinned-normal
  Lambert sum plus a guessed flat 0.30 ambient, no material colours/specular
  terms, no cast shadows, and the static room is still unlit. The light-group
  enable/disable mask follows the scripts, so locked characters are ambient
  only (the "shadow" state) and `EnableLightGroup` restores the band lights.
- **Animation**: every `stance_frontend.idle` clip of a profile is packed, but
  the original's random clip choice, tempo/skill `hero_play_tempo_anim_cfunc`,
  facial animation, hand/accessory animations and the exact blend shape are
  not run; the port cycles all clips in table order and linearly cross-fades
  0.2 s from the previous clip's last frame. Only `stance_frontend` idles are
  packed (no transitions/poses).
- **Bilinear only, no mipmaps**: character/guitar textures are bilinearly
  filtered; the stage background remains nearest level 0 and the rasterizer
  still has no mip selection. No alpha blending/test on characters or guitars
  and no backface culling.
- **z3d depth mapping is inferred**: it occludes price tags against the 3D
  depth buffer with `1/z3d`; the exact engine viewport transform and GS
  depth encoding were not compared with PS2 output, and the 2D tag does not
  write depth for later 2D elements (its text is simply 0.1 nearer).
- **Camera transition is driven in Blood**, not by `store_camera_script`: the
  script's `wait 0.5`/`ccam_domorph`/`store_camera_wait` do not block the
  script's UI creation (the skip flags stay set). FOV scaling 0.75 is taken
  from the stage camera convention; whether `PlayIGCCam`'s script fov is
  scaled the same way was not checked in the executable, and the camera is
  treated as a two-key point morph with no `screenoffset`/lookat.
- **`RotateGuitar` sign conventions** (clockwise `obj_setorientation`, +y
  `RotateVector`) were chosen so the orbit cancels the guitar's width and the
  neck points up; they are verified by geometry tests and the captures but not
  against the original executable's matrix code. `RotateGuitar` is still not
  executed as a script: `store_do_guitar_load` sees `GetWaypointPos` return
  the origin and its composite object calls are no-ops.
- **Zone scripts are blocked** (`block_scripts = 1`): only packed static
  `.geom` leaves are drawn (minus the killed mannequin in the character
  menus). Dynamic level objects, `.mdl` props, light flares and moving lights
  in z_soundcheck are not present; the static shop is not lit by the
  environment/spot lights.
- **No texture deduplication**: all 76 variant blobs carry their own texture
  copy (and repeat their profile's clips), so `band.bin` is 115 MB; web load
  time and memory were not measured.
- **Store background depends on `band.bin`**: an empty or old `band.bin`
  without the GH3D section leaves the store on black (2D UI still works).
  Rebuilding `band.bin` is required after pulling this change.
