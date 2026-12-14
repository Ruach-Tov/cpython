"""Trace peak above resident inputs and compiled bindings, one worker per build."""
import csv
import os
import statistics
import subprocess
import sys
import tracemalloc
from fixtures import fixture, ordinary


def worker(mode):
    if mode == 'core':
        import weave
        plan = weave.compile('quantity * price')
    for src, doc in fixture(1024).items():
        for dst in ('sum','json','csv','array'):
            fn = plan.bind(src, dst) if mode == 'core' else lambda x: ordinary(src,dst,x)
            for _ in range(10):
                fn(doc)
            peaks = []
            tracemalloc.start()
            for _ in range(9):
                tracemalloc.reset_peak()
                base = tracemalloc.get_traced_memory()[0]
                result = fn(doc)
                peaks.append(tracemalloc.get_traced_memory()[1]-base)
                del result
            tracemalloc.stop()
            print(src, dst, statistics.median(peaks))


def measure():
    for var, mode in [('STOCK','stock'), ('W','core')]:
        lines = subprocess.check_output(
            [os.environ[var], '-S', __file__, mode], text=True,
            env=dict(os.environ, PYTHONHASHSEED='1',
                     PYTHONPATH='clean' if mode == 'core' else '')).splitlines()
        yield {(s,d):int(n) for s,d,n in map(str.split,lines)}


if __name__ == '__main__':
    if len(sys.argv) == 2:
        worker(sys.argv[1])
    else:
        stock, core = measure()
        writer = csv.writer(sys.stdout, lineterminator='\n')
        writer.writerow(['source','dest','stock_bytes','core_bytes'])
        for key in stock:
            writer.writerow((*key, stock[key], core[key]))
