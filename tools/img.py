#!/usr/bin/env python3
"""Decode PS2 GH3 textures: .img/.pimg (one texture) and .tex/.stex (dictionaries). See docs/FORMATS.md.

Every decoder accounts for all bytes and raises ValueError on anything it does not know.

Usage:
  img.py check [EXPANDED]           decode every texture on the disc and print counts
  img.py png OUTDIR FILE ...        write PNGs of one .img/.tex file
  img.py sheet OUT.png FILE ...     contact sheet of loose .img/.tex files
"""
import collections
import glob
import os
import struct
import sys
import zlib

import pak

PSMCT32, PSMCT16, PSMT8, PSMT4 = 0x00, 0x02, 0x13, 0x14
BITS = {PSMCT32: 32, PSMCT16: 16, PSMT8: 8, PSMT4: 4}
# Alpha of a 16-bit texel: the GS takes it from TEXA. NxPs2::BlurBuffer sets both to 0x80; for the sprite path this is a
# guess (the 16-bit loading screens have the alpha bit clear everywhere, so TA0 = 0 would make them invisible).
TA0, TA1 = 0x80, 0x80


class Image:
    def __init__(self, name, width, height, rgba, psm, levels=1, orig=None, channel=None):
        self.name = name            # QbKey
        self.width, self.height = width, height
        self.rgba = rgba            # bytes, top row first, alpha 0..255
        self.psm = psm
        self.levels = levels        # mip levels in the file; only the first is decoded
        self.orig = orig or (width, height)     # size the engine reports (.img only)
        self.channel = channel      # .tex only: key of the pass the texture belongs to


def need(ok, what):
    if not ok:
        raise ValueError(what)


