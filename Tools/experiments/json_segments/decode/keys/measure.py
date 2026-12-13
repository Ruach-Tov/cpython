"""Run with the parent decoder directory on PYTHONPATH."""
import csv
import json
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import sys

import bench

root = Path(__file__).resolve().parent
original = bench.cases
labels = ['fused', 'predict', 'few', 'trie', 'hash', 'hybrid']
if os.getenv('TEST_CUTOFF'):
    labels = ['base', 'fused', 'hybrid', 'adaptive']


def cases():
    for name, fn in original():
        if name in ('tiny', 'null', 'shared_prefix', 'distinct_prefix',
                    'unique_keys', 'records40', 'consume2', 'tool', 'forward'):
            yield name, fn
    rng = random.Random(1234)
    keys = [f'attribute_{i:02d}' for i in range(40)]
    rows = [dict.fromkeys(keys)] * 128
    text = json.dumps(rows)
    if os.getenv('TEST_CUTOFF'):
        prefix = [{f'new_{i}_{j}': None for j in range(40)} for i in range(4)]
        late = json.dumps(prefix + rows)
        yield 'late_repeat', lambda: json.loads(late)
    for name, data in [
        ('shuffled', json.dumps([dict.fromkeys(rng.sample(keys, 40)) for _ in rows])),
        ('rotated', json.dumps([dict.fromkeys(keys[i % 40:] + keys[:i % 40]) for i in range(128)])),
        ('unique_rows', json.dumps([{f'field_{i}_{j}': None for j in range(40)}
                                   for i in range(128)])),
        ('escaped', text.replace('attribute_', r'\u0061ttribute_')),
        ('wide', text.replace('attribute_', '🐈')),
        ('nested', json.dumps([{'outer': {'first': 1, 'second': 2}, 'other': 3}]*1024)),
        ('singleton', json.dumps([{'identifier': 42}]*2048)),
        ('short', json.dumps([{'x': 42, 'y': 7}]*2048)),
    ]:
        yield name, lambda data=data: json.loads(data)


def run(cpu):
    os.sched_setaffinity(0, {cpu})
    workers = []
    for label in labels:
        path = root.parent / label if label in ('base', 'fused') else root / label
        env = dict(os.environ, PYTHONPATH=str(path)+os.pathsep+str(root.parent))
        workers.append(subprocess.Popen([sys.executable, __file__, 'worker', label],
                       env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out(['case', 'cpu', 'round', 'order'] +
        [label+'_'+k for k in ('ns', 'calls', 'bytes') for label in labels])
    rng = random.Random(cpu)
    for name, _ in cases():
        info = [p.stdout.readline().split() for p in workers]
        assert all(i[:2] == info[0][:2] and i[0] == name for i in info)
        for j in range(12):
            order = rng.sample(range(len(labels)), len(labels))
            times = [0]*len(labels)
            for k in order:
                p = workers[k]
                print('go', file=p.stdin, flush=True)
                times[k] = float(p.stdout.readline())
            out([name, cpu, j, ''.join(map(str, order)), *times,
                 *(i[k] for k in (2, 3) for i in info)])
        sys.stdout.flush()
        for p in workers:
            print('next', file=p.stdin, flush=True)
    for p in workers:
        assert p.wait() == 0


def report():
    groups = {}
    for r in csv.DictReader(sys.stdin):
        groups.setdefault(r['case'], {}).setdefault(r['cpu'], []).append(r)
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out('case variant ratio low high ns calls bytes'.split())
    for name, cpus in groups.items():
        assert all(len(g) == 12 for g in cpus.values())
        for label in labels:
            v = [median(float(r[os.getenv('REFERENCE', 'fused')+'_ns']) / float(r[label+'_ns']) for r in g)
                 for g in cpus.values()]
            row = [median(median(float(r[label+'_'+k]) for r in g) for g in cpus.values())
                   for k in ('ns', 'calls', 'bytes')]
            out([name, label, *[round(f(v), 4) for f in (median, min, max)], *row])


if __name__ == '__main__':
    if len(sys.argv) == 1:
        report()
    elif sys.argv[1] == 'worker':
        bench.cases = cases
        if sys.argv[2] not in ('base', 'fused'):
            bench.root = root
        bench.worker(sys.argv[2])
    else:
        run(int(sys.argv[1]))
