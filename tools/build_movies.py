#!/usr/bin/env python3
"""Transcode the disc's PSS movies into a shared MJPEG + Ogg Vorbis format.

Usage: build_movies.py [--only name,name] [--force] [--jobs N]

The PSS files hold MPEG-2 video (640x448, 29.97 fps) and PS2 SPU2 ADPCM audio
(SShd/SSbd, 22050 Hz or 48000 Hz stereo) in private stream 0xBD.  ffmpeg reads
the video but not the PS2 audio, so the audio stream is demuxed here and each
channel is decoded by ffmpeg's VAG decoder (the same SPU2 ADPCM).  Movies are
written as:

  port/web/data/movies/<name>.ghm   GH3M container: 320x240 MJPEG at 12 fps
  port/web/data/movies/<name>.ogg   stereo Vorbis at the source rate
  port/web/data/movies.json         manifest for the browser host
  port/src/movies_meta.blood        names and durations (committed)
  port/native/movies_meta.h         names (committed)

The generated media are game data and stay out of git (port/web/data is
gitignored).  The two metadata files are small tables and are committed, like
songs_meta.blood and campaign_meta.blood.  Existing media files are skipped
unless --force is given.

GH3M layout (little endian):
  0   char[4] "GH3M"
  4   u16 width       6  u16 height
  8   u16 fps_num    10  u16 fps_den
  12  u32 frame_count
  16  u32 flags (0)
  20  u32 offsets_offset (24)
  24  (frame_count + 1) x u32 absolute frame offsets (last = file size)
  ... concatenated baseline JPEG frames
"""
import argparse
import array
import concurrent.futures
import json
import os
import re
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISC = os.path.join(ROOT, 'disc', 'MOVIES')
OUT_DIR = os.path.join(ROOT, 'port', 'web', 'data', 'movies')
WEB_JSON = os.path.join(ROOT, 'port', 'web', 'data', 'movies.json')
BLOOD_META = os.path.join(ROOT, 'port', 'src', 'movies_meta.blood')
C_META = os.path.join(ROOT, 'port', 'native', 'movies_meta.h')

# Order matches bv_text_array in menu/menu_bonus_videos.qb.q (the 20 entries
# past CREDITS, and campaign MOVIE_ID) followed by the remaining boot movies.
# name: the movie= name in the scripts (QbKeys are case-insensitive).
WIDTH, HEIGHT, FPS_NUM, FPS_DEN = 320, 240, 12, 1
JPEG_QUALITY = '6'
OGG_QUALITY = '2'  # oggenc -q, stereo music
MOVIES = [
    ('sexpistols', 'SEXPISTO.PSS'),
    ('brettmichaels', 'BRETTMIC.PSS'),
    ('slash', 'SLASH.PSS'),
    ('tommorello', 'TOMMOREL.PSS'),
    ('intro', 'INTRO.PSS'),
    ('singleplayer_01', 'SINGL_01.PSS'),
    ('singleplayer_02', 'SINGL_02.PSS'),
    ('singleplayer_03', 'SINGL_03.PSS'),
    ('singleplayer_04', 'SINGL_04.PSS'),
    ('singleplayer_05', 'SINGL_05.PSS'),
    ('singleplayer_06', 'SINGL_06.PSS'),
    ('singleplayer_07', 'SINGL_07.PSS'),
    ('singleplayer_08', 'SINGL_08.PSS'),
    ('singleplayer_end', 'SING_END.PSS'),
    ('coop_01', 'COOP_01.PSS'),
    ('coop_02', 'COOP_02.PSS'),
    ('coop_03', 'COOP_03.PSS'),
    ('coop_04', 'COOP_04.PSS'),
    ('coop_05', 'COOP_05.PSS'),
    ('coop_06', 'COOP_06.PSS'),
    ('atvi', 'ATVI.PSS'),
    ('ro_logo', 'RO_LOGO.PSS'),
    ('ns_logo', 'NS_LOGO.PSS'),
    ('budcat', 'BUDCAT.PSS'),
    ('default', 'DEFAULT.PSS'),
]


def probe_duration_ms(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'default=nw=1:nk=1', path],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
    return int(round(float(out.strip()) * 1000.0))


