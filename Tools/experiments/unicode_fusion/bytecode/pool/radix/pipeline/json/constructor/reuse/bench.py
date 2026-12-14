import csv, json, os, random, sys, time
import official_dumps as b
from reuse import select

seed = int(sys.argv[1])
rng = random.Random(seed)
names = ['stock','ctor','direct','reuse']
write = csv.writer(sys.stdout,lineterminator='\n').writerow
write(['cpu','case','round',*names])
for cpu in range(1,9):
    os.sched_setaffinity(0,{cpu})
    for case in [*b.CASES, 'custom', 'fallback']:
        if case in b.CASES:
            obj,n = getattr(b,case)
            data = [(obj,range(n))]
            def run():
                b.bench_json_dumps(data)
            kw = {}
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
        for i in range(16):
            order=rng.sample(names,4) if i%4==0 else order[1:]+order[:1]
            times={}
            for name in order:
                select(name)
                t=time.process_time_ns()
                run()
                times[name]=(time.process_time_ns()-t)/n
            write([cpu,case,i,*[round(times[k],2) for k in names]])
        sys.stdout.flush()
