"""Steady state in the same experimental interpreter and JSON extension."""
import csv
import json
import os
from pathlib import Path
import random
from statistics import median
import sys
from time import process_time_ns
import tracemalloc

from pipeline import compile_source

f = compile_source(Path('project.py').read_text())
jobs = [f.__wrapped__, f]
rng = random.Random(732)
out = csv.writer(sys.stdout, lineterminator='\n').writerow
out(['width', 'pct', 'escaped', 'cpu', 'round', 'ordinary_ns', 'weave_ns'])
for width in (4, 40):
    for pct in (10, 100):
        for escaped in (False, True):
            extra = {'unused%d'%j: 'field value' for j in range(width-4)}
            doc = json.dumps([dict(active=i%10 < pct//10,
                                   name=('A"🍎' if escaped else 'Ada')+str(i),
                                   price=i-250, qty=10, **extra) for i in range(500)])
            expected = jobs[0](doc)
            assert f.native(doc) == expected
            peaks = []
            for job in jobs:
                tracemalloc.start()
                result = job(doc)
                peaks.append(tracemalloc.get_traced_memory()[1])
                tracemalloc.stop()
                assert result == expected
            ratios = []
            for cpu in range(1, 6):
                os.sched_setaffinity(0, {cpu})
                group = []
                for i in range(16):
                    times = [0, 0]
                    for k in rng.sample(range(2), 2):
                        start = process_time_ns()
                        result = jobs[k](doc)
                        times[k] = process_time_ns()-start
                        assert result == expected
                    out([width, pct, int(escaped), cpu, i, *times])
                    group.append(times[0]/times[1])
                ratios.append(median(group))
            print(width, pct, int(escaped), *[round(fn(ratios), 3)
                  for fn in (median, min, max)], *peaks, file=sys.stderr)
