from collections import defaultdict, Counter
from statistics import median
import csv,sys

groups = defaultdict(list)
for filename in sys.argv[1:]:
    rows = defaultdict(dict)
    for r in csv.DictReader(open(filename)):
        rows[r['case'],r['output'],r['method']][r['round']] = r
    for (case,output,method),samples in rows.items():
        assert len(samples)==11
        def ratio(base):
            return median(int(rows[case,output,base][i]['ns'])/int(s['ns']) for i,s in samples.items())
        times = [median(int(s[k] or 0) for s in samples.values())/1000
                 for k in ['ns','sizing','allocation','emission']]
        groups[case,output,method].append((*times,ratio('v5'),ratio('fused')))
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','output','method','us','size_us','alloc_us','emit_us','vs_v5','min','max','vs_fused'])
for key,values in groups.items():
    total,size,alloc,emit,v5,fused = zip(*values)
    cols = [round(median(x),3) for x in (total,size,alloc,emit)]
    if key[-1] in ('fused','v5'):
        cols[1:]=['']*3
    w.writerow([*key,*cols,*[round(x,3) for x in (median(v5),min(v5),max(v5),median(fused))]])
