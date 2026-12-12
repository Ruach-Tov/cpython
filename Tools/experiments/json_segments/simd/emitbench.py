"""Reuse the sizing experiment's inputs and compare complete dumps."""
from emitinputs import payload
import csv,gc,sys,random,time,statistics as st,itertools,tracemalloc,json,_json,os
from emptybench import pin
from check import switch,load
pin()
gc.disable()
cpu=min(os.sched_getaffinity(0))
rng=random.Random(241+cpu)
mods={'stock':_json,'scalar':load('bothfast'),'vector':load(sys.argv[1])}
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['group','case','n','block','encoder','loops','ns','peak'])
jobs=[(k,4096) for k in 'random whole eighths cents binary scientific repeat mixed rows records'.split()]
jobs+=[('random',n) for n in (16,17,32,64,128,512,65536)]
rng.shuffle(jobs)
for k,n in jobs:
    x=payload(k,n)
    switch(_json)
    ref=json.dumps(x)
    peaks={}
    times={}
    for name,m in mods.items():
        switch(m)
        assert json.dumps(x)==ref
        mem=[]
        for _ in range(3):
            tracemalloc.start()
            s=json.dumps(x)
            mem.append(tracemalloc.get_traced_memory()[1])
            tracemalloc.stop()
            assert s==ref
            del s
        peaks[name]=st.median(mem)
    count=max(1,1600//n)
    orders=list(itertools.permutations(mods))
    for i in range(int(sys.argv[2])):
        rng.shuffle(orders)
        samples={a:[] for a in mods}
        for order in orders:
            for name in order:
                switch(mods[name])
                t=time.perf_counter_ns()
                for j in range(count):json.dumps(x)
                samples[name].append((time.perf_counter_ns()-t)/count)
        for name in mods:
            w.writerow(['dumps',k,n,i,name,count,round(st.median(samples[name]),2),peaks[name]])
    sys.stdout.flush()
