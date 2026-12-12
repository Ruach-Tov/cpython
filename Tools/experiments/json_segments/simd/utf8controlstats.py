import csv,random,statistics as st,sys,collections
rng=random.Random(562)
cases=collections.defaultdict(list)
for path in sys.argv[1:]:
    with open(path) as f:
        for row in csv.DictReader(f):
            cases[int(row['n']),row['case']].append(float(row['v3_ns'])/float(row['direct_ns']))
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['n','case','paired_speedup','low95','high95'])
for (n,k),a in sorted(cases.items()):
    b=sorted(st.median(rng.choices(a,k=len(a))) for _ in range(3000))
    w.writerow([n,k,*[round(x,3) for x in (st.median(a),b[75],b[2924])]])
