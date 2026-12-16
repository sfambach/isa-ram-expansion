#!/bin/sh
# Builds both STL variants, projections and the 2D drawing: sh bracket/build.sh
# Needs OpenSCAD, xvfb-run and Python with matplotlib.
set -e
cd "$(dirname "$0")"
openscad -D led_hole=false -o ISA_Bracket_RAM_v2.stl ISA_Bracket_RAM_v2.scad
openscad -D led_hole=true -o ISA_Bracket_RAM_v2_LED.stl ISA_Bracket_RAM_v2.scad
mkdir -p proj
echo "projection() rotate([90,0,0]) import(\"$PWD/ISA_Bracket_RAM_v2_LED.stl\");" > proj/front.scad
echo "projection() import(\"$PWD/ISA_Bracket_RAM_v2_LED.stl\");" > proj/side.scad
echo "projection() rotate([0,90,0]) import(\"$PWD/ISA_Bracket_RAM_v2_LED.stl\");" > proj/end.scad
for v in front side end; do openscad -o proj/$v.svg proj/$v.scad; done
xvfb-run -a openscad -D led_hole=true --render --imgsize=1600,1000 --camera=0,0,0,55,0,20,0 --viewall --autocenter --colorscheme=Tomorrow -o preview-3d.png ISA_Bracket_RAM_v2.scad
python3 drawing.py proj preview-3d.png bracket-drawing
rm -rf proj
