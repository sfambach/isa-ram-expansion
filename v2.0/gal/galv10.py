#!/usr/bin/env python3
"""Minimal GAL22V10 assembler for combinational designs (GALasm source subset).

Implements the GALasm 2.1 fuse-map rules for the GAL22V10 (array columns,
OLMC rows, S0/S1 bits, JEDEC format and checksums) for sum-of-products
equations without registers, .E/.T/.R suffixes, AR or SP.
Usage: galv10.py design.pld  -> writes design.jed next to it.
"""
import re
import sys

COL = {1: 0, 2: 4, 3: 8, 4: 12, 5: 16, 6: 20, 7: 24, 8: 28, 9: 32, 10: 36, 11: 40,
       13: 42, 14: 38, 15: 34, 16: 30, 17: 26, 18: 22, 19: 18, 20: 14, 21: 10, 22: 6, 23: 2}
ROWS = {23: (1, 9), 22: (10, 11), 21: (21, 13), 20: (34, 15), 19: (49, 17),
        18: (66, 17), 17: (83, 15), 16: (98, 13), 15: (111, 11), 14: (122, 9)}
NCOL, NROW, NFUSE = 44, 132, 5892
PROGRAM = "galv10.py 1.0"


def neg_count(tok):
    m = re.match(r'[/!]*', tok)
    return len(m.group(0)), tok[m.end():]


def assemble(src):
    src = src.replace('\r\n', '\n')
    lines = src.split('\n')
    if not lines[0].startswith('GAL22V10'):
        raise SystemExit('only GAL22V10 supported')
    sig = re.split(r'[\t\n]', lines[1])[0][:8].encode('latin-1')
    body = '\n'.join(lines[2:])
    body = re.sub(r';[^\n]*', '', body)
    head, _, _ = body.partition('DESCRIPTION')
    toks = re.findall(r'[/!]*[A-Za-z0-9_]+|[=*&+#]', head)
    pins, decl_neg = {}, {}
    for i in range(24):
        n, name = neg_count(toks[i])
        pins[name] = i + 1
        decl_neg[name] = n % 2
    toks = toks[24:]
    eqs, i = [], 0
    while i < len(toks):
        n, tgt = neg_count(toks[i])
        if toks[i + 1] != '=':
            raise SystemExit('expected = after ' + tgt)
        i += 2
        terms = [[]]
        while True:
            terms[-1].append(toks[i])
            i += 1
            if i < len(toks) and toks[i] in '*&':
                i += 1
            elif i < len(toks) and toks[i] in '+#':
                terms.append([])
                i += 1
            else:
                break
        eqs.append((tgt, (n + decl_neg[tgt]) % 2, terms))
    fuse = [1] * (NROW * NCOL) 
    state = {p: 'unused' for p in ROWS}
    active_high = {}
    for tgt, low, terms in eqs:
        p = pins[tgt]
        if p not in ROWS or state[p] == 'out':
            raise SystemExit('bad target ' + tgt)
        state[p] = 'out'
        active_high[p] = not low
    for tgt, low, terms in eqs:
        for t in terms:
            for lit in t:
                _, name = neg_count(lit)
                p = pins[name]
                if p in ROWS and state[p] == 'unused':
                    state[p] = 'input'
    for tgt, low, terms in eqs:
        first, cnt = ROWS[pins[tgt]]
        if len(terms) > cnt - 1:
            raise SystemExit('too many product terms for ' + tgt)
        for r, t in enumerate(terms):
            row = first + 1 + r
            for lit in t:
                n, name = neg_count(lit)
                if name == 'GND':
                    fuse[row * NCOL:(row + 1) * NCOL] = [0] * NCOL
                    continue
                if name == 'VCC':
                    continue
                inv = (n + decl_neg[name]) % 2
                fuse[row * NCOL + COL[pins[name]] + inv] = 0
        for row in range(first + 1 + len(terms), first + cnt):
            fuse[row * NCOL:(row + 1) * NCOL] = [0] * NCOL
    for p, st in state.items():
        if st != 'out':
            first, cnt = ROWS[p]
            fuse[first * NCOL:(first + cnt) * NCOL] = [0] * (cnt * NCOL)
    fuse[0:NCOL] = [0] * NCOL
    fuse[131 * NCOL:132 * NCOL] = [0] * NCOL
    arch = []
    for p in range(23, 13, -1):
        s0 = 1 if state[p] == 'out' and active_high[p] else 0
        s1 = 1 if state[p] in ('out', 'input') else 0
        arch += [s0, s1]
    sigf = []
    for k in range(8):
        b = sig[k] if k < len(sig) else 0
        sigf += [(b >> (7 - j)) & 1 for j in range(8)]
    allf = fuse + arch + sigf
    assert len(allf) == NFUSE
    out = ['Used Program:   ' + PROGRAM, 'GAL-Assembler:  ' + PROGRAM,
           'Device:         GAL22V10', '', '*F0', '*G0', '*QF%d' % NFUSE]
    for r in range(NROW):
        row = fuse[r * NCOL:(r + 1) * NCOL]
        if any(row):
            out.append('*L%04d %s' % (r * NCOL, ''.join(map(str, row))))
    out.append('*L%04d %s' % (5808, ''.join(map(str, arch))))
    out.append('*L%04d %s' % (5828, ''.join(map(str, sigf))))
    cs = 0
    for k in range(0, NFUSE, 8):
        b = 0
        for j in range(8):
            if k + j < NFUSE and allf[k + j]:
                b |= 1 << j
        cs = (cs + b) & 0xFFFF
    out += ['*C%04x' % cs, '*']
    text = '\x02\n' + '\n'.join(out) + '\n\x03'
    tcs = sum(text.encode('latin-1')) & 0xFFFF
    return text + '%04x\n' % tcs


if __name__ == '__main__':
    path = sys.argv[1]
    jed = assemble(open(path, encoding='latin-1').read())
    open(re.sub(r'\.[^./]*$', '', path) + '.jed', 'w', encoding='latin-1', newline='\n').write(jed)
