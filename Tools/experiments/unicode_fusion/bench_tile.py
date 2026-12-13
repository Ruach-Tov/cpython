"""Position sweep and separate instrumented phase breakdown."""
import csv, ctypes, importlib.util, json, os, random, sys, time
from pathlib import Path

os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
rng=random.Random(int(sys.argv[1]))
clock=sys.argv[2]=='clock'
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','round','method','total_ns']+(['collect','size','allocate','emit','cleanup'] if clock else []))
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

prefix='clock_' if clock else 'batch_'
methods={'stage':load('clock_stage' if clock else 'pre_class')}
for name in ('keep','compact'):
    methods[name]=load(prefix+name)
    methods['direct_'+name]=load('direct_'+prefix+name)

def bench(case,x):
    assert len(set(map(id,x)))==len(x)
    expected=json.encoder.encode_basestring(''.join(s[1:-1] for s in x)).encode()
    runs={k:(lambda f=f:f(True,b'qse',x)) for k,f in methods.items()}
    stage=methods['stage']
    runs['stage']=lambda:stage(True,b'j',stage(False,b's',x))
    for fn in runs.values():
        assert fn()==expected
    keys=list(runs)
    reps=3 if len(x)>=40000 else 7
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
bench('end16',fields(16,'\n'))
bench('clean16',fields(16,''))
bench('middle16',fields(16,'\n'+'a'*7))
r=random.Random(12)
bench('random16',['['+'a'*i+'\n'+'a'*(15-i)+']' for i in r.choices(range(16),k=63936)])
bench('end64',fields(64,'\n'))
if not clock:
    for n in (32,63,65,129,256):
        bench('end'+str(n),fields(n,'\n'))
    bench('clean64',fields(64,''))
    bench('hex16',fields(16,'\0'))
    bench('mixed',['['+'a'*(n-1)+'"]' for n in [16,32,48,64]*6394])
    bench('long1024',fields(1024,''))
