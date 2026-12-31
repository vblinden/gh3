#!/usr/bin/env python3
"""Pack port/assets/stage.bin from the extracted disc and write port/src/stage_meta.blood.

Layout and verification notes: docs/SCENE.md. Run from the repository root. Reads
expanded/. `python3 tools/build_stage.py check` validates an existing stage.bin.
"""
import glob
import math
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import img
import pak
import qbtext
import scene

VENUES = ['z_party', 'z_dive', 'z_video', 'z_artdeco', 'z_prison', 'z_wikker', 'z_budokan', 'z_hell']
# Single-player camera lists, by the suffix of their name (<venue>_<suffix>). The
# *_2p lists are separate co-op/face-off data and are not packed.
GROUPS = ['cameras', 'cameras_solo', 'cameras_guitar_closeup', 'cameras_drummer', 'cameras_singer',
          'cameras_singer_closeup', 'cameras_bassist', 'cameras_orbit', 'cameras_pan', 'cameras_dolly',
          'cameras_zoom_slow', 'cameras_zoom_fast', 'cameras_zoom_out', 'cameras_vert_drummer',
          'cameras_vert_guitarist', 'cameras_vert_stagerear', 'cameras_vert_stagefront', 'cameras_intro',
          'cameras_fastintro', 'cameras_boss', 'cameras_encore', 'cameras_walk', 'cameras_starpower',
          'cameras_boss_finish', 'cameras_boss_dead', 'cameras_special', 'cameras_stagedive', 'cameras_win',
          'cameras_lose']
# 0 = no type
TYPES = ['', 'closeup', 'mid', 'longshot', 'stage', 'normal', 'demonik']
# Camera target and bone enums, as used in the packed key records.
TARGETS = ['world', 'guitarist', 'bassist', 'vocalist', 'drummer']
BONES = ['', 'bone_chest', 'bone_head', 'bone_pelvis', 'bone_guitar_neck', 'bone_guitar_body']
# The six band start waypoints come first; any other waypoint node follows.
WAYPOINTS = ['guitarist_start', 'vocalist_start', 'bassist_start', 'drummer_start', 'guitarist_player1_start',
             'guitarist_player2_start']

# Blend modes of a leaf, from ALPHA_1: out = ((A - B) * C >> 7) + D
BLEND = {(2, 2, 0, 0): 0,      # source
         (0, 1, 0, 1): 1,      # alpha
         (0, 2, 0, 1): 2,      # add
         (2, 0, 0, 1): 3,      # subtract
         (1, 2, 0, 1): 4,      # destination * source alpha + destination
         (1, 2, 2, 2): 5,      # destination * FIX
         (0, 1, 2, 1): 6,      # lerp by FIX
         (0, 1, 1, 1): 1}      # by destination alpha (no such buffer here)
CLAMP_U, CLAMP_V, ALPHA_TEST, NO_ZTEST, BILLBOARD, TCC, DYNAMIC = 16, 32, 64, 128, 256, 512, 1024
ENV_SHIFT = 20  # leaf flags bits 20..24: stage_extra.ENVS index
CAM_USE_HANDCAM, CAM_CROWD_OFF, CAM_SHADOW_ON, CAM_LINEAR = 1, 2, 4, 8
KEY_LOOKAT, KEY_OFFSET = 1, 2
NONE = 0xFFFFFFFF
LEAF_SIZE, VERTEX_SIZE, TRIANGLE_SIZE = 48, 24, 8
TEX_SIZE, CAMERA_SIZE, GROUP_SIZE, WAYPOINT_SIZE, SONG_SIZE = 16, 272, 8, 32, 24
# High bit of a texture entry's level count: RGBA8888 pixels, no palette.
TEX_DIRECT = 0x80000000
HEADER_SIZE, VENUE_SIZE = 20, 64
VERSION = 1
VERSION2 = 2
HEADER2_SIZE = 28


def one(pattern):
    found = glob.glob(pattern)
    if len(found) != 1:
        raise ValueError(f'{pattern}: {len(found)} files')
    return found[0]


BT32 = [[0,1,4,5,16,17,20,21],[2,3,6,7,18,19,22,23],[8,9,12,13,24,25,28,29],[10,11,14,15,26,27,30,31]]
BT16 = [[0,2,8,10],[1,3,9,11],[4,6,12,14],[5,7,13,15],[16,18,24,26],[17,19,25,27],[20,22,28,30],[21,23,29,31]]
BT8 = [[0,1,4,5,16,17,20,21],[2,3,6,7,18,19,22,23],[8,9,12,13,24,25,28,29],[10,11,14,15,26,27,30,31]]
BT4 = [[0,2,8,10],[1,3,9,11],[4,6,12,14],[5,7,13,15],[16,18,24,26],[17,19,25,27],[20,22,28,30],[21,23,29,31]]
CT32 = [[0,1,4,5,8,9,12,13],[2,3,6,7,10,11,14,15],[16,17,20,21,24,25,28,29],[18,19,22,23,26,27,30,31],[32,33,36,37,40,41,44,45],[34,35,38,39,42,43,46,47],[48,49,52,53,56,57,60,61],[50,51,54,55,58,59,62,63]]
CT16 = [[0,2,8,10,16,18,24,26,1,3,9,11,17,19,25,27],[4,6,12,14,20,22,28,30,5,7,13,15,21,23,29,31],[32,34,40,42,48,50,56,58,33,35,41,43,49,51,57,59],[36,38,44,46,52,54,60,62,37,39,45,47,53,55,61,63],[64,66,72,74,80,82,88,90,65,67,73,75,81,83,89,91],[68,70,76,78,84,86,92,94,69,71,77,79,85,87,93,95],[96,98,104,106,112,114,120,122,97,99,105,107,113,115,121,123],[100,102,108,110,116,118,124,126,101,103,109,111,117,119,125,127]]
CT8 = [
[0,4,16,20,32,36,48,52,2,6,18,22,34,38,50,54],
[8,12,24,28,40,44,56,60,10,14,26,30,42,46,58,62],
[33,37,49,53,1,5,17,21,35,39,51,55,3,7,19,23],
[41,45,57,61,9,13,25,29,43,47,59,63,11,15,27,31],
[96,100,112,116,64,68,80,84,98,102,114,118,66,70,82,86],
[104,108,120,124,72,76,88,92,106,110,122,126,74,78,90,94],
[65,69,81,85,97,101,113,117,67,71,83,87,99,103,115,119],
[73,77,89,93,105,109,121,125,75,79,91,95,107,111,123,127],
[128,132,144,148,160,164,176,180,130,134,146,150,162,166,178,182],
[136,140,152,156,168,172,184,188,138,142,154,158,170,174,186,190],
[161,165,177,181,129,133,145,149,163,167,179,183,131,135,147,151],
[169,173,185,189,137,141,153,157,171,175,187,191,139,143,155,159],
[224,228,240,244,192,196,208,212,226,230,242,246,194,198,210,214],
[232,236,248,252,200,204,216,220,234,238,250,254,202,206,218,222],
[193,197,209,213,225,229,241,245,195,199,211,215,227,231,243,247],
[201,205,217,221,233,237,249,253,203,207,219,223,235,239,251,255]]
CT4 = [
[0,8,32,40,64,72,96,104,2,10,34,42,66,74,98,106,4,12,36,44,68,76,100,108,6,14,38,46,70,78,102,110],
[16,24,48,56,80,88,112,120,18,26,50,58,82,90,114,122,20,28,52,60,84,92,116,124,22,30,54,62,86,94,118,126],
[65,73,97,105,1,9,33,41,67,75,99,107,3,11,35,43,69,77,101,109,5,13,37,45,71,79,103,111,7,15,39,47],
[81,89,113,121,17,25,49,57,83,91,115,123,19,27,51,59,85,93,117,125,21,29,53,61,87,95,119,127,23,31,55,63],
[192,200,224,232,128,136,160,168,194,202,226,234,130,138,162,170,196,204,228,236,132,140,164,172,198,206,230,238,134,142,166,174],
[208,216,240,248,144,152,176,184,210,218,242,250,146,154,178,186,212,220,244,252,148,156,180,188,214,222,246,254,150,158,182,190],
[129,137,161,169,193,201,225,233,131,139,163,171,195,203,227,235,133,141,165,173,197,205,229,237,135,143,167,175,199,207,231,239],
[145,153,177,185,209,217,241,249,147,155,179,187,211,219,243,251,149,157,181,189,213,221,245,253,151,159,183,191,215,223,247,255],
[256,264,288,296,320,328,352,360,258,266,290,298,322,330,354,362,260,268,292,300,324,332,356,364,262,270,294,302,326,334,358,366],
[272,280,304,312,336,344,368,376,274,282,306,314,338,346,370,378,276,284,308,316,340,348,372,380,278,286,310,318,342,350,374,382],
[321,329,353,361,257,265,289,297,323,331,355,363,259,267,291,299,325,333,357,365,261,269,293,301,327,335,359,367,263,271,295,303],
[337,345,369,377,273,281,305,313,339,347,371,379,275,283,307,315,341,349,373,381,277,285,309,317,343,351,375,383,279,287,311,319],
[448,456,480,488,384,392,416,424,450,458,482,490,386,394,418,426,452,460,484,492,388,396,420,428,454,462,486,494,390,398,422,430],
[464,472,496,504,400,408,432,440,466,474,498,506,402,410,434,442,468,476,500,508,404,412,436,444,470,478,502,510,406,414,438,446],
[385,393,417,425,449,457,481,489,387,395,419,427,451,459,483,491,389,397,421,429,453,461,485,493,391,399,423,431,455,463,487,495],
[401,409,433,441,465,473,497,505,403,411,435,443,467,475,499,507,405,413,437,445,469,477,501,509,407,415,439,447,471,479,503,511]]


