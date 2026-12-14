"""Paired, pinned comparison of the old and new reduction engines."""
import csv
import json
import os
import random
from statistics import median
import subprocess
import sys
from time import process_time_ns


def worker():
    from unified import compile_plan
    fields = {k:(k,) for k in 'abc'}
    for a,b,c in [(2, 3, 4), (2, 3, 0), (10**12, 10**12, 0)]:
        doc = json.dumps([dict(a=a, b=b, c=c)] * 500)
        f = compile_plan(fields, 'a*b*c', 'a+b').json()
        expected = (a*b*c*500, (a+b)*500)
        assert f(doc) == expected
        print(int(f.native(doc) is not NotImplemented), flush=True)
        for line in sys.stdin:
            if line.strip() == 'next':
                break
            os.sched_setaffinity(0, {int(line)})
            start = process_time_ns()
            value = f(doc)
            delay = process_time_ns()-start
            assert value == expected
            print(delay, flush=True)


def compare():
    rng = random.Random(43)
    jobs = []
    for root in ('../decision', '.'):
        env = dict(os.environ, PYTHONPATH=f"{root}/opt:{root}:"+os.environ['PYTHONPATH'])
        jobs.append(subprocess.Popen([sys.executable, '-P', __file__, 'worker'],
                      env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out(['case','cpu','round','old_ns','new_ns'])
    for case in ('nonzero', 'zero', 'overflow_zero'):
        flags = [int(j.stdout.readline()) for j in jobs]
        assert flags == [int(case != 'overflow_zero'), 1]
        ratios = []
        for cpu in range(1, 6):
            group = []
            for i in range(16):
                times = [0, 0]
                for k in rng.sample(range(2), 2):
                    job = jobs[k]
                    print(cpu, file=job.stdin, flush=True)
                    times[k] = int(job.stdout.readline())
                out([case, cpu, i, *times])
                group.append(times[0]/times[1])
            ratios.append(median(group))
        print(case, *[round(fn(ratios), 3) for fn in (median,min,max)], file=sys.stderr)
        for j in jobs:
            print('next', file=j.stdin, flush=True)
    for j in jobs:
        assert j.wait() == 0


if __name__ == '__main__':
    worker() if len(sys.argv) > 1 else compare()
