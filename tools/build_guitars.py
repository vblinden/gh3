#!/usr/bin/env python3
"""Pack the store's 3D data into the band.bin store section (docs/STORE3D.md).

Called by tools/build_band.py after the main Axel character blob:
- z_soundcheck as a one-venue stage-format blob (the store background),
- every guitarist the store / curve / outfit / style screens show (one GH3B blob each),
- every musician_instrument mesh (one GH3B blob each, skinned to gh3_guitar.ske),
- the store index tables and generated constants (port/src/store_meta.blood).

This module is not a standalone tool: run `python3 tools/build_band.py`.
"""
import glob
import os
import re
import struct

import build_stage as bs
import chars
import img
import pak
import scene

HEADER, BONE, MESH, VERTEX, TEXTURE, CLIP, TRACK, KEY, IK = 64, 36, 20, 32, 16, 32, 16, 8, 28
STORE_MAGIC = 0x44334847  # "GH3D"
STORE_VERSION = 1
STORE_HEADER = 48
STORE_CHAR = 40
STORE_GUITAR = 32
STORE_CHAR_COUNT = 76
STORE_GUITAR_COUNT = 112
STORE_LIGHT_SIZE = 32
GAME_MAGIC = 0x47334847  # "GH3G"
GAME_VERSION = 1
GAME_HEADER = 32
GAME_RECORD = 32

BASE_PROFILES = ('Axel', 'Casey', 'Izzy', 'Judy', 'Johnny', 'Lars', 'Midori', 'Xavier')
SECRET_PROFILES = ('Slash', 'Morello', 'Satan', 'Fowlvis', 'Robot')


def align4(n):
    return (n + 3) & ~3


def align16(n):
    return (n + 15) & ~15


_SKA_CACHE = {}
_TABLE_CACHE = {}


def standard_keys_cached(anims):
    if anims not in _TABLE_CACHE:
        _TABLE_CACHE[anims] = chars.standard_keys(anims)
    return _TABLE_CACHE[anims]


def read_ska_cached(path, tables):
    if path not in _SKA_CACHE:
        _SKA_CACHE[path] = chars.read_ska(open(path, 'rb').read(), tables)
    return _SKA_CACHE[path]


def rotation_key(frame, q):
    xyz = [-round(c * 32768) for c in q[:3]]
    chars.need(all(-32768 <= c <= 32767 for c in xyz), 'rotation out of range')
    return struct.pack('<H3h', frame, *xyz)


def translation_key(frame, t):
    return struct.pack('<H3h', frame, *(round(c * 256) for c in t))


def pack_vertex(v):
    position, normal, uv, skin, colour = v
    shade = [round(c * 127) for c in normal] + [1] if normal else [c - 256 if c > 127 else c for c in colour] + [0]
    bones = [b for b, _ in skin] + [0] * (4 - len(skin))
    weights = [w for _, w in skin] + [0] * (4 - len(skin))
    return struct.pack('<3f2f4b4B4B', *position, *uv, *shade, *bones, *weights)


def load(expanded, rel):
    with open(os.path.join(expanded, rel), 'rb') as f:
        return f.read()


