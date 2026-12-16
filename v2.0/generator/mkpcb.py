import math, sys
import pcbnew
from design import B
import json, os
UUIDS = json.load(open('/tmp/uuids-ramexp2.json'))
LOCAL = os.path.dirname(os.path.abspath(__file__)) + '/../lib/'

FP = '/usr/share/kicad/footprints/'
MM = pcbnew.FromMM
OUT = sys.argv[1]

PLACE = B['place']
PARTS = B['parts']

b = pcbnew.BOARD()
b.SetCopperLayerCount(2)
ds = b.GetDesignSettings()
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetTrackWidth(MM(0.3))
nc.SetClearance(MM(0.2))
nc.SetViaDrill(MM(0.4))
nc.SetViaDiameter(MM(0.8))
ds.m_TrackMinWidth = MM(0.2)

nets = {}
def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(b, name if name in ('GND', '+5V') else '/' + name)
        b.Add(n)
        nets[name] = n
    return nets[name]

def pad(f, num):
    return [p for p in f.Pads() if p.GetNumber() == num][0]

def pos(p):
    v = p.GetPosition()
    return pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)

for ref, (lib_id, value, fpid, _, conn) in PARTS.items():
    lib, name = fpid.split(':')
    libdir = (LOCAL if lib == 'isa-ram-expansion' else FP) + lib + '.pretty'
    drop = B.get('drop', {})
    if ref in drop or ref + '_holes' in drop:
        # Variant without the ICSP header and selected mounting holes
        tmp = '/tmp/ramexp2-%s.pretty' % ref
        os.makedirs(tmp, exist_ok=True)
        keep = []
        for line in open('%s/%s.kicad_mod' % (libdir, name)):
            if any('(pad "%s" ' % n in line for n in drop.get(ref, [])):
                continue
            if '(pad "" np_thru_hole' in line and any('(at %g %g)' % h in line for h in drop.get(ref + '_holes', [])):
                continue
            keep.append(line)
        open('%s/%s.kicad_mod' % (tmp, name), 'w').write(''.join(keep))
        libdir = tmp
    f = pcbnew.FootprintLoad(libdir, name)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    f.SetReference(ref)
    f.SetPath(pcbnew.KIID_PATH('/' + UUIDS[ref]))
    f.SetValue(value)
    b.Add(f)
    kind = PLACE[ref]
    f.SetPosition(pcbnew.VECTOR2I(MM(100), MM(100)))
    if kind[0] == 'origin':
        f.SetOrientationDegrees(kind[2])
        p1 = (100, 100)
        tx, ty = kind[1]
    elif kind[0] == 'pos':
        f.SetOrientationDegrees(kind[2])
        p1 = (100, 100)
        tx, ty = kind[1]
    elif kind[0] == 'at':
        f.SetOrientationDegrees(kind[2])
        p1 = pos(pad(f, '1'))
        tx, ty = kind[1]
    else:
        (x1, y1), (x2, y2) = kind[1], kind[2]
        f.SetOrientationDegrees(0)
        a1, a2 = pos(pad(f, '1')), pos(pad(f, '2'))
        base = math.degrees(math.atan2(-(a2[1] - a1[1]), a2[0] - a1[0]))
        want = math.degrees(math.atan2(-(y2 - y1), x2 - x1))
        f.SetOrientationDegrees(round(want - base) % 360)
        p1 = pos(pad(f, '1'))
        tx, ty = x1, y1
    f.Move(pcbnew.VECTOR2I(MM(tx - p1[0]), MM(ty - p1[1])))
    for p in f.Pads():
        n = conn.get(p.GetNumber())
        if n:
            p.SetNet(net(n))
    if kind[0] == 'pads':
        got = pos(pad(f, '2'))
        assert abs(got[0] - kind[2][0]) < 0.05 and abs(got[1] - kind[2][1]) < 0.05, (ref, got, kind)

for item in B['outline']:
    sh = pcbnew.PCB_SHAPE(b)
    sh.SetLayer(pcbnew.Edge_Cuts)
    sh.SetWidth(MM(0.05))
    V = lambda p: pcbnew.VECTOR2I(MM(p[0]), MM(p[1]))
    if item[0] == 'line':
        sh.SetShape(pcbnew.SHAPE_T_SEGMENT)
        sh.SetStart(V(item[1])); sh.SetEnd(V(item[2]))
    else:
        sh.SetShape(pcbnew.SHAPE_T_ARC)
        sh.SetArcGeometry(V(item[1]), V(item[2]), V(item[3]))
    b.Add(sh)
for i, (hx, hy) in enumerate(B.get('holes', [])):
    h = pcbnew.FootprintLoad(FP + 'MountingHole.pretty', 'MountingHole_3.2mm_M3')
    h.SetFPID(pcbnew.LIB_ID('MountingHole', 'MountingHole_3.2mm_M3'))
    h.SetReference('H%d' % (i + 1))
    h.SetValue('M3 bracket')
    h.SetPosition(pcbnew.VECTOR2I(MM(hx), MM(hy)))
    h.Reference().SetVisible(False)
    h.Value().SetVisible(False)
    b.Add(h)
# keep tracks 0.5 mm away from the lower left edge next to the connector
ka = pcbnew.ZONE(b)
ka.SetIsRuleArea(True)
ka.SetDoNotAllowTracks(True)
ka.SetDoNotAllowVias(True)
ka.SetDoNotAllowCopperPour(False)
ka.SetDoNotAllowPads(False)
ka.SetDoNotAllowFootprints(False)
ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu)
ka.SetLayerSet(ls)
o = ka.Outline(); o.NewOutline()
for x, y in [(56.0, 130.4), (74.9, 130.4), (74.9, 140.0), (56.0, 140.0)]:
    o.Append(MM(x), MM(y))
b.Add(ka)
for f in b.GetFootprints():
    if f.GetReference() == 'SW1':
        f.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    # GND pins of the DIP ICs: solid connection, the router often leaves only one thermal spoke
    if f.GetReference() in ('U1', 'U2', 'U3'):
        for p in f.Pads():
            if p.GetNetname() == 'GND':
                p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
b.Save(OUT)
print('saved', OUT)
