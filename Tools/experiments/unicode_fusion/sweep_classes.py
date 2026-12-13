"""Paired end-to-end measurements. Run from the experiment directory."""
import csv, gc, html, importlib.util, json, os, random, sys, time
from pathlib import Path
import _common as current

def load(folder):
    path = next(Path(folder).glob('_common*.so'))
    spec = importlib.util.spec_from_file_location('_common',path.resolve())
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert Path(module.__file__).resolve()==path.resolve()
    return module.native

old = load('pre_class')
llvm = load('llvm_class')
new = current.native
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
rng = random.Random(int(sys.argv[1]))
out = csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['case','dest','round','method','ns'])
N = 999*1024

def bench(name,x,b=True,ops=b'qse'):
    plain = ''.join(s[1:-1] for s in x)
    assert len(plain)==N
    expected = plain
    for op in reversed(ops[:ops.index(b's')]):
        expected = json.encoder.encode_basestring(expected) if op==113 else html.escape(expected)
    if b: expected = expected.encode()
    methods = {'before':lambda:old(b,ops,x),'c':lambda:new(b,ops,x),
               'ir':lambda:llvm(b,ops,x)}
    if ops == b'qse':
        methods['v5']=lambda:old(b,b'j',old(False,b's',x))
    loops={}
    for k,fn in methods.items():
        assert fn()==expected,(name,k)
        n=2
        while True:
            start=time.process_time_ns()
            for _ in range(n): fn()
            dt=time.process_time_ns()-start
            if dt>=800000: break
            n*=2
        loops[k]=max(2,min(512,int(n*4500000/dt)))
    keys=list(methods)
    for i in range(9):
        rng.shuffle(keys)
        for k in keys:
            fn=methods[k]
            n=loops[k]
            t=time.process_time_ns()
            for _ in range(n): fn()
            out.writerow([name,'bytes' if b else 'str',i,k,(time.process_time_ns()-t)//n])
    sys.stdout.flush()

def split(data,width=1024):
    return ['['+data[i:i+width]+']' for i in range(0,N,width)]

plain='a'*N
distinct=split(plain)
assert len({id(s) for s in distinct})==999
for b in (False,True):
    bench('shared',[distinct[0]]*999,b)
    bench('clean',distinct,b)
    for tag,pos in [('first',0),('middle',N//2),('last',N-1)]:
        bench(tag,split(plain[:pos]+'\n'+plain[pos+1:]),b)
for period in (65536,4096,1024,256,64,16,4,2,1):
    data=bytearray(b'a'*N)
    data[::period]=b'\n'*len(data[::period])
    bench('every_'+str(period),split(data.decode()))
for width in (64,N):
    bench('clean_width_'+str(width), split(plain,width))
    bench('last_width_'+str(width), split(plain[:-1]+'"',width))
bench('html_only',distinct,ops=b'ase')
bench('mixed',distinct,ops=b'qasee')
bench('html_chars_json',split('<&> '* (N//4)))
bench('json_chars_html',split('\\\n'* (N//2)),ops=b'ase')
bench('late_emoji',split(plain[:-1]+'🐈'))
scatter = random.Random(271)
for per_mille in (1,10,100):
    data=bytearray(b'a'*N)
    for j in scatter.sample(range(N),N*per_mille//1000):
        data[j]=scatter.choice((0,9,10,34,92))
    bench('random_'+str(per_mille),split(data.decode()))
