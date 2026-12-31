#!/usr/bin/env python3
"""Readers for the GH3 (PS2) 3D formats. Layouts: docs/SCENE.md.

Usage: scene.py check [geom]      parse every .geom and .mdl file and report
Run from the repository root. Reads expanded/; writes nothing.
"""
import collections
import glob
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pak

NONE = 0xFFFFFFFF


class Bad(ValueError):
    pass


def need(ok, what):
    if not ok:
        raise Bad(what)


def all_files(*exts):
    """(source, extension, data) for every record of these types in all PAKs and loose files, without duplicates."""
    seen = set()
    for path in sorted(glob.glob('expanded/**/*.ps2', recursive=True)):
        if '.pak.' in path:
            for ext, name, keys, data in pak.read_pak(path):
                if ext in exts and data not in seen:
                    seen.add(data)
                    yield f'{path}:{name or "%08x" % keys[1]}', ext, data
        elif os.path.splitext(path[:-4])[1] in exts:
            data = open(path, 'rb').read()
            if data not in seen:
                seen.add(data)
                yield path, os.path.splitext(path[:-4])[1], data


# ---------------------------------------------------------------- VIF

def vif_codes(d, at, end):
    """(position, command without the interrupt bit, immediate, num, payload) for each VIF code."""
    while at < end:
        imm, num, cmd = struct.unpack_from('<HBB', d, at)
        c = cmd & 0x7F
        p = at + 4
        if c >= 0x60:
            vn, vl = (c >> 2) & 3, c & 3
            n = num or 256
            need(vl < 3, f'UNPACK {c:#x} at {at:#x}')
            size = ((32 >> vl) * (vn + 1) * n + 31) // 32 * 4
        elif c == 0x20:
            size = 4
        elif c in (0x30, 0x31):
            size = 16
        elif c in (0, 1, 2, 3, 4, 5, 6, 7, 0x10, 0x11, 0x13, 0x14, 0x15, 0x17):
            size = 0
        else:
            raise Bad(f'VIF code {cmd:#x} at {at:#x}')
        need(p + size <= end, f'VIF data past the packet at {at:#x}')
        yield at, c, imm, num, d[p:p + size]
        at = p + size


def unpack(c, imm, num, data):
    """Vectors of one UNPACK as tuples of integers."""
    vn, vl = ((c >> 2) & 3) + 1, c & 3
    n = num or 256
    letter = {0: 'i', 1: 'h', 2: 'b'}[vl]
    if imm & 0x4000:
        letter = letter.upper()
    flat = struct.unpack_from(f'<{n * vn}{letter}', data)
    return [flat[i:i + vn] for i in range(0, n * vn, vn)]


# GS primitive register nibbles of a GIFtag: what each vertex attribute is
GIF_ST, GIF_RGBA, GIF_XYZF2, GIF_XYZ2 = 2, 1, 4, 5


def dma_batches(d, at):
    """Vertex batches of one leaf: a DMA tag followed by VIF codes. Returns (batches, end)."""
    qwc = struct.unpack_from('<H', d, at)[0]
    end = at + 16 + qwc * 16
    need(end <= len(d), 'DMA packet past the file')
    batches = []
    # GS registers persist from one batch to the next. 0x7F is an empty A+D
    # marker the exporter writes after the real register block.
    state = {'regs': {}, 'tag': None, 'attrs': []}
    cycle, mode = (1, 1), 0

    def flush():
        tag = state['tag']
        if tag:
            addr, nloop, nregs, regs = tag
            batch = {'gs': dict(state['regs']), 'count': nloop, 'regs': regs, 'attrs': {}}
            for a, c, imm, num, data, offset_mode in state['attrs']:
                slot = a - addr - 1
                need(0 <= slot < nregs, f'attribute slot {slot} of {nregs}')
                need(slot not in batch['attrs'], 'attribute written twice')
                need((num or 256) == nloop, f'{num} values for {nloop} vertices')
                batch['attrs'][slot] = (c, imm, offset_mode, unpack(c, imm, num, data))
            batches.append(batch)
        else:
            need(not state['attrs'], 'attributes without a GIFtag')
        state.update(tag=None, attrs=[])

    for pos, c, imm, num, data in vif_codes(d, at + 8, end):
        if c == 1:                                      # STCYCL
            cycle = (imm & 255, imm >> 8)
        elif c == 5:                                    # STMOD: add STROW to the values
            mode = imm & 3
        elif c >= 0x60:
            addr = imm & 0x3FF
            if state['tag'] is None:
                if c == 0x68 and cycle == (1, 1):       # A+D data: (low, high, GS register)
                    for lo, hi, r in unpack(c, imm | 0x4000, num, data):
                        if r != 0x7F:
                            state['regs'][r] = lo | hi << 32
                    continue
                need(c == 0x6C and num == 1, f'UNPACK {c:#x} where a GIFtag is expected, {pos:#x}')
                lo, hi, r0, r1 = struct.unpack('<4I', data)
                nregs = hi >> 28 or 16
                if nregs == 1 and r0 & 15 == 0xE:       # tag of the A+D block
                    continue
                regs = [(r0 >> 4 * i) & 15 for i in range(nregs)]
                state['tag'] = (addr, lo & 0x7FFF, nregs, regs)
            else:
                state['attrs'].append((addr, c, imm, num, data, mode))
        elif c in (0x14, 0x15, 0x17):                   # MSCAL, MSCALF, MSCNT run the batch
            flush()
        else:
            need(c in (0, 2, 3, 0x10, 0x11, 0x13, 0x20), f'unexpected VIF code {c:#x}')
    flush()
    return batches, end


