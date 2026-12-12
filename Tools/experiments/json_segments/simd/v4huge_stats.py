"""Summarize the independent two-path replication."""
import csv, statistics as st,random,sys
from collections import defaultdict
rng=random.Random(457)
rows=defaultdict(dict)
for row in csv.DictReader(open(sys.argv[1])):
    rows[row['cpu'],row['block']][row['name']]=st.median(float(row['v'+str(i)]) for i in range(1,6))
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['cpu','blocks','v3_ms','v4_ms','v3_over_v4','lo','hi'])
for cpu in ('2','8','all'):
    g=[row for (pin,block),row in rows.items() if cpu in (pin,'all')]
    ratios=[r['realize']/r['firstvec'] for r in g]
    boot=sorted(st.median(rng.choices(ratios,k=len(g))) for _ in range(5000))
    w.writerow([cpu,len(g),*[round(st.median(r[k] for r in g),5) for k in ('realize','firstvec')],
                *[round(v,3) for v in (st.median(ratios),boot[125],boot[4874])]])
