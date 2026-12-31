#!/usr/bin/env python3
"""Decompile Neversoft QB scripts (PS2 Guitar Hero III) to readable text.

A .qb holds sections: integers, floats, strings, names (QbKeys), arrays,
structs and scripts. Script bodies are LZSS-packed bytecode. Names come from the
debug files on the disc (pak/dbg.pak.ps2). See docs/formats.md.

Usage: qb.py names EXPANDED OUT.tsv        write the checksum -> name table
       qb.py all EXPANDED OUTDIR           decompile every script in every PAK
"""
import glob
import os
import re
import struct
import sys

import pak

MAGIC = bytes.fromhex('1c08020410040' '80c0c0802041402040c10100c00')
SECTION = {1: 'int', 2: 'float', 3: 'string', 4: 'wstring', 5: 'pair', 6: 'vector', 7: 'script',
           0xA: 'struct', 0xC: 'array', 0xD: 'name', 0x1A: 'strptr', 0x1B: 'strptr', 0x1C: 'strptr'}
STRUCT_HEADER = 0x00010000
FLOATS = 0x00000100


class Names(dict):
    def name(self, key):
        got = self.get(key)
        if got is None:
            return f'0x{key:08x}'
        return got if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', got) else f'`{got}`'


def load_names(expanded):
    names = Names()
    files = [d.decode('latin1') for _e, _n, _k, d in pak.read_pak(f'{expanded}/pak/dbg.pak.ps2')]
    for text in files:
        for line in text.partition('[Checksums]')[2].splitlines():
            key, _, name = line.strip().partition(' ')
            if key.startswith('0x') and name and pak.qbkey(name) == int(key, 16):
                names[int(key, 16)] = name
    return names


def unlzss(src, size):
    """Okumura LZSS: 4 KiB window starting at 0xFEE, flag bits low first."""
    ring, r = bytearray(4096), 0xFEE
    out, p, flags = bytearray(), 0, 0
    while len(out) < size:
        flags >>= 1
        if not flags & 0x100:
            flags = src[p] | 0xFF00
            p += 1
        if flags & 1:
            run = src[p:p + 1]
            p += 1
            for c in run:
                out.append(c)
                ring[r] = c
                r = (r + 1) & 4095
        else:
            i, j = src[p], src[p + 1]
            p += 2
            i |= (j & 0xF0) << 4
            for k in range((j & 0xF) + 3):
                c = ring[(i + k) & 4095]
                out.append(c)
                ring[r] = c
                r = (r + 1) & 4095
    return bytes(out[:size])


# opcode -> text, for the operators and words without operands
WORDS = {0x03: '{', 0x04: '}', 0x05: '[', 0x06: ']', 0x07: '=', 0x08: '.', 0x09: ',', 0x0A: '-', 0x0B: '+',
         0x0C: '/', 0x0D: '*', 0x0E: '(', 0x0F: ')', 0x11: '==', 0x12: '<', 0x13: '<=', 0x14: '>', 0x15: '>=',
         0x20: 'begin', 0x21: 'repeat', 0x22: 'break', 0x23: 'script', 0x24: 'endscript', 0x25: 'if', 0x26: 'else',
         0x28: 'endif', 0x29: 'return', 0x2A: 'undefined', 0x2C: '<...>', 0x32: 'or', 0x33: 'and',
         0x34: 'xor', 0x35: 'shl', 0x36: 'shr', 0x39: 'not', 0x3A: '&&', 0x3B: '||', 0x3C: 'switch', 0x3D: 'endswitch',
         0x3E: 'case', 0x3F: 'default', 0x42: ':', 0x4B: '$', 0x4C: '!='}
RANDOM = {0x2F: 'Random', 0x37: 'Random2', 0x40: 'RandomNoRepeat', 0x41: 'RandomPermute'}
OPEN = {'begin', 'if', 'switch', 'case', 'default'}