def pack_blob(expanded, skin_rel, tex_rel, skel_rel, clips, iks=()):
    """One standalone GH3B blob with offsets relative to its own start.

    clips: [(file_rel, kind)] (BODY=0); iks: [(upper, fore, palm, target, ax, ay, az, cos_open, cos_closed)].
    """
    ske = chars.read_ske(load(expanded, skel_rel))
    raw_meshes = chars.read_skin_full(load(expanded, skin_rel))
    decoded = img.decode_tex(load(expanded, tex_rel))
    images = {(i.name, i.channel): i for i in decoded}
    by_name = {i.name: i for i in decoded}
    if any(key == 0 for key, _ch, _v, _t in raw_meshes):
        # A skin mesh with an empty material (key 0): draw it with a white 1x1 texture.
        class White:
            name = 0
            channel = 0
            width = 1
            height = 1
            rgba = b'\xff\xff\xff\xff'
        images[(0, 0)] = White()
        by_name[0] = White()
    # A mesh that only repeats earlier triangles is a second material pass (the
    # guitars' shine). Its blend mode is not decoded, and drawn opaque it fights
    # the first pass for depth, so leave it out.
    seen, kept = set(), []
    for key, ch, verts, tris in raw_meshes:
        faces = {frozenset(tuple(round(x, 3) for x in verts[i][0]) for i in t) for t in tris}
        # Cut-out decals also lie on earlier triangles; those stay.
        im = images.get((key, ch)) or by_name.get(key)
        opaque = im is not None and min(im.rgba[3::4]) >= 128
        if not faces or not (opaque and faces <= seen):
            kept.append((key, ch, verts, tris))
        seen |= faces
    raw_meshes = kept
    used = sorted({(key, ch) for key, ch, _v, _t in raw_meshes})
    def pick(key, ch):
        if (key, ch) in images:
            return images[(key, ch)]
        if key in by_name:
            return by_name[key]
        raise ValueError(f'{skin_rel}: a material has no texture ({key:#x}/{ch:#x})')
    meshes = [(key, ch, v, t) for key, ch, v, t in raw_meshes]
    chars.need(all(pick(k, c) is not None for k, c in used), f'{skin_rel}: a material has no texture')
    tables = standard_keys_cached(os.path.join(expanded, 'anims'))

    data = bytearray(HEADER)

    def reserve(size):
        data.extend(bytes(-len(data) % 4))
        at = len(data)
        data.extend(bytes(size))
        return at

    def append(chunk):
        at = reserve(len(chunk))
        data[at:at + len(chunk)] = chunk
        return at

    bones_at = append(b''.join(
        struct.pack('<Ii3f4f', key, parent, *t, *chars.conj(q))
        for key, parent, t, q in zip(ske.names, ske.parents, ske.translations, ske.rotations)))

    meshes_at = reserve(MESH * len(meshes))
    for i, (key, ch, verts, tris) in enumerate(meshes):
        chars.need(len(verts) < 65536 and all(b < len(ske.names) for v in verts for b, _ in v[3]), 'mesh range')
        vat = append(b''.join(map(pack_vertex, verts)))
        tat = append(b''.join(struct.pack('<3H', *t) for t in tris))
        struct.pack_into('<5I', data, meshes_at + MESH * i, used.index((key, ch)), vat, len(verts), tat, len(tris))

    textures_at = reserve(TEXTURE * len(used))
    for i, (key, ch) in enumerate(used):
        im = pick(key, ch)
        struct.pack_into('<IHHII', data, textures_at + TEXTURE * i, key, im.width, im.height, append(im.rgba), 0)

    clips_at = reserve(CLIP * len(clips))
    for i, (rel, kind) in enumerate(clips):
        a = read_ska_cached(os.path.join(expanded, rel), tables)
        chars.need(a.bones == len(ske.names), f'{rel}: clip made for another skeleton ({a.bones} != {len(ske.names)})')
        chars.need(a.difference == (kind in (1, 2)), f'{rel}: clip kind')
        tracks = [b for b in range(a.bones) if a.animated[b] and (a.rotations[b] or a.translations[b])]
        tracks_at = reserve(TRACK * len(tracks))
        for n, bone in enumerate(tracks):
            r, t = a.rotations[bone], a.translations[bone]
            rat = append(b''.join(rotation_key(*k) for k in r))
            tat = append(b''.join(translation_key(*k) for k in t))
            struct.pack_into('<4H2I', data, tracks_at + TRACK * n, bone, 0, len(r), len(t), rat, tat)
        struct.pack_into('<IIfIIIII', data, clips_at + CLIP * i, pak.qbkey(os.path.basename(rel)), kind, a.duration,
                         (1 if a.relative or a.difference else 0) | (2 if a.difference else 0),
                         len(tracks), tracks_at, 0, 0)

    ik_at = append(b''.join(struct.pack('<4H5f', *chain) for chain in iks))
    struct.pack_into('<4s12I', data, 0, b'GH3B', 1, len(ske.names), len(meshes), len(used), len(clips), len(iks),
                     bones_at, meshes_at, textures_at, clips_at, ik_at, len(data))
    return bytes(data)


# ---------------------------------------------------------------- content

# ---------------------------------------------------------------- gameplay rigs


def _clip_name_stem(name):
    return name.lower()


def read_clip(expanded, name, bones, difference):
    """First .ska with this name that decodes, fits the skeleton and matches the kind."""
    hits = sorted(glob.glob(os.path.join(expanded, 'anims/band/guitarist/**',
                                        f'{_clip_name_stem(name)}.ska.ps2'), recursive=True))
    hits.sort(key=lambda p: (0 if os.sep + 'frontend' + os.sep in p else 1, p))
    tables = standard_keys_cached(os.path.join(expanded, 'anims'))
    for path in hits:
        a = read_ska_cached(path, tables)
        if a.bones == bones and a.difference == difference:
            return os.path.relpath(path, expanded), a
    raise ValueError(f'no clip {name} for {bones} bones (difference={difference}, {len(hits)} files)')


def _brace_block(text, open_index):
    depth = 0
    for j in range(open_index, len(text)):
        if text[j] == '{':
            depth += 1
        elif text[j] == '}':
            depth -= 1
            if depth == 0:
                return text[open_index:j + 1]
    raise ValueError('unbalanced block in animation data')


def _named_block(text, name, error):
    m = re.search(r'(?<![A-Za-z0-9_])' + re.escape(name) + r'\s*=\s*\{', text, re.I)
    if not m:
        raise ValueError(f'no block {name} ({error})')
    return _brace_block(text, text.index('{', m.start()))


def _first_clip(block, key, error):
    m = re.search(r'(?<![A-Za-z0-9_])' + key + r'\s*=\s*(\[[^\]]*\]|[A-Za-z0-9_]+)', block, re.I | re.S)
    if not m:
        raise ValueError(f'no {key} array ({error})')
    words = re.findall(r'[A-Za-z0-9_]+', m.group(1))
    chars.need(words, f'empty {key} array ({error})')
    return words[0]


