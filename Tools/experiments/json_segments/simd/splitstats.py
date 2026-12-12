import csv,random,statistics as st,sys
from collections import defaultdict
rng=random.Random(2347)
groups=defaultdict(lambda:defaultdict(dict))
for path in sys.argv[1:]:
    with open(path) as f:
        for row in csv.DictReader(f):
            key=(row['cpu'],row['block'])
            if 'loops' in row:
                groups['pyperf',row['case']][key][row['name']]=st.median(float(row['v'+str(i)]) for i in range(1,6))
            else:
                groups['paired',row['case']][key]={k:float(v) for k,v in row.items() if k not in ('cpu','block','case') and v}
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow('mode case blocks baseline variant base_ms variant_ms speedup lo hi'.split())
for (mode,case),rows in sorted(groups.items()):
    g=list(rows.values())
    for a,b in [('firstvec','split'),('realize','split'),('firstvec','realize'),
                ('firstvec','reverse'),('firstvec','budget'),('firstvec','forcewrite'),('reverse','split')]:
        if a not in g[0] or b not in g[0]: continue
        ratios=[r[a]/r[b] for r in g]
        boot=sorted(st.median(rng.choices(ratios,k=len(g))) for _ in range(5000))
        w.writerow([mode,case,len(g),a,b,*[round(st.median(r[k] for r in g),6) for k in (a,b)],
                    *[round(v,3) for v in (st.median(ratios),boot[125],boot[4874])]])
