import csv, json, os, random, sys, time
import official_dumps as b
from reuse import select as install
from test.support.import_helper import import_fresh_module

seed = int(sys.argv[1])
rng = random.Random(seed)
names = ['stock','ctor','reuse','lazy']
arms = {}
for label in names:
    mod = import_fresh_module('json')
    install(label,mod.encoder,mod._default_encoder)
    arms[label] = mod
assert arms['lazy'].encoder._armed
def select(name):
    global json
    b.json = json = arms[name]

write = csv.writer(sys.stdout,lineterminator='\n').writerow
write(['cpu','case','round',*names])
controls = len(sys.argv)>2 and sys.argv[2]=='controls'
for cpu in range(1,9):
    os.sched_setaffinity(0,{cpu})
    for case in (['batch','custom','fallback'] if controls else [*b.CASES, 'record', 'batch', 'custom', 'fallback']):
        if case in b.CASES:
            obj,n = getattr(b,case)
            data = [(obj,range(n))]
            def run():
                b.bench_json_dumps(data)
            kw = {}
        elif case in ('record','batch'):
            def record(i):
                return dict(id=100000+i, name='José', verified=i%3!=0, tags=['trial','us'],
                            address={'zip':'02139','unit':None}, score=i/17, errors=[])
            obj,n=(record(1),700) if case=='record' else ([record(i) for i in range(100)],8)
            kw={}
            def run():
                for _ in range(n):
                    json.dumps(obj)
        else:
            obj,n = (b.SIMPLE_DATA,600) if case=='custom' else ([object()],600)
            kw = dict(sort_keys=True) if case=='custom' else dict(default=lambda x:1)
            def run():
                for _ in range(n):
                    json.dumps(obj,**kw)
        select('stock')
        expected=json.dumps(obj,**kw)
        for name in names:
            select(name)
            assert json.dumps(obj,**kw)==expected
            run()
        for i in range(40 if controls else 16):
            order=rng.sample(names,4) if i%4==0 else order[1:]+order[:1]
            times={}
            for name in order:
                select(name)
                t=time.process_time_ns()
                run()
                times[name]=(time.process_time_ns()-t)/n
            write([cpu,case,i,*[round(times[k],2) for k in names]])
        sys.stdout.flush()
