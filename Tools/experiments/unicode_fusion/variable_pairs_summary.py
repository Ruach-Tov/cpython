import sys,csv
from collections import defaultdict
from statistics import median
d=defaultdict(list)
for path in sys.argv[1:]:
    with open(path) as fp:
        for r in csv.DictReader(fp):
            d[r['case'],r['reference'],path].append(int(r['reference_ns'])/int(r['candidate_ns']))
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','reference','median','min','max','process_ratios'])
for case,ref in sorted({(c,r) for c,r,p in d}):
    assert all(len(d[case,ref,p])==21 for p in sys.argv[1:])
    a=[median(d[case,ref,p]) for p in sys.argv[1:]]
    out.writerow([case,ref,round(median(a),4),round(min(a),4),round(max(a),4),' '.join(f'{v:.4f}' for v in a)])
