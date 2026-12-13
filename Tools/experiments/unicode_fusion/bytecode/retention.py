"""Measure a first-field lifetime guard on identical compiled prompts."""
import csv
import hashlib
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import sys
from time import process_time_ns


def prompt(t, r):
    return f'[turn {t:03d} | room {r:03d}] >>> '


def worker():
    from _requests import measure
    for start in (0, 1000000):
        pairs = [(start+i, i % 97) for i in range(727)]

        def batch():
            return [prompt(t, r) for t, r in pairs]

        expected = ['[turn {:03d} | room {:03d}] >>> '.format(*x) for x in pairs]
        batch()
        data, calls, volume = measure(batch)
        if data != expected:
            raise ValueError('prompt mismatch')
        print(hashlib.sha256(''.join(data).encode()).hexdigest(), calls, volume, flush=True)
        for line in sys.stdin:
            if line.strip() == 'next':
                break
            t0 = process_time_ns()
            for _ in range(48):
                for t, r in pairs:
                    prompt(t, r)
            print((process_time_ns()-t0)/(48*len(pairs)), flush=True)


def run():
    writer = csv.writer(sys.stdout, lineterminator='\n')
    labels = ['CONTROL', 'TRIAL', 'RELAXED']
    writer.writerow(['start', 'cpu', 'round', 'label', 'ns', 'calls', 'bytes', 'sha256'])
    for cpu in range(1, 6):
        rng = random.Random(cpu)
        ps = {k: subprocess.Popen(['taskset', '-c', str(cpu), os.environ[k],
                                   '-X', 'pycache_prefix=' + os.environ['CACHES'] + '/' + k,
                                   str(Path(__file__).resolve()), 'worker'],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
              for k in labels}
        try:
            for start in (0, 1000000):
                info = {k: p.stdout.readline().split() for k, p in ps.items()}
                if len({x[0] for x in info.values()}) != 1:
                    raise ValueError('mismatch')
                for i in range(15):
                    for key in rng.sample(labels, 3):
                        p = ps[key]
                        print('run', file=p.stdin, flush=True)
                        ns = float(p.stdout.readline())
                        digest, calls, size = info[key]
                        writer.writerow([start, cpu, i, key, ns, calls, size, digest])
                for p in ps.values():
                    print('next', file=p.stdin, flush=True)
            if any(p.wait() for p in ps.values()):
                raise RuntimeError('worker failed')
        finally:
            for p in ps.values():
                if p.poll() is None:
                    p.kill()
                p.wait()


def summary(path):
    with open(path) as fp:
        rows = list(csv.DictReader(fp))
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['first', 'variant', 'ns', 'calls_batch', 'bytes_batch',
                     'vs_control', 'low', 'high', 'vs_guard', 'low', 'high'])
    for start in ('0', '1000000'):
        data = {(r['label'], int(r['cpu']), int(r['round'])): r for r in rows if r['start'] == start}
        for label in ('CONTROL', 'TRIAL', 'RELAXED'):
            def ratios(other):
                return [median(float(data[other, c, i]['ns'])/float(data[label, c, i]['ns'])
                               for i in range(15)) for c in range(1, 6)]
            own = [r for (k, c, i), r in data.items() if k == label]
            writer.writerow([start, label, round(median(float(r['ns']) for r in own), 1),
                             *[median(int(r[f]) for r in own) for f in ('calls', 'bytes')],
                             *[round(fn(ratios(b)), 3) for b in ('CONTROL', 'TRIAL')
                               for fn in (median, min, max)]])


if __name__ == '__main__':
    if len(sys.argv) == 1:
        run()
    elif sys.argv[1] == 'worker':
        worker()
    else:
        summary(sys.argv[1])
