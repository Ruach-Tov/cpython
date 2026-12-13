"""Report paired process medians. Negative savings never amortize."""
import csv
import sys
from statistics import median

runs = []
for path in sys.argv[1:]:
    with open(path) as f:
        times = {(int(r['round']), r['sink'], r['case']): float(r['ns'])
                 for r in csv.DictReader(f)}
        if len(times) != 195:
            raise ValueError(path)
        runs.append(times)

out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['sink', 'case', 'ns', 'ns_min', 'ns_max', 'vs_plan', 'ratio_min',
              'ratio_max', 'break_even', 'be_min', 'be_max'])
for sink, case in sorted({(s, c) for _, s, c in runs[0]}):
    ns, ratios, counts = [], [], []
    for run in runs:
        vals = [run[i, sink, case] for i in range(15)]
        ns.append(median(vals))
        if sink == 'build':
            continue
        plan = [run[i, sink, 'plan'] for i in range(15)]
        ratios.append(median(x/y for x, y in zip(vals, plan)))
        if case in ('format', 'fstring'):
            cost = median(run[i, 'build', 'mixed' if sink == 'mixed' else 'prompt']
                          for i in range(15))
            saved = median(x-y for x, y in zip(vals, plan))
            counts.append(cost / saved if saved > 0 else float('inf'))
    out.writerow([sink, case, *[round(fn(seq), 3) if seq else ''
                                for seq in (ns, ratios, counts) for fn in (median, min, max)]])
