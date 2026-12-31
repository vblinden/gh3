#!/usr/bin/env python3
"""Lightshow, crowd and stage-light data for the stage.bin GH3L extra section.

Called by tools/build_stage.py (layout: docs/SCENE.md). Everything here comes from
the disc scripts: levellight nodes, *_snp snapshot states, *_lightshow_mapping,
the Crowd_Billboard anchor nodes and the created-at-start peds. Positions and
colours are copied; where a value is inferred it is noted in docs/SCENE.md.

Extra section (all offsets absolute in stage.bin, little endian):
  header 32 bytes: 'GH3L', version 3, venue count, venue table offset,
                   song count, song table offset, 0, 0
  venue record 96 bytes (24 u32):
    0 lights_at, 1 lights_count, 2 snapshots_at, 3 snapshots_count,
    4 mapping_at, 5 markers_at, 6 markers_count, 7 peds_at, 8 peds_count,
    9 ambient_default, 10 ambient_light_factor, 11 sector_color_saturate (f32), 12..15 character light weights, 16 character ambient weight, 17..23 zero
  song record 16 bytes: light_notes_at, light_notes_count, singer, zero
"""
import glob
import math
import os
import re
import struct

import build_stage as bs
import pak
import qbtext

EXTRA_MAGIC = 0x4C334847  # "GH3L"
EXTRA_VERSION = 3
EXTRA_HEADER = 32
VENUE_EXTRA_SIZE = 96
SNAPSHOT_SIZE = 24
LIGHT_STATE_SIZE = 60
HOUSING_STATE_SIZE = 64
MARKER_SIZE = 24
PED_SIZE = 24
SONG_EXTRA_SIZE = 16
LIGHT_NOTE_SIZE = 16

# Fixed order of mood and performance columns in the mapping table.
MOODS = ('intro', 'verse', 'chorus', 'solo', 'fail', 'win', 'blackout', 'flare', 'strobe')
PERFS = ('poor', 'medium', 'good')

# Light groups from the node scripts, mapped to small ids (docs/SCENE.md).
GROUP_STAGE = 0
GROUP_BAND = 1
GROUP_CROWD = 2
GROUP_PED = 3
# The light record's group field: bits 0..7 the id above (who the port lights with
# it), bits 8..15 the engine's light group (ENVS), bit 30 spotlight, bit 31 left
# alone by colour overrides.
ENVS = ('', 'none', 'crowd', 'periph', 'fuji', 'neonsigns', 'backdrop', 'band', 'alt_band',
        'ped_dancer', 'no_light', 'sky', 'ambientc', 'ambientc_02', 'ambientc_03',
        'ambientc02', 'ambientc03', 'ambinetc', 'dragon')
SPOT = 0x40000000
LIGHTSHOW = 'expanded/q/pak/qb/cripts/fx/lightshow.qb.q'
PROFILES = 'expanded/q/pak/qb/cripts/profile_ped.qb.q'


def env_id(node):
    """Index in ENVS of a node's lightgroup (absent: 'none', a guess); 0 = untinted.

    No light joins 'sky' (z_party's one sky node). The engine's code would write
    black for such a group; leaving the sky as packed is a guess.
    """
    name = str(node.get('lightgroup', 'none')).lower() or 'none'
    return 0 if name == 'sky' else ENVS.index(name)


def spotlights():
    return {str(n).lower() for n in qbtext.read(LIGHTSHOW)['lightshow_spotlights']}


def priority_weights():
    """{light name: factor on its priority} (lightshow_customweights; others 1)."""
    with open(LIGHTSHOW, errors='replace') as f:
        text = f.read()
    block = text[text.index('lightshow_customweights = ['):]
    block = block[:block.index(']')]
    return {name.lower(): float(w) for name, w in re.findall(r'\{\s*(\w+)\s+([\d.]+)\s*\}', block)}


def ped_group(node, profiles):
    """Engine light group of a stage ped: its profile's lightgroup."""
    profile = profiles.get(str(node.get('profile', '')).lower(), {})
    name = str(profile.get('lightgroup', node.get('lightgroup', 'none'))).lower()
    return ENVS.index(name)


