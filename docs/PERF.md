# Stage drawing performance

Measurements on Apple M4 Pro (macOS 27.3.1, Blood 0.0.28, Node 26.15.1) for the venue + Axel stage drawing
behind the highway (`docs/STAGEDRAW.md`, `docs/RASTER.md`). All numbers are tick time of `gh_tick`, which
includes the venue, band, highway and HUD; the native app's frame time is separate.

## Method (exact commands)

Native fixed-step harness (temporary `tmp/perf.c`, not committed; built and run from `port/`):

```sh
clang -O2 -I port/native -o tmp/perf tmp/perf.c port/native/libgh3.a -lm -lpthread
cd port && ../tmp/perf 59 600 0 0    # song, frames, stage_off, band_off
cd port && ../tmp/perf 30 1800 0 0
```

It calls `gh_init`/`gh_start(song, 3)`, `gh_audio_ready`, then one `gh_tick` per 16,667 µs from -3 s with
`IN_BOT` and `assets/charts.bin`, `assets/art.bin`, `assets/stage.bin`, `assets/band.bin`
from `port/` (the 0/1 flags remove the stage or band slices), drains `gh_sfx`, and reports avg/p50/p95/p99/max
of the tick in ms. The machine was idle except for the measurement itself; the build was the same for every
row in a before/after pair.

Native app (dummy SDL video/audio, 600 frames, first 10 s of slowride):

```sh
cd port && SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy GH3_SONG=slowride GH3_BOT=1 GH3_PERF=1 \
  GH3_QUIT_FRAME=600 ./gh3-native
```

Web/wasm harness (temporary `tmp/bench.mjs`, not committed): loads `port/web/gh3.wasm` and
`web/data/{charts,art,stage,band}.bin`, calls `__wasm_call_ctors`, allocates `Game` with `gh_size`, starts
song with `gh_start(song, 3)`, calls `gh_audio_ready`, then runs the same fixed 16,667 µs `gh_tick` loop with
`IN_BOT`, drain, timing with `performance.now()`. Exact commands:

```sh
cd port && node ../tmp/bench.mjs 59 600 0 0    # song, frames, stage_off, band_off
cd port && node ../tmp/bench.mjs 30 1800 0 0
```

It also prints an FNV-style hash of every 97th framebuffer byte of the final frame; the hashes below are
unchanged from the pre-change run, so the wasm images match too.

`tools/capture.sh` frames (BMP, song 59/30/37 at times 0..45000 ms) were compared byte-for-byte with the
pre-change binary: all 11 frames are identical (0 different bytes). PNG conversions were inspected.

## Stage rendering before and after

Native fixed-step, band on, `stage.bin` (5 runs for 59, 4 for 30; median unless noted):

| Measurement | before | after | change |
|---|---:|---:|---:|
| 59 `slowride`, 600 frames: avg | 11.6 ms | 7.8 ms | -33% |
| 59 `slowride`, 600 frames: p95 / p99 | 12.5 / 13.0 ms | 8.5 / 9.3 ms | |
| 59 `slowride`, 600 frames: max | 13.3-27.4 ms | 9.7-19.8 ms | |
| 30 `z_artdeco`, 1800 frames: avg | 11.5 ms | 7.4 ms | -36% |
| 30 `z_artdeco`, 1800 frames: p95 / p99 | 18.1 / 18.9 ms | 10.7 / 11.1 ms | |
| 30 `z_artdeco`, 1800 frames: max | 19.5-27.5 ms | 11.2-12.5 ms | |
| same harness, band slice empty (59 / 30) | 10.9 / n.m. ms | 7.1 / 7.0 ms | |
| same harness, stage slice empty (59 / 30) | 2.0 / 2.0 ms | 1.7 / 2.0 ms | |

Native app (`GH3_PERF=1`, 599 measured frames, three runs):

| | tick avg | tick max | frame avg | frame max |
|---|---:|---:|---:|---:|
| before (stage + band) | 11.6-11.8 ms | 15.3-15.8 ms (one 27 ms) | 16.65 ms | 17.8-20.9 ms |
| after | 7.3-7.4 ms | 13.9-18.9 ms | 16.65 ms | 16.8-19.1 ms |

