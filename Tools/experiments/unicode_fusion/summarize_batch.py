"""Median paired CPU time ratios, including mask-specific controls."""
from statistics import median
from collections import defaultdict
import csv,sys
data=defaultdict(lambda:defaultdict(dict))
for f in sys.argv[1:]:
    for row in csv.DictReader(open(f)):
        data[row['case']][f,row['method']][int(row['round'])]=int(row['ns'])
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','method','keep_us','reference_us','reference_over_keep','min','max'])
for case,d in data.items():
    methods=['compact','stage'] if (sys.argv[1],'compact') in d else ['base','stage','rescan','remask','ir']
    for method in methods:
        times=[]; ref=[]; ratios=[]
        for f in sys.argv[1:]:
            k=d[f,'keep']
            r=d[f,method]
            assert len(k)==len(r)==9
            times.append(median(k.values())/1000)
            ref.append(median(r.values())/1000)
            ratios.append(median(r[i]/k[i] for i in k))
        out.writerow([case,method,*(round(x,3) for x in
            [median(times),median(ref),median(ratios),min(ratios),max(ratios)])])
