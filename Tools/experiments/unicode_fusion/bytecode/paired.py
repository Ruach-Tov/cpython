"""Alternate short batches between two warm interpreters pinned to one CPU."""
import csv
import hashlib
import os
from pathlib import Path
import random
import subprocess
import sys
from time import process_time_ns


def worker():
    from measure import cases
    names = {'integer', 'prompt', 'strings', 'one', 'default', 'float', 'tqdm'}
    for name, n, fn in cases():
        if name not in names:
            continue
        repeats = 32 if name == 'prompt' else 4 if name == 'tqdm' else 6
        digest = hashlib.sha256()
        for i in range(n):
            b = fn(i)
            digest.update(len(b).to_bytes(8, 'big'))
            digest.update(b)
        print(name, digest.hexdigest(), flush=True)
        for line in sys.stdin:
            if line.strip() == 'next':
                break
            start = process_time_ns()
            for _ in range(repeats):
                for i in range(n):
                    fn(i)
            print((process_time_ns() - start) / (n * repeats), flush=True)
        names.remove(name)
        if not names:
            break
    if names:
        raise ValueError(names)


def run(seed):
    rng = random.Random(seed)
    w = csv.writer(sys.stdout, lineterminator='\n')
    w.writerow(['case', 'round', 'first', 'fork_ns', 'trial_ns', 'sha256'])
    workers = [subprocess.Popen([os.environ[key], '-X', 'pycache_prefix=' + os.environ['CACHES'] + '/cache-' + ('fork' if key == 'CONTROL' else 'trial'), str(Path(__file__).resolve()), 'worker'],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
               for key in ('CONTROL', 'TRIAL')]
    try:
        for _ in range(7):
            a, b = [p.stdout.readline().strip() for p in workers]
            if not a or a != b:
                raise ValueError((a, b))
            name, digest = a.split()
            for i in range(15):
                times = [0, 0]
                first = rng.randrange(2)
                for j in (first, 1-first):
                    p = workers[j]
                    print('run', file=p.stdin, flush=True)
                    times[j] = float(p.stdout.readline())
                w.writerow([name, i, first, *times, digest])
            for p in workers:
                print('next', file=p.stdin, flush=True)
        if any(p.wait() for p in workers):
            raise RuntimeError('worker failed')
    finally:
        for p in workers:
            if p.poll() is None:
                p.kill()
            p.wait()


if __name__ == '__main__':
    if sys.argv[1] == 'worker':
        worker()
    else:
        run(int(sys.argv[1]))
