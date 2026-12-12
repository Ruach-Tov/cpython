"""Pair layouts at the same linker padding, with balanced run order."""
import csv,sys,gc,json,time,statistics as st,random,os
from alignbuild import variants,offsets
from check import load,switch
from emptybench import pin
pin()
gc.disable()
cpu=min(os.sched_getaffinity(0))
rng=random.Random(cpu+302)
cases={'records':[{'id':i,'attributes':{},'tags':[],'errors':()} for i in range(256)],
       'filled':[{'id':i,'attributes':{'a':1},'tags':['b'],'errors':(1,)} for i in range(256)],
       'small':[{'id':i,'x':i+1} for i in range(256)],
       'dicts':[{} for _ in range(512)],'lists':[[] for _ in range(512)],
       'mixed':[[{},[],()] for _ in range(256)]}
refs={k:json.dumps(x) for k,x in cases.items()}
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['cpu','padding','case','block',*variants])
order=offsets.copy()
rng.shuffle(order)
for n in order:
    mods={v:load(f'align{v}{n}') for v in variants}
    for m in mods.values():
        switch(m)
        for k,x in cases.items():assert json.dumps(x)==refs[k]
    jobs=[(k,i) for k in cases for i in range(21 if k=='records' else 7)]
    if '--confirm' in sys.argv:jobs=[('records',i) for i in range(61)]
    rng.shuffle(jobs)
    for k,i in jobs:
        x=cases[k]
        loops={'records':4,'filled':2,'small':6,'dicts':18,'lists':18,'mixed':10}[k]
        sample={v:[] for v in variants}
        seq=variants.copy()
        rng.shuffle(seq)
        for j in range(len(seq)):
            for v in seq[j:]+seq[:j]:
                switch(mods[v])
                json.dumps(x)
                t=time.thread_time_ns()
                for _ in range(loops):json.dumps(x)
                sample[v].append((time.thread_time_ns()-t)/loops)
        w.writerow([cpu,n,k,i,*[round(st.median(sample[v]),2) for v in variants]])
    sys.stdout.flush()