def gameplay_clip_names(expanded, anim_set, strum_anims, finger_anims):
    """Idle slow/med/fast, medium strum and bar-1 chord named by the profile's data."""
    text = None
    for path in sorted(glob.glob(os.path.join(expanded, 'q/pak/qb/cripts/guitar/guitar_animation_data_*.qb.q'))):
        candidate = open(path).read()
        if re.search(r'^' + re.escape(anim_set) + r'\s*=\s*\{', candidate, re.I | re.M):
            text = candidate
            break
    chars.need(text is not None, f'no animation data for {anim_set}')
    stance = _named_block(text, 'Stance_A', anim_set)
    idle = _named_block(stance, 'idle', anim_set)
    quality = None
    for q in ('good', 'normal', 'bad'):
        try:
            quality = _named_block(idle, q, anim_set)
            break
        except ValueError:
            pass
    chars.need(quality is not None, f'no idle quality for {anim_set}')
    slow = _first_clip(quality, 'slow', anim_set)
    med = _first_clip(quality, 'med', anim_set)
    fast = _first_clip(quality, 'fast', anim_set)
    strums = _named_block(text, strum_anims + '_Strums', anim_set)
    mm = re.search(r'(?<![A-Za-z0-9_])med\s*=\s*\[(.*?)\]', strums, re.I | re.S)
    chars.need(mm is not None, f'no med strum for {anim_set}')
    strum = re.findall(r'[A-Za-z0-9_]+', mm.group(1))[0]
    fingers = _named_block(text, finger_anims, anim_set)
    mm = re.search(r'(?<![A-Za-z0-9_])green_red_yellow\s*=\s*([A-Za-z0-9_]+)', fingers)
    chars.need(mm is not None, f'no chord table entry for {anim_set}')
    chord = mm.group(1)
    return slow, med, fast, strum, chord


def gameplay_intro_names(anim_set, expanded):
    """The medium-tempo clips of the profile's `intro` stance (play_intro_anims)."""
    for path in sorted(glob.glob(os.path.join(expanded, 'q/pak/qb/cripts/guitar/guitar_animation_data_*.qb.q'))):
        text = open(path).read()
        if not re.search(r'^' + re.escape(anim_set) + r'\s*=\s*\{', text, re.I | re.M):
            continue
        try:
            idle = _named_block(_named_block(text, 'intro', anim_set), 'idle', anim_set)
        except ValueError:
            return []
        m = re.search(r'(?<![A-Za-z0-9_])med\s*=\s*\[([^\]]*)\]', idle, re.I)
        return re.findall(r'[A-Za-z0-9_]+', m.group(1)) if m else []
    return []


def ik_chains_block(path, block_name, names):
    """IK chains of the named profile ik_params block (Hero_Ik_params, Satan_IK_Params)."""
    text = open(path).read()
    m = re.search(r'^' + re.escape(block_name) + r'\s*=\s*\[(.*?)^\]', text, re.M | re.S)
    chars.need(m is not None, f'no ik block {block_name} in {path}')
    out = []
    for chain in re.findall(r'\{(.*?)\}', m.group(1), re.S):
        v = dict(re.findall(r'(\w+)\s*=\s*(\([^)]*\)|\S+)', chain))
        bones = [names.index(pak.qbkey(v[k])) for k in ('bone0', 'bone1', 'bone2', 'bonetarget')]
        axis = [float(x) for x in v['hingeaxis'].strip('()').split(',')]
        out.append((*bones, *axis, float(v['cosmaxhingeangle']), float(v['cosminhingeangle'])))
    chars.need(out, f'no chains in {block_name}')
    return out


def pack_rig_blob(expanded, skel_rel, clips, iks):
    """A GH3B blob with skeleton, clips and IK chains, but no meshes or textures."""
    ske = chars.read_ske(load(expanded, skel_rel))
    tables = standard_keys_cached(os.path.join(expanded, 'anims'))
    data = bytearray(HEADER)

    def reserve(size):
        data.extend(bytes(-len(data) % 4))
        at = len(data)
        data.extend(bytes(size))
        return at

    def append(chunk):
        at = reserve(len(chunk))
        data[at:at + len(chunk)] = chunk
        return at

    bones_at = append(b''.join(
        struct.pack('<Ii3f4f', key, parent, *t, *chars.conj(q))
        for key, parent, t, q in zip(ske.names, ske.parents, ske.translations, ske.rotations)))
    meshes_at = reserve(MESH * 0)
    textures_at = reserve(TEXTURE * 0)
    clips_at = reserve(CLIP * len(clips))
    for i, (rel, kind) in enumerate(clips):
        a = read_ska_cached(os.path.join(expanded, rel), tables)
        chars.need(a.bones == len(ske.names), f'{rel}: clip made for another skeleton')
        chars.need(a.difference == (kind != 0) and a.relative == (kind == 0), f'{rel}: clip kind')
        tracks = [b for b in range(a.bones) if a.animated[b] and (a.rotations[b] or a.translations[b])]
        tracks_at = reserve(TRACK * len(tracks))
        for n, bone in enumerate(tracks):
            r, t = a.rotations[bone], a.translations[bone]
            rat = append(b''.join(rotation_key(*k) for k in r))
            tat = append(b''.join(translation_key(*k) for k in t))
            struct.pack_into('<4H2I', data, tracks_at + TRACK * n, bone, 0, len(r), len(t), rat, tat)
        struct.pack_into('<IIfIIIII', data, clips_at + CLIP * i, pak.qbkey(os.path.basename(rel)), kind,
                         a.duration, (1 if a.relative or a.difference else 0) | (2 if a.difference else 0),
                         len(tracks), tracks_at, 0, 0)
    ik_at = append(b''.join(struct.pack('<4H5f', *chain) for chain in iks))
    struct.pack_into('<4s12I', data, 0, b'GH3B', 1, len(ske.names), 0, 0, len(clips), len(iks),
                     bones_at, meshes_at, textures_at, clips_at, ik_at, len(data))
    return bytes(data)


