import json,statistics as st,sys
rows=list(map(json.loads,open(sys.argv[1])))
for k in sorted({r['kind'] for r in rows}):
 print(k,end=' ')
 for n in (8,128,4096):
  rr=[r['ns'] for r in rows if r['kind']==k and r['n']==n]
  if not rr:continue
  for control in ('checked','stock'):
   print('%.2f'%st.geometric_mean(st.median(r[control])/st.median(r['scalar']) for r in rr),end=' ')
 print()
