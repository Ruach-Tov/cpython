"""One feature export, two producers, two destinations. Inputs are prebuilt."""
import csv
import os
import random
from statistics import median
import sys
from time import process_time_ns
import tracemalloc

from reference import encode, ordinary, positional_export
from verify_output import features


def bench(positional=False):
    rng = random.Random(24)
    raw = csv.writer(sys.stdout, lineterminator='\n').writerow
    summary = csv.writer(sys.stderr, lineterminator='\n').writerow
    shape = ['source','destination','width','selected_pct','quoted']
    raw(shape + ['cpu','round','ordinary_ns','weave_ns'])
    summary(shape + ['speedup','min','max','ordinary_peak','weave_peak'])
    for width, pct, quoted in [(8, 100, False), (40, 10, False), (40, 100, True)]:
        extra = {'unused_%d'%n: '0.125432' for n in range(width-8)}
        rows = [dict(active=int(i%100 < pct), hold=0, id='ID-%06d'%i,
                     category='fruit, "apple"\n🍎' if quoted else 'fruit',
                     units=i%10, price=350+i, discount=i%5, target=i%2,
                     **extra) for i in range(1000)]
        for src in ('csv', 'json'):
            doc = encode(rows, list(rows[0]), src)
            for dst in ('csv','json'):
                if positional and (src, dst) != ("csv", "csv"):
                    continue
                f = features.bind(src, dst)
                expected = ordinary(doc, src, dst)
                assert f.native(doc) == expected == f.reference(doc)
                baseline = positional_export if positional else (lambda d: ordinary(d,src,dst))
                jobs = (baseline, f)
                peaks = []
                for job in jobs:
                    tracemalloc.start()
                    result = job(doc)
                    peaks.append(tracemalloc.get_traced_memory()[1])
                    tracemalloc.stop()
                    assert result == expected
                    del result
                key = [src, dst, width, pct, int(quoted)]
                ratios = []
                for cpu in range(1, 6):
                    os.sched_setaffinity(0, {cpu})
                    group = []
                    for i in range(16):
                        times = [0, 0]
                        for k in rng.sample(range(2), 2):
                            job = jobs[k]
                            start = process_time_ns()
                            result = job(doc)
                            times[k] = process_time_ns()-start
                            assert result == expected
                            del result
                        raw([*key, cpu, i, *times])
                        group.append(times[0]/times[1])
                    ratios.append(median(group))
                summary([*key, *[round(fn(ratios),3) for fn in (median,min,max)], *peaks])


if __name__ == '__main__':
    bench("--positional" in sys.argv)
