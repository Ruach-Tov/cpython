from statistics import median
from collections import defaultdict
import sys,csv
data=defaultdict(lambda:defaultdict(dict))
for file in sys.argv[1:]:
    for row in csv.DictReader(open(file)):
        data[row['case']][file,row['method']][int(row['round'])]=int(row['ns'])
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','method','us','base_over_method','min','max','stage_over_method','min','max'])
for case,series in data.items():
    for method in sorted({m for _,m in series}):
        times=[series[f,method] for f in sys.argv[1:]]
        rounds=len(times[0])
        assert rounds in (9,31) and all(len(t)==rounds for t in times)
        stats=[median(median(t.values()) for t in times)/1000]
        for ref in ('base','stage'):
            ratios=[median(series[f,ref][i]/t[i] for i in range(rounds))
                    for f,t in zip(sys.argv[1:],times)]
            stats.extend([median(ratios),min(ratios),max(ratios)])
        out.writerow([case,method,*(round(v,3) for v in stats)])
