# Usage: python3 verify_fus.py RAMEXP2.fus  (galette writes the .fus file next to the .jed)
"""Simulate the galette .fus fuse map of the 22V10 and compare with the specification."""
import re, sys, itertools
order = [1,23,2,22,3,21,4,20,5,19,6,18,7,17,8,16,9,15,10,14,11,13]
olmc = {}
cur = None
for line in open(sys.argv[1]):
    m = re.match(r'Pin (\d+) = (\S+)\s+S0 = (\d)\s+S1 = (\d)', line)
    if m:
        cur = int(m.group(1)); olmc[cur] = {"name": m.group(2), "S0": int(m.group(3)), "rows": []}; continue
    m = re.match(r'\s*\d+\s+([x-]{4}(?: [x-]{4}){10})$', line.rstrip())
    if m and cur:
        olmc[cur]["rows"].append(m.group(1).replace(" ", ""))
    if line.startswith("SP"): cur = None

def row_true(row, lv):
    if set(row) == {"x"}: return False
    for c, f in enumerate(row):
        if f == "x":
            v = lv[order[c // 2]]
            if (v if c % 2 == 0 else not v) is False: return False
    return True

def evaluate(inp):
    lv = dict(inp)
    for p in olmc: lv.setdefault(p, True)
    for _ in range(3):
        for p, o in olmc.items():
            rows = o["rows"]
            if not row_true(rows[0], lv): continue
            s = any(row_true(r, lv) for r in rows[1:])
            lv[p] = s if o["S0"] else not s
    return lv

pins = {"A15":1,"A16":2,"A17":3,"A18":4,"A19":5,"MEMR":6,"MEMW":7,"ENn":8,"UC8n":9,"UD0n":10,"UD8n":11,"UE0n":13,"F0n":14,"F1n":15,"F2n":16}
err = 0
for bits in itertools.product([False, True], repeat=len(pins)):
    v = dict(zip(pins, bits))
    lv = evaluate({pins[k]: b for k, b in v.items()})
    a = sum(int(v[f"A{15+i}"]) << i for i in range(5)) << 15   # bus address of the 32K block
    seg = a >> 16
    code = (not v["F2n"]) * 4 + (not v["F1n"]) * 2 + (not v["F0n"])
    umbs = {0xC8000: not v["UC8n"], 0xD0000: not v["UD0n"], 0xD8000: not v["UD8n"], 0xE0000: not v["UE0n"]}
    conv = code != 0 and code + 1 <= seg <= 9
    umb = umbs.get(a, False)
    sel = (not v["ENn"]) and (conv or umb)
    exp = {19: not sel, 17: not sel, 20: not (sel and (not v["MEMR"] or not v["MEMW"]))}
    if sel:
        if conv:
            sram = (a & 0x78000) if seg < 8 else (a - 0x80000)
        else:
            sram = {0xC8000: 0x28000, 0xD0000: 0x20000, 0xD8000: 0x38000, 0xE0000: 0x30000}[a]
        exp[21] = bool(sram & 0x40000); exp[22] = bool(sram & 0x20000); exp[23] = bool(sram & 0x10000)
        if bool(sram & 0x8000) != v["A15"]: print("A15 mismatch", hex(a)); err += 1
    for p, e in exp.items():
        if lv[p] != e:
            err += 1
            if err < 10: print("MISMATCH pin", p, v, lv[p], e)
print("errors:", err)

# conflict table: which UMB blocks are usable per fill start
for code in range(8):
    used = set()
    for seg in range(code + 1, 10):
        if code: used.add(seg % 8)
    free = [b for b in range(8) if b not in used]
    umb_ok = [n for n, blk in (("C8", 2), ("D0", 2), ("D8", 3), ("E0", 3)) if blk in free]
    print(code, "fill from", (code + 1) * 64 if code else "-", "K  usable UMB:", umb_ok)
