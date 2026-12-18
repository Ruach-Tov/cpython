"""Fresh process cost of quiet Weave, with diagnostics and profiling off."""
import csv
from pathlib import Path
from random import Random
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns


def cases():
    yield 'empty', 'pass'
    yield 'unrelated', 'def total(a):\n    return sum(a)\nassert total([1, 2]) == 3'
    yield 'many', ''.join(f'def f{i}(x):\n    return x + {i}\n' for i in range(1000))
    yield 'loop', """def total(a):
    n = len(a)
    result = 0
    for i in range(n):
        result += a[i]
    return result
assert total([1,2]) == 3
"""
    script = Path(__file__).with_name('accountant.py').read_text()
    yield 'definition', script.split('if __name__')[0]
    for n in (4, 8):
        s = script.split('    print(')[0].replace('range(8)', f'range({n})')
        yield f'accountant{n}', s + f'    assert expected_cost(costs) == {100*n + n*n - 1}\n'


def run(directory, output):
    rounds = 61
    path = directory / 'main.py'
    rng = Random(4871)
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(['case', 'pair', 'first', 'plain_ns', 'on_ns'])
    for name, source in cases():
        path.write_text(source, encoding='utf-8')
        samples = []
        for i in range(rounds + 1):
            first = rng.randrange(2)
            times = {}
            for enabled in (first, 1 - first):
                flags = ['-X', 'weave=on'] if enabled else []
                start = perf_counter_ns()
                p = subprocess.run([sys.executable, *flags, path], capture_output=True,
                                   check=True)
                times[enabled] = perf_counter_ns() - start
                assert not p.stdout and not p.stderr
            if i:
                writer.writerow([name, i, ('plain', 'on')[first], times[0], times[1]])
                samples.append((times[0], times[1]))
        diffs = sorted(b - a for a, b in samples)
        # Central sign-test interval for the median of 61 paired differences.
        print(name, *(round(x / 1e6, 3) for x in
                      (*map(median, zip(*samples)), median(diffs), diffs[22], diffs[-23])),
              flush=True)


if __name__ == '__main__':
    with TemporaryDirectory() as folder, open('gate.csv', 'w', newline='') as out:
        run(Path(folder), out)
