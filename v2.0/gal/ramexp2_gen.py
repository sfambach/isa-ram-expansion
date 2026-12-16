#!/usr/bin/env python3
"""GAL program generator for the ISA RAM expansion v2.0.

Builds the GAL22V10 equations (.pld) and the fuse map (.jed) from a small JSON
memory map, checks the result by simulating the fuse map and prints the
minipro command to program an ATF22V10C.

The board wiring stays the same (pins, switches, SRAM A15 = bus A15); only the
meaning of the switches changes:
  SW1        card enable
  SW2-SW4    conventional fill, 8 codes (code 0 = off), start address per code
  SW5-SW8    one UMB 32K block each, bus address per switch

Usage:
  python3 ramexp2_gen.py config.json            -> <name>.pld + <name>.jed
  python3 ramexp2_gen.py --example > my.json    -> example config (= RAMEXP2)

Config keys:
  name        8 characters max, file name and JEDEC signature
  fill_start  7 start addresses in KB for the codes 1..7 (SW2 = MSB), multiple of 32.
              RAM is mapped from the start up to 640 KB, at most 512 KB.
  umb         4 bus addresses (hex, 32K aligned, A0000-FFFFF) for SW5..SW8,
              or null for an unused switch.
Each UMB block gets a fixed SRAM block. The GAL ignores a UMB switch when the
selected fill already uses that SRAM block, so no SRAM area is ever used twice.
"""
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import galv10  # noqa: E402
import verify_jed  # noqa: E402

EXAMPLE = {
    "name": "RAMEXP2",
    "fill_start": [64, 128, 192, 256, 384, 512, 576],
    "umb": ["C8000", "D0000", "D8000", "E0000"],
}
PINS = ('A15 A16 A17 A18 A19 MEMR MEMW ENn UC8n UD0n UD8n GND '
        'UE0n F0n F1n F2n LED CONV CE BUFOE SA18 SA17 SA16 VCC').split()
UMB_SW = ['UC8n', 'UD0n', 'UD8n', 'UE0n']          # board signals of SW5..SW8
LIMIT = {'CONV': 16, 'CE': 16, 'SA18': 12, 'SA17': 10, 'SA16': 8}


