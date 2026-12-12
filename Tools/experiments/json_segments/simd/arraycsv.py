import csv,json,statistics as st,sys
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['run','shape','pattern','length','ascii','loops','memo_ns','fused_ns','checked_ns','stock_ns'])
for path in sys.argv[1:]:
 rows=list(map(json.loads,open(path)))
 assert len(rows)==108
 for r in sorted(rows,key=lambda r:(r['kind'],r['mode'],r['n'],r['ascii'])):
  w.writerow([path,r['kind'],r['mode'],r['n'],int(r['ascii']),r['runs'],*[round(st.median(r['ns'][k]),1) for k in ('memo','fusedarray','checkedarray','stock')]])
