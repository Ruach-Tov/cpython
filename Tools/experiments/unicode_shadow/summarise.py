"""Summarize complete probe windows only. Sizes are Unicode payload bytes."""
from collections import Counter
import csv,sys
from pathlib import Path

producers='concat append join repeat slice writer json_internal'.split()
outcomes='unused composed accessed resized live'.split()
names='born requested lost links unresolved extended retained peak_pin'.split()
metrics=names+' tracked payload candidates composed general ge64 ge1024 unused accessed resized live'.split()
def read(p):
    rows=list(csv.reader(p.open()))
    assert rows[0][0]=='T'
    c=Counter(dict(zip(names,map(int,rows[0][1:]),strict=True)))
    assert c['lost']==0
    for row in rows[1:]:
        if row[0]=='P':
            _,i,j,k=row
            flows[producers[int(i)],producers[int(j)]]+=int(k)
            continue
        _,i,width,outcome,first,count,size,chars,ge64,ge1024=row
        producer=producers[int(i)]
        outcome=outcomes[int(outcome)]
        n,b=int(count),int(size)
        assert b==int(width)*int(chars)
        c['tracked']+=n
        c['payload']+=b
        c[outcome]+=b
        if outcome=='composed':
            c['candidates']+=n
            if producer!='json_internal': c['general']+=b
            c['ge64']+=int(ge64)
            c['ge1024']+=int(ge1024)
        detail[producer,width,outcome,first]+=b
    assert c['tracked']<=c['born'] and c['payload']==sum(c[k] for k in outcomes)
    return c
if __name__=='__main__':
    detail=Counter()
    flows=Counter()
    table={}
    for p in sorted(Path('runs').glob('*/*.trace')):
        if (p.parent/'complete').exists():
            table[p.parent.name,p.stem]=read(p)
    with open('workloads.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['entry','case',*metrics])
        for (entry,name),c in table.items():
            w.writerow([entry,name,*[c[k] for k in metrics]])
    for key,d,header in [('access',detail,'producer width outcome first_other bytes'),
                         ('flows',flows,'source destination occurrences')]:
        with open(key+'.csv','w') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(header.split())
            for k,v in d.most_common():w.writerow([*k,v])
    t=Counter()
    for c in table.values():t.update(c)
    t['peak_pin']=max(c['peak_pin'] for c in table.values())
    print(len({k[0] for k in table}),len(table),sum(c['payload']>0 for c in table.values()),
          sum(c['composed']>0 for c in table.values()))
    print(t)
    for k,c in sorted(table.items(),key=lambda r:-r[1]['composed'])[:14]:
        print(k[1],c['composed'],c['payload'],c['ge1024'],c['peak_pin'])

    with open('examples.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['case',*metrics])
        for p in sorted(Path('controls').glob('*.trace')):
            c=read(p)
            w.writerow([p.stem,*[c[k] for k in metrics]])
