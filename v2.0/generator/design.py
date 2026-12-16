# Netlist and placement of the ISA RAM expansion v2.0 (one ATF22V10C instead of 74LS151, 74LS02, 74LS00).
# GAL pinout: ../gal/RAMEXP2.pld
NC = None
POWER = {'+5V', 'GND'}

ISA = {'B1': 'GND', 'B10': 'GND', 'B31': 'GND', 'B3': '+5V', 'B29': '+5V', 'B11': 'MEMW', 'B12': 'MEMR'}
for i in range(20):
    ISA['A%d' % (31 - i)] = 'A%d' % i          # A31 = SA0 ... A12 = SA19
for i in range(8):
    ISA['A%d' % (9 - i)] = 'D%d' % i           # A9 = SD0 ... A2 = SD7
ALL_ISA = ['A%d' % i for i in range(1, 32)] + ['B%d' % i for i in range(1, 32)]
ISA = {p: ISA.get(p) for p in ALL_ISA}

SRAM = {'32': '+5V', '16': 'GND', '22': 'CE', '24': 'MEMR', '29': 'MEMW', '2': 'SA16', '30': 'SA17', '1': 'SA18'}
for pin, a in {'12': 0, '11': 1, '10': 2, '9': 3, '8': 4, '7': 5, '6': 6, '5': 7, '27': 8, '26': 9, '23': 10, '25': 11,
               '4': 12, '28': 13, '3': 14, '31': 15}.items():
    SRAM[pin] = 'A%d' % a
for pin, d in {'13': 0, '14': 1, '15': 2, '17': 3, '18': 4, '19': 5, '20': 6, '21': 7}.items():
    SRAM[pin] = 'BD%d' % d

# 74LS245 (symbol isa8:74HCT245, same pinout): A side = SRAM, B side = ISA. DIR = /MEMW (high: A->B, read), /OE from the GAL (only during /MEMR or /MEMW).
BUF = {'1': 'MEMW', '19': 'BUFOE', '10': 'GND', '20': '+5V'}
for i in range(8):
    BUF[str(2 + i)] = 'BD%d' % i
    BUF[str(18 - i)] = 'D%d' % i

# DIP switch: ON connects the GAL input to GND (ON = active). Order SW1..SW8.
SWITCH = ['SW_EN', 'SW_F2', 'SW_F1', 'SW_F0', 'SW_C8', 'SW_D0', 'SW_D8', 'SW_E0']
SW = {}
RN = {'1': '+5V'}
for i, n in enumerate(SWITCH):
    SW[str(i + 1)] = n
    SW[str(16 - i)] = 'GND'
    RN[str(i + 2)] = n

GAL = {'1': 'A15', '2': 'A16', '3': 'A17', '4': 'A18', '5': 'A19', '6': 'MEMR', '7': 'MEMW', '8': 'SW_EN', '9': 'SW_C8',
       '10': 'SW_D0', '11': 'SW_D8', '12': 'GND', '13': 'SW_E0', '14': 'SW_F0', '15': 'SW_F1', '16': 'SW_F2', '17': 'LED_K',
       '18': NC, '19': 'CE', '20': 'BUFOE', '21': 'SA18', '22': 'SA17', '23': 'SA16', '24': '+5V'}

