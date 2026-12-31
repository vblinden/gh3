#!/usr/bin/env python3
"""Pack the first guitarist into port/assets/band.bin and write port/src/band_meta.blood (layout: docs/BAND.md).

Usage: build_band.py [EXPANDED]
"""
import os
import re
import struct
import sys

import chars
import img
import pak
import build_guitars

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIN = 'models/guitarists/axel_1.skin.ps2'
TEXTURES = 'models/guitarists/axel_1.tex.ps2'
SKELETON = 'skeletons/gh3_guitarist_axel.ske.ps2'
ANIM_TREE = 'q/pak/qb/cripts/guitar/guitar_anim_tree.qb.q'
AXEL = 'anims/band/guitarist/axel'
# (constant, file, kind)
BODY, RIGHT_HAND, LEFT_HAND = 0, 1, 2
CLIPS = (('IDLE_SLOW', f'{AXEL}/gh3_guit_axel_a_slw_idle1', BODY),
         ('IDLE_MEDIUM', f'{AXEL}/gh3_guit_axel_a_med_idle1', BODY),
         ('IDLE_FAST', f'{AXEL}/gh3_guit_axel_a_fst_idle1', BODY),
         ('STRUM', f'{AXEL}/hands/gh3_hnd_guit_strum_axel_norm_m01_d', RIGHT_HAND),
         ('CHORD', f'{AXEL}/hands/gh3_hnd_guit_chord_axl_bar1_d', LEFT_HAND))
NAMED_BONES = ('control_root', 'bone_pelvis', 'bone_chest', 'bone_head', 'bone_guitar_body', 'bone_guitar_neck',
               'bone_ik_hand_guitar_l', 'bone_ik_hand_guitar_r')
HEADER, BONE, MESH, VERTEX, TEXTURE, CLIP, TRACK, KEY, IK = 64, 36, 20, 32, 16, 32, 16, 8, 28


def ik_chains(path, names):
    """Hero_Ik_params of the script: [(bone0, bone1, bone2, target, hinge axis, cos max, cos min)]."""
    text = open(path).read()
    block = re.search(r'^Hero_Ik_params = \[\n(.*?)^\]', text, re.M | re.S)
    chars.need(block, 'Hero_Ik_params')
    out = []
    for chain in re.findall(r'\{(.*?)\}', block[1], re.S):
        v = dict(re.findall(r'(\w+) = (\([^)]*\)|\S+)', chain))
        bones = [names.index(pak.qbkey(v[k])) for k in ('bone0', 'bone1', 'bone2', 'bonetarget')]
        axis = [float(x) for x in v['hingeaxis'].strip('()').split(',')]
        out.append((*bones, *axis, float(v['cosmaxhingeangle']), float(v['cosminhingeangle'])))
    chars.need(len(out) == 2, 'two arms')
    return out


def rotation_key(frame, q):
    """The file's x, y, z, negated: pose composes them as they are."""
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


# ---------------------------------------------------------------- band roles and crowd

# Role ids in the "GH3R" section appended after the store section. Each role is a
# standalone GH3B blob (tools/build_guitars.py: pack_blob) with its own skeleton,
# skins, textures, clips and optional IK chains. `clip` order is fixed by the
# lists here; the Blood side reads the same order through band_roles.blood.
ROLE_BASSIST = 0
ROLE_DRUMMER = 1
ROLE_DRUM_KIT = 2
ROLE_SINGER_MALE = 3
ROLE_SINGER_FEMALE = 4
ROLE_SINGER_BRET = 5
ROLE_CROWD_PED_01 = 6
ROLE_CROWD_PED_03 = 7
ROLE_CROWD_PEDF_1 = 8
ROLE_CROWD_PEDF_2 = 9
ROLE_CROWD_BIKER_01 = 10
ROLE_CROWD_BIKER_02 = 11
ROLE_CROWD_PRISON_01 = 12
ROLE_CROWD_PRISON_02 = 13
ROLE_PED_GOGO = 14
ROLE_PED_PRISONGUARD = 15
ROLE_PED_DEVILGIRL = 16
ROLE_PED_STAGEDIVER_01 = 17
ROLE_PED_STAGEDIVER_02 = 18
ROLE_MIC_MALE = 19
ROLE_MIC_FEMALE = 20
ROLE_INSTRUMENT_GUITAR = 21
ROLE_INSTRUMENT_BASS = 22

