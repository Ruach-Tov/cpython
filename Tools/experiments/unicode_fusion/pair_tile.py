"""Balanced before/after comparison of uninstrumented dirty-16 builds."""
import csv,importlib.util,json,os,random,sys,time
from pathlib import Path

os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
rng=random.Random(int(sys.argv[1]))
x=['['+'a'*i+'\n]' for i in [15]*63936]
assert len(set(map(id,x)))==63936
ref=json.encoder.encode_basestring(''.join(s[1:-1] for s in x)).encode()

def load(name):
    so=next(Path(name).glob('_common*.so')).resolve()
    spec=importlib.util.spec_from_file_location('_common',so)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert Path(m.__file__).resolve()==so
    assert m.native(True,b'qse',x)==ref
    return m.native

def run(fn):
    start=time.process_time_ns()
    for _ in range(3):
        fn(True,b'qse',x)
    return time.process_time_ns()-start

pairs={mode:[load(prefix+'batch_'+mode) for prefix in ('','direct_')]
       for mode in ('keep','compact')}
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['mode','round','first','before_ns','after_ns'])
for i in range(31):
    for mode in rng.sample(list(pairs),2):
        f=pairs[mode]
        j=rng.randrange(2)
        times=[0,0]
        for p in [j,1-j,1-j,j]:
            times[p]+=run(f[p])
        out.writerow([mode,i,j,times[0]//6,times[1]//6])
