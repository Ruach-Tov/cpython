"""Paired CPU timings for the frozen holdouts and captured calls."""
import csv
import gc
import hashlib
import os
from pathlib import Path
from statistics import median
import sys
from time import process_time_ns
import _requests
import ensemble
import markupsafe
import rich.text
import consumers as c


def measure(out, name, cpu, ns, key, alt, batch, n, repetitions, proof, digest=None):
    original = ns[key]
    try:
        seen = []
        def spy(value):
            seen.append(value)
            return original(value)
        ns[key] = spy
        ref = batch()
        if digest:
            h = hashlib.sha256()
            for item in ref:
                h.update(len(item).to_bytes(8, 'big'))
                h.update(item)
            assert h.hexdigest() == digest
        hits = sum(map(proof, seen))
        nums = sum(type(x) in (int, float) for x in seen)
        alloc = []
        for fn in (original, alt):
            ns[key] = fn
            for _ in range(3):
                assert batch() == ref
            output, calls, size = _requests.measure(batch)
            assert output == ref
            alloc.extend((calls/n,size/n))
            del output
        for j in range(12):
            first = (cpu+j)%2
            times = [0,0]
            for k in (first,1-first):
                ns[key] = (original,alt)[k]
                gc.collect(0)
                start = process_time_ns()
                for _ in range(repetitions):
                    batch()
                times[k] = (process_time_ns()-start)/(repetitions*n)
            out([name,cpu,j,first,*times,*alloc,len(seen),hits,nums])
        sys.stdout.flush()
        return seen
    finally:
        ns[key] = original


def run(cpu, mode):
    native = mode == "native"
    os.sched_setaffinity(0,{cpu})
    if native:
        import _speedups
        markupsafe._escape_inner = _speedups._escape_inner
    else:
        from markupsafe._native import _escape_inner
        markupsafe._escape_inner = _escape_inner
    with open(Path(ensemble.__file__).parent/'data_ensemble/holdout-life.csv') as f:
        expected = {row['case']:row['sha256'] for row in csv.DictReader(f)}
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case cpu round first base_ns proof_ns base_calls base_bytes proof_calls proof_bytes total hits numeric'.split())
    for name,n,fn in ensemble.holdouts():
        if name == 'jinja' and mode != 'bound':
            template = fn.__closure__[-1].cell_contents
            ns = template.root_render_func.__globals__
            key, alt, proof = 'escape', c.escape, c.html
            assert ns[key] is markupsafe.escape
        elif name == 'rich' and not native:
            ns = vars(rich.text)
            key, alt = 'strip_control_codes', c.translate if mode == 'bound' else c.strip
            proof = lambda s:c.controls(s,c._default_table)
            assert ns[key] is c.strip_control_codes
        else:
            continue
        def batch():
            return [fn(i) for i in range(n)]
        seen = measure(out,name,cpu,ns,key,alt,batch,n,5 if name=='jinja' else 1,
                       proof,expected[name])
        slot = {'f':ns[key]}
        def replay():
            f = slot['f']
            return [f(x) for x in data]
        dirty = '<A&B>' if name=='jinja' else 'a\rb'
        for suffix,data in [('calls',seen),('dirty',[dirty]*1024),('clean',['abc']*1024)]:
            measure(out,name+'_'+suffix,cpu,slot,'f',alt,replay,len(data),10,proof)


def report():
    rows = []
    for cpu in range(1,6):
        with open(f'cpu-{cpu}.csv') as f:
            rows.append(list(csv.DictReader(f)))
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case ratio low high base_calls base_bytes proof_calls proof_bytes total hits numeric'.split())
    for name in dict.fromkeys(r['case'] for r in rows[0]):
        groups = [[r for r in block if r['case']==name] for block in rows]
        assert all(len(g)==12 for g in groups)
        ratios = [median(float(r['base_ns'])/float(r['proof_ns']) for r in g) for g in groups]
        out([name,*[round(f(ratios),4) for f in (median,min,max)],
             *[median(float(g[0][k]) for g in groups) for k in list(groups[0][0])[6:]]])


if __name__ == '__main__':
    if len(sys.argv)==1:
        report()
    else:
        run(int(sys.argv[1]),sys.argv[2])
