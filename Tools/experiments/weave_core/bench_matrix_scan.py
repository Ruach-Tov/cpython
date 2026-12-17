"""Complete histories, balanced orders, one CPU where available."""
import csv
from itertools import permutations
import os
from statistics import median, quantiles
import sys
from time import perf_counter_ns

from freeze_loops import reference
from loop_cases import cases, fibonacci, pid
from matrix_scan import recognize


def bench():
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(('case', 'trial', 'original', 'inspect', 'bound', 'tree'))
    for _, fn, args in cases():
        if fn not in (fibonacci, pid):
            continue
        expected = reference(fn, args)
        run, data, plan = recognize(fn, args)

        def inspect_each():
            fresh, values, _ = recognize(fn, args)
            return fresh(values)

        modes = (lambda: fn(*args), inspect_each, lambda: run(data),
                 lambda: plan.prefixes(data))
        times = []
        for trial, order in enumerate(list(permutations(range(4))) * 3, -24):
            row = [0]*4
            for i in order:
                f = modes[i]
                start = perf_counter_ns()
                result = f()
                row[i] = perf_counter_ns() - start
                assert result == expected
            if trial >= 0:
                times.append(row)
                out.writerow((fn.__name__, trial, *row))
        print(fn.__name__, [median(v)/1000 for v in zip(*times)], file=sys.stderr)
        for i in range(1, 4):
            print(quantiles([v[0]/v[i] for v in times]), file=sys.stderr)


if __name__ == '__main__':
    bench()
