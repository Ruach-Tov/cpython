"""Keep per-CPU paired medians alongside the sweep summaries."""
import csv
from statistics import median
import sys

out = csv.writer(sys.stdout,lineterminator='\n').writerow
out(['sweep','case','mode','consumers','cpu','paired_ratio','base_ns','carry_ns'])
for sweep in ('first','repeat','previous','reverse'):
    groups = {}
    with open(sweep+'/timings.csv') as f:
        for r in csv.DictReader(f):
            k = r['case'],r['mode'],r['consumers'],r['cpu']
            a,b = float(r['base_ns']),float(r['carry_ns'])
            groups.setdefault(k,[]).append((a/b,a,b))
    for k,rows in groups.items():
        assert len(rows)==10
        out([sweep,*k,*[round(median(col),4) for col in zip(*rows)]])
