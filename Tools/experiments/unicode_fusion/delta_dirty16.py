"""Paired extra thread CPU time relative to staged v5, by phase."""
from collections import defaultdict
from statistics import median
import sys,csv

out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','method','phase','median_us','min_us','max_us'])
data=defaultdict(dict)
for path in sys.argv[1:]:
    with open(path) as f:
        reader=csv.DictReader(f)
        phases=reader.fieldnames[4:]
        for r in reader:
            data[r['case'],path,r['round']][r['method']]=r
for case in sorted({key[0] for key in data}):
    for method in ('keep','compact'):
        for phase in phases:
            medians=[]
            for path in sys.argv[1:]:
                pairs=[v for (c,p,i),v in data.items() if c==case and p==path]
                assert len(pairs)==11
                medians.append(median(int(v[method][phase])-int(v['stage'][phase]) for v in pairs)/1000)
            out.writerow([case,method,phase,round(median(medians),2),min(medians),max(medians)])
