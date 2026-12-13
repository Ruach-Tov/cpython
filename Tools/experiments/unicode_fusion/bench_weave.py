"""Paired measurements of template binding using captured, changing inputs."""
import csv
import random
import sys
from time import process_time_ns

import weave
from _common import cave_prompt
from bench_format_fields import capture


def main(seed):
    pairs = capture()
    fmt = '[turn {:03d} | room {:03d}] >>> '
    plan = weave.compile(fmt)
    mixed = '{} | {:03d} | {:.2f}'
    report = weave.compile(mixed)
    records = [(('Cave', '猫', '🐈')[r % 3], t, r / 7) for t, r in pairs]
    jobs = []
    for sink, rows, cases in [
        ('str', pairs, {
            'fstring': lambda t, r: f'[turn {t:03d} | room {r:03d}] >>> ',
            'format': lambda t, r: fmt.format(t, r),
            'native': lambda t, r: cave_prompt(False, t, r),
            'plan': lambda t, r: plan.render(t, r),
        }),
        ('utf8', pairs, {
            'fstring': lambda t, r: f'[turn {t:03d} | room {r:03d}] >>> '.encode(),
            'format': lambda t, r: fmt.format(t, r).encode(),
            'native': lambda t, r: cave_prompt(True, t, r),
            'plan': lambda t, r: plan.render_utf8(t, r),
        }),
        ('mixed', records, {
            'fstring': lambda s, t, r: f'{s} | {t:03d} | {r:.2f}',
            'format': lambda s, t, r: mixed.format(s, t, r),
            'plan': lambda s, t, r: report.render(s, t, r),
        }),
    ]:
        for label, fn in cases.items():
            for row in rows:
                if fn(*row) != cases['fstring'](*row):
                    raise AssertionError((sink, label, row))
            jobs.append((sink, label, fn, rows))
    rng = random.Random(seed)
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['round', 'sink', 'case', 'ns'])
    jobs.extend([('build', 'prompt', fmt, None), ('build', 'mixed', mixed, None)])
    for i in range(15):
        rng.shuffle(jobs)
        for sink, label, fn, rows in jobs:
            start = process_time_ns()
            if rows is None:
                count = 2000
                for _ in range(count):
                    weave.compile(fn)
            elif sink == 'mixed':
                count = len(rows) * 16
                for _ in range(16):
                    for s, t, r in rows:
                        fn(s, t, r)
            else:
                count = len(rows) * 32
                for _ in range(32):
                    for t, r in rows:
                        fn(t, r)
            elapsed = process_time_ns() - start
            out.writerow([i, sink, label, round(elapsed / count, 3)])


if __name__ == '__main__':
    main(int(sys.argv[1]))
