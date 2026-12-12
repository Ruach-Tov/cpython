import sys,statistics as st,json,csv
w=csv.writer(sys.stdout,lineterminator='\n')
for i,r in enumerate(map(json.loads,open(sys.argv[1]))):
 t={k:st.median(v) for k,v in r['ns'].items()}
 if not i:w.writerow(['case','n','chars',*[k+'_us' for k in t]])
 w.writerow([r['kind'],r['n'],r['chars'],*[round(v/1000,2) for v in t.values()]])