def gameplay_specs(expanded, chars_spec):
    """Playable rigs for every musicians profile that has a store body variant.

    [(profile_key, tags_section_p1, tags_section_p2, blob)]
    """
    import build_campaign as bc
    from build_songs import K
    d = bc.Disc()

    def text(x):
        if isinstance(x, int) and not isinstance(x, bool) and (x & 0xffffffff) in d.names:
            return d.names[x & 0xffffffff]
        return x

    keys = []
    for c in chars_spec:
        if c[0] not in keys:
            keys.append(c[0])
    profiles = {}
    for p in d.get('Musician_Profiles'):
        name = p.get(K('name'))
        if not isinstance(name, str):
            continue
        key = name.lower()
        if key not in keys:
            continue
        skel_key = text(p.get(K('skeleton')))
        skel_stem = skel_key.lower()
        if not skel_stem.startswith('gh3_'):
            skel_stem = 'gh3_' + skel_stem
        profiles[key] = {
            'name': name,
            'skel_rel': f'skeletons/{skel_stem}.ske.ps2',
            'anim_set': text(p.get(K('anim_set'))),
            'strum_anims': text(p.get(K('strum_anims'))),
            'finger_anims': text(p.get(K('finger_anims'))),
            'ik_params': text(p.get(K('ik_params'))) or 'Hero_Ik_params',
        }
    anim_tree = os.path.join(expanded, 'q/pak/qb/cripts/guitar/guitar_anim_tree.qb.q')
    out = []
    for key in keys:
        chars.need(key in profiles, f'no Musician_Profiles entry for {key}')
        p = profiles[key]
        ske = chars.read_ske(load(expanded, p['skel_rel']))
        names = gameplay_clip_names(expanded, p['anim_set'], p['strum_anims'], p['finger_anims'])
        clips = []
        # Order matches the main band blob constants: slow, med, fast body; strum right hand; chord left hand.
        for n, (name, kind) in enumerate(zip(names, (0, 0, 0, 1, 2))):
            rel, _a = read_clip(expanded, name, len(ske.names), kind != 0)
            clips.append((rel, kind))
        # Clips 5 and up: the intro stance.
        for name in gameplay_intro_names(p['anim_set'], expanded):
            rel, _a = read_clip(expanded, name, len(ske.names), False)
            clips.append((rel, 0))
        iks = ik_chains_block(anim_tree, p['ik_params'], ske.names)
        blob = pack_rig_blob(expanded, p['skel_rel'], clips, iks)
        out.append((pak.qbkey(p['name']),
                    pak.qbkey(f"character_{p['name'].lower()}_player_1_guitar_tags"),
                    pak.qbkey(f"character_{p['name'].lower()}_player_2_guitar_tags"),
                    blob))
    return out



def find_asset(expanded, kind, stem):
    for sub in ('guitars', 'basses', 'guitarists'):
        p = os.path.join(expanded, 'models', sub, f'{stem}.{kind}.ps2')
        if os.path.exists(p):
            return f'models/{sub}/{stem}.{kind}.ps2'
    return None


def find_clip(expanded, name, bones):
    """The first .ska of this name that decodes and fits the skeleton; frontend/ first."""
    hits = sorted(glob.glob(os.path.join(expanded, 'anims/band/guitarist/**', f'{name.lower()}.ska.ps2'),
                            recursive=True))
    hits.sort(key=lambda p: (0 if os.sep + 'frontend' + os.sep in p else 1, p))
    tables = standard_keys_cached(os.path.join(expanded, 'anims'))
    for path in hits:
        a = read_ska_cached(path, tables)
        if a.bones == bones and not a.difference:
            return os.path.relpath(path, expanded)
    raise ValueError(f'no clip {name} for {bones} bones ({len(hits)} files)')


def frontend_clips(expanded, anim_set, bones):
    """Every unique stance_frontend.idle clip array entry of the profile's animation data script."""
    for path in sorted(glob.glob(os.path.join(expanded, 'q/pak/qb/cripts/guitar/guitar_animation_data_*.qb.q'))):
        text = open(path).read()
        m = re.search(r'^' + re.escape(anim_set) + r'\s*=\s*\{', text, re.M)
        if not m:
            continue
        # Matching braces from the animation set's opening brace.
        i = text.index('{', m.start())
        depth = 0
        end = len(text)
        for j in range(i, len(text)):
            if text[j] == '{':
                depth += 1
            elif text[j] == '}':
                depth -= 1
                if depth == 0:
                    end = j + 1
                    break
        block = text[i:end]
        fe = re.search(r'\bstance_frontend\s*=\s*\{', block)
        if not fe:
            continue
        i = block.index('{', fe.start())
        depth = 0
        end = len(block)
        for j in range(i, len(block)):
            if block[j] == '{':
                depth += 1
            elif block[j] == '}':
                depth -= 1
                if depth == 0:
                    end = j + 1
                    break
        front = block[i:end]
        idle = re.search(r'\bidle\s*=\s*\{', front)
        if not idle:
            continue
        i = front.index('{', idle.start())
        depth = 0
        end = len(front)
        for j in range(i, len(front)):
            if front[j] == '{':
                depth += 1
            elif front[j] == '}':
                depth -= 1
                if depth == 0:
                    end = j + 1
                    break
        idle_block = front[i:end]
        names = []
        for arr in re.findall(r'=\s*\[(.*?)\]', idle_block, re.S):
            for token in re.findall(r'[A-Za-z0-9_]+', arr):
                if token not in names:
                    names.append(token)
        if not names:
            continue
        clips = []
        for name in names:
            rel = find_clip(expanded, name, bones)
            if rel not in clips:
                clips.append(rel)
        # Guitar select: into stance_frontend_guitar, its idle, and back out.
        select = [re.search(r'\bstance_frontend_guitar\s*=\s*\{\s*good\s*=\s*\{\s*slow\s*=\s*(\w+)', front),
                  re.search(r'\bstance_frontend_guitar\s*=\s*\{\s*idle\s*=\s*\{\s*good\s*=\s*\{\s*slow\s*=\s*\[\s*(\w+)', block),
                  re.search(r'\bstance_frontend_guitar\s*=\s*\{\s*idle\b.*?\bstance_frontend\s*=\s*\{\s*good\s*=\s*\{\s*slow\s*=\s*(\w+)', block, re.S)]
        # The boss characters have none: they keep their idle there.
        if not all(select):
            select = []
        if clips:
            # Clip kinds 3..5 mark them; idle clips stay kind 0.
            return [(c, 0) for c in clips] + [(find_clip(expanded, m.group(1), bones), 3 + i)
                                              for i, m in enumerate(select)]
    raise ValueError(f'no stance_frontend idle clips for {anim_set}')