# (role id, name, skin, tex, skeleton, [(clip basename, kind)], ik)
# kind 0 body, 1 right hand/strum difference, 2 left hand/chord difference.
ROLES = (
    (ROLE_BASSIST, 'bassist', 'models/band_bassist/bassist.skin.ps2',
     'models/band_bassist/bassist.tex.ps2', 'skeletons/gh3_bassist.ske.ps2',
     (('gh3_bassist_a_med_idle01', BODY), ('gh3_hnd_bass_strum_pick_01_d', RIGHT_HAND),
      ('gh3_hnd_guit_chord_bas_bar1_d', LEFT_HAND), ('gh3_bassist_a_intro01', BODY),
      ('gh3_bassist_a_intro02', BODY), ('gh3_bassist_a_intro03', BODY)), True),
    (ROLE_DRUMMER, 'drummer', 'models/band_drummer/drummer.skin.ps2',
     'models/band_drummer/drummer.tex.ps2', 'skeletons/gh3_drummer.ske.ps2',
     (('gh3_drummer_med_idle_02', BODY),), False),
    (ROLE_DRUM_KIT, 'drum_set001', 'models/band_drummer/drum_set001.skin.ps2',
     'models/band_drummer/drum_set001.tex.ps2', 'skeletons/gh3_drummer.ske.ps2',
     (('gh3_drummer_med_idle_02', BODY),), False),
    (ROLE_SINGER_MALE, 'singer_male', 'models/band_singer/singer_male.skin.ps2',
     'models/band_singer/singer_male.tex.ps2', 'skeletons/gh3_singer_male.ske.ps2',
     (('gh3_singer_male_med_singidle1', BODY), ('gh3_singer_male_med_nosingidle1', BODY)), False),
    (ROLE_SINGER_FEMALE, 'singer_female', 'models/band_singer/singer_female.skin.ps2',
     'models/band_singer/singer_female.tex.ps2', 'skeletons/gh3_singer_female.ske.ps2',
     (('gh3_singer_fem_sing_med_idle01', BODY), ('gh3_singer_fem_nosing_med_idle01', BODY),
      ('gh3_singer_fem_intro4', BODY), ('gh3_singer_fem_intro5', BODY), ('gh3_singer_fem_intro6', BODY)), False),
    (ROLE_SINGER_BRET, 'singer_brett', 'models/band_singer/singer_brett.skin.ps2',
     'models/band_singer/singer_brett.tex.ps2', 'skeletons/gh3_singer_male.ske.ps2',
     (('gh3_singer_male_med_singidle1', BODY), ('gh3_singer_male_med_nosingidle1', BODY)), False),
    (ROLE_CROWD_PED_01, 'crowd_ped_01', 'models/real_crowd/crowd_ped_01.skin.ps2',
     'models/real_crowd/crowd_ped_01.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_crowd_rick_regular_med2', BODY), ('gh3_crowd_rick_good_med1', BODY)), False),
    (ROLE_CROWD_PED_03, 'crowd_ped_03', 'models/real_crowd/crowd_ped_03.skin.ps2',
     'models/real_crowd/crowd_ped_03.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_crowd_rick_regular_med3', BODY), ('gh3_crowd_rick_good_med2', BODY)), False),
    (ROLE_CROWD_PEDF_1, 'crowd_pedf_1', 'models/real_crowd/crowd_pedf_1.skin.ps2',
     'models/real_crowd/crowd_pedf_1.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_crowd_genna_regular_med1', BODY), ('gh3_crowd_genna_good_med1', BODY)), False),
    (ROLE_CROWD_PEDF_2, 'crowd_pedf_2', 'models/real_crowd/crowd_pedf_2.skin.ps2',
     'models/real_crowd/crowd_pedf_2.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_crowd_genna_regular_med2', BODY), ('gh3_crowd_genna_good_med2', BODY)), False),
    (ROLE_CROWD_BIKER_01, 'crowd_biker_01', 'models/real_crowd/crowd_biker_01.skin.ps2',
     'models/real_crowd/crowd_biker_01.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_crowd_rick_regular_med1', BODY), ('gh3_crowd_rick_good_med3', BODY)), False),
    (ROLE_CROWD_BIKER_02, 'crowd_biker_02', 'models/real_crowd/crowd_biker_02.skin.ps2',
     'models/real_crowd/crowd_biker_02.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_crowd_rick_regular_med2', BODY), ('gh3_crowd_rick_good_med1', BODY)), False),
    (ROLE_CROWD_PRISON_01, 'crowd_prison_01', 'models/real_crowd/crowd_prison_01.skin.ps2',
     'models/real_crowd/crowd_prison_01.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_crowd_rick_regular_med3', BODY), ('gh3_crowd_rick_good_med2', BODY)), False),
    (ROLE_CROWD_PRISON_02, 'crowd_prison_02', 'models/real_crowd/crowd_prison_02.skin.ps2',
     'models/real_crowd/crowd_prison_02.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_crowd_genna_regular_med1', BODY), ('gh3_crowd_genna_good_med1', BODY)), False),
    (ROLE_PED_GOGO, 'sped_gogo', 'models/stagepeds/sped_gogo.skin.ps2',
     'models/stagepeds/sped_gogo.tex.ps2', 'skeletons/gh3_ped_dancer.ske.ps2',
     (('gh3_crowd_tabledancer_slow_idle1', BODY), ('gh3_crowd_tabledancer_med_idle1', BODY)), False),
    (ROLE_PED_PRISONGUARD, 'sped_prisonguard', 'models/stagepeds/sped_prisonguard.skin.ps2',
     'models/stagepeds/sped_prisonguard.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_ped_police_idle01', BODY), ('gh3_ped_hoop_idle01', BODY)), False),
    (ROLE_PED_DEVILGIRL, 'sped_devilgirl', 'models/stagepeds/sped_devilgirl.skin.ps2',
     'models/stagepeds/sped_devilgirl.tex.ps2', 'skeletons/gh3_ped_dancer.ske.ps2',
     (('gh3_crowd_tabledancer_slow_idle1', BODY), ('gh3_crowd_tabledancer_med_idle1', BODY)), False),
    (ROLE_PED_STAGEDIVER_01, 'sped_stagediver_01', 'models/stagepeds/sped_stagediver_01.skin.ps2',
     'models/stagepeds/sped_stagediver_01.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_ped_stagedive', BODY),), False),
    (ROLE_PED_STAGEDIVER_02, 'sped_stagediver_02', 'models/stagepeds/sped_stagediver_02.skin.ps2',
     'models/stagepeds/sped_stagediver_02.tex.ps2', 'skeletons/gh3_ped.ske.ps2',
     (('gh3_ped_stagedive', BODY),), False),
    (ROLE_MIC_MALE, 'mic_atm610', 'models/microphones/mic_at_atm610.skin.ps2',
     'models/microphones/mic_at_atm610.tex.ps2', 'skeletons/gh3_singer_male.ske.ps2',
     (('gh3_singer_male_med_singidle1', BODY), ('gh3_singer_male_med_nosingidle1', BODY)), False),
    (ROLE_MIC_FEMALE, 'mic_atm610_fem', 'models/microphones/mic_at_atm610_fem.skin.ps2',
     'models/microphones/mic_at_atm610_fem.tex.ps2', 'skeletons/gh3_singer_female.ske.ps2',
     (('gh3_singer_fem_sing_med_idle01', BODY), ('gh3_singer_fem_nosing_med_idle01', BODY)), False),
    (ROLE_INSTRUMENT_GUITAR, 'instrument_explorer_white', 'models/guitars/Guitar_Skin_Exp_White.skin.ps2',
     'models/guitars/Guitar_Skin_Exp_White.tex.ps2', 'skeletons/gh3_guitar.ske.ps2', (), False),
    (ROLE_INSTRUMENT_BASS, 'instrument_elp01', 'models/basses/bass_skin_epipaul01.skin.ps2',
     'models/basses/bass_skin_epipaul01.tex.ps2', 'skeletons/gh3_guitar.ske.ps2', (), False),
)
ROLE_HEADER = 16
ROLE_RECORD = 24
ROLE_MAGIC = 0x52334847  # "GH3R"

