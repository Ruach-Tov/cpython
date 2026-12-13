"""End-to-end matched timing, excluding input and query construction."""
import csv
import gc
import hashlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path
from time import process_time_ns

root = Path(__file__).resolve().parent
labels = ('stock', 'pipeline', 'v5', 'bridge')


def cases():
    packets = ['AA%06x' % (100000+i) for i in range(4096)]
    columns = ['%05d%05d' % (10000+i, 20000+i) for i in range(4096)]
    times = ['%02d:%02d:%02d' % (i%24, i%60, i*7%60) for i in range(4096)]
    for n in (0, 1, 4, 16, 64, 256, 4096):
        yield 'scale_'+str(n), '{int(s[2:8],16)*2+1:08d}', packets[:n]
    yield 'two', '{int(s[:5])*3:06d}|{int(s[5:])+10:06X}', columns
    yield 'clock', 'T+{int(s[:2])*3600+int(s[3:5])*60+int(s[6:8]):05d}s', times
    yield 'escaped', '🐈\\n"{int(s[:5])*3:06d}"', columns
    yield 'signed', '{int(s[:5])*3+int(s[5:]):08d}', ['%05d%05d'%(-1000-i,-300-i) for i in range(4096)]
    yield 'late_miss', '{int(s[2:8],16)*2+1:08d}', packets[:-1]+['AA 00001']
    yield 'late_unicode', '{int(s[2:8],16)*2+1:08d}', packets[:-1]+['AA０００００１']
    yield 'late_bytes', '{int(s[2:8],16)*2+1:08d}', packets[:-1]+[b'AA000001']
    yield 'wide', '{int(s[:5])*10000000000000000:025d}', columns


def worker(label):
    import _requests
    if label in ('v5', 'bridge'):
        from binding import switch
        switch(True)
    if label == 'bridge':
        from connect import compile_query, backend
    for name, field, rows in cases():
        src = "json.dumps([f'" + field + "' for s in rows])"
        if label == 'bridge':
            fn = compile_query(src)
            hit = backend.try_weave(rows, fn.tape) is not None
            assert hit == (name not in ('late_bytes', 'wide')), name
        else:
            fn = eval('lambda rows: ' + src, {'json': json})
        for _ in range(3):
            fn(rows)
        data, calls, size = _requests.measure(lambda: fn(rows))
        digest = hashlib.sha256(data.encode()).hexdigest()
        print(name, len(rows), digest, calls, size, flush=True)
        del data
        repeat = max(3, 12000//max(4, len(rows)))
        for _ in range(12):
            if not sys.stdin.readline():
                return
            gc.collect(0)
            start = process_time_ns()
            for _ in range(repeat):
                fn(rows)
            print((process_time_ns()-start)/repeat, flush=True)
    print('done', flush=True)


def drive(cpu, paths):
    rng = random.Random(cpu+int(os.environ.get('SEED', 144)))
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['case','n','cpu','round','sha256','order'] +
                 [k+'_'+m for k in labels for m in ('ns','calls','bytes')])
    ps = {}
    try:
        for label, path in zip(labels, paths, strict=True):
            cache = Path(os.environ['CACHES']) / label
            ps[label] = subprocess.Popen(['taskset','-c',str(cpu),path,'-X',
                'pycache_prefix='+str(cache),__file__,'worker',label],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        while True:
            states = {k:p.stdout.readline().split() for k,p in ps.items()}
            if all(v == ['done'] for v in states.values()):
                break
            assert all(len(v)==5 for v in states.values()), states
            assert len({tuple(v[:3]) for v in states.values()}) == 1, states
            name,n,digest = states['stock'][:3]
            for i in range(12):
                order = rng.sample(labels,4) if i%4==0 else order[1:]+order[:1]
                times = {}
                for k in order:
                    p = ps[k]
                    print('go',file=p.stdin,flush=True)
                    times[k] = float(p.stdout.readline())
                out.writerow([name,n,cpu,i,digest,''.join(k[0] for k in order)] +
                             [v for k in labels for v in [times[k],*states[k][3:]]])
        assert all(p.wait()==0 for p in ps.values())
    finally:
        for p in ps.values():
            if p.poll() is None:
                p.kill()
            p.wait()


if __name__ == '__main__':
    if sys.argv[1]=='worker':
        worker(sys.argv[2])
    else:
        drive(int(sys.argv[1]),sys.argv[2:])
