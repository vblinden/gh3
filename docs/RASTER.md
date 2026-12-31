# Software rasterizer

`port/src/raster.blood`, namespace `gh3.raster`: transform, clip and fill triangles into a `[u32]` framebuffer and an
`[f32]` depth buffer that the caller owns. It does not know about `Game`, uses no heap (the tests do) and keeps no
state between calls. Nothing in the game calls it yet, and no picture from disc data has been drawn or looked at.

## Conventions

- Pixels are `u32` `0xAABBGGRR` (red in the low byte), top row first, as in `gh3.draw`. Drawn pixels get alpha 255;
  there is no destination alpha.
- Clip space: a vertex is `(x, y, w)`, x right and y up, visible when `-w <= x, y <= w` and `w >= near`. There is no
  far plane and no z: **depth is 1/w** (larger is nearer, cleared to 0). An orthographic projection (constant w) can
  therefore not be depth sorted.
- The depth test passes on greater **or equal**, so of two coplanar surfaces the later one wins.
- `Mat4` is row-major and applied to column vectors; `mul(a, b)` applies `b` first. `perspective` is right-handed,
  looking down -z, with the vertical field of view in radians. How the game's camera `fov` maps to this is not checked.
- Screen: `sx = vx + (x/w + 1)/2 * vw`, `sy = vy + (1 - y/w)/2 * vh`. Corners snap to 1/16 pixel. A pixel is covered
  when its centre is inside; a centre on an edge counts only for top and left edges, so neighbours neither leave gaps
  nor blend twice.
- Front faces are counter-clockwise as seen. **The winding of the game's meshes is not checked** (docs/SCENE.md), so
  `state()` culls nothing.
- Vertex colour is the raw PS2 byte: **128 is 1.0**, up to 255 (about 2.0). Red is in the low byte, so a
  little-endian read of the four bytes r, g, b, a gives `rgba` directly. `tint` uses the same scale.
- Texture coordinates are 0..1 across the texture.

## API

```blood
struct Target { width: i32, height: i32, y0: i32, y1: i32, vx: f32, vy: f32, vw: f32, vh: f32, near: f32 }
struct State { flags: u32, aref: u32, fix: u32, cull: u32, tint: u32 }
struct Texture { w: u32, h: u32, at: u64, palette: u64, indexed: bool }   // offsets into `data: [u8]`
struct Vertex { x: f32, y: f32, z: f32, u: f32, v: f32, rgba: u32 }
struct ClipVertex { x: f32, y: f32, w: f32, u: f32, v: f32, rgba: u32 }
struct Mat4 { m: [f32; 16] }

target(width: i32, height: i32) -> Target        // full image, near 0.1
state() -> State                                 // opaque, TCC on, no culling, white tint
leaf_state(flags: u32, reference: u32) -> State  // aref = reference & 255, fix = reference >> 8 & 255
untextured() -> Texture
texture_rgba(w: u32, h: u32, at: u64) -> Texture
texture_indexed(w: u32, h: u32, at: u64, palette: u64) -> Texture
rgba(r: u32, g: u32, b: u32, a: u32) -> u32
clear(mut fb: [u32], colour: u32)
clear_depth(mut z: [f32])

identity() -> Mat4
translate(x: f32, y: f32, z: f32) -> Mat4
mul(a: Mat4, b: Mat4) -> Mat4
perspective(fov_y: f32, aspect: f32, near: f32) -> Mat4
transform(m: Mat4, v: Vertex) -> ClipVertex
transform_all(m: Mat4, verts: [Vertex], mut out: [ClipVertex])

triangle(t, mut fb, mut z, s, tex, data: [u8], a: ClipVertex, b: ClipVertex, c: ClipVertex) -> bool
indexed(t, mut fb, mut z, s, tex, data: [u8], verts: [ClipVertex], indices: [u16]) -> u32
billboard(t, mut fb, mut z, s, tex, data: [u8], view: Mat4, projection: Mat4, pivot: [f32; 3], corners: [Vertex; 4]) -> u32
```

`triangle` returns false when the triangle was culled, clipped away, empty, not finite, or its box misses the drawing
area; true does not promise that a pixel passed. `indexed` and `billboard` count the true ones.

A `billboard`'s corner `x`, `y` are offsets right and up from the pivot in view space, its triangles are 0-1-2 and
1-3-2 (the order `tools/build_stage.py` writes), and it is never culled. It faces the screen; **ignoring the up axis
of the original's billboard data is a guess**. `near` in `Target` should match the one given to `perspective`.

### Limits

- `width` and `height` at most 4096 (`MAX_SIZE`; a documented limit, not checked).
- `fb` and `z` hold rows `y0..y1` only, `width * (y1 - y0)` long; `0 <= y0 <= y1 <= height`. Slices that are too
  short trap. `z` may be empty only with both `NO_ZTEST` and `NO_ZWRITE`.
