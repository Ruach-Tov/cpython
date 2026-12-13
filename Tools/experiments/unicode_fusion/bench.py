import csv, gc, os, random, sys, time, tracemalloc
from pprint import PrettyPrinter
from fusion import variant

if hasattr(os, 'sched_getaffinity'):
    os.sched_setaffinity(0, {sorted(os.sched_getaffinity(0))[int(os.getenv("CORE", "0"))]})
p = PrettyPrinter()
def safe(x):
    return p._safe_repr(x, {}, None, 0)
def records(n, length):
    return [{'id':i, 'name':'a'*length + str(i), 'values':[True, i/8]} for i in range(n)]
official = [('string', (1, 2), [3, 4], {5: 6, 7: 8})] * 100_000
cases = [
    ('safe_repr', safe, official, 1), ('pformat', p.pformat, official, 1),
    ('distinct', safe, records(2000, 16), 6),
    ('distinct_format', p.pformat, records(1000, 16), 2),
    ('long', safe, records(500, 2048), 4),
    ('late_wide', safe, ['x'*512 for _ in range(2000)] + ['🐈'], 8),
    ('flat', safe, list(range(10000)), 20),
    ('tiny', safe, {'x':1}, 20000), ('empty', safe, {}, 100000)]
if __name__ == "__main__":
    modes = ['stock', 'join', 'writer']
    rng = random.Random(21)
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['case','mode','round','ns','peak'])
    for name, fn, x, loops in cases:
        PrettyPrinter._safe_repr = variant('stock')
        expected = fn(x)
        peaks = {}
        for mode in modes:
            PrettyPrinter._safe_repr = variant(mode)
            assert fn(x) == expected
            gc.collect()
            tracemalloc.start()
            result = fn(x)
            peaks[mode] = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            assert result == expected
            del result
        for i in range(5):
            rng.shuffle(modes)
            for mode in modes:
                PrettyPrinter._safe_repr = variant(mode)
                gc.collect()
                start = time.perf_counter_ns()
                for _ in range(loops):
                    fn(x)
                out.writerow([name, mode, i, (time.perf_counter_ns()-start)//loops, peaks[mode]])
                sys.stdout.flush()