def gs_addr(psm, w, h, x, y):
    """Byte address (PSMT4: nibble address) in GS local memory, page base 0, TBW from width."""
    tbw = max(1, w // 64)
    if psm == 0:  # PSMCT32
        page = (y >> 5) * tbw + (x >> 6)
        block = BT32[(y >> 3) & 3][(x >> 3) & 7]
        return page * 8192 + block * 256 + CT32[y & 7][x & 7] * 4
    if psm == 2:  # PSMCT16
        page = (y >> 6) * tbw + (x >> 6)
        block = BT16[(y >> 3) & 7][(x >> 4) & 3]
        return page * 8192 + block * 256 + CT16[y & 7][x & 15] * 2
    if psm == 19:  # PSMT8
        page = (y >> 6) * max(1, tbw >> 1) + (x >> 7)
        block = BT8[(y >> 4) & 3][(x >> 4) & 7]
        return page * 8192 + block * 256 + CT8[y & 15][x & 15]
    if psm == 20:  # PSMT4, in nibbles
        page = (y >> 7) * max(1, tbw >> 1) + (x >> 7)
        block = BT4[(y >> 4) & 7][(x >> 5) & 3]
        return page * 16384 + block * 512 + CT4[y & 15][x & 31]
    raise ValueError(f'pixel format {psm}')


PSM_BLOCK = {0: (8, 8), 2: (16, 8), 19: (16, 16), 20: (32, 16)}
_P6_CACHE = {}


def psm4_view(w, h):
    """PSMCT32 readback dimensions of one PSMT4 level, or None for a linear chunk.

    The GS swizzle conversion only defines a view when the physical block set of
    the PSMCT32 rectangle matches the PSMT4 rectangle. For the sizes used by the
    game this view is unique; partial blocks (e.g. 16x16) are stored linearly.
    """
    key = (w, h)
    if key in _P6_CACHE:
        return _P6_CACHE[key]
    native = set()
    for y in range(h):
        for x in range(w):
            native.add(gs_addr(20, w, h, x, y) >> 1)
    result = None
    if len(native) % 4 == 0:
        words = len(native) // 4
        found = []
        for vw in (1 << k for k in range(1, 12)):
            if words % vw:
                continue
            vh = words // vw
            if vh < 1 or vh & (vh - 1):
                continue
            view = set()
            for v in range(vh):
                for u in range(vw):
                    a = gs_addr(0, vw, vh, u, v)
                    view.update(range(a, a + 4))
            if view == native:
                found.append((vw, vh))
        if len(found) == 1:
            result = found[0]
    _P6_CACHE[key] = result
    return result


def unswizzle_level(psm, w, h, data):
    """Native-row-major bytes of one mip level from its .tex swizzled chunk.

    .tex pixel data is stored as the PSMCT32 view of the native texture (the
    TextureSwizzling.pdf method). Levels too small for a block view are linear.
    """
    if psm == 0:
        return data[:w * h * 4]
    if psm == 19:
        view = (max(1, w // 2), max(1, h // 2))
    elif psm == 2:
        view = (w, max(1, h // 2))
    elif psm == 20:
        view = psm4_view(w, h)
    else:
        raise ValueError(f'pixel format {psm}')
    if view is not None:
        vw, vh = view
        inv = {}
        for v in range(vh):
            for u in range(vw):
                a = gs_addr(0, vw, vh, u, v)
                for k in range(4):
                    inv[a + k] = (v * vw + u) * 4 + k
        if psm == 19:
            out = bytearray(w * h)
            ok = True
            for y in range(h):
                for x in range(w):
                    i = inv.get(gs_addr(19, w, h, x, y))
                    if i is None:
                        ok = False
                        break
                    out[y * w + x] = data[i] if i < len(data) else 0
                if not ok:
                    break
            if ok:
                return bytes(out)
        elif psm == 20:
            out = bytearray(w * h)
            ok = True
            for y in range(h):
                for x in range(w):
                    na = gs_addr(20, w, h, x, y)
                    i = inv.get(na >> 1)
                    if i is None:
                        ok = False
                        break
                    out[y * w + x] = (data[i] >> (4 * (na & 1))) & 15 if i < len(data) else 0
                if not ok:
                    break
            if ok:
                return bytes(out)
        elif psm == 2:
            out = bytearray(w * h * 2)
            ok = True
            for y in range(h):
                for x in range(w):
                    a = gs_addr(2, w, h, x, y)
                    for k in range(2):
                        i = inv.get(a + k)
                        if i is None:
                            ok = False
                            break
                        out[(y * w + x) * 2 + k] = data[i] if i < len(data) else 0
                    if not ok:
                        break
                if not ok:
                    break
            if ok:
                return bytes(out)
    # Linear fallback: mip levels smaller than a block (and PSM4 partial blocks).
    if psm == 19:
        return data[:w * h]
    if psm == 20:
        out = bytearray(w * h)
        for i in range(w * h):
            b = data[i >> 1] if (i >> 1) < len(data) else 0
            out[i] = (b & 15) if not (i & 1) else (b >> 4)
        return bytes(out)
    return data[:w * h * 2]


class Dictionary:
    """A venue .tex dictionary. Counts from the header are entries and texture records."""

    def __init__(self, data, label):
        self.data, self.label = data, label
        version, count, groups, dma_at, data_at = struct.unpack_from('<HHIII', data, 0)
        if version != 6:
            raise ValueError(f'{label}: dictionary version {version}')
        group_at = 0x10 + 0x50 * count
        if dma_at != group_at + 0x40 * groups or not (dma_at <= data_at <= len(data)):
            raise ValueError(f'{label}: dictionary header')
        self.count, self.groups, self.data_at = count, groups, data_at
        self.entries = []
        for i in range(count):
            e = struct.unpack_from('<20I', data, 0x10 + 0x50 * i)
            first, n = e[16], e[15]
            if first + n > groups:
                raise ValueError(f'{label}: entry {i} range')
            priority = struct.unpack('<f', struct.pack('<I', e[1]))[0]
            self.entries.append((priority, first, n))
        self.textures = [struct.unpack_from('<4I2Q8I', data, group_at + 0x40 * g) for g in range(groups)]
        # Validate every record and byte of the dictionary with the existing decoder.
        img.decode_tex(data)
        self.decoded = {}

    def find(self, entry, tex0):
        """(texture record index, priority) of `tex0` inside dictionary entry `entry`."""
        if not 0 <= entry < self.count:
            raise ValueError(f'{self.label}: entry {entry} out of range')
        priority, first, n = self.entries[entry]
        matches = [i for i in range(first, first + n) if self.textures[i][4] == tex0]
        if len(matches) != 1:
            raise ValueError(f'{self.label}: TEX0 {tex0:#x} matches {len(matches)} records in entry {entry}')
        return matches[0], priority

    def decode(self, i):
        """(width, height, levels, palette): indexed levels + 256 entries, or RGBA levels + None."""
        if i in self.decoded:
            return self.decoded[i]
        w = self.textures[i]
        pix_at, pix_size, clut_at, clut_size = w[8:12]
        psm, width, height, cpsm = img.tex0(w[4])
        if not width or not height or width > 0xFFFF or height > 0xFFFF:
            raise ValueError(f'{self.label}: texture {i} size {width}x{height}')
        if psm not in PSM_BLOCK:
            raise ValueError(f'{self.label}: texture {i} pixel format {psm:#x}')
        if psm in (img.PSMT8, img.PSMT4):
            entries = 256 if psm == img.PSMT8 else 16
            need = entries * img.BITS[cpsm] // 8
            if clut_size != need:
                raise ValueError(f'{self.label}: texture {i} CLUT is {clut_size} bytes, need {need}')
            start = self.data_at + clut_at
            if start + clut_size > len(self.data):
                raise ValueError(f'{self.label}: texture {i} CLUT past the end')
            palette = img.colours(self.data[start:start + clut_size], cpsm)
            if len(palette) != entries:
                raise ValueError(f'{self.label}: texture {i} palette')
            if psm == img.PSMT8:
                palette = [palette[(k & 0xE7) | (k & 8) << 1 | (k & 16) >> 1] for k in range(256)]
            else:
                palette += [bytes(4)] * (256 - 16)
            levels, done = [], 0
            start = self.data_at + pix_at
            if start + pix_size > len(self.data):
                raise ValueError(f'{self.label}: texture {i} pixels past the end')
            while done < pix_size and len(levels) < 7:
                lw, lh = max(1, width >> len(levels)), max(1, height >> len(levels))
                size = img.level_bytes(lw, lh, psm)
                if done + size > pix_size:
                    raise ValueError(f'{self.label}: texture {i} mip chain size')
                raw = self.data[start + done:start + done + size]
                texels = unswizzle_level(psm, lw, lh, raw)
                if len(texels) != lw * lh:
                    raise ValueError(f'{self.label}: texture {i} level {len(levels)} has {len(texels)} of {lw * lh} texels')
                if max(texels, default=0) >= len(palette):
                    raise ValueError(f'{self.label}: texture {i} texel outside the palette')
                levels.append(texels)
                done += size
            if done != pix_size or not levels:
                raise ValueError(f'{self.label}: texture {i} mip chain is {done} of {pix_size} bytes')
            result = width, height, levels, b''.join(palette)
        else:
            if clut_size:
                raise ValueError(f'{self.label}: texture {i} direct colour with a CLUT')
            levels, done = [], 0
            start = self.data_at + pix_at
            if start + pix_size > len(self.data):
                raise ValueError(f'{self.label}: texture {i} pixels past the end')
            while done < pix_size and len(levels) < 7:
                lw, lh = max(1, width >> len(levels)), max(1, height >> len(levels))
                size = img.level_bytes(lw, lh, psm)
                if done + size > pix_size:
                    raise ValueError(f'{self.label}: texture {i} mip chain size')
                raw = self.data[start + done:start + done + size]
                texels = unswizzle_level(psm, lw, lh, raw)
                need = lw * lh * img.BITS[psm] // 8
                if len(texels) < need:
                    raise ValueError(f'{self.label}: texture {i} level {len(levels)} short')
                levels.append(b''.join(img.colours(texels[:need], psm)))
                done += size
            if done != pix_size or not levels:
                raise ValueError(f'{self.label}: texture {i} mip chain is {done} of {pix_size} bytes')
            result = width, height, levels, None
        self.decoded[i] = result
        return result


def node_array(venue):
    """(name key -> node struct with its compressed part expanded) from the venue and gfx scripts."""
    nodes = {}
    for name in (f'{venue}.qb.q', f'{venue}_gfx.qb.q'):
        path = one(f'expanded/q/zones/*/*/ones/{venue}/{name}')
        globals_ = qbtext.read(path)
        arrays = [k for k in globals_ if isinstance(globals_[k], list) and k.endswith('nodearray')]
        if len(arrays) != 1:
            raise ValueError(f'{path}: node arrays {arrays}')
        for node in globals_[arrays[0]]:
            if not isinstance(node, dict) or 'name' not in node:
                raise ValueError(f'{path}: bad node')
            for ref in node.refs:
                if ref not in globals_ or not isinstance(globals_[ref], dict):
                    raise ValueError(f'{path}: bad compressed node {ref}')
                for key, value in globals_[ref].items():
                    node.setdefault(key, value)
            key = pak.qbkey(str(node['name']))
            if key in nodes and (nodes[key].get('pos') != node.get('pos') or
                                 nodes[key].get('angles') != node.get('angles')):
                raise ValueError(f'{path}: conflicting node {node["name"]}')
            nodes[key] = node
    return nodes


def waypoints(venue, nodes):
    """All waypoint nodes, the six band starts first, then the rest sorted by key."""
    found = {}
    for key, node in nodes.items():
        if node.get('class') == 'waypoint':
            if 'pos' not in node:
                raise ValueError(f'{venue}: waypoint {node.get("name")} has no pos')
            found[key] = node
    required = [pak.qbkey(f'{venue}_trg_waypoint_{suffix}') for suffix in WAYPOINTS]
    for key, suffix in zip(required, WAYPOINTS):
        if key not in found:
            raise ValueError(f'{venue}: missing waypoint {suffix}')
    order = required + sorted(k for k in found if k not in required)
    out = bytearray()
    for key in order:
        node = found[key]
        pos = node['pos']
        angles = node.get('angles', (0.0, 0.0, 0.0))
        if len(pos) != 3 or len(angles) != 3:
            raise ValueError(f'{venue}: waypoint {node["name"]} shape')
        out += struct.pack('<I3f3fI', key, *pos, *angles, 0)
    return bytes(out), len(order)


def leaf_regs(leaf):
    """The four GS registers used for drawing a leaf. They must not change between batches."""
    out = {}
    for batch in leaf['batches']:
        for r in (0x06, 0x42, 0x47, 0x08):
            if r in batch['gs']:
                v = batch['gs'][r]
                if r in out and out[r] != v:
                    raise ValueError(f'leaf {leaf["name"]:08x}: GS register {r:#x} changes across batches')
                out[r] = v
    return out.get(0x06), out.get(0x42, 0x0A), out.get(0x47, 0x50000), out.get(0x08, 0)


def leaf_state(leaf):
    """(TEX0 or None, drawing flags, alpha test method, aref, fix)."""
    tex0, alpha, test, clamp = leaf_regs(leaf)
    a, b, c, d = (alpha >> s & 3 for s in (0, 2, 4, 6))
    if (a, b, c, d) not in BLEND:
        raise ValueError(f'leaf {leaf["name"]:08x}: ALPHA_1 ABC/ABD {a},{b},{c},{d}')
    blend = BLEND[(a, b, c, d)]
    fix = alpha >> 32 & 0xFF
    if alpha >> 40:
        raise ValueError(f'leaf {leaf["name"]:08x}: ALPHA_1 FIX {alpha >> 32:#x}')
    flags = blend | (CLAMP_U if clamp & 3 else 0) | (CLAMP_V if clamp >> 2 & 3 else 0)
    if tex0 is not None and tex0 >> 34 & 1:
        flags |= TCC
    method = aref = 0
    if test & 1:
        method, aref = test >> 1 & 7, test >> 4 & 0xFF
        if method not in (5, 6):
            raise ValueError(f'leaf {leaf["name"]:08x}: alpha test method {method}')
        flags |= ALPHA_TEST
    if test >> 17 & 3 == 1:
        flags |= NO_ZTEST
    if leaf['flags'] & scene.BILLBOARD:
        flags |= BILLBOARD
    return tex0, flags, method, aref, fix


def billboard_quads(leaf):
    """Decode a BILLBOARD leaf into quads of four local corners.

    The four XYZ2 records hold a pivot, half extents, a small offset and an up
    axis (the offset and axis are not used here; see docs/SCENE.md). UV pairs that
    form a rectangle keep their original mapping. The two Lamp_rope sprites do
    not; their UVs are reduced to a bounding rectangle as a marked guess.
    """
    if len(leaf['batches']) == 0:
        return
    for batch in leaf['batches']:
        uvs = colours = places = None
        for slot, (c, imm, mode, values) in batch['attrs'].items():
            reg = batch['regs'][slot]
            if reg == scene.GIF_ST:
                uvs = [struct.unpack('<2f', struct.pack('<2i', *v)) for v in values]
            elif reg == scene.GIF_RGBA:
                colours = values
            elif reg == scene.GIF_XYZ2:
                places = [struct.unpack('<4f', struct.pack('<4i', *v)) for v in values]
            else:
                raise ValueError(f'billboard leaf {leaf["name"]:08x}: attribute register {reg}')
        if uvs is None or colours is None or places is None:
            raise ValueError(f'billboard leaf {leaf["name"]:08x}: missing attribute')
        if len(uvs) != len(places) or len(colours) != len(places) or len(places) % 4:
            raise ValueError(f'billboard leaf {leaf["name"]:08x}: {len(places)} records')
        for q in range(0, len(places), 4):
            pivot = places[q][:3]
            half = (places[q + 1][0], places[q + 1][1])
            uv4 = uvs[q:q + 4]
            col4 = colours[q:q + 4]
            us, vs = [u for u, _v in uv4], [v for _u, v in uv4]
            umin, umax, vmin, vmax = min(us), max(us), min(vs), max(vs)
            e = 1e-5
            rect = (all(abs(u - umin) < e or abs(u - umax) < e for u in us) and
                    all(abs(v - vmin) < e or abs(v - vmax) < e for v in vs) and
                    sum(abs(u - umin) < e for u in us) == 2 and sum(abs(v - vmin) < e for v in vs) == 2)
            sx, sy = half
            if rect:
                corners = {}
                for uv, col in zip(uv4, col4):
                    x = -sx if abs(uv[0] - umax) < e else sx
                    y = sy if abs(uv[1] - vmin) < e else -sy
                    corners[(x, y)] = (uv, col)
                if len(corners) != 4:
                    raise ValueError(f'billboard leaf {leaf["name"]:08x}: repeated UV corner')
            else:
                uv00, uv10, uv01, uv11 = (umax, vmin), (umin, vmin), (umax, vmax), (umin, vmax)
                corners = {(-sx, sy): (uv00, col4[0]), (sx, sy): (uv10, col4[0]),
                           (-sx, -sy): (uv01, col4[0]), (sx, -sy): (uv11, col4[0])}
            ordered = []
            for x, y in ((-sx, sy), (sx, sy), (-sx, -sy), (sx, -sy)):
                uv, col = corners[(x, y)]
                if len(col) == 3:
                    col = (*col, 128)
                if len(col) != 4 or any(not 0 <= c <= 255 for c in col):
                    raise ValueError(f'billboard leaf {leaf["name"]:08x}: colour')
                ordered.append(((x, y, 0.0), uv, col))
            yield pivot, ordered


def smooth_texture(texture, scale=4):
    """A paletted texture's top level, enlarged with bilinear filtering and
    mapped back to its own palette, so that nearest sampling looks filtered."""
    width, height, levels, palette = texture
    if palette is None:
        return texture
    entries = [tuple(palette[i * 4:i * 4 + 4]) for i in range(256)]
    top = levels[0]
    seen = {}

    def nearest_entry(c):
        if c not in seen:
            seen[c] = min(range(256), key=lambda i: sum((a - b) ** 2 for a, b in zip(entries[i], c)))
        return seen[c]

    out = bytearray(width * scale * height * scale)
    for y in range(height * scale):
        v = (y + 0.5) / scale - 0.5
        y0 = math.floor(v)
        fy = v - y0
        for x in range(width * scale):
            u = (x + 0.5) / scale - 0.5
            x0 = math.floor(u)
            fx = u - x0
            a, b, c, d = (entries[top[(y0 + j) % height * width + (x0 + i) % width]] for j in (0, 1) for i in (0, 1))
            mixed = tuple(int((a[k] * (1 - fx) + b[k] * fx) * (1 - fy) + (c[k] * (1 - fx) + d[k] * fx) * fy + 0.5)
                          for k in range(4))
            out[y * width * scale + x] = nearest_entry(mixed)
    return width * scale, height * scale, [bytes(out)], palette


def venue_geometry(venue):
    """Packed leaf/vertex/triangle bytes, textures, waypoints and counts for one venue."""
    import stage_extra
    records = list(pak.read_pak(f'expanded/zones/{venue}/{venue}.pak.ps2'))
    tex_by_key = {k[0]: d for e, _n, k, d in records if e == '.tex'}
    geoms = [(k, d) for e, _n, k, d in records if e == '.geom']
    if not geoms:
        raise ValueError(f'{venue}: no .geom')
    nodes = node_array(venue)
    dictionaries = {}
    dict_order = {}
    textures, used_tex = [], {}
    points, point_count = waypoints(venue, nodes)
    parts, order = [], 0
    hidden = skipped = billboard_count = 0
    leaf_info = []

    def get_texture(dictionary, rec):
        key = (id(dictionary), rec)
        if key not in used_tex:
            used_tex[key] = len(textures)
            textures.append(dictionary.decode(rec))
        return used_tex[key]

    for keys, geom in geoms:
        parent = keys[3]
        if parent not in tex_by_key:
            raise ValueError(f'{venue}: .geom has no parent .tex {parent:#x}')
        if parent not in dictionaries:
            dictionaries[parent] = Dictionary(tex_by_key[parent], f'{venue}/{parent:08x}.tex')
            dict_order[parent] = len(dict_order)
        dictionary = dictionaries[parent]
        leaves, _stats = scene.read_geom(geom)
        for leaf in leaves:
            node = nodes.get(leaf['name'])
            if node is None:
                raise ValueError(f'{venue}: leaf {leaf["name"]:08x} is in no node array')
            dynamic = 'createdatstart' not in node
            hidden += dynamic
            if not leaf['batches']:
                skipped += 1
                continue
            tex0, flags, method, aref, fix = leaf_state(leaf)
            if dynamic:
                flags |= DYNAMIC
            flags |= stage_extra.env_id(node) << ENV_SHIFT
            group = leaf['group'] - 1
            texture, priority = NONE, 0.0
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
                for pivot, corners in billboard_quads(leaf):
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
            for p, uv, rgba, _normal in vertices:
                if uv is None:
                    uv = (0.0, 0.0)  # the 16x16 white texture with no ST stream
                if rgba is None:
                    raise ValueError(f'leaf {leaf["name"]:08x}: no vertex colour')
                if len(rgba) == 3:
                    # V3-8 vertex colour: RGB only, 0x80 alpha is the PS2 convention (guess).
                    rgba = (*rgba, 128)
                if len(rgba) != 4 or any(not 0 <= c <= 255 for c in rgba):
                    raise ValueError(f'leaf {leaf["name"]:08x}: vertex colour {rgba}')
                dist = math.sqrt((p[0] - cx) ** 2 + (p[1] - cy) ** 2 + (p[2] - cz) ** 2)
                if dist > radius * 1.01 + 0.01:
                    raise ValueError(f'leaf {leaf["name"]:08x}: vertex outside sphere ({dist} > {radius})')
                flat.append((p, uv, rgba))
            parts.append((key, leaf['sphere'], flat, triangles, state))

    # The crowd cards round a venue's edge fill the view from some cameras, where
    # nearest sampling shows their texels as blocks. The PS2 filters them; the
    # renderer's filter is too slow for that much screen, so do it here once.
    cards = {pak.qbkey(f'{venue}_g_crowd_periph{n}') for n in ('', '01', '02', '03', '04', '05', '06')}
    for i in sorted({state[0] for *_rest, state in parts if state[2] in cards and state[0] != NONE}):
        textures[i] = smooth_texture(textures[i])
    parts.sort(key=lambda p: p[0])
    out_leaves, out_vertices, out_triangles = bytearray(), bytearray(), bytearray()
    vertex_count = triangle_count = 0
    for _key, sphere, vertices, triangles, (texture, flags, name, ref) in parts:
        if len(vertices) > 0xFFFF or vertex_count + len(vertices) > 0x10000:
            raise ValueError(f'{venue}: too many vertices for 16-bit indices')
        leaf_info.append((vertex_count, len(vertices), triangle_count, len(triangles), flags))
        out_leaves += struct.pack('<4f8I', *sphere, vertex_count, len(vertices), triangle_count, len(triangles),
                                  texture, flags, name, ref)
        for position, uv, rgba in vertices:
            out_vertices += struct.pack('<5f4B', *position, *uv, *rgba)
        for t in triangles:
            if any(i < 0 or i >= len(vertices) for i in t):
                raise ValueError(f'{venue}: triangle index out of range')
            out_triangles += struct.pack('<4H', *t, 0)
        vertex_count += len(vertices)
        triangle_count += len(triangles)
    counts = {'leaves': len(parts), 'vertices': vertex_count, 'triangles': triangle_count,
              'dynamic': hidden, 'skipped': skipped, 'billboards': billboard_count,
              'textures': len(textures), 'waypoints': point_count, 'geoms': len(geoms)}
    return bytes(out_leaves), bytes(out_vertices), bytes(out_triangles), textures, points, counts, leaf_info


def enum_index(names, value, what):
    text = str(value).lower()
    if text not in names:
        raise ValueError(f'unknown {what} {value!r}')
    return names.index(text)


def key_record(key):
    """One camera position (56 bytes) and its 2-bit key flag."""
    if not isinstance(key, dict):
        raise ValueError('camera key is not a struct')
    for field in ('pos', 'quat', 'fov'):
        if field not in key:
            raise ValueError(f'camera key lacks {field}')
    pos = [float(v) for v in key['pos']]
    if len(pos) != 3:
        raise ValueError('camera pos')
    q = [float(v) for v in key['quat']]
    if len(q) != 3:
        raise ValueError('camera quat')
    x, y, z = q
    norm = x * x + y * y + z * z
    if norm > 1.0 + 1e-6:
        raise ValueError(f'camera quat {q} longer than 1')
    w = math.sqrt(max(0.0, 1.0 - norm))
    fov = float(key['fov'])
    lockbone = str(key.get('locktobone', '')).lower()
    # CCameraKeyframe::RefreshFromStructure 0x20baa0: fov * 0.75 for a world
    # camera, unchanged for the guitar neck/body bones.
    if lockbone not in ('bone_guitar_neck', 'bone_guitar_body'):
        fov *= 0.75
    # Same function: name Guitar_Neck_Normal shifts pos.x by 0.2.
    if str(key.get('name', '')).lower() == 'guitar_neck_normal':
        pos[0] += 0.2
    lockto = enum_index(TARGETS, key.get('lockto', 'world'), 'lockto target')
    locktobone = enum_index(BONES, str(key.get('locktobone', '')).lower(), 'locktobone')
    lookat = enum_index(TARGETS, key.get('lookat', 'world'), 'lookat target')
    lookatbone = enum_index(BONES, str(key.get('lookatbone', '')).lower(), 'lookatbone')
    if lookat == 0:
        lookatbone = 0
    offset = key.get('screenoffset')
    if offset is None:
        ox = oy = 0.0
        has_offset = False
    else:
        if len(offset) != 2:
            raise ValueError('screenoffset')
        ox, oy = float(offset[0]), float(offset[1])
        has_offset = True
    flags = (KEY_LOOKAT if lookat != 0 else 0) | (KEY_OFFSET if has_offset else 0)
    data = struct.pack('<10f4I', *pos, x, y, z, w, fov, ox, oy, lockto, locktobone, lookat, lookatbone)
    return data, flags


def camera_record(cam, controls):
    if not isinstance(cam, dict):
        raise ValueError('camera is not a struct')
    params = cam.get('params', {})
    if not isinstance(params, dict):
        raise ValueError('camera params')
    merged = dict(cam)
    merged.update(params)
    control_name = str(merged.get('controlscript', ''))
    if not control_name:
        raise ValueError('camera lacks ControlScript')
    controls.add(control_name.lower())
    control = pak.qbkey(control_name)
    kind = enum_index(TYPES, str(merged.get('type', '')), 'camera type')
    flags = 0
    for bit, name in ((CAM_USE_HANDCAM, 'usehandcam'), (CAM_CROWD_OFF, 'crowdoff'), (CAM_SHADOW_ON, 'shadowon')):
        if name in merged:
            flags |= bit
    if str(merged.get('motion', '')).lower() == 'linear':
        flags |= CAM_LINEAR
    if 'keyframes' in merged:
        keys = merged['keyframes']
        if not isinstance(keys, list):
            raise ValueError('camera keyframes')
    else:
        keys = [merged[n] for n in ('cam1', 'cam2', 'cam3', 'cam4') if n in merged]
        if not keys and 'pos' in merged:
            keys = [merged]
        elif not keys:
            keys = []
    if len(keys) > 4:
        raise ValueError(f'camera has {len(keys)} keys')
    packed, key_flags = [], 0
    for i, k in enumerate(keys):
        data, f = key_record(k)
        packed.append(data)
        key_flags |= f << (2 * i)
    count = len(packed)
    packed += [bytes(56)] * (4 - count)
    head = struct.pack('<4I', kind, control, flags, count | key_flags << 8)
    stepdir = merged.get('stepdir', (0.0, 0.0, 0.0))
    if len(stepdir) != 3:
        raise ValueError('camera stepdir')
    numbers = struct.pack('<8f', float(merged.get('orbitangle', 0)), float(merged.get('steptime', 0)),
                          float(merged.get('stepnum', 0)), float(merged.get('finalrottime', 0)),
                          *(float(x) for x in stepdir), float(merged.get('gpu', 0)))
    return head + numbers + b''.join(packed)


def venue_cameras(venue, controls):
    globals_ = qbtext.read(one(f'expanded/q/zones/*/*/ones/{venue}/{venue}_cameras.qb.q'))
    actual = {k for k in globals_ if k.startswith(venue + '_cameras') and not k.endswith('_2p')}
    expected = {f'{venue}_{suffix}' for suffix in GROUPS}
    if actual != expected:
        raise ValueError(f'{venue}: camera arrays differ: missing {sorted(expected - actual)}, '
                         f'extra {sorted(actual - expected)}')
    groups, cameras = bytearray(), bytearray()
    count = 0
    for suffix in GROUPS:
        found = globals_[f'{venue}_{suffix}']
        if not isinstance(found, list):
            raise ValueError(f'{venue}_{suffix}: not an array')
        groups += struct.pack('<2I', count, len(found))
        for cam in found:
            cameras += camera_record(cam, controls)
            count += 1
    return bytes(groups), bytes(cameras), count


def song_cameras():
    """(song key, camera notes (time, note, length), downbeat times) for every song."""
    paths = sorted(glob.glob('expanded/q/songs/*/data/songs/*.mid.qb.q'))
    if not paths:
        raise ValueError('no song mid.qb.q files')
    songs = []
    for path in paths:
        song = os.path.basename(path)[:-len('.mid.qb.q')]
        text = open(path, encoding='latin1').read()
        arrays = {}
        for suffix in ('cameras_notes', 'lightshow_notes'):
            full = f'{song}_{suffix}'
            start = -1
            for name in (full, f'0x{pak.qbkey(full):08x}'):
                start = text.find(f'\n{name} = [')
                if start >= 0:
                    break
            if start < 0:
                raise ValueError(f'{path}: no {full}')
            end = re.compile(r'^(?:\S+ = |script )', re.M).search(text, start + len(full) + 3)
            toks = qbtext.tokens(text[start:end.start() if end else len(text)])
            arrays[suffix] = qbtext.value(toks, 2)[0]
        notes = []
        for row in arrays['cameras_notes']:
            if not isinstance(row, list) or len(row) != 3 or not all(isinstance(x, int) for x in row):
                raise ValueError(f'{path}: bad camera note {row}')
            notes.append(tuple(row))
        beats = []
        light_notes = []
        for row in arrays['lightshow_notes']:
            # Script events are [time, note, length] or [time, note, length, param].
            if (not isinstance(row, list) or len(row) < 2 or
                    not all(isinstance(x, int) for x in row)):
                raise ValueError(f'{path}: bad lightshow note {row}')
            param = row[3] if len(row) > 3 else 0
            light_notes.append((row[0], row[1], row[2] if len(row) > 2 else 0, param))
            if row[1] == 58:
                beats.append(row[0])
        if not notes and not (song.startswith('tutorial_') or song.startswith('synctest')):
            raise ValueError(f'{path}: playable song has no camera notes')
        if [r[0] for r in notes] != sorted(r[0] for r in notes):
            raise ValueError(f'{path}: camera notes out of order')
        if beats != sorted(beats):
            raise ValueError(f'{path}: downbeats out of order')
        songs.append((pak.qbkey(song), notes, beats, light_notes))
    return songs


def song_singers():
    """{song QbKey: singer kind} from permanent_songlist_props in songlist.qb.q.

    0 male (default), 1 female, 2 bret, 3 none.
    """
    path = 'expanded/q/pak/qb_b/cripts/guitar/songlist.qb.q'
    text = open(path, encoding='latin1').read()
    out = {}
    for m in re.finditer(r'\n\t([A-Za-z0-9_]+)\s*=\s*\{(.*?)\n\t\}', text, re.S):
        name, block = m.group(1), m.group(2)
        sm = re.search(r'\bsinger\s*=\s*\'?([A-Za-z0-9_]+)', block)
        if not sm:
            continue
        v = sm.group(1).lower()
        kind = {'female': 1, 'bret': 2, 'none': 3}.get(v, 0)
        out[pak.qbkey(name)] = kind
    return out


def align(out, to=4):
    out += bytes(-len(out) % to)
    return len(out)


def validate_stage(data):
    """Check every offset, count and referenced range; every other byte must be zero padding."""
    def need(ok, msg):
        if not ok:
            raise ValueError(msg)
    def ru32(o):
        need(0 <= o <= len(data) - 4, f'u32 at {o:#x}')
        return struct.unpack_from('<I', data, o)[0]
    def ri32(o):
        need(0 <= o <= len(data) - 4, f'i32 at {o:#x}')
        return struct.unpack_from('<i', data, o)[0]
    def rf32(o):
        need(0 <= o <= len(data) - 4, f'f32 at {o:#x}')
        v = struct.unpack_from('<f', data, o)[0]
        need(math.isfinite(v), f'non-finite float at {o:#x}')
        return v
    def span(s, e, what):
        need(0 <= s <= e <= len(data), f'{what} {s:#x}..{e:#x} outside {len(data)}')
        if e > s:
            spans.append((s, e, what))
    need(len(data) >= HEADER_SIZE, 'short stage.bin')
    need(data[:4] == b'GH3S', 'bad magic')
    version, venues, songs, songs_at = (ru32(4), ru32(8), ru32(12), ru32(16))
    need(version in (VERSION, VERSION2), f'version {version}')
    need(venues > 0, 'no venues')
    base = HEADER_SIZE if version == VERSION else HEADER2_SIZE
    spans = []
    span(0, base + venues * VENUE_SIZE, 'header and venue table')
    need(base + venues * VENUE_SIZE <= len(data), 'venue table runs past end')
    summary = {'venues': venues, 'songs': songs, 'leaves': 0, 'vertices': 0, 'triangles': 0,
               'textures': 0, 'cameras': 0, 'groups': 0, 'waypoints': 0}
    for v in range(venues):
        at = base + v * VENUE_SIZE
        fields = [ru32(at + 4 * i) for i in range(16)]
        key, leaf_at, leaf_n, vert_at, vert_n, tri_at, tri_n, tex_at, tex_n, cam_at, cam_n, \
            grp_at, grp_n, wp_at, wp_n, reserved = fields
        need(reserved == 0, f'venue {v}: reserved field')
        need(key != 0, f'venue {v}: empty key')
        need(leaf_n < 0x10000 and vert_n < 0x10000 and tri_n < 0x100000, f'venue {v}: counts')
        span(leaf_at, leaf_at + leaf_n * LEAF_SIZE, f'venue {v} leaves')
        span(vert_at, vert_at + vert_n * VERTEX_SIZE, f'venue {v} vertices')
        span(tri_at, tri_at + tri_n * TRIANGLE_SIZE, f'venue {v} triangles')
        span(tex_at, tex_at + tex_n * TEX_SIZE, f'venue {v} textures')
        span(cam_at, cam_at + cam_n * CAMERA_SIZE, f'venue {v} cameras')
        span(grp_at, grp_at + grp_n * GROUP_SIZE, f'venue {v} groups')
        span(wp_at, wp_at + wp_n * WAYPOINT_SIZE, f'venue {v} waypoints')
        need(leaf_at % 16 == 0 and vert_at % 16 == 0 and tri_at % 16 == 0, f'venue {v}: alignment')
        need(tex_at % 16 == 0 and cam_at % 16 == 0, f'venue {v}: alignment')
        # textures
        for i in range(tex_n):
            e = tex_at + i * TEX_SIZE
            pix_at, pal_at, width, height, levels = struct.unpack_from('<2I2HI', data, e)
            direct = bool(levels & TEX_DIRECT)
            nlevels = levels & ~TEX_DIRECT
            need(width > 0 and height > 0 and 1 <= nlevels <= 7, f'venue {v} texture {i}: header')
            if direct:
                need(pal_at == NONE, f'venue {v} texture {i}: direct texture has a palette')
                total = sum(max(1, width >> k) * max(1, height >> k) * 4 for k in range(nlevels))
            else:
                span(pal_at, pal_at + 1024, f'venue {v} texture {i} palette')
                total = sum(max(1, width >> k) * max(1, height >> k) for k in range(nlevels))
            span(pix_at, pix_at + total, f'venue {v} texture {i} pixels')
        # leaves, vertices and triangles
        for i in range(leaf_n):
            e = leaf_at + i * LEAF_SIZE
            for k in range(4):
                rf32(e + 4 * k)
            vstart, vcount, tstart, tcount, tex, flags, name, ref = struct.unpack_from('<8I', data, e + 16)
            need(vstart + vcount <= vert_n, f'venue {v} leaf {i}: vertex range')
            need(tstart + tcount <= tri_n, f'venue {v} leaf {i}: triangle range')
            need(tex == NONE or tex < tex_n, f'venue {v} leaf {i}: texture {tex}')
            need(flags & ~(0x7FF | 31 << ENV_SHIFT) == 0 and (flags & 15) <= 6, f'venue {v} leaf {i}: flags {flags:#x}')
            need(ref >> 24 == 0 and (ref >> 16 & 7) <= 6, f'venue {v} leaf {i}: ref {ref:#x}')
            if flags & ALPHA_TEST:
                need((ref >> 16 & 7) in (5, 6), f'venue {v} leaf {i}: alpha method')
            for j in range(tcount):
                a, b, c, pad = struct.unpack_from('<4H', data, tri_at + (tstart + j) * TRIANGLE_SIZE)
                need(pad == 0, f'venue {v} leaf {i} triangle {j}: padding')
                need(a < vcount and b < vcount and c < vcount, f'venue {v} leaf {i} triangle {j}: index')
        for i in range(vert_n):
            e = vert_at + i * VERTEX_SIZE
            for k in range(5):
                rf32(e + 4 * k)
        # cameras
        cam_usable = [False] * cam_n
        cam_kind = [0] * cam_n
        for i in range(cam_n):
            e = cam_at + i * CAMERA_SIZE
            kind, control, flags, word = struct.unpack_from('<4I', data, e)
            cam_kind[i] = kind
            need(kind < len(TYPES), f'venue {v} camera {i}: kind {kind}')
            need(control != 0, f'venue {v} camera {i}: control')
            need(flags & ~15 == 0, f'venue {v} camera {i}: flags {flags:#x}')
            count = word & 0xFF
            key_flags = word >> 8
            need(count <= 4 and word >> 16 == 0, f'venue {v} camera {i}: key word {word:#x}')
            need(key_flags & ~((1 << (2 * count)) - 1) == 0, f'venue {v} camera {i}: key flags')
            for k in range(8):
                rf32(e + 16 + 4 * k)
            all_world = count > 0
            for k in range(4):
                o = e + 48 + k * 56
                if k < count:
                    pos = [rf32(o + 4 * j) for j in range(3)]
                    q = [rf32(o + 12 + 4 * j) for j in range(4)]
                    fov = rf32(o + 28)
                    off = [rf32(o + 32 + 4 * j) for j in range(2)]
                    vt, vb, lt, lb = struct.unpack_from('<4I', data, o + 40)
                    need(vt < len(TARGETS) and lt < len(TARGETS), f'venue {v} camera {i} key {k}: target')
                    need(vb < len(BONES) and lb < len(BONES), f'venue {v} camera {i} key {k}: bone')
                    need(fov > 0.0 and math.sqrt(sum(x * x for x in q)) > 0.1, f'venue {v} camera {i} key {k}: fov/quat')
                    if vt != 0:
                        all_world = False
                    _ = pos, off
                else:
                    need(data[o:o + 56] == bytes(56), f'venue {v} camera {i}: unused key not zero')
            cam_usable[i] = all_world
        # groups
        seen_cams = 0
        base_usable = 0
        base_kinds = set()
        for g in range(grp_n):
            first, n = struct.unpack_from('<2I', data, grp_at + g * GROUP_SIZE)
            need(first == seen_cams and first + n <= cam_n, f'venue {v} group {g}: range')
            if g == 0:
                for ci in range(first, first + n):
                    if cam_usable[ci]:
                        base_usable += 1
                        base_kinds.add(cam_kind[ci])
            seen_cams += n
        need(seen_cams == cam_n, f'venue {v}: groups cover {seen_cams} of {cam_n} cameras')
        if cam_n == 0:
            need(grp_n == 0, f'venue {v}: camera groups without cameras')
        else:
            need(grp_n > 0 and base_usable > 0, f'venue {v}: no usable world camera in the base group')
            for k in range(1, 5):
                need(k in base_kinds, f'venue {v}: no usable {TYPES[k]} camera in the base group')
        # waypoints
        for i in range(wp_n):
            e = wp_at + i * WAYPOINT_SIZE
            name = ru32(e)
            need(name != 0, f'venue {v} waypoint {i}: key')
            for k in range(6):
                rf32(e + 4 + 4 * k)
            need(ru32(e + 28) == 0, f'venue {v} waypoint {i}: reserved')
        summary['leaves'] += leaf_n
        summary['vertices'] += vert_n
        summary['triangles'] += tri_n
        summary['textures'] += tex_n
        summary['cameras'] += cam_n
        summary['groups'] += grp_n
        summary['waypoints'] += wp_n
    span(songs_at, songs_at + songs * SONG_SIZE, 'songs table')
    need(songs_at % 4 == 0, 'songs table alignment')
    for i in range(songs):
        e = songs_at + i * SONG_SIZE
        key, notes_at, notes_n, beats_at, beats_n, reserved = struct.unpack_from('<6I', data, e)
        need(key != 0 and reserved == 0, f'song {i}: header')
        span(notes_at, notes_at + notes_n * 12, f'song {i} notes')
        span(beats_at, beats_at + beats_n * 4, f'song {i} beats')
        need(notes_at % 4 == 0 and beats_at % 4 == 0, f'song {i}: alignment')
        for j in range(notes_n):
            o = notes_at + j * 12
            _ = ri32(o), ri32(o + 4), ri32(o + 8)
        for j in range(beats_n):
            _ = ri32(beats_at + j * 4)
    extra_at = extra_size = 0
    if version == VERSION2:
        extra_at, extra_size = ru32(20), ru32(24)
        need(extra_at > 0 and extra_size > 0, 'extra section header')
        _validate_extra(data, extra_at, extra_size, venues, songs, spans, need, ru32, ri32, rf32)
    # Every byte must belong to one block or be zero padding. No overlaps.
    spans.sort()
    last = 0
    for s, e, what in spans:
        need(s >= last, f'overlapping block {what} at {s:#x} (previous ends {last:#x})')
        if s > last:
            need(not any(data[last:s]), f'nonzero bytes between {last:#x} and {s:#x} before {what}')
        last = max(last, e)
    need(not any(data[last:]), f'nonzero bytes from {last:#x} to the end')
    summary['bytes'] = len(data)
    return summary



def _validate_extra(data, extra_at, extra_size, venues, songs, spans, need, ru32, ri32, rf32):
    """Check the GH3L lighting/crowd/normals/song-lightshow section."""
    end = extra_at + extra_size
    need(extra_size >= 32 and data[extra_at:extra_at + 4] == b'GH3L', 'GH3L magic')
    version, vn, vtab, sn, stab = struct.unpack_from('<5I', data, extra_at + 4)
    need(version == 3 and vn == venues and sn == songs, 'GH3L header')
    spans.append((extra_at, extra_at + 32, 'GH3L header'))
    need(vtab % 4 == 0 and vtab + vn * 96 <= end, 'GH3L venue table')
    spans.append((vtab, vtab + vn * 96, 'GH3L venue table'))
    for v in range(vn):
        o = vtab + v * 96
        f = struct.unpack_from('<24I', data, o)
        need(all(x == 0 for x in f[17:]), f'GH3L venue {v}: reserved')
        lights_at, lights_n, snaps_at, snaps_n, map_at = f[0], f[1], f[2], f[3], f[4]
        marks_at, marks_n, peds_at, peds_n = f[5], f[6], f[7], f[8]
        for k in range(8):
            rf32(o + 36 + k * 4)
        need(lights_n == 0 or lights_at + lights_n * 60 <= end, f'GH3L venue {v}: lights')
        if lights_n:
            spans.append((lights_at, lights_at + lights_n * 60, f'GH3L venue {v} lights'))
            for i in range(lights_n):
                need(ru32(lights_at + i * 60) != 0, f'GH3L venue {v} light {i}: name')
                need(ru32(lights_at + i * 60 + 4) < 3 and (ru32(lights_at + i * 60 + 8) & 0x3fff0000) == 0,
                     f'GH3L venue {v} light {i}: enum')
                for k in range(10):
                    rf32(lights_at + i * 60 + 12 + k * 4)
        need(snaps_at + snaps_n * 24 <= end, f'GH3L venue {v}: snapshots')
        if snaps_n:
            spans.append((snaps_at, snaps_at + snaps_n * 24, f'GH3L venue {v} snapshots'))
        for i in range(snaps_n):
            so = snaps_at + i * 24
            name, lo, ln, ho, hn, r = struct.unpack_from('<6I', data, so)
            need(name != 0 and r == 0, f'GH3L venue {v} snapshot {i}: header')
            need(lo + ln * 60 <= end and ho + hn * 64 <= end, f'GH3L venue {v} snapshot {i}: state range')
            if ln:
                spans.append((lo, lo + ln * 60, f'GH3L venue {v} snapshot {i} lights'))
            if hn:
                spans.append((ho, ho + hn * 64, f'GH3L venue {v} snapshot {i} housings'))
            for j in range(hn):
                h = ho + j * 64
                need(ru32(h) != 0 and (ru32(h + 4) & 0x7fffffff) < 3, f'GH3L venue {v} snapshot {i} housing {j}')
                for k in range(8):
                    rf32(h + 8 + k * 4)
        need(map_at + 9 * 3 * 8 <= end, f'GH3L venue {v}: mapping')
        spans.append((map_at, map_at + 27 * 8, f'GH3L venue {v} mapping'))
        for m in range(27):
            lo, ln = struct.unpack_from('<2I', data, map_at + m * 8)
            need(lo + ln * 4 <= end, f'GH3L venue {v} mapping {m}: range')
            if ln:
                spans.append((lo, lo + ln * 4, f'GH3L venue {v} mapping {m}'))
                for j in range(ln):
                    need(ru32(lo + j * 4) < snaps_n, f'GH3L venue {v} mapping {m}: snapshot index')
        need(marks_at + marks_n * 24 <= end, f'GH3L venue {v}: crowd markers')
        if marks_n:
            spans.append((marks_at, marks_at + marks_n * 24, f'GH3L venue {v} crowd markers'))
            for i in range(marks_n):
                for k in range(4):
                    rf32(marks_at + i * 24 + k * 4)
                need(ru32(marks_at + i * 24 + 16) < 4, f'GH3L venue {v} marker {i}: model')
        need(peds_at + peds_n * 24 <= end, f'GH3L venue {v}: peds')
        if peds_n:
            spans.append((peds_at, peds_at + peds_n * 24, f'GH3L venue {v} peds'))
            for i in range(peds_n):
                for k in range(4):
                    rf32(peds_at + i * 24 + k * 4)
                need(ru32(peds_at + i * 24 + 16) & 255 < 23 and ru32(peds_at + i * 24 + 16) >> 8 < 19, f'GH3L venue {v} ped {i}: role')
    need(stab % 4 == 0 and stab + sn * 16 <= end, 'GH3L song table')
    spans.append((stab, stab + sn * 16, 'GH3L song table'))
    for i in range(sn):
        so = stab + i * 16
        na, nn, singer, r = struct.unpack_from('<4I', data, so)
        need(singer < 4 and r == 0, f'GH3L song {i}: header')
        need(na + nn * 16 <= end, f'GH3L song {i}: notes range')
        if nn:
            spans.append((na, na + nn * 16, f'GH3L song {i} light notes'))
            for j in range(nn):
                _ = ri32(na + j * 16), ri32(na + j * 16 + 4), ri32(na + j * 16 + 8), ri32(na + j * 16 + 12)


def build():
    import stage_extra
    songs = song_cameras()
    singers = song_singers()
    controls = set()
    out = bytearray(HEADER2_SIZE + VENUE_SIZE * len(VENUES))
    total = {'leaves': 0, 'vertices': 0, 'triangles': 0, 'textures': 0, 'cameras': 0, 'dynamic': 0,
             'snapshots': 0, 'markers': 0, 'peds': 0}
    venue_extras = []
    for v, venue in enumerate(VENUES):
        leaves, vertices, triangles, textures, points, counts, leaf_info = venue_geometry(venue)
        groups, cameras, camera_count = venue_cameras(venue, controls)
        nodes = node_array(venue)
        wp_list = []
        for i in range(counts['waypoints']):
            key, px, py, pz, ax, ay, az, _r = struct.unpack_from('<I3f3fI', points, i * WAYPOINT_SIZE)
            wp_list.append((key, (px, py, pz), (ax, ay, az)))
        leaf_records = [{'vertex_start': a, 'vertex_count': b, 'triangle_start': c, 'triangle_count': d, 'flags': e}
                        for a, b, c, d, e in leaf_info]
        extra = stage_extra.build_venue_extra(venue, nodes, vertices, triangles, leaf_records, counts, wp_list)
        venue_extras.append(extra)
        offsets = []
        for block in (leaves, vertices, triangles):
            offsets.append(align(out, 16))
            out += block
        table_at = align(out, 16)
        out += bytes(TEX_SIZE * len(textures))
        for i, (width, height, levels, palette) in enumerate(textures):
            if palette is None:
                palette_at = NONE
                level_field = len(levels) | TEX_DIRECT
            else:
                palette_at = align(out, 16)
                out += palette
                level_field = len(levels)
            pixels_at = len(out)
            out += b''.join(levels)
            struct.pack_into('<2I2HI', out, table_at + TEX_SIZE * i, pixels_at, palette_at, width, height, level_field)
        cameras_at = align(out, 16)
        out += cameras
        groups_at = align(out)
        out += groups
        points_at = align(out)
        out += points
        struct.pack_into('<16I', out, HEADER2_SIZE + VENUE_SIZE * v, pak.qbkey(venue), offsets[0], counts['leaves'],
                         offsets[1], counts['vertices'], offsets[2], counts['triangles'], table_at, len(textures),
                         cameras_at, camera_count, groups_at, len(GROUPS), points_at, counts['waypoints'], 0)
        total['leaves'] += counts['leaves']
        total['vertices'] += counts['vertices']
        total['triangles'] += counts['triangles']
        total['textures'] += len(textures)
        total['cameras'] += camera_count
        total['dynamic'] += counts['dynamic']
        total['snapshots'] += len(extra['snapshot_blocks'])
        total['markers'] += extra['marker_count']
        total['peds'] += extra['ped_count']
        print(f'{venue}: {counts["leaves"]} leaves ({counts["dynamic"]} dynamic, {counts["billboards"]} billboard, '
              f'{counts["skipped"]} skipped empty), {counts["vertices"]} vertices, {counts["triangles"]} triangles, '
              f'{len(textures)} textures, {camera_count} cameras, {counts["waypoints"]} waypoints, '
              f'{len(extra["snapshot_blocks"])} snapshots, {extra["marker_count"]} crowd markers, {extra["ped_count"]} peds')
    songs_at = align(out)
    out += bytes(SONG_SIZE * len(songs))
    song_extras = []
    for i, (key, notes, beats, light_notes) in enumerate(songs):
        notes_at = align(out)
        for time, note, length in notes:
            out += struct.pack('<3i', time, note, length)
        beats_at = len(out)
        out += struct.pack(f'<{len(beats)}i', *beats) if beats else b''
        struct.pack_into('<6I', out, songs_at + SONG_SIZE * i, key, notes_at, len(notes), beats_at, len(beats), 0)
        song_extras.append((light_notes, singers.get(key, 0)))
    extra_at = stage_extra.append_extra(out, venue_extras, song_extras)
    struct.pack_into('<4s4I', out, 0, b'GH3S', VERSION2, len(VENUES), len(songs), songs_at)
    struct.pack_into('<2I', out, 20, extra_at, len(out) - extra_at)
    summary = validate_stage(bytes(out))
    os.makedirs('port/assets', exist_ok=True)
    with open('port/assets/stage.bin', 'wb') as f:
        f.write(out)
    meta = ['// Generated by tools/build_stage.py. Do not edit.',
            '// Venues, camera lists, waypoints and camera controls in stage.bin.',
            'namespace gh3.stage_meta', '', f'pub const VENUE_COUNT: u32 = {len(VENUES)}']
    meta += [f'pub const {v[2:].upper()}: u32 = {i}' for i, v in enumerate(VENUES)]
    meta += ['', f'pub const GROUP_COUNT: u32 = {len(GROUPS)}']
    meta += [f'pub const {g.upper()}: u32 = {i}' for i, g in enumerate(GROUPS)]
    meta += ['', f'pub const WAYPOINT_START_COUNT: u32 = {len(WAYPOINTS)}']
    meta += [f'pub const {w.upper()}: u32 = {i}' for i, w in enumerate(WAYPOINTS)]
    meta += ['', f'pub const CONTROL_COUNT: u32 = {len(controls)}']
    for name in sorted(controls):
        ident = 'CONTROL_' + re.sub(r'[^A-Za-z0-9]', '_', name).upper()
        meta.append(f'pub const {ident}: u32 = 0x{pak.qbkey(name):08x}')
    meta += ['', 'pub const MOOD_INTRO: u32 = 0', 'pub const MOOD_VERSE: u32 = 1',
             'pub const MOOD_CHORUS: u32 = 2', 'pub const MOOD_SOLO: u32 = 3',
             'pub const MOOD_FAIL: u32 = 4', 'pub const MOOD_WIN: u32 = 5',
             'pub const MOOD_BLACKOUT: u32 = 6', 'pub const MOOD_FLARE: u32 = 7',
             'pub const MOOD_STROBE: u32 = 8', 'pub const MOOD_COUNT: u32 = 9']
    with open('port/src/stage_meta.blood', 'w') as f:
        f.write('\n'.join(meta) + '\n')
    print(f'{len(songs)} songs, stage.bin {len(out) / 1e6:.2f} MB; '
          f'{total["leaves"]} leaves, {total["vertices"]} vertices, {total["triangles"]} triangles, '
          f'{total["textures"]} textures, {total["cameras"]} cameras, {total["snapshots"]} snapshots, '
          f'{total["markers"]} crowd markers, {total["peds"]} peds; validate OK')


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'check':
        data = open('port/assets/stage.bin', 'rb').read()
        print('stage.bin check:', validate_stage(data))
    else:
        build()


if __name__ == '__main__':
    main()
