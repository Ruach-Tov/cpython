"""Interleave five warmed interpreters on each pinned core."""
import csv
import dis
import gc
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import sys
from time import process_time_ns

labels = ('stock', 'pooled', 'indexed', 'fusion', 'reuse')
here = Path(__file__).resolve()


def rgb(a):
    return f'[{a[0]};{a[1]};{a[2]}]'


def pair(a):
    return f'{a[0]:03d}|{a[0]:04d}'


def repeat(a):
    return f'{a[0]}{a[0]}{a[0]}{a[0]}{a[0]}{a[0]}{a[0]}{a[0]}'


def dynamic(a, key=0):
    return f'{a[key]}|{a[key]}'


class Custom:
    def __getitem__(self, i):
        return 173


def worker(label):
    sys.path.insert(0, str(here.parents[2]))
    from measure import digest
    from screen_probe import workloads
    from ensemble import memory
    from terminaltexteffects.utils.colorterm import _color
    expected = ('FORMAT_WITH_SPEC', 'FORMAT_WITH_SPEC', 'WEAVE_FIELD',
                'WEAVE_SUBSCR', 'WEAVE_REUSE')[labels.index(label)]
    if expected not in [op.opname for op in dis.get_instructions(pair)]:
        raise ValueError((label, expected))
    def matrix():
        for name, n, fn in workloads():
            if name == 'matrix':
                for _ in range(32):
                    fn(0)
                return n, lambda i: fn(i).encode()
        raise ValueError()
    obj = Custom()
    cases = [('rgb', rgb, (173, 12, 0)), ('pair', pair, (173,)),
             ('repeat', repeat, (173,)), ('list', pair, [173]),
             ('dict', pair, {0: 173}), ('custom', pair, obj),
             ('dynamic', dynamic, (173,)), ('color', lambda x: _color(x, 38), 'ad0c00'),
             ('matrix', None, None)]
    for name, fn, arg in cases:
        def prepare():
            if name == 'matrix':
                return matrix()
            return (4096 if name == 'color' else 16384), lambda i: fn(arg)
        for j in range(-2, 10):
            n, call = prepare()
            def batch():
                return [call(i) for i in range(n)]
            gc.collect(0)
            print(name, j, flush=True)
            if not sys.stdin.readline():
                return
            if j == -1:
                data, stats = memory(batch, call, n)
            else:
                start = process_time_ns()
                data = batch()
                stats = (process_time_ns() - start, 0)
            sha = digest(data if name == 'matrix' else [s.encode() for s in data])
            if name == 'matrix' and sha != '2adda4ea2e6faa4854bd2c2bc6131e94e00bfbc55b6d2617541fa8843d8de2a8':
                raise ValueError('bad transcript')
            del data
            print(sha, n, *stats, flush=True)
    print('done', flush=True)


def run(exes):
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('cpu case round position variant n sha256 ns_or_calls bytes'.split())
    for cpu in range(1, 6):
        rng = random.Random(cpu)
        procs = {}
        try:
            for label, exe in zip(labels, exes, strict=True):
                cache = Path(os.environ['CACHES']) / label
                procs[label] = subprocess.Popen(['taskset', '-c', str(cpu), exe, '-X',
                    'pycache_prefix=' + str(cache), str(here), 'worker', label],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            while True:
                states = {p.stdout.readline().strip() for p in procs.values()}
                if states == {'done'}:
                    break
                if len(states) != 1 or '' in states:
                    raise RuntimeError(states)
                case, j = states.pop().split()
                if int(j) % 5 == 0 or int(j) < 0:
                    order = rng.sample(labels, 5)
                else:
                    order = order[1:] + order[:1]
                hashes = set()
                for pos, label in enumerate(order):
                    p = procs[label]
                    print('go', file=p.stdin, flush=True)
                    sha, n, value, size = p.stdout.readline().split()
                    hashes.add(sha)
                    if int(j) >= -1:
                        out.writerow([cpu, case, j, pos, label, n, sha, value, size])
                if len(hashes) != 1:
                    raise ValueError(case)
            if any(p.wait() for p in procs.values()):
                raise RuntimeError()
        finally:
            for p in procs.values():
                if p.poll() is None:
                    p.kill()
                p.wait()


def summarize(path):
    rows = list(csv.DictReader(open(path)))
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('case variant ns calls bytes vs_stock min max vs_pooled min max vs_indexed min max vs_fusion min max'.split())
    for case in dict.fromkeys(r['case'] for r in rows):
        group = [r for r in rows if r['case'] == case]
        if len(group) != 275 or len({r['sha256'] for r in group}) != 1:
            raise ValueError(case)
        t = {(r['variant'], int(r['cpu']), int(r['round'])): int(r['ns_or_calls']) / int(r['n'])
             for r in group}
        for label in labels:
            vals = [round(median(v for (k, c, i), v in t.items() if k == label and i >= 0), 1)]
            vals += [round(median(int(r[f])/int(r['n']) for r in group
                      if r['variant'] == label and r['round'] == '-1'), 3) for f in ('ns_or_calls', 'bytes')]
            for other in ('stock', 'pooled', 'indexed', 'fusion'):
                ratios = [median(t[other, c, i]/t[label, c, i] for i in range(10)) for c in range(1, 6)]
                vals.extend(round(f(ratios), 3) for f in (median, min, max))
            out.writerow([case, label, *vals])


if __name__ == '__main__':
    if sys.argv[1] == 'worker':
        worker(sys.argv[2])
    elif len(sys.argv) == 2:
        summarize(sys.argv[1])
    else:
        run(sys.argv[1:])
