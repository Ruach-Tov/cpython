import json,statistics as st,sys,csv
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['run','shape','count','ensure_ascii','loops','stock_ns','checked_ns','scalar_ns'])
for name in sys.argv[1:]:
 rows=list(map(json.loads,open(name)))
 assert len(rows)==60
 for r in sorted(rows,key=lambda r:(r['kind'],r['n'],r['ascii'])):
  w.writerow([name,r['kind'],r['n'],int(r['ascii']),r['runs'],*[round(st.median(r['ns'][k]),1) for k in ('stock','checked','scalar')]])
