from collections import defaultdict
import csv, statistics, sys

for file in sys.argv[1:]:
    data = defaultdict(dict)
    for row in csv.DictReader(open(file)):
        data[row.get('case',file),row['mode']][int(row['round'])] = (int(row['ns']), int(row['peak'] or 0))
    for (case,mode),values in list(data.items()):
        if mode=='stock':
            continue
        ref=data[case,'stock']
        ratios=[ref[i][0]/values[i][0] for i in sorted(ref.keys() & values.keys())]
        if not ratios:
            continue
        times = [statistics.median(t for t,p in v.values())/1e6 for v in (ref,values)]
        print(case,mode,len(ratios),*(round(x,4) for x in times),
              *(round(x,3) for x in (statistics.median(ratios), min(ratios), max(ratios))),
              ref[0][1], values[0][1])
