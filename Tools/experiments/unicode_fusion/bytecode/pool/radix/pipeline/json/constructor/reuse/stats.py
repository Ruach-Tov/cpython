from statistics import median
import sys,csv
rows=list(csv.DictReader(open(sys.argv[1])))
for case in dict.fromkeys(r['case'] for r in rows):
    print(case,end=' ')
    for k in ['stock','ctor','direct']:
        a=[[float(r[k])/float(r['reuse']) for r in rows if r['cpu']==str(i) and r['case']==case] for i in range(1,9)]
        ratios=[median(x) for x in a if x]
        print(k,*(round(f(ratios),3) for f in (median,min,max)),end=' ')
    print()
