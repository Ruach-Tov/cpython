"""Longer standalone recheck of the single padded integer."""
import csv
import dis
import os
from pathlib import Path
import random
import subprocess
import sys
from time import process_time_ns


def single(i):
    return f'{i:04d}'.encode()


def worker():
    if ("BUILD_WEAVE" in dis.opmap) != any(op.opname == "BUILD_WEAVE" for op in dis.get_instructions(single)):
        raise ValueError('unexpected coverage')
    for i in range(4096):
        if single(i) != format(i, '04d').encode():
            raise ValueError(i)
    print('ready', flush=True)
    for line in sys.stdin:
        start = process_time_ns()
        for _ in range(40):
            for i in range(4096):
                single(i)
        print((process_time_ns()-start)/(4096*40), flush=True)


def run():
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['cpu', 'round', 'first', 'fork_ns', 'trial_ns'])
    for cpu in range(1, 6):
        rng = random.Random(cpu)
        procs = [subprocess.Popen(['taskset', '-c', str(cpu), os.environ[key],
                                   '-X', 'pycache_prefix=' + os.environ['CACHES'] + '/cache-' + ('fork' if key == 'CONTROL' else 'trial'), str(Path(__file__).resolve()), 'worker'],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
                 for key in ('CONTROL', 'TRIAL')]
        try:
            if not all(p.stdout.readline().strip() == 'ready' for p in procs):
                raise RuntimeError('worker startup failed')
            for i in range(15):
                first = rng.randrange(2)
                ns = [0, 0]
                for j in (first, 1-first):
                    print('run', file=procs[j].stdin, flush=True)
                    ns[j] = float(procs[j].stdout.readline())
                out.writerow([cpu, i, first, *ns])
        finally:
            for p in procs:
                p.stdin.close()
                p.wait()


if __name__ == '__main__':
    if len(sys.argv) == 1:
        run()
    else:
        worker()
