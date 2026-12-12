import json, statistics as st, sys
rows=list(map(json.loads,open(sys.argv[1])))
def summary(rr):
 def med(r,k):return st.median(r['ns'][k])
 return ' '.join('%.2f'%st.geometric_mean(med(r,k)/med(r,j) for r in rr) for k,j in [('memo','fusedarray'),('memo','checkedarray'),('stock','checkedarray')])
for shape,mode in sorted(set((r['kind'],r['mode']) for r in rows)):
 print(shape,mode)
 for n in sorted(set(r['n'] for r in rows)):
  rr=[r for r in rows if (r['kind'],r['mode'],r['n'])==(shape,mode,n)]
  if rr:print(n,summary(rr))
