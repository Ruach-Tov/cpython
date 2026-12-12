import csv,statistics as st,sys
rows=list(csv.DictReader(open(sys.argv[1])))
cases={}
for r in rows:
 k=r['group'],r['case'],int(r['n']),int(r['ascii'])
 cases.setdefault(k,{})[r['encoder']]=int(r['peak'])
def stats(label,keys,control):
 d=[cases[k] for k in keys]
 ratios=[r['v2']/r[control] for r in d]
 print(label,control,len(d),sum(x<1 for x in ratios),sum(x>1 for x in ratios),
       *[round(100*(x-1),1) for x in (st.geometric_mean(ratios),sum(r['v2'] for r in d)/sum(r[control] for r in d),min(ratios),max(ratios))])
for g in ('document','synthetic','extra'):
 keys=[k for k in cases if k[0]==g]
 if not keys:continue
 for c in ['stock','fork','lean','scalar']:stats(g,keys,c)
 for name in sorted(set(k[1] for k in keys)):
  stats(name,[k for k in keys if k[1]==name],'stock')
