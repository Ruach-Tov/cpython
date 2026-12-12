"""Interleave all variants in rotations. Record milliseconds per batch."""
import csv,sys,os,json,gc,random,time,statistics as st
from check import load,switch
import official_dumps as bench
cpu,blocks=map(int,sys.argv[1:])
os.sched_setaffinity(0,{cpu})
gc.disable()
rng=random.Random(821+cpu)
names='realize firstvec split reverse budget forcewrite'.split()
mods={n:load(n) for n in names}
data={k:[(x,range(n))] for k in bench.CASES for x,n in [getattr(bench,k)]}
data['ALL']=sum(data.values(),[])
r=random.Random(19)
data['floats']=[([r.random()*100 for _ in range(4096)],range(1))]
def results():
    return [json.dumps(x) for batch in data.values() for x,_ in batch]
expected=results()
x=dict(a='x'*524288,b='y'*524288+'🐈',c='z'*1024)
ref=json.dumps(x,ensure_ascii=False).encode()
fd=os.open(os.devnull,os.O_WRONLY)
for k,m in mods.items():
    switch(m)
    assert results()==expected
    if k!='realize':
        assert m.try_utf8(x)==ref
        assert m.try_stream(fd,x,4198400)
jobs={key:dict.fromkeys(names,lambda batch=batch:bench.bench_json_dumps(batch)) for key,batch in data.items()}
jobs['bytes']={k:lambda m=m:m.try_utf8(x) for k,m in mods.items() if k!='realize'}
jobs['null']={k:lambda m=m:m.try_stream(fd,x,4198400) for k,m in mods.items() if k!='realize'}
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','cpu','block',*names])
for i in range(blocks):
    for case in rng.sample(list(jobs),len(jobs)):
        fs=jobs[case]
        order=rng.sample(list(fs),len(fs))
        samples={k:[] for k in fs}
        for j in range(len(order)):
            for k in order[j:]+order[:j]:
                switch(mods[k])
                fn=fs[k]
                start=time.perf_counter_ns()
                fn()
                samples[k].append(time.perf_counter_ns()-start)
        w.writerow([case,cpu,i,*[st.median(samples[k])/1e6 if k in fs else '' for k in names]])
    sys.stdout.flush()
os.close(fd)
