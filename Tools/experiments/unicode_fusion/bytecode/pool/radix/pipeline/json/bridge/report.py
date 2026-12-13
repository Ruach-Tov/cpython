import csv
from pathlib import Path
from statistics import median
import sys

root = Path(sys.argv[1])
runs = []
for cpu in range(1, 6):
    with (root/f'cpu-{cpu}.csv').open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == (180 if root.name in ("final", "rerun") else 168 if root.name in ("recover", "repeat") else 156) and all(int(r['cpu']) == cpu for r in rows)
    runs.append(rows)
results = []
for name in dict.fromkeys(r['case'] for r in runs[0]):
    blocks = [[r for r in rows if r['case'] == name] for rows in runs]
    assert len({(r['sha256'],r['n']) for b in blocks for r in b}) == 1
    for b in blocks:
        assert [int(r['round']) for r in b] == list(range(12))
        for i in range(4):
            assert sorted(r['order'][i] for r in b) == list('bbbpppsssvvv')
    row = {'case':name, 'n':blocks[0][0]['n']}
    for base in ('stock','pipeline','v5'):
        x = [median(float(r[base+'_ns'])/float(r['bridge_ns']) for r in b) for b in blocks]
        for label, func in [('vs',median),('min',min),('max',max)]:
            row[label+'_'+base] = round(func(x),4)
    for label in ('stock','pipeline','v5','bridge'):
        row[label+'_ns'] = round(median(median(float(r[label+'_ns']) for r in b)
                                       for b in blocks),2)
        for metric in ('calls','bytes'):
            key = label+'_'+metric
            row[key] = median(int(b[0][key]) for b in blocks)
    results.append(row)
with (root/'summary.csv').open('w') as f:
    out = csv.DictWriter(f, results[0],lineterminator='\n')
    out.writeheader()
    out.writerows(results)
