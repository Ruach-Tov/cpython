"""Use the actual pyperformance function and data, alternating within one process."""
from emptybench import pin
from check import load,switch
from official_dumps import EMPTY,bench_json_dumps
import csv,gc,itertools,random,sys,_json,time,statistics as st,json
pin()
gc.disable()
mods={'stock':_json,'cdecimal':load('cdecimal'),'emptyfast':load('emptyfast')}
data=[(EMPTY[0],range(EMPTY[1]))]
orders=list(itertools.permutations(mods))
rng=random.Random(547)
for m in mods.values():
    switch(m)
    assert json.dumps(EMPTY[0])=='{}'
    bench_json_dumps(data)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','block',*mods])
for i in range(51):
    rng.shuffle(orders)
    samples={k:[] for k in mods}
    for order in orders:
        for k in order:
            switch(mods[k])
            t=time.perf_counter_ns()
            bench_json_dumps(data)
            samples[k].append((time.perf_counter_ns()-t)/EMPTY[1])
    w.writerow(['paired_official',i,*[round(st.median(samples[k]),3) for k in mods]])