Wasm (Node 26.15.1, same harness/commands; 5 runs for 59 and 4 for 30):

| Measurement | before | after | change |
|---|---:|---:|---:|
| 59, 600 frames, band: avg | 20.2 ms | 10.3-10.7 ms | -48% |
| 59, 600 frames, band: p95 / p99 | 21.6 / 22.0 ms | 11.1-11.7 / 11.5-14.5 ms | |
| 59, 600 frames, band: max | 27-28 ms | 20.7-29.7 ms | |
| 30, 1800 frames, band: avg | 18.8 ms | 9.8-9.9 ms | -48% |
| 30, 1800 frames, band: p95 / p99 | 30.0 / 31.3 ms | 14.1-14.3 / 14.6-14.7 ms | |
| 30, 1800 frames, band: max | 31.9 ms | 21.7-24.2 ms | |
| band slice empty (59 / 30) | 19.4 / n.m. ms | 9.5 / 9.2 ms | |
| stage slice empty (59 / 30) | 2.3 / n.m. ms | 2.3 / 2.7 ms | |

Average and p95 are under 16.7 ms in both native and wasm Node. Occasional 20-24 ms wasm outliers remain in
max (p99 is 14.6 ms for song 30); they are not explained by allocation in the raster (the raster does not
allocate; band drawing still allocates a few `Vec`s per tick) and were not seen as frame drops in the native
app. A real browser was not timed; these numbers exclude browser compositing and audio.

## What changed

`port/src/raster.blood` now picks a fast filler (`fast_fill`, plus scalar `fast_clamp` for clamped textures)
for the stage's common affine/nearest/SOURCE/ALPHA shapes; the generic `fill` remains the reference and is
still used for everything else. The main costs removed:

1. **Four-pixel SIMD interpolation and early depth mask.** For rows of 16+ pixels, `f32x4` vectors compute
   four pixels' affine depth, reciprocal, texture coordinates and colour channels at once, and compare depth
   to four `z` values with one vector compare. Groups that fail depth skip the reciprocal and texture work
   entirely. Conversions/floor and texel gather stay scalar because Blood's `std.simd.f32x4.to_i32` lowers
   to per-lane extracts in wasm (using it there was slower); keeping the scalar conversions was faster on
   both targets. Per-lane arithmetic matches the scalar expressions bit for bit.
2. **Specialised row loops** by state: opaque/alpha-test, flat/gradient vertex colour, white vs coloured,
   alpha blend with flat vertex alpha 128, and alpha blend with general vertex alpha (the stage's remaining
   `ALPHA` triangles with vertex alpha other than 128; `row_alpha_grad_va`). The generic `fill`'s per-pixel
   mode/flag branches are gone from these hot loops.
3. **Cheaper alpha test.** `(a * 128 + 127) / 255 == (a + 1) >> 1`, so with flat vertex alpha 128 the test
   is one threshold `texel_alpha >= 2*aref - 1`; general vertex alpha computes `(gs_alpha * va) >> 7`.
4. **Other small wins:** per-row spans sliced to exact pixel ranges, `span` inlined (`@inline(always)`),
   palette/pixel slices created once per triangle, `@overflow(wrap)` on fast helpers, clamp textures routed
   to a separate path so the repeat path has no per-pixel clamp branch.

Before/after native `blood bench -k raster --samples 9` (medians, 960x540, one screen unless noted):
white affine indexed 0.49 ms, gradient 0.94 ms, alpha blend 1.52 ms; the generic non-affine quad remains
2.06 ms nearest / 5.06 ms bilinear, scene nearest 3.95 ms, scene bilinear 8.13 ms. Native sample profile
(`sample`): before, `raster.fill` was 83% of the tick; after, `fast_fill` is about 72%, generic `fill` under
1%, HUD `draw.draw` 17%, highway `draw` 5%, raster setup/edge/triangle ~4%.

## Tried and not kept

- Opaque leaves sorted front-to-back gave 0.1-0.3 ms (2-4%) but changed one pixel in `s59_000000.bmp`
  (one coplanar z-equal pixel). Reverted; all capture frames are byte-identical.
