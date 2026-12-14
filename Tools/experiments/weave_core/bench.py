"""Controller runs with system Python. Distinct workers keep module sets separate."""
import csv, hashlib, os, random, statistics, subprocess, sys, time
from fixtures import fixture, ordinary


def worker(mode):
    if mode == 'core':
        import weave
        p = weave.compile('quantity * price')
    for line in sys.stdin:
        action, *args = line.split()
        if action == 'init':
            s, d, size = args
            data = fixture(int(size))[s]
            if mode == 'core':
                fn = p.bind(s,d)
                assert fn.native(data) is not NotImplemented
            else:
                fn = lambda doc: ordinary(s,d,doc)
            for _ in range(5):
                out = fn(data)
            loops = 4
        else:
            cpu, loops = map(int,args)
            os.sched_setaffinity(0,{cpu})
            fn(data)
        start = time.process_time_ns()
        for _ in range(loops):
            out = fn(data)
        elapsed = time.process_time_ns()-start
        buf = bytes(out) if d == 'array' else str(out).encode()
        print(elapsed/loops,hashlib.sha256(buf).hexdigest(),flush=True)


def run():
    rng = random.Random(454)
    procs = [subprocess.Popen([os.environ[exe], '-S', __file__, mode], text=True,
             stdin=subprocess.PIPE, stdout=subprocess.PIPE,
             env=dict(os.environ,PYTHONHASHSEED='1',PYTHONPATH='clean' if mode=='core' else ''))
             for exe, mode in [('STOCK','stock'),('W','core')]]
    def ask(i,cmd):
        proc = procs[i]
        print(cmd,file=proc.stdin,flush=True)
        t, h = proc.stdout.readline().split()
        return float(t), h
    try:
        with open('pairs.csv','w') as f:
            write = csv.writer(f,lineterminator='\n').writerow
            write(['n','source','dest','cpu','round','stock_ns','core_ns'])
            print('n,source,dest,stock_us,core_us,ratio,min,max')
            for size in (1,1024):
                for s in ('dict','json','csv','xml'):
                    for d in ('sum','json','csv','array'):
                        init = [ask(i,f'init {s} {d} {size}') for i in range(2)]
                        assert init[0][1]==init[1][1]
                        ns = [max(1,min(8000,round(1700000/t))) for t,_ in init]
                        ratios, a, b = [], [], []
                        for cpu in (1,2,3,4):
                            values = []
                            for r in range(8):
                                if not r%2:
                                    first = rng.randrange(2)
                                times = [0,0]
                                for i in [first,1-first]:
                                    times[i],digest = ask(i,f'time {cpu} {ns[i]}')
                                    assert digest==init[0][1], (s,d)
                                first = 1-first
                                a.append(times[0])
                                b.append(times[1])
                                values.append(times[0]/times[1])
                                write([size,s,d,cpu,r,*map(round,times)])
                            ratios.append(statistics.median(values))
                        print(size,s,d,*(round(x,3) for x in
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
