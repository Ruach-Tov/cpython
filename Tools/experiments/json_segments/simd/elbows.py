import ctypes,gc,json,os,random,statistics,time,sys,_json
from bench_escape import load
from check import switch
os.sched_setaffinity(0,{2 if 2 in os.sched_getaffinity(0) else min(os.sched_getaffinity(0))})
gc.disable()
clock=time.perf_counter_ns
rng=random.Random(847)
lengths=[6,8,10,12,16,20,24,32,40,48,56,64,72,80,96,112,128,160,192,256,384,512,768,1024,1536,2048,3072,4096,8192]
kinds='repeat blocks sparse typical dense nul ascii bmp emoji latin'.split()
def item(k,n,i):
    head=str(i).zfill(4)
    if k=='dense':return head+('a\n'*n)[:n-4]
    if k=='typical':return head+(('x'*31+'\n')*((n+31)//32))[:n-5]+'\n'
    if k=='latin':return head+'é'*(n-5)+'\n'
    end={'nul':'\x00','emoji':'🐈','bmp':'猫'}.get(k,'\n')
    return head+'a'*(n-5)+end
def fixed(k,n):
    count=min(8192,max(128,524288//n))
    if k=='repeat':return [item(k,n,0)]*count
    if k=='blocks':return [v for i in range(count//4) for v in [item(k,n,i)]*4]
    return [item(k,n,i) for i in range(count)]
def measure(k,n,x,asc,policies,reps,runs=1):
    switch(_json)
    expected=json.dumps(x,ensure_ascii=asc)
    samples={p:[] for p in policies}
    def choose(p):
        obj,a,b=policies[p]
        switch(obj)

    for p in samples:
        choose(p)
        assert json.dumps(x,ensure_ascii=asc)==expected,(k,n,p)
    del expected
    order=list(samples)
    for i in range(reps):
        rng.shuffle(order)
        for p in order:
            choose(p)
            start=clock()
            for _ in range(runs):
                json.dumps(x,ensure_ascii=asc)
            samples[p].append((clock()-start)/runs/1e6)
    print(json.dumps(dict(kind=k,length=n,count=len(x),ascii=asc,ms=samples)),flush=True)
