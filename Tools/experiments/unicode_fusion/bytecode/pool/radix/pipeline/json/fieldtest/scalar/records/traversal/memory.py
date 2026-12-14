import tracemalloc, statistics
from cases import make
for name in ('starlette','rows4','rows64','wide','late','early','rows2049','split','holes'):
    fn = make(name)
    for _ in range(20):
        fn()
    peaks = []
    tracemalloc.start()
    for _ in range(11):
        tracemalloc.reset_peak()
        base = tracemalloc.get_traced_memory()[0]
        result = fn()
        peaks.append(tracemalloc.get_traced_memory()[1]-base)
        del result
    tracemalloc.stop()
    print(name, statistics.median(peaks))
