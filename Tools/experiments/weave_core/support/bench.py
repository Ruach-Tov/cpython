"""Paired timings. Matrix generation and checking are outside timed regions."""
import csv
import inspect
import platform
import sys
from statistics import median
from timeit import Timer

import workloads as w
from compiler import compile_source


def timer(fn):
    t = Timer(fn)
    t.timeit(1)
    count = max(1, min(1000, int(.003 / max(1e-9, t.timeit(1)))))
    return lambda: t.timeit(count) * 1e6 / count


def bench():
    print(platform.python_version(), platform.machine())
    with open('pairs.csv', 'w') as stream:
        out = csv.writer(stream)
        out.writerow(['case', 'n', 'pair', 'source_us', 'plan_us', 'compile_us'])
        for f in w.DEVELOP + w.HELD + w.CONTROL:
            source = inspect.getsource(f)
            g = compile_source(source, automatic=False)
            build = timer(lambda: compile_source(source, automatic=False))
            for n in (4, 6, 8):
                a = w.matrix(n, 111)
                assert f(a) == g(a)
                plain = timer(lambda: f(a))
                fast = timer(lambda: g(a))
                rows = []
                for i in range(7):
                    if i % 2:
                        y, x = fast(), plain()
                    else:
                        x, y = plain(), fast()
                    z = build()
                    out.writerow([f.__name__, n, i, x, y, z])
                    rows.append((x, y, z, x/y, x/(y+z)))
                print(f.__name__, n, *(round(median(col), 3) for col in zip(*rows)),
                      'range', *(round(op(r[3] for r in rows), 3) for op in (min,max)),
                      flush=True)
    for f in (w.mean, w.variance):
        g = compile_source(inspect.getsource(f), automatic=False)
        for n in (16, 32, 64, 128):
            a = w.matrix(n, 111)
            t = timer(lambda: g(a))
            print(f.__name__, n, 'plan_us', round(median(t() for _ in range(7)), 2))


if __name__ == '__main__':
    bench()
