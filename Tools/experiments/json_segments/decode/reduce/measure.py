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
labels = ['base', 'hybrid', 'project', 'native']
paths = dict(base=root.parent/'base', hybrid=root.parent/'keys'/'hybrid',
             project=root.parent/'project'/'project', native=root/'native')


def cases():
    sys.path.insert(0, str(root.parent/'project'))
    from projection import compile_projection
    from reduction import compile_sum_products
    rng = random.Random(32)
    rows = [dict(price=i+200, quantity=i%11,
                 **{f'field_{k:02d}': i*100+k for k in range(38)})
            for i in range(256)]
    keys = tuple(rows[0])

    def workload(name, text):
        fields = keys[:2]
        if sys.argv[-1] == 'native':
            reduce = compile_sum_products(*fields)
            return name, lambda: reduce(text)
        decode = compile_projection(fields) if sys.argv[-1] == 'project' else json.loads
        return name, lambda: sum(r['price'] * r['quantity'] for r in decode(text))

    text = json.dumps(rows)
    yield workload('keep2', text)
    yield workload('thin_large', json.dumps([dict(price=i+500, quantity=i+1000)
                                             for i in range(4096)]))
    yield workload('wide_large', json.dumps(rows*16))
    yield workload('selected_float', json.dumps([r | dict(price=3.25) for r in rows]))
    yield workload('late_overflow', json.dumps(rows[:-1]+[dict(price=2**62, quantity=3)]))
    yield workload('tiny', json.dumps(rows[:1]))
    yield workload('thin', json.dumps([dict(price=1, quantity=2)]*256))
    yield workload('shuffled', json.dumps([dict(rng.sample(list(r.items()), 40)) for r in rows]))
    yield workload('escaped_keys', text.replace('field_', r'\u0066ield_'))
    for name, value in [('float', 1234.567), ('text', 'plain payload xyz'),
                        ('wide', '猫 🐈'), ('escapes', 'a\nb\\c'),
                        ('nested', {'x': [777, 888, 'unused']})]:
        changed = [dict.fromkeys(keys[2:], value) | dict(price=r['price'], quantity=r['quantity'])
                   for r in rows]
        yield workload(name, json.dumps(changed, ensure_ascii=False))


def run(cpu):
    os.sched_setaffinity(0, {cpu})
    workers = []
    for label in labels:
        path = paths[label]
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
            v = [median(float(r[os.getenv('REFERENCE', 'base')+'_ns']) / float(r[label+'_ns']) for r in g)
                 for g in cpus.values()]
            row = [median(median(float(r[label+'_'+k]) for r in g) for g in cpus.values())
                   for k in ('ns', 'calls', 'bytes')]
            out([name, label, *[round(f(v), 4) for f in (median, min, max)], *row])


if __name__ == '__main__':
    if len(sys.argv) == 1:
        report()
    elif sys.argv[1] == 'worker':
        bench.cases = cases
        path = paths[sys.argv[2]]
        bench.root = path.parent
        bench.worker(path.name)
    else:
        run(int(sys.argv[1]))
