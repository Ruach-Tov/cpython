"""Rotate fresh processes. Include open, reproof, execution and durable close."""
import csv
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
from time import perf_counter_ns as clock


def run(module, case, mode):
    from persistent_plan import Session
    import tier_plan
    if case == 'residual':
        from tier_holdouts import held
        _, src, fields, rows, _ = list(held())[3]
    else:
        from egraph_cases import fixtures
        _, src, fields, rows, _ = next(fixtures(False))
        rows *= int(case) // len(rows)
    reports = []
    start = clock()
    if mode == 'ordinary':
        result = tier_plan.batch(src, fields, rows, report=reports)
    else:
        with Session(module, src, fields) as s:
            result = s.batch(rows, report=reports)
        assert s.status == 'rwc'
    elapsed = clock() - start
    if mode == 'reuse':
        assert s.hits == 1
    if mode == 'cold':
        assert s.searches == (case != '1024')
    # Warm calls amortize the open/close over a single session.
    with Session(module, src, fields) as session:
        assert session.batch(rows) == result
        times = []
        for _ in range(5):
            start = clock()
            out = session.batch(rows)
            times.append(clock() - start)
            assert out == result
    direct = tier_plan.graph.compile_numeric(src, policy='exact')
    assert result == list(map(direct, rows))
    print(elapsed, statistics.median(times), reports[0].tier)


def bench():
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['case', 'trial', 'mode', 'batch_ns', 'warm_ns', 'tier'])
    with tempfile.TemporaryDirectory() as d:
        from persistent_plan import Session
        from egraph_cases import fixtures
        for case in ('residual', '1024', '262144'):
            shared = Path(d) / (case + '.py')
            shared.touch()
            if case == '1024':
                _, src, fields, rows, _ = next(fixtures(False))
                with Session(shared, src, fields) as s:
                    for _ in range(177):
                        s.batch(rows * 2)
            else:
                subprocess.check_output([sys.executable, __file__, str(shared),
                                         case, 'cold'])
            modes = ['ordinary', 'cold', 'reuse']
            for i in range(9):
                for mode in modes:
                    module = shared
                    if mode == 'cold':
                        module = Path(d) / f'{case}_{i}.py'
                        module.touch()
                    result = subprocess.check_output(
                        [sys.executable, __file__, str(module), case, mode],
                        text=True, env=dict(os.environ, PYTHONHASHSEED=str(i)))
                    writer.writerow([case, i, mode, *result.split()])
                    sys.stdout.flush()
                modes = modes[1:] + modes[:1]


if __name__ == '__main__':
    if len(sys.argv) > 1:
        run(*sys.argv[1:])
    else:
        bench()
