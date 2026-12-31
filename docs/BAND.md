# Characters: .skin, .ske, .ska

Readers: `tools/chars.py`. Packer: `tools/build_band.py`. Blood reader: `port/src/band.blood`. All little endian.

`python3 tools/chars.py check` reads every file of these types on the disc:

| Type | Files | Contents |
|---|---:|---|
| `.skin` | 262 | 537,578 vertices, 563,248 triangles |
| `.ske` | 25 | 1,201 bones |
| `.ska` | 3,463 paths | 7,895,663 rotation keys, 1,887,785 translation keys, no custom keys |

The 3,463 `.ska` paths hold 3,376 different contents; `INVENTORY.md` counts 3,356. The difference is not looked into.

Each claim below is marked **code** (read from the executable), **data** (holds in every file) or **guess**.

## .skin

| Offset | |
|---|---|
| 0x00 | `u32` 1, `u32` meshes, `u32` materials, `u32` end of the last packet (**data**) |
| 0x10 | 28 bytes, not decoded |
| 0x2C | materials, 0x40 each: name QbKey at 0, texture QbKey at 0x28; the rest not decoded |
| after them | 4 zero bytes, then meshes, 0x50 each: material QbKey at 8, packet offset at 12; the rest not decoded |
| after them | one DMA packet per mesh, back to back, then 16 zero bytes (**data**) |

A packet is an 8-byte DMA tag (`u16` quadword count) and VIF codes. A `DIRECT` block of GS registers is not decoded.
Each group of vertices ends with `MSCNT` and has these `UNPACK`s:

| UNPACK | |
|---|---|
| V3-16 | position / 4096 |
| V3-8 (0x7A) | normal / 127 |
| V4-8 in the normal's place | colour, on meshes that are not lit |
| V4-16 per vertex | `u, v` (/ 4096), then two output addresses |
| V4-16, one or two rows | GIF tag and copy records `(source, destination)` |
| V4-8, V3-8, V2-8 | vertex lists `(3 × vertices, matrix slots...)`, then matrix loads `(slot, 1 + 3 × bone)` |

- A slot of 0 is padding (**data**: nothing is ever loaded there). Slot contents carry over to later groups and meshes.
- **The vertices run through the lists backwards**: the first vertex belongs to the last list (**data**, see below).
- Each output address has a 5-bit weight in bits 10-14 and, in bit 15, "no triangle ends here". With one matrix both
  weights are 0. With two they are the weights of the two slots, of 32. With three, the third is what is left of 32
  (**data**: these rules hold for all 537,578 vertices; `read_skin` raises an error otherwise).
- Triangles are a strip: vertex `i` closes `(i-2, i-1, i)` unless its flag is set. Winding is not checked.

How the order and weights were settled: before reversing the lists, weights did not add up and vertices sat up to
1.14 m from their bones (head vertices on a thumb). After it, on axel, slash and judy no vertex is more than 0.52 m
from a bone that holds half of it, and turning every joint by 25 degrees stretches edges least when the weights go to
the slots in the order given (two bones: rms 8 mm against 17 mm swapped).

Bytes over all 262 files (10,866,144): vertex data 9,771,074; DMA tags and VIF codes 510,552; lists 255,476; header
and table fields read 21,328; header and tables not decoded 143,912; GS registers not decoded 103,312; padding 60,490.

## .ske

Header of 0x30 bytes: `u32` 0x300001, bones, 0, 0, then the offsets of eight tables. The tables follow each other
with no gap, and zeros pad the file to 4 bytes (**data**).

| Header word | Table, per bone |
|---:|---|
| 10 (at 0x30) | translation `f32 x, y, z, 1` relative to the parent |
| 11 | rotation `f32 x, y, z, w` relative to the parent |
| 9 | 4×4 `f32`: the inverse of the neutral world transform (**data**: within 0.000005) |
| 4 | name QbKey |
| 5 | parent's name QbKey, 0 for the root; parents come first |
| 6 | name of the bone on the other side of the body, or 0 (purpose is a **guess**) |
| 7 | its index, or -1 |
| 8 | one byte of flags, not decoded |