def character_specs(expanded):
    """Every store character variant in musician_body, in table order.

    [(profile_key, display, outfit, style, body_key, skin_rel, tex_rel, skel_rel, clip_rels, scale)]
    """
    import build_campaign as bc
    from build_songs import K
    d = bc.Disc()

    def text(x):
        if isinstance(x, int) and not isinstance(x, bool) and (x & 0xffffffff) in d.names:
            return d.names[x & 0xffffffff]
        return x

    profiles = {}
    for p in d.get('Musician_Profiles'):
        name = p.get(K('name'))
        if not isinstance(name, str):
            continue
        skel_key = text(p.get(K('skeleton')))
        skel_stem = skel_key.lower()
        if not skel_stem.startswith('gh3_'):
            skel_stem = 'gh3_' + skel_stem
        anim_set = text(p.get(K('anim_set')))
        scale = p.get(K('scale'))
        if isinstance(scale, tuple):
            scale = float(scale[0])
        elif scale is None:
            scale = 1.0
        else:
            scale = float(scale)
        profiles[name.lower()] = {'display': name, 'skel_rel': f'skeletons/{skel_stem}.ske.ps2',
                                  'anim_set': anim_set, 'scale': scale}
    clip_cache = {}
    out = []
    listed = BASE_PROFILES + SECRET_PROFILES
    del listed
    pattern = re.compile(r'^Guitarist_([A-Za-z0-9]+)_Outfit(\d+)_Style(\d+)$', re.I)
    for entry in d.get('musician_body'):
        raw = entry.get(K('desc_id'))
        try:
            desc = d.ident(raw)
        except SystemExit:
            continue
        m = pattern.match(desc)
        if not m:
            continue
        key_lower = m.group(1).lower()
        if key_lower not in profiles:
            continue
        outfit, style = int(m.group(2)), int(m.group(3))
        mesh = entry.get(K('mesh'))
        if not isinstance(mesh, str):
            raise ValueError(f'{desc}: no mesh')
        stem = os.path.splitext(os.path.basename(mesh.replace('\\', '/')))[0].lower()
        skin_rel = find_asset(expanded, 'skin', stem)
        tex_rel = find_asset(expanded, 'tex', stem)
        chars.need(skin_rel and tex_rel, f'missing character {stem} ({desc})')
        prof = profiles[key_lower]
        ske = chars.read_ske(load(expanded, prof['skel_rel']))
        clip_key = (prof['anim_set'], len(ske.names))
        if clip_key not in clip_cache:
            clip_cache[clip_key] = frontend_clips(expanded, prof['anim_set'], len(ske.names))
        out.append((key_lower, prof['display'], outfit, style, int(raw), skin_rel, tex_rel,
                    prof['skel_rel'], clip_cache[clip_key], prof['scale']))
    return out


def guitar_specs(expanded):
    """[(instrument_index, desc_id_key, skin_rel, tex_rel)] for every musician_instrument with a mesh."""
    import build_campaign as bc
    d = bc.Disc()
    out = []
    for i, e in enumerate(d.get('musician_instrument')):
        desc = d.ident(e.get(bc.K('desc_id')))
        mesh = e.get(bc.K('mesh'))
        if not isinstance(mesh, str):
            continue
        stem = os.path.splitext(os.path.basename(mesh.replace('\\', '/')))[0].lower()
        skin_rel = find_asset(expanded, 'skin', stem)
        tex_rel = find_asset(expanded, 'tex', stem)
        if not skin_rel or not tex_rel:
            continue
        out.append((i, desc, skin_rel, tex_rel))
    return out


