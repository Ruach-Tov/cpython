"""Warm, pinned baselines with complete result lists and untimed oracles."""
import csv
import os
import sys
from time import perf_counter_ns
from loop_cases import cases
from freeze_loops import reference

if hasattr(os, 'sched_getaffinity'):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
jobs = list(cases())
expected = {fn: reference(fn, args) for _, fn, args in jobs}
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['case', 'trial', 'ns_per_call'])
for i in range(-1, 10):
    for _, fn, args in jobs:
        start = perf_counter_ns()
        for _ in range(5):
            result = fn(*args)
        elapsed = perf_counter_ns() - start
        assert result == expected[fn]
        if i >= 0:
            writer.writerow([fn.__name__, i, elapsed // 5])
    jobs = jobs[1:] + jobs[:1]
