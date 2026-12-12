"""Speedups measured within each block, including direct stock comparisons."""
import sys,csv,statistics as st,collections,random
rng=random.Random(118)
groups=collections.defaultdict(lambda:collections.defaultdict(dict))
peaks=collections.defaultdict(dict)
for file in sys.argv[1:]:
    with open(file) as f:
        for row in csv.DictReader(f):
            key=row['group'],row['case'],int(row['n'])
            groups[key][file,row['block']][row['encoder']]=float(row['ns'])
            old=peaks[key].setdefault(row['encoder'],row['peak'])
            assert old==row['peak']
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['mode','case','n','blocks','vs_scalar','lo','hi','vs_stock','stock_lo','stock_hi','stock_peak','scalar_peak','vector_peak'])
for key,rows in sorted(groups.items()):
    def ratio(base):
        if base not in peaks[key]:return ['']*3
        x=[d[base]/d['vector'] for d in rows.values()]
        b=sorted(st.median(rng.choices(x,k=len(x))) for _ in range(4000))
        return [round(y,3) for y in (st.median(x),b[100],b[3899])]
    w.writerow([*key,len(rows),*ratio('scalar'),*ratio('stock'),*[peaks[key].get(m,'') for m in ('stock','scalar','vector')]])
