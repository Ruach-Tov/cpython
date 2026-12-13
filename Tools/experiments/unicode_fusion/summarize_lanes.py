"""Paired reference time / candidate time. Ranges are process extrema."""
import csv,sys
from collections import defaultdict
from statistics import median
d=defaultdict(dict)
for f in sys.argv[1:]:
    with open(f) as fp:
        rd=csv.DictReader(fp)
        for r in rd:d[r['case'],f,r['method']][r['round']]=r
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','phase','candidate','reference','candidate_us','reference_us','speedup','low','high'])
clock='size' in rd.fieldnames
pairs=[('split','direct'),('group','split'),('group','direct'),('group','stage')]
if not clock:pairs += [('compact','oldcompact'),('compact','group'),('compact','stage')]
if any(k[2]=='adaptive' for k in d):
    pairs=[('adaptive',k) for k in ('group','direct','stage')]
for case in sorted({k[0] for k in d}):
    for phase in (['size','emit','total_ns'] if clock else ['total_ns']):
        for new,old in pairs:
            ratios=[]; t=[]; ref=[]
            for f in sys.argv[1:]:
                a,b=d[case,f,new],d[case,f,old]
                assert len(a)==len(b)==11
                t.append(median(int(a[i][phase]) for i in a)/1000)
                ref.append(median(int(b[i][phase]) for i in b)/1000)
                ratios.append(median(int(b[i][phase])/int(a[i][phase]) for i in a))
            out.writerow([case,phase,new,old]+[round(v,3) for v in (median(t),median(ref),median(ratios),min(ratios),max(ratios))])
