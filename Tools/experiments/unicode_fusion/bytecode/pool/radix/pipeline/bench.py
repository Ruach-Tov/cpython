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

labels = ('stock', 'milestone', 'pipeline')


def worker(label):
    from workloads import cases, N
    import _requests
    for name, fn in cases():
        instructions = list(dis.get_instructions(fn))
        arith = [i.arg for i in instructions if i.opname == 'WEAVE_ARITH']
        assert bool(arith) == (label != 'stock' and name != 'direct')
        if label == 'pipeline':
            assert set(arith) <= {4, 5, 8, 9}
            if name not in ('integer', 'plain', 'unsupported', 'direct'):
                assert set(arith) <= {4, 8}
                assert 'BUILD_WEAVE' in [i.opname for i in instructions]
        for _ in range(3):
            fn()
        data, requests, volume = _requests.measure(fn)
        digest = hashlib.sha256(repr(data).encode()).hexdigest()
        del data
        print(name, N, digest, requests, volume, flush=True)
        for _ in range(9):
            if not sys.stdin.readline():
                return
            gc.collect(0)
            start = process_time_ns()
            for j in range(8):
                fn()
            print((process_time_ns()-start)/(8*N), flush=True)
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
