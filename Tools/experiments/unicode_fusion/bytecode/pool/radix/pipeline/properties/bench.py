"""Compare unchanged and proof-enabled tabulate on the same Pipeline build."""
import csv
import gc
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from time import process_time_ns

here = Path(__file__).resolve().parent
cases = {'schedule': 4, 'scan': 40, 'small': 300, 'dirty': 25, 'mixed': 25}


if os.environ.get('WEAVE_PAIR') == 'padding':
    cases.pop('scan')
    cases['padded_scan'] = 30


def worker(enabled):
    import adapter
    import _requests
    sys.path.insert(0, str(here.parents[1] / 'inputs'))
    from workloads import schedule
    padding = os.environ.get('WEAVE_PAIR') == 'padding'
    m = adapter.variant(enabled or padding)
    if padding and enabled:
        import padding as programs
        programs.install(m)
    sys.modules['tabulate'] = m
    captured = []
    render = m.tabulate
    def capture(table, **kw):
        captured.append((table, kw['headers']))
        return render(table, **kw)
    m.tabulate = capture
    assert hashlib.sha256(schedule()).hexdigest() == '1c22a97d96e50f00576161e884f475eaf57f71e4c2925b15536f75aed06d45ec'
    m.tabulate = render
    table, headers = captured[0]
    rows = [list(r) for r in table]
    assert adapter.excludes('\x1b\r\n', '\t', headers, rows)
    def scan():
        if (enabled or padding) and adapter.excludes('\x1b\r\n', '\t', headers, rows):
            return False, False
        text = '\t'.join(m.chain(map(m._to_str, headers),
                       m.chain.from_iterable(map(m._to_str, r) for r in rows)))
        return m._ansi_codes.search(text) is not None, m._is_multiline(text)
    clean = [[i, 4.25, 'test'] for i in range(64)]
    dirty = clean[:-1] + [[63, 4.25, '\x1b[31mred\x1b[0m\nnext']]
    tasks = dict(schedule=schedule, scan=scan, small=lambda: render([[1, 2.0]]),
                 dirty=lambda: render(dirty), mixed=lambda: render(clean))
    if padding:
        from padding import compile_pad
        program = compile_pad('>{}s')
        numbers = [v for row in rows for v in row]
        def padded_scan():
            if enabled and program.excludes_after_str('\x1b\r\n', numbers, '\t', 12):
                return False, False
            text = '\t'.join(format(str(v), '>12s') for v in numbers)
            return m._ansi_codes.search(text) is not None, m._is_multiline(text)
        tasks['padded_scan'] = padded_scan
    for name, count in cases.items():
        fn = tasks[name]
        for _ in range(6):
            fn()
        data, calls, volume = _requests.measure(fn)
        print(name, hashlib.sha256(repr(data).encode()).hexdigest(), calls, volume, flush=True)
        for _ in range(12):
            input()
            gc.collect()
            t = process_time_ns()
            for _ in range(count):
                fn()
            print((process_time_ns()-t)/count, flush=True)


def run(cpu):
    os.sched_setaffinity(0, {cpu})
    ps = [subprocess.Popen([os.environ['W'], '-X', 'pycache_prefix='+os.environ['CACHES']+'/w',
                            __file__, 'worker', str(k)], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True) for k in range(2)]
    out = csv.writer(sys.stdout, lineterminator='\n').writerow
    out('case,cpu,round,first,base_ns,proof_ns,base_calls,proof_calls,base_bytes,proof_bytes,sha256'.split(','))
    for name in cases:
        a,b = [p.stdout.readline().split() for p in ps]
        assert a[:2] == b[:2] and a[0] == name
        for i in range(12):
            first = (cpu+i)%2
            times = [0,0]
            for j in (first,1-first):
                p = ps[j]
                p.stdin.write('\n')
                p.stdin.flush()
                times[j] = float(p.stdout.readline())
            out([name,cpu,i,first,*times,a[2],b[2],a[3],b[3],a[1]])
    for p in ps:
        assert p.wait() == 0


if __name__ == '__main__':
    if sys.argv[1]=='worker':
        worker(bool(int(sys.argv[2])))
    else:
        run(int(sys.argv[1]))