Stored rotations turn the other way from the usual `q v q*`: conjugate them first. The matrices confirm it.

## .ska

Read by `Gfx::CBonedAnimFrameData::Process` (0x1246f0), `plat_read_compressed_stream` (0x124090) and
`GetCompressedInterpolatedFrames` (0x124888) (**code**). Only the compressed stream occurs on the disc.

| Offset | |
|---|---|
| 0x00 | `u32` 0x28, `u32` flags, `f32` seconds |
| 0x0C | `u8` 0, `u8` bones, `u16` rotation keys, `u16` translation keys, `u16` custom keys (always 0) |
| 0x14 | five `u32` -1: pointers filled in at load |
| 0x28 | `u32` bytes of rotation data, `u32` bytes of translation data |
| 0x30 | `u16` rotation bytes per bone |
| then | `u16` translation bytes per bone, or a single 0xFFFF for none; pad to 4 |
| if flag 0x80000 | bone mask: `u32` bit count, then words, one bit per bone; bits past the bones are junk |
| then | all rotation keys bone after bone, then all translation keys; zeros to the end |

Key times are in 1/60 s (the decoder multiplies seconds by 60). Bytes of each bone's stream are used up exactly.

**Rotation key.** With flag 0x100: `u16` time, `u16` word. Otherwise one `u16` word that also holds the time.

- word bit 0x4000 clear: three `s16`; time is the low 15 bits.
- bit 0x4000 set, bits 0x3800 clear: one byte, an index into `standardkeyq.bin`; time is the low 11 bits.
- otherwise, for x (bit 0x2000), y (0x1000), z (0x800): bit clear, an `s16`; bit set, one byte. With flag 0x10000 the
  byte is an index and the value is the fourth column of the table; without it the byte is the value.
- Value: `x, y, z` / 32768 (`vitof4`, then × 2^-11); all zero means identity; `w = sqrt(max(0, 1 - x² - y² - z²))`.
  Conjugate, as in `.ske`.

**Translation key.** A head byte. Bit 0x40: the time is its low 6 bits; else a `u16` time follows. Bit 0x80: one byte,
an index into `standardkeyt.bin`; else three `s16`. Value: / 256.

The tables `anims/standardkey{q,t}.bin` are 256 rows of four `s16` (loaded by `InitAnimCompressTable` in `guitar.q`).

**What the values mean.**

- Flags 0x4000 and 0x20000: translations are added to the neutral translation (**code**, `vadd` at 0x1255f8).
- Bones outside the mask, and bones without keys, keep the neutral pose.
- Flag 0x200: a difference clip, laid over another one. The evidence is the `_d` names, the `applydifference` node of
  `guitar_anim_tree.q`, near-zero keys on a bone whose neutral rotation is not zero, and translations of 0 (**guess**
  from these). The order of the multiplication is in `docs/BANDDRAW.md` (**code**).
- Interpolation between keys: normalized lerp on the shorter arc (**guess**; the VU0 code is not decoded).
- Flag bits not named above are not decoded.

## band.bin

`python3 tools/build_band.py` writes `port/assets/band.bin` (not committed) and `port/src/band_meta.blood`. It holds
axel (`axel_1`): 72 bones, 5 meshes, 3,758 vertices, 4,734 triangles, one 512×512 texture, two IK chains and five
clips. Offsets count from the start of the file.

Header, 64 bytes: `"GH3B"`, `u32` 1, then counts of bones, meshes, textures, clips, IK chains; offsets of the bone,
mesh, texture, clip and IK tables; the file size; zeros.

