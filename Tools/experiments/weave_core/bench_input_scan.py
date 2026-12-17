"""Time complete result lists with and without source inspection."""
import csv
from fractions import Fraction
from itertools import permutations
import os
import sys
from time import perf_counter_ns
from freeze_loops import reference
from loop_cases import cases, moving_average
from inspect_loops import analyze


def bench():
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    args = next(args for _, fn, args in cases() if fn is moving_average)
    start, data, weight = args
    assert weight == Fraction(1, 8)
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(('length', 'trial', 'mode', 'ns'))
    for length in (8, 64, 512, 4096):
        samples = (data * 8)[:length]
        inputs = start, samples, weight
        expected = reference(moving_average, inputs)
        plan, _, _ = analyze(moving_average, inputs)

        def inspect_each():
            scan, initial, values = analyze(moving_average, inputs)
            return list(scan.states(initial, values))

        modes = dict(original=lambda: moving_average(*inputs),
                     inspect=inspect_each,
                     bound=lambda: list(plan.states(start, samples)))
        orders = list(permutations(modes))
        for trial in range(-1, 30):
            for mode in orders[trial % len(orders)]:
                f = modes[mode]
                t = perf_counter_ns()
                result = f()
                elapsed = perf_counter_ns() - t
                assert result == expected
                if trial >= 0:
                    out.writerow((length, trial, mode, elapsed))


if __name__ == '__main__':
    bench()
