"""Replay the original full outputs. Use different processes for each probe."""
from collections import Counter
import csv
import gc
import hashlib
import os
from pathlib import Path
import signal
import sys
import time

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / 'inputs'))


def cases():
    from workloads import schedule
    from measure import digest
    from screen_probe import workloads
    yield 'schedule', 1, schedule, lambda data: hashlib.sha256(data).hexdigest()
    for name, n, fn in workloads():
        if name in ('chart', 'braille'):
            for _ in range(32):
                fn(0)
            yield name, n, lambda: [fn(i).encode() for i in range(n)], digest
        if name == 'braille':
            break


def key(c):
    if isinstance(c, str):
        return c
    p = Path(c.co_filename)
    return '/'.join((*p.parts[-2:], c.co_qualname))


def probe(mode):
    import cProfile
    import dis
    from ensemble import memory
    expected = {}
    for file in (here.parents[1] / 'inputs/cpu-1.csv', here.parents[2] / 'raw/coverage.csv'):
        with file.open() as f:
            expected.update((r['case'], r['sha256']) for r in csv.DictReader(f))
    write = csv.writer(sys.stdout, lineterminator='\n').writerow
    if mode == 'lines':
        write(['case','function','line','samples','pct'])
    elif mode == 'calls':
        write(['case','function','calls_per_output','self_pct','inclusive_pct'])
    for name, n, batch, digest in cases():
        for _ in range(4):
            data = batch()
        assert digest(data) == expected[name], name
        if mode == 'time':
            data, (calls, size) = memory(batch, batch, n)
            assert digest(data) == expected[name]
            print(name, n, calls/n, size/n, 'WEAVE_ARITH' in dis.opmap, flush=True)
            repeats = dict(schedule=4, chart=20, braille=1)[name]
            for _ in range(12):
                input()
                gc.collect()
                t = time.process_time_ns()
                for _ in range(repeats):
                    batch()
                print((time.process_time_ns()-t)/(n*repeats), flush=True)
        elif mode == 'lines':
            hits = Counter()
            def sample(sig, frame):
                hits[frame.f_code, frame.f_lineno] += 1
            signal.signal(signal.SIGPROF, sample)
            signal.setitimer(signal.ITIMER_PROF, .001, .001)
            try:
                while hits.total() < 4000:
                    data = batch()
            finally:
                signal.setitimer(signal.ITIMER_PROF, 0)
            for (code, line), count in hits.most_common():
                write([name, key(code), line, count, round(100*count/hits.total(),3)])
        elif mode == 'calls':
            prof = cProfile.Profile()
            prof.enable()
            for _ in range(6):
                data = batch()
            prof.disable()
            stats = prof.getstats()
            total = sum(x.inlinetime for x in stats)
            for x in sorted(stats, key=lambda x: -x.inlinetime):
                write([name, key(x.code), round(x.callcount/(6*n),3),
                       round(x.inlinetime*100/total,3), round(x.totaltime*100/total,3)])
        assert digest(data) == expected[name]


def paired(cpu, paths):
    import subprocess
    os.sched_setaffinity(0, {cpu})
    workers = [subprocess.Popen([p, '-X', 'pycache_prefix='+os.environ['CACHES']+'/'+str(i),
                __file__, 'time'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
               for i,p in enumerate(paths)]
    write = csv.writer(sys.stdout, lineterminator='\n').writerow
    write('case,cpu,round,first,stock_ns,weave_ns,stock_requests,weave_requests,stock_bytes,weave_bytes'.split(','))
    for name in ('schedule','chart','braille'):
        a,b = [p.stdout.readline().split() for p in workers]
        assert a[:2] == b[:2] and a[0] == name and (a[-1], b[-1]) == ('False','True')
        for i in range(12):
            first = (cpu+i)%2
            times = [0,0]
            for j in (first,1-first):
                p = workers[j]
                p.stdin.write('\n')
                p.stdin.flush()
                times[j] = float(p.stdout.readline())
            write([name,cpu,i,first,*times,a[2],b[2],a[3],b[3]])
    for p in workers:
        assert p.wait() == 0


if __name__ == '__main__':
    if sys.argv[1] == 'pair':
        paired(int(sys.argv[2]), sys.argv[3:])
    else:
        probe(sys.argv[1])
