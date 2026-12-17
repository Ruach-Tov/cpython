"""Balanced trials. Report total elapsed ns and calls per batch."""
from itertools import permutations
from time import perf_counter_ns
import csv
import os
import sys

import final_cases as suite
from final_power import compile_final


def measure(out, label, n, expected, modes, repeats):
    for f in modes:
        assert f() == expected
    for trial, order in enumerate(list(permutations(range(len(modes)))) * repeats):
        times = [None]*len(modes)
        for i in order:
            f, number = modes[i], 1
            start = perf_counter_ns()
            result = f()
            dt = perf_counter_ns() - start
            assert result == expected
            if dt < 30000:
                number = min(500, 100000//max(1, dt))
                start = perf_counter_ns()
                for _ in range(number):
                    result = f()
                dt = perf_counter_ns() - start
                assert result == expected
            times[i] = dt, number
        out.writerow([label, n, trial, *(x for t in times for x in t)])


def bench(native=False):
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    out = csv.writer(sys.stdout, lineterminator='\n')
    names = ('original', 'serial', 'tree') if native else ('original', 'inspect', 'bound')
    out.writerow(['case', 'steps', 'trial', *(k+s for k in names for s in ('_ns', '_calls'))])
    if native:
        import loop_cases
        from matrix_scan import recognize
        from _prefix import scan
        for _, fn, args in loop_cases.cases():
            if fn not in (loop_cases.fibonacci, loop_cases.pid):
                continue
            _, data, plan = recognize(fn, args)
            expected = fn(*args)
            measure(out, fn.__name__, len(expected), expected,
                    (lambda: fn(*args), lambda: scan(plan.rows, plan.initial, data, False),
                     lambda: scan(plan.rows, plan.initial, data, True)), 5)
        return
    for fn in suite.kernels:
        plan = compile_final(fn)
        for n in (*suite.sizes[3:], 4095, 131071):
            measure(out, fn.__name__, n, fn(n),
                    (lambda: fn(n), lambda: compile_final(fn).power(n),
                     lambda: plan.power(n)), 2)


if __name__ == '__main__':
    bench('--native' in sys.argv)
