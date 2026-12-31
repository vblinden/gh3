# 3D data and stage.bin

`tools/scene.py` reads the `CGeomNode` geometry tree used by `.geom` and `.mdl` files.
`tools/build_stage.py` packs every venue's `.geom` leaves, decoded `.tex` textures,
cameras, waypoints and the songs' camera notes/beats into `port/assets/stage.bin`
(layout below, also in `port/CONTRACT.md`). Version 2 adds the `GH3L` extra section
(`tools/stage_extra.py`): per-snapshot light states, light-housing beams/flares,
crowd markers and peds, venue light group settings, the venue lightshow mapping and each
song's full `lightshow_notes` and singer. The Blood reader is `port/src/stage.blood`;
generated indices are in `port/src/stage_meta.blood`.

Character formats (`.skin`, `.ske`, `.ska`) are described in `docs/BAND.md`. Not decoded
here: `.shd`, `.pfx`; `.mdl` files are read as geometry trees by `scene.py` but not packed
into `stage.bin`; camera control scripts, node spawn scripts, lighting and particles are
not run. Billboards are simplified (see the guesses at the end). `port/src/stage_draw.blood` draws
the venue from `stage.bin` behind the highway; see docs/STAGEDRAW.md for the renderer, camera choice
and its guesses.

## .geom and .mdl

A tree of `CGeomNode` records. The 16-byte file header repeats `u32 16, u32 16, u32 0,
u32 0`; at byte 16 is a `u32` root offset, counted from byte 16, as are all node,
child, sibling and extra-data offsets (`CGeomNode::sProcessInPlace 0x1ad598`,
`ProcessNodeInPlace 0x1a94c8`). The root node is at `16 + root offset`.

A node is 0x50 bytes (`CGeomNode`):

| Offset | |
|---|---|
| 0x00 | bounding sphere: 4 × f32 (x, y, z, radius) |
| 0x10 | 3 × f32, a box (still a guess) |
| 0x1C | flags: 0x1 active, 0x2 leaf, 0x4 object, 0x8 transformed, 0x10 coloured, 0x20 lighthousing, 0x40/0x80 unknown, 0x200 UV wibble, 0x400 VC wibble (guess), 0x2000 bloom, 0x8000 billboard, 0x100000 no size cull, 0x200000 lit; 0x80000 and 0x400000 also occur, meaning not yet read |
| 0x20 | leaf: DMA packet offset; else first child node offset, or -1 |
| 0x24 | not read (hierarchy bookkeeping) |
| 0x28 | next sibling offset, or -1 |
| 0x2C | group (1-based; see below) |
| 0x30 | name QbKey (`GetChecksum`) |
| 0x34 | offset (from byte 16) of a 40-byte UVWibble block when flag 0x200 is set: 8 f32 parameters and 2 f32 offsets (`SetUVWibbleParams`, `SetUVWibbleOffsets`) |
| 0x38 | offset of VC wibble keyframe data, or -1 (not decoded; e.g. five 48-byte blocks in `z_prison`) |
| 0x3C | colour (0x80808080 in every node seen) |
| 0x40 | 0xFF00FF00 in every node seen |
| 0x44 | small integer (0..15); not yet read |
| 0x48 | constant 0x4B189680 |
| 0x4C | -1 in every node seen |

Only leaf nodes, their bounding spheres and their DMA packets are used by the stage
packer. `.mdl` files use the same tree.

### Leaf packets

A DMA tag (`u16` quadword count) followed by VIF codes from byte 8. A+D UNPACKs carry
GS registers; the state persists across the batches of a leaf. Register 0x7F is an
empty marker written after the real A+D block and is ignored. The registers read are
TEX0 (0x06), CLAMP_1 (0x08), ALPHA_1 (0x42) and TEST_1 (0x47). Each batch has a GIFtag
and UNPACKs for ST, RGBA and positions (`NxPs2::dma::ExtractXYZs`, `TransformSTs`).

- Position: `(value + int(sphere centre × 4096)) / 4096` (`CGeomNode::GetVerts
  0x1ae5f0`). Values are signed 16- or 32-bit fixed point. `w & 0x8000` means no
  triangle ends at this vertex (the ADC bit); for each vertex `i >= 2` with that bit
  clear, triangle `(i-2, i-1, i)` is emitted. Winding is not yet compared with PS2.
