"""Confirm writer versus stock with CPU time as well as wall time."""
from bench import PrettyPrinter, cases, variant
from fusion import guarded
import csv, gc, random, sys, time, tracemalloc

w = csv.writer(sys.stdout, lineterminator='\n')
w.writerow(['case','mode','round','ns','peak','wall_ns'])
rng = random.Random(222)
for case, fn, x, loops in cases:
    modes = [('stock',variant('stock')), ('guarded',guarded)]
    PrettyPrinter._safe_repr = variant('stock')
    expected = fn(x)
    peaks = {}
    for mode,method in modes:
        PrettyPrinter._safe_repr = method
        assert fn(x) == expected
        if case in ('safe_repr','pformat'):
            # No separate traced measurement for guarded on huge inputs.
            peaks[mode] = ''
            continue
        gc.collect()
        tracemalloc.start()
        fn(x)
        peaks[mode] = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
    for i in range(7):
        rng.shuffle(modes)
        for mode,method in modes:
            PrettyPrinter._safe_repr = method
            gc.collect()
            wall = time.perf_counter_ns()
            cpu = time.process_time_ns()
            for _ in range(loops):
                fn(x)
            elapsed = (time.process_time_ns()-cpu)//loops
            w.writerow([case,mode,i,elapsed,peaks[mode],(time.perf_counter_ns()-wall)//loops])
            sys.stdout.flush()