_anim_index = None


def find_anim(expanded, name, bones, difference, tables):
    """First .ska under expanded/anims with this basename and skeleton/kind."""
    global _anim_index
    if _anim_index is None:
        _anim_index = {}
        for path in sorted(__import__('glob').glob(os.path.join(expanded, 'anims/**/*.ska.ps2'), recursive=True)):
            base = os.path.basename(path)[:-len('.ska.ps2')].lower()
            _anim_index.setdefault(base, []).append(path)
    hits = _anim_index.get(name.lower(), ())
    for path in hits:
        a = chars.read_ska(open(path, 'rb').read(), tables)
        if a.bones == bones and a.difference == difference:
            return os.path.relpath(path, expanded)
    raise ValueError(f'no clip {name} for {bones} bones difference={difference} ({len(hits)} files)')


def append_roles(data, expanded, ske_cache):
    """Append the GH3R role blobs to band.bin data and return (offset, records)."""
    while len(data) % 16:
        data.append(0)
    section_at = len(data)
    header_at = len(data)
    data.extend(bytes(ROLE_HEADER + ROLE_RECORD * len(ROLES)))
    records = []
    for role, name, skin, tex, skel, clips, want_ik in ROLES:
        ske = ske_cache[skel]
        tables = chars.standard_keys(os.path.join(expanded, 'anims'))
        clip_rels = []
        for clip_name, kind in clips:
            rel = find_anim(expanded, clip_name, len(ske.names), kind != BODY, tables)
            clip_rels.append((rel, kind))
        iks = ik_chains(os.path.join(expanded, ANIM_TREE), ske.names) if want_ik else ()
        blob = build_guitars.pack_blob(expanded, skin, tex, skel, clip_rels, iks)
        while len(data) % 16:
            data.append(0)
        at = len(data)
        data.extend(blob)
        records.append((role, pak.qbkey(name), at, len(blob), len(ske.names), len(clip_rels)))
    struct.pack_into('<4I', data, header_at, ROLE_MAGIC, 1, len(records), ROLE_HEADER)
    for i, rec in enumerate(records):
        struct.pack_into('<6I', data, header_at + ROLE_HEADER + i * ROLE_RECORD, *rec)
    return section_at, records