- Texture coordinate: `value / 4096`. Some untextured/neon leaves have no ST
  attribute; the 16×16 white texture such leaves use has no UV stream, so UV (0,0) is
  stored. Leaves with no TEX0 register are untextured and use vertex colour only.
- Colour: 4 bytes RGBA; the V3-8 form has only RGB and stores 0x80 alpha (convention,
  not confirmed in code). PS2 0x80 as full brightness is also a convention (guess).
- Normals (`.mdl` only): three 16-bit values; scale not checked.

The files have one block before the root node array that is not referenced by any
node: 160..6112 bytes per venue, plus the UVWibble and VC wibble blocks above.
`python3 tools/scene.py check` reads 17 unique `.geom` and 10 unique `.mdl` files
(duplicates removed): 2,713 leaves, 270,572 vertices, 154,263 triangles, no vertex
outside its leaf's sphere, 46 billboard leaves skipped. 6,563,180 of 6,589,872 bytes
are covered by the tree and packets; the remaining 26,692 bytes are the UVWibble /
VC wibble / unreferenced blocks just described. Their internal meaning is not decoded
and they are not packed into `stage.bin`.

### `.tex` dictionaries

`NxPs2::load_pip_textures 0x1c2df8`: `u16` version 6, `u16` entry count, `u32` texture
record count, `u32` DMA area offset, `u32` data offset. Entries are 0x50 bytes (name
QbKey at 8, group count at 0x3C, first group at 0x40); texture records are 0x40 bytes
(pass/channel key, name, TEX0 at 0x10, pixel offset/size at 0x28/0x2C, CLUT
offset/size at 0x30/0x34). Offsets are from the data offset. A leaf's `group-1`
selects the dictionary entry, and TEX0 selects exactly one texture record in that
entry; several entries can hold different records with the same TEX0, so the entry
must be searched, not the whole dictionary.

**Pixel storage is swizzled.** Each mip level is stored in the GS `PSMCT32` view
order of the native texture (the "texture swizzling" transform: the bytes have the
same physical layout as a 32-bit texture whose width/height factors are PSMT8 2×2,
PSMT4 4×2 or 2×4 depending on shape, PSMCT16 2×1 — computed by matching the GS
block tables). `tools/build_stage.py` holds the PS2 GS block/column tables and
unswizzles each level. `tools/img.py`'s `.tex` decoder reads the DMA upload records
(`BITBLTBUF`/`TRXREG`) and applies the same unswizzle for levels uploaded as a
`PSMCT32` view; levels uploaded in their native format (the 512×512 character skins
are `PSMT8`) are linear. Earlier it read everything linearly, which showed stripes on
model/crowd/guitar textures. Mip levels are consecutive `level_bytes` chunks (whole
quadwords); levels smaller than one GS block (and PSMT4 partial blocks such as 16×16)
are stored linearly in the data. Palette indices are CSM1 (bits 3 and 4 swapped) for
PSMT8; PSMT4 uses a 16-entry palette. The one used PSMCT16 texture (`z_hell`) is
stored as a direct-colour level and is kept as RGBA8888 in `stage.bin` rather than
quantised. `img.decode_tex` now applies the same unswizzle when the DMA upload record
says the level is stored as a PSMCT32 view (model/crowd/guitar textures); textures
uploaded as their native format (e.g. 512×512 character skins) stay linear.

## Venues and node names

Each venue `.pak` has two `.geom` records paired by PAK parent key with two `.tex`
dictionaries: the main venue geometry and a small `_gfx` geometry (light flares,
mostly created only by mood scripts). Both are packed. Leaf names are looked up in
the venue and `_gfx` node arrays of the zone scripts. A leaf whose node lacks
`createdatstart` is packed with the `DYNAMIC` flag set (it is not spawned at song
start); leaves with no geometry (one empty billboard per venue) are skipped.

`z_artdeco` and the other venues have extra waypoint nodes beyond the six band
starts; all nodes with `class = waypoint` are packed, with the six starts first.

## stage.bin

Little endian. All offsets are absolute file offsets unless noted. Version 1.
`python3 tools/build_stage.py check` validates all offsets, counts, enum values,
triangle indices, camera quaternions, group coverage, and that every byte not part of
a block is zero padding. Current size and counts:

