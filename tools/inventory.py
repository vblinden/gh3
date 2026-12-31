#!/usr/bin/env python3
"""Print the song table of docs/INVENTORY.md from the extracted disc.

Usage: inventory.py DISC EXPANDED
"""
import collections
import os
import sys

import pak
import qb

LEVELS = ('easy', 'medium', 'hard', 'expert')


def raw_array(q, p):
    n, at = q.u(p + 4), q.u(p + 8)
    return [] if q.u(p) == qb.FLOATS else [q.u(at + 4 * i) for i in range(n)] if n > 1 else [at]


def main():
    disc, expanded = sys.argv[1:3]
    names = qb.load_names(expanded)
    text = {}
    for ext, name, _k, data in pak.read_pak(f'{expanded}/pak/qb.pak.ps2'):
        for want in ('songlist', 'guitar_progression'):
            if name.endswith(f'\\guitar\\{want}.qb.ps2'):
                text[want] = qb.Qb(data, names).decompile()
    props, song = collections.defaultdict(dict), None
    for line in text['songlist'].splitlines():
        if line.startswith('\t') and not line.startswith('\t\t') and line.endswith(' = {'):
            song = line.strip()[:-4].lower()
        elif line.startswith('\t\t') and ' = ' in line and song:
            k, v = line.strip().split(' = ', 1)
            props[song][k] = v.strip('\'"')
    songs = [x.strip().lower() for x in text['songlist'].split(']')[0].splitlines()[1:]]
    masks, bad = collections.Counter(), []
    print('| Song | Title | Artist | Audio key | Length | Notes easy / medium / hard / expert |')
    print('|---|---|---|---|---:|---|')
    for s in songs:
        key = pak.qbkey(s)
        imf = f'{disc}/MUSIC/{key >> 28:X}/{key:08X}.IMF'
        secs = os.path.getsize(imf) / 6 / 16 * 28 / 33075 if os.path.exists(imf) else 0
        path = f'{expanded}/songs/{s}.pak.ps2'
        counts = []
        if os.path.exists(path):
            for _e, _n, _k, data in pak.read_pak(path):
                if data[8:28] != qb.MAGIC:
                    continue
                q, p, at = qb.Qb(data, names), 28, {}
                while p < len(data):
                    if q.u(p) >> 16 != 0xC:
                        break
                    at[q.u(p + 4)] = q.u(p + 12)
                    p = q.end('array', q.u(p + 12))
                for lv in LEVELS:
                    a = raw_array(q, at[pak.qbkey(f'{s}_song_{lv}')]) if pak.qbkey(f'{s}_song_{lv}') in at else None
                    if a is None:
                        continue
                    if len(a) % 3 or a[::3] != sorted(a[::3]):
                        bad.append((s, lv))
                    counts.append(len(a) // 3)
                    masks.update(a[2::3])
        t = props[s]
        print(f'| `{s}` | {t.get("title", "")} | {t.get("artist", "")} | {key:08X} | '
              f'{int(secs // 60)}:{int(secs % 60):02d} | {" / ".join(map(str, counts)) or "none"} |')
    print(f'note masks used: {sorted(masks)}; malformed charts: {bad}', file=sys.stderr)


if __name__ == '__main__':
    main()