def main():
    expanded = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'expanded')

    def load(rel):
        with open(os.path.join(expanded, rel), 'rb') as f:
            return f.read()

    ske = chars.read_ske(load(SKELETON))
    meshes = chars.read_skin(load(SKIN))
    images = {i.name: i for i in img.decode_tex(load(TEXTURES))}
    tables = chars.standard_keys(os.path.join(expanded, 'anims'))
    iks = ik_chains(os.path.join(expanded, ANIM_TREE), ske.names)
    used = sorted({key for key, _v, _t in meshes})
    chars.need(all(k in images for k in used), 'a material has no texture')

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
    for i, (key, verts, tris) in enumerate(meshes):
        chars.need(len(verts) < 65536 and all(b < len(ske.names) for v in verts for b, _ in v[3]), 'mesh range')
        vat = append(b''.join(map(pack_vertex, verts)))
        tat = append(b''.join(struct.pack('<3H', *t) for t in tris))
        struct.pack_into('<5I', data, meshes_at + MESH * i, used.index(key), vat, len(verts), tat, len(tris))

    textures_at = reserve(TEXTURE * len(used))
    for i, key in enumerate(used):
        im = images[key]
        struct.pack_into('<IHHII', data, textures_at + TEXTURE * i, key, im.width, im.height, append(im.rgba), 0)

    clips_at = reserve(CLIP * len(CLIPS))
    for i, (_name, rel, kind) in enumerate(CLIPS):
        a = chars.read_ska(load(rel + '.ska.ps2'), tables)
        chars.need(a.bones == len(ske.names), 'clip made for another skeleton')
        chars.need(a.difference == (kind != BODY) and a.relative == (kind == BODY), 'clip kind')
        tracks = [b for b in range(a.bones) if a.animated[b] and (a.rotations[b] or a.translations[b])]
        tracks_at = reserve(TRACK * len(tracks))
        for n, bone in enumerate(tracks):
            r, t = a.rotations[bone], a.translations[bone]
            rat = append(b''.join(rotation_key(*k) for k in r))
            tat = append(b''.join(translation_key(*k) for k in t))
            struct.pack_into('<4H2I', data, tracks_at + TRACK * n, bone, 0, len(r), len(t), rat, tat)
        # Flags: 1 the translations are offsets from the neutral pose, 2 the whole clip is a difference.
        struct.pack_into('<IIfIIIII', data, clips_at + CLIP * i, pak.qbkey(os.path.basename(rel)), kind, a.duration,
                         (1 if a.relative or a.difference else 0) | (2 if a.difference else 0),
                         len(tracks), tracks_at, 0, 0)

    ik_at = append(b''.join(struct.pack('<4H5f', *chain) for chain in iks))
    struct.pack_into('<4s12I', data, 0, b'GH3B', 1, len(ske.names), len(meshes), len(used), len(CLIPS), len(iks),
                     bones_at, meshes_at, textures_at, clips_at, ik_at, len(data))
    # Store 3D data follows the character blob (docs/STORE3D.md): z_soundcheck, characters, guitars.
    store_meta = build_guitars.build_store_section(data, expanded)
    struct.pack_into('<I2I', data, 48, len(data), store_meta['section_at'], store_meta['section_len'])
    # Band roles and crowd (docs/BAND.md): appended after the store section.
    ske_cache = {}
    for _role, _name, _skin, _tex, skel, _clips, _ik in ROLES:
        if skel not in ske_cache:
            ske_cache[skel] = chars.read_ske(load(skel))
    roles_at, role_records = append_roles(data, expanded, ske_cache)
    struct.pack_into('<I', data, 48, len(data))
    struct.pack_into('<I', data, 60, roles_at)
    roles_len = len(data) - roles_at
    with open(f'{ROOT}/port/src/store_meta.blood', 'w') as f:
        f.write(build_guitars.meta_source(store_meta))

    os.makedirs(f'{ROOT}/port/assets', exist_ok=True)
    with open(f'{ROOT}/port/assets/band.bin', 'wb') as f:
        f.write(data)

    text = ['// Generated by tools/build_band.py. Do not edit. Layout: docs/BAND.md.', 'namespace gh3.band', '']
    sizes = dict(HEADER=HEADER, BONE=BONE, MESH=MESH, VERTEX=VERTEX, TEXTURE=TEXTURE, CLIP=CLIP, TRACK=TRACK,
                 KEY=KEY, IK=IK)
    text += [f'pub const {k}_SIZE: u32 = {v}' for k, v in sizes.items()]
    text += ['', f'pub const BONE_COUNT: u32 = {len(ske.names)}', f'pub const MESH_COUNT: u32 = {len(meshes)}',
             f'pub const CLIP_COUNT: u32 = {len(CLIPS)}']
    text += [f'pub const CLIP_{name}: u32 = {i}' for i, (name, _r, _k) in enumerate(CLIPS)]
    text += ['', f'pub const ROLE_HEADER_SIZE: u32 = {ROLE_HEADER}', f'pub const ROLE_RECORD_SIZE: u32 = {ROLE_RECORD}',
             f'pub const ROLE_COUNT: u32 = {len(role_records)}', f'pub const ROLES_AT_WORD: u32 = 60']
    for role, name, _skin, _tex, _skel, _clips, _ik in ROLES:
        text.append(f'pub const ROLE_{name.upper()}: u32 = {role}')
    text += [f'pub const {n.upper() if n.startswith("bone") else "BONE_" + n.upper()}: u32 = '
             f'{ske.names.index(pak.qbkey(n))}' for n in NAMED_BONES]
    os.makedirs(f'{ROOT}/port/src', exist_ok=True)
    with open(f'{ROOT}/port/src/band_meta.blood', 'w') as f:
        f.write('\n'.join(text) + '\n')
    print(f'{len(ske.names)} bones, {len(meshes)} meshes, {sum(len(m[1]) for m in meshes)} vertices, '
          f'{sum(len(m[2]) for m in meshes)} triangles, {len(used)} textures, {len(CLIPS)} clips, '
          f'{len(store_meta["chars"])} store characters, {len(store_meta["guitars"])} store guitars, '
          f'{len(store_meta["game_records"])} gameplay profiles ({store_meta["game_len"]} bytes), '
          f'store section {store_meta["section_len"]} bytes, roles {len(role_records)} blobs {roles_len} bytes, '
          f'band.bin {len(data)} bytes')


if __name__ == '__main__':
    main()