- Copying the 1024-byte palette into a local `[u32;256]` per triangle to remove bounds checks: no measurable
  gain.
- `span` with f64 or integer reciprocal multiply instead of integer division: slower, especially in wasm.
- Fast path for blend mode `ADD` (89 triangles in `z_party`): no measurable gain; kept generic to limit code.
- No-alloc band pose/draw buffers (fixed `[Xf;72]` and shared vertex scratch): neutral in both targets, not kept.

## Remaining bottlenecks / limits

- `fast_fill`'s per-pixel loop is still scalar for texel fetch, floor/scale, alpha test, modulation and
  blending, with a scalar `fdiv` per visible pixel. Alpha blend (`bench_raster_stage_alpha`) is 1.52 ms per
  screen vs 0.94 ms for opaque gradient; vectorising the blend or texel fetch is the next large single-thread
  win.
- `fast_fill` has 8 specialised row helpers inlined into one function (~2000 lines in raster.blood); compile
  time/code size is larger. Forcing helpers out of line was slower in both targets.
- Bilinear filtering and mip selection are still unimplemented; adding them will cost time and need mips.
- HUD drawing (`gh3.draw.draw`, ~17% native) and the highway (~5%) are outside the stage files; the stage
  numbers above already include about 1.7-2.0 ms of them.
- Row-band multi-threading is not implemented; single-thread now fits 60 fps average/p95 on this machine, but
  wasm max spikes (21-24 ms) and the absence of a real-browser measurement mean browser frame pacing is not
  proven yet. The wasm CPU is still ~10 ms/tick on this machine.

## Band, crowd, lighting and beams (stageband)

Measured on the same machine (Apple M4 Pro, macOS 27.3.1, Blood 0.0.28, Node 26.15.1)
after the band/crowd/lightshow change (`docs/STAGEDRAW.md`, `docs/BANDGAME.md`). Same
native fixed-step harness (`tmp/perf 59 600 0 0`, etc.), same build; 3 runs per song
(median/range shown). "Before" is the previous documented measurement with only Axel,
stage geometry and the highway; song 37 was not measured before.

| Song / venue | frames | before avg / p95 / max | after avg | after p95 / p99 | after max |
|---|---:|---|---:|---|---|
| 59 `slowride` / `z_party` | 600 | 7.8 ms / 8.5 ms / 9.7–19.8 ms | 12.03–12.20 ms | 14.2–14.4 / 14.6–15.3 ms | 16.6–22.8 ms |
| 37 `mississippiqueen` / `z_dive` | 600 | n/a | 9.99–10.19 ms | 11.0–11.2 / 11.6–13.2 ms | 17.2–25.1 ms |
| 30 `koolthing` / `z_artdeco` | 600 | 7.4 ms / 10.7 ms / 11.2–12.5 ms | 11.49–11.82 ms | 14.1–14.5 / 14.2–17.2 ms | 14.2–30.3 ms |

Breakdown (300-frame runs): with the band slice empty (stage + lit stage leaves +
beams + highway/HUD only) song 59 is 9.13 ms avg, song 37 6.63 ms; with the stage
slice empty (highway/HUD only) song 59 is 1.58 ms. So the new per-vertex stage
shading + snapshot selection + beams add about 1.5–2 ms over the old stage pass,
and the band + instruments + 8 crowd peds add about 3–4 ms.

Wasm (Node 26.15.1, same temporary `tmp/bench.mjs` method; fixed 16,667 µs steps,
600 frames): song 59 15.69–15.79 ms avg, p95 18.7–18.9, p99 ~19.1, max 28–31 ms
(before 10.3–10.7 avg); song 37 13.82 ms avg, p95 14.5, p99 15.1, max 23.6; song 30
16.62 ms avg, p95 21.8, p99 23.0, max 32.1 (before 9.8–9.9 avg). Average is near the
60 Hz budget in Node for 59/37, over it for 30, with 19–23 ms p99 and occasional
28–32 ms maxima; a real browser and its compositing/audio worklet were not timed.
The cost is dominated by per-vertex stage shading (6→4 strongest lights, opaque
only), skinned crowd peds (capped at 8 nearest markers) and the existing texture
gather/alpha fill; no new raster fast paths or multithreading were added.

