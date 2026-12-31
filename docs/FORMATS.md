# Formats

All little endian, except the audio headers. "Read by" names original functions, to start from in the decompiler.

| Format | State |
|---|---|
| HED/WAD, PAK/PAB, QB, DBG, symbol tables, charts, audio | **Decoded**, tools in `tools/` |
| PSS movies | **Decoded** (video ffmpeg MPEG-2; audio SShd/SSbd PS2 SPU2 ADPCM demuxed and decoded as VAG), `tools/build_movies.py` -> GH3M MJPEG + Ogg; `docs/MOVIES.md` |
| `.img`, `.pimg`, `.fnc` fonts | **Decoded**, `tools/img.py` |
| `.tex`, `.stex` | **Decoded**: structure `tools/img.py`; venue pixel GS-swizzle in `tools/build_stage.py`, `docs/SCENE.md` |
| `.skin`, `.ske`, `.ska` | **Decoded** except some header fields and flags, `tools/chars.py`, `docs/BAND.md` |
| `.geom`, `.mdl` | **Decoded**, `tools/scene.py` (CGeomNode tree, leaves, vertices, triangles), `docs/SCENE.md` |
| `.shd`, `.pfx` | **Not decoded.** Only the first bytes were looked at |

## Names (QbKey)

Almost everything is named by a 32-bit checksum: CRC-32 of the lower-case name with `\` for `/`, without the final
inversion (`pak.qbkey`). `expanded/names.tsv` has 36,867 names from the disc. Every pair in it was checked by
computing the checksum. Unknown names show as `0x...`; guess them by building names the way the scripts do.

## HED/WAD

`DATAP.HED`: `u32 sector, u32 size, name\0`, padded to 4, until sector `0xFFFFFFFF`. The data is at sector × 2048 in
`DATAP.WAD`.

## PAK/PAB

32-byte records, or 192 with flag `0x20`, which adds a 160-byte file name. The first letter of those names is often
missing (`cripts\guitar\...`); that is how it is on the disc. Offsets count from the record itself. Offsets past the
end of the `.pak` point into the `.pab`. `qb.pak` and `qb_b.pak` hold two versions of the main scripts; which one
the game loads when is not checked.

## QB scripts

Header of 28 bytes, then sections: `u32 type, u32 name, u32 file, u32 value or offset, u32 next`. Script bodies are
LZSS packed (4 KiB window, start `0xFEE`). See `tools/qb.py` for every opcode. Found on this disc:

- `0x00` is a `begin` like `0x20`: in all 330 scripts that use it, `begin` and `repeat` only balance that way.
- `0x27` (`elseif`) has two 16-bit jumps, `0x47` and `0x48` (`if`, `else`) have one.
- `0x4B` marks a global variable (written `$name`), `0x4C` is "not equal".
- `0x4A` is a struct, aligned to 4 bytes.

The text is for reading; it cannot be compiled back. Random jumps are shown only as `@`.

Running scripts is another matter: `tools/build_qb.py` compiles a subset for `port/src/qb.blood` (`docs/SCRIPT.md`).
Learned there:

- A jump offset counts from the position of its own two bytes. A false `if` or `elseif` lands on the next `elseif`
  opcode, just after `else` and its offset, or after `endif`; the offset of `else` lands after `endif`. The second
  offset of `elseif` was not checked. Checked on three scripts, which have all of these.
- `0x4A` structs also stand among a command's arguments (`wait {0.1 seconds}`); their fields are the arguments.
  Fields without a name have key 0.
- A struct at the start of a script holds the parameters' default values.

## Charts

`songs/<song>.pak.ps2`, file `<song>.mid.qb`. Everything is in **milliseconds**.

| Array | Items |
|---|---|
| `<song>_song_<part><difficulty>` | Flat triples: time, length, fret mask |
| `<song>_<part><difficulty>_star` | `[time length notes]`: star power phrases |
| `<song>_<part><difficulty>_starbattlemode` | The same, for battle mode |
| `<song>_faceoffp1`, `_faceoffp2`, `_bossbattlep1`, `_bossbattlep2` | `[time length]`: whose turn |
| `<song>_fretbars` | Time of every beat |
| `<song>_timesig` | `[time numerator denominator]` |
| `<song>_markers` | Practice sections: time and name |
| `<song>_{scripts,anim,triggers,cameras,lightshow,crowd,drums,performance}_notes` | `[time note length]`: events |
| the same names without `_notes` | `{time scr params}`: scripts to run |

`<part>` is empty, `rhythm_`, `guitarcoop_` or `rhythmcoop_`. Fret mask: green 1, red 2, yellow 4, blue 8, orange 16.
Bit 32 also occurs; it probably changes whether a note is a hammer-on. **Check that in `GuitarFuncs`.**
In all 89 listed songs the triples are complete and the times never go back.

## Audio

Sony ADPCM ("VAG"), which ffmpeg decodes. `tools/audio_split.py` writes one `.vag` per channel.

- `.IMF` has 6 channels, `.ISF` 2, interleaved in blocks of 128 KiB. Each channel starts with a 64-byte `MSVp` header:
  big-endian size at 12, rate at 16, name at 32. Order in an IMF: guitar, song, rhythm,
  each left and right. The headers say so in 70 of the 89 files; in the other 19 the name is cut off too early to tell.
- File name: QbKey of the song (`<song>`, or `<song>_coop`). Practice: `<song>_guitar` and `<song>_rhythm`, in folders
  `125`, `150` and `200` (by the names, the slow-down). All 89 and 3 × 151 files are explained by this.
- `SOUNDS/SFX.WAD`: `VAGp` sounds one after the other. The name in the header is cut to 16 bytes; the full names,
  rates and offsets are the `AddSfxHeader` calls of `cripts/sfxheader` (558 sounds; a stereo one is two `VAGp`, `length`
  apart, which makes the 642).
- In every channel and sound the ADPCM is the `size` bytes from 0x30, so the last 16 bytes of the 64-byte header are its
  first (silent) block. Read from 0x40, the last block is junk. `tools/build_songs.py` decodes it this way and gets
  exactly `size / 16 * 28` samples; `audio_split.py` still writes 16 bytes more.

## Movies (PSS -> GH3M + Ogg)

`disc/MOVIES/*.PSS` are MPEG-2 program streams (640x448, 29.97 fps, 4:3
display) with private stream 0xBD carrying the PS2 movie audio:
PES packets with a 4-byte `ff a1 00 00` prefix and 4073 bytes of `SShd`/`SSbd`
data (codec 0x10, rate, channels, interleave; 22,050 Hz stereo and 32-byte
interleave except `DEFAULT.PSS` at 48 kHz).  Each channel is 16-byte SPU2
ADPCM blocks and decodes with ffmpeg's VAG decoder.  `tools/build_movies.py`
decodes the video to 320x240 12 fps baseline JPEG frames packed in a GH3M
container (header, offset table, frames) and the audio to stereo Ogg Vorbis,
one `.ghm` and one `.ogg` per movie in `port/web/data/movies/` (gitignored),
plus the committed name/duration metadata.  `docs/MOVIES.md` has the layout,
mapping and host readers.

## Symbol tables

`u32 address, u32 size, u32 name offset` per symbol, then the names. The first record has the number of symbols
where its size should be. `tools/symbols.py ghidra expanded/localf.bin` prints lines for Ghidra's
`ImportSymbolsScript.py`.

## Textures (`tools/img.py`)

`img.py check` reads all 3,075 `.img`, 36 `.pimg`, 414 `.tex` and 326 `.stex` files and records without error; `.img`/`.pimg` pixels are right side up. `.tex`/`.stex` levels whose DMA upload record uses a `PSMCT32` view are unswizzled by `img.decode_tex` (model, crowd and guitar textures); levels uploaded in the native format are linear.

`tools/build_art.py` packs the loose `.img` files listed in its folders and file list: highway, HUD, loading
screens, main menu, setlist, pause and every image under `menuscreens/options`, plus the panel sprites, helper
pill, hub highlight bookend, venue backdrop and `tape_v_02` (317 images, then the five fonts; `docs/OPTIONS.md`
has the menu mappings).

**`.img`, `.pimg`** are the `NxPs2::SSingleTexture` object as it sits in memory. 0x60-byte header: `u32` version 4,
QbKey, flags (0 or 0x400); at 0x14 and 0x18 the offsets (from 0x60) of the pixel and CLUT blocks; at 0x1C and 0x20
their sizes; at 0x28 the file size; at 0x30 the GS TEX0 register; at 0x48 the width and height the engine reports.
Each block is a 0x60-byte upload packet (BITBLTBUF, TRXPOS, TRXREG, TRXDIR, image tag) and then the data, CLUT
first. Full screens of 640x448 and 640x480 carry 512x256 in TEX0 and the packet; the header size is the real one.

**`.tex`, `.stex`** (`NxPs2::load_pip_textures`): `u16` version 6, `u16` entries, `u32` groups, DMA offset, data
offset; 0x50 bytes per entry (name QbKey at 8, group count at 0x3C, first group at 0x40); 0x40 bytes per group (pass
key, name, TEX0 at 0x10, pixel offset and size at 0x28, CLUT offset and size at 0x30, from the data offset).
Pixel data is a mip chain. The pixel bytes are **GS-swizzled** (stored as the `PSMCT32` view of the native texture,
via the PS2 GS block/column tables); `tools/build_stage.py` unswizzles them (see `docs/SCENE.md`). `tools/img.py`
validates the structure but reads `.tex` pixels linearly, so its `.tex` images are scrambled and only `.img`/`.pimg`
should be used as pictures. Mip levels below one GS block and PSMT4 partial blocks are stored linearly in the data.
See `docs/SCENE.md` for pixel-format factors and the full venue `.tex` decode.

Pixels: PSMT8, PSMT4 (low nibble first), PSMCT16 or PSMCT32, **bottom row first in `.img`/`.pimg`** (`img.py`
turns them), top row first in fonts, uploaded in the format they are sampled
in, so **not GS-swizzled**. 8-bit CLUTs are CSM1 (swap bits 3 and 4 of the index). Alpha 0x80 is opaque. The alpha
of 16-bit texels comes from TEXA; 0x80 for both bit values is a guess for the sprite path.

## `.geom` and `.mdl`

CGeomNode tree: header `u32 16,16,0,0`, `u32` root offset from byte 16, 0x50-byte nodes, leaf DMA
packets with VIF/GIF UNPACKs. Full layout, flags, vertex conversion, UVWibble/VC wibble blocks and
what remains unexplained are in `docs/SCENE.md`. `tools/scene.py check` reads all 17 unique `.geom`
and 10 unique `.mdl` files (2,713 leaves, 270,572 vertices, 154,263 triangles, 0 vertices outside
their leaf sphere; 6,563,180 of 6,589,872 bytes covered by tree and packets).

## Fonts

`.fnc` records in `global.pak` (type QbKey of `.fnc`): `u32` size, then LZSS like the scripts' but with the window
full of spaces. The result is `NxPs2::SFont`: `i32` line height and base (1/16 pixel), at 0x0C the glyph table
offset; 256 glyph indices by Latin-1 code at 0x10; 32 button glyphs at 0x110; TEX0 at 0x130; at 0x140 the upload
packets (pixels first); at 0x15A the width of a space. A glyph is `u16 u0, v0, u1, v1`, `i16` baseline, all 1/16
texel; it is drawn at pen y + font base - glyph baseline (`SText::Draw`). Unmapped codes give glyph 0.

The disc has `text_a4`, `fontgrid_title_gh3`, `num_a7`, `num_a9` and `buttonsps2`. The `qb_b.pak` scripts also name
`text_a10` and `text_a11`, and the options menu script names `text_a5` and `text_A11_Large`; no such fonts were
found on the disc (all `.pak` files were checked, only these five `.fnc` records exist).
