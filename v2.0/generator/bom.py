"""BOM grouped by value from the KiCad python-bom XML: python3 bom.py bom.xml out.csv"""
import csv, sys, xml.etree.ElementTree as ET
from collections import OrderedDict
groups = OrderedDict()
for c in ET.parse(sys.argv[1]).getroot().iter('comp'):
    key = (c.findtext('value'), c.findtext('footprint'))
    groups.setdefault(key, []).append(c.get('ref'))
with open(sys.argv[2], 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['Qty', 'References', 'Value', 'Footprint'])
    for (value, fp), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
        w.writerow([len(refs), ' '.join(sorted(refs)), value, fp])