Native app (`GH3_PERF=1`, 599 measured frames): one run tick avg 11.81 ms, max
35.95 ms, frame avg 16.76 ms, max 36.53 ms; another run avg 11.77 ms, max 22.97 ms.
The previous documented app tick avg was 7.3–7.4 ms with 600 frames; the new content
fits the 60 Hz average but occasional frames exceed one frame, and no real-browser
frame pacing was measured.

## Whole song in every venue (2026-12-31)

Apple M4 Pro, song 59 (`slowride`), Expert, bot, fixed 16,667 µs steps, 15,509 frames per venue; `gh_tick`
only (no presentation or audio). "Over" counts ticks above 16.7 ms. Wasm ran in Node, not in a browser.
These are worse than the older tables above, which predate the current crowd and lighting.

| venue | native avg / p99 / max ms | native over | wasm avg / p99 / max ms | wasm over |
|---|---|---:|---|---:|
| z_party | 13.0 / 20.0 / 69.3 | 455 | 17.8 / 25.7 / 38.8 | 9545 |
| z_dive | 10.3 / 14.0 / 31.6 | 16 | 15.7 / 26.0 / 32.5 | 5674 |
| z_video | 10.5 / 15.2 / 36.8 | 108 | 15.3 / 22.8 / 36.1 | 4695 |
| z_artdeco | 10.6 / 16.5 / 26.9 | 51 | 13.8 / 21.7 / 38.6 | 2595 |
| z_prison | 10.9 / 13.6 / 26.3 | 13 | 15.6 / 21.5 / 23.6 | 4113 |
| z_wikker | 9.4 / 12.0 / 21.3 | 4 | 12.4 / 17.6 / 37.3 | 178 |
| z_budokan | 18.0 / 29.2 / 47.0 | 8748 | 23.6 / 38.7 / 95.8 | 11251 |
| z_hell | 11.0 / 14.8 / 26.9 | 2 | 16.0 / 23.0 / 74.7 | 6458 |

## Stage threads (2026-12-31)

The song's 3D stage is drawn by three workers, each with its own `Game` and a band of rows that is rebalanced
by its drawing time (`port/src/stagework.blood`, `port/native/stage_threads.h`, `port/web/stage_worker.js`).
The main thread draws the highway and HUD over the newest finished picture, so the stage is at least one frame
behind them. `GH3_STAGE_THREADS=0` (app) or `?threads=0` (browser) turns this off. A sample of a single-threaded
Budokan run had most of its time in the rasterizer fill.

Drawing in three strips gave the same pixels as drawing whole: 160 pictures, song 59, all venues, 0 differ.

Native, same song and settings as the table above; a frame costs the slower of main thread and picture (the
harness runs them one after the other; in the app they overlap):

| venue | avg / p99 / max ms | over 16.7 ms |
|---|---|---:|
| z_party | 5.6 / 18.4 / 52.8 | 181 |
| z_dive | 4.5 / 12.4 / 45.6 | 60 |
| z_video | 4.4 / 10.4 / 45.6 | 37 |
| z_artdeco | 4.4 / 9.8 / 30.4 | 27 |
| z_prison | 5.0 / 13.8 / 57.2 | 84 |
| z_wikker | 4.5 / 14.8 / 63.6 | 118 |
| z_budokan | 7.2 / 13.6 / 59.4 | 97 |
| z_hell | 4.7 / 12.1 / 54.7 | 62 |

The native app (3,600 frames of `slowride`, dummy video): main tick 13.0 ms without threads and 2.6 ms with,
worst frame 54 and 36 ms.

Browser (the desktop app's built-in browser, 120 Hz, 25 s samples): at `z_budokan` without threads the median
frame interval was 25 ms and 646 of 1,065 were over 20 ms; with threads 8.3 ms, p95 9.1 ms, none over 20 ms,
and about 59 new stage pictures a second. Not measured: whole songs in a browser, other browsers, weaker
machines. Each browser worker loads its own `stage.bin` and `band.bin` (about 180 MB).

The cause of the remaining native spikes is not known.