def tint_params(venue):
    """AmbientDefault, AmbientLightFactor, SectorColorSaturate, the four
    CharacterLightWeights and CharacterAmbientWeight of a venue."""
    table = {k.lower(): v for k, v in qbtext.read(LIGHTSHOW)['lightshow_tweakparams'].items()}
    params = {k.lower(): v for k, v in table.get(venue, table['default']).items()}
    head = [float(params['lightshow_' + k]) for k in
            ('ambientdefault', 'ambientlightfactor', 'sectorcolorsaturate')]
    weights = [float(w) for w in params['lightshow_characterlightweights']]
    if len(weights) != 4:
        raise ValueError(f'{venue}: {weights}')
    return tuple(head + weights + [float(params['lightshow_characterambientweight'])])


def _one(pattern):
    found = glob.glob(pattern)
    if len(found) != 1:
        raise ValueError(f'{pattern}: {len(found)} files')
    return found[0]


def _num(v, default=0.0):
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(v)
    except Exception:
        return default


def _vec(v, n=3, default=0.0):
    if isinstance(v, (tuple, list)) and len(v) >= n:
        return tuple(_num(x, default) for x in v[:n])
    return tuple([default] * n)


def quat_rotate(q, v):
    x, y, z, w = q
    vx, vy, vz = v
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return (vx + w * tx + (y * tz - z * ty),
            vy + w * ty + (z * tx - x * tz),
            vz + w * tz + (x * ty - y * tx))


def _norm(v):
    n = math.sqrt(sum(c * c for c in v))
    if n < 1e-9:
        return (0.0, 0.0, 0.0)
    return tuple(c / n for c in v)


def _pack_quat3(q3):
    x, y, z = q3
    w = math.sqrt(max(0.0, 1.0 - x * x - y * y - z * z))
    return _norm((x, y, z, w))


def _light_group(node):
    g = str(node.get('lightgroup', 'none')).lower()
    if g in ('band', 'alt_band'):
        return GROUP_BAND
    if g == 'crowd':
        return GROUP_CROWD
    if g in ('none', ''):
        return GROUP_STAGE
    return GROUP_PED


def read_light_defs(nodes):
    """{QbKey: light def} for class = levellight nodes in the venue and gfx arrays."""
    out = {}
    spots = spotlights()
    weights = priority_weights()
    for node in nodes.values():
        if not isinstance(node, dict) or node.get('class') != 'levellight':
            continue
        key = pak.qbkey(str(node['name']))
        kind = str(node.get('type', 'point')).lower()
        # The engine draws these as spotlights (lightshow_spotlights).
        spot = kind == 'spot' or str(node['name']).lower() in spots
        if kind not in ('ambient', 'dir', 'point'):
            kind = 'point'
        pos = _vec(node.get('pos', (0.0, 0.0, 0.0)))
        q = _vec(node.get('rotationquat', [0.0, 0.0, 0.0, 1.0]), 4, 0.0)
        q = _norm(q) if q != (0.0, 0.0, 0.0, 0.0) else (0.0, 0.0, 0.0, 1.0)
        # The quaternion rotates local -y along the rays (build_guitars.store_lights):
        # toward the light is local +y.
        d = _norm(quat_rotate(q, (0.0, 1.0, 0.0)))
        color = _vec(node.get('lightcolor', (1.0, 1.0, 1.0)), 3, 1.0)
        out[key] = {
            'key': key, 'name': str(node['name']), 'type': kind, 'pos': pos, 'dir': d,
            'color': color, 'intensity': _num(node.get('intensity', 0.0)),
            'attenstart': _num(node.get('attenstart', 0.0)),
            'attenend': _num(node.get('attenend', 0.0)),
            'group': _light_group(node) | env_id(node) << 8 | (SPOT if spot else 0),
            'created': 'createdatstart' in node,
            'weight': weights.get(str(node['name']).lower(), 1.0),
        }
    return out


