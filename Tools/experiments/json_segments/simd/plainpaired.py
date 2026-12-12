"""Within-process corroboration. Official function plus separate float controls."""
from official_dumps import bench_json_dumps,CASES
import official_dumps as bench
from check import load,switch
from emptybench import pin
import json,_json,gc,time,itertools,random,csv,sys,statistics as st,os
pin()
gc.disable()
cpu=min(os.sched_getaffinity(0))
rng=random.Random(579+cpu)
r=random.Random(19)
mods={'stock':_json,'new312':load('new312'),'bothfast':load('bothfast')}
data={k:[(x,range(n))] for k in CASES for x,n in [getattr(bench,k)]}
data['ALL']=sum(data.values(),[])
data['random4096']=[([r.random()*100 for _ in range(4096)],range(1))]
data['eighths4096']=[([i/8 for i in range(4096)],range(1))]
refs=[json.dumps(x) for cases in data.values() for x,_ in cases]
for m in mods.values():
    switch(m)
    assert [json.dumps(x) for cases in data.values() for x,_ in cases]==refs
    bench_json_dumps(data['ALL'])
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['cpu','block','case','timer',*mods])
orders=list(itertools.permutations(mods))
keys=list(data)
for block in range(21):
    rng.shuffle(keys)
    for k in keys:
        rng.shuffle(orders)
        samples={name:[] for name in mods}
        for order in orders:
            for name in order:
                switch(mods[name])
                t=time.perf_counter_ns()
                u=time.thread_time_ns()
                bench_json_dumps(data[k])
                elapsed=time.thread_time_ns()-u
                samples[name].append(((time.perf_counter_ns()-t)/1e6,elapsed/1e6))
        for j,timer in enumerate(('wall','thread')):
            w.writerow([cpu,block,k,timer,*[round(st.median(t[j] for t in times),6) for times in samples.values()]])
    sys.stdout.flush()
