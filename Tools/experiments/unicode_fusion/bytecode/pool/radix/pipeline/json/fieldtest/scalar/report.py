from pathlib import Path
import csv, statistics as st, subprocess,sys
from collections import defaultdict
paths=['focus1.csv','focus2.csv','sealed1.csv','sealed2.csv']
checks={}
ratios=defaultdict(lambda:defaultdict(list))
with open('pairs.csv','w') as f:
    w=csv.writer(f,lineterminator='\n').writerow
    cols='group case cpu round loops stock woven previous auto'.split()
    w(['run',*cols])
    for p in paths:
        rows=list(csv.DictReader(open(p)))
        assert len(rows)==(720 if p.startswith('focus') else 288)
        for r in rows:
            name=r['case']
            assert checks.setdefault(name,r['hash'])==r['hash']
            ratios[name][int(r['cpu'])].append(float(r['previous'])/float(r['auto']))
            w([p,*[r[k] for k in cols]])
with open('increment.csv','w') as f:
    w=csv.writer(f,lineterminator='\n').writerow
    w(['case','median','min','max','sha256'])
    for name,cpus in ratios.items():
        medians=[st.median(x) for x in cpus.values()]
        w([name,*[round(fn(medians),4) for fn in (st.median,min,max)],checks[name]])
Path('results.csv').write_bytes(subprocess.check_output([sys.executable,'summary.py','pairs.csv']))
