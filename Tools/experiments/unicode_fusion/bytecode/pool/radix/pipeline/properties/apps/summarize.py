import csv
from statistics import geometric_mean, median
from pathlib import Path

cpus = range(1, 6)
data = []
for cpu in cpus:
    with Path(f'cpu-{cpu}.csv').open() as f:
        data.append(list(csv.DictReader(f)))
screens = 'tqdm figlet chart braille fire matrix'.split()
holdouts = 'logging ipython jinja pygments rich'.split()
apps = ['cave_long','cave_perfect'] + screens + holdouts
fields = 'integer prompt strings one default float'.split()
ratios = {}
with open('summary.csv','w') as f:
    write = csv.writer(f,lineterminator='\n').writerow
    write(['case','median','low','high',*[f'cpu{cpu}' for cpu in cpus]])
    def emit(name, values):
        ratios[name] = values
        write([name,*[round(v,5) for v in [median(values),min(values),max(values),*values]]])
    def paired(name, case, base='stock', trial='pipeline'):
        values = []
        for cpu, block in zip(cpus,data):
            rows = [r for r in block if r['case']==case]
            assert [int(r['round']) for r in rows] == list(range(8))
            assert all(int(r['cpu'])==cpu for r in rows)
            values.append(median(float(r[base+'_ns'])/float(r[trial+'_ns']) for r in rows))
        emit(name, values)
    for name in apps + fields + ['schedule']:
        paired(name,name)
    paired('adapted','schedule',trial='adapter')
    paired('increment','schedule','pipeline','adapter')
    for label,names in [('apps',apps),('screens',screens),('holdouts',holdouts),
                        ('fields',fields),('apps_with_printer',apps+['schedule']),
                        ('apps_with_adapter',apps+['adapted'])]:
        emit(label,[geometric_mean(ratios[n][i] for n in names) for i in range(5)])
