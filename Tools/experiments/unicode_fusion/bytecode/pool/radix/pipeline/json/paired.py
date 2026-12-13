import sys, os, csv, random, json, subprocess, pathlib, hashlib
from time import process_time_ns
root = pathlib.Path(__file__).parent

def worker(label):
    import official_dumps as b
    if label == 'v5':
        from binding import switch
        switch(True)
    payload = json.loads((root / 'payload').read_text())

    def workloads():
        for k in ['all'] + b.CASES:
            arr = [getattr(b, n) for n in (b.CASES if k == 'all' else [k])]
            data = [(o, range(n)) for o, n in arr]
            yield (k, lambda: b.bench_json_dumps(data), [json.dumps(o) for o, _ in arr])
        for k, strings in payload.items():
            for mode in ('single', 'list'):
                objs = strings if mode == 'single' else [strings]

                def batch():
                    for obj in objs:
                        json.dumps(obj)
                yield (mode + '_' + k, batch, [json.dumps(o) for o in objs])
    for name, fn, out in workloads():
        fn()
        start = process_time_ns()
        fn()
        n = min(8192, max(1, int((5000000 if os.getenv('O2') else 2000000) / max(1, process_time_ns() - start))))
        print(name, hashlib.sha256(repr(out).encode()).hexdigest(), flush=True)
        for _ in range(9):
            if not sys.stdin.readline():
                return
            start = process_time_ns()
            for i in range(n):
                fn()
            print((process_time_ns() - start) / n, flush=True)
    print('done', flush=True)

def run(cpu):
    labels = ['stock', 'woven', 'v5']
    rng = random.Random(cpu + (51 if os.getenv('O2') else 941))
    ps = [subprocess.Popen(['taskset', '-c', str(cpu), path, '-X', 'pycache_prefix=' + str(root / ('pk' + label)), __file__, 'w', label], stdout=subprocess.PIPE, stdin=subprocess.PIPE, text=True) for path, label in zip(sys.argv[2:], labels, strict=True)]
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['case', 'cpu', 'round', 'sha256', *labels])
    try:
        while True:
            states = [p.stdout.readline().split() for p in ps]
            assert states[0] and states[0] == states[1] == states[2], states
            if states[0] == ['done']:
                break
            name, digest = states[0]
            for i in range(9):
                order = rng.sample(range(3), 3) if i % 3 == 0 else order[1:] + order[:1]
                t = [0] * 3
                for k in order:
                    print('go', file=ps[k].stdin, flush=True)
                    t[k] = float(ps[k].stdout.readline())
                out.writerow([name, cpu, i, digest, *t])
    finally:
        for p in ps:
            if p.poll() is None:
                p.kill()
            p.wait()
if sys.argv[1] == 'w':
    worker(sys.argv[2])
else:
    run(int(sys.argv[1]))
