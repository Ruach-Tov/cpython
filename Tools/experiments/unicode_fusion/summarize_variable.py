from collections import defaultdict
from statistics import median
import sys,csv
d=defaultdict(dict)
for f in sys.argv[1:]:
    with open(f) as fp:
        for r in csv.DictReader(fp):
            d[r['case'],f,r['method']][r['round']]=int(r['ns'])
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','method','us','v2_over_new','low','high','stage_over_new','low','high'])
for case in sorted({k[0] for k in d}):
    for method in sorted({k[2] for k in d}-{'v2','stage'}):
        ratios=[[],[]]; times=[]
        for f in sys.argv[1:]:
            t=d[case,f,method]
            assert len(t)==11
            times.append(median(t.values())/1000)
            for values,ref in zip(ratios,['v2','stage']):
                values.append(median(d[case,f,ref][i]/v for i,v in t.items()))
        out.writerow([case,method,round(median(times),2)]+[round(fn(a),3) for a in ratios for fn in (median,min,max)])
