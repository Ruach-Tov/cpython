import sys,csv,statistics as st
rows={}
for r in csv.DictReader(open(sys.argv[1])):
 rows.setdefault((r['case'],r['ascii']),{})[r['variant']]=r
def summary(label,group):
 def ratio(x,y,field):return st.geometric_mean(float(r[x][field])/float(r[y][field]) for r in group)
 print(label,*(round(ratio('v2',m,'ns'),2) for m in ['float','array','both']),round(ratio('stock','both','ns'),2),*(round(100*(ratio(m,'v2','peak')-1),1) for m in ['float','array','both']),round(100*(ratio('both','stock','peak')-1),1))
docs=[]
for k,r in rows.items():
 if (k[0],'1') in rows:docs.append(r)
 else:summary(k[0],[r])
if docs:summary('documents',docs)