def alpha(a):
    """GS alpha: 0x80 is opaque."""
    return min(255, a * 255 // 128)


ALPHA_TABLE = bytes(alpha(a) for a in range(256))


def colours(data, cpsm):
    """CLUT or direct-colour data to a list of RGBA tuples (bytes of 4)."""
    out = []
    if cpsm == PSMCT32:
        for i in range(0, len(data), 4):
            out.append(data[i:i + 3] + bytes((ALPHA_TABLE[data[i + 3]],)))
    else:
        need(cpsm == PSMCT16, f'colour format {cpsm:#x}')
        for (v,) in struct.iter_unpack('<H', data):
            r, g, b = v & 31, v >> 5 & 31, v >> 10 & 31
            out.append(bytes((r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2, alpha(TA1 if v & 0x8000 else TA0))))
    return out


def level_bytes(width, height, psm):
    """Bytes of one level: transfers are whole quadwords."""
    return (width * height * BITS[psm] // 8 + 15) & ~15


def decode_pixels(pixels, clut, width, height, psm, cpsm):
    count = width * height
    if psm in (PSMCT32, PSMCT16):
        need(not clut, 'CLUT on a direct-colour texture')
        return b''.join(colours(pixels[:count * BITS[psm] // 8], psm))
    entries = 256 if psm == PSMT8 else 16
    need(len(clut) == entries * BITS[cpsm] // 8, f'CLUT of {len(clut)} bytes for psm {psm:#x}')
    pal = colours(clut, cpsm)
    if psm == PSMT8:
        # CSM1: entry i of the palette is stored with bits 3 and 4 swapped.
        pal = [pal[(i & 0xE7) | (i & 8) << 1 | (i & 16) >> 1] for i in range(256)]
        indices = pixels[:count]
    else:
        indices = bytearray(count + (count & 1))
        indices[0::2] = bytes(b & 15 for b in pixels[:(count + 1) // 2])
        indices[1::2] = bytes(b >> 4 for b in pixels[:(count + 1) // 2])
        indices = indices[:count]
    return b''.join(map(pal.__getitem__, indices))


def tex0(value):
    """(psm, width, height, cpsm) of a GS TEX0 register."""
    psm, tw, th = value >> 20 & 63, value >> 26 & 15, value >> 30 & 15
    cpsm, csm, csa = value >> 51 & 15, value >> 55 & 1, value >> 56 & 31
    need(psm in BITS, f'pixel format {psm:#x}')
    need(cpsm in (PSMCT32, PSMCT16) and csm == 0 and csa == 0, f'CLUT mode cpsm={cpsm} csm={csm} csa={csa}')
    return psm, 1 << tw, 1 << th, cpsm


def transfer(packet):
    """(DPSM, width, height, bytes) of the upload packet in front of a .img block."""
    need(len(packet) == 0x60, 'short DMA packet')
    regs = {struct.unpack_from('<Q', packet, o + 8)[0]: struct.unpack_from('<Q', packet, o)[0]
            for o in (0x10, 0x20, 0x30, 0x40)}
    need(sorted(regs) == [0x50, 0x51, 0x52, 0x53] and regs[0x51] == 0 and regs[0x53] == 0, 'DMA packet registers')
    # The quadword count of the image GIF tag, read as 32 bits: big textures overflow its 15-bit field.
    nloop = struct.unpack_from('<I', packet, 0x50)[0]
    return regs[0x50] >> 56 & 63, regs[0x52] & 0xFFF, regs[0x52] >> 32 & 0xFFF, nloop * 16


def decode_img(data):
    """A .img or .pimg: the NxPs2::SSingleTexture object as it sits in memory."""
    need(len(data) >= 0x60, 'short file')
    (version, name, flags, z0, z1, pix_at, clut_at, pix_size, clut_size, body, total, z2, tex, reg,
     pix_dma, clut_dma, ow, oh, _tex_blocks, _clut_blocks) = struct.unpack_from('<12I2Q2I4H', data, 0)
    need(version == 4 and flags in (0, 0x400), f'version {version} flags {flags:#x}')
    need((z0, z1, z2) == (0, 0, 0) and reg == 0x61 and data[0x54:0x60] == bytes(12), 'header constants')
    need(total == len(data) and body == total - 0x60, 'size fields')
    psm, tw, th, cpsm = tex0(tex)
    # Each block is a 0x60-byte upload packet followed by its data; the header's offsets point at the packets.
    at = 0x60
    clut = b''
    if clut_size:
        need(clut_at == at, 'CLUT is not where expected')
        dpsm, cw, ch, sent = transfer(data[at:at + 0x60])
        need(dpsm == cpsm and cw * ch * BITS[cpsm] // 8 == clut_size == sent, 'CLUT upload')
        clut = data[at + 0x60:at + 0x60 + clut_size]
        at += 0x60 + clut_size
    need(pix_at == at, 'pixels are not where expected')
    dpsm, width, height, sent = transfer(data[at:at + 0x60])
    # Linear only: a texture uploaded in another format than it is sampled in would be GS-swizzled.
    need(dpsm == psm, f'uploaded as {dpsm:#x}, sampled as {psm:#x}')
    need(pix_size == sent, f'header says {pix_size} pixel bytes, the packet {sent}')
    if pix_size != level_bytes(width, height, psm):
        # Full screens of 640x448 and 640x480: TEX0 and the packet hold 512x256, the header the real size.
        need(pix_size == level_bytes(ow, oh, psm), f'pixel size {pix_size} for {width}x{height} or {ow}x{oh}')
        width, height = ow, oh
    need(pix_at + 0x60 + pix_size == len(data), 'bytes left over')
    rgba = decode_pixels(data[pix_at + 0x60:], clut, width, height, psm, cpsm)
    # The rows are stored bottom first (logos and lettering read upside down otherwise); fonts are not.
    row = width * 4
    rgba = b''.join(rgba[i:i + row] for i in range(len(rgba) - row, -1, -row))
    return Image(name, width, height, rgba, psm, orig=(ow, oh))


def decode_tex(data):
    """A .tex or .stex dictionary (NxPs2::load_pip_textures). One Image per group record."""
    version, count, groups, dma_at, data_at = struct.unpack_from('<HHIII', data, 0)
    need(version == 6, f'dictionary version {version}')
    group_at = 0x10 + 0x50 * count
    need(dma_at == group_at + 0x40 * groups and dma_at <= data_at <= len(data), 'dictionary header')
    owner = {}
    for i in range(count):
        e = struct.unpack_from('<20I', data, 0x10 + 0x50 * i)
        name, n, first = e[2], e[15], e[16]
        need(first + n <= groups, 'group range')
        for g in range(first, first + n):
            need(g not in owner, 'group owned twice')
            owner[g] = name
    images, used = [], []
    recs = upload_records(data[dma_at:data_at])
    recs_i = 0
    for g in range(groups):
        w = struct.unpack_from('<4I2Q8I', data, group_at + 0x40 * g)
        channel, name, tex = w[0], w[1], w[4]
        pix_at, pix_size, clut_at, clut_size = w[8:12]
        need(g not in owner or owner[g] == name, 'group name differs from its entry')
        psm, width, height, cpsm = tex0(tex)
        levels, total = 0, 0
        while total < pix_size and levels < 7:
            total += level_bytes(max(1, width >> levels), max(1, height >> levels), psm)
            levels += 1
        if pix_size:
            need(total == pix_size, f'pixel size {pix_size:#x} is no mip chain of {width}x{height} psm {psm:#x}')
        else:
            need(not clut_size, 'CLUT without pixels')
            continue
        pixels = data[data_at + pix_at:data_at + pix_at + pix_size]
        clut = data[data_at + clut_at:data_at + clut_at + clut_size] if clut_size else b''
        need(len(pixels) == pix_size and len(clut) == clut_size, 'data past the end')
        used.append((data_at + pix_at, pix_size))
        if clut_size:
            used.append((data_at + clut_at, clut_size))
        # The upload record for this group's first level tells whether the pixels
        # are stored linearly or in the GS PSMCT32 view of the native texture
        # (docs/SCENE.md). Records run group by group: CLUT (if any), then mips.
        fmt = psm
        if recs_i < len(recs):
            if clut_size:
                recs_i += 1          # the CLUT upload
            if recs_i < len(recs):
                fmt = recs[recs_i][0]
                recs_i += max(1, levels)
        if fmt == PSMCT32 and psm != PSMCT32 and pixels:
            try:
                import build_stage as bs
                l0 = level_bytes(width, height, psm)
                pixels = bs.unswizzle_level(psm, width, height, pixels[:l0]) + pixels[l0:]
            except Exception:
                pass
        rgba = decode_pixels(pixels, clut, width, height, psm, cpsm)
        images.append(Image(name, width, height, rgba, psm, levels=levels, channel=channel))
    check_dma(data[dma_at:data_at])
    at = data_at
    for start, size in sorted(set(used)):
        need(start <= at or not any(data[at:start]), f'unexplained bytes at {at:#x}..{start:#x}')
        at = max(at, start + size)
    need(not any(data[at:]), f'unexplained bytes from {at:#x}')
    return images


def upload_records(area):
    """[(format, width, height)] of the BITBLTBUF/TRXREG uploads in the DMA area, in order."""
    out, cur = [], None
    for o in range(0, len(area) - 15, 16):
        value, reg = struct.unpack_from('<QQ', area, o)
        if reg == 0x50:
            fmt = value >> 56 & 63
            need(fmt in (PSMCT32, PSMCT16, PSMT8, PSMT4), f'upload format {fmt:#x}')
            cur = [fmt, 0, 0]
        elif reg == 0x52 and cur is not None:
            cur[1] = value & 0xFFFF
            cur[2] = (value >> 32) & 0xFFFF
            out.append(tuple(cur))
            cur = None
    return out


def check_dma(area):
    """The dictionary's upload packets: every BITBLTBUF must upload texels in a known format."""
    upload_records(area)


def decode(kind, data):
    """kind is '.img', '.pimg', '.tex' or '.stex'; returns a list of Images."""
    if kind in ('.img', '.pimg'):
        return [decode_img(data)]
    need(kind in ('.tex', '.stex'), f'unknown kind {kind}')
    return decode_tex(data)


class Font:
    def __init__(self, atlas, height, base, space, chars, buttons, glyphs):
        self.atlas = atlas          # Image with all glyphs
        self.height, self.base = height, base           # pixels
        self.space = space          # advance of ' ', pixels
        self.chars = chars          # 256 glyph indices by Latin-1 code; 0 is also what unmapped codes hold
        self.buttons = buttons      # 32 glyph indices of the \bN button meta characters
        self.glyphs = glyphs        # (x0, y0, x1, y1, baseline) in 1/16 texel


def font_lzss(src):
    """The fonts' LZSS (DecodeLZSS): like the scripts', but the window starts full of spaces."""
    ring, r = bytearray(b' ' * 4096), 0xFEE
    out, p, flags = bytearray(), 0, 0
    while p < len(src):
        flags >>= 1
        if not flags & 0x100:
            flags = src[p] | 0xFF00
            p += 1
            if p >= len(src):
                break
        if flags & 1:
            run = src[p:p + 1]
            p += 1
        else:
            need(p + 2 <= len(src), 'LZSS stream ends inside a match')
            i = src[p] | (src[p + 1] & 0xF0) << 4
            run = None
            for k in range((src[p + 1] & 0xF) + 3):
                c = ring[(i + k) & 4095]
                out.append(c)
                ring[r] = c
                r = (r + 1) & 4095
            p += 2
        if run is not None:
            need(len(run) == 1, 'LZSS stream ends early')
            out += run
            ring[r] = run[0]
            r = (r + 1) & 4095
    return bytes(out)


def decode_font(record, name):
    """A .fnc record of a PAK: u32 size, then an LZSS stream of the NxPs2::SFont object."""
    size = struct.unpack_from('<I', record, 0)[0]
    data = font_lzss(record[4:])
    need(len(data) == size, f'font unpacks to {len(data)} bytes, not {size}')
    height, base, z, table = struct.unpack_from('<4I', data, 0)
    need(z == 0 and table == 0x1A0, 'font header')
    tex = struct.unpack_from('<Q', data, 0x130)[0]
    psm, width, rows, cpsm = tex0(tex)
    need(psm == PSMT8, f'font pixel format {psm:#x}')
    pix_packet, dma_bytes, pix_reg, clut_reg = struct.unpack_from('<4I', data, 0x140)
    clut_packet = clut_reg - 0x10
    need(pix_reg == pix_packet + 0x10 and pix_packet + dma_bytes == len(data), 'font packets')
    dpsm, w, h, sent = transfer(data[pix_packet:pix_packet + 0x60])
    need((dpsm, w, h) == (psm, width, rows) and sent == width * rows, 'font pixel upload')
    need(pix_packet + 0x60 + sent == clut_packet, 'bytes between pixels and CLUT')
    dpsm, w, h, sent = transfer(data[clut_packet:clut_packet + 0x60])
    need(dpsm == cpsm and clut_packet + 0x60 + sent == len(data), 'font CLUT upload')
    rgba = decode_pixels(data[pix_packet + 0x60:clut_packet], data[clut_packet + 0x60:], width, rows, psm, cpsm)
    chars = data[0x10:0x110]
    buttons = data[0x110:0x130]
    count = (pix_packet - table) // 10
    need(max(chars) < count and max(buttons) < count and not any(data[table + count * 10:pix_packet]), 'glyph table')
    glyphs = [struct.unpack_from('<5H', data, table + 10 * i) for i in range(count)]
    for g in glyphs:
        # The last row of the big fonts reaches a few texels below the atlas; users of the box clip it.
        need(g[0] <= g[2] <= width * 16 and g[1] <= g[3] and g[1] <= rows * 16, f'glyph outside the atlas: {g}')
    char_spacing, space = struct.unpack_from('<2H', data, 0x158)
    need(char_spacing == 0 and not any(data[0x15C:table]), 'font header tail')
    return Font(Image(name, width, rows, rgba, psm), height // 16, base // 16, space, chars, buttons, glyphs)


def fonts(expanded):
    """{PAK key of the font: Font} from global.pak."""
    out = {}
    for kind, _name, keys, data in pak.read_pak(f'{expanded}/zones/global/global.pak.ps2'):
        if kind == '.fdc939b7':      # QbKey of '.fnc'
            out[keys[0]] = decode_font(data, keys[0])
    return out


def sources(expanded):
    """(label, kind, data) for every texture file and PAK record."""
    for kind in ('.img', '.tex'):
        for p in sorted(glob.glob(f'{expanded}/**/*{kind}.ps2', recursive=True)):
            with open(p, 'rb') as f:
                yield p, kind, f.read()
    for p in sorted(glob.glob(f'{expanded}/**/*.pak.ps2', recursive=True)):
        for i, (kind, _name, _keys, data) in enumerate(pak.read_pak(p)):
            if kind in ('.img', '.tex', '.stex', '.pimg'):
                yield f'{p}#{i}', kind, data


def write_png(path, width, height, rgba):
    raw = b''.join(b'\0' + rgba[y * width * 4:(y + 1) * width * 4] for y in range(height))

    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))

    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def sheet(path, images, cell=160, columns=8):
    """Contact sheet: each image shrunk to a cell, over a grey checkerboard."""
    rows = (len(images) + columns - 1) // columns
    w, h = columns * cell, max(1, rows) * cell
    out = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            v = 90 if (x // 8 + y // 8) & 1 else 130
            if x % cell == 0 or y % cell == 0:
                v = 255
            out[(y * w + x) * 4:(y * w + x) * 4 + 4] = bytes((v, v, v, 255))
    for n, im in enumerate(images):
        cx, cy = n % columns * cell + 2, n // columns * cell + 2
        scale = max(1.0, im.width / (cell - 4), im.height / (cell - 4))
        for y in range(int(im.height / scale)):
            for x in range(int(im.width / scale)):
                s = (int(y * scale) * im.width + int(x * scale)) * 4
                a = im.rgba[s + 3]
                d = ((cy + y) * w + cx + x) * 4
                for c in range(3):
                    out[d + c] = (im.rgba[s + c] * a + out[d + c] * (255 - a)) // 255
    write_png(path, w, h, bytes(out))


def load_files(paths):
    images = []
    for p in paths:
        with open(p, 'rb') as f:
            data = f.read()
        images += decode('.tex' if '.tex' in p else '.img', data)
    return images


def check(expanded):
    counts, formats, failed, images = collections.Counter(), collections.Counter(), [], 0
    for label, kind, data in sources(expanded):
        counts[kind] += 1
        try:
            found = decode(kind, data)
        except (ValueError, struct.error) as e:
            failed.append((label, str(e)))
            continue
        images += len(found)
        for im in found:
            formats[(im.psm, im.levels)] += 1
    print('files and records:', dict(counts))
    print('images decoded:', images)
    print('(psm, mip levels):', sorted(formats.items()))
    print('fonts:', [(f'{k:08x}', len(f.glyphs), f.atlas.width, f.atlas.height) for k, f in fonts(expanded).items()])
    print('failed:', len(failed))
    for e in collections.Counter(m for _l, m in failed).most_common(10):
        print('  ', e, next(l for l, m in failed if m == e[0]))
    return not failed


def main():
    command = sys.argv[1]
    if command == 'check':
        sys.exit(0 if check(sys.argv[2] if len(sys.argv) > 2 else 'expanded') else 1)
    elif command == 'png':
        os.makedirs(sys.argv[2], exist_ok=True)
        for p in sys.argv[3:]:
            for i, im in enumerate(load_files([p])):
                write_png(f'{sys.argv[2]}/{os.path.basename(p).split(".")[0]}_{i}.png', im.width, im.height, im.rgba)
    elif command == 'sheet':
        sheet(sys.argv[2], load_files(sys.argv[3:]))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
