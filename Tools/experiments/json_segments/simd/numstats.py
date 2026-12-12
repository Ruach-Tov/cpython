import sys,csv,json,statistics as st
for r in map(json.loads,open(sys.argv[1])):
 d={k:st.median(v) for k,v in r['ns'].items()}
 print(r['kind'],round(d['v2']/1e3),*[round(d['v2']/d[c],2) for c in ['float','array','both']],round(d['stock']/d['both'],2))