def store_stage(expanded):
    """z_soundcheck as a one-venue stage-format blob (see docs/SCENE.md for the format)."""
    p = os.path.join(expanded, 'zones/z_soundcheck/z_soundcheck.pak.ps2')
    records = list(pak.read_pak(p))
    tex_by_key = {k[0]: d for e, _n, k, d in records if e == '.tex'}
    geoms = [(k, d) for e, _n, k, d in records if e == '.geom']
    nodes = bs.node_array('z_soundcheck')
    dictionaries, dict_order, textures, used_tex = {}, {}, [], {}
    parts, order = [], 0
    hidden = skipped = billboard_count = 0

    def get_texture(dictionary, rec):
        key = (id(dictionary), rec)
        if key not in used_tex:
            used_tex[key] = len(textures)
            textures.append(dictionary.decode(rec))
        return used_tex[key]

    for keys, geom in geoms:
        parent = keys[3]
        if parent not in tex_by_key:
            raise ValueError(f'z_soundcheck: .geom has no parent .tex {parent:#x}')
        if parent not in dictionaries:
            dictionaries[parent] = bs.Dictionary(tex_by_key[parent], f'z_soundcheck/{parent:08x}.tex')
            dict_order[parent] = len(dict_order)
        dictionary = dictionaries[parent]
        leaves, _stats = scene.read_geom(geom)
        for leaf in leaves:
            node = nodes.get(leaf['name'])
            if node is None:
                raise ValueError(f'z_soundcheck: leaf {leaf["name"]:08x} is in no node array')
            dynamic = 'createdatstart' not in node
            hidden += dynamic
            if not leaf['batches']:
                skipped += 1
                continue
            tex0, flags, method, aref, fix = bs.leaf_state(leaf)
            if dynamic:
                flags |= bs.DYNAMIC
            group = leaf['group'] - 1
            texture, priority = bs.NONE, 0.0
            if tex0 is not None:
                rec, priority = dictionary.find(group, tex0)
                texture = get_texture(dictionary, rec)
            elif 0 <= group < dictionary.count:
                priority = dictionary.entries[group][0]
            state = (texture, flags, leaf['name'], aref | fix << 8 | method << 16)
            key = (flags & 15 != 0, priority, dict_order[parent], group, order)
            order += 1
            if leaf['flags'] & scene.BILLBOARD:
                billboard_count += 1
                for pivot, corners in bs.billboard_quads(leaf):
                    radius = leaf['sphere'][3]
                    vertices = [(pos, uv, col) for pos, uv, col in corners]
                    parts.append((key, (*pivot, radius), vertices, [(0, 1, 2), (1, 3, 2)], state))
                continue
            vertices, triangles = scene.leaf_mesh(leaf)
            if not triangles:
                skipped += 1
                continue
            cx, cy, cz, radius = leaf['sphere']
            flat = []
            for pos, uv, rgba, _normal in vertices:
                if uv is None:
                    uv = (0.0, 0.0)
                if rgba is None:
                    raise ValueError(f'leaf {leaf["name"]:08x}: no vertex colour')
                if len(rgba) == 3:
                    rgba = (*rgba, 128)
                if len(rgba) != 4 or any(not 0 <= c <= 255 for c in rgba):
                    raise ValueError(f'leaf {leaf["name"]:08x}: vertex colour')
                flat.append((pos, uv, rgba))
            parts.append((key, leaf['sphere'], flat, triangles, state))

    parts.sort(key=lambda p: p[0])
    out_leaves, out_vertices, out_triangles = bytearray(), bytearray(), bytearray()
    vertex_count = triangle_count = 0
    for _key, sphere, vertices, triangles, (texture, flags, name, ref) in parts:
        if len(vertices) > 0xFFFF or vertex_count + len(vertices) > 0x10000:
            raise ValueError('z_soundcheck: too many vertices for 16-bit indices')
        out_leaves += struct.pack('<4f8I', *sphere, vertex_count, len(vertices), triangle_count, len(triangles),
                                  texture, flags, name, ref)
        for position, uv, rgba in vertices:
            out_vertices += struct.pack('<5f4B', *position, *uv, *rgba)
        for t in triangles:
            out_triangles += struct.pack('<4H', *t, 0)
        vertex_count += len(vertices)
        triangle_count += len(triangles)

    wps = sorted(((key, node) for key, node in nodes.items() if node.get('class') == 'waypoint'), key=lambda p: p[0])
    points = bytearray()
    for key, node in wps:
        pos = node.get('pos', (0.0, 0.0, 0.0))
        angles = node.get('angles', (0.0, 0.0, 0.0))
        points += struct.pack('<I3f3fI', key, *pos, *angles, 0)

    out = bytearray(bs.HEADER_SIZE + bs.VENUE_SIZE)
    offsets = []
    for block in (out_leaves, out_vertices, out_triangles):
        while len(out) % 16:
            out.append(0)
        offsets.append(len(out))
        out += block
    while len(out) % 16:
        out.append(0)
    table_at = len(out)
    out += bytes(bs.TEX_SIZE * len(textures))
    for i, (width, height, levels, palette) in enumerate(textures):
        if palette is None:
            palette_at = bs.NONE
            level_field = len(levels) | bs.TEX_DIRECT
        else:
            while len(out) % 16:
                out.append(0)
            palette_at = len(out)
            out += palette
            level_field = len(levels)
        pixels_at = len(out)
        out += b''.join(levels)
        struct.pack_into('<2I2HI', out, table_at + bs.TEX_SIZE * i, pixels_at, palette_at, width, height, level_field)
    while len(out) % 4:
        out.append(0)
    points_at = len(out)
    out += points
    while len(out) % 4:
        out.append(0)
    struct.pack_into('<16I', out, bs.HEADER_SIZE, pak.qbkey('z_soundcheck'), offsets[0], len(parts),
                     offsets[1], vertex_count, offsets[2], triangle_count, table_at, len(textures),
                     len(out), 0, len(out), 0, points_at, len(wps), 0)
    # No cameras/groups/songs: the store camera comes from menu_store.qb.q's store_camera_props.
    struct.pack_into('<4s4I', out, 0, b'GH3S', bs.VERSION, 1, 0, len(out))
    bs.validate_stage(bytes(out))
    counts = {'leaves': len(parts), 'vertices': vertex_count, 'triangles': triangle_count,
              'dynamic': hidden, 'skipped': skipped, 'billboards': billboard_count,
              'textures': len(textures), 'waypoints': len(wps)}
    return bytes(out), counts, {node['name']: key for key, node in wps}


