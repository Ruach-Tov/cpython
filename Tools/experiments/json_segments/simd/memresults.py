import json,statistics as st
for n in [128,4096,65536,1048576]:
 rr=[r for r in map(json.loads,open('memfinal.jsonl')) if r['n']==n]
 if not rr:continue
 ds=[{k:st.median(v) for k,v in r['ns'].items()} for r in rr]
 print(n,len(rr),*[round(st.geometric_mean(d[k]/d['memo'] for d in ds),3) for k in ('probe','hy2','stock')])
 for r,d in zip(rr,ds):
  if n>=65536 and r['ascii']:print(r['mode'],*[round(d[k]/1000,2) for k in ('stock','hy2','probe','memo')],round(d['stock']/d['memo'],2))