| Record | Bytes | Fields |
|---|---:|---|
| Bone | 36 | `u32` name, `i32` parent, `f32[3]` translation, `f32[4]` rotation, **already conjugated** |
| Mesh | 20 | `u32` texture index, vertex offset, vertex count, triangle offset, triangle count |
| Vertex | 32 | `f32[3]` position, `f32[2]` uv, `i8[4]`, `u8[4]` bones, `u8[4]` weights of 32 |
| Triangle | 6 | `u16[3]`, indices in the mesh |
| Texture | 16 | `u32` name, `u16` width, height, `u32` offset of RGBA pixels (top row first), `u32` 0 |
| Clip | 32 | `u32` name, kind (0 body, 1 right hand, 2 left hand), `f32` seconds, flags, tracks, track offset, 0, 0 |
| Track | 16 | `u16` bone, 0, rotation keys, translation keys, `u32` offset of each |
| Key | 8 | `u16` frame (1/60 s), `i16[3]`: rotation / 32768 (**conjugated**) or translation / 256 |
| IK chain | 28 | `u16` bones: upper arm, forearm, palm, target; `f32[3]` hinge axis, cos max, cos min |

The vertex's `i8[4]` is a normal (/ 127) with 1 in the fourth byte, or a colour with 0.
Clip flags: 1 translations are added to the neutral ones, 2 difference clip.

Clips: `gh3_guit_axel_a_{slw,med,fst}_idle1`, `gh3_hnd_guit_strum_axel_norm_m01_d`,
`gh3_hnd_guit_chord_axl_bar1_d`. The IK numbers are `Hero_Ik_params` of `guitar_anim_tree.q` (from `qb.pak`).

## Gameplay rigs (GH3G)

`python3 tools/build_band.py` writes the main Axel blob (above), then a gameplay rig section, then the
GH3D store section (`docs/STORE3D.md`). The store header words at 40 and 44 hold the absolute offset and
length of the GH3G section (they were zero before). The store section stays last, so the existing store
reader's offsets and lengths do not move.

GH3G header, 32 bytes: `"GH3G"`, `u32` 1, profile count 13, record size 32, absolute offset of the profile
table, three zero words. Profile record, 32 bytes:

| Offset | Field |
|---:|---|
| 0 | profile name QbKey (`axel` .. `robot`) |
| 4 / 8 | QbKeys of `character_<profile>_player_1/2_guitar_tags` |
| 12 / 16 | absolute offset / length of a standalone GH3B rig blob |
| 20..31 | zero |

A rig blob is a valid `GH3B` with the profile skeleton (72 bones), **no meshes and no textures**, five clips
and two IK chains. Clips, in the order the main blob uses: slow, medium and fast `Stance_A.idle.good` body
clips, the first `med` strum of `<strum_anims>_Strums`, and the chord of `green_red_yellow` in the profile's
`guitarist_finger_anims_*`. The IK chains are the profile's `ik_params` block (`Hero_Ik_params`, or
`Satan_IK_Params` for Lou/Satan). All 13 profiles that have a store body variant are packed: Axel, Casey,
Izzy, Judy, Johnny, Lars, Midori, Xavier, Slash, Morello, Satan, Fowlvis and Robot. The 13 rig blobs are
519,328 bytes in total; `band.bin` grows to 115,879,264 bytes (the store section is unchanged at
114,129,888 bytes). Body meshes and textures still come from the 76 store character variants, and the
instrument mesh from the 112 store guitar/bass blobs, all in GH3D.

## For the renderer

Done in `port/src/band_draw.blood`; see `docs/BANDDRAW.md`.

- A vertex of a pose: for each bone, `world[b] × inverse(bind[b]) × position`, summed by weight (`band.blood`: `skin`).
- The body clips move 16 bones: trunk, legs, neck, head, collars and guitar. **The arms are not in them.** The original
  solves them with IK towards `bone_ik_hand_guitar_l/r`, and hand clips move the fingers and those two targets.
- `Hero_ConstraintBones` (twist and split bones) is not handled; the 72 bones have no bone of those names.

## GH3R roles section

