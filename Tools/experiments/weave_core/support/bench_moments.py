"""Time ordinary functions in main scripts, checking every result."""
import csv
import hashlib
import json
from pathlib import Path
from random import Random
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import moment_cases
import triangle_cases


def launch(script, mode):
    flags = [] if mode == 'plain' else ['-X', 'weave=' + mode]
    start = perf_counter_ns()
    proc = subprocess.run([sys.executable, '-I', *flags, script],
                          check=True, text=True, capture_output=True)
    return proc, perf_counter_ns() - start


def run(folder, cases=moment_cases):
    triangle = cases is triangle_cases
    stem = "triangles" if triangle else "moments"
    source = Path(cases.__file__).read_bytes()
    frozen = json.loads(Path(cases.__file__).with_suffix('.json').read_text())
    assert hashlib.sha256(source).hexdigest() == frozen['digest']
    script = folder / 'main.py'
    base = source.decode().split("if __name__")[0]
    body = """
import time
for fn in DEVELOP + HELD + CONTROLS:
    for n in SIZES:
        print(fn.__name__, n, repr(fn(inputs(fn, n))))
"""
    expected = ''.join(f'{name} {n} {value!r}\n'
                       for name, values in frozen['results'].items()
                       for n, value in zip(cases.SIZES, values))
    script.write_text(base + body)
    for mode in ('plain', 'on', 'explain'):
        proc, _ = launch(script, mode)
        assert proc.stdout == expected, mode
        if mode == 'explain':
            assert proc.stderr.count('reduced |') == 28
            assert 'exact integers required' in proc.stderr
            if triangle:
                assert proc.stderr.count('running prefix sums') == 12
                assert proc.stderr.count('rounded  original Python | exact integers required') == 4
                assert proc.stderr.count('power sums and one integer check') == 16
            else:
                assert 'combine symmetric terms -> 0' in proc.stderr
        else:
            assert not proc.stderr
    print('44 answers verified in all three modes', flush=True)
    rng = Random(1801)
    with open(stem + '.csv', 'w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['case', 'n', 'pair', 'plain_ns', 'on_ns'])
        for fn in cases.DEVELOP + cases.HELD:
            script.write_text(base + f"""
import time, sys
fn = {fn.__name__}
for n, expected in zip(SIZES, {frozen['results'][fn.__name__]!r}):
    xs = inputs(fn, n)
    # Trigger compilation once before measuring steady state.
    assert fn(inputs(fn, 256)) == {fn(cases.inputs(fn, 256))!r}
    if 'weave' in sys._xoptions:
        assert 'plan' in globals()[f'_@weave:{{fn.__code__.co_firstlineno}}'].__self__
    loops = 100 if 'weave' in sys._xoptions else max(1, 32768 // (n*n))
    for i in range(3):
        start = time.perf_counter_ns()
        for j in range(loops):
            result = fn(xs)
        elapsed = time.perf_counter_ns() - start
        assert result == expected
        print(n, elapsed / loops)
""")
            samples = {n: [] for n in cases.SIZES}
            for batch in range(3):
                order = ['plain','on']
                rng.shuffle(order)
                rows = {}
                for mode in order:
                    proc, _ = launch(script, mode)
                    rows[mode] = [line.split() for line in proc.stdout.splitlines()]
                for (n, a), (m, b) in zip(rows['plain'], rows['on'], strict=True):
                    assert n == m
                    samples[int(n)].append((float(a),float(b)))
                    writer.writerow([fn.__name__,n,len(samples[int(n)]),a,b])
            for n, pairs in samples.items():
                a,b = map(median, zip(*pairs))
                print(fn.__name__,n,round(a/1000,2),round(b/1000,2),round(a/b,2),flush=True)

    with open(stem + '_startup.csv', 'w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['n','pair','plain_ns','on_ns'])
        for n in (32,128,256,512,1024):
            xs = cases.inputs(cases.dispersion, n)
            script.write_text(base.split('def exposure')[0] +
                              f'assert dispersion({xs}) == {cases.dispersion(xs)}\n')
            pairs = []
            for i in range(16):
                order = ['plain','on']
                rng.shuffle(order)
                times = {}
                for mode in order:
                    proc, times[mode] = launch(script, mode)
                    assert not proc.stdout and not proc.stderr
                if i:
                    pairs.append((times['plain'],times['on']))
                    writer.writerow([n,i,*pairs[-1]])
            a,b = map(median,zip(*pairs))
            print('startup',n,round(a/1e6,2),round(b/1e6,2),sum(a>b for a,b in pairs))


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        if sys.argv[1:] == ['--triangles']:
            run(Path(folder), triangle_cases)
        elif len(sys.argv) == 1:
            run(Path(folder))
        else:
            sys.exit('usage: bench_moments.py [--triangles]')