def pss_audio(path):
    """The SShd/SSbd stream of a PSS as (rate, channels, interleave, [channel bodies])."""
    d = open(path, 'rb').read()
    parts, i = [], 0
    while True:
        j = d.find(b'\x00\x00\x01\xbd', i)
        if j < 0:
            break
        if j + 6 > len(d):
            break
        ln = struct.unpack_from('>H', d, j + 4)[0]
        p = d[j + 6:j + 6 + ln]
        # PES header is 6 bytes plus 11 header bytes and a 4-byte prefix
        # (ff a1 00 00); the 4073 audio bytes start at packet offset 6+17.
        if len(p) > 17:
            parts.append(p[17:])
        i = j + 6 + ln
    a = b''.join(parts)
    if a[:4] != b'SShd' or a[32:36] != b'SSbd':
        raise ValueError(f'{path}: no SShd/SSbd audio')
    codec, rate, channels, interleave = struct.unpack_from('<IIII', a, 8)
    if codec != 0x10:
        raise ValueError(f'{path}: unsupported audio codec {codec:#x}')
    size = struct.unpack_from('<I', a, 36)[0]
    body = a[40:40 + size]
    if len(body) != size:
        raise ValueError(f'{path}: short audio body {len(body)} of {size}')
    group = interleave * channels
    if channels < 1 or interleave < 2 or group == 0:
        raise ValueError(f'{path}: bad channels/interleave')
    body = body[:len(body) - len(body) % group]
    chans = []
    for c in range(channels):
        chans.append(b''.join(body[g + c * interleave:g + (c + 1) * interleave]
                              for g in range(0, len(body), group)))
    return rate, channels, interleave, chans


def vag_decode(body, rate):
    """Decode one PS2 SPU2 ADPCM channel with ffmpeg's VAG decoder."""
    hdr = bytearray(48)
    hdr[0:4] = b'VAGp'
    struct.pack_into('>I', hdr, 4, 0x20)
    struct.pack_into('>I', hdr, 12, len(body))
    struct.pack_into('>I', hdr, 16, rate)
    hdr[32:36] = b'PSSM'
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'vag', '-i', 'pipe:0',
                          '-f', 's16le', '-ac', '1', 'pipe:1'],
                         input=bytes(hdr) + body, stdout=subprocess.PIPE, check=True).stdout
    samples = array.array('h')
    samples.frombytes(pcm)
    expected = len(body) // 16 * 28
    if len(samples) != expected:
        raise ValueError(f'VAG decode gave {len(samples)} samples, expected {expected}')
    return samples


def encode_audio(path, pss):
    rate, channels, _interleave, chans = pss_audio(pss)
    decoded = [vag_decode(c, rate) for c in chans]
    n = max(len(c) for c in decoded)
    for c in decoded:
        c.extend([0] * (n - len(c)))
    inter = array.array('h', bytes(2 * n * channels))
    for c, samples in enumerate(decoded):
        inter[c::channels] = samples
    tmp = path + '.tmp'
    subprocess.run(['oggenc', '-Q', '-r', '-B', '16', '-C', str(channels),
                    '-R', str(rate), '-q', OGG_QUALITY, '-o', tmp, '-'],
                   input=inter.tobytes(), check=True)
    os.replace(tmp, path)
    return rate, channels, n


def split_mjpeg(data):
    frames, i = [], 0
    while True:
        s = data.find(b'\xff\xd8', i)
        if s < 0:
            break
        e = data.find(b'\xff\xd9', s + 2)
        if e < 0:
            break
        frames.append(data[s:e + 2])
        i = e + 2
    return frames


def encode_video(path, pss):
    cmd = ['ffmpeg', '-v', 'error', '-i', pss, '-vf',
           f'scale={WIDTH}:{HEIGHT}:flags=lanczos,fps={FPS_NUM}/{FPS_DEN}',
           '-c:v', 'mjpeg', '-q:v', JPEG_QUALITY, '-pix_fmt', 'yuvj420p',
           '-f', 'mjpeg', 'pipe:1']
    data = subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout
    frames = split_mjpeg(data)
    if not frames:
        raise ValueError(f'{pss}: no JPEG frames')
    header_len = 24 + 4 * (len(frames) + 1)
    offsets = [header_len]
    for f in frames:
        offsets.append(offsets[-1] + len(f))
    out = bytearray()
    out += struct.pack('<4sHHHHIII', b'GH3M', WIDTH, HEIGHT, FPS_NUM, FPS_DEN,
                       len(frames), 0, 24)
    out += struct.pack(f'<{len(offsets)}I', *offsets)
    for f in frames:
        out += f
    tmp = path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(out)
    os.replace(tmp, path)
    return len(frames), len(out)


