#!/bin/sh
# Generates schematic, PCB (Freerouting) and DRC report of the ISA RAM expansion v2.0: sh generator/build.sh
# Needs KiCad 7 (kicad-cli, pcbnew Python), Java + Freerouting 1.9 (FREEROUTING=/path/freerouting.jar) and xvfb-run.
set -e
export KICAD7_FOOTPRINT_DIR=${KICAD7_FOOTPRINT_DIR:-/usr/share/kicad/footprints}
export KICAD7_SYMBOL_DIR=${KICAD7_SYMBOL_DIR:-/usr/share/kicad/symbols}
cd "$(dirname "$0")"
K=$(cd ../kicad && pwd)
N=isa-ram-expansion-v2
T=${TMPDIR:-/tmp}/ramexp2
mkdir -p $T
python3 mksch.py $K/$N.kicad_sch
kicad-cli sch export netlist -o $T/net.net $K/$N.kicad_sch >/dev/null
python3 verify.py $T/net.net
rm -f $T/route.kicad_pro
python3 mkpcb.py $T/route.kicad_pcb
python3 -c "import pcbnew;b=pcbnew.LoadBoard('$T/route.kicad_pcb');pcbnew.ExportSpecctraDSN(b,'$T/route.dsn')"
rm -f $T/route.ses
(cd $T && timeout 1200 xvfb-run -a java -jar ${FREEROUTING:-/opt/tools/freerouting.jar} -de $T/route.dsn -do $T/route.ses -mp ${PASSES:-60} 2>&1 | grep -E "completed|unrouted|incomplete" | tail -3)
python3 finish.py $T/route.kicad_pcb $T/route.ses $K/$N.kicad_pcb
python3 labels.py $K/$N.kicad_pcb
python3 serial.py $K/$N.kicad_pcb  # JLC serial number (2D barcode&Number): solid 5x5 marker on the silkscreen, see serial.py
python3 -c "import pcbnew;b=pcbnew.LoadBoard('$K/$N.kicad_pcb');pcbnew.WriteDRCReport(b,'$K/drc-report.txt',pcbnew.EDA_UNITS_MILLIMETRES,True)"
grep -E "^\[" $K/drc-report.txt | sed 's/\]:.*/]/' | sort | uniq -c || true
grep -E "unconnected pads" $K/drc-report.txt
