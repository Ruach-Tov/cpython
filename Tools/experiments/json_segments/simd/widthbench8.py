"""Paired randomized trials. All inputs are built outside the timers."""
from emptybench import pin
from check import load,switch
import _json,random,sys,array,math,gc,json,time,struct,statistics as st,csv,ctypes as ct,tracemalloc
pin()
gc.disable()
seed=int(sys.argv[1]) if len(sys.argv)>1 else 7
order_rng=random.Random(seed)
probe=ct.CDLL('./vecprobe.so')
for f in [probe.sum_widths,probe.scalar_sum]:
    f.argtypes=[ct.c_void_p,ct.c_size_t]
    f.restype=ct.c_uint64
mods={'stock':_json,'scalar':load('cdecimal'),'vector':load('vecfloat')}
def payload(k,n):
    r=random.Random(19)
    if k=='random':return [r.random()*100 for _ in range(n)]
    if k=='whole':return [float(i) for i in range(n)]
    if k=='eighths':return [i*.125 for i in range(n)]
    if k=='cents':return [i/100 for i in range(n)]
    if k=='repeat':return [math.pi]*n
    if k=='binary':return list(array.array('d',r.randbytes(n*8)))
    if k=='scientific':return [r.random()*1e-100 for i in range(n)]
    if k=='mixed':return [r.random() if i%2 else i*.125 for i in range(n)]
    if k=='rows':return [[r.random() for _ in range(64)] for i in range(n//64)]
    if k=='records':return [{'i':i,'x':r.random()} for i in range(n//8)]
    raise ValueError(k)
def trial(group,k,n,funcs,peaks):
    loops={}
    for name,fn in funcs.items():
        if group=='dumps':switch(mods[name])
        t=time.perf_counter_ns()
        for i in range(3):fn()
        loops[name]=max(1,min(20000,int(1800000/(time.perf_counter_ns()-t))))
    names=list(funcs)
    if '--balanced' in sys.argv:
        # Short alternating batches, all permutations per block.
        import itertools
        orders=list(itertools.permutations(names))*(3 if len(names)==2 else 1)
        for i in range(21):
            order_rng.shuffle(orders)
            samples={name:[] for name in names}
            for order in orders:
                for name in order:
                    if group=='dumps':switch(mods[name])
                    fn=funcs[name]
                    count=max(1,loops[name]//5)
                    start=time.perf_counter_ns()
                    for j in range(count):fn()
                    samples[name].append((time.perf_counter_ns()-start)/count)
            for name in names:
                w.writerow([group,k,n,i,name,max(1,loops[name]//5),round(st.median(samples[name]),2),peaks.get(name,'')])
        sys.stdout.flush()
        return
    for i in range(25):
        order_rng.shuffle(names)
        for name in names:
            if group=='dumps':switch(mods[name])
            fn=funcs[name]
            count=loops[name]
            start=time.perf_counter_ns()
            for j in range(count):fn()
            elapsed=time.perf_counter_ns()-start
            w.writerow([group,k,n,i,name,count,round(elapsed/count,2),peaks.get(name,'')])
    sys.stdout.flush()
def measure(k,n):
    x=payload(k,n)
    switch(_json)
    ref=json.dumps(x)
    if k not in ('rows','records'):
        native=array.array('d',x)
        addr=native.buffer_info()[0]
        funcs={'scalar':lambda:probe.scalar_sum(addr,n),'vector':lambda:probe.sum_widths(addr,n)}
        for f in funcs.values():assert f()==len(ref)-2*n
        trial('width',k,n,funcs,{})
    peaks={}
    for name,m in mods.items():
        switch(m)
        assert json.dumps(x)==ref
        observations=[]
        for _ in range(3):
            tracemalloc.start()
            result=json.dumps(x)
            peak=tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            assert result==ref
            observations.append(peak)
            del result
        peaks[name]=st.median(observations)
    trial('dumps',k,n,{name:lambda:json.dumps(x) for name in mods},peaks)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['group','case','n','block','encoder','loops','ns','peak'])
cases=[(k,65536) for k in 'random whole eighths cents binary scientific repeat mixed rows records'.split()]
cases.extend(('random',n) for n in (15,16,17,32,64,128,512,4096))
if '--balanced' in sys.argv:
    cases=[(k,4096) for k in 'random whole eighths cents binary scientific mixed repeat rows records'.split()]
    cases.extend(('random',n) for n in (16,32,64,128,512))
order_rng.shuffle(cases)
for k,n in cases:measure(k,n)