- `near` must be above 0.
- Texture data must be inside `data`; a bad offset traps. Sizes that are not powers of two work but repeat with a
  division.
- x and y are clipped to twice the viewport (a guard band); the viewport and target cut the rest.

### Threads

For stage threads, give each one the same `Target` with its own `y0..y1` and the matching disjoint parts of `fb` and
`z`. A test draws one band alone and gets the same pixels. Each thread then clips and sets up every triangle again.
Nothing here starts threads, and drawing with several at once has not been tried.

## State flags

The low four bits are the blend mode. Bits up to `TCC` have the values of the leaf flags in `tools/build_stage.py`
(branch `scene`), so those can go to `leaf_state` unchanged.

| Flag | |
|---|---|
| `CLAMP_U` 16, `CLAMP_V` 32 | else repeat |
| `ALPHA_TEST` 64 | keep pixels with alpha >= `aref`; a failed pixel writes neither colour nor depth |
| `NO_ZTEST` 128 | depth is still written |
| `BILLBOARD` 256 | ignored: call `billboard` |
| `TCC` 512 | alpha is texture times vertex, else vertex only |
| `BILINEAR` 4096 | else nearest |
| `NO_ZWRITE` 8192 | |
| `AFFINE_COLOUR` 16384 | colour linear on screen |

`leaf_state` sets none of the last three. Which surfaces the original filters, or draws without writing depth, has not
been looked up.

Colour is perspective correct by default. The PS2's GS interpolates Gouraud colour linearly on screen (hardware
knowledge, not checked against the game), so `AFFINE_COLOUR` is probably closer to the original.

## Formulas

All integer, `>> 7` rounding down, results clamped to 0..255.

- Textured: `colour = texel * vertex >> 7`. Untextured: `colour = vertex`.
- Alpha: texture alpha 0..255 becomes the GS's 0..128 as `(a * 128 + 127) / 255` (this inverts `tools/img.py` for
  0..128; GS values above 128 were already cut to 255 there). With `TCC`, `alpha = that * vertex_alpha >> 7`.

`Cs` is that colour, `As` that alpha, `Cd` what is in the framebuffer, `FIX` is `State.fix`.

| Mode | | Result |
|---|---|---|
| 0 | `SOURCE` | `Cs` |
| 1 | `ALPHA` | `((Cs - Cd) * As >> 7) + Cd` |
| 2 | `ADD` | `(Cs * As >> 7) + Cd` |
| 3 | `SUBTRACT` | `(-Cs * As >> 7) + Cd` |
| 4 | `DEST_ALPHA_ADD` | `(Cd * As >> 7) + Cd` |
| 5 | `DEST_FIX` | `Cd * FIX >> 7` |
| 6 | `LERP_FIX` | `((Cs - Cd) * FIX >> 7) + Cd` |

Bilinear samples at `u * w - 0.5` with 8-bit weights and filters all four channels on their own. The GS uses fewer
weight bits, so results can differ by a step.

## Fast paths

`raster` chooses fast row fillers for the stage's common shape (conditions in `fast_fill`); anything else goes through `fill` unchanged:

- **Shape:** `AFFINE_COLOUR`, nearest sampling, depth test and (for `SOURCE`) depth
  write, power-of-two textures, no `NO_ZTEST`/`BILINEAR`; `SOURCE` (opaque) or
  `ALPHA` with `NO_ZWRITE` and `ALPHA_TEST`; `TCC` when alpha is tested or blended.
  Vertex colours and (for `ALPHA`) vertex alpha must be at most 128 (the stage's
  GS full-brightness convention, so modulation and alpha blending need no
  per-channel clamp); clamped textures use the separate scalar `fast_clamp`
  path with the same conditions.
- **Four pixels at once:** the affine depth, `1/w`, texture coordinates and
  colour channels are interpolated in `f32x4` vectors for spans of at least 16
  pixels. A vector depth-versus-`z` mask skips the division/texture work for
  whole four-pixel groups that fail the depth test. Texel lookups, alpha test,
  modulation and blending stay scalar, and the last 0-3 pixels of each row use
  the same loop scalar as before. The vector arithmetic is IEEE-identical to
  the scalar expressions per lane (no fused multiply-add and no incremental
  accumulation), so pixels are bit-identical to the generic fill.
- **Flags split at triangle setup:** opaque / alpha-test, flat / gradient
  colour, white / coloured, `ALPHA` blend with flat alpha 128, and the general
  `ALPHA` path with interpolated vertex alpha each have their own row helpers.
  Row helpers are inlined into `fast_fill` and `span` is `@inline(always)`.
