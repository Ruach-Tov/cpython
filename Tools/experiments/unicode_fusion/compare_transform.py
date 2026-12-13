"""Summarize paired times against both staged implementations."""
import csv
from collections import defaultdict
from statistics import median
import sys

results = defaultdict(list)
for path in sys.argv[1:]:
    table = defaultdict(dict)
    for row in csv.DictReader(open(path)):
        table[row['case'],row['mode']][int(row['round'])] = row
    for (case,mode),ref in table.items():
        if mode == 'fused':
            continue
        fused = table[case,'fused']
        assert len(ref) == 11 and ref.keys() == fused.keys()
        metrics = [median(int(ref[i][k])/int(fused[i][k]) for i in ref)
                   for k in ('ns','wall_ns')]
        results[case,mode].append((*metrics,int(ref[0]['peak']),int(fused[0]['peak'])))

w = csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','baseline','cpu_ratio','min','max','wall_ratio','staged_peak',
            'fused_peak','peak_reduction_percent'])
for (case,mode), observations in sorted(results.items()):
    cpu, wall, staged, fused = zip(*observations)
    before, after = median(staged), median(fused)
    w.writerow([case,mode,*(round(v,3) for v in (median(cpu),min(cpu),max(cpu),median(wall))),
                before, after, round(100*(1-after/before),2)])
