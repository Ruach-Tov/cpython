import csv, sys, statistics as st, random
from collections import defaultdict
rng=random.Random(751)
rows=defaultdict(lambda:defaultdict(dict))
for file in sys.argv[1:]:
    for r in csv.DictReader(open(file)):
        for m in ('ns','cpu_ns'):
            rows[r['case'],m][file,r['block']][r['path']]=int(r[m])
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow('case metric base path base_ms path_ms speed lo hi'.split())
for (key,m),blocks in sorted(rows.items()):
    paths=list(next(iter(blocks.values())))
    extra=[('old1','first1'),('old4','first4'),('old1','first4')] if 'first1' in paths else [('old64','new64'),('old1','new1')]
    for a,b in [('direct',k) for k in sorted(paths) if k!='direct']+extra:
        v=[r[a]/r[b] for r in blocks.values()]
        boot=sorted(st.median(rng.choices(v,k=len(v))) for _ in range(3000))
        times=[st.median(r[k] for r in blocks.values())/1e6 for k in (a,b)]
        w.writerow([key,m,a,b,*[round(t,3) for t in (*times,st.median(v),boot[75],boot[2924])]])
