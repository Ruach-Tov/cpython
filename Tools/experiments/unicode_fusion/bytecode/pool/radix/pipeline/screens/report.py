import sys
import csv
from collections import Counter
from statistics import median

def rows(path):
    with open(path) as stream:
        return list(csv.DictReader(stream))

root = sys.argv[1] if len(sys.argv)>1 else '.'
with open(root+'/summary.csv','w') as f:
    emit = csv.writer(f,lineterminator='\n').writerow
    emit(['case','stock_us','weave_us','median_speedup','low','high','stock_requests','weave_requests'])
    for name in ('schedule','chart','braille'):
        ratios, data = [], []
        for cpu in range(1,6):
            subset = [r for r in rows(f'{root}/cpu-{cpu}.csv') if r['case']==name]
            assert len(subset)==12
            ratios.append(median(float(r['stock_ns'])/float(r['weave_ns']) for r in subset))
            data.extend(subset)
        def middle(field):
            return median(float(r[field]) for r in data)
        emit([name, round(middle('stock_ns')/1000,2),round(middle('weave_ns')/1000,2),
              *[round(fn(ratios),4) for fn in (median,min,max)],
              middle('stock_requests'),middle('weave_requests')])

with open('samples.csv','w') as f:
    emit = csv.writer(f,lineterminator='\n').writerow
    emit(['case','function','stock_pct','weave_pct'])
    for name in ('schedule','chart','braille'):
        groups = []
        for build in ('stock','weave'):
            totals = Counter()
            for r in rows(build+'-lines.csv'):
                if r['case']==name:
                    totals[r['function']] += int(r['samples'])
            assert sum(totals.values())>=4000
            groups.append(totals)
        for fn,_ in (groups[0]+groups[1]).most_common():
            emit([name,fn,*[round(100*g[fn]/sum(g.values()),2) for g in groups]])
