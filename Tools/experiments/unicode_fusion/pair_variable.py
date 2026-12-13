"""Focused balanced time ratios. Pinned externally."""
import csv,importlib.util,json,random,sys,time
from pathlib import Path

def load(name):
    path=next(Path(name).glob('_common*.so')).resolve()
    spec=importlib.util.spec_from_file_location('_common',path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert Path(m.__file__).resolve()==path
    return m.native

old=load('lanes_adaptive')
new=load('var_vector')
stage=load('pre_class')
rng=random.Random(int(sys.argv[1]))
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','reference','round','first','reference_ns','candidate_ns'])
def measure(case,x):
    assert len(set(map(id,x)))==len(x)
    expected=json.encoder.encode_basestring(''.join(s[1:-1] for s in x)).encode()
    candidate=lambda:new(True,b'qse',x)
    refs={'v2':lambda:old(True,b'qse',x),'stage':lambda:stage(True,b'j',stage(False,b's',x))}
    assert candidate()==expected
    for f in refs.values():
        assert f()==expected
    for i in range(21):
        for name in rng.sample(list(refs),2):
            fn=(refs[name],candidate)
            j=rng.randrange(2)
            times=[0,0]
            for k in (j,1-j,1-j,j):
                f=fn[k]
                t=time.process_time_ns()
                f()
                f()
                times[k]+=time.process_time_ns()-t
            out.writerow([case,name,i,j,times[0]//4,times[1]//4])
    sys.stdout.flush()

measure('mixed',['['+'a'*(n-1)+'"]' for n in [16,32,48,64]*6394])
r=random.Random(152)
# Independent randomized input, same width distribution as the main sweep.
widths=[r.randint(5,27) for _ in range(63936)]
measure('short_random',['['+'a'*p+'\n'+'a'*(n-p-1)+']' for n in widths for p in [r.randrange(n)]])
measure('hex',['['+'a'*(n-1)+'\0]' for n in widths])
measure('fixed64',['['+'a'*(n-1)+'\n]' for n in [64]*15984])
