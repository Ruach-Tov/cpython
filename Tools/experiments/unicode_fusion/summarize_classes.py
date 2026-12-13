import csv,sys
from statistics import median
from collections import defaultdict
groups=defaultdict(list)
for path in sys.argv[1:]:
    d=defaultdict(dict)
    for r in csv.DictReader(open(path)):
        d[r['case'],r['dest'],r['method']][int(r['round'])]=int(r['ns'])
    for (name,dest,method),times in d.items():
        if method!='c': continue
        assert len(times)==9
        for baseline in ('before','v5','ir'):
            ref=d.get((name,dest,baseline))
            if ref:
                groups[name,dest,baseline].append((median(times.values())/1000,
                    median(ref.values())/1000,median(ref[i]/v for i,v in times.items())))
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','dest','baseline','c_us','baseline_us','speedup','min','max'])
for key,vs in groups.items():
    times,ref,ratio=zip(*vs)
    out.writerow([*key,*(round(x,3) for x in (median(times),median(ref),median(ratio),min(ratio),max(ratio)))])
