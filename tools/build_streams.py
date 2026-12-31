#!/usr/bin/env python3
"""Build the menu music streams and the menu sound event table.

Reads the disc:
  disc/STREAMS/OTHER/MENMUSIC/*.ISF   Menu_Music_Array streams (22050 Hz stereo)
  expanded/q/pak/qb.pak.ps2           global sound events (ui_sfx_* and friends)
  expanded/pak/sfxheader              AddSfxHeader order (same indices as gh3.sfx)
and writes:
  port/web/data/menu/<name>.ogg       converted menu music tracks
  port/web/data/menu.json             track manifest for both hosts
  port/src/menu_audio_meta.blood      event choices + track list (committed)

Menu streams are skipped when the OGG already exists (delete it to rebuild).
Needs ffmpeg and oggenc, like build_songs.py.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_songs as bs
from audio_split import channels
from build_songs import K, Ref, Struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISC = os.path.join(ROOT, 'disc')
PORT = os.path.join(ROOT, 'port')
MENU = os.path.join(PORT, 'web/data/menu')

# Menu_Music_Array (game/audio/global_sound_logic.qb.q), in array order.
MENU_TRACKS = [
    ('menpaint', 'MENPAINT', 'Menu_Music_Stones'),
    ('menbulls', 'MENBULLS', 'Menu_Music_Rage'),
    ('menjungl', 'MENJUNGL', 'Menu_Music_GNR'),
    ('menfrget', 'MENFRGET', 'Menu_Music_BeforeIForget'),
    ('menevenf', 'MENEVENF', 'Menu_Music_EvenFlow'),
    ('menmonst', 'MENMONST', 'Menu_Music_Monsters'),
]

# The sound events the menus, store and options screens use. Each maps to the
# global sound event container/struct in game/audio/global_sound_events.qb.q.
MENU_EVENTS = [
    'ui_sfx_scroll',
    'ui_sfx_scroll_add',
    'ui_sfx_select',
    'Generic_menu_back_SFX',
    'Cash_Sound',
    'Checkbox_SFX',
    'CheckBox_Check_SFX',
    'ui_sfx_bandvol',
    'ui_sfx_guitvol',
    'ui_sfx_crowdvol',
    'Box_Check_SFX',
]


def encode_menu(name, src):
    """Decode one ISF (2 interleaved 128 KiB blocks) and write a stereo OGG."""
    d = open(src, 'rb').read()
    parts = channels(d)
    if len(parts) != 2:
        raise SystemExit(f'{name}: expected stereo, got {len(parts)} channels')
    decoded = [bs.decode(v) for v in parts]
    rates = {r for r, _ in decoded}
    if len(rates) != 1:
        raise SystemExit(f'{name}: channel rates differ')
    n = max(len(s) for _, s in decoded)
    for _rate, s in decoded:
        s.frombytes(bytes(2 * (n - len(s))))
    path = os.path.join(MENU, name + '.ogg')
    os.makedirs(MENU, exist_ok=True)
    if not os.path.exists(path):
        bs.encode(path, decoded[0][0], [decoded[0][1], decoded[1][1]])
        print(f'menu music: {name}.ogg ({n * 1000 // decoded[0][0] / 1000:.1f} s, {decoded[0][0]} Hz)')
    return path


def num(v, default=0.0):
    if isinstance(v, (int, float)):
        return float(v)
    return default


def bus_db(default_buss, default_buss_set):
    """master dB + bus dB for a bus name (keys of $Default_BussSet)."""
    master = default_buss_set.get(K('master'))
    mvol = num(master.get_('vol'), -2.5) if isinstance(master, Struct) else -2.5
    key = int(default_buss) if isinstance(default_buss, (int, Ref)) else 0
    bus = default_buss_set.get(key)
    bvol = num(bus.get_('vol'), 0.0) if isinstance(bus, Struct) else 0.0
    return mvol + bvol


def sound_events():
    g = bs.script_globals()
    headers = bs.sfx_headers()
    # sfx_meta / sfx.json indices: AddSfxHeader order, names lower-cased.
    sfx = {K(n.lower()): i for i, (n, _stereo, _start, _length) in enumerate(headers)}
    default_buss_set = g[K('Default_BussSet')]
    keys, starts, choice_sfx, choice_vol, choice_db10 = [], [0], [], [], []

    def add_event(name, sfx_idx, vol, db):
        choice_sfx.append(sfx_idx)
        # Event volumes are percentages; keep one decimal place in tenths of dB.
        choice_vol.append(int(round(vol)))
        choice_db10.append(int(round(db * 10)))

    for name in MENU_EVENTS:
        container = g.get(K(name + '_container'))
        st = g.get(K(name + '_struct'))
        if not isinstance(container, Struct) or not isinstance(st, Struct):
            raise SystemExit(f'missing sound event {name}')
        sounds = container.get_('sounds')
        if not isinstance(sounds, Struct) or not sounds:
            raise SystemExit(f'{name}: no sounds')
        db = bus_db(st.get_('default_buss'), default_buss_set)
        keys.append(K(name))
        # Sound1, Sound2, ... order; anything else keeps insertion order.
        ordered = []
        for i in range(1, 33):
            k = K(f'Sound{i}')
            if k in sounds:
                ordered.append((k, sounds[k]))
        for k, v in sounds.items():
            if all(k != kk for kk, _ in ordered):
                ordered.append((k, v))
        if not ordered:
            raise SystemExit(f'{name}: sounds is empty')
        for _k, entry in ordered:
            if not isinstance(entry, Struct) or not entry.flags:
                raise SystemExit(f'{name}: bad sound entry {entry}')
            fid = int(entry.flags[0])
            if fid not in sfx:
                raise SystemExit(f'{name}: sound 0x{fid:08x} not in SFX.WAD')
            add_event(name, sfx[fid], num(entry.get_('vol'), 100.0), db)
        starts.append(len(choice_sfx))
    # start[0] is 0 and starts holds the end of each event after the first.
    return keys, starts, choice_sfx, choice_vol, choice_db10


def write_manifest():
    out = []
    for i, (name, file, title) in enumerate(MENU_TRACKS):
        out.append({'index': i, 'name': name, 'file': f'menu/{name}.ogg', 'title': title})
    with open(os.path.join(PORT, 'web/data/menu.json'), 'w') as f:
        json.dump(out, f, indent=1)
        f.write('\n')


def write_meta(keys, starts, choice_sfx, choice_vol, choice_db10):
    lines = [
        'namespace gh3.menu_sfx', '',
        '// Generated by tools/build_streams.py from the disc scripts. Do not edit.',
        '// Sound events used by the menu/options/store screens and the menu music',
        '// stream list (Menu_Music_Array). Values are indices in gh3.sfx.', '',
        f'pub const EVENT_COUNT: u32 = {len(keys)}u32',
        f'pub const CHOICE_COUNT: u32 = {len(choice_sfx)}u32',
        '',
    ]

    def arr(name, typ, vals):
        lines.append(f'pub const {name}: [{typ}; {len(vals)}] = [')
        rows = [f'{v}{typ}' for v in vals]
        for i in range(0, len(rows), 12):
            lines.append('    ' + ', '.join(rows[i:i + 12]) + ',')
        lines.append(']')

    arr('EVENT_KEYS', 'u32', keys)
    arr('EVENT_START', 'u32', starts)
    arr('CHOICE_SFX', 'u32', choice_sfx)
    arr('CHOICE_VOL', 'u32', choice_vol)
    arr('CHOICE_DB10', 'i32', choice_db10)
    lines += ['', f'pub const MENU_TRACK_COUNT: u32 = {len(MENU_TRACKS)}u32',
              'pub const MENU_TRACKS: [str; ' + str(len(MENU_TRACKS)) + '] = [']
    lines += [f'    "{name}"' for name, _file, _title in MENU_TRACKS]
    lines += [']', 'pub const MENU_TRACK_FILES: [str; ' + str(len(MENU_TRACKS)) + '] = [']
    lines += [f'    "{file}"' for _name, file, _title in MENU_TRACKS]
    lines += [']', 'pub const MENU_TRACK_TITLES: [str; ' + str(len(MENU_TRACKS)) + '] = [']
    lines += [f'    "{title}"' for _name, _file, title in MENU_TRACKS]
    lines += [']', '']
    path = os.path.join(PORT, 'src/menu_audio_meta.blood')
    with open(path, 'w') as f:
        f.write('\n'.join(lines))


def main():
    os.makedirs(MENU, exist_ok=True)
    for name, _file, _title in MENU_TRACKS:
        src = os.path.join(DISC, 'STREAMS/OTHER/MENMUSIC', _file + '.ISF')
        if not os.path.exists(src):
            raise SystemExit(f'missing stream {src}')
        encode_menu(name, src)
    write_manifest()
    keys, starts, choice_sfx, choice_vol, choice_db10 = sound_events()
    write_meta(keys, starts, choice_sfx, choice_vol, choice_db10)
    print(f'streams: {len(MENU_TRACKS)} menu tracks, {len(keys)} sound events ('
          f'{len(choice_sfx)} choices)')


if __name__ == '__main__':
    main()