`tools/build_band.py` appends a `"GH3R"` section after the GH3D store section and
writes its offset in header word 60 (word 48 stays the whole-file length). Header
16 bytes: `"GH3R"`, version 1, role count 23, record size 24. Each record is
`u32 role, name, blob offset, blob length, bones, clips`. Every blob is a standalone
GH3B blob (`build_guitars.pack_blob`) with its own skeleton, skins, textures, clips
and IK chains, read by `port/src/band_roles.blood` (`gh3.bandroles.role(band, id)`).
The role ids are in generated `band_meta.blood`:

| Role | Blob | Clips |
|---|---|---|
| bassist (0) | `band_bassist/bassist` + `gh3_bassist.ske`, Hero_Ik_params (2 chains) | 0 `gh3_bassist_a_med_idle01`, 1 strum `gh3_hnd_bass_strum_pick_01_d`, 2 chord `gh3_hnd_guit_chord_bas_bar1_d` |
| drummer (1) | `band_drummer/drummer` + `gh3_drummer.ske` | 0 `gh3_drummer_med_idle_02` |
| drum kit (2) | `band_drummer/drum_set001` (same 24-bone skeleton; bones 17–23 are the kit) | 0 same drummer clip |
| singer male/female/Bret (3/4/5) | `band_singer/singer_{male,female,brett}` + `gh3_singer_{male,female}.ske` | 0 singing med idle, 1 non-singing med idle |
| crowd peds (6–13) | `real_crowd/crowd_ped_01/03`, `crowd_pedf_1/2`, `crowd_biker_01/02`, `crowd_prison_01/02` + `gh3_ped.ske` (19 bones) | 0 regular med idle, 1 good/cheer med |
| stage peds (14–18) | `stagepeds/sped_gogo` (27 bones `gh3_ped_dancer`), `sped_prisonguard`, `sped_devilgirl`, `sped_stagediver_01/02` (19 bones `gh3_ped`) | 0/1 idles (gogo/devilgirl use table-dancer idles; guard uses police/hoop) |
| microphones (19/20) | `microphones/mic_at_atm610` / `_fem` (2 closed meshes, 67-bone singer skeleton, bones 65/66) | same two singer clips |
| instruments (21/22) | `guitars/guitar_skin_exp_white`, `basses/bass_skin_epipaul01` + `gh3_guitar.ske` (80 bones) | none |

The bassist/guitarist instrument meshes are bound to bone 66 in their own
80-bone skeleton, but in gameplay they are skinned with the owner musician's
move for `bone_guitar_body` (bone 66 in the 72-bone musician skeleton): their
raw vertices live in the musician bind space (measured against the idle IK hand
targets; see `docs/BANDGAME.md`). `tools/chars.py:read_skin_full` now returns the
material channel key (`material+0x1C`) and texture key (`+0x28`); `pack_blob`
picks the `.tex` group by `(name, channel)` and `img.decode_tex` unswizzles the
groups whose DMA upload record is a PSMCT32 view. Without this the guitar,
bass, microphone and crowd textures were striped/wrong (the old packer used only
the last group of a texture name).

`python3 tools/check_band.py` validates the main blob, store pointer and every
GH3R blob (ranges, quaternions, weights, triangles, textures, clip tracks, IK).
`band.bin` grows to 149,887,380 bytes (the store section repeats all guitar/
bass texture channels correctly now: 137,438,320 bytes; roles 11,219,012, up from
115,359,936 bytes because the `.tex` channel groups/swizzled levels are now correct).

## Checked and not checked

- Med, slow and fast idle, every 0.1 s: head 1.30-1.60 m, pelvis 0.71-0.86 m, ankles 0.09-0.14 m, lowest vertex
  -0.02 m, and triangle edges keep their length (99th percentile change under 25 mm).
- The Blood reader and `chars.py` agree on the head position and the sum of all skinned vertices of the three idles
  at 1.234 s.
- Pictures are rendered now (`docs/BANDGAME.md`); texture mapping, normals and winding were looked at on captures,
  but nothing was compared with PS2 footage and facial bones, hand poses and the look of the motion remain unchecked.
