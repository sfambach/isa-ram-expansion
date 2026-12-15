#!/bin/sh
# Exports gerbers + drill (ZIP), schematic PDF, BOM and board pictures: sh generator/outputs.sh
set -e
cd "$(dirname "$0")"
K=$(cd ../kicad && pwd)
P=$(cd .. && pwd)/production
N=isa-ram-expansion-v2
T=${TMPDIR:-/tmp}/ramexp2-out
rm -rf "${T:?}" && mkdir -p $T/gerber $P
kicad-cli pcb export gerbers -o $T/gerber/ -l F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts $K/$N.kicad_pcb >/dev/null
kicad-cli pcb export drill -o $T/gerber/ $K/$N.kicad_pcb >/dev/null
rm -f $P/$N-gerber.zip
(cd $T/gerber && python3 -c "import zipfile,os,sys;z=zipfile.ZipFile(sys.argv[1],'w',zipfile.ZIP_DEFLATED);[z.write(f) for f in sorted(os.listdir('.'))]" $P/$N-gerber.zip)
kicad-cli sch export pdf -o $P/$N-schematic.pdf $K/$N.kicad_sch >/dev/null
kicad-cli sch export python-bom -o $T/bom.xml $K/$N.kicad_sch >/dev/null
python3 bom.py $T/bom.xml $P/$N-bom.csv
for side in F B; do
  M=""; [ $side = B ] && M="--mirror"
  kicad-cli pcb export svg -o $T/$side.svg -l $side.Cu,$side.Silkscreen,$side.Mask,Edge.Cuts $M --page-size-mode 2 --exclude-drawing-sheet $K/$N.kicad_pcb >/dev/null
  python3 -c "import cairosvg,sys;cairosvg.svg2png(url=sys.argv[1],write_to=sys.argv[2],output_width=1600,background_color='white')" $T/$side.svg $P/$N-pcb-$( [ $side = F ] && echo front || echo back ).png
done
ls -la $P
