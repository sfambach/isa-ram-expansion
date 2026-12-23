# Places the JLCPCB serial number marker (2D barcode&Number, Data Matrix 5x5 mm) on a finished layout.
# JLC "Specify Position" needs a solid silkscreen square of the code size; the number is printed below it.
# python3 serial.py <board.kicad_pcb> [--side B|F] [--at X,Y] [--size 5]
# Idempotent: an existing SERIAL footprint is replaced. Without --at the freest spot is searched.
import argparse, math, sys
import pcbnew

ap = argparse.ArgumentParser()
ap.add_argument('pcb')
ap.add_argument('--side', default='B', choices='BF')
ap.add_argument('--at', help='centre of the square, board mm (absolute KiCad coords)')
ap.add_argument('--size', type=float, default=5.0, choices=[5.0, 8.0, 10.0])
ap.add_argument('--barcode-only', action='store_true', help='JLC "2D barcode only": no number row below')
ap.add_argument('--number-only', action='store_true', help='JLC "Number only": solid 2x10 mm bar')
a = ap.parse_args()

MM, TO = pcbnew.FromMM, pcbnew.ToMM
S = a.size
NUM_H, GAP, EDGE = 2.5, 0.6, 1.0
b = pcbnew.LoadBoard(a.pcb)
for f in list(b.GetFootprints()):
    if f.GetReference() == 'SERIAL':
        b.Remove(f)

silk = pcbnew.B_SilkS if a.side == 'B' else pcbnew.F_SilkS
cu = pcbnew.B_Cu if a.side == 'B' else pcbnew.F_Cu
crt = pcbnew.B_CrtYd if a.side == 'B' else pcbnew.F_CrtYd
obst = []

def box(bb, m=0.0):
    obst.append((TO(bb.GetLeft()) - m, TO(bb.GetTop()) - m, TO(bb.GetRight()) + m, TO(bb.GetBottom()) + m))

for f in b.GetFootprints():
    for p in f.Pads():
        if p.IsOnLayer(cu) or p.GetDrillSize().x > 0:
            box(p.GetBoundingBox(), GAP)
    for g in f.GraphicalItems():
        if g.GetLayer() in (silk, crt):
            box(g.GetBoundingBox(), GAP)
    for t in (f.Reference(), f.Value()):
        if t.IsVisible() and t.GetLayer() == silk:
            box(t.GetBoundingBox(), GAP)
segs = []
for t in b.GetTracks():
    if t.GetClass() == 'PCB_VIA':
        box(t.GetBoundingBox(), GAP)
    elif t.GetLayer() == cu:
        s0, s1 = t.GetStart(), t.GetEnd()
        segs.append((TO(s0.x), TO(s0.y), TO(s1.x), TO(s1.y), TO(t.GetWidth()) / 2 + GAP))
for d in b.GetDrawings():
    if d.GetLayer() == silk:
        box(d.GetBoundingBox(), GAP)

edge = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = TO(edge.GetLeft()) + EDGE, TO(edge.GetTop()) + EDGE, TO(edge.GetRight()) - EDGE, TO(edge.GetBottom()) - EDGE
W, H = (10.0, 2.0) if a.number_only else (S, S + (0 if a.barcode_only else NUM_H))  # square plus the number row below
RH = 2.0 if a.number_only else S

def free(x, y):
    r = (x - W / 2, y - RH / 2, x + W / 2, y - RH / 2 + H)
    if r[0] < X0 or r[1] < Y0 or r[2] > X1 or r[3] > Y1:
        return -1
    d = 99.0
    for o in obst:
        dx = max(o[0] - r[2], r[0] - o[2], 0)
        dy = max(o[1] - r[3], r[1] - o[3], 0)
        if dx == 0 and dy == 0:
            return -1
        d = min(d, math.hypot(dx, dy))
    for sx, sy, ex, ey, hw in segs:
        dd = seg_rect(sx, sy, ex, ey, r) - hw
        if dd <= 0:
            return -1
        d = min(d, dd)
    return d

def seg_rect(sx, sy, ex, ey, r):
    # distance between segment and axis-aligned rectangle (0 if they touch)
    def inside(px, py):
        return r[0] <= px <= r[2] and r[1] <= py <= r[3]
    if inside(sx, sy) or inside(ex, ey):
        return 0.0
    def pt_seg(px, py, ax, ay, bx, by):
        vx, vy = bx - ax, by - ay
        L = vx * vx + vy * vy
        u = 0 if L == 0 else max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L))
        return math.hypot(ax + u * vx - px, ay + u * vy - py)
    def cross(ax, ay, bx, by, cx, cy, dx, dy):
        def o(px, py, qx, qy, rx, ry):
            return (qx - px) * (ry - py) - (qy - py) * (rx - px)
        return o(ax, ay, bx, by, cx, cy) * o(ax, ay, bx, by, dx, dy) < 0 and o(cx, cy, dx, dy, ax, ay) * o(cx, cy, dx, dy, bx, by) < 0
    c = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    edges = list(zip(c, c[1:] + c[:1]))
    if any(cross(sx, sy, ex, ey, *p, *q) for p, q in edges):
        return 0.0
    return min([pt_seg(px, py, sx, sy, ex, ey) for px, py in c] +
               [pt_seg(sx, sy, *p, *q) for p, q in edges] + [pt_seg(ex, ey, *p, *q) for p, q in edges])

if a.at:
    x, y = map(float, a.at.split(','))
    if free(x, y) < 0:
        print('WARN: position collides', file=sys.stderr)
else:
    best = None
    step = 0.5
    yy = Y0
    while yy <= Y1:
        xx = X0
        while xx <= X1:
            d = free(xx, yy)
            if d >= 0 and (best is None or d > best[0] + 1e-6):
                best = (d, xx, yy)
            xx += step
        yy += step
    if best is None:
        sys.exit('no free %gx%g mm area on %s side' % (W, H, a.side))
    _, x, y = best

fp = pcbnew.FOOTPRINT(b)
fp.SetReference('SERIAL'); fp.Reference().SetVisible(False)
fp.SetValue('JLC Number only 2x10' if a.number_only else 'JLC 2D barcode only %gx%g' % (S, S) if a.barcode_only else 'JLC 2D barcode&Number %gx%g' % (S, S)); fp.Value().SetVisible(False)
fp.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
r = pcbnew.FP_SHAPE(fp)
r.SetShape(pcbnew.SHAPE_T_RECT)
r.SetLayer(pcbnew.F_SilkS)
r.SetStart0(pcbnew.VECTOR2I(MM(-W / 2), MM(-RH / 2)))
r.SetEnd0(pcbnew.VECTOR2I(MM(W / 2), MM(RH / 2)))
r.SetWidth(0)
r.SetFilled(True)
fp.Add(r)
r.SetDrawCoord()
b.Add(fp)
if a.side == 'B':
    fp.Flip(fp.GetPosition(), False)
b.Save(a.pcb)
print('SERIAL %s %.1f,%.1f (board-relative %.1f,%.1f mm)' % (a.side, x, y, x - TO(edge.GetLeft()), y - TO(edge.GetTop())))
