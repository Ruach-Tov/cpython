import sys,csv,statistics as st,random,collections
rng=random.Random(417)
def ci(a):
    samples=sorted(st.median(rng.choices(a,k=len(a))) for i in range(5000))
    return '%.1f [%.1f, %.1f]'%(st.median(a),samples[125],samples[4874])
def report(key,rows):
    print(key,*[round(st.median(r[m] for r in rows),1) for m in ('stock','cdecimal','emptyfast')],
          *[ci([100*(r[n]/r[d]-1) for r in rows]) for n,d in
            [('cdecimal','stock'),('emptyfast','stock'),('emptyfast','cdecimal')]])
o=collections.defaultdict(dict)
for r in csv.DictReader(open(sys.argv[2])):
    o[r['block']][r['encoder']]=st.median(float(r[f'v{i}']) for i in range(1,6))
report('official',list(o.values()))
groups=collections.defaultdict(list)
for r in csv.DictReader(open(sys.argv[1])):
    groups[r['case']].append({k:float(r[k]) for k in ['stock','cdecimal','emptyfast']})
for k,v in groups.items():report(k,v)
