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
variants={m:load('batch_'+m) for m in ('keep','rescan','remask','ir')}
compact = len(sys.argv)>2 and sys.argv[2]=='compact'
if compact:
    variants={'keep':variants['keep'],'compact':load('batch_compact')}
else:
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
    loops={}
    for k,fn in methods.items():
        assert fn()==expected
        n=2
        while True:
            start=time.process_time_ns()
            for _ in range(n): fn()
            dt=time.process_time_ns()-start
            if dt>=1000000: break
            n*=2
        loops[k]=max(2,min(512,int(n*2600000/dt)))
    keys=list(methods)
    for i in range(9):
        rng.shuffle(keys)
        for k in keys:
            fn=methods[k]
            n=loops[k]
            t=time.process_time_ns()
            for _ in range(n): fn()
            out.writerow([name,i,k,(time.process_time_ns()-t)//n])
    sys.stdout.flush()

def fields(width,tail=''):
    return ['['+'a'*(n-len(tail))+tail+']' for n in [width]*(1022976//width)]
for w in ((64,) if compact else (64,63,65,16,32,127,129,256,257,511,1024)):
    bench(str(w),fields(w))
for w in (16,63,64,65,129):
    bench('dirty'+str(w),fields(w,'\n'))
x=fields(64)
bench('shared',[x[0]]*len(x))
x[-1]='['+'a'*63+'\n]'
bench('last',x)
x[::64]=fields(64,'\n')[:len(x[::64])]
bench('sparse',x)
bench('dense',['['+'a\n'*n+']' for n in [32]*15984])
bench('nul',fields(64,'\0'))
bench('mixed',['['+'a'*n+']' for n in [16,32,48,64]*6394])
bench('mixed_dirty',['['+'a'*(n-1)+'"'+']' for n in [16,32,48,64]*6394])
scatter=random.Random(321)
x=fields(64)
for i,s in enumerate(x):
    j=scatter.randrange(1,65)
    x[i]=s[:j]+scatter.choice('\n\t"\\\0')+s[j+1:]
bench('random',x)
