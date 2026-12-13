import csv
from statistics import geometric_mean,median
import sys
from pathlib import Path

folder=Path(sys.argv[1]) if len(sys.argv)>1 else Path('.')
blocks=[]
for cpu in range(1,6):
    with (folder/f'cpu-{cpu}.csv').open() as f:
        blocks.append(list(csv.DictReader(f)))
names=list(dict.fromkeys(r['case'] for r in blocks[0]))
screens='tqdm figlet chart braille fire matrix'.split()
holdouts='logging ipython jinja pygments rich'.split()
apps=['cave_long','cave_perfect']+screens+holdouts
fields='integer prompt strings one default float'.split()
json=[k for k in names if k.startswith('json_')]
groups={'apps':apps,'apps14':apps+['schedule'],'screens':screens,'holdouts':holdouts,
        'fields':fields,'json':json,'original26':apps+json+fields[:2],
        'original30':apps+json+fields,'all31':names,
        'other12':[k for k in apps if k!='braille']}
labels=list(blocks[0][0])[4:]
pairs=((0,1),(0,2),(1,2))
ratios={}
with (folder/'summary.csv').open('w') as f:
    out=csv.writer(f,lineterminator='\n').writerow
    out(['case','n',*[labels[b][:-3]+'_vs_'+labels[a][:-3]+s for a,b in pairs for s in ('','_low','_high')],*labels])
    def emit(name,n,values,times):
        out([name,n,*[round(fn(v),5) for v in values for fn in (median,min,max)],*times])
    for name in names:
        series=[[r for r in block if r['case']==name] for block in blocks]
        assert all(len(g)==6 and len(set(x['order'] for x in g))==6 for g in series)
        ratios[name]=[[median(float(r[labels[a]])/float(r[labels[b]]) for r in group)
                       for group in series] for a,b in pairs]
        emit(name,1,ratios[name],[round(median(float(r[k]) for g in series for r in g),2) for k in labels])
    if folder==Path('.'):
        assert len(names)==31 and len(json)==11
        for group,items in groups.items():
            emit(group,len(items),[[geometric_mean(ratios[name][p][i] for name in items)
                                   for i in range(5)] for p in range(3)],['']*3)