def read_housing_defs(nodes):
    """{QbKey: (voltype, node)} for light housing game objects."""
    out = {}
    for node in nodes.values():
        if not isinstance(node, dict) or node.get('class') != 'gameobject':
            continue
        name = str(node.get('name', ''))
        if 'GFX_TRG' not in name and 'GFX_LH' not in name and 'GFX_TRG_LH' not in name:
            continue
        vt = str(node.get('lightvolumetype', '')).lower()
        kind = 0 if vt == 'coneimpostor' else (1 if vt == 'flareonly' else 2)
        out[pak.qbkey(name)] = (kind, node)
    return out


def read_snapshots(venue):
    """{lowercase name: {'lights': [...], 'housings': [...]}} from <venue>_snp.qb.q."""
    path = _one(f'expanded/q/zones/*/*/ones/{venue}/{venue}_snp.qb.q')
    globals_ = qbtext.read(path)
    found = None
    for k, v in globals_.items():
        if isinstance(v, dict) and k.lower().endswith('_snapshots'):
            found = v
            break
    if found is None:
        raise ValueError(f'{path}: no snapshots structure')
    out = {}
    for name, items in found.items():
        if not isinstance(items, list):
            continue
        lights, housings = [], []
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get('lightchecksum') is not None:
                lights.append(item)
            elif item.get('housingchecksum') is not None:
                housings.append(item)
        out[str(name).lower()] = {'name': str(name), 'lights': lights, 'housings': housings}
    return out


def read_mapping(venue, snap_order, snapshot_indices):
    """mapping[9][3] -> list of snapshot indices (absolute, resolved from scripts)."""
    path = _one(f'expanded/q/zones/*/*/ones/{venue}/{venue}_scripts.qb.q')
    globals_ = qbtext.read(path)
    mapping = None
    for k, v in globals_.items():
        if k.lower().endswith('_lightshow_mapping') and isinstance(v, dict):
            mapping = v
            break
    if mapping is None:
        raise ValueError(f'{path}: no lightshow mapping')
    # Every snapshot list is stored as a global array named by the mapping, or inline.
    def resolve(val):
        if isinstance(val, str):
            arr = globals_.get(val.lower())
            if not isinstance(arr, list):
                raise ValueError(f'{path}: mapping references missing array {val}')
            names = arr
        elif isinstance(val, list):
            names = val
        else:
            raise ValueError(f'{path}: bad mapping snapshots {val!r}')
        out = []
        for n in names:
            key = str(n).lower()
            if key in snapshot_indices:
                out.append(snapshot_indices[key])
            elif key in snap_order:
                out.append(snap_order.index(key))
            else:
                # A few shipped mappings name a snapshot the venue's snp file
                # does not define (e.g. z_artdeco Verse04): skip it; if the list
                # ends up empty, fall back to the first snapshot.
                pass
        if not out:
            out.append(0)
        return out

    out = []
    for mood in MOODS:
        mood_node = mapping.get(mood)
        if not isinstance(mood_node, dict):
            # No mood in the venue mapping: reuse intro or the first mood present.
            mood_node = mapping.get('intro') if isinstance(mapping.get('intro'), dict) else {}
        row = []
        for perf in PERFS:
            sub = None
            if perf in mood_node:
                sub = mood_node[perf]
            elif perf == 'medium' and 'default' in mood_node:
                sub = mood_node['default']
            elif 'medium' in mood_node:
                sub = mood_node['medium']
            elif 'good' in mood_node:
                sub = mood_node['good']
            elif 'poor' in mood_node:
                sub = mood_node['poor']
            if not isinstance(sub, dict) or 'snapshots' not in sub:
                row.append(list(range(len(snap_order))) or [0])
            else:
                row.append(resolve(sub['snapshots']))
        out.append(row)
    return out


