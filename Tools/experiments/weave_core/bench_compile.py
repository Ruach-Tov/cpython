"""Warm compile costs. Run with the same BASE and W as bench_prover.py."""
import os
import statistics
import subprocess
import sys
import time

from bench_prover import cases


def worker():
    sys.path.insert(0,sys.argv[1])
    import weave
    for command in sys.stdin:
        cpu, case = command.split()
        os.sched_setaffinity(0, {int(cpu)})
        formula = cases[case][0]
        for _ in range(10):
            weave.compile(formula)
        t = time.process_time_ns()
        for _ in range(100):
            weave.compile(formula)
        print((time.process_time_ns()-t)/100000, flush=True)


def run():
    procs = [subprocess.Popen([os.environ['W'], '-S', __file__, path],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, env=dict(os.environ,PYTHONHASHSEED='1'))
             for path in (os.environ['BASE'], 'clean')]
    print('case,cpu,continuations_us,new_us')
    try:
        for case in ('product','cancel','partial'):
            for cpu in (1,2,3,4):
                times = [[],[]]
                for r in range(8):
                    for i in (r%2,1-r%2):
                        print(cpu, case, file=procs[i].stdin, flush=True)
                        times[i].append(float(procs[i].stdout.readline()))
                print(case,cpu,*(round(statistics.median(v),3) for v in times),sep=',')
    finally:
        for p in procs:
            p.stdin.close()
            p.wait()


if __name__ == '__main__':
    worker() if len(sys.argv)>1 else run()
