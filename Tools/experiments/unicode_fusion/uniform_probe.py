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

old = current.native
llvm = load('llvm_class')
new = load('uniform_class')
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
    methods = {'before':lambda:old(b,ops,x),'c':lambda:new(b,ops,x)}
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

for name,field in [('all_newlines','\n'*1024), ('one_uniform_block','\n'*64+'a'*960),
                   ('mixed_tail','\n'*64+'a\n'*480), ('nul','\0'*1024)]:
    bench(name,split(field*999))
