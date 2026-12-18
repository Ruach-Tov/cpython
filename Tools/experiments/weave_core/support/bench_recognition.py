"""Measure the trusted-source frontend and paired execution with the same inputs."""
import csv
import platform
import runpy
import sys
from statistics import median
from timeit import Timer

from compiler import compile_source
from recognition_cases import cases, reference, w


def sample(fn):
    timer = Timer(fn)
    count = max(1, min(100, int(.001 / max(1e-9, timer.timeit(1)))))
    return lambda: timer.timeit(count)*1e6/count


def bench(previous):
    print(platform.python_version(), platform.machine(), file=sys.stderr)
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('family variant old_path old_build_us new_build_us direct_us auto_us cold_us warm_ratio cold_ratio'.split())
    a = w.matrix(7, 2026)
    for family, j, source, positive in cases():
        if not positive:
            continue
        direct = reference(source)
        old = previous(source)
        new = compile_source(source)
        assert old(a) == new(a) == direct(a)
        assert new.trace not in (['direct'], ['original'])
        timers = [sample(f) for f in (lambda: previous(source), lambda: compile_source(source),
                                     lambda: direct(a), lambda: new(a),
                                     lambda: compile_source(source)(a))]
        rows = []
        for i in range(5):
            row = [0]*5
            for k in range(5):
                idx = (i+k) % 5
                row[idx] = timers[idx]()
            rows.append(row+[row[2]/row[3], row[2]/row[4]])
        out.writerow([family, j, 'original' if old.trace == ['original'] else 'reduced',
                      *(round(median(col), 3) for col in zip(*rows))])


if __name__ == '__main__':
    bench(runpy.run_path(sys.argv[1])['compile_source'])
