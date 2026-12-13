"""Position sweep and separate instrumented phase breakdown."""
import csv, ctypes, importlib.util, json, os, random, sys, time
from pathlib import Path

os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
rng=random.Random(int(sys.argv[1]))
clock=sys.argv[2]=='clock'
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','output','method','peak'] if sys.argv[2].endswith('memory') else ['case','round','method','total_ns']+(['collect','size','allocate','emit','cleanup'] if clock else []))
timers={}
def load(folder):
    so=next(Path(folder).glob('_common*.so')).resolve()
    spec=importlib.util.spec_from_file_location('_common',so)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert Path(mod.__file__).resolve()==so
    if clock:
        timers[mod.native]=(ctypes.c_uint64*5).in_dll(ctypes.CDLL(str(so)),'phase_ns')
    return mod.native

import tracemalloc
prefix='clock_' if clock else 'batch_'
methods={'stage':load('clock_stage' if clock else 'pre_class'),'direct':load('direct_'+prefix+'keep')}
for mode in ('split','group'):
    methods[mode]=load('lanes_'+('clock_' if clock else '')+mode)
if not clock:
    methods['oldcompact']=load('direct_batch_compact')
    methods['compact']=load('lanes_compact')
adaptive=sys.argv[2].startswith('adaptive')
if adaptive:
    methods={k:methods[k] for k in ('group','stage','direct')}
    methods['adaptive']=load('lanes_adaptive')
memory=sys.argv[2].endswith('memory')

def bench(case,x):
    assert len(set(map(id,x)))==len(x)
    expected=json.encoder.encode_basestring(''.join(s[1:-1] for s in x)).encode()
    runs={k:(lambda f=f:f(True,b'qse',x)) for k,f in methods.items()}
    stage=methods['stage']
    runs['stage']=lambda:stage(True,b'j',stage(False,b's',x))
    for k,fn in runs.items():
        assert fn()==expected
        if memory:
            tracemalloc.start()
            result=fn()
            peak=tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            assert result==expected
            out.writerow([case,len(result),k,peak])
    if memory:return
    keys=list(runs)
    reps=3 if len(x)>=30000 else 5
    for i in range(11):
        rng.shuffle(keys)
        for k in keys:
            fn=runs[k]
            if clock:
                a=timers[methods[k]]
                a[:]=[0]*5
            t=time.process_time_ns()
            for _ in range(reps):fn()
            dt=time.process_time_ns()-t
            out.writerow([case,i,k,dt//reps]+([v//reps for v in a] if clock else []))
    sys.stdout.flush()

def fields(n,tail):
    return ['['+'a'*(w-len(tail))+tail+']' for w in [n]*(1022976//n)]
if adaptive:
    for w in (16,32):
        x=fields(w,'\n')
        bench('end'+str(w),x)
        bench('late'+str(w),x+['[short]'])
        x[len(x)//2]='[short]'
        bench('middle'+str(w),x)
        for i in range(31,len(x),1024):x[i]=''.join(('[','short',']'))
        bench('occasional'+str(w),x)
    bench('mixed',['['+'a'*(n-1)+'"]' for n in [16,32,48,64]*6394])
    sys.exit()
for w in (16,32):
    bench('end'+str(w),fields(w,'\n'))
    bench('clean'+str(w),fields(w,''))
    r=random.Random(12)
    bench('random'+str(w),['['+'a'*i+'\n'+'a'*(w-1-i)+']' for i in r.choices(range(w),k=1022976//w)])
    if not clock:
        bench('hex'+str(w),fields(w,'\0'))
        x=fields(w,'')
        x[::64]=fields(w,'\n')[:len(x[::64])]
        bench('sparse'+str(w),x)
if not clock:
    bench('two16',fields(16,'\n'+'a'*7+'\n'))
    bench('dense16',fields(16,'a\n'*8))
    bench('mixed',['['+'a'*(n-1)+'"]' for n in [16,32,48,64]*6394])
    bench('end64',fields(64,'\n'))
    bench('late',fields(16,'\n')+['[short]'])
