import csv
from pathlib import Path
from statistics import median
import sys
from bench import cases

root = Path(sys.argv[1])
data = []
for cpu in range(1,6):
    with (root / f'cpu-{cpu}.csv').open() as f:
        data.extend(csv.DictReader(f))
with (root / 'summary.csv').open('w') as f:
    emit = csv.writer(f, lineterminator='\n').writerow
    emit('case,base_us,proof_us,ratio,low,high,base_calls,proof_calls,base_bytes,proof_bytes'.split(','))
    for case in cases:
        rows = [r for r in data if r['case']==case]
        assert len(set(r['sha256'] for r in rows))==1
        ratios = []
        for cpu in range(1,6):
            pairs = [float(r['base_ns'])/float(r['proof_ns']) for r in rows if int(r['cpu'])==cpu]
            assert len(pairs)==12
            ratios.append(median(pairs))
        def mid(k):
            return median(float(r[k]) for r in rows)
        emit([case, round(mid('base_ns')/1000,3), round(mid('proof_ns')/1000,3),
              *[round(fn(ratios),4) for fn in (median,min,max)],
              *[int(mid(k)) for k in ('base_calls','proof_calls','base_bytes','proof_bytes')]])
