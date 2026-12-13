import csv,sys
from statistics import median
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['mode','median','min','max','process_ratios'])
for mode in ('stage','direct','adaptive'):
    ratios=[]
    for path in sys.argv[1:]:
        with open(path) as f:
            values=[int(r['before_ns'])/int(r['after_ns']) for r in csv.DictReader(f) if r['mode']==mode]
        assert len(values)==31
        ratios.append(median(values))
    out.writerow([mode,round(median(ratios),4),round(min(ratios),4),round(max(ratios),4),
                  ' '.join(f'{x:.4f}' for x in ratios)])