# ---------------------------------------------------------------- .geom / .mdl

NODE = 0x50
LEAF = 2
BILLBOARD = 0x8000


def read_geom(d):
    """CGeomNode tree. Returns (leaves, stats). Offsets in the file count from byte 16."""
    need(len(d) >= 32, 'short file')
    a, b, hierarchy_count, _ = struct.unpack_from('<4I', d, 0)
    need((a, b) == (16, 16), 'header')
    base = 16
    root = base + struct.unpack_from('<I', d, base)[0]      # CGeomNode::sProcessInPlace
    used = [(0, 20)]
    leaves = []
    nodes = 0
    seen = set()
    todo = [root]
    while todo:
        at = todo.pop()
        need(at not in seen and at + NODE <= len(d), 'bad node offset')
        seen.add(at)
        nodes += 1
        used.append((at, at + NODE))
        sphere = struct.unpack_from('<4f', d, at)
        box = struct.unpack_from('<3f', d, at + 0x10)
        flags, child, word24, sibling, group, name = struct.unpack_from('<6I', d, at + 0x1C)
        colour = struct.unpack_from('<I', d, at + 0x3C)[0]
        if sibling != NONE:
            todo.append(base + sibling)
        if flags & LEAF:
            batches, end = dma_batches(d, base + child)
            used.append((base + child, end))
            leaves.append({'sphere': sphere, 'box': box, 'flags': flags, 'group': group, 'name': name,
                           'colour': colour, 'batches': batches})
        elif child != NONE:
            todo.append(base + child)
    covered = 0
    last = 0
    for s, e in sorted(used):
        covered += max(0, e - max(s, last))
        last = max(last, e)
    return leaves, {'nodes': nodes, 'bytes': len(d), 'covered': covered, 'hierarchy': hierarchy_count}


def leaf_mesh(leaf):
    """(vertices, triangles) of one leaf. A vertex is (position, uv or None, rgba or None, normal or None)."""
    vertices, triangles = [], []
    cx, cy, cz, _ = leaf['sphere']
    if leaf['flags'] & BILLBOARD:       # sprites placed by a VU1 program; their float layout is not decoded
        return vertices, triangles
    for batch in leaf['batches']:
        regs, attrs = batch['regs'], batch['attrs']
        positions = uvs = colours = normals = None
        for slot, (c, imm, offset_mode, values) in attrs.items():
            reg = regs[slot]
            if reg in (GIF_XYZF2, GIF_XYZ2):
                need(offset_mode == 1 and (c & 0xF) in (0xC, 0xD), f'position format {c:#x}')
                positions = values
            elif reg == GIF_ST:
                uvs = values
            elif reg == GIF_RGBA:
                colours = values
            else:
                need((c & 0xF) == 9, f'register {reg} with format {c:#x}')
                normals = values
        need(positions is not None, 'batch without positions')
        first = len(vertices)
        for i, p in enumerate(positions):
            # CGeomNode::GetVerts: (value + (int)(centre * 4096)) / 4096
            xyz = tuple((v + int(k * 4096)) / 4096 for v, k in zip(p[:3], (cx, cy, cz)))
            uv = tuple(v / 4096 for v in uvs[i][:2]) if uvs else None     # dma::TransformSTs
            vertices.append((xyz, uv, colours[i] if colours else None, normals[i] if normals else None))
            if i >= 2 and not p[3] & 0x8000:                              # ADC bit: no triangle here
                triangles.append((first + i - 2, first + i - 1, first + i))
    return vertices, triangles


def check_geom():
    total = collections.Counter()
    for src, ext, d in all_files('.geom', '.mdl'):
        try:
            leaves, st = read_geom(d)
            for leaf in leaves:
                v, t = leaf_mesh(leaf)
                # every vertex of a leaf must lie inside its bounding sphere
                cx, cy, cz, r = leaf['sphere']
                for p, _, _, _ in v:
                    dist = ((p[0] - cx) ** 2 + (p[1] - cy) ** 2 + (p[2] - cz) ** 2) ** 0.5
                    total['outside'] += dist > r * 1.01 + 0.01
                total['billboards_skipped'] += bool(leaf['flags'] & BILLBOARD)
                total['vertices'] += len(v)
                total['triangles'] += len(t)
        except (Bad, struct.error) as e:
            total['failed'] += 1
            print(f'FAIL {src}: {e}')
            continue
        total[ext] += 1
        total['leaves'] += len(leaves)
        for key in ('nodes', 'bytes', 'covered', 'hierarchy'):
            total[key] += st[key]
    print('geom/mdl', dict(total))


CHECKS = {'geom': check_geom}


def main():
    need(len(sys.argv) >= 2 and sys.argv[1] == 'check', __doc__)
    for name in sys.argv[2:] or CHECKS:
        CHECKS[name]()


if __name__ == '__main__':
    main()
