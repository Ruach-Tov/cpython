"""Wall time including process startup, plus bound steady-state timings."""
import sys


def printer(mode):
    from graph_consumers import payment, principal, rate, schedule
    expression = 'float(p)-(float(m)-float(p)*float(r))'
    if mode == 'graph':
        from expression_graph import compile_numeric
        plan = compile_numeric(expression, policy='exact')
        return lambda: schedule(plan)
    if mode == 'decimal':
        return lambda: schedule(None)
    from recurrence import bind, _affine_scan
    assert _affine_scan is not None
    scan = bind(expression, 'p', dict(m=str(payment), r=str(rate)))
    start, amount = scan.ticks(str(principal)), scan.ticks(str(payment))
    # Each column selects prior balance, closing balance and constant ticks.
    charge = (11, -1, 1, amount)
    body = ((11, 0, 0, amount), charge, (11, 1, -1, 0), (12, 0, 1, 0))
    last = ((11, 0, 1, amount), charge, (11, 1, 0, 0), (12, 0, 0, 0))
    header = 'month     payment    interest   principal      balance\n'
    return lambda: header + scan.render(start, 360, body, last=last, index_width=5)


def bench():
    import csv
    import os
    from itertools import permutations
    from time import perf_counter_ns
    import subprocess
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    modes = ['graph', 'scan', 'decimal']
    order = list(permutations(modes))
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['scope', 'trial', 'mode', 'ns'])
    functions = {m: printer(m) for m in modes}
    expected = functions['decimal']()
    assert all(fn() == expected for fn in functions.values())
    for scope in ('warm', 'fresh'):
        for i in range(-1, 36):
            for mode in order[i % len(order)]:
                if scope == 'fresh':
                    env = dict(os.environ, PYTHONHASHSEED=str(i + 2))
                    start = perf_counter_ns()
                    data = subprocess.check_output([sys.executable, __file__, mode], env=env)
                    elapsed = perf_counter_ns() - start
                    assert data == (expected + '\n').encode()
                else:
                    fn = functions[mode]
                    start = perf_counter_ns()
                    for _ in range(25):
                        out = fn()
                    elapsed = (perf_counter_ns() - start) / 25
                    assert out == expected
                if i >= 0:
                    writer.writerow([scope, i, mode, round(elapsed)])


if __name__ == '__main__':
    if len(sys.argv) == 1:
        bench()
    else:
        print(printer(sys.argv[1])())
