#!/usr/bin/env python3
"""Assemble small, hand-written test scripts into QB bytecode, so that the tests
of port/src/qb.blood go through the same compiler as the disc's scripts.

The source is a list of space-separated words, one statement per line:
keywords and operators as tools/qb.py prints them, `<name>` a parameter, `$name`
a global, `p(x,y)` a pair, `'text'` a string, numbers, names. `random`,
`random2`, `norepeat` and `permute` take `( weight : alternative | ... )`, and
`range` comes before a pair.
"""
import struct

import pak

SIMPLE = {'{': 0x03, '}': 0x04, '[': 0x05, ']': 0x06, '=': 0x07, '.': 0x08, ',': 0x09, '-': 0x0A, '+': 0x0B,
          '/': 0x0C, '*': 0x0D, '(': 0x0E, ')': 0x0F, '<': 0x12, '<=': 0x13, '>': 0x14, '>=': 0x15, 'begin': 0x20,
          'repeat': 0x21, 'break': 0x22, 'endscript': 0x24, 'return': 0x29, '<...>': 0x2C, 'or': 0x32, 'and': 0x33,
          'not': 0x39, 'endswitch': 0x3D, ':': 0x42, '!=': 0x4C, 'range': 0x30}
RANDOMS = {'random': 0x2F, 'random2': 0x37, 'norepeat': 0x40, 'permute': 0x41}


def name(word):
    return struct.pack('<BI', 0x16, pak.qbkey(word))


def word_code(w):
    if w in SIMPLE:
        return bytes([SIMPLE[w]])
    if w.startswith('<'):
        return b'\x2d' + name(w[1:-1])
    if w.startswith('$<'):
        return b'\x4b' + word_code(w[1:])
    if w.startswith('$'):
        return b'\x4b' + name(w[1:])
    if w.startswith("'"):
        text = w[1:-1].encode() + b'\0'
        return struct.pack('<BI', 0x1B, len(text)) + text
    if w.startswith('p('):
        x, y = w[2:-1].split(',')
        return struct.pack('<Bff', 0x1F, float(x), float(y))
    if w.lstrip('-')[0].isdigit():
        if '.' in w:
            return struct.pack('<Bf', 0x1A, float(w))
        return struct.pack('<Bi', 0x17, int(w))
    return name(w)


class Assembler:
    def __init__(self, source):
        self.words = []
        for line in source.strip().splitlines():
            self.words += line.split() + ['\n']
        self.out = bytearray()
        self.pos = 0

    def patch(self, at):
        """Make the 16-bit jump at `at` land here."""
        struct.pack_into('<H', self.out, at, len(self.out) - at)

    def jump(self, op, count=1):
        self.out.append(op)
        at = len(self.out)
        self.out += bytes(2 * count)
        return at

    def block(self, stop):
        """Words up to one in `stop`, which is left unread."""
        ifs = []  # per open `if`: the jump of the last branch, and of `else`
        depth = 0
        while self.pos < len(self.words):
            w = self.words[self.pos]
            if not depth and w in stop:
                return
            self.pos += 1
            if w == '\n':
                self.out.append(0x01)
            elif w == 'if':
                ifs.append(self.jump(0x47))
            elif w == 'elseif':
                self.patch(ifs[-1])
                ifs[-1] = self.jump(0x27, 2)
            elif w == 'else':
                at = self.jump(0x48)
                self.patch(ifs[-1])
                ifs[-1] = at
            elif w == 'endif':
                self.out.append(0x28)
                self.patch(ifs.pop())
            elif w == 'switch':
                self.out.append(0x3C)
            elif w in ('case', 'default'):
                if self.seen_case():
                    self.jump(0x49)
                self.out.append(0x3E if w == 'case' else 0x3F)
                self.jump(0x49)
            elif w in RANDOMS:
                self.random(RANDOMS[w])
            else:
                if w == '(':
                    depth += 1
                elif w == ')':
                    depth -= 1
                self.out += word_code(w)

    def seen_case(self):
        """Whether the case before this one in the same switch needs a jump out."""
        level = 0
        for w in reversed(self.words[:self.pos - 1]):
            if w == 'endswitch':
                level += 1
            elif w == 'switch':
                if not level:
                    return False
                level -= 1
            elif w in ('case', 'default') and not level:
                return True
        return False

    def random(self, op):
        assert self.words[self.pos] == '('
        self.pos += 1
        weights, bodies = [], []
        outer = self.out
        while True:
            weights.append(int(self.words[self.pos]))
            assert self.words[self.pos + 1] == ':'
            self.pos += 2
            self.out = bytearray()
            self.block(('|', ')'))
            bodies.append(self.out)
            last = self.words[self.pos] == ')'
            self.pos += 1
            if last:
                break
        self.out = outer
        n = len(weights)
        self.out += struct.pack(f'<BI{n}H', op, n, *weights)
        sizes = [len(b) + (5 if i + 1 < n else 0) for i, b in enumerate(bodies)]
        first = len(self.out) + 4 * n
        for i in range(n):
            start = first + sum(sizes[:i])
            self.out += struct.pack('<I', start - (len(self.out) + 4))
        end = first + sum(sizes)
        for i, body in enumerate(bodies):
            self.out += body
            if i + 1 < n:
                self.out.append(0x2E)
                self.out += struct.pack('<I', end - (len(self.out) + 4))


def assemble(source):
    a = Assembler(source)
    a.block(())
    a.out.append(0x24)
    return bytes(a.out)
