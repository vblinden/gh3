# 🎸 Guitar Hero III, rebuilt in Blood

A fan port of **Guitar Hero III: Legends of Rock** (PS2, PAL, `SLES_549.62`) that runs in your browser and as
a native app. It is not an emulator: the game is rewritten in [Blood](https://blood-lang.org/), with its own
software 3D renderer, and it plays from data you extract from your own disc.

> **Bring your own disc.** This repository holds no game files: no songs, art, models or scripts. This is an
> unofficial project, not affiliated with or endorsed by the game's publisher or developers.

## What works

- Every song and difficulty, with the highway, HUD, star power and rock meter
- Career, co-op career, boss battles, the store and its unlocks, with saves
- The original menus, options, cheats, calibration and movies
- Eight venues with animated band, crowd, camera cuts and light shows

It is still a work in progress. It has not been compared side by side with PS2 footage everywhere, so expect
differences in looks and feel.

## How it's written

About 47,000 lines of Blood (not counting generated tables), plus thin C and JavaScript hosts.

- **Read, don't guess.** Rules, timings and lighting come from the disc's scripts and data, or from reading the
  PS2 executable, which still has its function names. Where something is a guess, the docs say so.
- **The original scripts run.** A small interpreter in Blood runs the game's menu and HUD scripts.
- **The rules and highway are native Blood**, ported from the game's own functions.
- **No GPU API for 3D.** Venues and characters are drawn by a software rasterizer on worker threads.
- **One core, two hosts.** SDL2 on macOS and Linux; WebAssembly, Web Workers and an audio worklet in the browser.
- **Built with an AI.** [AGENTS.md](AGENTS.md) is the guide it follows.

```
your ISO ──> tools/*.py ──> port/assets + port/web/data ──> Blood game ──┬─> native app (SDL2)
                                                                        └─> browser (WASM)
```

## Play it yourself

### 1. What you need

- Your own ISO of the PAL PS2 release (`SLES_549.62`; other releases are rejected by a checksum)
- About 4.5 GB of free disk space
- [Blood](https://blood-lang.org/) (developed with 0.0.28), installed in `~/.blood/bin`
- Python 3, `7z`, ffmpeg, `oggenc` (vorbis-tools), SDL2 and pkg-config, plus a C compiler (clang)

On macOS, with Xcode command line tools installed:

```sh
brew install p7zip ffmpeg vorbis-tools sdl2 pkg-config
```

### 2. Unpack your disc

```sh
tools/extract_all.sh "/path/to/your.iso"
```

### 3. Build the game data

This converts songs and art, so give it a while.

```sh
python3 tools/build_songs.py
python3 tools/build_art.py
python3 tools/build_stage.py
python3 tools/build_band.py
python3 tools/build_streams.py
python3 tools/build_qb.py
python3 tools/build_movies.py   # optional: the in-game videos
```

### 4. Build and run

Native (macOS; on Linux use `port/build-native-linux.sh`, which needs x86-64):

```sh
port/build-native-macos.sh
cd port && ./gh3-native
```

Browser:

```sh
port/build-web.sh
python3 -m http.server 8091 --directory port/web
```

Then open <http://127.0.0.1:8091/>.

These steps have not been tried from a clean checkout on a second machine. If one fails, please open an issue.

## Controls

| Action | Player 1 | Player 2 (co-op) |
|---|---|---|
| Frets (green to orange) | `A` `S` `D` `F` `G` | `H` `J` `K` `L` `;` |
| Strum down / up | `Space` / `Shift` | `N` / `M` |
| Star power | `X` | `P` |
| Menus | arrows, `Enter`, `Esc` | `I` `K` `J` `L`, `U`, `O` |

The native app also supports game controllers.

## Documentation

- [docs/INVENTORY.md](docs/INVENTORY.md): what is on the disc, songs, venues, counts
- [docs/FORMATS.md](docs/FORMATS.md): file formats, and which are decoded
- [docs/GAMEPLAY.md](docs/GAMEPLAY.md): single-player rules and where each came from
- [docs/HIGHWAY.md](docs/HIGHWAY.md): highway, HUD and menu drawing numbers
- [docs/SCENE.md](docs/SCENE.md): venue geometry (`.geom`, `.mdl`) and `stage.bin`
- [docs/STAGEDRAW.md](docs/STAGEDRAW.md): drawing the venue behind the highway, cameras and flags
- [docs/PERF.md](docs/PERF.md): stage raster fast paths and before/after timings
- [docs/BAND.md](docs/BAND.md): character meshes, skeletons, animations and `band.bin`
- [docs/BANDDRAW.md](docs/BANDDRAW.md): posing, arm IK and drawing a character with the rasterizer
- [docs/BANDGAME.md](docs/BANDGAME.md): placing Axel at the stage waypoint and drawing him in the game
- [docs/RASTER.md](docs/RASTER.md): the software 3D rasterizer (`port/src/raster.blood`)
- [docs/SOUND.md](docs/SOUND.md): sounds, events, buses, count-in and music tracks
- [docs/CAMPAIGN.md](docs/CAMPAIGN.md): career, store, characters and save tables from the scripts
- [docs/SCRIPT.md](docs/SCRIPT.md): the QB script interpreter decision and measurements
- [docs/HUDSCRIPT.md](docs/HUDSCRIPT.md): running the original HUD creation script and drawing its elements
- [docs/MENUSCRIPT.md](docs/MENUSCRIPT.md): running the original main menu creation script and drawing it
- [docs/OPTIONS.md](docs/OPTIONS.md): the options menu script, textures, missing fonts and preview
- [docs/MENUFLOW.md](docs/MENUFLOW.md): the script main menu in the game: phases, focus, quickplay and options
- [docs/CAREER.md](docs/CAREER.md): career flow, stars, cash, tiers and store unlocks
- [docs/STORE3D.md](docs/STORE3D.md): the 3D store shop scene, character and guitar previews
- [docs/PERSISTENCE.md](docs/PERSISTENCE.md): save file format and save/load/autosave hooks
- [docs/SETTINGSAUDIO.md](docs/SETTINGSAUDIO.md): how options take effect and the menu/store audio
- [docs/MOVIES.md](docs/MOVIES.md): PSS movies, the MJPEG/Vorbis movie assets, playback and the credits screen
- [port/CONTRACT.md](port/CONTRACT.md): how the parts of the port fit together
- [AGENTS.md](AGENTS.md): how to do the port, for the AI (or person) that continues

## For developers

`tools/verify_port.sh` runs the Blood check, the tests without cached results, and both builds (it needs the
extracted data). `tools/capture.sh` renders frames without a window.

| Tool | What it does |
|---|---|
| `tools/extract_all.sh` | Everything below that is needed to start |
| `tools/extract_wad.py` | `DATAP.HED` + `DATAP.WAD` to `expanded/` |
| `tools/pak.py` | List or extract `.pak.ps2` / `.pab.ps2` archives |
| `tools/qb.py` | Scripts and charts to readable text in `expanded/q/` |
| `tools/symbols.py` | Original function names and addresses; check them against the executable |
| `tools/disasm.py` | The executable as assembly with original names, strings and script names (needs LLVM) |
| `tools/audio_split.py` | Songs, previews, practice audio and sound effects to `.vag` |
| `tools/inventory.py` | The song table in the inventory |
| `tools/build_songs.py` | `charts.bin`, song metadata and OGG stems/sounds (decoded VAG) |
| `tools/img.py` | PS2 `.img`, `.pimg`, `.tex`, `.stex` textures and fonts |
| `tools/build_art.py` | `art.bin` (highway, HUD, menu images and fonts) |
| `tools/scene.py` | Venue `.geom` and `.mdl` geometry |
| `tools/build_stage.py` | `stage.bin`: venue geometry, textures, cameras, waypoints, song camera notes |
| `tools/chars.py` | Character `.skin`, `.ske`, `.ska` readers and checks |
| `tools/build_band.py` | `band.bin` (Axel, plus store shop, characters and guitars) |
| `tools/build_guitars.py` | Store shop scene, character variants and guitar/bass models (called by build_band) |
| `tools/build_streams.py` | Menu music OGGs, `menu.json` and `menu_audio_meta.blood` |
| `tools/build_movies.py` | PSS movies to GH3M (MJPEG) + Ogg Vorbis under `port/web/data/movies/` and movie metadata |
| `tools/band_preview.sh` | Draw the test mannequin through the character renderer |
| `tools/build_campaign.py` | `campaign_meta.blood` from the career, store and profile scripts |
| `tools/build_qb.py` | `qb.bin`: compiled QB scripts for the Blood interpreter |
| `tools/hud_preview.sh` | Run the original HUD creation script and render its elements |
| `tools/menu_preview.sh` | Run the original main menu creation script and render it |
| `tools/options_preview.sh` | Run the original options menu creation script and render it |
| `tools/check_songs.sh` | Play every chart with the bot on every difficulty, headless |

Everything extracted or generated from the disc is gitignored. Keep it that way.
