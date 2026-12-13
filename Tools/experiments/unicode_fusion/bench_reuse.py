"""Include parse, first call and destruction in each batch of N prompts."""
import csv
import random
import sys
from statistics import median
from time import process_time_ns

from bench_format_fields import capture
import weave

FMT = '[turn {:03d} | room {:03d}] >>> '


def run(rows, count, mode):
    start = process_time_ns()
    for _ in range(count):
        if mode == 'plan':
            p = weave.compile(FMT)
            for t, r in rows:
                p.render(t, r)
            del p
        elif mode == 'format':
            for t, r in rows:
                FMT.format(t, r)
        else:
            for t, r in rows:
                f'[turn {t:03d} | room {r:03d}] >>> '
    return (process_time_ns() - start) / count


def measure(seed):
    rng = random.Random(seed)
    inputs = capture()
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['round', 'uses', 'plan', 'format', 'fstring'])
    for i in range(11):
        for n in rng.sample([1, 4, 8, 16, 32], 5):
            rows = rng.sample(inputs, n)
            result = {m: run(rows, 512, m) for m in rng.sample(['plan', 'format', 'fstring'], 3)}
            out.writerow([i, n, *(round(result[m], 3) for m in ('plan', 'format', 'fstring'))])


def summary(paths):
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['uses', 'baseline', 'time_vs_plan', 'min', 'max'])
    for n in [1, 4, 8, 16, 32]:
        for mode in ['format', 'fstring']:
            ratios = []
            for path in paths:
                with open(path) as f:
                    paired = [float(r[mode])/float(r['plan']) for r in csv.DictReader(f)
                              if int(r['uses']) == n]
                if len(paired) != 11:
                    raise ValueError(path)
                ratios.append(median(paired))
            out.writerow([n, mode, *(round(fn(ratios), 3) for fn in (median, min, max))])


if __name__ == '__main__':
    if sys.argv[1] == 'summary':
        summary(sys.argv[2:])
    else:
        measure(int(sys.argv[1]))
