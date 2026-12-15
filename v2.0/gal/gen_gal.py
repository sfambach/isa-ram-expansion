# Usage: python3 gen_gal.py RAMEXP2.pld && galette RAMEXP2.pld && python3 verify_fus.py RAMEXP2.fus
"""Generate RAMEXP2.pld (galette/GALasm) for the ISA RAM expansion v2.0 and verify it."""
import itertools, sys
from sympy import symbols
from sympy.logic import SOPform

# variables (logical, active-high meaning)
names = ["A19","A18","A17","A16","A15","EN","F2","F1","F0","C8","D0","D8","E0"]

def spec(v):
    a = (v["A19"]<<4)|(v["A18"]<<3)|(v["A17"]<<2)|(v["A16"]<<1)|v["A15"]
    seg = a >> 1                       # 64 KiB segment 0..15
    code = (v["F2"]<<2)|(v["F1"]<<1)|v["F0"]
    if not v["EN"]:
        return False
    conv = code != 0 and (code + 1) <= seg <= 9    # fill from (code+1)*64K up to 640K
    umb = (a == 0b11001 and v["C8"]) or (a == 0b11010 and v["D0"]) or \
          (a == 0b11011 and v["D8"]) or (a == 0b11100 and v["E0"])
    return conv or umb

syms = symbols(names)
mins = []
for bits in itertools.product([0,1], repeat=len(names)):
    v = dict(zip(names, bits))
    if spec(v):
        mins.append(list(bits))
expr = SOPform(syms, mins)
terms = expr.args if expr.func.__name__ == "Or" else (expr,)

# pin level mapping: address bits active high; switches are low when ON
pin = {"EN":"/ENn","F2":"/F2n","F1":"/F1n","F0":"/F0n","C8":"/UC8n","D0":"/UD0n","D8":"/UD8n","E0":"/UE0n"}
def lit(s):
    neg = s.func.__name__ == "Not"
    n = str(s.args[0] if neg else s)
    p = pin.get(n, n)
    if neg:
        p = p[1:] if p.startswith("/") else "/" + p
    return p
pterms = []
for t in terms:
    lits = t.args if t.func.__name__ == "And" else (t,)
    pterms.append(" * ".join(lit(l) for l in lits))
print(len(pterms), "product terms for /CE", file=sys.stderr)
assert len(pterms) <= 16
ce = " + ".join(pterms)

pld = f"""GAL22V10
RAMEXP2

A15   A16   A17   A18   A19   MEMR  MEMW  ENn   UC8n  UD0n  UD8n  GND
UE0n  F0n   F1n   F2n   LED   NC    CE    BUFOE SA18  SA17  SA16  VCC

/CE = {ce}

/BUFOE = /CE * /MEMR + /CE * /MEMW

/LED = /CE

SA18 = A18 * /A19

SA17 = A17 * /A19 + A17 * /A18 + A19 * A18

SA16 = A16 * /A19 + A16 * /A18 + A19 * A18 * /A17 * A16 * A15 + A19 * A18 * A17 * /A16 * /A15

DESCRIPTION

ISA RAM expansion v2.0 - address decoder and bank remapper (ATF22V10C)
Replaces U2 (74LS151), U4 (74LS02), U5 (74LS00) of v1.1.

Inputs: A15..A19, /MEMR, /MEMW from the ISA bus; 8 DIP switches
(switch ON = pin low, pull-ups on the board).
  ENn          SW1  card enable
  F2n F1n F0n  SW2..SW4  conventional fill start, binary (SW2 = MSB):
               0 = off, 1 = 128K, 2 = 192K, 3 = 256K, 4 = 320K,
               5 = 384K, 6 = 448K, 7 = 512K; RAM is mapped from there up to 640K
  UC8n UD0n UD8n UE0n  SW5..SW8  UMB 32K blocks C8000, D0000, D8000, E0000

SRAM mapping (no mirror, no double use):
  conventional 128K..512K  -> SRAM 128K..512K (bus A18..A16 passed through)
  conventional 512K..640K  -> SRAM 0..128K
  UMB C8000/D0000          -> SRAM 128K..192K (free when fill start >= 192K)
  UMB D8000/E0000          -> SRAM 192K..256K (free when fill start >= 256K)
Outputs: /CE (SRAM chip enable), /BUFOE (74HCT245 /OE, only during
/MEMR or /MEMW), SA16..SA18 (SRAM A16..A18), /LED (activity LED, sink).
"""
open(sys.argv[1], "w").write(pld)
