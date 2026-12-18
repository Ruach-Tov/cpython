"""Compare main-script execution, including growth, validation and output."""
import csv
import json
from pathlib import Path
import random
from statistics import median
from tempfile import TemporaryDirectory

from bench_moments import launch
import window_cases as cases


def run(script):
    path = Path(cases.__file__)
    frozen = json.loads(path.with_suffix('.json').read_text())
    assert cases.digest(path.read_bytes()) == frozen['source']
    base = path.read_text().split("if __name__")[0]
    script.write_text(base + """
for fn in DEVELOP + HELD + CONTROLS:
    for w in WIDTHS:
        print(digest(fn(inputs(fn), w)))
""")
    answers = ''.join(v+'\n' for row in frozen['results'].values() for v in row)
    for mode in ('plain', 'on', 'explain'):
        proc, _ = launch(script, mode)
        assert proc.stdout == answers
        if mode == 'explain':
            assert proc.stderr.count('reduced |') == 30
            assert proc.stderr.count('exact integer samples required') == 5
        else:
            assert not proc.stderr
    print('72 outputs matched in all three modes', flush=True)

    rng = random.Random(197)
    script.write_text(base + """
from time import perf_counter_ns, process_time_ns
import sys
for fn in DEVELOP + HELD:
    xs = inputs(fn)
    fn(xs, 256)
    if 'weave' in sys._xoptions:
        assert 'plan' in globals()[f'_@weave:{fn.__code__.co_firstlineno}'].__self__
    for w in WIDTHS:
        count = 100 if w == N else 10 if w <= 64 or 'weave' in sys._xoptions else 1
        cpu = process_time_ns()
        start = perf_counter_ns()
        for _ in range(count):
            values = fn(xs, w)
            del values
        elapsed = perf_counter_ns() - start
        cpu = process_time_ns() - cpu
        print(fn.__name__, w, elapsed/count, cpu/count, digest(fn(xs, w)))
""")
    samples = {}
    with open('windows.csv', 'w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['case','width','pair','plain_ns','on_ns','plain_cpu_ns','on_cpu_ns'])
        for pair in range(1, 8):
            rows = {}
            for mode in rng.sample(['plain', 'on'], 2):
                proc, _ = launch(script, mode)
                assert not proc.stderr
                rows[mode] = {}
                for line in proc.stdout.splitlines():
                    name, width, t, cpu, output = line.split()
                    w = int(width)
                    assert output == frozen['results'][name][cases.WIDTHS.index(w)]
                    rows[mode][name,w] = float(t), float(cpu)
                assert len(rows[mode]) == 48
            for key, (a, ca) in rows['plain'].items():
                b, cb = rows['on'][key]
                samples.setdefault(key, []).append((a,b))
                writer.writerow([*key,pair,a,b,ca,cb])
        for key, pairs in samples.items():
            a,b = map(median,zip(*pairs))
            print(*key,round(a/1e6,4),round(b/1e6,4),round(a/b,2),flush=True)

    with open('windows_startup.csv', 'w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['width','pair','plain_ns','on_ns'])
        for w in (4,64,256,1024,4096,8192):
            script.write_text(base.split('def forward')[0] +
                              'xs = [((k*103+k*k*17)%65536)-32768 for k in range(8192)]\n'
                              f'out = lowpass(xs, {w})\nassert len(out) == {8193-w}\n')
            pairs = []
            for pair in range(12):
                times = {}
                for mode in rng.sample(['plain','on'], 2):
                    proc, times[mode] = launch(script, mode)
                    assert not proc.stdout and not proc.stderr
                if pair:
                    pairs.append((times['plain'],times['on']))
                    writer.writerow([w,pair,*pairs[-1]])
            a,b = map(median,zip(*pairs))
            print('fresh',w,round(a/1e6,2),round(b/1e6,2),sum(a>b for a,b in pairs))


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        run(Path(folder)/'main.py')