def build_one(name, pss, force):
    os.makedirs(OUT_DIR, exist_ok=True)
    ghm = os.path.join(OUT_DIR, name + '.ghm')
    ogg = os.path.join(OUT_DIR, name + '.ogg')
    if force or not os.path.exists(ghm):
        nframes, nbytes = encode_video(ghm, pss)
    else:
        nframes, nbytes = None, os.path.getsize(ghm)
    if force or not os.path.exists(ogg):
        rate, channels, n = encode_audio(ogg, pss)
    else:
        rate, channels, n = None, None, os.path.getsize(ogg)
    return name, nframes, nbytes, rate, n, os.path.getsize(ogg)


def write_meta(durations):
    lines = [
        'namespace gh3.movies', '',
        '// Generated by tools/build_movies.py from the disc MOVIES/*.PSS files. Do not edit.',
        '// Order matches bv_text_array past CREDITS (and campaign.MOVIE_ID), then the',
        '// remaining boot movies. Names are the movie= strings in the scripts.', '',
        f'pub const COUNT: u32 = {len(MOVIES)}u32',
        f'pub const DURATION_MS: [u32; {len(MOVIES)}] = [',
    ]
    rows = [f'{durations[name]}u32' for name, _ in MOVIES]
    for i in range(0, len(rows), 12):
        lines.append('    ' + ', '.join(rows[i:i + 12]) + ',')
    lines.append(']')
    lines.append(f'pub const NAMES: [str; {len(MOVIES)}] = [')
    for name, _ in MOVIES:
        lines.append(f'    "{name}"')
    lines.append(']')
    lines.append('')
    with open(BLOOD_META, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    h = [
        '// Generated by tools/build_movies.py. Do not edit.',
        f'#define MOVIE_COUNT {len(MOVIES)}',
        'static const char *const MOVIE_NAMES[MOVIE_COUNT] = {',
    ]
    for name, _ in MOVIES:
        h.append(f'    "{name}",')
    h += ['};', '']
    with open(C_META, 'w') as f:
        f.write('\n'.join(h))
    with open(WEB_JSON, 'w') as f:
        json.dump([{'name': n, 'video': n + '.ghm', 'audio': n + '.ogg'} for n, _ in MOVIES],
                  f, indent=1)
        f.write('\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='', help='comma-separated movie names')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--jobs', type=int, default=4)
    args = ap.parse_args()
    wanted = [x for x in args.only.split(',') if x]
    table = MOVIES
    if wanted:
        table = [(n, f) for n, f in MOVIES if n in wanted]
        missing = set(wanted) - {n for n, _ in table}
        if missing:
            raise SystemExit(f'unknown movie(s): {", ".join(sorted(missing))}')
    durations = {}
    for name, fname in MOVIES:
        pss = os.path.join(DISC, fname)
        if not os.path.exists(pss):
            raise SystemExit(f'missing {pss}')
        durations[name] = probe_duration_ms(pss)
    total_before = sum(os.path.getsize(os.path.join(OUT_DIR, n + '.ghm'))
                       + (os.path.getsize(os.path.join(OUT_DIR, n + '.ogg'))
                          if os.path.exists(os.path.join(OUT_DIR, n + '.ogg')) else 0)
                       for n, _ in MOVIES if os.path.exists(os.path.join(OUT_DIR, n + '.ghm')))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as ex:
        futs = {ex.submit(build_one, n, os.path.join(DISC, f), args.force): n for n, f in table}
        for fut in concurrent.futures.as_completed(futs):
            name, nf, nbytes, rate, n, ogg_size = fut.result()
            print(f'movie {name}: {nf if nf is not None else "kept"} frames, '
                  f'{nbytes / 1e6:.2f} MB video, {ogg_size / 1e3:.0f} kB audio'
                  + (f' ({rate} Hz)' if rate else ''))
    write_meta(durations)
    total = sum((os.path.getsize(os.path.join(OUT_DIR, n + '.ghm')) if os.path.exists(os.path.join(OUT_DIR, n + '.ghm')) else 0)
                + (os.path.getsize(os.path.join(OUT_DIR, n + '.ogg')) if os.path.exists(os.path.join(OUT_DIR, n + '.ogg')) else 0)
                for n, _ in MOVIES)
    print(f'movies: {len(MOVIES)} titles in {os.path.relpath(OUT_DIR, ROOT)} '
          f'({total / 1e6:.1f} MB generated; {total_before / 1e6:.1f} MB before this run)')
    print(f'metadata: {os.path.relpath(BLOOD_META, ROOT)}, {os.path.relpath(C_META, ROOT)}, '
          f'{os.path.relpath(WEB_JSON, ROOT)}')


if __name__ == '__main__':
    main()
