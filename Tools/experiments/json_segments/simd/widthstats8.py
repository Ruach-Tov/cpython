import sys,csv,statistics as st,collections,random
rng=random.Random(812)
groups=collections.defaultdict(lambda:collections.defaultdict(dict))
peaks=collections.defaultdict(dict)
for file in sys.argv[1:]:
    for row in csv.DictReader(open(file)):
        key=row['group'],row['case'],int(row['n'])
        groups[key][file,row['block']][row['encoder']]=float(row['ns'])
        peaks[key][row['encoder']]=row['peak']
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['mode','case','n','stock_ns','scalar_ns','vector_ns','paired_speedup','low95','high95','stock_peak','scalar_peak','vector_peak'])
for key,rows in sorted(groups.items()):
    a=[d['scalar']/d['vector'] for d in rows.values()]
    b=sorted(st.median(rng.choices(a,k=len(a))) for i in range(4000))
    w.writerow([*key,*[round(st.median(d[m] for d in rows.values()),2) if m in peaks[key] else '' for m in ['stock','scalar','vector']],
        round(st.median(a),3),round(b[100],3),round(b[3899],3),
        *[peaks[key].get(m,'') for m in ['stock','scalar','vector']]])
