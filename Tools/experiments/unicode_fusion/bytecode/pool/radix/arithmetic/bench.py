"""Three builds, serial measurements within each CPU."""
import csv
import dis
import gc
import hashlib
import os
from pathlib import Path
import random
import subprocess
import sys
from time import process_time_ns

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "inputs"))

labels = ('stock', 'implicit', 'native')


def stress():
    n = 4096
    for name, make in [
        ('signed', lambda i: f'{-1000-i:05d}{-300-i:05d}'),
        ('mixed', lambda i: f'{10000+i:05d}{-300-i:05d}'),
        ('wide', lambda i: f'{10000+i:05d}{2**70+i}'),
    ]:
        lines = [make(i) for i in range(n)]
        yield name, n, lambda: [int(s[:5])*3 + int(s[5:]) for s in lines]


def worker(label):
    from workloads import inputs
    from ensemble import memory
    extra = os.environ.get("WEAVE_STRESS")
    for name, n, fn in (stress if extra else inputs)():
        parses = [ins for ins in dis.get_instructions(fn) if ins.opname == 'WEAVE_PARSE']
        active = label != 'stock' and (bool(extra) or name in {'fixed10', 'timestamp10', 'boxed',
            'rendered', 'packet', 'json_fixed'} or
            (label in ('implicit', 'native') and name in ('timestamp', 'fixed')))
        assert bool(parses) == active, (label, name)
        arithmetic = sum(i.opname == "WEAVE_ARITH" for i in dis.get_instructions(fn))
        expected = (4 if name.startswith("timestamp") else 2) if active and name not in ("boxed", "rendered") else 0
        if label == "native" and expected:
            assert arithmetic >= expected, (name, arithmetic)
        else:
            assert arithmetic == 0
        for _ in range(3):
            fn()
        data, (requests, volume) = memory(fn, fn, n)
        if extra:
            x = -1000 if name == 'signed' else 10000
            y = 2**70 if name == 'wide' else -300
            step = {'signed': -4, 'mixed': 2, 'wide': 4}[name]
            assert data == [3*x+y+step*i for i in range(n)]
        elif name == 'schedule':
            assert len(data.splitlines()) == 363 and b'Totals' in data
        elif name.startswith('timestamp'):
            assert data == [(i%24)*3600 + (i%60)*60 + (i*7%60) for i in range(n)]
        elif name == 'boxed':
            assert data == list(range(100000, 100000+n))
            assert all(type(v) is int for v in data)
        elif name == 'rendered':
            assert data == ['ID=' + str(100000+i) for i in range(n)]
        else:
            assert data == [(1000+(i*13)%8000)*3 + 300+i%500 for i in range(n)]
        digest = hashlib.sha256(data if n == 1 else repr(data).encode()).hexdigest()
        del data
        print(name, n, digest, requests, volume, flush=True)
        repeats = 1 if n == 1 else 4
        for _ in range(9):
            if not sys.stdin.readline():
                return
            gc.collect(0)
            start = process_time_ns()
            for j in range(repeats):
                data = fn()
                del data
            print((process_time_ns()-start)/(repeats*n), flush=True)
    print('done', flush=True)


def drive(cpu, paths):
    rng = random.Random(cpu + (987 if os.environ.get("WEAVE_REPEAT") else 113))
    procs = {}
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['case', 'n', 'sha256', 'cpu', 'round', 'order'] +
                 [k+'_'+m for k in labels for m in ('ns', 'requests', 'bytes')])
    try:
        for k, path in zip(labels, paths, strict=True):
            cache = Path(os.environ['CACHES']) / k
            procs[k] = subprocess.Popen(['taskset', '-c', str(cpu), path, '-X',
                'pycache_prefix='+str(cache), __file__, 'worker', k],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        while True:
            stats = {k: p.stdout.readline().split() for k, p in procs.items()}
            if all(s == ['done'] for s in stats.values()):
                break
            assert all(len(s) == 5 for s in stats.values()), stats
            assert len({tuple(s[:3]) for s in stats.values()}) == 1, stats
            for j in range(9):
                order = rng.sample(labels, 3) if j%3 == 0 else order[1:] + order[:1]
                times = {}
                for k in order:
                    p = procs[k]
                    print('go', file=p.stdin, flush=True)
                    times[k] = float(p.stdout.readline())
                out.writerow(stats['stock'][:3] + [cpu, j, ''.join(k[0] for k in order)] +
                             [v for k in labels for v in [times[k], *stats[k][3:]]])
        assert all(p.wait() == 0 for p in procs.values())
    finally:
        for p in procs.values():
            if p.poll() is None:
                p.kill()
            p.wait()


if __name__ == '__main__':
    if sys.argv[1] == 'worker':
        worker(sys.argv[2])
    else:
        drive(int(sys.argv[1]), sys.argv[2:])