- 23,585,372 bytes, 8 venues, 90 songs
- 2,401 leaves, 235,500 vertices, 131,368 triangles, 619 textures, 639 cameras,
  232 groups, 84 waypoints
- Per venue leaves / vertices / triangles / textures / cameras:
  - `z_party`: 172 / 28,284 / 16,445 / 57 / 69
  - `z_dive`: 255 / 29,019 / 16,455 / 109 / 82
  - `z_video`: 354 / 40,727 / 20,023 / 94 / 76
  - `z_artdeco`: 300 / 28,221 / 14,989 / 53 / 86
  - `z_prison`: 267 / 21,299 / 11,861 / 57 / 69
  - `z_wikker`: 349 / 35,818 / 20,486 / 79 / 96
  - `z_budokan`: 410 / 29,564 / 17,688 / 90 / 90
  - `z_hell`: 294 / 22,568 / 13,421 / 80 / 71

### Header (28 bytes in version 2; 20 in version 1)

| Offset | |
|---|---|
| 0 | `u8[4]` `"GH3S"` |
| 4 | `u32` version (2 for the packed venues; the store's z_soundcheck blob is still version 1) |
| 8 | `u32` venue count (8) |
| 12 | `u32` song count (90) |
| 16 | `u32` song table offset |
| 20 | `u32` `GH3L` extra section offset (version 2 only) |
| 24 | `u32` `GH3L` extra section size (version 2 only) |

The venue table immediately follows the header: at offset 28 in version 2 (20 in version 1), 64 bytes per venue, 16 × `u32`.
Blocks are 16-byte aligned for leaves/vertices/triangles/texture table/palettes/
pixels/cameras, 4-byte aligned for groups/waypoints/songs; the padding bytes are zero.

### Venue record (64 bytes, at 20 + 64 × v)

| Offset | Field |
|---|---|
| 0 | QbKey of the venue name (`z_party`, ...) |
| 4 / 8 | leaves offset / leaf count |
| 12 / 16 | vertices offset / vertex count |
| 20 / 24 | triangles offset / triangle count |
| 28 / 32 | texture table offset / texture count |
| 36 / 40 | cameras offset / camera count |
| 44 / 48 | groups offset / group count |
| 52 / 56 | waypoints offset / waypoint count |
| 60 | zero |

### Leaf (48 bytes)

| Offset | |
|---|---|
| 0 | 4 × f32 bounding sphere (x, y, z, radius) |
| 16 | `u32` first vertex index in the venue vertex array |
| 20 | `u32` vertex count |
| 24 | `u32` first triangle index in the venue triangle array |
| 28 | `u32` triangle count |
| 32 | `u32` texture index, or 0xFFFFFFFF if untextured |
| 36 | `u32` flags |
| 40 | `u32` node name QbKey |
| 44 | `u32` `aref | fix << 8 | method << 16` |

Flags: low 4 bits = blend mode from ALPHA_1 `(A,B,C,D)` in `(A,B,C,D)` order:
0 source `(2,2,0,0)`, 1 alpha `(0,1,0,1)`, 2 add `(0,2,0,1)`, 3 subtract `(2,0,0,1)`,
4 dst + src × alpha `(1,2,0,1)`, 5 dst × FIX `(1,2,2,2)`, 6 lerp by FIX `(0,1,2,1)`.
Bit 4 CLAMP_U, bit 5 CLAMP_V (CLAMP_1 WMS/WMT non-zero), bit 6 ALPHA_TEST
(TEST_1 ATE; `aref` 0..255 and `method` 5 = GEQUAL, 6 = GREATER; all venue leaves
use 5), bit 7 NO_ZTEST (TEST_1 ZTST = 1 always), bit 8 BILLBOARD, bit 9 TCC (TEX0
bit 34), bit 10 DYNAMIC (node has no `createdatstart`), bits 20..24 the node's light group
(index in `stage_extra.ENVS`; `docs/STAGEDRAW.md`). Other TEST_1/ALPHA_1 fields
are not stored. `fix` is ALPHA_1 bits 32..39.

Triangles store **local** indices 0..vertex_count-1 within the leaf; add
`vertex_start` to index the venue vertex array.

### Vertex (24 bytes)

`f32 x, y, z, u, v` then `u8 r, g, b, a`. For normal leaves positions are world
coordinates; uv is ST/4096. For BILLBOARD leaves (`flags & 0x100`) positions are
local `(x, y, 0)` offsets in units of the billboard's half extents from the leaf
sphere centre; see the guesses below.

### Triangle (8 bytes)

`u16 a, b, c, 0`.

### Texture table entry (16 bytes)

| Offset | |
|---|---|
| 0 | `u32` pixels offset |
| 4 | `u32` palette offset, or 0xFFFFFFFF for a direct RGBA texture |
| 8 | `u16` width |
| 10 | `u16` height |
| 12 | `u32` level count; bit 31 (0x80000000) means RGBA8888 pixels |

Indexed textures: 1024-byte palette (256 × RGBA bytes) at `palette_at`, then the
mip levels back-to-back at `pixels_at`. Level `k` is `max(1, width >> k)` by
`max(1, height >> k)` bytes (8-bit palette indices), `1 <= levels <= 7`.
Direct textures (one: `z_hell` PSMCT16): no palette, levels are RGBA8888 bytes (4
per texel). Palette alpha is `min(255, raw × 255 / 128)` as in `img.py`; texture
alpha for 16-bit direct texels uses the `img.py` TEXA 0x80 guess.

### Camera (272 bytes)

| Offset | |
|---|---|
| 0 | `u32` kind: 0 none, 1 closeup, 2 mid, 3 longshot, 4 stage, 5 normal, 6 demonik |
| 4 | `u32` QbKey of the ControlScript name (lower-case), see `stage_meta` `CONTROL_*` |
| 8 | `u32` flags: 1 UseHandCam, 2 CrowdOff, 4 ShadowOn, 8 motion=linear |
| 12 | `u32` `key_count | (key_flags << 8)` |
| 16 | 8 × f32: orbitangle, steptime, stepnum, finalrottime, stepdir (x,y,z), gpu |
| 48 | 4 × key, 56 bytes each |

`key_flags` has 2 bits per key: bit 0 (0x1) has lookat, bit 1 (0x2) has screenoffset.
Unused key slots and unused key-flag bits are zero. A key is 10 × f32 + 4 × `u32`:

| Offset | |
|---|---|
| 0 | `f32` pos x, y, z |
| 12 | `f32` quat x, y, z, w |
| 28 | `f32` horizontal field of view in degrees |
| 32 | `f32` screenoffset x, y |
| 40 | `u32` lockto target, locktobone, lookat target, lookatbone |

Targets: 0 world, 1 guitarist, 2 bassist, 3 vocalist, 4 drummer. Bones: 0 none,
1 bone_chest, 2 bone_head, 3 bone_pelvis, 4 bone_guitar_neck, 5 bone_guitar_body.
The scripts give a 3-component `quat = (x,y,z)`; `w = sqrt(1 - x² - y² - z²)` with
positive w (`CCameraKeyframe`). `RefreshFromStructure 0x20baa0` scales script `fov`
by 0.75 unless locktobone is guitar neck or body (then 1.0), and adds 0.2 to pos.x
for keys named `Guitar_Neck_Normal`; `build_stage.py` stores the resulting horizontal
FOV and position. Lookat, screenoffset, bones and the control script are stored but
not applied by the test renderer. There are 29 single-player camera arrays per venue
(the `_2p` arrays are not packed), in `stage_meta.GROUPS` order; each group record is
`u32 first_camera, u32 count`, groups cover the cameras in order.

### Waypoint (32 bytes)

`u32` name QbKey, `f32` pos x,y,z, `f32` angles x,y,z, `u32` zero. The six band
start waypoints come first in the order of `stage_meta.GUITARIST_START` ..
`GUITARIST_PLAYER2_START` (0..5), followed by
all other waypoint nodes of that venue sorted by QbKey.

### Song (24 bytes)

| Offset | |
|---|---|
| 0 | `u32` song QbKey |
| 4 / 8 | notes offset / note count |
| 12 / 16 | beats offset / beat count |
| 20 | zero |

Each note is three `i32`: time ms, note number, length ms (from
`<song>_cameras_notes`). Each beat is an `i32` time ms of a `lightshow_notes` event
whose note number is 58 (the downbeat check in `CameraCuts_GetNextDownbeat`). All 90
songs in `expanded/q/songs` have a record; 16 (tutorials/synctests) have no camera
notes or beats and store empty arrays.


### Extra section `GH3L` (stage.bin version 2)

All offsets are absolute in `stage.bin`, every count is `u32`, every float `f32`.
`tools/stage_extra.py` builds it from the zone scripts; `stage.blood` reads it with
bounds checks (`has_extra`, `venue_extra`, `snapshot`, `snapshot_light`,
`snapshot_housing`, `mapping`, `mapping_snapshot`, `marker`, `ped`,
`song_extra`, `light_note`).

- **Header (32 bytes)** at `extra_at`: `"GH3L"`, version 3, venue count, venue table
  offset, song count, song table offset, 0, 0.
- **Venue extra record (96 bytes, 24 `u32`)** per venue: `0` lights offset, `1` lights
  count (reserved, 0 for packed venues), `2` snapshots offset, `3` snapshot count,
  `4` mapping table offset, `5` markers offset, `6` marker count, `7` peds offset,
  `8` ped count, `9..11` `f32` AmbientDefault, AmbientLightFactor, SectorColorSaturate, `12..15` CharacterLightWeights, `16` CharacterAmbientWeight,
  `17..23` zero.
- **Snapshot (24 bytes)**: snapshot name QbKey (lower case, e.g. `poor01`), light-state
  offset/count, housing-state offset/count, zero. Snapshots come from the venue's
  `<venue>_snp.qb.q` `*_snapshots` structure. Light states are resolved from the
  `levellight` definitions in the venue + `_gfx` node arrays and the snapshot entry's
  `r/g/b/intensity/farattenstart/farattenend`: listed lights take the snapshot values,
  `createdatstart` lights missing from the snapshot keep their node values, other lights
  are omitted. The group field's bits 0..7 say who the port's band lighting uses the light
  for: 0 stage/default (`none`), 1 band/alt_band,
  2 Crowd, 3 others; bits 8..15 are the engine's light group (`stage_extra.ENVS`), bit 30 marks spotlights and bit 31 marks lights in `LightShow_ColorOverrideExcludeLights`
  (`lightshow.qb.q`) so a colour override skips them. The light quaternion rotates local
  `-y` along the rays, so `toward the light` is local `+y` (same reading as
  `build_guitars.store_lights`).
- **Light state (60 bytes)**: name QbKey, kind (0 ambient, 1 directional, 2 point),
  group (bit fields above), position xyz, toward-light xyz (unit, from the
  `rotationquat`), r/g/b bytes, pad, intensity, attenstart, attenend, priority factor (`lightshow_customweights`), reserved.
- **Housing state (64 bytes)**: name QbKey, volume type (0 `ConeImpostor`, 1 `flareonly`,
  2 other; bit 31 marks colour-override-excluded housings), position xyz, beam direction
  xyz (snapshot quaternion applied to local `-z`, the direction of the lighthouse
  `.mdl` flare plane), start/end/inner radius, range, volume density, volume RGB + pad,
  projector RGB + pad, zero.
- **Mapping table**: 9 moods (`intro verse chorus solo fail win blackout flare strobe`)
  × 3 performances (`poor medium good`), each `(absolute offset, count)` of a `u32`
  array of snapshot indices. Names and lists come from `<venue>_lightshow_mapping` and
  `*_snapshots` globals in `<venue>_scripts.qb.q`; a few shipped mappings naming a
  snapshot missing from the venue's snp file (e.g. z_artdeco `Verse04`) drop that name
  and fall back to the first snapshot if the list becomes empty (a guess).
- **Crowd marker (24 bytes)**: pos xyz, yaw, model index 0..3, seed. One per node whose
  name contains `Crowd_Billboard` (case-insensitive; 74 in z_dive, 102 in z_party, 0 in
  z_prison aside from `Crowd_billboards`, etc.). The engine creates the crowd at runtime;
  the scripts only carry anchor nodes (`levelgeometry`, `createdatstart`). The packed yaw
  points at the average of the four band start waypoints (a guess; node `angles` are
  mostly 0 or 90 degrees and do not face the stage). The model index is a stable hash of
  the node name modulo 4 (a guess for the original random assignment); the four models
  per venue are from `z_<venue>_crowd_models` in `guitar_crowd.qb.q`: `Crowd_Ped_01`,
  `Crowd_PedF_1`, `Crowd_Ped_03`, `Crowd_PedF_2`, prison uses `Crowd_Prison_01/02`,
  hell uses `Crowd_Biker_01/02`.
- **Ped (24 bytes)**: pos xyz, yaw, role id (into band.bin's GH3R table; bits 8.. are the profile's light
  group), seed. Nodes
  with `createdatstart`, a packed StagePeds/Real_Crowd model and near the stage.
- **Song extra (16 bytes per song)**: offset/count of its lightshow notes, singer kind
  (0 male, 1 female, 2 bret, 3 none, from `permanent_songlist_props` in
  `songlist.qb.q`), zero. **Light note (16 bytes)**: `i32 time, note, length, param`
  from `<song>_lightshow_notes`; every note is packed now, not only the note-58 beats
  the camera cuts need.

Guesses in the extra data: yaw/model seed of crowd markers; resolving missing snapshot
lights to node defaults; the housing beam axis local `-z`.

## Checks and guesses

Commands (from the repository root/port): `python3 tools/build_stage.py` (about
9 s), `python3 tools/build_stage.py check` (validates the `GH3L` section too: every
offset/count/enum plus zero padding), `python3 tools/scene.py check`,
`python3 tools/check_band.py`, `blood check`, `BLOOD_NO_VERDICT_CACHE=1 blood test`. The Python packer re-decodes the
texture tables, verifies that every used TEX0 resolves inside its leaf's dictionary
entry, and its `validate_stage` runs after packing. It requires every venue's
base camera group to have usable world cameras of the closeup/mid/longshot/stage
types, and `song_cameras()` rejects a playable song with no camera notes (the
tutorials and synctests keep their empty arrays); all 8 venues and all playable
songs pass. The Blood tests build a synthetic stage.bin and exercise every
accessor, truncation handling and selected-venue rendering. Reachable pairs
were checked across all eight venues (career venue select, Quickplay Slow
Ride at `z_dive`/`z_party`, co-op tier 1 at `z_dive`): camera notes/beats are
per song and camera lists per venue, so every outer pair shares the same song
arrays and the venue's own camera groups.

Seen but not verified against PS2 footage: a throwaway Python software renderer read
`stage.bin` and drew `z_party` from authored cameras `LongShot_Center01`,
`Mid_Left01`, `Mid_Center01` and `CloseUp_Center01`; the stage, moon, lights, speakers
and the readable `BACKYARD BASH` banner are upright and match the geometry and
texture data. No PS2 capture was compared pixel by pixel.

Guesses / not decoded:

- Billboard leaves: the four XYZ records hold pivot, half extents and small offsets;
  the renderer camera-faces the quad. Half extents match the leaf sphere radius;
  the second offset (`q2`) and the up axis (`q3`) are ignored, and for the 13
  `Z_Party_G_Lamp_rope*` sprites the ST pairs do not form a rectangle, so their UVs
  are reduced to a bounding rectangle. Billboard orientation and UV mapping are
  therefore marked guesses.
- Vertex 0x80 = full brightness, V3-8 alpha 0x80, and the 16-bit texture alpha are
  conventions/guesses.
- The GS swizzle transform itself is standard PS2 layout; the linear fallback for
  mip levels smaller than a block and partial PSMT4 blocks was inferred from the
  data and checked visually, not from a function in the executable.
- Triangle winding and PS2 culling are not checked; faces were drawn double-sided.
- `.geom` nodes with `createdfromvariable` / `createdonprogress` are only tagged
  DYNAMIC; their spawn scripts are not evaluated. Only node geometry, not `.mdl`
  props, is in `stage.bin`.
- The unreferenced pre-root block and UV/VC wibble data in `.geom` are not decoded.
- Camera arrays are single-player only; contents' DoF, include-node lists, gpu load
  behaviour and control-script animation are not implemented, though `gpu` and the
  control script QbKey are stored.
- The test renderer uses a 4:3 640×480 view with square pixels and the stored
  horizontal FOV; PS2's actual screen aspect/framebuffer filtering was not compared.