def stable_hash(s):
    h = 2166136261
    for c in s.encode('utf-8', 'replace'):
        h ^= c
        h = (h * 16777619) & 0xFFFFFFFF
    h ^= h >> 16
    h = (h * 0x45D9F3B) & 0xFFFFFFFF
    h ^= h >> 16
    return h


_EXCLUDE_CACHE = None


def override_exclusions():
    global _EXCLUDE_CACHE
    if _EXCLUDE_CACHE is None:
        path = 'expanded/q/pak/qb/cripts/fx/lightshow.qb.q'
        text = open(path, encoding='latin1').read()
        m = re.search(r'LightShow_ColorOverrideExcludeLights\s*=\s*\[(.*?)\]', text, re.S)
        names = re.findall(r'[A-Za-z0-9_]+', m.group(1)) if m else []
        _EXCLUDE_CACHE = {pak.qbkey(n) for n in names}
    return _EXCLUDE_CACHE


def pack_light_state(defn, state):
    """One 56-byte LIGHT_STATE record: resolved colour/intensity for a snapshot."""
    if state is not None:
        r = min(255.0, max(0.0, _num(state.get('r', defn['color'][0] * 255.0))))
        g = min(255.0, max(0.0, _num(state.get('g', defn['color'][1] * 255.0))))
        b = min(255.0, max(0.0, _num(state.get('b', defn['color'][2] * 255.0))))
        intensity = _num(state.get('intensity', defn['intensity']))
        attenstart = _num(state.get('farattenstart', defn['attenstart']))
        attenend = _num(state.get('farattenend', defn['attenend']))
    else:
        r = min(255.0, max(0.0, defn['color'][0] * 255.0))
        g = min(255.0, max(0.0, defn['color'][1] * 255.0))
        b = min(255.0, max(0.0, defn['color'][2] * 255.0))
        intensity = defn['intensity']
        attenstart, attenend = defn['attenstart'], defn['attenend']
    kinds = {'ambient': 0, 'dir': 1, 'point': 2}
    px, py, pz = defn['pos']
    dx, dy, dz = defn['dir']
    group = defn['group'] | (0x80000000 if defn['key'] in override_exclusions() else 0)
    return struct.pack('<III3f3f4Bf3fI', defn['key'], kinds.get(defn['type'], 2), group,
                       px, py, pz, dx, dy, dz,
                       int(round(r)), int(round(g)), int(round(b)), 0, intensity,
                       attenstart, attenend, defn.get('weight', 1.0), 0)


def pack_housing_state(name_key, voltype, state):
    """One 64-byte HOUSING_STATE record from a snapshot housing entry."""
    pos = _vec(state.get('pos', (0.0, 0.0, 0.0)))
    q3 = _vec(state.get('quat', (0.0, 0.0, 0.0)), 3, 0.0)
    q = _pack_quat3(q3)
    # The housing model's flare plane sits at local -z (lighthouse .mdl leaves);
    # its beam axis is local -z rotated by the state quaternion.
    d = _norm(quat_rotate(q, (0.0, 0.0, -1.0)))
    sr = _num(state.get('startradius', 0.0))
    er = _num(state.get('endradius', 0.0))
    ir = _num(state.get('innerradius', 0.0))
    rng = _num(state.get('range', 0.0))
    den = _num(state.get('volumedensity', 0.0))
    vr = int(max(0, min(255, round(_num(state.get('volumecolorred', 255))))))
    vg = int(max(0, min(255, round(_num(state.get('volumecolorgreen', 255))))))
    vb = int(max(0, min(255, round(_num(state.get('volumecolorblue', 255))))))
    pr = int(max(0, min(255, round(_num(state.get('projectorcolorred', 0))))))
    pg = int(max(0, min(255, round(_num(state.get('projectorcolorgreen', 0))))))
    pb = int(max(0, min(255, round(_num(state.get('projectorcolorblue', 0))))))
    if name_key in override_exclusions():
        voltype |= 0x80000000
    return struct.pack('<II3f3f5f4B4BI', name_key, voltype, *pos, *d, sr, er, ir, rng, den,
                       vr, vg, vb, 0, pr, pg, pb, 0, 0)


