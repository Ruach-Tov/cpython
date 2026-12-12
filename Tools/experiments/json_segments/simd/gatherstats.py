import csv, random, sys
from statistics import median
from collections import defaultdict

rng=random.Random(217)
rows=defaultdict(list)
for path in sys.argv[1:]:
    with open(path) as f:
        for r in csv.DictReader(f):
            rows[int(r['n']),r['case']].append(r)
w=csv.writer(sys.stdout,lineterminator='\n')
metrics='direct gather sendall single vector'.split()
meta='borrowed count direct_peak gather_peak'.split()
w.writerow(['n','case',*meta,*[k+'_us' for k in metrics],
            *[k+t for k in ('prep','vs_sendall','vs_single') for t in ('','_lo','_hi')]])
for key,group in sorted(rows.items()):
    def values(k):
        return [float(r[k]) for r in group]
    row=[*key,*[int(median(values(k))) for k in meta],
         *[round(median(values(k))/1000,3) for k in metrics]]
    for a,b in [('direct','gather'),('sendall','vector'),('single','vector')]:
        ratios=[x/y for x,y in zip(values(a),values(b))]
        boot=sorted(median(rng.choices(ratios,k=len(group))) for _ in range(3000))
        row.extend(round(x,3) for x in (median(ratios),boot[75],boot[2924]))
    w.writerow(row)
