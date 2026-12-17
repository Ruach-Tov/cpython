"""Run with a directory containing the three original modules from c39e209."""
import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter_ns as now


def fixture(case):
    if case == 'residual':
        from tier_holdouts import held
        return list(held())[3][1:4]
    from egraph_cases import fixtures
    source, fields, rows = next(fixtures(False))[1:4]
    return source, fields, rows * (int(case) // len(rows))


def worker(old, module, case, mode):
    if mode == 'before':
        sys.path.insert(0, old)
    import persistent_plan as store
    import tier_plan as tier
    src, fields, rows = fixture(case)
    parts = {}
    if mode == 'ordinary':
        start = now()
        results = tier.batch(src, fields, rows)
        elapsed = now() - start
    else:
        class Measured(store.Session):
            def _open(self):
                t = now()
                super()._open()
                parts['open'] = now() - t

            def _restore(self):
                t = now()
                fn = super()._restore()
                parts['proof'] = now() - t
                return fn

        start = now()
        with Measured(module, src, fields) as s:
            init = now()
            results = s.batch(rows)
            stop = now()
        end = now()
        elapsed = end - start
        assert s.hits == 1 and s.searches == 0
        parts['setup'] = init - start - parts['open']
        parts['execution'] = stop - init - parts['proof']
        parts['close'] = end - stop
    assert results == list(map(tier.graph.compile_numeric(src, policy='exact'), rows))
    print(elapsed, *(parts.get(k, 0) for k in
                     ('setup', 'open', 'proof', 'execution', 'close')))


def run(old):
    from persistent_plan import Session
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('case trial mode total setup open proof execution close'.split())
    with tempfile.TemporaryDirectory() as tmp:
        for case in ('residual', '1024', '262144'):
            module = Path(tmp) / (case + '.py')
            module.touch()
            src, fields, rows = fixture(case)
            with Session(module, src, fields) as session:
                for _ in range(177 if case == '1024' else 1):
                    session.batch(rows)
                assert session.searches == 1
            modes = ['before', 'after', 'ordinary']
            for i in range(12):
                for mode in modes:
                    result = subprocess.check_output(
                        [sys.executable, __file__, old, str(module), case, mode],
                        env=dict(os.environ, PYTHONHASHSEED=str(i)), text=True)
                    writer.writerow([case, i, mode, *result.split()])
                    sys.stdout.flush()
                modes = modes[1:] + modes[:1]


if __name__ == '__main__':
    if len(sys.argv) == 2:
        run(sys.argv[1])
    else:
        worker(*sys.argv[1:])
