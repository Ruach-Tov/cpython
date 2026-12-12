"""Cross-check against stock with roughly matched batch durations."""
from emitinputs import payload
from emptybench import pin
from check import load,switch
import sys,json,_json,time,gc,random,csv,itertools,statistics as st,os
pin()
gc.disable()
rng=random.Random(523+min(os.sched_getaffinity(0)))
mods={'stock':_json,'scalar':load('bothfast'),'vector':load('realize')}
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['group','case','n','block','encoder','loops','ns','peak'])
jobs='random eighths cents binary whole scientific mixed'.split()
rng.shuffle(jobs)
for k in jobs:
    x=payload(k,4096)
    switch(_json)
    ref=json.dumps(x)
    def run(n):
        t=time.perf_counter_ns()
        for _ in range(n):json.dumps(x)
        return (time.perf_counter_ns()-t)/n
    counts={}
    for name,m in mods.items():
        switch(m)
        assert json.dumps(x)==ref
        counts[name]=max(1,round(3000000/min(run(1) for _ in range(7))))
    orders=list(itertools.permutations(mods))
    for i in range(13):
        rng.shuffle(orders)
        samples={k:[] for k in mods}
        for order in orders:
            for name in order:
                switch(mods[name])
                samples[name].append(run(counts[name]))
        for name in mods:
            w.writerow(['matched',k,4096,i,name,counts[name],round(st.median(samples[name]),2),''])
        sys.stdout.flush()
