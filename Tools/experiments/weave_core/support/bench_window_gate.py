"""Alternate guarded and plain copies of identical functions in one process."""
import csv
from pathlib import Path
from random import Random
from statistics import median
import sys
from time import process_time_ns

import window_cases as cases


def lowpass(xs, w):
    return [sum(xs[i-w:i])/w for i in range(w, len(xs)+1)]


def history(data, length):
    out = []
    for stop in range(length, len(data)):
        out.append(sum(data[stop-length:stop]))
    return out


if __name__ == '__main__':
    assert sys._xoptions.get('weave') == 'on'
    rng = Random(528)
    with Path('window_gate.csv').open('w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['case','width','pair','plain_cpu_ns','guarded_cpu_ns'])
        for fn in (lowpass, history):
            xs = cases.inputs(fn)
            plain = getattr(cases, fn.__name__)
            assert fn(xs, 256) == plain(xs, 256)
            assert 'plan' in globals()[f'_@weave:{fn.__code__.co_firstlineno}'].__self__
            for w in (1, 4, 8192):
                assert fn(xs, w) == plain(xs, w)
                count = 5000 if fn is history and w == 8192 else 25 if w == 8192 else 2
                ratios = []
                diffs = []
                for pair in range(31):
                    times = {}
                    for call in rng.sample([plain, fn], 2):
                        start = process_time_ns()
                        for _ in range(count):
                            call(xs, w)
                        times[call] = (process_time_ns()-start)/count
                    writer.writerow([fn.__name__, w, pair, times[plain], times[fn]])
                    ratios.append(times[plain]/times[fn])
                    diffs.append(times[fn]-times[plain])
                print(fn.__name__, w, round(median(ratios),3), round(median(diffs),1))
