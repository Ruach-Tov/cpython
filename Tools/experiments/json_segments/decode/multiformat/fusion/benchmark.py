"""Compare direct parsing plus two NumPy passes with in-writer FMA."""
import csv
import os
import random
from statistics import median
import sys
from time import process_time_ns
import tracemalloc
import numpy as np
from arrays import Matrix, project
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('fixtures', Path(__file__).resolve().parents[1]/'arrays'/'benchmark.py')
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


def methods(case, dtype):
    filtered = case in ('early', 'late')
    names = fixtures.columns
    projection = project(*[(k,'text',k) for k in names], where='keep' if filtered else None)
    # Power-of-two scales give exact products on this corpus. Both contracts
    # therefore yield identical bits, verified outside every timed interval.
    params = {name: (0.5 if i%2 else 2., -1.25) for i,name in enumerate(names[:-1])}
    params[names[-1]] = (1.,0.)
    scale, bias = np.asarray(list(params.values()), dtype=dtype).T.copy()
    raw = Matrix(projection, dtype=dtype)
    fused = Matrix(projection, dtype=dtype, affine=params)

    def inplace(doc):
        x = raw(doc)
        x *= scale
        x += bias
        return x

    def separate(doc):
        return raw(doc)*scale + bias

    return raw, inplace, separate, fused


def measure():
    rng = random.Random(478)
    raw = csv.writer(sys.stdout, lineterminator='\n').writerow
    summary = csv.writer(sys.stderr, lineterminator='\n').writerow
    raw(['case','dtype','cpu','round','parse_ns','inplace_ns','separate_ns','fused_ns'])
    summary(['case','dtype','against','speedup','min','max','baseline_peak','fused_peak'])
    for case in ('fixed','early','late','scientific'):
        doc = fixtures.document(case)
        for dtype in ('float32','float64'):
            jobs = methods(case,dtype)
            expected = [jobs[0](doc).tobytes()] + [jobs[1](doc).tobytes()]*3
            assert jobs[-1].native(doc) == expected[-1]
            peaks = []
            for i,fn in enumerate(jobs):
                assert fn(doc).tobytes() == expected[i]
                tracemalloc.start()
                x = fn(doc)
                peaks.append(tracemalloc.get_traced_memory()[1])
                tracemalloc.stop()
                del x
            ratios = [[],[],[]]
            for cpu in range(1,6):
                os.sched_setaffinity(0, {cpu})
                group = [[],[],[]]
                for i in range(20):
                    times = [0]*4
                    for k in rng.sample(range(4),4):
                        fn = jobs[k]
                        start = process_time_ns()
                        x = fn(doc)
                        times[k] = process_time_ns()-start
                        assert x.tobytes() == expected[k]
                        del x
                    raw([case,dtype,cpu,i,*times])
                    for k in range(3):
                        group[k].append(times[k]/times[3])
                for k in range(3):
                    ratios[k].append(median(group[k]))
            for k,name in enumerate(('parse','inplace','separate')):
                summary([case,dtype,name,*[round(fn(ratios[k]),4) for fn in (median,min,max)],
                         peaks[k],peaks[3]])


if __name__ == '__main__':
    measure()
