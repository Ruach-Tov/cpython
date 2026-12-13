"""Paired CPU measurements on warm workers and a separate allocator pass."""
import csv
import gc
import hashlib
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import sys
from time import process_time_ns

here = Path(__file__).resolve()
variants = ('stock', 'indexed', 'plain', 'number', 'render', 'both')
cpus = range(1, 6)
tag_run = os.environ.get('TAG_RUN') == '1'
if tag_run:
    variants = ('stock', 'indexed', 'boxed', 'plain', 'number', 'render', 'both')
rounds = 2 * len(variants)


def worker(label):
    import dis
    sys.path.insert(0, str(here.parents[1] / 'subscript' / 'rain'))
    from probe import prepare, render, check
    from terminaltexteffects.utils.colorterm import _color
    from _requests import measure
    if ('WEAVE_PARSE' in dis.opmap) != (label not in ('stock', 'indexed')):
        raise ValueError(label)
    if ('BUILD_WEAVE' in dis.opmap) != (label != 'stock'):
        raise ValueError(label)
    palette = ['dbffdb', '92be92', '3e763e', '689a68', '185318', '296429',
               '538853', '7dac7d', 'a4d7ae', '4f574f', '00aa00']
    low = [palette[i % len(palette)] for i in range(4096)]
    high = ['%06x' % ((i * 6151) % 16777216) for i in range(4096)]
    pairs = [(i, i % 97) for i in range(4096)]
    def decimal(s):
        return f'{int(s[:2],16):03d}.{int(s[2:4],16):03d}.{int(s[4:],16):03d}'
    def binary(s):
        return f'{int(s[:],16):024b}'
    def hexrow(s):
        return f'{int(s[:],16):06X}'
    def prompt(pair):
        t, r = pair
        return f'[turn {t:03d} | room {r:03d}] >>> '
    cases = [('parse2', lambda s: int(s[2:4], 16), low),
             ('parse6', lambda s: int(s[:6], 16), high),
             ('decimal11', decimal, low), ('decimal4096', decimal, high),
             ('binary11', binary, low), ('binary4096', binary, high),
             ('hex11', hexrow, low), ('hex4096', hexrow, high),
             ('prompt', prompt, pairs), ('color', lambda s: _color(s, 38), low),
             ('rain', None, None)]
    if tag_run:
        cases.extend([('wide11', lambda s: f'{int(s[:],16):064b}', low),
                      ('wide4096', lambda s: f'{int(s[:],16):064b}', high),
                      ('fallback', lambda s: int(s[:], 16), [' ' + s for s in high]),
                      ('base36', lambda s: int(s[:], 36), high)])
    trace = os.environ.get('TRACE_RADIX') == '1'
    for name, fn, inputs in cases:
        for j in range(-2, 1 if trace else rounds):
            if name == 'rain':
                frames = prepare()
                def batch():
                    return render(frames)
            else:
                def batch():
                    return [fn(s) for s in inputs]
            gc.collect(0)
            print(name, j, flush=True)
            if not sys.stdin.readline():
                return
            if j == -1:
                data, value, size = measure(batch)
            else:
                if trace and j == 0:
                    print('BEGIN', name, file=sys.stderr, flush=True)
                start = process_time_ns()
                data = batch()
                value, size = process_time_ns() - start, 0
            if trace and j == 0:
                print('END', file=sys.stderr, flush=True)
            if name == 'rain':
                check(data)
            digest = hashlib.sha256(repr(data).encode()).hexdigest()
            print(len(data), value, size, digest, flush=True)
            del data
    print('done', flush=True)


def run(paths):
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('cpu case round order variant n ns_or_calls bytes'.split())
    hashes = {}
    for cpu in cpus:
        rng = random.Random(87 + cpu)
        procs = {}
        try:
            for label in variants:
                exe = paths[{'stock': 0, 'indexed': 1, 'boxed': 2}.get(label, -1)]
                env = os.environ.copy()
                for mode in ('number', 'render'):
                    key = 'WEAVE_' + mode.upper() + '_CACHE'
                    env.pop(key, None)
                    if label in ('both', mode):
                        env[key] = '1'
                cache = Path(env['CACHES']) / label
                procs[label] = subprocess.Popen(['taskset', '-c', str(cpu), exe, '-X',
                    'pycache_prefix=' + str(cache), str(here), 'worker', label], env=env,
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            while True:
                states = {p.stdout.readline().strip() for p in procs.values()}
                if states == {'done'}:
                    break
                if len(states) != 1 or '' in states:
                    raise ValueError(states)
                case, j = states.pop().split()
                if int(j) < 0 or int(j) % len(variants) == 0:
                    order = rng.sample(variants, len(variants))
                else:
                    order = order[1:] + order[:1]
                for pos, label in enumerate(order):
                    p = procs[label]
                    print('go', file=p.stdin, flush=True)
                    n, value, size, digest = p.stdout.readline().split()
                    if hashes.setdefault(case, digest) != digest:
                        raise ValueError((case, label))
                    if int(j) >= -1:
                        out.writerow([cpu, case, j, pos, label, n, value, size])
            if any(p.wait() for p in procs.values()):
                raise RuntimeError('worker failed')
        finally:
            for p in procs.values():
                if p.poll() is None:
                    p.kill()
                p.wait()


def summarize(path):
    with open(path) as fp:
        rows = list(csv.DictReader(fp))
    out = csv.writer(sys.stdout, lineterminator='\n')
    refs = variants[:4] if tag_run else variants[:3]
    out.writerow(['case', 'variant', 'ns', 'calls', 'bytes'] +
                 [col for k in refs for col in ('vs_' + k, 'low', 'high')])
    for case in dict.fromkeys(r['case'] for r in rows):
        group = [r for r in rows if r['case'] == case]
        t = {(r['variant'], int(r['cpu']), int(r['round'])): int(r['ns_or_calls']) / int(r['n'])
             for r in group}
        if len(t) != len(variants) * len(cpus) * (rounds + 1):
            raise ValueError(case)
        for label in variants:
            values = [round(median(v for (k, c, i), v in t.items() if k == label and i >= 0), 1)]
            values += [round(median(int(r[f])/int(r['n']) for r in group
                       if r['variant'] == label and r['round'] == '-1'), 3) for f in ('ns_or_calls', 'bytes')]
            for other in refs:
                ratios = [median(t[other, c, i]/t[label, c, i] for i in range(rounds)) for c in cpus]
                values.extend(round(fn(ratios), 3) for fn in (median, min, max))
            out.writerow([case, label, *values])


if __name__ == '__main__':
    if sys.argv[1] == 'worker':
        worker(sys.argv[2])
    elif len(sys.argv) == 2:
        summarize(sys.argv[1])
    else:
        run(sys.argv[1:])
