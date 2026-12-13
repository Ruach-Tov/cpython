"""Stock vs Pipeline on the frozen non-JSON suite plus the printer."""
import csv
import gc
import os
from pathlib import Path
import subprocess
import sys
from time import process_time_ns

here = Path(__file__).resolve()
root = here.parents[3]
rounds = 8


def worker(build):
    import dis
    import hashlib
    assert ('WEAVE_ARITH' in dis.opmap) == (build != 'stock')
    sys.path[:0] = [str(here.parents[1]), str(root / 'inputs'), str(root.parents[1])]
    from workloads import schedule
    from measure import cases, digest
    from ensemble import holdouts
    if build == 'adapter':
        import adapter
        import padding
        m = adapter.variant()
        padding.install(m)
        sys.modules['tabulate'] = m
    expected = {}
    for path in [root.parent / 'raw/coverage.csv'] + [
            root.parents[2] / 'data_ensemble' / (s+'-life.csv') for s in ('dev','holdout')]:
        with path.open() as f:
            for row in csv.DictReader(f):
                expected[row['case']] = row['sha256']
    def suite():
        yield 'schedule', 1, lambda i: schedule()
        if build != 'adapter':
            for name, n, fn in cases():
                if not name.startswith('json_'):
                    yield name,n,fn
            yield from holdouts()
    for j in range(-1, rounds):
        for name,n,fn in suite():
            def batch():
                return [fn(i) for i in range(n)]
            repeats = dict(schedule=4, prompt=32, integer=8, logging=8, tqdm=3,
                           figlet=4, chart=4, jinja=4).get(name, 4 if n>=2048 else 1)
            gc.collect(0)
            print(name, flush=True)
            input()
            start = process_time_ns()
            for k in range(repeats):
                data = batch()
                if k+1 < repeats:
                    del data
            elapsed = process_time_ns() - start
            if name=='schedule':
                assert hashlib.sha256(data[0]).hexdigest() == '1c22a97d96e50f00576161e884f475eaf57f71e4c2925b15536f75aed06d45ec'
            else:
                assert digest(data)==expected[name],name
            del data
            print(elapsed/(repeats*n), flush=True)
    print('done', flush=True)


def run(cpu):
    os.sched_setaffinity(0,{cpu})
    ps = []
    for k in ('stock','pipeline','adapter'):
        path = os.environ['CONTROL' if k=='stock' else 'W']
        ps.append(subprocess.Popen([path,'-X','pycache_prefix='+os.environ['CACHES']+'/'+k,
                  here,'worker',k],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True))
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case,cpu,round,order,stock_ns,pipeline_ns,adapter_ns'.split(','))
    for j in range(-1,rounds):
        for i in range(20):
            names = {p.stdout.readline().strip() for p in ps[:3 if i==0 else 2]}
            assert len(names)==1 and '' not in names,names
            name = names.pop()
            order = [0,1] if (cpu+i+j)%2 else [1,0]
            if name=='schedule':
                order.insert((j+cpu)%3,2)
            times = ['']*3
            for k in order:
                p=ps[k]
                print('go',file=p.stdin,flush=True)
                times[k]=float(p.stdout.readline())
            if j>=0:
                out([name,cpu,j,''.join(map(str,order)),*times])
        sys.stdout.flush()
    for p in ps:
        assert p.stdout.readline().strip()=='done' and p.wait()==0


if __name__=='__main__':
    if sys.argv[1]=='worker':
        worker(sys.argv[2])
    else:
        run(int(sys.argv[1]))
