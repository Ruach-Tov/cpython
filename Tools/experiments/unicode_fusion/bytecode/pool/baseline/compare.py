"""Pair stock and pooled workers on the same CPU, with fresh state per round."""
import csv
import gc
import os
from pathlib import Path
import random
import subprocess
import sys
from time import process_time_ns

here = Path(__file__).resolve()
lab = here.parents[2]
recheck = os.environ.get('RECHECK') == '1'
selected = ('tqdm', 'figlet', 'chart', 'matrix', 'rich')
size = len(selected) if recheck else 15
rounds = 10
cpus = range(1, 6)


def worker(mode):
    sys.path.insert(0, str(lab))
    from measure import coverage, digest
    from ensemble import development, holdouts, memory
    import dis
    if ('BUILD_WEAVE' in dis.opmap) != (sys.argv[3] == 'pooled'):
        raise ValueError('unexpected interpreter')
    expected = {}
    for suite in ('dev', 'holdout'):
        with (lab.parent / 'data_ensemble' / (suite + '-life.csv')).open() as fp:
            for row in csv.DictReader(fp):
                if not row['case'].startswith('json_'):
                    expected[row['case']] = row['sha256']
    if recheck:
        from screen_probe import workloads
        def screens():
            for name, n, fn in workloads():
                if name in selected:
                    for _ in range(32):
                        fn(0)
                    yield name, n, lambda i: fn(i).encode()
        expected = {k: v for k, v in expected.items() if k in selected}
    for j in range(-1, rounds if mode == 'time' else 1):
        seen = []
        for suite in (screens if recheck else development, holdouts):
            for name, n, fn in suite():
                if name.startswith('json_'):
                    break
                if recheck and name not in selected:
                    continue
                seen.append(name)
                def batch():
                    return [fn(i) for i in range(n)]
                repeats = {'prompt': 32, 'integer': 8, 'logging': 8, 'tqdm': 2,
                           'figlet': 3, 'chart': 3, 'jinja': 4}.get(name, 1)
                if recheck:
                    repeats = {'figlet': 12, 'chart': 12, 'tqdm': 6}.get(name, 1)
                gc.collect(0)
                print(name, n, flush=True)
                if not sys.stdin.readline():
                    return
                if j < 0:
                    data, stats = batch(), (0, 0)
                elif mode == 'time':
                    start = process_time_ns()
                    for i in range(repeats):
                        data = batch()
                        if i + 1 < repeats:
                            del data
                    stats = ((process_time_ns() - start) / (n * repeats), repeats)
                elif mode == 'coverage':
                    data, stats = coverage(batch)
                else:
                    data, stats = memory(batch, fn, n)
                if digest(data) != expected[name]:
                    raise ValueError((j, name))
                del data
                print(*stats, flush=True)
        if seen != list(expected):
            raise ValueError(seen)
    print('done', flush=True)


def pair(mode, cpu, writer):
    rng = random.Random(cpu + 100 if recheck else cpu)
    procs = []
    try:
        for label, key in [('stock', 'CONTROL'), ('pooled', 'TRIAL')]:
            cache = Path(os.environ['CACHES']) / label
            procs.append(subprocess.Popen(['taskset', '-c', str(cpu), os.environ[key],
                          '-X', 'pycache_prefix=' + str(cache), str(here), 'worker', mode, label],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
        first = {}
        count = 0
        while True:
            a, b = (p.stdout.readline().strip() for p in procs)
            if not a or a != b:
                raise ValueError((a, b))
            if a == 'done':
                break
            name, n = a.split()
            j = count // size - 1
            count += 1
            if j < 0 or j % 2 == 0:
                first[name] = rng.randrange(2)
            else:
                first[name] ^= 1
            values = [None, None]
            for k in (first[name], 1 - first[name]):
                p = procs[k]
                print('go', file=p.stdin, flush=True)
                values[k] = p.stdout.readline().split()
                if len(values[k]) != 2:
                    raise RuntimeError((mode, name, k))
            if j >= 0:
                writer.writerow([mode, cpu, j, name, n, first[name], *values[0], *values[1]])
        if count != size * (1 + (rounds if mode == 'time' else 1)):
            raise ValueError(count)
        if any(p.wait() for p in procs):
            raise RuntimeError('worker failed')
    finally:
        for p in procs:
            if p.poll() is None:
                p.kill()
            p.wait()


if __name__ == '__main__':
    if sys.argv[1:] and sys.argv[1] == 'worker':
        worker(sys.argv[2])
    else:
        out = csv.writer(sys.stdout, lineterminator='\n')
        out.writerow('mode cpu round case n first stock stock_aux pooled pooled_aux'.split())
        for cpu in cpus:
            pair('time', cpu, out)
        for mode in (() if recheck else ('memory', 'coverage')):
            pair(mode, 1, out)
