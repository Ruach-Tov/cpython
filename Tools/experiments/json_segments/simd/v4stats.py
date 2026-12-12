"""Paired medians and 95% block bootstrap intervals."""
import csv,sys,random,statistics as st
from collections import defaultdict
rng=random.Random(2026)
groups=defaultdict(lambda:defaultdict(dict))
for path in sys.argv[1:]:
    with open(path) as f:
        for row in csv.DictReader(f):
            key=(row['cpu'],row['block'])
            if 'loops' in row:
                groups['pyperf',row['case']][key][row['name']]=st.median(float(row['v'+str(i)]) for i in range(1,6))
            else:
                groups[row['timer'],row['case']][key]={n:float(row[n]) for n in ['stock','new312','realize','firstvec']}
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['timer','case','blocks','stock_ms','fork_ms','v3_ms','v4_ms',
           *[n+t for n in ('stock','fork','v3') for t in ('_over_v4','_lo','_hi')]])
for (timer,case),rows in sorted(groups.items()):
    g=list(rows.values())
    assert all(len(row)==4 for row in g)
    result=[timer,case,len(g)]
    for name in ('stock','new312','realize','firstvec'):
        result.append(round(st.median(row[name] for row in g),6))
    for name in ('stock','new312','realize'):
        ratios=[row[name]/row['firstvec'] for row in g]
        b=sorted(st.median(rng.choices(ratios,k=len(g))) for _ in range(5000))
        result.extend(round(n,3) for n in (st.median(ratios),b[125],b[4874]))
    w.writerow(result)
