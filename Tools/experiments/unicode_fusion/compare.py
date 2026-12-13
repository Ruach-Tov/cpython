"""Report the median and range of per-process paired median speedups."""
from collections import defaultdict
from statistics import median
import csv, sys

groups = defaultdict(list)
for filename in sys.argv[1:]:
    rows = defaultdict(dict)
    for r in csv.DictReader(open(filename)):
        rows[r['case'],r['mode']][r['round']] = r
    for (case, mode), samples in rows.items():
        if mode == 'stock':
            continue
        ref = rows[case,'stock']
        assert samples.keys() == ref.keys() and len(samples) == 11
        ratios = [median(int(ref[k][timer])/int(samples[k][timer]) for k in samples)
                  for timer in ('ns','wall_ns')]
        groups[case,mode].append((*ratios,int(ref['0']['peak']),int(samples['0']['peak'])))
out = csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','mode','cpu','min_cpu','max_cpu','wall','stock_peak','peak'])
for case,mode in sorted(groups):
    cpu,wall,base,peak = zip(*groups[case,mode])
    out.writerow([case,mode,*(round(x,3) for x in
                 (median(cpu),min(cpu),max(cpu),median(wall))),median(base),median(peak)])
