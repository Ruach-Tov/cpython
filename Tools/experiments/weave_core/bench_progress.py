"""Isolated v1/current workers. Check every batch against ordinary Python."""
import csv
import hashlib
import os
import random
import statistics
import subprocess
import sys
import time
from fixtures import documents, ordinary


def worker(version):
    if version != 'ordinary':
        import weave
        plan = weave.compile('quantity * price')
    for line in sys.stdin:
        action, *args = line.split()
        if action == 'init':
            s, d, case = args
            rows = [dict(price=i+3, quantity=i%13+1, note='skip') for i in range(1024)]
            pos = {'first':0, 'middle':512, 'last':1023}
            if case in pos:
                rows[pos[case]].update(price=10**12, quantity=10**12)
            if case == 'all':
                for row in rows:
                    row.update(price=10**12, quantity=10**12)
            if case == 'carry':
                for row in rows:
                    row.update(price=10**8, quantity=10**8)
            data = documents(rows)[s]
            expected = ordinary(s,d,data)
            if version == 'ordinary':
                fn = lambda doc: ordinary(s,d,doc)
            else:
                fn = plan.bind(s,d)
                native = fn.native(data)
                assert (native is NotImplemented) == (version == 'old' and case != 'normal')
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
    stock = os.getenv('ORDINARY') == '1'
    baseline = ('ordinary','') if stock else ('old',os.environ['BASE'])
    prefix = 'ordinary' if stock else 'progress'
    rng = random.Random(99)
    procs = [subprocess.Popen([os.environ['W'], '-S', __file__, mode], text=True,
             stdin=subprocess.PIPE, stdout=subprocess.PIPE,
             env=dict(os.environ,PYTHONHASHSEED='1',PYTHONPATH=path))
             for mode,path in [baseline,('new','clean')]]
    def ask(i,cmd):
        proc = procs[i]
        print(cmd,file=proc.stdin,flush=True)
        t, h = proc.stdout.readline().split()
        return float(t), h
    try:
        with open(prefix+'-pairs.csv','w') as f:
            write = csv.writer(f,lineterminator='\n').writerow
            write(['case','source','dest','cpu','round','stock_ns' if stock else 'v1_ns','new_ns'])
            print('case,source,dest,'+('stock' if stock else 'v1')+'_us,new_us,ratio,min,max')
            for case in ('normal','last','first','middle','all','carry'):
                if stock and case not in ('normal','last','all'):
                    continue
                for s in ('dict','json','csv','xml'):
                    for d in ('sum','json','csv','array'):
                        if case == 'carry' and d != 'sum':
                            continue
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
