"""Median of process medians and paired within-round comparisons."""
from collections import defaultdict
import csv,sys
from statistics import median
data=defaultdict(dict)
hashes=defaultdict(set)
for f in sys.argv[1:]:
    with open(f) as fp:
        for r in csv.DictReader(fp):
            name,mode=r['route'],r['mode']
            hashes[name,mode].add(r['sha256'])
            data[name,mode,f][r['round']]=[int(r[k+'_ns']) for k in ('play','checkpoint','diagnostic')]
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['route','mode','play_ms','min','max','checkpoint_ms','session_ms','vs_cached_time','low','high'])
for name,mode in sorted(hashes):
    assert len(hashes[name,mode])==1
    play=[]; checkpoint=[]; session=[]; ratio=[]
    for f in sys.argv[1:]:
        group=data[name,mode,f]
        assert len(group)==9
        play.append(median(t[0] for t in group.values())/1e6)
        checkpoint.append(median(t[1] for t in group.values())/1e6)
        session.append(median(sum(t) for t in group.values())/1e6)
        ratio.append(median(v[0]/data[name,'cached',f][i][0] for i,v in group.items()))
    out.writerow([name,mode,*(round(x,4) for x in [median(play),min(play),max(play),median(checkpoint),
                   median(session),median(ratio),min(ratio),max(ratio)])])