# ---------------------------------------------------------------- store section


def _quat_rotate(q, v):
    """Rotate vector v by the quaternion q = (x, y, z, w)."""
    x, y, z, w = q
    vx, vy, vz = v
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return (vx + w * tx + (y * tz - z * ty),
            vy + w * ty + (z * tx - x * tz),
            vz + w * tz + (x * ty - y * tx))


LIGHT_GROUPS = {'Guitar_Center': 0, 'Guitar_Center_Band': 1, 'Guitar_Center_Guitar': 2}


def store_lights(expanded):
    """Directional levellights of z_soundcheck for the store light groups.

    [(group, toward_light x, y, z, r, g, b, intensity)]. The zone's levellight
    quaternion's local -y points along the rays (checked against the GC_Spot*
    positions toward the guitar and character): toward the light is local +y.
    """
    path = os.path.join(expanded, 'q/zones/z_soundcheck/z_soundcheck/ones/z_soundcheck/z_soundcheck_gfx.qb.q')
    text = open(path).read()
    start = text.index('Z_SoundCheck_GFX_NodeArray = [')
    i = text.index('[', start)
    depth = 0
    end = len(text)
    for j in range(i, len(text)):
        if text[j] == '[':
            depth += 1
        elif text[j] == ']':
            depth -= 1
            if depth == 0:
                end = j + 1
                break
    arr = text[i:end]
    out = []
    for block in re.findall(r'\{(.*?)\n\t\}', arr, re.S):
        fields = dict(re.findall(r'(\w+)\s*=\s*(\([^)]*\)|\[[^\]]*\]|\S+)', block))
        if fields.get('class') != 'levellight' or fields.get('type') != 'dir':
            continue
        group = LIGHT_GROUPS.get(fields.get('lightgroup'))
        if group is None:
            continue
        q = [float(x) for x in fields['rotationquat'].strip('[]').split()]
        chars.need(len(q) == 4, 'levellight quaternion')
        ln = sum(c * c for c in q) ** 0.5
        q = [c / ln for c in q]
        dx, dy, dz = _quat_rotate(q, (0.0, 1.0, 0.0))
        color = [float(x) for x in fields['lightcolor'].strip('()').split(',')]
        chars.need(len(color) == 3, 'levellight color')
        intensity = float(fields['intensity'])
        out.append((group, dx, dy, dz, color[0], color[1], color[2], intensity))
    return out


def build_gameplay_section(data, expanded, chars_spec):
    """Append the GH3G gameplay rig section before the store section.

    Each record points at a GH3B blob with the profile skeleton, its gameplay
    body idles, med strum and bar-1 chord, and its IK chains (no meshes/textures;
    the store character variant supplies those).
    """
    specs = gameplay_specs(expanded, chars_spec)
    while len(data) % 16:
        data.append(0)
    at = len(data)
    table_at = at + GAME_HEADER
    data.extend(bytes(GAME_HEADER + GAME_RECORD * len(specs)))
    records = []
    for i, (profile, tags1, tags2, blob) in enumerate(specs):
        while len(data) % 16:
            data.append(0)
        blob_at = len(data)
        data.extend(blob)
        records.append((profile, tags1, tags2, blob_at, len(blob)))
        struct.pack_into('<8I', data, table_at + GAME_RECORD * i,
                         profile, tags1, tags2, blob_at, len(blob), 0, 0, 0)
    struct.pack_into('<8I', data, at, GAME_MAGIC, GAME_VERSION, len(specs), GAME_RECORD,
                     table_at, 0, 0, 0)
    return {'game_at': at, 'game_len': len(data) - at, 'game_records': records}


