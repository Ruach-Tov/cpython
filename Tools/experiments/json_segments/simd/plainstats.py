import collections,csv,statistics as st,random,sys
rng=random.Random(512)
def report(name,rows):
    def ratio(key):
        ratios=[r[key]/r['bothfast'] for r in rows]
        b=sorted(st.median(rng.choices(ratios,k=len(rows))) for _ in range(5000))
        return '%.3f [%.3f,%.3f]'%(st.median(ratios),b[125],b[4874])
    print(name,len(rows),*[round(st.median(r[k] for r in rows),4) for k in ('stock','new312','bothfast')],ratio('stock'),ratio('new312'))
p=collections.defaultdict(dict)
t=collections.defaultdict(list)
for row in csv.DictReader(open('plainperf.csv')):
    a=[float(row[f'v{i}']) for i in range(1,6)]
    p[row['block']][row['name']]=st.median(a)
    t[row['name']].extend(a)
for k,a in t.items():print(k,'mean, sd (ms)',round(st.mean(a),3),round(st.stdev(a),3))
report('pyperf',list(p.values()))
for timer in ('wall','thread'):
    groups=collections.defaultdict(list)
    for path in sys.argv[1:]:
        for row in csv.DictReader(open(path)):
            if row['timer']==timer:
                groups[row['case']].append({k:float(row[k]) for k in ('stock','new312','bothfast')})
    for k in sorted(groups):report(timer+' '+k,groups[k])
