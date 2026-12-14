from statistics import median as med
import csv,sys
rows=list(csv.DictReader(open(sys.argv[1])))
for c,s in dict.fromkeys((r['case'],r['stage']) for r in rows):
    z=[[r for r in rows if (r['case'],r['stage'],int(r['cpu']))==(c,s,i)] for i in range(1,9)]
    z=[a for a in z if a]
    def ratios(k,v):
        x=[med(float(r[k])/float(r[v]) for r in a) for a in z]
        return [round(f(x),3) for f in (med,min,max)]
    print(c,s,[round(med(med(float(r[k]) for r in a) for a in z)) for k in ('stock','v5','ctor')],ratios('stock','v5'),ratios('stock','ctor'),ratios('v5','ctor'))
