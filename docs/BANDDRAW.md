# Drawing a character

`port/src/band_draw.blood`, namespace `gh3.banddraw`: pose a `band.bin` character (`docs/BAND.md`) and draw it with
`gh3.raster`. The game calls it through `gh3.bandgame` (`docs/BANDGAME.md`) with the stage camera and depth buffer.

```blood
pose(d, clip, seconds, layers: [Layer], arms: f32) -> Vec<gh3.band.Xf>   // world transform of every bone
pose_blend(d, clip_a, secs_a, clip_b, secs_b, f, layers, arms) -> Vec<gh3.band.Xf> // blend two clips (f=1 -> b)
moves(d, world) -> Vec<gh3.band.Xf>                                     // neutral pose -> posed, per bone
draw(target, mut fb, mut z, state, d, moves, camera) -> u32             // triangles that reached the screen
draw_with(target, mut fb, mut z, state, d, moves, model_to_clip) -> u32 // same, with a ready matrix
draw_lit_with(target, mut fb, mut z, state, d, moves, m, lights: [Light], ambient) -> u32 // Lambert diffuse shading
```

The layered pose for a guitarist who is playing is the idle clip, `Layer`s for `CLIP_CHORD` and `CLIP_STRUM`, and
`arms` 1.0. `hero_disable_arms` sets the chains to strength 0 and `hero_enable_arms` to 1.

## Read from the code

- **Difference clips** (`Anm::CApplyDifferenceAnimNode::GetPose`, 0x17b8e0): the result is `base ⊗ difference` in the
  file's sense, which is `difference ⊗ base` on the conjugated quaternions of `band.bin`: the difference turns in the
  parent's frame. Translations are added. The node weight blends from the base with a normalized lerp. This takes it
  that poses in memory keep the file's sense, which is not checked.
- **Hand clips move the IK targets** (measured on `band.bin`): the strum clip moves `bone_ik_hand_guitar_r`, the chord
  clip `bone_ik_hand_guitar_l`, besides the fingers. So the clips come first and IK after.
- **Arm IK** (`NxTwoJointsIkSolver::solve`, 0x17fa70): law of cosines for the elbow's interior angle, with its cosine
  held between `cosmaxhingeangle` and `cosminhingeangle`; the difference from the present angle turns the forearm
  about `hingeaxis` in the forearm's frame; then the shortest rotation puts the upper arm on the target.
- **The hand** (`Anm::CIKAnimNode::GetPose`, 0x180730) takes the target bone's rotation. Read less closely than the
  solver.

## Guesses and gaps

- The solver was read from its VU0 instructions but not traced or compared with a running game. Its two damping values
  are replaced by one strength. Which way to turn about the hinge is chosen by trying both.
- Clip times: the preview and the callers pass seconds; which clip plays when, how hand clips follow the notes, looping
  and blending between clips (the scripts decide this) are not ported.
- Interpolation between keys is a normalized lerp (as in `band.blood`).
- `draw_with` has no lighting: vertices with a normal are drawn at full white, vertices with a colour in that colour.
  `draw_lit_with` (used by the store) skins the normal by the bone rotations in `moves`, rotates it by the model
  matrix, normalizes it and sums `ambient + intensity * rgb * max(0, N.L)` over the given `Light`s (clipped PS2
  vertex colour). The material colours in `.skin` are not decoded and there is no specular; the ambient term is a
  guess (`docs/STORE3D.md`). No alpha test or blending is on by default; which materials need it is not read.
- `pose_blend` blends local rotations (normalized lerp on the shorter arc) and translations of two full clips before
  layers/IK; endpoints match the source poses to within key quantization, and it is used for the store's 0.2 s clip
  cross-fades. The original's blend curve is not read.
- `draw` uses a preview camera with y up; the game uses `draw_with` and the venue's camera
  (`docs/BANDGAME.md`).
- Every call to `pose`, `moves` and `draw` allocates. A frame's skinning is not shared between stage threads.

## Gameplay selection

The stage draw (`docs/BANDGAME.md`) poses a profile's GH3G rig blob (skeleton, five clips and IK) and skins
the selected store character variant with the resulting `moves`; both skeletons are the same profile
skeleton. The instrument is a store guitar/bass blob drawn with the same model matrix and a `moves` vector
filled with the character's `bone_guitar_body` move: every instrument mesh in the store blobs is weighted to
a single socket bone (66, 74 or 79 in the store's 80-bone `gh3_guitar` skeleton), and all of them follow
bone 66 of the guitarist skeleton. No format or `band_draw` API change was needed.

## Checked

`cd port && BLOOD_NO_VERDICT_CACHE=1 blood test src/band_draw_tests.blood`: hierarchy, interpolation, difference order
and weight, IK reach, hand rotation, bone length and elbow limit, a shared vertex, projection and depth order. The data
is made in the tests or by `band_dummy.blood`.

`tools/band_preview.sh` draws an original test mannequin (`band_dummy.blood`) from four sides into
`tmp/bandpreview/frame*.bmp`. Looked at: up is up, the textures sit on the faces, nearer parts hide farther ones and
both hands hold the board.

The game now draws the character in the venue; `docs/BANDGAME.md` reports the captures. Before that, no picture
of the game's character had been drawn or looked at, so its texture mapping, winding, silhouette and pose were
unchecked. With `port/assets/band.bin` present the script prints measurements only (medium idle at 0, 0.5 and
1 s):

- With the chord and strum layers both hands are within 1 mm of their targets. In the plain idle the right hand is
  too, and the left arm is straight and up to 9 cm short (the game does not use that arm's IK while idle).
- Without IK the hands are 0.29 to 0.77 m from their targets.
- About 1 % of triangle edges change length by more than 25 mm (152 to 156 of 14,202 when playing).
- Height 1.74 to 1.80 m. The furthest vertex back is 0.77 m behind the origin, on bone 19; not looked into.
- Pose and skinning of all vertices take 0.04 ms a frame (native, M4 Pro). Drawing this character was not timed.