class Qb:
    def __init__(self, data, names):
        self.d, self.names = data, names
        if data[8:8 + 20] != MAGIC or struct.unpack_from('<I', data, 4)[0] != len(data):
            raise ValueError('not a QB file')

    def u(self, p):
        return struct.unpack_from('<I', self.d, p)[0]

    def text(self, p):
        return repr(self.d[p:self.d.index(b'\0', p)].decode('latin1'))

    def floats(self, p, n):
        if self.u(p) != FLOATS:
            raise ValueError(f'no float header at {p:#x}')
        return '(' + ', '.join(f'{x:g}' for x in struct.unpack_from(f'<{n}f', self.d, p + 4)) + ')'

    def value(self, kind, v, depth):
        """`v` is the word stored in the item: the value itself or where it is."""
        if kind == 'int':
            return str(v - (v >> 31 << 32))
        if kind == 'float':
            return f'{struct.unpack("<f", struct.pack("<I", v))[0]:g}'
        if kind == 'name':
            return self.names.name(v)
        if kind == 'strptr':
            return f'${self.names.name(v)}'
        if kind == 'string':
            return self.text(v)
        if kind == 'wstring':
            end = v
            while self.d[end:end + 2] != b'\0\0':
                end += 2
            return 'L' + repr(self.d[v:end].decode('utf-16le'))
        if kind in ('pair', 'vector'):
            return self.floats(v, 2 if kind == 'pair' else 3)
        if kind == 'struct':
            return self.struct(v, depth)
        return self.array(v, depth)

    def struct(self, p, depth):
        if self.u(p) != STRUCT_HEADER:
            raise ValueError(f'no struct header at {p:#x}')
        items, pad = [], '\t' * (depth + 1)
        p = self.u(p + 4)
        while p:
            typ, key, v, following = struct.unpack_from('<4I', self.d, p)
            kind = STRUCT_ITEM.get(typ)
            if kind is None:
                raise ValueError(f'struct item type {typ:#x} at {p:#x}')
            val = self.value(kind, v, depth + 1)
            items.append(f'{self.names.name(key)} = {val}' if key else val)
            p = following
        if sum(map(len, items)) < 90 and not any('\n' in i for i in items):
            return '{' + ' '.join(items) + '}'
        return '{\n' + ''.join(f'{pad}{i}\n' for i in items) + '\t' * depth + '}'

    def array(self, p, depth):
        typ = self.u(p)
        if typ == FLOATS:  # an empty array
            return '[]'
        kind = SECTION.get(typ >> 16)
        if kind is None or typ & 0xFFFF != 0x0100:
            raise ValueError(f'array type {typ:#x} at {p:#x}')
        n, at = self.u(p + 4), self.u(p + 8)
        words = [at] if n == 1 else list(struct.unpack_from(f'<{n}I', self.d, at))
        items = [self.value(kind, w, depth + 1) for w in words]
        if sum(map(len, items)) < 100 and not any('\n' in i for i in items):
            return '[' + ' '.join(items) + ']'
        pad = '\t' * (depth + 1)
        if kind in ('int', 'float') :
            rows = [' '.join(items[i:i + 12]) for i in range(0, n, 12)]
        else:
            rows = items
        return '[\n' + ''.join(f'{pad}{r}\n' for r in rows) + '\t' * depth + ']'

    def sections(self):
        p = 28
        while p < len(self.d):
            typ, key, _file, v, _next = struct.unpack_from('<5I', self.d, p)
            kind = SECTION.get(typ >> 16)
            if kind is None or typ & 0xFFFF != 0x0400:
                raise ValueError(f'section type {typ:#x} at {p:#x}')
            if kind == 'script':
                _crc, size, packed = struct.unpack_from('<3I', self.d, v)
                body = self.d[v + 12:v + 12 + packed]
                yield key, kind, body if packed == size else unlzss(body, size)
                p = (v + 12 + packed + 3) & ~3
            elif kind in ('int', 'float', 'name', 'strptr'):
                yield key, kind, self.value(kind, v, 0)
                p += 20
            else:
                yield key, kind, self.value(kind, v, 0)
                p = self.end(kind, v)

    def end(self, kind, v):
        """Where the data of a section ends: past the furthest word it uses."""
        d = self.d
        if kind == 'string':
            return (d.index(b'\0', v) + 4) & ~3
        if kind == 'wstring':
            while d[v:v + 2] != b'\0\0':
                v += 2
            return (v + 5) & ~3
        if kind in ('pair', 'vector'):
            return v + (12 if kind == 'pair' else 16)
        if kind == 'struct':
            last, p = v + 8, self.u(v + 4)
            while p:
                typ, _key, w, following = struct.unpack_from('<4I', d, p)
                sub = STRUCT_ITEM[typ]
                last = max(last, p + 16)
                if sub not in ('int', 'float', 'name', 'strptr'):
                    last = max(last, self.end(sub, w))
                p = following
            return last
        typ, n, at = self.u(v), self.u(v + 4), self.u(v + 8)
        if typ == FLOATS:
            return v + 12
        sub, last = SECTION[typ >> 16], v + 12
        words = [at]
        if n != 1:
            words, last = struct.unpack_from(f'<{n}I', d, at), at + 4 * n
        if sub not in ('int', 'float', 'name', 'strptr'):
            for w in words:
                last = max(last, self.end(sub, w))
        return last

    def script(self, code):
        """Bytecode to text. Raises on any byte it does not know."""
        lines, line, depth, p = [], [], 1, 0
        nm = self.names.name

        def flush():
            nonlocal line, depth
            if not line:
                return
            first = line[0]
            if first in ('endif', 'else', 'elseif', 'repeat', 'endswitch', 'case', 'default'):
                depth = max(depth - 1, 1)
            out = ' '.join(line)
            out = re.sub(r' ?(\.|:) ?', r'\1', out).replace('$ ', '$')
            lines.append('\t' * depth + out)
            if first in OPEN or first in ('else', 'elseif'):
                depth += 1
            line = []

        while p < len(code):
            op = code[p]
            p += 1
            if op == 0x24:
                flush()
                if any(code[p:]):
                    raise ValueError(f'{len(code) - p} bytes after endscript')
                return lines
            if op == 0x00:
                line.append('begin')  # as 0x20: every script balances only this way
            elif op == 0x01:
                flush()
            elif op == 0x02:
                flush()
                p += 4  # line number
            elif op == 0x16:
                line.append(nm(struct.unpack_from('<I', code, p)[0]))
                p += 4
            elif op == 0x17:
                line.append(str(struct.unpack_from('<i', code, p)[0]))
                p += 4
            elif op == 0x18:
                line.append(f'0x{struct.unpack_from("<I", code, p)[0]:x}')
                p += 4
            elif op == 0x1A:
                line.append(f'{struct.unpack_from("<f", code, p)[0]:g}')
                p += 4
            elif op in (0x1B, 0x1C):
                n = struct.unpack_from('<I', code, p)[0]
                line.append(repr(code[p + 4:p + 4 + n].rstrip(b'\0').decode('latin1')))
                p += 4 + n
            elif op in (0x1E, 0x1F):
                n = 3 if op == 0x1E else 2
                line.append('(' + ', '.join(f'{x:g}' for x in struct.unpack_from(f'<{n}f', code, p)) + ')')
                p += 4 * n
            elif op == 0x2D:
                if code[p] != 0x16:
                    raise ValueError(f'argument without a name at {p:#x}')
                line.append(f'<{nm(struct.unpack_from("<I", code, p + 1)[0])}>')
                p += 5
            elif op == 0x2E:
                p += 4  # jump, to the end of a Random( block
                line.append('@')
            elif op in RANDOM:
                n = struct.unpack_from('<I', code, p)[0]
                weights = struct.unpack_from(f'<{n}H', code, p + 4)
                line.append(f'{RANDOM[op]}{list(weights)} @')
                p += 4 + 6 * n
            elif op == 0x30:
                line.append('RandomRange')
            elif op == 0x38:
                line.append('RandomRange2')
            elif op in (0x47, 0x48):
                line.append('if' if op == 0x47 else 'else')
                p += 2
            elif op == 0x27:
                line.append('elseif')
                p += 4  # jumps: next branch, end of the if
            elif op == 0x49:
                p += 2  # jump past the other cases
            elif op == 0x4A:
                n = struct.unpack_from('<H', code, p)[0]
                p = (p + 2 + 3) & ~3
                sub = Qb.__new__(Qb)
                sub.d, sub.names = code[p:p + n], self.names
                line.append(sub.struct(0, depth))
                p += n
            elif op in WORDS:
                line.append(WORDS[op])
            else:
                raise ValueError(f'opcode {op:#x} at {p - 1:#x}')
        raise ValueError('no endscript')

    def decompile(self):
        out = []
        for key, kind, val in self.sections():
            name = self.names.name(key)
            if kind == 'script':
                try:
                    body = self.script(val)
                except (ValueError, struct.error, IndexError) as e:
                    self.failed = getattr(self, 'failed', []) + [f'{name}: {e}']
                    body = [f'\t// not decoded: {e}', '\t// ' + val.hex()]
                out += [f'script {name}', *body, 'endscript', '']
            else:
                out.append(f'{name} = {val}')
        return '\n'.join(out) + '\n'


