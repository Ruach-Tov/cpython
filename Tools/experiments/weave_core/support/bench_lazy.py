"""Randomized fresh launches. Optional second argument supplies the old Lib."""
import csv
import os
from pathlib import Path
from random import Random
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from bench_gate import cases


def programs():
    for name, source in cases():
        if name in ('unrelated', 'definition', 'accountant4', 'accountant8'):
            yield name, source
    source = Path(__file__).with_name('accountant.py').read_text().split('    print(')[0]
    for n in (5, 6, 7):
        yield f'accountant{n}', (source.replace('range(8)', f'range({n})')
                                 + f'    assert expected_cost(costs) == {100*n+n*n-1}\n')


def run(path, out, previous, old_lib):
    rng = Random(4089)
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(['case', 'pair', 'plain_ns', 'eager_ns', 'lazy_ns'])
    modes = ['plain', 'eager', 'lazy']
    for case, source in programs():
        path.write_text(source)
        samples = []
        for i in range(32):
            rng.shuffle(modes)
            row = {}
            for mode in modes:
                flags = [] if mode == 'plain' else ['-X', 'weave=on']
                exe = previous if mode == 'eager' else sys.executable
                lib = old_lib if mode == 'eager' else Path(sys.executable).parent / 'Lib'
                env = dict(os.environ, PYTHONPATH=str(lib))
                start = perf_counter_ns()
                result = subprocess.run([exe, *flags, path], capture_output=True,
                                        check=True, env=env)
                row[mode] = (perf_counter_ns() - start) / 1e6
                assert not result.stdout and not result.stderr
            if i:
                times = row['plain'], row['eager'], row['lazy']
                writer.writerow([case, i, *(round(t * 1e6) for t in times)])
                samples.append(times)
        d = sorted(l - p for p, e, l in samples)
        print(case, *(round(x, 3) for x in (*map(median, zip(*samples)),
                                            median(d), d[9], d[-10])),
              'wins vs eager', sum(l < e for p, e, l in samples), flush=True)


if __name__ == '__main__':
    with TemporaryDirectory() as folder, open('lazy.csv', 'w', newline='') as out:
        run(Path(folder) / 'main.py', out, *sys.argv[1:])