- **GS alpha simplification:** `(a * 128 + 127) / 255` equals `(a + 1) >> 1` for
  every 8-bit `a`, so alpha test with a flat vertex alpha of 128 is a single
  texel-alpha threshold `ta >= 2 * aref - 1`.
- **Arithmetic:** fast helpers carry `@overflow(wrap)`; valid screen coordinates
  and power-of-two texture sizes cannot overflow their index arithmetic.

Everything else (bilinear, non-power-of-two textures, `NO_ZTEST`, other blend
modes, bright vertex colours, non-flat vertex alpha in `SOURCE` and untextured
triangles) still uses the reference `fill`. New tests in `raster.blood` compare the fast output pixel-for-pixel
with the generic fill for opaque, alpha test, alpha blend with flat and
gradient vertex alpha, direct RGBA textures, early depth rejection and clamped
sampling.

## Verified

`cd port && BLOOD_NO_VERDICT_CACHE=1 blood test src/raster.blood` (30 tests, synthetic data only):

- the exact pixels of a triangle, in both windings; a 50-triangle grid with no gap or double blend;
- perspective-correct texturing on a large quad against the formula, with depth; a floor running behind the camera,
  through `perspective`, `transform_all` and `indexed`, against ray casting (within a texel, plus what 1/16 pixel of
  snapping is worth where one pixel spans many texels);
- depth order either way, equal depth, `NO_ZTEST`, `NO_ZWRITE`;
- an exact pixel for each blend mode, rounding and clamping; modulation, tint, `TCC`; alpha test;
- clamp and repeat (2, 3 and 4 texels), bilinear, palette textures; colour with and without perspective;
- culling, huge, off-screen, degenerate and NaN triangles, viewport, a row band, a billboard, the matrices;
- fast-path pixels and depths equal the generic fill for affine opaque, alpha-test,
  alpha-blend (flat and gradient vertex alpha), direct RGBA, pre-filled depth
  and clamped sampling; `bench_raster_stage_*` cover the affine indexed path.

`blood check`, `./build-web.sh` and `./build-native-macos.sh` pass. Because the game does not call the module yet, those
builds say little about it; a throwaway export that calls `indexed` also built for `wasm32-unknown` and ran in Node.

## Not done

- Mip levels (stage textures have them; only one level is sampled, so distant surfaces will shimmer).
- Fog, texture coordinate animation, per-pixel or vertex lighting, normals, skinning.
- Destination alpha, the GS's other alpha test methods and fail actions, dithering, 16-bit framebuffer colour.
- No shared transform of whole stage files: the caller unpacks its vertex and index bytes into `Vertex`, `u16`.
- No specialised inner loops and no SIMD.
- Not compared with PS2 output.

## Speed

Apple M4 Pro, one thread, 960x540, `cd port && blood bench -k raster --samples 9` (native, -O3), medians.
Each step clears colour and depth (0.03 ms together). "quad" covers the screen once; "tris" is 2,000 triangles of
1,152 pixels (about 4.4 screens of overdraw, much of it failing the depth test); "small" is 40,000 triangles of 18
pixels; "scene" is the quad and then "tris". The texture is 256x256 RGBA, and those workloads keep the old
non-affine state (so they exercise the generic `fill`). "stage_*" are the new affine indexed-texture paths:
a 256x256 palette texture over one screen, white or gradient vertex colour, with and without `ALPHA_TEST`, and
alpha blending over a cleared frame.

| Workload | native |
|---|---:|
| quad, untextured | 0.80 ms |
| quad, nearest (generic) | 2.06 ms |
| quad, bilinear (generic) | 5.06 ms |
| tris, nearest (generic) | 5.31 ms |
| tris, bilinear (generic) | 10.57 ms |
| small, nearest (generic) | 4.36 ms |
| scene, nearest (generic) | 3.95 ms |
| scene, bilinear (generic) | 8.13 ms |
| stage, indexed white, opaque | 0.49 ms |
| stage, indexed white, alpha test | 0.53 ms |
| stage, indexed gradient, opaque | 0.94 ms |
| stage, indexed gradient, alpha test | 0.94 ms |
| stage, indexed gradient, alpha blend | 1.52 ms |

The generic rows are unchanged by the fast paths; the affine stage rows take about half the time of the generic
textured quad and a quarter of the generic bilinear/overdraw loads. On wasm (Node 26.15.1) the whole game tick
improved by 42-48 %, not just the raster microbench; measurements and the stage's own before/after numbers are in
`docs/PERF.md` and `docs/STAGEDRAW.md`.

Wasm fast-path numbers were not measured with `blood bench` (bench is native here); the wasm game numbers came
from a temporary Node harness that loaded `web/gh3.wasm` (not committed, see `docs/PERF.md`).