C100N = 'Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm'
PARTS = {
    'J1': ('isa8:ISA_8bit', 'ISA 8 bit', 'isa-ram-expansion:ISA8_Edge', (40, 100), ISA),
    'U1': ('Memory_RAM:AS6C4008-55PCN', 'AS6C4008-55PCN', 'Package_DIP:DIP-32_W15.24mm', (130, 70), SRAM),
    'U2': ('isa8:GAL22V10', 'ATF22V10C', 'Package_DIP:DIP-24_W7.62mm', (130, 150), GAL),
    'U3': ('isa8:74HCT245', '74LS245', 'Package_DIP:DIP-20_W7.62mm', (210, 70), BUF),
    'SW1': ('Switch:SW_DIP_x08', 'DIP 8', 'Button_Switch_THT:SW_DIP_SPSTx08_Slide_9.78x22.5mm_W7.62mm_P2.54mm', (210, 150), SW),
    'RN1': ('Device:R_Network08', '10k', 'Resistor_THT:R_Array_SIP9', (250, 150), RN),
    'R1': ('Device:R', '470', 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', (180, 120), {'1': '+5V', '2': 'LED_A'}),
    'D1': ('Device:LED', 'LED', 'LED_THT:LED_D3.0mm', (180, 135), {'1': 'LED_K', '2': 'LED_A'}),
    'C1': ('Device:C', '100n', C100N, (250, 60), {'1': '+5V', '2': 'GND'}),
    'C2': ('Device:C', '100n', C100N, (262, 60), {'1': '+5V', '2': 'GND'}),
    'C3': ('Device:C', '100n', C100N, (274, 60), {'1': '+5V', '2': 'GND'}),
    'C4': ('Device:C_Polarized', '47u', 'Capacitor_THT:CP_Radial_D5.0mm_P2.50mm', (286, 60), {'1': '+5V', '2': 'GND'}),
}

TOP = 88.0  # board top edge; the edge connector and the lower outline are taken over from v1.1
B = dict(
    name='isa-ram-expansion-v2',
    title='8-bit ISA RAM Expansion v2.0 (GAL)',
    note='v2.0: ATF22V10C (RAMEXP2.jed) replaces 74LS151/74LS02/74LS00 of v1.1. All 512 KB usable, no mirror.\n'
         'SW1 enable, SW2-SW4 conventional fill start (binary), SW5-SW8 UMB 32K blocks C800/D000/D800/E000. ON = active.\n'
         'Based on the 8-bit ISA RAM expansion by Adrian Black (github.com/misterblack1/isa-ram-expansion).',
    parts=PARTS,
    place={},
    texts=[],
    btexts=[],
)

B['place'] = {
    'J1': ('pos', (114.935, 135.255), 0),
    'U1': ('at', (62.0, 127.5), 90),
    'U3': ('at', (121.0, 127.5), 90),
    'U2': ('at', (106.5, 104.0), 90),
    'SW1': ('at', (65.0, 106.0), 90),
    'RN1': ('at', (62.0, 91.5), 0),
    'R1': ('pads', (139.5, 91.5), (149.66, 91.5)),
    'D1': ('pads', (153.0, 90.2), (153.0, 92.74)),
    'C1': ('pads', (104.0, 114.0), (104.0, 119.0)),
    'C2': ('pads', (140.0, 98.0), (140.0, 103.0)),
    'C3': ('pads', (153.0, 105.5), (153.0, 110.5)),
    'C4': ('pads', (110.0, 124.5), (112.5, 124.5)),
}
X0, X1, Y1 = 57.15, 155.575, 139.065
R = 1.905
# outline: (kind, ...) lines and arcs (start, mid, end); lower part identical to v1.1
import math
def arc(cx, cy, r, a0, a1):
    p = lambda a: (cx + r * math.cos(math.radians(a)), cy - r * math.sin(math.radians(a)))
    return ('arc', p(a0), p((a0 + a1) / 2), p(a1))
B['outline'] = [
    ('line', (X0 + R, TOP), (X1 - R, TOP)),
    arc(X1 - R, TOP + R, R, 90, 0),
    ('line', (X1, TOP + R), (X1, 137.795)),
    arc(154.305, 137.795, 1.27, 0, -90),
    ('line', (154.305, Y1), (75.565, Y1)),
    arc(75.565, 137.795, 1.27, -90, -180),
    ('line', (74.295, 137.795), (74.295, 132.715)),
    arc(73.025, 132.715, 1.27, 0, 90),
    ('line', (73.025, 131.445), (59.055, 131.445)),
    arc(59.055, 129.54, 1.905, -90, -180),
    ('line', (X0, 129.54), (X0, TOP + R)),
    arc(X0 + R, TOP + R, R, 180, 90),
]
# bracket mounting holes (M3), 5.0 mm from the bracket edge, 13.005 and 39.005 mm above the finger edge
# (same positions as skiselev ISA_Bracket_Eth / standard bracket hole 2)
B['holes'] = [(X1 - 5.0, Y1 - 39.005), (X1 - 5.0, Y1 - 13.005)]
B['zone'] = [(X0 + 0.5, TOP + 0.5), (X1 - 0.5, TOP + 0.5), (X1 - 0.5, 130.4), (X0 + 0.5, 130.4)]
B['texts'] = [
    ('ISA RAM EXPANSION v2.0 (GAL)', 112.0, 89.9, 1.2),
    ('fambach.net - based on Adrian Black v1.1', 112.0, 92.0, 0.8),
    ('ON', 61.9, 96.6, 0.8),
] + [(str(i + 1), 65.0 + i * 2.54, 108.3, 0.8) for i in range(8)] \
  + [(t, 65.0 + i * 2.54, 109.9, 0.8) for i, t in enumerate(['EN', 'F2', 'F1', 'F0', 'C8', 'D0', 'D8', 'E0'])]
B['btexts'] = [
    ('SW ON = active. SW1 card enable', 128.0, 106.6, 0.8),
    ('SW2-4 fill from: 001 64K* 010 128K 011 192K', 128.0, 108.1, 0.8),
    ('100 256K 101 384K 110 512K 111 576K (to 640K, *576K)', 128.0, 109.6, 0.8),
    ('SW5-8 UMB C800 D000 (fill >= 192K)', 128.0, 111.1, 0.8),
    ('D800 E000 (fill >= 256K)  GAL: RAMEXP2.jed', 128.0, 112.6, 0.8),
]
