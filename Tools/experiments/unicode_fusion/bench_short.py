"""Paired end-to-end measurements. Run from the experiment directory."""
import csv, importlib.util, json, os, random, sys, time
from pathlib import Path
import _common as current

def load(folder):
    path = next(Path(folder).glob('_common*.so'))
    spec = importlib.util.spec_from_file_location('_common',path.resolve())
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert Path(module.__file__).resolve()==path.resolve()
    return module.native

v5=load('pre_class')
variants={m:load('short_'+m) for m in ('size','copy','both')}
variants['base']=current.native
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
rng=random.Random(int(sys.argv[1]))
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','round','method','ns'])

def bench(name,x):
    plain=''.join(s[1:-1] for s in x)
    expected=json.encoder.encode_basestring(plain).encode()
    methods={k:(lambda f=f:f(True,b'qse',x)) for k,f in variants.items()}
    methods['stage']=lambda:v5(True,b'j',v5(False,b's',x))
    if name=='64':
        methods['slice']=lambda:v5(False,b's',x)
        methods['quote']=lambda:v5(True,b'j',plain)
    loops={}
    for k,fn in methods.items():
        assert fn()==(plain if k=='slice' else expected)
        n=2
        while True:
            start=time.process_time_ns()
            for _ in range(n): fn()
            dt=time.process_time_ns()-start
            if dt>=1000000: break
            n*=2
        loops[k]=max(2,min(512,int(n*3200000/dt)))
    keys=list(methods)
    for i in range(31 if len(sys.argv)>2 else 9):
        rng.shuffle(keys)
        for k in keys:
            fn=methods[k]
            n=loops[k]
            t=time.process_time_ns()
            for _ in range(n): fn()
            out.writerow([name,i,k,(time.process_time_ns()-t)//n])
    sys.stdout.flush()

if len(sys.argv)>2:
    bench('64',['['+'a'*n+']' for n in [64]*15984])
    sys.exit()
for width in (64,63,65,16,32,128,1024):
    x=['['+'a'*n+']' for n in [width]*(1022976//width)]
    assert len(set(map(id,x)))==len(x)
    bench(str(width),x)
    if width==64:
        bench('shared',[x[0]]*len(x))
        bench('tuple',tuple(x))
        x[-1]='['+'a'*63+'\n]'
        bench('last',x)
        bench('dirty',['['+'a'*n+'\n]' for n in [63]*len(x)])
        bench('mixed',['['+'a'*n+']' for n in [16,32,48,64]*6394])