# ---------------------------------------------------------------- memory map
def fill_blocks(start_kb):
    """Bus 32K blocks of one fill code: start .. min(640K, start + 512K)."""
    end = min(640, start_kb + 512)
    return list(range(start_kb // 32, end // 32))


def conv_sram(block):
    """Conventional RAM: 0-512K identity, 512-640K -> SRAM 0-128K."""
    return block if block < 16 else block - 16


def build_map(cfg):
    starts = cfg['fill_start']
    if len(starts) != 7:
        raise SystemExit('fill_start needs 7 values (codes 1..7)')
    for s in starts:
        if s % 32 or not 0 <= s < 640:
            raise SystemExit('fill_start %r: multiple of 32 below 640 expected' % s)
    fills = {0: []}
    for code, s in enumerate(starts, 1):
        fills[code] = fill_blocks(s)
    used = {c: {conv_sram(b) for b in bl} for c, bl in fills.items()}
    umb = cfg['umb'] + [None] * (4 - len(cfg['umb']))
    umb_bus, umb_sram = {}, {}
    taken = set()
    for i, adr in enumerate(umb[:4]):
        if adr is None:
            continue
        a = int(str(adr), 16)
        if a % 0x8000 or not 0xA0000 <= a <= 0xF8000:
            raise SystemExit('umb %s: 32K aligned address A0000-F8000 expected' % adr)
        blk = a >> 15
        if blk in umb_bus.values():
            raise SystemExit('umb %s used twice' % adr)
        # SRAM A15 is wired to bus A15: the SRAM block must have the same A15 parity
        cand = [s for s in range(16) if s % 2 == blk % 2 and s not in taken]
        best = max(cand, key=lambda s: (sum(s not in used[c] for c in fills), s))
        taken.add(best)
        umb_bus[i], umb_sram[i] = blk, best
    allowed = {i: [c for c in fills if umb_sram[i] not in used[c]] for i in umb_bus}
    return fills, umb_bus, umb_sram, allowed


# ---------------------------------------------------------------- minimizer
def minimize(nvars, on, dc=()):
    """Quine-McCluskey with don't cares. Returns cubes as strings over '01-'."""
    on, dc = set(on), set(dc)
    if not on:
        return []
    cur = {format(m, '0%db' % nvars) for m in on | dc}
    primes = set()
    while cur:
        nxt, merged = set(), set()
        lst = sorted(cur)
        for a, b in itertools.combinations(lst, 2):
            diff = [k for k in range(nvars) if a[k] != b[k]]
            if len(diff) == 1 and '-' not in (a[diff[0]], b[diff[0]]):
                nxt.add(a[:diff[0]] + '-' + a[diff[0] + 1:])
                merged |= {a, b}
        primes |= cur - merged
        cur = nxt

    def covers(c, m):
        s = format(m, '0%db' % nvars)
        return all(x == '-' or x == y for x, y in zip(c, s))
    primes = [p for p in primes if any(covers(p, m) for m in on)]
    left, cover = set(on), []
    while left:   # essential first, then greedy by coverage and size
        ess = None
        for m in left:
            ps = [p for p in primes if covers(p, m)]
            if len(ps) == 1:
                ess = ps[0]
                break
        p = ess or max(primes, key=lambda p: (sum(covers(p, m) for m in left), p.count('-')))
        cover.append(p)
        left = {m for m in left if not covers(p, m)}
    return cover


def terms(cubes, names, fixed=()):
    out = []
    for c in cubes:
        lits = list(fixed)
        for v, n in zip(c, names):
            if v == '1':
                lits.append(n)
            elif v == '0':
                lits.append('/' + n)
        out.append(' * '.join(lits) if lits else 'VCC')
    return out


# ---------------------------------------------------------------- equations
def equations(cfg):
    fills, umb_bus, umb_sram, allowed = build_map(cfg)
    eq = {}
    # /CONV: vars ENn F2n F1n F0n A19 A18 A17 A16 A15 (switch inputs: 0 = ON)
    names = ['ENn', 'F2n', 'F1n', 'F0n', 'A19', 'A18', 'A17', 'A16', 'A15']
    on = []
    for code in range(8):
        for b in fills[code]:
            f = (~code) & 7  # switch ON = low
            on.append((0 << 8) | (f << 5) | b)
    eq['CONV'] = terms(minimize(9, on), names)
    # /CE = /CONV + UMB terms (vars F2n F1n F0n per block)
    ce = ['/CONV']
    for i, blk in umb_bus.items():
        fixed = ['/ENn', '/' + UMB_SW[i]] + [('A%d' % (15 + k)) if blk >> k & 1 else '/A%d' % (15 + k)
                                             for k in (4, 3, 2, 1, 0)]
        on = [(~c) & 7 for c in allowed[i]]
        ce += terms(minimize(3, on), ['F2n', 'F1n', 'F0n'], fixed)
    eq['CE'] = ce
    # SRAM A16..A18: functions of the bus block (A19..A15), unused blocks don't care
    smap = {b: conv_sram(b) for b in range(20)}
    smap.update({umb_bus[i]: umb_sram[i] for i in umb_bus})
    for bit, name in ((3, 'SA18'), (2, 'SA17'), (1, 'SA16')):
        on = [b for b, s in smap.items() if s >> bit & 1]
        dc = [b for b in range(32) if b not in smap]
        eq[name] = terms(minimize(5, on, dc), ['A19', 'A18', 'A17', 'A16', 'A15'])
    for n, lim in LIMIT.items():
        cnt = len(eq[n]) if n != 'CE' else len(eq[n])
        if cnt > lim:
            raise SystemExit('%s needs %d product terms, the GAL22V10 pin has %d' % (n, cnt, lim))
    return eq, (fills, umb_bus, umb_sram, allowed)


def pld(cfg, eq, info):
    fills, umb_bus, umb_sram, allowed = info
    L = ['GAL22V10', cfg['name'], '',
         '   '.join(PINS[:12]), '   '.join(PINS[12:]), '',
         '; generated by ramexp2_gen.py from a JSON memory map - do not edit by hand',
         '; fill codes (SW2 SW3 SW4, ON = 1):']
    for c in range(1, 8):
        b = fills[c]
        L.append(';   %d%d%d  %dK..%dK' % (c >> 2 & 1, c >> 1 & 1, c & 1, b[0] * 32, (b[-1] + 1) * 32))
    for i, blk in umb_bus.items():
        L.append('; SW%d UMB %05X -> SRAM %dK, allowed with fill codes %s'
                 % (5 + i, blk << 15, umb_sram[i] * 32, ','.join(map(str, allowed[i]))))
    L.append('')

    def put(lhs, ts):
        L.append('%s = %s' % (lhs, ts[0]))
        L.extend('%s+ %s' % (' ' * (len(lhs) + 1), t) for t in ts[1:])
        L.append('')
    put('/CONV', eq['CONV'] or ['GND'])
    put('/CE', eq['CE'])
    put('/BUFOE', ['/CE * /MEMR', '/CE * /MEMW'])
    put('/LED', ['/CE'])
    for n in ('SA18', 'SA17', 'SA16'):
        put(n, eq[n] or ['GND'])
    L += ['DESCRIPTION', '', 'ISA RAM expansion v2.0 - generated memory map %s' % cfg['name']]
    return '\n'.join(L) + '\n'


def check(jed_path, info):
    fills, umb_bus, umb_sram, allowed = info
    fuse = verify_jed.load(jed_path)
    P = verify_jed.PIN
    names = ['ENn', 'UC8n', 'UD0n', 'UD8n', 'UE0n', 'F0n', 'F1n', 'F2n']
    errors = cases = 0
    for bits in itertools.product((0, 1), repeat=8):
        sw = dict(zip(names, bits))       # 1 = switch ON
        code = sw['F2n'] * 4 + sw['F1n'] * 2 + sw['F0n']
        used = set()
        for block in range(32):
            exp = None
            if sw['ENn']:
                if block in fills[code]:
                    exp = conv_sram(block)
                for i, blk in umb_bus.items():
                    if blk == block and sw[UMB_SW[i]] and code in allowed[i]:
                        exp = umb_sram[i]
            if exp is not None:
                if exp in used:
                    errors += 1
                used.add(exp)
            for memr, memw in ((0, 0), (1, 0), (0, 1)):
                lv = {P['A%d' % (15 + i)]: block >> i & 1 for i in range(5)}
                lv[P['MEMR']], lv[P['MEMW']] = 1 - memr, 1 - memw
                for n in names:
                    lv[P[n]] = 0 if sw[n] else 1
                out = verify_jed.simulate(fuse, lv)
                cases += 1
                sel = exp is not None
                if (out[P['CE']] == 0) != sel or (out[P['BUFOE']] == 0) != (sel and (memr or memw)):
                    errors += 1
                elif sel and out[P['SA18']] * 8 + out[P['SA17']] * 4 + out[P['SA16']] * 2 + (block & 1) != exp:
                    errors += 1
    return cases, errors


def main(argv):
    if len(argv) > 1 and argv[1] == '--example':
        print(json.dumps(EXAMPLE, indent=2))
        return 0
    if len(argv) < 2:
        print(__doc__)
        return 1
    cfg = json.load(open(argv[1]))
    cfg['name'] = cfg['name'][:8]
    eq, info = equations(cfg)
    base = os.path.join(os.path.dirname(os.path.abspath(argv[1])), cfg['name'])
    src = pld(cfg, eq, info)
    open(base + '.pld', 'w').write(src)
    open(base + '.jed', 'w', encoding='latin-1', newline='\n').write(galv10.assemble(src))
    cases, errors = check(base + '.jed', info)
    print('%s.pld / %s.jed written, product terms: %s' % (
        cfg['name'], cfg['name'], ', '.join('%s %d' % (n, len(eq[n])) for n in LIMIT)))
    print('simulation: %d cases, %d errors' % (cases, errors))
    if errors:
        return 1
    print('program:   minipro -p ATF22V10C -w %s.jed' % cfg['name'])
    print('verify:    minipro -p ATF22V10C -m %s.jed' % cfg['name'])
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