def build_store_section(data, expanded):
    """Append the GH3D store section to band.bin data and return metadata."""
    chars_spec = character_specs(expanded)
    chars.need(len(chars_spec) == STORE_CHAR_COUNT, f'character count {len(chars_spec)}')
    guitar_spec = guitar_specs(expanded)
    chars.need(len(guitar_spec) == STORE_GUITAR_COUNT, f'guitar count {len(guitar_spec)}')

    stage_bytes, stage_counts, wp_keys = store_stage(expanded)

    lights = store_lights(expanded)

    # Build standalone character blobs first: every musician_body variant with all of its
    # profile's stance_frontend idle clips.
    char_blobs = {}
    for key, display, outfit, style, body_key, skin_rel, tex_rel, skel_rel, clip_rels, scale in chars_spec:
        blob_key = (key, outfit, style)
        if blob_key not in char_blobs:
            char_blobs[blob_key] = pack_blob(expanded, skin_rel, tex_rel, skel_rel,
                                             clip_rels, ())
    guitar_blobs = []
    for index, desc, skin_rel, tex_rel in guitar_spec:
        blob = pack_blob(expanded, skin_rel, tex_rel, 'skeletons/gh3_guitar.ske.ps2', [], ())
        guitar_blobs.append((index, desc, blob))

    # Gameplay rigs come before the store section so the store section stays at the end.
    game_meta = build_gameplay_section(data, expanded, chars_spec)

    while len(data) % 16:
        data.append(0)
    section_at = len(data)
    header_size = STORE_HEADER
    char_table_at = section_at + header_size
    guitar_table_at = char_table_at + STORE_CHAR * len(chars_spec)
    data.extend(bytes(header_size + STORE_CHAR * len(chars_spec) + STORE_GUITAR * len(guitar_blobs)))

    def append_blob(blob):
        while len(data) % 16:
            data.append(0)
        at = len(data)
        data.extend(blob)
        return at, len(blob)

    stage_at = 0
    stage_len = 0
    char_records = []
    for i, (key, display, outfit, style, body_key, skin_rel, tex_rel, skel_rel, clip_rels, scale) in enumerate(chars_spec):
        blob = char_blobs[(key, outfit, style)]
        at, n = append_blob(blob)
        char_records.append((body_key, pak.qbkey(display), outfit, style, at, n, 0, scale))
        struct.pack_into('<8IfI', data, char_table_at + STORE_CHAR * i, char_records[-1][0], char_records[-1][1],
                         outfit, style, at, n, 0, 0, scale, 0)
    guitar_records = []
    for i, (index, desc, blob) in enumerate(guitar_blobs):
        at, n = append_blob(blob)
        scale = 0.8 if desc == 'Instrument_Guitar_Demonik' else 1.25
        dy = 0.15 if desc == 'Instrument_Guitar_Demonik' else (-0.1 if desc == 'Instrument_Pend' else 0.0)
        guitar_records.append((index, pak.qbkey(desc), at, n, scale, dy))
        struct.pack_into('<4I2f2I', data, guitar_table_at + STORE_GUITAR * i, index, pak.qbkey(desc), at, n, scale, dy, 0, 0)
    stage_at, stage_len = append_blob(stage_bytes)
    lights_bytes = b''.join(struct.pack('<I7f', *light) for light in lights)
    lights_at, _lights_len = append_blob(lights_bytes)

    struct.pack_into('<4s11I', data, section_at, b'GH3D', STORE_VERSION, len(chars_spec), len(guitar_blobs),
                     char_table_at, guitar_table_at, stage_at, stage_len, len(lights), lights_at,
                     game_meta['game_at'], game_meta['game_len'])
    meta = {
        'section_at': section_at, 'section_len': len(data) - section_at, 'stage_counts': stage_counts,
        'waypoints': wp_keys, 'chars': char_records, 'guitars': guitar_records,
        'char_table_at': char_table_at, 'guitar_table_at': guitar_table_at, 'stage_at': stage_at,
        'stage_len': stage_len, 'lights': lights, 'lights_at': lights_at,
        'game_at': game_meta['game_at'], 'game_len': game_meta['game_len'],
        'game_records': game_meta['game_records'],
    }
    return meta


def meta_source(meta):
    lines = ['// Generated by tools/build_band.py (tools/build_guitars.py). Do not edit.',
             '// Store 3D data and gameplay rigs in band.bin: index tables, gameplay profiles and z_soundcheck stage blob. docs/STORE3D.md, docs/BAND.md.',
             'namespace gh3.store_meta', '',
             f'pub const STORE_HEADER_SIZE: u32 = {STORE_HEADER}',
             f'pub const STORE_CHAR_SIZE: u32 = {STORE_CHAR}',
             f'pub const STORE_GUITAR_SIZE: u32 = {STORE_GUITAR}',
             f'pub const STORE_LIGHT_SIZE: u32 = {STORE_LIGHT_SIZE}',
             f'pub const CHAR_COUNT: u32 = {len(meta["chars"])}',
             f'pub const GUITAR_COUNT: u32 = {len(meta["guitars"])}',
             f'pub const LIGHT_COUNT: u32 = {len(meta["lights"])}',
             f'pub const STAGE_LEAVES: u32 = {meta["stage_counts"]["leaves"]}',
             f'pub const STAGE_VERTICES: u32 = {meta["stage_counts"]["vertices"]}',
             f'pub const STAGE_TRIANGLES: u32 = {meta["stage_counts"]["triangles"]}',
             f'pub const STAGE_TEXTURES: u32 = {meta["stage_counts"]["textures"]}',
             f'pub const STAGE_WAYPOINTS: u32 = {meta["stage_counts"]["waypoints"]}',
             f'pub const GAME_HEADER_SIZE: u32 = {GAME_HEADER}',
             f'pub const GAME_RECORD_SIZE: u32 = {GAME_RECORD}',
             f'pub const GAME_COUNT: u32 = {len(meta["game_records"])}', '']
    for name, key in sorted(meta['waypoints'].items()):
        ident = re.sub(r'[^A-Za-z0-9]', '_', name).upper()
        lines.append(f'pub const WAYPOINT_{ident}: u32 = 0x{key:08x}')
    lines.append('')
    return '\n'.join(lines)
