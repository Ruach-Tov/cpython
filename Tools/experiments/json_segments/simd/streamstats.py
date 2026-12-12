import csv, random, sys
from statistics import median
from collections import defaultdict

rng = random.Random(756)
rows = defaultdict(list)
for path in sys.argv[1:]:
    with open(path) as f:
        for r in csv.DictReader(f):
            rows[int(r['n']),r['case']].append(r)
w = csv.writer(sys.stdout,lineterminator='\n')
meta = 'bytes direct_peak gather_peak k4_peak k64_peak'.split()
comparisons = [('direct','k64'),('gather','k64'),('direct','k4')]
w.writerow(['n','case',*meta,*[mode+'_'+a+'_over_'+b+t for mode in ('null','sock')
                               for a,b in comparisons for t in ('','_lo','_hi')]])
for key,group in sorted(rows.items()):
    row = [*key,*[int(median(int(r[k]) for r in group)) for k in meta]]
    for mode in ('null_','sock_'):
        for a,b in comparisons:
            ratios = [float(r[mode+a])/float(r[mode+b]) for r in group if r['block']!='-1']
            if not ratios:
                row.extend(['']*3)
                continue
            boot = sorted(median(rng.choices(ratios,k=len(group))) for _ in range(3000))
            row.extend(round(x,3) for x in (median(ratios),boot[75],boot[2924]))
    w.writerow(row)