def build_venue_extra(venue, nodes, vertices, triangles, leaves, counts, wp_points):
    """Return dict of byte blocks and counts for one venue."""
    lights_def = read_light_defs(nodes)
    housing_defs = read_housing_defs(nodes)
    snapshots = read_snapshots(venue)
    snap_names = list(snapshots.keys())
    snap_indices = {n: i for i, n in enumerate(snap_names)}
    mapping = read_mapping(venue, snap_names, snap_indices)

    snapshot_blocks, light_blocks, housing_blocks = [], [], []
    for si, name in enumerate(snap_names):
        snap = snapshots[name]
        by_key = {}
        for entry in snap['lights']:
            by_key[pak.qbkey(str(entry['lightchecksum']))] = entry
        resolved_lights = []
        seen = set()
        for key, defn in lights_def.items():
            if key in by_key:
                resolved_lights.append(pack_light_state(defn, by_key[key]))
                seen.add(key)
            elif defn['created']:
                resolved_lights.append(pack_light_state(defn, None))
                seen.add(key)
        # Snapshot lights that have no levellight node: keep their colours in a
        # neutral directional def so they still contribute (should not happen).
        for key, entry in by_key.items():
            if key not in seen:
                defn = {'key': key, 'type': 'point', 'group': GROUP_STAGE,
                        'color': (1.0, 1.0, 1.0), 'intensity': 0.0, 'pos': (0.0, 0.0, 0.0),
                        'dir': (0.0, 1.0, 0.0), 'attenstart': 0.0, 'attenend': 0.0}
                resolved_lights.append(pack_light_state(defn, entry))
        resolved_housings = []
        for entry in snap['housings']:
            hkey = pak.qbkey(str(entry['housingchecksum']))
            voltype = housing_defs.get(hkey, (2, None))[0]
            resolved_housings.append(pack_housing_state(hkey, voltype, entry))
        snapshot_blocks.append((pak.qbkey(snap['name']), si, b''.join(resolved_lights),
                                len(resolved_lights), b''.join(resolved_housings), len(resolved_housings)))

    # Crowd markers: nodes named *Crowd_Billboard* (case-insensitive). They face
    # the average band waypoint; model index and animation phase come from the
    # node name hash (a guess: the original assigns crowd models at random).
    # Average of the four band starts from wp_points (list of (key, pos, angles)).
    band = []
    for key, pos, angles in wp_points[:4]:
        band.append(pos)
    cx = sum(p[0] for p in band) / len(band)
    cy = sum(p[1] for p in band) / len(band)
    cz = sum(p[2] for p in band) / len(band)
    markers = []
    for key, node in sorted(nodes.items()):
        if not isinstance(node, dict):
            continue
        name = str(node.get('name', ''))
        if 'crowd_billboard' not in name.lower():
            continue
        if 'pos' not in node:
            continue
        pos = _vec(node['pos'])
        dx, dz = cx - pos[0], cz - pos[2]
        yaw = math.atan2(dx, dz) if (abs(dx) + abs(dz)) > 1e-6 else 0.0
        h = stable_hash(name)
        markers.append(struct.pack('<4f2I', *pos, yaw, h % 4, h))
    # Created-at-start stage peds (dancers, security, devil girls, stage divers).
    ped_roles = {
        'sped_gogo.skin': 14, 'sped_prisonguard.skin': 15, 'sped_devilgirl.skin': 16,
        'sped_stagediver_01.skin': 17, 'sped_stagediver_02.skin': 18,
        'crowd_ped_01.skin': 6, 'crowd_ped_03.skin': 7, 'crowd_pedf_1.skin': 8, 'crowd_pedf_2.skin': 9,
        'crowd_biker_01.skin': 10, 'crowd_biker_02.skin': 11,
        'crowd_prison_01.skin': 12, 'crowd_prison_02.skin': 13,
    }
    peds = []
    profiles = {k.lower(): v for k, v in qbtext.read(PROFILES).items() if isinstance(v, dict)}
    for key, node in sorted(nodes.items()):
        if not isinstance(node, dict) or node.get('class') != 'gameobject':
            continue
        if 'createdatstart' not in node or 'pos' not in node:
            continue
        model = str(node.get('model', '')).replace('\\\\', '/').replace('\\', '/')
        base = os.path.basename(model).lower()
        if base not in ped_roles:
            continue
        pos = _vec(node['pos'])
        if abs(pos[0] - cx) > 60 or abs(pos[2] - cz) > 60 or abs(pos[1] - cy) > 30:
            continue  # off-stage viewport crowd peds
        angles = _vec(node.get('angles', (0.0, 0.0, 0.0)))
        h = stable_hash(str(node.get('name', '')))
        peds.append(struct.pack('<4f2I', *pos, angles[1], ped_roles[base] | ped_group(node, profiles) << 8, h))

    return {
        'snapshot_blocks': snapshot_blocks, 'mapping': mapping,
        'markers': b''.join(markers), 'marker_count': len(markers),
        'peds': b''.join(peds), 'ped_count': len(peds),
        'tint': tint_params(venue),
    }


