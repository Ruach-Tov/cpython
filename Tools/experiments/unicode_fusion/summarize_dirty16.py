from collections import defaultdict
from statistics import median
import csv,sys

rows=defaultdict(lambda:defaultdict(dict))
out=csv.writer(sys.stdout,lineterminator='\n')
for file in sys.argv[1:]:
    with open(file) as f:
        reader=csv.DictReader(f)
        cols=reader.fieldnames[3:]
        for r in reader:
            rows[r['case'],r['method']][file][int(r['round'])]=[int(r[c]) for c in cols]
out.writerow(['case','method']+[c.replace('_ns','')+'_us' for c in cols]+['stage_over_method','min','max','assert_over_release','keep_over_single','low','high'])
for (case,k),data in sorted(rows.items()):
    res=[]; ratios=[]; release=[]; single=[]
    for file in sys.argv[1:]:
        d=data[file]
        assert len(d)==11
        res.append([median(v)/1000 for v in zip(*d.values())])
        prefix='release_' if k.startswith('release_') else ''
        def ratio(ref):
            return median(rows[case,ref][file][i][0]/v[0] for i,v in d.items())
        ratios.append(ratio(prefix+'stage'))
        if prefix:release.append(ratio(k[len(prefix):]))
        if k=='single':single.append(ratio('keep'))
    out.writerow([case,k]+[round(median(v),2) for v in zip(*res)]+
                 [round(v,3) for v in (median(ratios),min(ratios),max(ratios))]+
                 [round(median(release),3) if release else '']+([round(v,3) for v in (median(single),min(single),max(single))] if single else ['','','']))
