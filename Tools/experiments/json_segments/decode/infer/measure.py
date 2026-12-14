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
labels = ['base', 'plain', 'previous', 'cached', 'auto']
paths = dict(base=root.parent/'base', plain=root/'cached',
             previous=root.parent/'reduce'/'native', cached=root/'cached', auto=root/'cached')


def cases():
    label = sys.argv[-1]
    sys.path.extend([str(root.parent/'project'), str(root.parent/'reduce')])
    from projection import compile_projection
    from reduction import compile_sum_products
    import app
    if label == 'auto':
        import infer_json as compiler
        loader = compiler.Loader('app', str(root/'app.py'))
        loader.exec_module(app)
        assert 'bind_sum' in app.total.__code__.co_names
        assert 'bind_projection' in app.pairs.__code__.co_names

    def example(name, doc, task='total'):
        if label in ('previous', 'cached'):
            if task == 'total':
                fn = compile_sum_products('price', 'quantity')
            elif task == 'pairs':
                project = compile_projection(('price', 'quantity'))
                fn = lambda s: [(r['price'], r['quantity']) for r in project(s)]
            elif task == 'prices':
                project = compile_projection(('price',))
                fn = lambda s: sum(r['price'] for r in project(s))
            else:
                fn = app.whole
        else:
            fn = getattr(app, task)
        return name, lambda: fn(doc)

    rng = random.Random(32)
    rows = [dict(price=i+200, quantity=i%11,
                 **{f'field_{k:02d}': i*100+k for k in range(38)})
            for i in range(256)]
    text = json.dumps(rows)
    for task in ('total', 'pairs', 'prices', 'whole'):
        yield example(task, text, task)
    yield example('tiny', json.dumps([dict(price=2, quantity=3)]))
    yield example('one_wide', json.dumps(rows[:1]))
    yield example('thin', json.dumps([dict(price=i+500, quantity=i+1000) for i in range(4096)]))
    yield example('shuffled', json.dumps([dict(rng.sample(list(r.items()), 40)) for r in rows]))
    yield example('escaped_keys', text.replace('field_', r'\u0066ield_'))
    yield example('late_overflow', json.dumps(rows[:-1]+[dict(price=2**62, quantity=3)]))
    yield example('nested', json.dumps([dict(price=i, quantity=2, extra={'price':4, 'quantity':9})
                                        for i in range(1024)]))
    yield example('unique', json.dumps([dict(price=i, quantity=2, **{f'key_{i}_{j}':j for j in range(38)})
                                        for i in range(256)]))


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
