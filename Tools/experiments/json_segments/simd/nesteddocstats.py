import csv,sys,json,statistics as st
rows=list(map(json.loads,open(sys.argv[1])))
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['package_file','sha256','bytes','ascii','loops','chars','stock_ns','scalar_ns','nested_ns'])
for r in rows:
 w.writerow([r['kind'],r['mode'],r['n'],int(r['ascii']),r['runs'],r['chars'],*[round(st.median(r['ns'][k]),1) for k in ('stock','scalar','nested')]])
for name in sorted(set(r['kind'] for r in rows)):
 rr=[r['ns'] for r in rows if r['kind']==name]
 print(name,*[round(st.geometric_mean(st.median(r[c])/st.median(r['nested']) for r in rr),2) for c in ('scalar','stock')],file=sys.stderr)
