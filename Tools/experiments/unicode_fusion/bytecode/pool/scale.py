"""Run with the stock, relaxed, and pooled interpreters as arguments."""
import csv
import dis
import gc
import marshal
from pathlib import Path
import random
from statistics import median
import subprocess
import sys
from time import process_time_ns


def worker():
    gc.disable()
    for n in (1, 2, 4, 8, 16):
        for kind in ('repeat', 'distinct'):
            if n == 1 and kind == 'distinct':
                continue
            specs = ['03d' if kind == 'repeat' else '0%dd' % (3+i) for i in range(n)]
            source = "lambda x: f'" + ''.join('{x:' + s + '}' for s in specs) + "'"
            def build():
                return compile(source, '<scale>', 'eval')
            fn = eval(build())
            co = fn.__code__
            for x in (-1, 0, 7, 1234567, 2**80):
                if fn(x) != ''.join(format(x, spec) for spec in specs):
                    raise ValueError((x, specs))
            programs = {i.arg for i in dis.get_instructions(fn) if i.opname == 'WEAVE_FIELD'}
            print(n, kind, len(co.co_code), co.co_stacksize, len(marshal.dumps(co)),
                  len(programs), flush=True)
            for line in sys.stdin:
                if line.strip() == 'next':
                    break
                start = process_time_ns()
                for i in range(100):
                    build()
                compilation = (process_time_ns() - start) / 100
                start = process_time_ns()
                for i in range(10000):
                    fn(i)
                print(compilation, (process_time_ns() - start) / 10000, flush=True)


def run(exes):
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('cpu round variant n kind code stack marshal programs compile_ns render_ns'.split())
    for cpu in range(1, 6):
        rng = random.Random(cpu)
        workers = {k: subprocess.Popen(['taskset', '-c', str(cpu), exe, '-I', '-B',
                                       str(Path(__file__).resolve()), 'worker'],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
                   for k, exe in zip(('stock', 'relaxed', 'pooled'), exes, strict=True)}
        try:
            for _ in range(9):
                meta = {k: p.stdout.readline().split() for k, p in workers.items()}
                if any(len(m) != 6 for m in meta.values()):
                    raise RuntimeError(meta)
                for j in range(-1, 9):
                    for k in rng.sample(list(workers), 3):
                        p = workers[k]
                        print('run', file=p.stdin, flush=True)
                        times = p.stdout.readline().split()
                        if len(times) != 2:
                            raise RuntimeError(times)
                        if j >= 0:
                            out.writerow([cpu, j, k, *meta[k], *times])
                for p in workers.values():
                    print('next', file=p.stdin, flush=True)
            if any(p.wait() for p in workers.values()):
                raise RuntimeError('worker failed')
        finally:
            for p in workers.values():
                if p.poll() is None:
                    p.kill()
                p.wait()


def summarize(path):
    with open(path) as fp:
        rows = list(csv.DictReader(fp))
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['n', 'kind', 'metric', 'stock_ns', 'relaxed_ns', 'pooled_ns',
                  'relaxed_over_pooled', 'min', 'max'])
    for n, kind in sorted({(int(r['n']), r['kind']) for r in rows}):
        for metric in ('compile_ns', 'render_ns'):
            vals = {(r['variant'], r['cpu'], r['round']): float(r[metric])
                    for r in rows if int(r['n']) == n and r['kind'] == kind}
            times = [median(v for (k, c, j), v in vals.items() if k == name)
                     for name in ('stock', 'relaxed', 'pooled')]
            ratios = [median(vals['relaxed', str(c), str(j)] / vals['pooled', str(c), str(j)]
                             for j in range(9)) for c in range(1, 6)]
            out.writerow([n, kind, metric, *[round(t, 1) for t in times],
                          *[round(f(ratios), 3) for f in (median, min, max)]])


if __name__ == '__main__':
    if sys.argv[1] == 'worker':
        worker()
    elif len(sys.argv) == 2:
        summarize(sys.argv[1])
    else:
        run(sys.argv[1:])
