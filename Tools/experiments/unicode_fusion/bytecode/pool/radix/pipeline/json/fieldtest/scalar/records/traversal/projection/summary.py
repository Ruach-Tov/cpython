import csv,sys,statistics as s
from collections import defaultdict
D=defaultdict(lambda:defaultdict(list))
for f in sys.argv[1:]:
    for r in csv.DictReader(open(f)):
        D[r['group'],r['case']][int(r['cpu'])].append(r)
w=csv.writer(sys.stdout,lineterminator='\n').writerow
keys=['stock/woven','woven/previous','previous/auto','stock/auto']
w(['group','case','stock_us','auto_us',*keys,'low','high','wins'])
groups=defaultdict(list)
for (g,c),cpus in D.items():
    ratios=[[s.median(float(x[a])/float(x[b]) for x in rows) for a,b in [k.split('/') for k in keys]] for rows in cpus.values()]
    times=[s.median(s.median(float(x[k]) for x in rows) for rows in cpus.values())/1000 for k in ('stock','auto')]
    per=list(zip(*ratios))
    w([g,c,*[round(x,4) for x in [*times,*map(s.median,per),min(per[-1]),max(per[-1])]],sum(x>1 for x in per[-1])])
    groups[g].append(ratios)
for g,sets in groups.items():
    r=[[s.geometric_mean(values) for values in zip(*cpu)] for cpu in zip(*sets)]
    per=list(zip(*r))
    w([g,'geomean','','',*[round(x,4) for x in [*map(s.median,per),min(per[-1]),max(per[-1])]]])
