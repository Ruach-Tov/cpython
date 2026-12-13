import csv,sys
from collections import defaultdict
from statistics import median
data=defaultdict(dict)
for f in sys.argv[1:]:
    with open(f) as fp:
        rd=csv.DictReader(fp)
        for r in rd:data[r['case'],f,r['method']][r['round']]=r
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','format','phase','old_us','new_us','old_over_new','min','max','stage_over_new','stage_min','stage_max'])
for case in sorted({k[0] for k in data}):
    for name in ('keep','compact'):
        for phase in (['total_ns','size','emit'] if 'size' in rd.fieldnames else ['total_ns']):
            before=[];after=[];ratios=[];stage=[]
            for f in sys.argv[1:]:
                a,b,c=[data[case,f,key] for key in (name,'direct_'+name,'stage')]
                assert len(a)==len(b)==len(c)==11
                before.append(median(int(a[i][phase]) for i in a)/1000)
                after.append(median(int(b[i][phase]) for i in b)/1000)
                for arr,d in [(ratios,a),(stage,c)]:
                    arr.append(median(int(d[i][phase])/int(b[i][phase]) for i in b))
            out.writerow([case,name,phase]+[round(x,3) for x in (median(before),median(after),median(ratios),min(ratios),max(ratios),median(stage),min(stage),max(stage))])
