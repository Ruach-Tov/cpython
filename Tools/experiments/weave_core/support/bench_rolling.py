"""Same development interpreter, isolated main scripts, randomized mode order."""
import csv
import json
from pathlib import Path
import random
from statistics import median
from tempfile import TemporaryDirectory

from bench_moments import launch
import rolling_cases as cases


def run(script):
    path = Path(cases.__file__)
    frozen = json.loads(path.with_suffix('.json').read_text())
    assert cases.digest(path.read_bytes()) == frozen['source']
    base = path.read_text().split('if __name__')[0]
    script.write_text(base + """
for fn in DEVELOP + HELD + CONTROLS:
    for w in WIDTHS:
        print(digest(fn(*inputs(fn), w)))
""")
    answers = ''.join(v+'\n' for row in frozen['results'].values() for v in row)
    for mode in ('plain', 'on', 'explain'):
        proc, _ = launch(script, mode)
        assert proc.stdout == answers
        if mode == 'explain':
            assert proc.stderr.count('reduced |') == 24, proc.stderr
            assert proc.stderr.count('exact integer samples required') == 4
        else:
            assert not proc.stderr
    print('45 outputs matched in all three modes', flush=True)

    rng = random.Random(902)
    script.write_text(base + """
from time import perf_counter_ns, process_time_ns
import sys
for fn in DEVELOP + HELD:
    data = inputs(fn)
    fn(*data, 1024)
    if 'weave' in sys._xoptions:
        assert 'plan' in globals()[f'_@weave:{fn.__code__.co_firstlineno}'].__self__
    for w in WIDTHS:
        count = 5 if w == 4 or 'weave' in sys._xoptions else 1
        cpu = process_time_ns()
        start = perf_counter_ns()
        for _ in range(count):
            fn(*data, w)
        wall = perf_counter_ns() - start
        cpu = process_time_ns() - cpu
        print(fn.__name__, w, wall/count, cpu/count, digest(fn(*data, w)))
""")
    samples = {}
    with open('rolling.csv', 'w', newline='') as f:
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
                assert len(rows[mode]) == 30
            for key, (a, ca) in rows['plain'].items():
                b, cb = rows['on'][key]
                samples.setdefault(key, []).append((a,b,ca,cb))
                writer.writerow([*key,pair,a,b,ca,cb])
        for key, pairs in samples.items():
            a,b,c,d = map(median,zip(*pairs))
            ratios = [x/y for x,y,_,_ in pairs]
            print(*key,*(round(z,3) for z in
                  (a/1e6,b/1e6,a/b,c/d,min(ratios),max(ratios))),flush=True)

    with open('rolling_startup.csv', 'w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['case','width','pair','plain_ns','on_ns'])
        for fn in (cases.variance, cases.covariance):
            for w in (16,64,256,1024):
                data = cases.inputs(fn)
                expected = fn(*data, w)
                script.write_text(base + f'out = {fn.__name__}(*inputs({fn.__name__}), {w})\n'
                                  f'assert (len(out),out[0],out[-1]) == '
                                  f'{(len(expected),expected[0],expected[-1])!r}\n')
                pairs = []
                for pair in range(10):
                    times = {}
                    for mode in rng.sample(['plain','on'], 2):
                        proc, times[mode] = launch(script, mode)
                        assert not proc.stdout and not proc.stderr
                    if pair:
                        pairs.append((times['plain'],times['on']))
                        writer.writerow([fn.__name__,w,pair,*pairs[-1]])
                a,b = map(median,zip(*pairs))
                print('fresh',fn.__name__,w,round(a/1e6,2),round(b/1e6,2),
                      sum(a>b for a,b in pairs),flush=True)


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        run(Path(folder)/'main.py')
