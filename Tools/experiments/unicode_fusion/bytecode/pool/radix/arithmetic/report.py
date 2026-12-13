import csv
import os
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parent
if os.environ.get("WEAVE_SIGNED"):
    root = root / "signed"
elif os.environ.get("WEAVE_REPEAT"):
    root = root / "repeat"
extra = os.environ.get('WEAVE_STRESS')
prefix = 'stress' if extra else 'cpu'
data = []
for cpu in range(1, 6):
    with (root / f'{prefix}-{cpu}.csv').open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == (27 if extra else 99) and all(int(r['cpu']) == cpu for r in rows)
    data.append(rows)
result = []
for name in dict.fromkeys(r['case'] for r in data[0]):
    groups = [[r for r in rows if r['case'] == name] for rows in data]
    assert len({(r['n'], r['sha256']) for g in groups for r in g}) == 1
    for g in groups:
        assert [int(r['round']) for r in g] == list(range(9))
        for i in range(3):
            assert sorted(r['order'][i] for r in g) == list('iiinnnsss')
    n = int(groups[0][0]['n'])
    row = dict(case=name, n=n)
    for base, build in [('stock', 'implicit'), ('stock', 'native'), ('implicit', 'native')]:
        ratios = [median(float(r[base+'_ns'])/float(r[build+'_ns']) for r in g) for g in groups]
        for stat in [median, min, max]:
            row[f'{build}_vs_{base}_{stat.__name__}'] = round(stat(ratios), 4)
    for label in ('stock', 'implicit', 'native'):
        row[label+'_ns'] = round(median(median(float(r[label+'_ns']) for r in g) for g in groups), 2)
        for metric in ('requests', 'bytes'):
            key = label + '_' + metric
            row[key] = median(int(g[0][key]) for g in groups)
    result.append(row)
with (root / ('stress.csv' if extra else 'summary.csv')).open('w') as f:
    out = csv.DictWriter(f, result[0], lineterminator='\n')
    out.writeheader()
    out.writerows(result)
