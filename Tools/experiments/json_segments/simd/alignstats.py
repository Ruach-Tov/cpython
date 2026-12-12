"""Bootstrap placement medians, keeping measurements on each CPU paired."""
from alignbuild import variants,offsets
import collections,csv,random,statistics as st,sys
data=collections.defaultdict(list)
cpus=[]
rng=random.Random(120)
for path in sys.argv[1:]:
    with open(path) as f:
        for row in csv.DictReader(f):
            cpu=row['cpu']
            if cpu not in cpus:cpus.append(cpu)
            for v in variants[1:]:
                data[row['case'],int(row['padding']),cpu,v].append(100*(float(row[v])/float(row['base'])-1))
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','variant','pct','low95','high95','min','max','wins',*cpus])
for k in ['records','filled','small','dicts','lists','mixed']:
    if 'confirm' in sys.argv[1] and k!='records':continue
    for v in variants[1:]:
        xs=[]
        for n in offsets:
            counts=[len(data[k,n,c,v]) for c in cpus]
            assert all(i==(61 if 'confirm' in sys.argv[1] else 21 if k=='records' else 7) for i in counts)
            xs.append([st.median(data[k,n,c,v]) for c in cpus])
        p=list(map(st.median,xs))
        b=sorted(st.median(rng.choices(p,k=len(p))) for _ in range(5000))
        w.writerow([k,v,*[round(x,2) for x in [st.median(p),b[125],b[4874],min(p),max(p)]],
                    sum(x<0 for x in p),*[round(st.median(col),2) for col in zip(*xs)]])
