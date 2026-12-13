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
variants={m:load('batch_'+m) for m in ('keep','rescan','remask','ir','compact')}
variants['base']=current.native
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import tracemalloc
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','method','peak','output','excess'])
for case,step in [('clean',0),('last',15984),('sparse',64),('dirty',1),('dirty16',1)]:
    w=16 if case=='dirty16' else 64
    x=['['+'a'*n+']' for n in [w]*(1022976//w)]
    if step:
        for i in range(len(x)-1,-1,-step):
            x[i]=x[i][:-2]+'\n]'
    expected=json.encoder.encode_basestring(''.join(s[1:-1] for s in x)).encode()
    methods={k:(lambda f=f:f(True,b'qse',x)) for k,f in variants.items()}
    methods['stage']=lambda:v5(True,b'j',v5(False,b's',x))
    for k,fn in methods.items():
        assert fn()==expected
        tracemalloc.start()
        result=fn()
        peak=tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        assert result==expected
        out.writerow([case,k,peak,len(result),peak-len(result)])
