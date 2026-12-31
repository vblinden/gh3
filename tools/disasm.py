#!/usr/bin/env python3
"""Disassemble the GH3 executable with the original names filled in.

Needs llvm-objdump (brew install llvm). Usage:
  disasm.py all ELF SYMBOLS.bin NAMES.tsv OUT.s    everything, one label per function
  disasm.py show OUT.s NAME ...                    print functions whose name contains NAME
Calls show the function name, `lui`+`addiu/ori/lw..` pairs show the symbol,
string or script name (QbKey) they build.
"""
import os
import re
import shutil
import struct
import subprocess
import sys

import symbols

OBJDUMP = shutil.which('llvm-objdump') or '/opt/homebrew/opt/llvm/bin/llvm-objdump'
LINE = re.compile(r'^\s*([0-9a-f]+): (?:[0-9a-f]{2} ){4}\s*\t(\S+)\s*(.*)$')
GP_NAME = '_gp'


def annotate(elf, syms, names):
    segs = symbols.load(elf)
    starts = {a: n for a, _s, n in syms}
    order = sorted(starts)
    import bisect

    def near(v):
        i = bisect.bisect_right(order, v) - 1
        if i < 0 or v - order[i] > 0x8000:
            return None
        off = v - order[i]
        return starts[order[i]] + (f'+0x{off:x}' if off else '')

    def cstr(v):
        for va, d in segs:
            if va <= v < va + len(d):
                s = d[v - va:v - va + 60].split(b'\0')[0]
                if len(s) > 3 and all(32 <= c < 127 for c in s):
                    return s.decode()
        return None

    def f32(v):
        for va, d in segs:
            if va <= v <= va + len(d) - 4:
                return struct.unpack_from('<f', d, v - va)[0]
        return None

    def note(v):
        if v in names:
            return f'#{names[v]}'
        if not 0x100000 <= v < 0x2000000:
            f = struct.unpack('<f', struct.pack('<I', v))[0]
            return f'{f:g}f' if 1e-6 < abs(f) < 1e7 else None
        s = cstr(v)
        if s and v >= 0x337000:
            return repr(s)
        n = near(v)
        f = f32(v)
        if n and f is not None and 1e-6 < abs(f) < 1e7 and v >= 0x32A100:
            n += f' ={f:g}'
        return n

    gp = next((a for a, _s, n in syms if n == GP_NAME), None)
    out = subprocess.run([OBJDUMP, '-d', '--mcpu=r5900', elf], capture_output=True, text=True, check=True).stdout
    hi = {}
    for line in out.splitlines():
        m = LINE.match(line)
        if not m:
            continue
        at, op, args = int(m[1], 16), m[2], m[3].split(' <')[0]
        if at in starts:
            hi = {}
            yield f'\n{starts[at]}:'
        note_ = None
        t = re.search(r'0x([0-9a-f]+)$', args)
        if op in ('jal', 'j') and t:
            v = int(t[1], 16)
            note_ = starts.get(v) or near(v)
        elif op == 'lui':
            r, v = args.split(', ')
            hi[r] = int(v, 0) << 16 & 0xFFFFFFFF
        elif op in ('addiu', 'ori', 'daddiu') and args.count(',') == 2:
            d, s, v = args.split(', ')
            v = int(v, 0)
            if s in hi:
                full = (hi[s] | v) if op == 'ori' else (hi[s] + v) & 0xFFFFFFFF
                note_ = note(full)
                hi[d] = full
            else:
                hi.pop(d, None)
                if s == '$gp' and gp:
                    note_ = note(gp + v)
        else:
            m2 = re.match(r'(\S+), (-?0x[0-9a-f]+|-?\d+)\((\S+)\)$', args)
            if m2:
                base = hi.get(m2[3], gp if m2[3] == '$gp' else None)
                if base is not None:
                    note_ = note(base + int(m2[2], 0) & 0xFFFFFFFF)
                if op.startswith('l'):
                    hi.pop(m2[1], None)
            elif args and op[0] != 's' and op[0] != 'b':
                hi.pop(args.split(',')[0], None)
        yield f'{at:06x} {op:8s}{args}' + (f'    ; {note_}' if note_ else '')


def main():
    if sys.argv[1] == 'show':
        text = open(sys.argv[2]).read().split('\n\n')
        for block in text:
            head = block.lstrip('\n').split('\n', 1)[0]
            if any(w in head for w in sys.argv[3:]):
                print(block.strip('\n'), '\n')
        return
    elf, table, tsv, out = sys.argv[2:6]
    names = {int(k, 16): v for k, v in (x.rstrip('\n').split('\t') for x in open(tsv))}
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    with open(out, 'w') as f:
        for line in annotate(elf, symbols.read(table), names):
            f.write(line + '\n')


if __name__ == '__main__':
    main()
