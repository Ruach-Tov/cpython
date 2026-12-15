"""BASE points to the pre-prover clean build including its weave.py."""
import csv
import hashlib
import os
import random
import statistics
import subprocess
import sys
import time
from fixtures import documents, render

cases = {
    'product': ('quantity*price', lambda x,y:x*y),
    'cancel': ('quantity*price-price*quantity', lambda x,y:0),
    'wide': ('quantity*price-price*quantity', lambda x,y:0),
    'partial': ('quantity+(price-price)', lambda x,y:x),
}


def worker(version):
    sys.path.insert(0, os.environ['BASE'] if version == 'old' else os.path.join(os.path.dirname(__file__), 'clean'))
    import weave
    if os.getenv('VALIDATION'):
        assert hasattr(weave.Core, 'proof')
        from prover import Proof
        assert hasattr(Proof, 'demands') == (version == 'new')
    else:
        assert hasattr(weave, 'optimize') == (version == 'new')
    for line in sys.stdin:
        action, *args = line.split()
        if action == 'init':
            s,d,case = args
            formula, oracle = cases[case]
            rows = [dict(price=i+3, quantity=i%13+1, note='skip') for i in range(1024)]
            if case == 'wide':
                for row in rows:
                    row.update(price=10**12,quantity=10**12)
            data = documents(rows)[s]
            expected = render(d,[oracle(r['quantity'],r['price']) for r in rows])
            fn = weave.compile(formula).bind(s,d).native
            for _ in range(3):
                assert fn(data) == expected
            loops = 3
        else:
            cpu, loops = map(int,args)
            os.sched_setaffinity(0,{cpu})
            fn(data)
        start = time.process_time_ns()
        for _ in range(loops):
            out = fn(data)
        elapsed = time.process_time_ns()-start
        assert out == expected
        buf = bytes(out) if d == 'array' else str(out).encode()
        print(elapsed/loops,hashlib.sha256(buf).hexdigest(),flush=True)


def run():
    baseline = ('old',os.environ['BASE'])
    prefix = 'validation' if os.getenv('VALIDATION') else 'prover'
    base = 'before' if os.getenv('VALIDATION') else 'continuations'
    rng = random.Random(99)
    procs = [subprocess.Popen([os.environ['W'], '-S', __file__, mode], text=True,
             stdin=subprocess.PIPE, stdout=subprocess.PIPE,
             env=dict(os.environ,PYTHONHASHSEED='1',PYTHONPATH=path))
             for mode,path in [baseline,('new',os.path.join(os.path.dirname(__file__),'clean'))]]
    def ask(i,cmd):
        proc = procs[i]
        print(cmd,file=proc.stdin,flush=True)
        t, h = proc.stdout.readline().split()
        return float(t), h
    try:
        with open(prefix+'-pairs.csv','w') as f:
            write = csv.writer(f,lineterminator='\n').writerow
            write(['case','source','dest','cpu','round',base+'_ns','new_ns'])
            print('case,source,dest,'+base+'_us,new_us,ratio,min,max')
            for case in cases:
                for s in ('dict','json','csv','xml'):
                    for d in ('sum','json','csv','array'):
                        init = [ask(i,f'init {s} {d} {case}') for i in range(2)]
                        assert init[0][1]==init[1][1]
                        ns = [max(1,round(2000000/t)) for t,_ in init]
                        ratios, a, b = [], [], []
                        for cpu in (1,2,3,4):
                            values = []
                            for r in range(8):
                                if not r%2:
                                    first = rng.randrange(2)
                                times = [0,0]
                                for i in [first,1-first]:
                                    times[i],digest = ask(i,f'time {cpu} {ns[i]}')
                                    assert digest==init[0][1]
                                first = 1-first
                                a.append(times[0])
                                b.append(times[1])
                                values.append(times[0]/times[1])
                                write([case,s,d,cpu,r,*map(round,times)])
                            ratios.append(statistics.median(values))
                        print(case,s,d,*(round(x,3) for x in
                            (statistics.median(a)/1000,statistics.median(b)/1000,
                             statistics.median(ratios),min(ratios),max(ratios))),sep=',',flush=True)
    finally:
        for proc in procs:
            proc.stdin.close()
            proc.wait()

if __name__ == '__main__':
    if len(sys.argv)>1:
        worker(sys.argv[1])
    else:
        run()
