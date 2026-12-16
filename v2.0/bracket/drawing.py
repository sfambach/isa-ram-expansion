# 2D dimension drawing (4 views) from OpenSCAD projections front.svg / side.svg / end.svg
import re, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle

src, img3d, out = sys.argv[1], sys.argv[2], sys.argv[3]

def contours(path, flip, mirror=False):
    d = re.search(r'd="([^"]*)"', open(path).read(), re.S).group(1)
    res = []
    for part in d.split("M")[1:]:
        pts = [tuple(map(float, p.split(","))) for p in re.findall(r"-?[\d.e]+,-?[\d.e]+", part)]
        res.append([(-x if mirror else x, -y if flip else y) for x, y in pts])
    return res

def area(c):
    return 0.5 * sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(c, c[1:] + c[:1]))

def draw(ax, cs):
    cs = sorted(cs, key=lambda c: -abs(area(c)))
    big = abs(area(cs[0]))
    for i, c in enumerate(cs):
        inner = i > 0 and abs(area(c)) < big * 0.5 and min(p[0] for p in cs[0]) <= min(p[0] for p in c) \
            and max(p[0] for p in c) <= max(p[0] for p in cs[0]) and area(c) * area(cs[0]) < 0
        ax.add_patch(Polygon(c, closed=True, fc="white" if inner else "#c9d6e8", ec="black", lw=0.8,
                             zorder=2 if inner else 1))

def fmt(v):
    return f"{v:.2f}"

def dim_h(ax, x1, x2, y, text, ext_from=None):
    ax.annotate("", (x1, y), (x2, y), arrowprops=dict(arrowstyle="<->", lw=0.6, shrinkA=0, shrinkB=0))
    ax.text((x1 + x2) / 2, y + 0.4, text, ha="center", va="bottom", fontsize=7)
    if ext_from is not None:
        for x in (x1, x2):
            ax.plot([x, x], [ext_from, y], lw=0.3, color="gray")

def dim_v(ax, x, y1, y2, text, ext_from=None, side="right"):
    ax.annotate("", (x, y1), (x, y2), arrowprops=dict(arrowstyle="<->", lw=0.6, shrinkA=0, shrinkB=0))
    ax.text(x + (0.6 if side == "right" else -0.6), (y1 + y2) / 2, text, ha="left" if side == "right" else "right",
            va="center", fontsize=7)
    if ext_from is not None:
        for y in (y1, y2):
            ax.plot([ext_from, x], [y, y], lw=0.3, color="gray")

DX, DZ, DD = 53.68, 2.6 + 1.6, 3.3
M1, M2, HY = 62.27, 88.27, 5.0

fig = plt.figure(figsize=(11.69, 8.27))
gs = fig.add_gridspec(3, 3, height_ratios=[1, 1, 1.15], width_ratios=[1, 1, 0.5])
a1 = fig.add_subplot(gs[0, :])
a2 = fig.add_subplot(gs[1, :])
a3 = fig.add_subplot(gs[2, 2])
a4 = fig.add_subplot(gs[2, 0:2])
fig.suptitle("ISA bracket, ISA RAM Expansion v2.0 (optional hole for LED D1) – dimensions in mm, thickness 1.2", fontsize=11)

# 1 Front view from outside (mirrored, screw tab right, PCB bottom)
draw(a1, contours(f"{src}/front.svg", flip=False, mirror=True))
a1.plot([-125, 3], [1.0, 1.0], ls="--", lw=0.5, color="green"); a1.plot([-125, 3], [2.6, 2.6], ls="--", lw=0.5, color="green")
a1.text(-125.5, 1.8, "PCB 1.6", fontsize=6, color="green", va="center", ha="right")
a1.plot([-DX, -DX], [-1, 19.5], lw=0.4, ls="-.", color="gray"); a1.plot([-DX - 8, -DX + 8], [DZ, DZ], lw=0.4, ls="-.", color="gray")
dim_h(a1, -120.02, 0, 23.5, "120.02", ext_from=18.4)
dim_h(a1, -DX, 0, -4, fmt(DX) + " centre LED D1", ext_from=0)
dim_v(a1, 6, 0, 18.4, "18.40", ext_from=0)
dim_v(a1, -DX + 12, 0, DZ, fmt(DZ), ext_from=-DX, side="right")
a1.text(-DX - 2.5, DZ + 2.5, "Ø" + fmt(DD) + " (optional)", fontsize=7, ha="right")
a1.set_title("1 Front view (outside, screw tab right, PCB at the bottom)", fontsize=9)

# 2 Top view onto component side
draw(a2, contours(f"{src}/side.svg", flip=True))
for hx in (M1, M2):
    a2.plot([hx, hx], [-16, -2], lw=0.4, color="gray", ls="-.")
a2.add_patch(Circle((DX, -4.4), 1.5, fc="none", ec="green", ls="--", lw=0.6))
a2.text(DX, -8.6, "D1 (bent)", fontsize=6, color="green", ha="center", va="center")
dim_h(a2, 0, M1, -16, fmt(M1), ext_from=None)
dim_h(a2, M1, M2, -16, "26.00 (PCB hole spacing)")
dim_v(a2, 96, -HY, 0, fmt(HY), ext_from=91.4)
dim_v(a2, -5, 1.2, 12.6, "11.40", ext_from=-1.2, side="left")
a2.text(M1 + 3.6, -7.5, "Ø3.2", ha="left", fontsize=6)
a2.text(M2 + 3.6, -7.5, "Ø3.2", ha="left", fontsize=6)
a2.set_title("2 Top view (onto the component side, card at the bottom)", fontsize=9)

# 3 End view from the tongue end
draw(a3, contours(f"{src}/end.svg", flip=True))
a3.add_patch(Polygon([(1, 0), (2.6, 0), (2.6, -12), (1, -12)], closed=True, fc="#b6e3b6", ec="green", lw=0.4, ls="--"))
dim_h(a3, 0, 18.4, 15, "18.40", ext_from=12.6)
dim_v(a3, 25, 0, 12.6, "12.60", ext_from=21.6)
dim_v(a3, -3, -8.9, 0, "8.90", ext_from=0, side="left")
a3.text(3.5, -10.5, "PCB", fontsize=6, color="green")
a3.set_title("3 End view (from below)", fontsize=9)

# 4 3D view
a4.imshow(plt.imread(img3d)[150:850, 250:1400]); a4.set_title("4 3D view (inside)", fontsize=9)

for a in (a1, a2, a3):
    a.set_aspect("equal"); a.autoscale_view()
for a in (a1, a2, a3, a4):
    a.axis("off")
a1.set_xlim(-140, 14); a1.set_ylim(-9, 27)
a2.set_xlim(-14, 132); a2.set_ylim(-19, 15)
a3.set_xlim(-12, 32); a3.set_ylim(-14, 19)
fig.text(0.01, 0.006,
         "Positions from kicad/isa-ram-expansion-v2.kicad_pcb: holes H1/H2 d3.2, 5.0 from the card edge, 39.005/13.005 above the finger edge (= skiselev, standard bracket hole 2 at 88.27); LED centre 47.595 above the finger edge.\n"
         "Assumption: 3 mm LED bent over, lying on the board (axis 1.6 above the component side). Based on ISA_Bracket_Eth.scad (skiselev, CERN-OHL-S v2).",
         fontsize=6)
plt.tight_layout(rect=(0, 0.03, 1, 0.95))
for ext in ("png", "pdf", "svg"):
    fig.savefig(f"{out}.{ext}", dpi=200)
