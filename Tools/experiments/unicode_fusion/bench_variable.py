"""Run from unicode_fusion with the v2 and variable extensions built."""
import csv, importlib.util, json, os, random, sys, time, tracemalloc
from pathlib import Path

def load(folder):
    so=next(Path(folder).glob('_common*.so')).resolve()
    spec=importlib.util.spec_from_file_location('_common',so)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert Path(module.__file__).resolve()==so
    return module.native

os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
rng=random.Random(int(sys.argv[1]))
memory=int(sys.argv[1])==0
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','round','method','peak' if memory else 'ns','fields','bytes','blocks','old_blocks'])
methods={'v2':load('lanes_adaptive'),'stage':load('pre_class')}
for mode in sys.argv[2:]:
    methods[mode]=load('var_'+mode)

def bench(case,x):
    assert len({id(s) for s in x})==len(x)
    plain=''.join(s[1:-1] for s in x)
    expected=json.encoder.encode_basestring(plain).encode()
    sizes=[len(s)-2 for s in x]
    blocks=sum((sum(sizes[i:i+64])+63)//64 for i in range(0,len(x),64))
    meta=[len(x),len(plain),blocks,sum((n+63)//64 for n in sizes)]
    runs={k:(lambda f=f:f(True,b'qse',x)) for k,f in methods.items()}
    stage=methods['stage']
    runs['stage']=lambda:stage(True,b'j',stage(False,b's',x))
    for k,fn in runs.items():
        assert fn()==expected,(case,k)
        if memory:
            tracemalloc.start()
            result=fn()
            peak=tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            assert result==expected
            out.writerow([case,0,k,peak,*meta])
    if memory:return
    keys=list(runs)
    for i in range(11):
        rng.shuffle(keys)
        for k in keys:
            fn=runs[k]
            t=time.process_time_ns()
            for _ in range(3):fn()
            out.writerow([case,i,k,(time.process_time_ns()-t)//3,*meta])
    sys.stdout.flush()

def fields(widths,tail):
    return ['['+'a'*(w-len(tail))+tail+']' for w in widths]
mix=[16,32,48,64]*6394
bench('mixed',fields(mix,'"'))
bench('mixed_clean',fields(mix,''))
r=random.Random(152)
for name,lo,hi,count in [('tiny',1,15,64000),('short',5,27,63936),('wide',1,64,32000)]:
    widths=[r.randint(lo,hi) for _ in range(count)]
    bench(name+'_clean',fields(widths,''))
    bench(name+'_end',fields(widths,'\n'))
    x=fields(widths,'')
    for i,w in enumerate(widths):
        j=r.randrange(1,w+1)
        x[i]=x[i][:j]+'\n'+x[i][j+1:]
    bench(name+'_random',x)
    if name=='short':
        bench('hex',fields(widths,'\0'))
        bench('sparse',[s if i%64==0 else '['+'x'*widths[i]+']' for i,s in enumerate(x)])
        bench('late',x+['['+'z'*65+']'])
for w in (16,32,64):
    bench('fixed'+str(w),fields([w]*(1022976//w),'\n'))
# Synthetic log fragments. Separator, path and quoted identifier are
# separate slices. The target is one quoted string containing all rows.
log=[]
for i in range(16000):
    for part in (f'id="{i}" ',f'/api/v1/jobs/{i%997}/',f'status={200+i%5} ',f'{i%1000}ms\n'):
        log.append('['+part+']')
bench('log',log)
bench('outliers',['['+'x'*(90 if i%1024==255 else i%31)+'\n]' for i in range(63936)])
