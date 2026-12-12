import random,csv,statistics as st,collections,sys
rng=random.Random(542)
groups=collections.defaultdict(list)
for path in sys.argv[1:]:
    with open(path) as f:
        for row in csv.DictReader(f):
            groups[row['mode'],int(row['n']),row['case']].append(row)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['mode','n','case','wire_bytes','blocks','stock_us','v3_us','direct_us','vs_v3','lo95','hi95','vs_stock','stock_lo','stock_hi','stock_peak','v3_peak','direct_peak'])
for key,rows in sorted(groups.items()):
    def med(k):return st.median(float(r[k]) for r in rows)
    def ratio(k):
        x=[float(r[k])/float(r['direct']) for r in rows]
        b=sorted(st.median(rng.choices(x,k=len(x))) for _ in range(3000))
        return [round(v,3) for v in (st.median(x),b[75],b[2924])]
    names=('stock','v3','direct')
    w.writerow([*key,rows[0]['bytes'],len(rows),*[round(med(k)/1000,2) for k in names],*ratio('v3'),*ratio('stock'),*[int(med(k+'_peak')) for k in names]])
