import sys,json,statistics as st,csv
rows=list(map(json.loads,open(sys.argv[1])))
assert len(rows)==72
if '--csv' in sys.argv:
 w=csv.writer(sys.stdout,lineterminator='\n')
 w.writerow(['workload','count','ascii','loops','output_chars','stock_ns','scalar_ns','nested_ns'])
 for r in sorted(rows,key=lambda r:(r['kind'],r['n'],r['ascii'])):
  w.writerow([r['kind'],r['n'],int(r['ascii']),r['runs'],r['chars'],*[round(st.median(r['ns'][k]),1) for k in ('stock','scalar','nested')]])
else:
 for k in sorted(set(r['kind'] for r in rows)):
  print(k,end=' ')
  for n in sorted(set(r['n'] for r in rows if r['kind']==k)):
   rr=[r['ns'] for r in rows if r['kind']==k and r['n']==n]
   for c in ('scalar','stock'):
    print('%.2f'%st.geometric_mean(st.median(r[c])/st.median(r['nested']) for r in rr),end=' ')
  print()