def append_extra(out, venue_data, song_data):
    """Append the GH3L section to `out` (bytearray) and return its offset."""
    extra_at = bs.align(out, 16)
    out += bytes(EXTRA_HEADER)
    struct.pack_into('<4s6I', out, extra_at, b'GH3L', EXTRA_VERSION, len(venue_data), 0, len(song_data), 0, 0)
    venue_table_at = bs.align(out, 4)
    out += bytes(VENUE_EXTRA_SIZE * len(venue_data))
    struct.pack_into('<I', out, extra_at + 12, venue_table_at)
    for vi, vd in enumerate(venue_data):
        rec = [0] * 24
        # snapshots and their light/housing state blocks
        snapshots_at = bs.align(out, 4)
        out += bytes(SNAPSHOT_SIZE * len(vd['snapshot_blocks']))
        for si, (name_key, _idx, lbytes, lcount, hbytes, hcount) in enumerate(vd['snapshot_blocks']):
            lo = bs.align(out, 4)
            out += lbytes
            ho = bs.align(out, 4)
            out += hbytes
            struct.pack_into('<6I', out, snapshots_at + SNAPSHOT_SIZE * si, name_key, lo, lcount, ho, hcount, 0)
        rec[2], rec[3] = snapshots_at, len(vd['snapshot_blocks'])
        # mapping table: 9 moods * 3 perf * (list offset, count)
        mapping_at = bs.align(out, 4)
        out += bytes(8 * len(MOODS) * len(PERFS))
        for mi, mood in enumerate(MOODS):
            for pi in range(len(PERFS)):
                lst = vd['mapping'][mi][pi]
                lo = bs.align(out, 4)
                out += struct.pack(f'<{len(lst)}I', *lst) if lst else b''
                struct.pack_into('<2I', out, mapping_at + (mi * len(PERFS) + pi) * 8, lo, len(lst))
        rec[4] = mapping_at
        rec[5], rec[6] = bs.align(out, 4), vd['marker_count']
        out += vd['markers']
        rec[7], rec[8] = bs.align(out, 4), vd['ped_count']
        out += vd['peds']
        rec[9:17] = struct.unpack('<8I', struct.pack('<8f', *vd['tint']))
        struct.pack_into('<24I', out, venue_table_at + VENUE_EXTRA_SIZE * vi, *rec)
    song_table_at = bs.align(out, 4)
    out += bytes(SONG_EXTRA_SIZE * len(song_data))
    struct.pack_into('<I', out, extra_at + 20, song_table_at)
    for si, (notes, singer) in enumerate(song_data):
        notes_at = bs.align(out, 4)
        for t, note, length, param in notes:
            out += struct.pack('<4i', t, note, length, param)
        struct.pack_into('<4I', out, song_table_at + SONG_EXTRA_SIZE * si, notes_at, len(notes), singer, 0)
    return extra_at
