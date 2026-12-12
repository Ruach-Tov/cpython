import csv, random, sys
from statistics import median
from collections import defaultdict
rng = random.Random(875)
rows = defaultdict(list)
for path in sys.argv[1:]:
    with open(path) as f:
        for r in csv.DictReader(f):
            rows[r['case']].append(r)
w = csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','base','writer','speedup','lo','hi'])
for key,group in sorted(rows.items()):
    for a,b in [('direct','k64'),('direct','k256'),('direct','k1024'),('k64','k256')]:
        ratios = [float(r[a])/float(r[b]) for r in group]
        boot = sorted(median(rng.choices(ratios,k=len(group))) for _ in range(3000))
        w.writerow([key,a,b,*[round(x,3) for x in (median(ratios),boot[75],boot[2924])]])
