# 8-bit ISA RAM expansion – version 2.0 (GAL)

Version 2.0 of the [8-bit ISA RAM expansion by Adrian Black](https://github.com/misterblack1/isa-ram-expansion). The v1.1 board in the repository root stays unchanged; this folder is a separate design.

**Status: design only. Not built, not tested.** Gerbers are generated and DRC-clean, but nobody has ordered or run this board yet.

![PCB front](production/isa-ram-expansion-v2-pcb-front.png)

## What changes compared with v1.1

| | v1.1 | v2.0 |
|---|---|---|
| Address logic | 74LS151 + 74LS02 + 74LS00 | one ATF22V10C GAL ([`gal/RAMEXP2.pld`](gal/RAMEXP2.pld)) |
| Usable RAM | 4 × 128 KB banks, every bank appears twice (lower/upper), one copy usable | all 512 KB usable at the same time, no mirror |
| UMB | 128 KB banks (or 64 KB with JP2) | 32 KB blocks C800, D000, D800, E000, each on its own switch |
| Data buffer | 74LS245, enabled by the address decode only | 74LS245, enabled only during /MEMR or /MEMW |
| Jumpers | JP1 enable, JP2 64K/128K, JP3 bypass | none – SW1 is the enable switch |
| Switch logic | ON = bank **off** | ON = **on** (see [issue #7 upstream](https://github.com/misterblack1/isa-ram-expansion/issues/7)) |
| Breakout header J2, spare gate | yes | removed, board is 74 → 51 mm high |
| Slot bracket | none | 3D-printable bracket, 2 × M3 holes on the board ([`bracket/`](bracket)) |
| Parts | 100 nF on 2.5 mm pitch, 0204 resistors | 100 nF on 5 mm pitch, 0207 resistor on 10.16 mm, values printed on the silkscreen |
| LED resistor | 460 Ω (no standard value) | 470 Ω |

Logic ICs: four in v1.1, two in v2.0 (GAL + 245). The 245 cannot go into the GAL: eight bidirectional data lines need 16 pins plus the decoder, the ATF22V10C has 22 signal pins. A CPLD (ATF1504AS) could hold everything but needs a JTAG programmer, and leaving out the buffer would let the SRAM (about 2 mA output current) drive the ISA bus directly.

## DIP switch settings

ON = active. SW1 must be ON, otherwise the card is off. The function of each switch (EN, F2, F1, F0, C8, D0, D8, E0) is printed below it.

| Switch | Function |
|---|---|
| SW1 | card enable |
| SW2 SW3 SW4 | conventional memory: fill from … up to 640 KB (binary, SW2 = MSB) |
| SW5 | UMB C8000–CFFFF |
| SW6 | UMB D0000–D7FFF |
| SW7 | UMB D8000–DFFFF |
| SW8 | UMB E0000–E7FFF |

| SW2 SW3 SW4 | fill | RAM used | UMB blocks the GAL allows |
|---|---|---|---|
| off off off | – (no conventional RAM) | 0 | all four |
| off off ON | 64–576 KB (all 512 KB) | 512 KB | none |
| off ON off | 128–640 KB | 512 KB | none |
| off ON ON | 192–640 KB | 448 KB | C800, D000 |
| ON off off | 256–640 KB | 384 KB | all four |
| ON off ON | 384–640 KB | 256 KB | all four |
| ON ON off | 512–640 KB | 128 KB | all four |
| ON ON ON | 576–640 KB | 64 KB | all four |

Example IBM 5160 with 256 KB on the board, EGA/VGA card: SW1 ON, SW2 ON, SW3 off, SW4 off (fill 256–640 KB), SW5 off (C0000–C7FFF is the video BIOS, C8000 is often the XT-IDE BIOS), SW6–SW8 ON → 640 KB + 96 KB UMB.

The GAL ignores a UMB switch whose SRAM area is already used by the fill (see the table), so a wrong setting cannot make two address ranges share the same RAM. Not covered: 320 KB and 448 KB boards (3 switches, 8 steps); fill from 256 KB or 384 KB instead.

### SRAM mapping inside the GAL

- 0–512 KB of the bus → same address in the SRAM (A16–A18 passed through)
- 512–640 KB → SRAM 0–128 KB
- D0000 → SRAM 128 KB, C8000 → 160 KB, E0000 → 192 KB, D8000 → 224 KB

## GAL

- Source: [`gal/RAMEXP2.pld`](gal/RAMEXP2.pld) (GALasm syntax), fuse map: [`gal/RAMEXP2.jed`](gal/RAMEXP2.jed)
- Chip: ATF22V10C (5 V, DIP-24). Programmed with an XGecu T48/TL866 (device ATF22V10C).
- The equations are written by hand (commented in the .pld). The conventional decode sits on pin 18 (internal node CONV, not connected on the board) because it does not fit into one output together with the UMB terms; /CE, /LED and /BUFOE follow via feedback (three GAL levels, 45 ns with a -15 part, uncritical on the XT bus).
- The .jed is assembled with [`gal/galv10.py`](gal/galv10.py), a small GAL22V10 assembler that follows the GALasm 2.1 fuse map rules and reproduces the GALasm test cases for combinational 22V10 designs byte for byte. GALasm or galette can be used as a cross-check.
- [`gal/verify_jed.py`](gal/verify_jed.py) simulates the fuse map for all 32 768 input combinations, compares /CE, /LED, /BUFOE and the SRAM address with the memory map and checks that no SRAM block is used twice for any switch setting: 0 errors.

```
cd gal && python3 galv10.py RAMEXP2.pld && python3 verify_jed.py RAMEXP2.jed
```

### Own memory map: GAL generator

[`gal/ramexp2_gen.py`](gal/ramexp2_gen.py) builds the .pld and .jed from a small JSON file, so the switches can mean something else without touching the board (other fill steps, e.g. 320K/448K boards, other UMB addresses for a Tandy 1000 or an Amstrad, or other switch roles). All 8 DIP switches go straight to the GAL, so every switch can take any role:

```json
{"name": "UMB5",
 "switches": ["enable", "fill", "fill", "umb", "umb", "umb", "umb", "umb"],
 "fill_start": [256, 384, 512],
 "umb": ["C8000", "D0000", "D8000", "E0000", "E8000"]}
```

- `switches` (optional): role of SW1–SW8. `enable` = card on/off (at most one, none = always on), `fill` = one bit of the fill code (first fill switch = MSB), `umb` = one UMB block, `off` = unused. Default: `enable`, 3× `fill`, 4× `umb`.
- `fill_start`: start address in KB per fill code, multiple of 32; with n fill switches 2^n − 1 values (code 0 = off) or 2^n values (code 0 included). RAM is mapped up to 640 KB, at most 512 KB.
- `umb`: bus address of the 32K block for each `umb` switch in order (A0000–F8000, `null` = unused).
- Limits: the 22V10 has 8–16 product terms per output; the generator stops with a message if a map needs more (e.g. 4 fill switches with 15 irregular steps).
- The generator places every UMB block in a free SRAM block, locks it for the fill codes that already use that SRAM area, minimizes the equations (Quine-McCluskey), checks the product-term limits of the 22V10, assembles the .jed with `galv10.py` and simulates the fuse map for all switch settings (no double SRAM use).
- Programming under Linux with [minipro](https://gitlab.com/DavidGriffith/minipro) (XGecu TL866/T48):

```
python3 gal/ramexp2_gen.py gal/examples/tandy-example.json
minipro -p ATF22V10C -w gal/examples/TANDY.jed
```

Examples: [`gal/examples/`](gal/examples) (`ramexp2.json` = default map, `tandy-example.json`, `umb5-example.json`).

## Slot bracket

[`bracket/`](bracket): 3D-printable ISA bracket, based on `ISA_Bracket_Eth.scad` by Sergey Kiselev ([isa8_eth](https://github.com/skiselev/isa8_eth), CERN-OHL-S v2).

- Mounted with 2 × M3 screws and nuts through H1/H2 (Ø3.2, 5.0 mm from the bracket edge, 26 mm apart, lower hole = standard bracket hole 2).
- Two variants: [`ISA_Bracket_RAM_v2.stl`](bracket/ISA_Bracket_RAM_v2.stl) (plain) and [`ISA_Bracket_RAM_v2_LED.stl`](bracket/ISA_Bracket_RAM_v2_LED.stl) with a Ø3.3 hole for the LED. Optional: bend the leads of D1 by 90° so that the LED lies on the board and points through the bracket.
- Drawing: [`bracket-drawing.pdf`](bracket/bracket-drawing.pdf); rebuild with `sh bracket/build.sh` (OpenSCAD, xvfb-run, matplotlib).
- Not printed or test-fitted yet.

## Future idea: setup ROM instead of DIP switches (not planned)

Settings could be made in a boot menu instead of on the DIP switch. Best as an add-on module for the XT-IDE Universal BIOS (XUB), so the card does not need an own ROM and its own address selector.

What it would need:
- **Card side:** I/O decoder with selectable base port (74LS688 + small DIP/jumper), an 8-bit config latch (74LS273) and 2× 74LS157 as a multiplexer in front of the GAL: after RESET the DIP switch is active, after a write the latch. The GAL has no free input, so the select flip-flop is an extra part.
- **ROM side:** a setup module next to XUB in the 28C256 (2-4 KB assembler): menu (hotkey at boot), writes the latch, raises the BIOS memory size at 40:13, stores the settings in the EEPROM (like the XUB flash tool does).
- **Own ROM instead of XUB:** EEPROM socket plus ROM address selector (74LS688 + 3-4 jumpers for C8000/D0000/D8000/E0000), so 2 more ICs.
- **Fail safe:** DIP switch stays as default; a "setup off" switch or holding a key ignores the stored values.
- **UMBs** still need a DOS driver (e.g. USE!UMBS), the ROM cannot hand them to DOS.

Rough cost: +4-6 ICs, about +3-5 EUR parts, a larger board, firmware work in assembler.
At the moment this does not look economical: the DIP switch plus the GAL generator already covers every useful memory map.

## Resistor values (check of v1.1)

| Part (v1.1 PCB) | Value | Check |
|---|---|---|
| RN1 | not given | Pull-ups for the switches. 74LS151 inputs draw max. 20 µA high, so 4.7 kΩ or 10 kΩ both work. v2.0: 10 kΩ (GAL inputs ±10 µA). |
| R2 | 10 kΩ | Pull-up on /E of the 74LS151, JP1 pulls it low. 10 kΩ is fine; the silkscreen hint "use 4.7k for R2 with 74LS" is not needed (a pull-up only has to supply 20 µA) but does no harm. |
| R1 | 460 Ω | LED resistor. 460 Ω is not a standard value, use 470 Ω. Current about (5 V − 2 V − 0.4 V) / 470 Ω ≈ 5.5 mA, within the 8 mA of the 74LS00. |

Differences between the v1.1 schematic and the v1.1 PCB:

- The reference designators differ: in the schematic R1 is the 10 kΩ pull-up and R3 the LED resistor, on the PCB R2 is the pull-up and R1 the LED resistor.
- The schematic shows a 10 kΩ series resistor between U4B and U4C with JP2 to GND. With a 74LS02 this would not work: an LS input sources about 0.25 mA, which lifts the input to well above 0.8 V through 10 kΩ, so the 64 KB mode would block every access. The PCB uses a 3-pin jumper (1-2 GND = 128K, 2-3 = 64K) instead, which is correct.
- The 74LS245 is enabled by the address decode alone (OE = SRAM_CE, DIR = /MEMW). It also drives the data bus during cycles that are not memory cycles if the address matches, for example I/O reads (A16–A19 are 0 there) when bank L1 is enabled. Normally L1 is off because the board RAM sits there, so this is rarely seen. v2.0 enables the buffer only during /MEMR or /MEMW.

## Open points before ordering

- Slot bracket: designed ([`bracket/`](bracket)), not printed or test-fitted yet.
- Edge connector: order the board with ENIG (gold) and a bevelled edge – both are options at the PCB maker, not part of the files.
- DIP switch: the silkscreen marks ON towards the top edge; check against the switch before soldering.
- First board: test with only SW1 + one UMB block, then the fill settings.

## Files

- [`kicad/`](kicad) – KiCad 7 project (schematic, PCB, DRC report: 0 violations, 0 unconnected)
- [`production/`](production) – gerbers + drill (ZIP), schematic PDF, BOM (CSV), board pictures
- [`generator/`](generator) – schematic and PCB are generated: [`design.py`](generator/design.py) holds netlist, placement and outline; `sh generator/build.sh` builds and routes (KiCad 7, Freerouting 1.9), `sh generator/outputs.sh` writes the production files
- [`lib/`](lib) – ISA edge footprint taken from the v1.1 board, symbols from [isa8_multi_io](https://github.com/sfambach/isa8_multi_io)

## Bill of materials

| Qty | Ref | Part |
|---|---|---|
| 1 | U1 | AS6C4008-55PCN (or any 512K×8 SRAM in DIP-32, 70/100 ns are fine) |
| 1 | U2 | ATF22V10C, programmed with RAMEXP2.jed |
| 1 | U3 | 74LS245 (74ACT245 or 74F245 also work; 74HCT245 drives only about 6 mA, ISA expects 24 mA bus drivers) |
| 1 | SW1 | DIP switch 8-way |
| 1 | RN1 | 10 kΩ SIP-9 network, common pin 1 |
| 1 | R1 | 470 Ω |
| 1 | D1 | LED 3 mm |
| 3 | C1–C3 | 100 nF, 5 mm pitch |
| 1 | C4 | 47 µF electrolytic |
| – | – | sockets DIP-32 (600 mil), DIP-24 (300 mil), DIP-20 recommended |

## Authors

- **Adrian Black** (Adrian's Digital Basement) – original design v1.1 – https://github.com/misterblack1/isa-ram-expansion
- **Stefan Fambach** (SteFam) – idea and concept of the v2.0 build, review and testing – https://www.fambach.net
- **Claude** (Anthropic AI) – implementation of the v2.0 build, via Claude Code

## AI disclosure

This version is built with AI assistance. Stefan Fambach had the idea, wrote the concept and reviews and tests every change; the implementation (schematics, PCB and logic design files, firmware and documentation) is written largely by Claude (Anthropic) via Claude Code.