STRUCT_ITEM = {(k << 8) | 0: v for k, v in {
    0x03: 'int', 0x05: 'float', 0x07: 'string', 0x09: 'wstring', 0x0B: 'pair', 0x0D: 'vector', 0x15: 'struct',
    0x19: 'array', 0x1B: 'name', 0x35: 'strptr', 0x37: 'strptr', 0x39: 'strptr'}.items()}


def main():
    cmd, expanded, out = sys.argv[1:4]
    names = load_names(expanded)
    if cmd == 'names':
        with open(out, 'w') as f:
            f.writelines(f'{k:08x}\t{v}\n' for k, v in sorted(names.items()))
        print(f'{len(names)} names')
        return
    done, seen, scripts, failed = 0, {}, 0, []
    for path in sorted(glob.glob(f'{expanded}/**/*.pak.ps2', recursive=True)):
        rel = os.path.relpath(path, expanded).split('.')[0]
        for ext, name, keys, data in pak.read_pak(path):
            if ext not in ('.qb', '.mqb', '.sqb', '.nqb'):
                continue
            base = re.sub(r'\.ps2$', '', name.replace('\\', '/')) or f'{names.get(keys[2], f"{keys[2]:08x}")}{ext}'
            base = re.sub(r'[^A-Za-z0-9_./-]', '_', base).strip('/').replace('..', '_')
            try:
                qb = Qb(data, names)
                text = qb.decompile()
            except Exception as e:
                failed.append(f'{rel}: {base}: {type(e).__name__} {e}')
                continue
            failed += [f'{rel}: {base}: {x}' for x in getattr(qb, 'failed', [])]
            done += 1
            scripts += text.count('\nendscript')
            if text in seen:
                continue
            dst = os.path.join(out, rel, base + '.q')
            seen[text] = dst
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'w') as f:
                f.write(text)
    print(f'{done} files ({len(seen)} different), {scripts} scripts, {len(failed)} failures')
    for x in failed[:40]:
        print('  ', x)


if __name__ == '__main__':
    main()
