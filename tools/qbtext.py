"""Reader for the text that tools/qb.py writes (expanded/q): globals, arrays, structs and vectors."""
import re

TOKEN = re.compile(r"""\s+|//[^\n]*|(?P<str>L?'(?:[^'\\]|\\.)*'|L?"(?:[^"\\]|\\.)*")|(?P<tick>`[^`]*`)
                   |(?P<punct>[\[\]{}()=,])|(?P<word>[^\s\[\]{}()=,'"`]+)""", re.X)


class Ref(str):
    """`$name`: a reference to a global."""


def tokens(text):
    out = []
    for m in TOKEN.finditer(text):
        if m.lastgroup:
            out.append((m.lastgroup, m.group(m.lastgroup)))
    return out


def number(word):
    for kind in (int, float):
        try:
            return kind(word)
        except ValueError:
            pass
    return word


class Struct(dict):
    """Keys are lower case. Bare words are flags (value True); bare `$name`s are kept in `refs`."""

    def __init__(self):
        super().__init__()
        self.refs = []


def value(toks, i):
    kind, text = toks[i]
    if text == '[':
        out, i = [], i + 1
        while toks[i][1] != ']':
            if toks[i][1] == ',':
                i += 1
                continue
            v, i = value(toks, i)
            out.append(v)
        return out, i + 1
    if text == '{':
        out, i = Struct(), i + 1
        while toks[i][1] != '}':
            word = toks[i][1]
            if toks[i + 1][1] == '=':
                out[word.strip('`').lower()], i = value(toks, i + 2)
            elif word.startswith('$'):
                out.refs.append(word[1:].lower())
                i += 1
            else:
                out[word.strip('`').lower()] = True
                i += 1
        return out, i + 1
    if text == '(':
        out, i = [], i + 1
        while toks[i][1] != ')':
            if toks[i][1] != ',':
                out.append(float(toks[i][1]))
            i += 1
        return tuple(out), i + 1
    if kind == 'word':
        if text.startswith('$'):
            return Ref(text[1:].lower()), i + 1
        return number(text), i + 1
    return text.strip('`\'"'), i + 1


def read(path):
    """{lower case global name: value} of every global; scripts are skipped."""
    text = open(path, encoding='latin1').read()
    toks = tokens(re.sub(r'^script .*?^endscript[^\n]*$', '', text, flags=re.M | re.S))
    out, i = {}, 0
    while i + 2 < len(toks):
        if toks[i + 1][1] != '=':
            raise ValueError(f'{path}: expected a global, got {toks[i]} {toks[i + 1]}')
        name = toks[i][1].strip('`').lower()
        out[name], i = value(toks, i + 2)
    return out
