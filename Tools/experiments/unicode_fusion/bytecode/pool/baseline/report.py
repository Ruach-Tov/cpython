"""Report medians of within-worker paired ratios, with ranges over CPUs."""
import csv
from pathlib import Path
from statistics import median, geometric_mean
import sys


def read(name):
    with Path(name).open() as f:
        return list(csv.DictReader(f))


raw = read('raw.csv')
stock, pooled = [{r['case']: r for r in read('sites-' + k + '.csv')}
                 for k in ('stock', 'pooled')]
mem, coverage = [{r['case']: r for r in raw if r['mode'] == mode}
                 for mode in ('memory', 'coverage')]
if len(raw) != 780 or len(stock) != 15 or not stock.keys() == pooled.keys() == mem.keys() == coverage.keys():
    raise ValueError('incomplete suite')
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow('case stock_ns pooled_ns speedup min max fields builds stock_calls pooled_calls stock_bytes pooled_bytes'.split())
results = {}
for name in stock:
    timings = [r for r in raw if r['case'] == name and r['mode'] == 'time']
    ratios = []
    for cpu in range(1, 6):
        subset = [r for r in timings if int(r['cpu']) == cpu]
        if [int(r['round']) for r in subset] != list(range(10)) or sum(int(r['first']) for r in subset) != 5:
            raise ValueError((name, cpu))
        ratios.append(median(float(r['stock']) / float(r['pooled']) for r in subset))
    results[name] = ratios
    m, c = mem[name], coverage[name]
    n = int(m['n'])
    for key, table in [('stock', stock), ('pooled', pooled)]:
        if (c[key], c[key + '_aux']) != (table[name]['BUILD_WEAVE'], table[name]['WEAVE_FIELD']):
            raise ValueError((name, key))
    writer.writerow([name, *[round(median(float(r[k]) for r in timings), 1)
                             for k in ('stock', 'pooled')],
                     *[round(fn(ratios), 4) for fn in (median, min, max)],
                     round(int(c['pooled_aux']) / n, 3), round(int(c['pooled']) / n, 3),
                     *[round(int(m[k])/n, 3) for k in ('stock', 'pooled', 'stock_aux', 'pooled_aux')]])
for label, keys in [('screens', list(results)[4:10]), ('apps', list(results)[2:10]),
                    ('validation', list(results)[10:]), ('all apps', list(results)[2:])]:
    per_cpu = [geometric_mean(results[k][i] for k in keys) for i in range(5)]
    print(label, *(round(f(per_cpu), 4) for f in (median, min, max)), file=sys.stderr)

if Path('recheck.csv').exists():
    extra = read('recheck.csv')
    if len(extra) != 250:
        raise ValueError('incomplete recheck')
    for name in dict.fromkeys(r['case'] for r in extra):
        ratios = []
        for cpu in range(1, 6):
            part = [r for r in extra if r['case'] == name and int(r['cpu']) == cpu]
            if len(part) != 10 or sum(int(r['first']) for r in part) != 5:
                raise ValueError(name)
            ratios.append(median(float(r['stock']) / float(r['pooled']) for r in part))
        print('recheck', name, *(round(f(ratios), 4) for f in (median, min, max)), file=sys.stderr)
