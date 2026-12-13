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

methods={}
for name in ('keep','compact','stage'):
    if clock:
        methods[name]=load('clock_'+name)
    else:
        methods[name]=load('pre_class' if name=='stage' else 'batch_'+name)
        methods['release_'+name]=load('release_'+name)

if sys.argv[2]=='single':
    methods={'keep':methods['keep'],'single':load('dirty_single'),'stage':methods['stage']}

def bench(case,x):
    plain=''.join(s[1:-1] for s in x)
    assert len(plain)==1022976 and len(set(map(id,x)))==len(x)
    expected=json.encoder.encode_basestring(plain).encode()
    runs={k:((lambda f=f:f(True,b'j',f(False,b's',x))) if k.endswith('stage')
             else (lambda f=f:f(True,b'qse',x))) for k,f in methods.items()}
    if clock and case in ('end','clean'):
        f=methods['stage']
        runs['slice']=lambda:f(False,b's',x)
        runs['quote']=lambda:f(True,b'j',plain)
    for k,fn in runs.items():
        assert fn()==(plain if k=='slice' else expected)
    keys=list(runs)
    for i in range(11):
        rng.shuffle(keys)
        for k in keys:
            fn=runs[k]
            n=4
            if clock:
                a=timers[methods.get(k,methods['stage'])]
                a[:]=[0]*5
            t=time.process_time_ns()
            for _ in range(n):fn()
            dt=time.process_time_ns()-t
            out.writerow([case,i,k,dt//n]+([v//n for v in a] if clock else []))
    sys.stdout.flush()

def fields(positions):
    return ['['+'a'*p+'\n'+'a'*(15-p)+']' for p in positions]
N=63936
x=fields([15]*N)
bench('end',x)
bench('tuple',tuple(x))
bench('clean',['['+'a'*n+']' for n in [16]*N])
bench('first',fields([0]*N))
bench('middle',fields([8]*N))
r=random.Random(12)
bench('random',fields([r.randrange(16) for _ in range(N)]))
bench('two',['['+'a'*n+'\n'+'a'*n+'\n]' for n in [7]*N])
