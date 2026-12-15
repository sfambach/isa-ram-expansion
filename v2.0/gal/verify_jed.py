#!/usr/bin/env python3
"""Exhaustive check of RAMEXP2.jed against the v2.0 memory map.

Simulates the GAL22V10 fuse map (combinational outputs with pin feedback) for
all 2^15 input combinations (A15..A19, /MEMR, /MEMW, 8 switches) and compares
/CE, /LED, /BUFOE and the SRAM address with a plain Python model. Also checks
that no SRAM 32K block is used by two bus addresses for any switch setting.
Usage: python3 verify_jed.py RAMEXP2.jed
"""
import itertools
import sys

COL = {1: 0, 2: 4, 3: 8, 4: 12, 5: 16, 6: 20, 7: 24, 8: 28, 9: 32, 10: 36, 11: 40,
       13: 42, 14: 38, 15: 34, 16: 30, 17: 26, 18: 22, 19: 18, 20: 14, 21: 10, 22: 6, 23: 2}
ROWS = {23: (1, 9), 22: (10, 11), 21: (21, 13), 20: (34, 15), 19: (49, 17),
        18: (66, 17), 17: (83, 15), 16: (98, 13), 15: (111, 11), 14: (122, 9)}
PIN = dict(A15=1, A16=2, A17=3, A18=4, A19=5, MEMR=6, MEMW=7, ENn=8, UC8n=9, UD0n=10, UD8n=11,
           UE0n=13, F0n=14, F1n=15, F2n=16, LED=17, CE=19, BUFOE=20, SA18=21, SA17=22, SA16=23)
START = {1: 1, 2: 2, 3: 3, 4: 4, 5: 6, 6: 8, 7: 9}          # fill start in 64K segments
UMB_SW = {0x19: 'UC8n', 0x1A: 'UD0n', 0x1B: 'UD8n', 0x1C: 'UE0n'}
UMB_SRAM = {0x19: 5, 0x1A: 4, 0x1B: 7, 0x1C: 6}              # SRAM 32K block: C8->160K, D0->128K, D8->224K, E0->192K
UMB_FREE = {0x19: (0, 3, 4, 5, 6, 7), 0x1A: (0, 3, 4, 5, 6, 7), 0x1B: (0, 4, 5, 6, 7), 0x1C: (0, 4, 5, 6, 7)}


def load(path):
    fuse = [0] * 5892
    for line in open(path, encoding='latin-1'):
        if line.startswith('*L'):
            addr, bits = line[2:].split()
            for i, ch in enumerate(bits):
                fuse[int(addr) + i] = int(ch)
    return fuse


def simulate(fuse, lv):
    arch = fuse[5808:5828]
    s = {p: (arch[2 * (23 - p)], arch[2 * (23 - p) + 1]) for p in ROWS}
    outs = [p for p in ROWS if s[p][1] and any(fuse[(ROWS[p][0] + 1) * 44:(ROWS[p][0] + ROWS[p][1]) * 44])]
    for p in outs:
        lv.setdefault(p, 1)
    for _ in range(10):
        changed = False
        for p in outs:
            first, cnt = ROWS[p]
            total = 0
            for r in range(first + 1, first + cnt):
                row = fuse[r * 44:(r + 1) * 44]
                if all(row[c] or lv.get(q, 1) for q, c in COL.items()) and \
                        all(row[c + 1] or not lv.get(q, 1) for q, c in COL.items()):
                    total = 1
                    break
            val = total if s[p][0] else 1 - total
            if lv[p] != val:
                lv[p], changed = val, True
        if not changed:
            return lv
    raise RuntimeError('feedback does not settle')


def model(block, sw):
    """block = A19..A15 (32K), sw = dict name -> ON. Returns SRAM 32K block or None."""
    if not sw['ENn']:
        return None
    code = sw['F2n'] * 4 + sw['F1n'] * 2 + sw['F0n']
    seg = block >> 1
    if code and START[code] <= seg <= (8 if code == 1 else 9):
        return block % 16
    if block in UMB_SRAM and sw[UMB_SW[block]] and code in UMB_FREE[block]:
        return UMB_SRAM[block]
    return None


def main(path):
    fuse = load(path)
    names = ['ENn', 'UC8n', 'UD0n', 'UD8n', 'UE0n', 'F0n', 'F1n', 'F2n']
    errors = cases = 0
    for bits in itertools.product((0, 1), repeat=8):
        sw = dict(zip(names, bits))
        used = {}
        for block in range(32):
            exp = model(block, sw)
            if exp is not None:
                if exp in used:
                    errors += 1
                used[exp] = block
            for memr, memw in ((0, 0), (1, 0), (0, 1), (1, 1)):
                lv = {PIN['A%d' % (15 + i)]: block >> i & 1 for i in range(5)}
                lv[PIN['MEMR']] = 0 if memr else 1
                lv[PIN['MEMW']] = 0 if memw else 1
                for n in names:
                    lv[PIN[n]] = 0 if sw[n] else 1
                out = simulate(fuse, lv)
                cases += 1
                sel = exp is not None
                if (out[PIN['CE']] == 0) != sel or (out[PIN['LED']] == 0) != sel or \
                        (out[PIN['BUFOE']] == 0) != (sel and (memr or memw)):
                    errors += 1
                if sel:
                    sram = out[PIN['SA18']] * 8 + out[PIN['SA17']] * 4 + out[PIN['SA16']] * 2 + (block & 1)
                    if sram != exp:
                        errors += 1
    print('cases: %d, errors: %d' % (cases, errors))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'RAMEXP2.jed'))
