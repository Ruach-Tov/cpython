"""Separate setup and peak allocation runs. Execute with the pipeline interpreter."""
import csv
import gc
import json
from statistics import median
import sys
from time import process_time_ns
import tracemalloc

from binding import switch
from bench import cases
from connect import compile_query

switch(True)
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['case', 'setup_ns', 'v5_peak', 'bridge_peak', 'result_bytes'])


def peak(fn, rows):
    gc.collect()
    tracemalloc.start()
    try:
        value = fn(rows)
        high = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return high, value


for name, field, rows in cases():
    source = "json.dumps([f'" + field + "' for s in rows])"
    f = compile_query(source)
    expected = f.original(rows)
    assert f(rows) == expected
    samples = []
    for _ in range(21):
        start = process_time_ns()
        candidate = compile_query(source)
        samples.append(process_time_ns() - start)
        del candidate
    peaks = []
    for fn in (f.original, f):
        values = []
        for _ in range(3):
            high, result = peak(fn, rows)
            assert result == expected
            values.append(high)
        peaks.append(median(values))
    out.writerow([name, median(samples), *peaks, sys.getsizeof(expected)])
