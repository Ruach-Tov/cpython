"""Warm source cache, fresh plans, excluding imports. Times in CPU ns."""
import csv
import gc
from statistics import median
import sys
from time import process_time_ns
import _requests
from derive import compile_renderer, emit
from examples import Tile, Board, Badge
from plotille._canvas import Canvas, Dots

write = csv.writer(sys.stdout,lineterminator='\n').writerow
write(['class','setup_ns','base_ns','compiled_ns','base_calls','compiled_calls','base_bytes','compiled_bytes'])
for owner, method, cls, obj in [
        (Canvas, 'plot', Dots, Canvas(64,20)),
        (Board, 'display', Tile, Board([[Tile(i%26) for i in range(64)] for _ in range(20)])),
        (Board, 'display', Badge, Board([[Badge(i%8) for i in range(64)] for _ in range(20)]))]:
    raw = getattr(owner,method)
    times = []
    for _ in range(11):
        gc.collect()
        t = process_time_ns()
        f = compile_renderer(owner,method,cls)
        times.append(process_time_ns()-t)
        assert f is not raw
    base, fast = raw.__get__(obj), f.__get__(obj)
    assert base()==fast()
    a,b = _requests.measure(base), _requests.measure(fast)
    ns=[[],[]]
    for j in range(16):
        for i in (j%2,1-j%2):
            fn = (base,fast)[i]
            t=process_time_ns()
            for _ in range(20):
                fn()
            ns[i].append((process_time_ns()-t)/20)
    write([cls.__name__,median(times),median(ns[0]),median(ns[1]),a[1],b[1],a[2],b[2]])
