"""Matched workers for stock, indexed Weave and radix Weave without result caches."""
import csv
import gc
import os
from pathlib import Path
import random
import subprocess
import sys
from time import process_time_ns

here = Path(__file__).resolve()
lab = here.parents[3]
builds = ('stock', 'indexed', 'radix')
rounds = 9


def worker(mode, label):
    import dis
    sys.path.insert(0, str(lab))
    from measure import cases, digest
    from ensemble import holdouts, memory
    if (('BUILD_WEAVE' in dis.opmap) != (label != 'stock') or
            ('WEAVE_PARSE' in dis.opmap) != (label == 'radix')):
        raise ValueError(label)
    expected = {}
    for f in [lab.parent / 'data_ensemble' / (s + '-life.csv') for s in ('dev', 'holdout')] + [lab / 'pool' / 'raw' / 'coverage.csv']:
        with f.open() as fp:
            for r in csv.DictReader(fp):
                if expected.setdefault(r['case'], r['sha256']) != r['sha256']:
                    raise ValueError('reference mismatch')
    suites = (cases, holdouts)
    if mode == 'recheck':
        from screen_probe import workloads

        def screens():
            for name, n, fn in workloads():
                for _ in range(32):
                    fn(0)
                yield name, n, lambda i: fn(i).encode()

        suites = (screens, holdouts)
        mode = 'time'
        selected = 'tqdm figlet chart braille fire matrix logging ipython jinja pygments rich'
        expected = {k: expected[k] for k in selected.split()}
    if mode == 'control':
        from ensemble import json_samples
        import json

        def controls():
            samples = json_samples()
            for key in ('emoji', 'empty_list'):
                obj = samples[key]
                yield 'json_' + key, 8 if key == 'emoji' else 2048, (
                    lambda i: json.dumps(obj, ensure_ascii=False).encode())
            a, b = 'turn', 'room'
            yield 'strings', 8192, lambda i: f'[{a} | {b}]'.encode()

        suites = (controls,)
        mode = 'time'
        expected = {k: expected[k] for k in ('json_emoji', 'json_empty_list', 'strings')}
    if mode == 'lexer':
        def lexer():
            yield from (case for case in holdouts() if case[0] == 'pygments')
        suites = (lexer,)
        mode = 'time'
        expected = {'pygments': expected['pygments']}
    mon = sys.monitoring
    def watch(code, offset):
        op = dis.opname[code.co_code[offset]]
        if op in counts:
            counts[op] += 1
        else:
            return mon.DISABLE
    if mode == 'coverage':
        mon.use_tool_id(2, 'ensemble')
        mon.register_callback(2, mon.events.INSTRUCTION, watch)
    for j in range(-1, rounds if mode == 'time' else 1):
        seen = set()
        for suite in suites:
            for name, n, fn in suite():
                seen.add(name)
                def batch():
                    return [fn(i) for i in range(n)]
                repeats = {'prompt': 32, 'integer': 8, 'logging': 8, 'tqdm': 3,
                           'figlet': 4, 'chart': 4, 'jinja': 4}.get(name, 4 if n >= 2048 else 1)
                gc.collect(0)
                print(name, n, j, flush=True)
                if not sys.stdin.readline():
                    return
                if j < 0:
                    data, stats = batch(), ((0, 0, 0) if mode == "coverage" else (0, 0))
                elif mode == 'time':
                    start = process_time_ns()
                    for i in range(repeats):
                        data = batch()
                        if i + 1 < repeats:
                            del data
                    stats = ((process_time_ns() - start)/(n * repeats), repeats)
                elif mode == 'coverage':
                    counts = dict.fromkeys(('BUILD_WEAVE', 'WEAVE_PARSE', 'WEAVE_FIELD'), 0)
                    mon.set_events(2, mon.events.INSTRUCTION)
                    try:
                        data = batch()
                    finally:
                        mon.set_events(2, 0)
                    stats = counts.values()
                else:
                    data, stats = memory(batch, fn, n)
                if digest(data) != expected[name]:
                    raise ValueError((label, name, j))
                del data
                print(*stats, flush=True)
        if seen != expected.keys():
            raise ValueError(seen)
    print('done', flush=True)


def pair(mode, cpu, paths):
    rng = random.Random(cpu + (391 if mode in ("recheck", "control") else 954 if mode == 'lexer' else 725))
    out = csv.writer(sys.stdout, lineterminator='\n')
    metrics = {'coverage': ['builds', 'parses', 'fields'], 'time': ['ns', 'repeats'],
               'memory': ['requests', 'bytes']}['time' if mode in ('recheck', 'control', 'lexer') else mode]
    out.writerow(['case', 'n', 'cpu', 'round', 'order'] + [k+'_'+m for k in builds for m in metrics])
    procs = {}
    orders = {}
    try:
        for k, path in zip(builds, paths, strict=True):
            cache = Path(os.environ['CACHES']) / k
            procs[k] = subprocess.Popen(['taskset', '-c', str(cpu), path,
                '-X', 'pycache_prefix=' + str(cache), str(here), 'worker', mode, k],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        while True:
            states = {p.stdout.readline().strip() for p in procs.values()}
            if states == {'done'}:
                break
            if len(states) != 1 or '' in states:
                raise ValueError(states)
            name, n, j = states.pop().split()
            if int(j) <= 0 or int(j) % 3 == 0:
                orders[name] = rng.sample(builds, 3)
            else:
                orders[name] = orders[name][1:] + orders[name][:1]
            vals = {}
            for k in orders[name]:
                p = procs[k]
                print('go', file=p.stdin, flush=True)
                vals[k] = p.stdout.readline().split()
                if len(vals[k]) != len(metrics):
                    raise RuntimeError((mode, name, k))
            if int(j) >= 0:
                out.writerow([name, n, cpu, j, ''.join(k[0] for k in orders[name])] +
                             [v for k in builds for v in vals[k]])
        if any(p.wait() for p in procs.values()):
            raise RuntimeError('worker failed')
    finally:
        for p in procs.values():
            if p.poll() is None:
                p.kill()
            p.wait()


if __name__ == '__main__':
    if sys.argv[1] == 'worker':
        worker(*sys.argv[2:])
    else:
        pair(sys.argv[1], int(sys.argv[2]), sys.argv[3:])
