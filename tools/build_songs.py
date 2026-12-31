#!/usr/bin/env python3
"""Build the song data of the port from the extracted disc.

  port/assets/charts.bin            all charts (layout: port/CONTRACT.md), then read back and verified
  port/src/songs_meta.blood         generated: titles, artists, career, bonus songs, count-ins
  port/web/data/audio/*.ogg         <song>_{guitar,song,rhythm,preview}.ogg, and songs.json
  port/web/data/sfx/*.ogg           SOUNDS/SFX.WAD, and sfx.json and port/src/sfx_meta.blood

Usage: build_songs.py [--songs a,b,c] [--jobs N]
--songs limits the audio that is converted. Audio files that exist are skipped;
charts and metadata are always rewritten. Needs ffmpeg (decodes) and oggenc
(vorbis-tools: encodes, libvorbis). No stem is normalised or re-levelled.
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pak
import qb
from audio_split import channels

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXP = os.path.join(ROOT, 'expanded')
DISC = os.path.join(ROOT, 'disc')
PORT = os.path.join(ROOT, 'port')
AUDIO = os.path.join(PORT, 'web/data/audio')
SFX = os.path.join(PORT, 'web/data/sfx')
DIFFICULTIES = ('easy', 'medium', 'hard', 'expert')
NO_SOUND = 0xFFFFFFFF
LAG_TESTS = {'synctest', 'synctestplaytoaudio', 'synctestaudioandvisual'}
STEMS = ('guitar', 'song', 'rhythm')  # order of the channel pairs in an IMF
QUALITY = '5'
K = pak.qbkey

# Boss battles (guitar_boss.qb.q, guitar_events.qb.q, guitar_battle.qb.q):
# kind 1 Slash, 2 Tom Morello, 3 Devil (the same order as BOSS_SONG, +1).
BOSS_KINDS = {'bossslash': 1, 'bosstom': 2, 'bossdevil': 3}
# update_battle_death_meter in guitar_boss.qb.q hardcodes the HUD end times;
# the song's scripts array carries the actual boss_battle_begin_deathlick event.
BOSS_METER_END = {'bossslash': 226504, 'bosstom': 197733, 'bossdevil': 321466}
BOSS_DEVIL_MARKER = 37  # start_devil_finish: "<song>_markers[37].time"


# ---------------------------------------------------------------- QB values

class Ref(int):
    """A name (QbKey) as a value."""


class Global(int):
    """A `$name` value."""


class Struct(dict):
    """Named items by QbKey; `flags` holds the unnamed ones."""

    def __init__(self):
        super().__init__()
        self.flags = []

    def get_(self, name, default=None):
        return self.get(K(name), default)


def value(q, kind, v):
    if kind == 'int':
        return v - (v >> 31 << 32)
    if kind == 'float':
        return struct.unpack('<f', struct.pack('<I', v))[0]
    if kind == 'name':
        return Ref(v)
    if kind == 'strptr':
        return Global(v)
    if kind == 'string':
        return q.d[v:q.d.index(b'\0', v)].decode('latin1')
    if kind == 'wstring':
        end = v
        while q.d[end:end + 2] != b'\0\0':
            end += 2
        return q.d[v:end].decode('utf-16le')
    if kind in ('pair', 'vector'):
        return struct.unpack_from(f'<{2 if kind == "pair" else 3}f', q.d, v + 4)
    if kind == 'struct':
        out = Struct()
        p = q.u(v + 4)
        while p:
            typ, key, w, following = struct.unpack_from('<4I', q.d, p)
            item = value(q, qb.STRUCT_ITEM[typ], w)
            if key:
                out[key] = item
            else:
                out.flags.append(item)
            p = following
        return out
    typ = q.u(v)
    if typ == qb.FLOATS:
        return []
    sub = qb.SECTION[typ >> 16]
    n, at = q.u(v + 4), q.u(v + 8)
    words = [at] if n == 1 else struct.unpack_from(f'<{n}I', q.d, at)
    return [value(q, sub, w) for w in words]


def globals_of(data):
    """{QbKey: value} of every non-script section of one QB file."""
    q = qb.Qb(data, qb.Names())
    out, p = {}, 28
    while p < len(q.d):
        typ, key, _file, v, _next = struct.unpack_from('<5I', q.d, p)
        kind = qb.SECTION[typ >> 16]
        if kind == 'script':
            _crc, _size, packed = struct.unpack_from('<3I', q.d, v)
            p = (v + 12 + packed + 3) & ~3
            continue
        out[key] = value(q, kind, v)
        p = p + 20 if kind in ('int', 'float', 'name', 'strptr') else q.end(kind, v)
    return out


def script_globals():
    out = {}
    for ext, _name, _keys, data in pak.read_pak(f'{EXP}/pak/qb.pak.ps2'):
        if ext == '.qb':
            out.update(globals_of(data))
    return out


# ---------------------------------------------------------------- songs

def load_songs(g):
    """One dict per song of gh3_songlist, without the lag tests."""
    props = g[K('permanent_songlist_props')]
    default_hopo = g[K('default_hammer_on_measure_scale')]
    names = {K(n): n for n in (os.path.basename(f).split('.')[0]
                               for f in os.listdir(f'{EXP}/songs'))}
    songs = []
    for key in g[K('gh3_songlist')]:
        name = names[key]
        if name in LAG_TESTS:
            continue
        p = props[key]
        # get_song_artist_text: "by" or "as made famous by", often by global name.
        made = p.get_('artist_text', '')
        for _ in range(3):
            if not isinstance(made, str):
                made = g[getattr(made, 'key', made)]
        assert isinstance(made, str), made
        songs.append({
            'artist_text': str(made), 'year': str(p.get_('year', '')),
            'index': len(songs), 'name': name, 'key': int(key),
            'title': p.get_('title', name), 'artist': p.get_('artist', ''),
            'gem_offset': p.get_('gem_offset', 0), 'input_offset': p.get_('input_offset', 0),
            'guitar_db': float(p.get_('guitar_playback_volume', 0)),
            'band_db': float(p.get_('band_playback_volume', 0)),
            'hopo': float(p.get_('hammer_on_measure_scale', default_hopo)),
            'boss': K('boss') in p,
            'tutorial': name.startswith('tutorial'),
            'rhythm_track': p.get_('rhythm_track', 0) == 1,
            'coop_notes': Ref(K('use_coop_notetracks')) in p.flags,
            'countoff': p.get_('countoff', 'sticks_normal'),  # GH_SFX_Countoff_Logic
        })
    return songs


def read_chart(name, strings):
    """The source arrays of one song, as tuples."""
    for _ext, record, _keys, data in pak.read_pak(f'{EXP}/songs/{name}.pak.ps2'):
        if record.endswith('.mid.qb.ps2'):
            g = globals_of(data)
            break
    else:
        raise SystemExit(f'{name}: no chart')

    def arr(suffix):
        return g.get(K(f'{name}_{suffix}'), [])

    def triples(suffix, label):
        flat = arr(suffix)
        if len(flat) % 3:
            raise SystemExit(f'{name}: {label} notes are not triples')
        return [tuple(flat[i:i + 3]) for i in range(0, len(flat), 3)]

    boss = BOSS_KINDS.get(name, 0)
    c = {'notes': [], 'stars': [], 'rhythm': [], 'rhythm_stars': [],
         'coop_guitar': [], 'coop_guitar_stars': [], 'coop_rhythm': [], 'coop_rhythm_stars': []}
    for d in DIFFICULTIES:
        c['notes'].append(triples(f'song_{d}', d))
        # In boss battles the phrase markers are *starbattlemode, not *star.
        c['stars'].append([tuple(x) for x in arr(f'{d}_starbattlemode' if boss else f'{d}_star')])
        c['rhythm'].append(triples(f'song_rhythm_{d}', f'rhythm_{d}'))
        c['rhythm_stars'].append([tuple(x) for x in arr(f'rhythm_{d}_starbattlemode' if boss else f'rhythm_{d}_star')])
        c['coop_guitar'].append(triples(f'song_guitarcoop_{d}', f'guitarcoop_{d}'))
        c['coop_guitar_stars'].append([tuple(x) for x in arr(f'guitarcoop_{d}_star')])
        c['coop_rhythm'].append(triples(f'song_rhythmcoop_{d}', f'rhythmcoop_{d}'))
        c['coop_rhythm_stars'].append([tuple(x) for x in arr(f'rhythmcoop_{d}_star')])
    # get_song_end_time: the last expert note of the guitar/rhythm/co-op parts. Fret bars can run on for minutes.
    ends = [flat[-3] + flat[-2] for flat in (
        arr('song_expert'), arr('song_rhythm_expert'),
        arr('song_guitarcoop_expert'), arr('song_rhythmcoop_expert')) if flat]
    c['end'] = max(ends + [2])
    c['fretbars'] = [(t,) for t in arr('fretbars')]
    c['timesig'] = [tuple(x) for x in arr('timesig')]
    c['sections'] = []
    for m in arr('markers'):
        marker = m.get_('marker')
        if isinstance(marker, Global):
            c['sections'].append((m.get_('time'), int(marker), strings[marker]))
        else:
            c['sections'].append((m.get_('time'), K(marker), marker))
    # [time note length (velocity)]; note 70 is the count-in (Drums_AutoNoteMapping).
    c['countoff'] = [(n[0], n[3] if len(n) > 3 else 100) for n in arr('drums_notes') if n[1] == 70]
    c['boss'] = boss
    if boss:
        death = -1
        for item in g.get(K(f'{name}_scripts'), []):
            for value in item.values():
                if isinstance(value, Ref) and int(value) == K('boss_battle_begin_deathlick'):
                    death = item.get_('time', -1)
        if death < 0:
            raise SystemExit(f'{name}: no boss_battle_begin_deathlick event')
        markers = arr('markers')
        devil = markers[BOSS_DEVIL_MARKER].get_('time') if boss == 3 and len(markers) > BOSS_DEVIL_MARKER else -1
        if boss == 3 and (len(markers) <= BOSS_DEVIL_MARKER or devil is None):
            raise SystemExit(f'{name}: no marker {BOSS_DEVIL_MARKER}')
        c['boss_meta'] = (death, BOSS_METER_END[name], devil)
    return c


ITEM_FORMATS = ['<iiI'] * 4 + ['<iiI'] * 4 + ['<i', '<iII']


def chart_arrays(c):
    return c['notes'] + c['stars'] + [c['fretbars'], c['timesig']]


# Optional extension after the records and blob (CONTRACT.md): rhythm and
# co-op note/star arrays for the two-player parts, found by the footer.
EXT_PARTS = (('rhythm', 'rhythm_stars'), ('coop_guitar', 'coop_guitar_stars'),
             ('coop_rhythm', 'coop_rhythm_stars'))
EXT_FMT = '<iiI'


def ext_lists(c):
    out = []
    for notes, stars in EXT_PARTS:
        for d in range(4):
            out.append([tuple(item) for item in c[notes][d]])
            out.append([tuple(item) for item in c[stars][d]])
    return out


BOSS_MAGIC = 0x42334847  # "GH3B"


def boss_block(c, base_off):
    """The appended section of a boss song: rhythm notes, battle phrases and times.
    Header 32 bytes, then 4 x 16 bytes for easy..expert (docs/CONTRACT.md)."""
    body = bytearray()
    death, meter, devil = c['boss_meta']
    block = bytearray(struct.pack('<8I', BOSS_MAGIC, c['boss'], death & 0xFFFFFFFF, meter & 0xFFFFFFFF,
                                 devil & 0xFFFFFFFF, 0, 0, 0))
    off = base_off + 96
    table = []
    for notes, stars in zip(c['rhythm'], c['rhythm_stars']):
        table.append((off, len(notes)))
        for item in notes:
            body += struct.pack('<iiI', *item)
        off += 12 * len(notes)
        table.append((off, len(stars)))
        for item in stars:
            body += struct.pack('<iiI', *item)
        off += 12 * len(stars)
    for (noff, ncount), (soff, scount) in zip(table[0::2], table[1::2]):
        block += struct.pack('<IIII', noff, ncount, soff, scount)
    if len(block) != 96:
        raise SystemExit('boss block header is not 96 bytes')
    return block + body


def write_charts(songs, charts, path):
    recs, blob, boss_blobs = [], bytearray(), []
    base = 8 + 128 * len(songs)
    for s, c in zip(songs, charts):
        flags = ((1 if s['boss'] else 0) | (2 if s['tutorial'] else 0) | (4 if s['rhythm_track'] else 0)
                 | (8 if s['coop_notes'] else 0))
        rec = bytearray(struct.pack('<IiiifffI', s['key'], c['end'], s['gem_offset'],
                                    s['input_offset'], s['guitar_db'], s['band_db'], s['hopo'], flags))
        for fmt, items in zip(ITEM_FORMATS, chart_arrays(c)):
            rec += struct.pack('<II', base + len(blob), len(items))
            for item in items:
                blob += struct.pack(fmt, *item)
        # The section items come first, their names after them.
        names = [text.encode('utf-8') for _t, _k, text in c['sections']]
        rec += struct.pack('<II', base + len(blob), len(names))
        at = base + len(blob) + 16 * len(names)
        for (time, key, _text), text in zip(c['sections'], names):
            blob += struct.pack('<iIII', time, key, at, len(text))
            at += len(text)
        blob += b''.join(names)
        blob += bytes(-len(blob) % 4)
        rec += bytes(120 - len(rec))
        if len(rec) != 120:
            raise SystemExit('record header is not 120 bytes')
        recs.append(rec)
    # Boss blocks follow the ordinary blob, aligned to 4 bytes; bytes 120..127
    # of a boss record hold its offset and GH3B magic (00*8 for other songs).
    at = base + len(blob)
    records = bytearray()
    for c in charts:
        if c.get('boss'):
            records += recs.pop(0) + struct.pack('<II', at, BOSS_MAGIC)
            block = boss_block(c, at)
            boss_blobs.append(block)
            at += len(block)
        else:
            records += recs.pop(0) + bytes(8)
    boss_blob = b''.join(boss_blobs)
    # Extension: "GH3X", u32 song count, one 192-byte directory per song
    # (3 parts x 4 difficulties x notes/stars, each an absolute offset and
    # count), then the arrays; footer: u32 offset of the extension, "GH3X".
    ext_offset = base + len(blob) + len(boss_blob)
    directory = bytearray()
    ext_data = bytearray()
    data_base = ext_offset + 8 + 192 * len(songs)
    for c in charts:
        for items in ext_lists(c):
            directory += struct.pack('<II', data_base + len(ext_data), len(items))
            for item in items:
                ext_data += struct.pack(EXT_FMT, *item)
    if len(directory) != 192 * len(songs):
        raise SystemExit('extension directory is not 192 bytes per song')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(b'GH3C' + struct.pack('<I', len(songs)) + records + blob + boss_blob)
        f.write(b'GH3X' + struct.pack('<I', len(songs)) + directory + ext_data)
        f.write(struct.pack('<I', ext_offset) + b'GH3X')


def verify_charts(songs, path, strings):
    """Read charts.bin back by the contract and compare with freshly read arrays."""
    d = open(path, 'rb').read()
    assert d[:4] == b'GH3C' and struct.unpack_from('<I', d, 4)[0] == len(songs)
    assert d[-4:] == b'GH3X'
    ext_offset, = struct.unpack_from('<I', d, len(d) - 8)
    assert d[ext_offset:ext_offset + 4] == b'GH3X' and struct.unpack_from('<I', d, ext_offset + 4)[0] == len(songs)
    items = 0
    for i, s in enumerate(songs):
        r = 8 + 128 * i
        c = read_chart(s['name'], strings)
        head = struct.unpack_from('<IiiifffI', d, r)
        assert head[:4] == (s['key'], c['end'], s['gem_offset'], s['input_offset']), s['name']
        single = lambda x: struct.unpack('<f', struct.pack('<f', x))[0]
        assert head[4:7] == (single(s['guitar_db']), single(s['band_db']), single(s['hopo'])), s['name']
        flags = (1 if s['boss'] else 0) | (2 if s['tutorial'] else 0) | (4 if s['rhythm_track'] else 0) | (8 if s['coop_notes'] else 0)
        assert head[7] == flags, s['name']
        for n, (fmt, source) in enumerate(zip(ITEM_FORMATS, chart_arrays(c))):
            off, count = struct.unpack_from('<II', d, r + 32 + 8 * n)
            size = struct.calcsize(fmt)
            got = [struct.unpack_from(fmt, d, off + size * k) for k in range(count)]
            assert got == source, f'{s["name"]}: array {n} differs'
            items += count
        for n, source in enumerate(ext_lists(c)):
            off, count = struct.unpack_from('<II', d, ext_offset + 8 + i * 192 + n * 8)
            got = [struct.unpack_from(EXT_FMT, d, off + 12 * k) for k in range(count)]
            assert got == source, f'{s["name"]}: extension array {n} differs'
            items += count
        off, count = struct.unpack_from('<II', d, r + 112)
        got = []
        for k in range(count):
            time, key, at, length = struct.unpack_from('<iIII', d, off + 16 * k)
            got.append((time, key, d[at:at + length].decode('utf-8')))
        assert got == c['sections'], f'{s["name"]}: sections differ'
        items += count
        boss_off, magic = struct.unpack_from('<II', d, r + 120)
        if c.get('boss'):
            assert magic == BOSS_MAGIC and boss_off >= 8 + 128 * len(songs), s['name']
            h = struct.unpack_from('<8I', d, boss_off)
            assert h[0] == BOSS_MAGIC and h[1] == c['boss'], s['name']
            assert (h[2], h[3], h[4]) == (c['boss_meta'][0] & 0xFFFFFFFF, c['boss_meta'][1] & 0xFFFFFFFF,
                                          c['boss_meta'][2] & 0xFFFFFFFF), s['name']
            for k in range(4):
                noff, ncount, soff, scount = struct.unpack_from('<IIII', d, boss_off + 32 + 16 * k)
                got = [struct.unpack_from('<iiI', d, noff + 12 * j) for j in range(ncount)]
                assert got == c['rhythm'][k], f'{s["name"]}: rhythm notes {k} differ'
                got = [struct.unpack_from('<iiI', d, soff + 12 * j) for j in range(scount)]
                assert got == c['rhythm_stars'][k], f'{s["name"]}: rhythm phrases {k} differ'
                items += ncount + scount
        else:
            assert boss_off == 0 and magic == 0, s['name']
    print(f'charts.bin: {len(songs)} songs, {items} items read back equal to the source arrays, {len(d)} bytes')


# ---------------------------------------------------------------- audio

def decode(vag):
    """One `MSVp`/`VAGp` channel to (rate, 16-bit samples)."""
    size, rate = struct.unpack_from('>II', vag, 12)
    # The samples are the `size` bytes from 0x30, as in any VAG file (the first block is silence).
    # The last 16 bytes of the 64-byte header are that first block.
    data = b'VAGp' + vag[4:48 + size]
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'vag', '-i', 'pipe:0', '-f', 's16le', '-ac', '1', 'pipe:1'],
                         input=data, stdout=subprocess.PIPE, check=True).stdout
    samples = array.array('h', pcm)
    if len(samples) != size // 16 * 28:
        raise SystemExit(f'ffmpeg decoded {len(samples)} samples of {size // 16 * 28}')
    return rate, samples


def encode(path, rate, chans):
    """Channels (padded with silence to the longest) to an Ogg Vorbis file."""
    n = max(len(c) for c in chans)
    out = array.array('h', bytes(2 * n * len(chans)))
    for i, c in enumerate(chans):
        out[i:len(c) * len(chans):len(chans)] = c
    tmp = path + '.tmp'
    subprocess.run(['oggenc', '-Q', '-r', '-B', '16', '-C', str(len(chans)), '-R', str(rate), '-q', QUALITY,
                    '-o', tmp, '-'], input=out.tobytes(), check=True)
    os.replace(tmp, path)


def music(name, ext, coop=''):
    key = f'{K(name + coop):08X}'
    return f'{DISC}/MUSIC/{key[0]}/{key}.{ext}'


def convert_stems(src, paths, label):
    parts = channels(open(src, 'rb').read())
    if len(parts) != 6:
        raise SystemExit(f'{label}: {len(parts)} channels')
    decoded = [decode(v) for v in parts]
    if len({r for r, _ in decoded}) != 1:
        raise SystemExit(f'{label}: channels differ in rate')
    n = max(len(s) for _, s in decoded)
    for _rate, s in decoded:
        s.frombytes(bytes(2 * (n - len(s))))
    # All three are written together, so they always share one length.
    for i, path in enumerate(paths):
        encode(path, decoded[0][0], [decoded[2 * i][1], decoded[2 * i + 1][1]])


def convert_song(name):
    imf, isf = music(name, 'IMF'), music(name, 'ISF')
    done = []
    paths = [f'{AUDIO}/{name}_{stem}.ogg' for stem in STEMS]
    if os.path.exists(imf) and not all(map(os.path.exists, paths)):
        convert_stems(imf, paths, name)
        done += STEMS
    dimf = music(name, 'IMF', '_coop')
    dpaths = [f'{AUDIO}/{name}_coop_{stem}.ogg' for stem in STEMS]
    if os.path.exists(dimf) and not all(map(os.path.exists, dpaths)):
        convert_stems(dimf, dpaths, name + '_coop')
        done += ['coop_' + s for s in STEMS]
    path = f'{AUDIO}/{name}_preview.ogg'
    if os.path.exists(isf) and not os.path.exists(path):
        decoded = [decode(v) for v in channels(open(isf, 'rb').read())]
        encode(path, decoded[0][0], [s for _, s in decoded])
        done.append('preview')
    return name, done


def stem_ms(name):
    """Length of the song stems, from the size in the channel header."""
    path = music(name, 'IMF')
    if not os.path.exists(path):
        return 0
    with open(path, 'rb') as f:
        head = f.read(64)
    size, rate = struct.unpack_from('>II', head, 12)
    return size // 16 * 28 * 1000 // rate


def write_songs_json(songs, charts):
    out = []
    for s, c in zip(songs, charts):
        stems = [x for x in STEMS + ('preview',) if os.path.exists(f'{AUDIO}/{s["name"]}_{x}.ogg')]
        entry = {'index': s['index'], 'name': s['name'], 'title': s['title'], 'artist': s['artist'],
                 'length': c['end'], 'audio_length': stem_ms(s['name']), 'stems': stems,
                 'rhythm_track': s['rhythm_track'], 'coop_notes': s['coop_notes']}
        coop_stems = [x for x in ('coop_' + y for y in STEMS)
                      if os.path.exists(f'{AUDIO}/{s["name"]}_{x}.ogg')]
        if os.path.exists(music(s['name'], 'IMF', '_coop')):
            entry['coop_audio_on_disc'] = True
            if coop_stems:
                entry['coop_stems'] = coop_stems
        out.append(entry)
    with open(f'{PORT}/web/data/songs.json', 'w') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write('\n')


# ---------------------------------------------------------------- sound effects

def sfx_headers():
    """AddSfxHeader calls of cripts/sfxheader, in order (the order of SFX.WAD)."""
    for _ext, record, _keys, data in pak.read_pak(f'{EXP}/pak/qb.pak.ps2'):
        if record.endswith('sfxheader.qb.ps2'):
            break
    else:
        raise SystemExit('no sfxheader')
    q = qb.Qb(data, qb.load_names(EXP))
    text = ' '.join(q.decompile().split())
    out = []
    for body in re.findall(r'AddSfxHeader \{(.*?)\}', text):
        f = dict(re.findall(r'(\w+) = `?([\w.\-]+)`?', body))
        out.append((f['name'], f['stereo'] == 'true', int(f['start']), int(f['length'])))
    return out


INTRO_STREAMS = (
    ('INTRO', ('party', 'dive', 'video', 'artdeco', 'prison', 'wikker', 'budokan', 'tom', 'slash')),
    ('ENCORE', ('party', 'dive', 'video', 'artdeco', 'prison', 'wikker', 'budokan')),
)


def convert_sfx(jobs):
    wad = open(f'{DISC}/SOUNDS/SFX.WAD', 'rb').read()
    headers = sfx_headers()
    used = 0

    def one(h):
        name, stereo, start, length = h
        starts = [start, start + length] if stereo else [start]
        parts = []
        for at in starts:
            if wad[at:at + 4] != b'VAGp':
                raise SystemExit(f'{name}: no sound at {at}')
            size, rate = struct.unpack_from('>II', wad, at + 12)
            parts.append((rate, size))
        path = f'{SFX}/{name.lower()}.ogg'
        if not os.path.exists(path):
            chans = [decode(wad[at:at + 64 + size])[1] for at, (_r, size) in zip(starts, parts)]
            encode(path, parts[0][0], chans)
        rate, size = parts[0]
        return name, round(max(p[1] for p in parts) // 16 * 28 / rate, 4)

    os.makedirs(SFX, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        done = list(pool.map(one, headers))
    used = sum(2 if h[1] else 1 for h in headers)
    # The intro streams of STREAMS/OTHER (guitar_gems.qb preloads one per venue,
    # encore or boss). They play once, so they go with the effects.
    streams = [(f'{kind.lower()}_{stem}', f'{DISC}/STREAMS/OTHER/{kind}/{stem.upper()}.ISF')
               for kind, stems in INTRO_STREAMS for stem in stems]

    def stream(item):
        name, src = item
        path = f'{SFX}/{name}.ogg'
        decoded = [decode(v) for v in channels(open(src, 'rb').read())]
        if len(decoded) != 2 or decoded[0][0] != decoded[1][0]:
            raise SystemExit(f'{src}: not a stereo stream')
        if not os.path.exists(path):
            encode(path, decoded[0][0], [s for _, s in decoded])
        return name, round(len(decoded[0][1]) / decoded[0][0], 4)

    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        done += list(pool.map(stream, streams))
    total = len(re.findall(rb'VAGp', wad))
    if used != total or len({n.lower() for n, _ in done}) != len(done):
        raise SystemExit(f'SFX.WAD: {used} of {total} sounds named, or names repeat')
    with open(f'{PORT}/web/data/sfx.json', 'w') as f:
        json.dump([{'index': i, 'name': n.lower(), 'duration': t} for i, (n, t) in enumerate(done)], f, indent=1)
        f.write('\n')
    lines = ['namespace gh3.sfx', '',
             '// Generated by tools/build_songs.py. Do not edit.',
             '// One constant per sound of SOUNDS/SFX.WAD: its index in web/data/sfx.json.', '',
             f'pub const COUNT: u32 = {len(done)}u32']
    for i, (n, _t) in enumerate(done):
        lines.append(f'pub const {re.sub(r"[^A-Z0-9]", "_", n.upper())}: u32 = {i}u32')
    lines += ['', f'const NAMES: [str; {len(done)}] = [']
    lines += [f'    "{n.lower()}"' for n, _ in done]
    lines += [']', '', '/// File name without `.ogg`.', 'pub fn name(i: u32) -> str {', '    NAMES[i.to_u64()]', '}']
    os.makedirs(f'{PORT}/src', exist_ok=True)
    with open(f'{PORT}/src/sfx_meta.blood', 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'sfx: {len(done)} sounds from {total} VAG streams')
    return {K(n): i for i, (n, _t) in enumerate(done)}


# ---------------------------------------------------------------- songs_meta.blood

def quote(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('$', '$$') + '"'


def write_meta(songs, charts, g, sfx):
    index = {s['key']: s['index'] for s in songs}
    n = len(songs)
    lines = ['namespace gh3.songs', '',
             '// Generated by tools/build_songs.py from the scripts and charts. Do not edit.',
             '// A song index is its record in charts.bin.', '',
             f'pub const COUNT: u32 = {n}u32',
             f'pub const NO_SOUND: u32 = {NO_SOUND}u32']

    def const(name, typ, values):
        lines.append(f'const {name}: [{typ}; {len(values)}] = [')
        if typ == 'str':
            lines.extend(f'    {quote(v)}' for v in values)
        else:
            row = [f'{v}{typ}' for v in values]
            lines.extend('    ' + ', '.join(row[i:i + 12]) + ',' for i in range(0, len(row), 12))
        lines.append(']')

    def fn(name, args, typ, body, doc=None):
        if doc:
            lines.append(f'/// {doc}')
        lines.extend([f'pub fn {name}({args}) -> {typ} {{', f'    {body}', '}'])

    const('NAMES', 'str', [s['name'] for s in songs])
    const('TITLES', 'str', [s['title'] for s in songs])
    const('ARTISTS', 'str', [s['artist'] for s in songs])
    const('ARTIST_TEXTS', 'str', [s['artist_text'] for s in songs])
    const('YEARS', 'str', [s['year'] for s in songs])
    fn('artist_text', 'i: u32', 'str', 'ARTIST_TEXTS[i.to_u64()]')
    fn('year', 'i: u32', 'str', 'YEARS[i.to_u64()]')
    fn('name', 'i: u32', 'str', 'NAMES[i.to_u64()]', 'File stem of the audio.')
    fn('title', 'i: u32', 'str', 'TITLES[i.to_u64()]')
    fn('artist', 'i: u32', 'str', 'ARTISTS[i.to_u64()]')

    # Count-in: drum note 70 of the chart; velocity picks the sound (GH_SFX_Countoff_Logic).
    countoffs = sorted({s['countoff'].lower() for s in songs})
    event_sfx, event_vol = [], []
    for c in countoffs:
        for level in ('soft', 'med', 'hard'):
            box = g[K(f'countoff_sfx_{c}_{level}_container')]
            sound1 = box.get_('sounds').get_('sound1')
            sound = sound1.flags[0]
            vals = sound1.get_('randomvol').get_('vals')
            event_vol.append(round(sum(vals) / len(vals)))
            event_sfx.append(sfx.get(int(sound), NO_SOUND))  # not every sample is in the PS2 SFX.WAD
    starts, times, levels = [], [], []
    for chart in charts:
        starts.append(len(times))
        for t, velocity in chart['countoff']:
            times.append(t)
            levels.append(2 if velocity > 99 else 1 if velocity > 74 else 0)
    starts.append(len(times))
    lines.append('')
    const('COUNTOFF_SFX', 'u32', event_sfx)
    const('COUNTOFF_VOLUME', 'u32', event_vol)
    const('COUNTOFF_KIND', 'u32', [countoffs.index(s['countoff'].lower()) for s in songs])
    const('COUNTOFF_START', 'u32', starts)
    const('COUNTOFF_TIMES', 'i32', times)
    const('COUNTOFF_LEVELS', 'u32', levels)
    fn('countoff_count', 'i: u32', 'u32', 'COUNTOFF_START[i.to_u64() + 1u64] - COUNTOFF_START[i.to_u64()]',
       'Count-in clicks in the chart. Some songs have none.')
    fn('countoff_time', 'i: u32, k: u32', 'i32', 'COUNTOFF_TIMES[(COUNTOFF_START[i.to_u64()] + k).to_u64()]',
       'Song time of click k, ms.')
    fn('countoff_sfx', 'i: u32, k: u32', 'u32',
       'COUNTOFF_SFX[(COUNTOFF_KIND[i.to_u64()] * 3u32 + COUNTOFF_LEVELS[(COUNTOFF_START[i.to_u64()] + k).to_u64()]).to_u64()]',
       'Sound of click k, an index of gh3.sfx, or NO_SOUND (the PS2 SFX.WAD has no sample for it).')
    fn('countoff_volume', 'i: u32, k: u32', 'u32',
       'COUNTOFF_VOLUME[(COUNTOFF_KIND[i.to_u64()] * 3u32 + COUNTOFF_LEVELS[(COUNTOFF_START[i.to_u64()] + k).to_u64()]).to_u64()]',
       'Volume of click k in percent: the middle of the original\'s random range.')

    const('RHYTHM_TRACK', 'u32', [1 if s['rhythm_track'] else 0 for s in songs])
    const('COOP_NOTES', 'u32', [1 if s['coop_notes'] else 0 for s in songs])
    fn('rhythm_track', 'i: u32', 'bool', 'RHYTHM_TRACK[i.to_u64()] != 0u32',
       'Song has a playable rhythm/bass track (songlist use rhythm_track).')
    fn('coop_notes', 'i: u32', 'bool', 'COOP_NOTES[i.to_u64()] != 0u32',
       'Co-op uses the _coop / guitarcoop_ / rhythmcoop_ files (use_coop_notetracks).')
    kinds = [c.get('boss', 0) for c in charts]
    deaths = [c['boss_meta'][0] if c.get('boss') else -1 for c in charts]
    meters = [c['boss_meta'][1] if c.get('boss') else -1 for c in charts]
    devils = [c['boss_meta'][2] if c.get('boss') else -1 for c in charts]
    lines.append('')
    const('BOSS_KIND', 'u32', kinds)
    const('BOSS_DEATH_TIME', 'i32', deaths)
    const('BOSS_METER_END', 'i32', meters)
    const('BOSS_DEVIL_START', 'i32', devils)
    fn('boss_kind', 'i: u32', 'u32', 'BOSS_KIND[i.to_u64()]',
       '0 not a boss song, 1 bossslash, 2 bosstom, 3 bossdevil (guitar_boss.qb.q order).')
    fn('boss_death_time', 'i: u32', 'i32', 'BOSS_DEATH_TIME[i.to_u64()]',
       'The boss_battle_begin_deathlick event time in the song scripts array, ms (-1 if none).')
    fn('boss_meter_end', 'i: u32', 'i32', 'BOSS_METER_END[i.to_u64()]',
       'The HUD death-meter end time hardcoded in update_battle_death_meter, ms.')
    fn('boss_devil_start', 'i: u32', 'i32', 'BOSS_DEVIL_START[i.to_u64()]',
       'bossdevil marker 37 time, start_devil_finish restart point, ms (-1 if none).')

    career = g[K('gh3_career_songs')]
    venues = {}
    for v in g.values():  # LevelZoneArray entries: load_z_x = {zone name title}
        if isinstance(v, Struct):
            for key, item in v.items():
                if isinstance(item, Struct) and K('zone') in item and K('title') in item and K('name') in item:
                    venues[key] = (item.get_('name'), item.get_('title'))
    tiers = [career.get_(f'tier{i}') for i in range(1, career.get_('num_tiers') + 1)]
    tier_songs, tier_starts = [], []
    for t in tiers:
        tier_starts.append(len(tier_songs))
        tier_songs += [index[k] for k in t.get_('songs')]
    tier_starts.append(len(tier_songs))
    bonus = [index[k] for k in g[K('gh3_bonus_songs')].get_('tier1').get_('songs')]
    lines += ['', f'pub const TIER_COUNT: u32 = {len(tiers)}u32', f'pub const BONUS_COUNT: u32 = {len(bonus)}u32']
    const('TIER_TITLES', 'str', [t.get_('title') for t in tiers])
    const('TIER_ZONES', 'str', [venues[t.get_('level')][0] for t in tiers])
    const('TIER_VENUES', 'str', [venues[t.get_('level')][1] for t in tiers])
    const('TIER_START', 'u32', tier_starts)
    const('TIER_SONGS', 'u32', tier_songs)
    const('TIER_ENCORE', 'u32', [int(Ref(K('encorep1')) in t.flags) for t in tiers])
    const('TIER_BOSS', 'u32', [int(Ref(K('boss')) in t.flags) for t in tiers])
    const('BONUS', 'u32', bonus)
    fn('tier_title', 't: u32', 'str', 'TIER_TITLES[t.to_u64()]', 'Career tiers, single player.')
    fn('tier_zone', 't: u32', 'str', 'TIER_ZONES[t.to_u64()]')
    fn('tier_venue', 't: u32', 'str', 'TIER_VENUES[t.to_u64()]')
    fn('tier_song_count', 't: u32', 'u32', 'TIER_START[t.to_u64() + 1u64] - TIER_START[t.to_u64()]')
    fn('tier_song', 't: u32, k: u32', 'u32', 'TIER_SONGS[(TIER_START[t.to_u64()] + k).to_u64()]')
    fn('tier_has_encore', 't: u32', 'bool', 'TIER_ENCORE[t.to_u64()] == 1u32', 'The last song is the encore.')
    fn('tier_has_boss', 't: u32', 'bool', 'TIER_BOSS[t.to_u64()] == 1u32')
    fn('bonus_song', 'k: u32', 'u32', 'BONUS[k.to_u64()]', 'The songs of the store.')
    with open(f'{PORT}/src/songs_meta.blood', 'w') as f:
        f.write('\n'.join(lines) + '\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--songs', help='comma separated song names (audio only)')
    ap.add_argument('--jobs', type=int, default=6)
    args = ap.parse_args()

    g = script_globals()
    songs = load_songs(g)
    wanted = args.songs.lower().split(',') if args.songs else [s['name'] for s in songs]
    unknown = set(wanted) - {s['name'] for s in songs}
    if unknown:
        raise SystemExit(f'unknown songs: {", ".join(sorted(unknown))}')
    strings = {k: v for k, v in g.items() if isinstance(v, str)}
    charts = [read_chart(s['name'], strings) for s in songs]
    path = f'{PORT}/assets/charts.bin'
    write_charts(songs, charts, path)
    verify_charts(songs, path, strings)

    sfx = convert_sfx(args.jobs)
    write_meta(songs, charts, g, sfx)

    os.makedirs(AUDIO, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        futures = [pool.submit(convert_song, n) for n in wanted]
        for i, f in enumerate(concurrent.futures.as_completed(futures), 1):
            name, done = f.result()
            print(f'audio {i}/{len(wanted)} {name}: {" ".join(done) or "up to date or none"}', flush=True)
    write_songs_json(songs, charts)
    print('done')


if __name__ == '__main__':
    main()
