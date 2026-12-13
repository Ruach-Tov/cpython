"""Paired timings of original and AST-lowered code in one Pipeline process."""
import csv
import gc
import hashlib
import math
import os
from pathlib import Path
from statistics import median
import sys
from time import process_time_ns

import _requests
import asciichartpy
from recognize import compile_module, attempt

source = Path(asciichartpy.__file__).read_text()
expr = r"""def render(rows):
    return '\n'.join([''.join(row).rstrip() for row in rows])
"""
series = [[10*math.sin((x+n)/7) for x in range(68)] for n in range(16)]
captured = []
def capture(rows, inner, outer):
    captured.append(rows)
    value = attempt(rows,inner,outer)
    assert value is not None
    return value


def chart(enabled, record=False):
    m, sites = compile_module(source,'chart',asciichartpy.__file__,enabled)
    assert len(sites)==int(enabled)
    if record:
        m._weave_join_attempt = capture
    return lambda: [m.plot(points, {'height':20}).encode() for points in series]


def digest(data):
    h = hashlib.sha256()
    for item in data:
        h.update(len(item).to_bytes(8,'big'))
        h.update(item)
    return h.hexdigest()


def run(cpu):
    os.sched_setaffinity(0,{cpu})
    reference = chart(True,True)()
    assert len(captured)==16
    assert digest(reference)=='5f21582b4e5453aafb34513de32231c5d9f12671c694fe5f64c5e6157f1c2bc2'
    renderers = [compile_module(expr,'render',enabled=e)[0].render for e in (False,True)]
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case,cpu,round,first,base_ns,fused_ns,base_calls,fused_calls,base_bytes,fused_bytes'.split(','))
    def measure(name, functions, count, repeats):
        for _ in range(5):
            assert functions[0]()==functions[1]()
        a,b = [_requests.measure(f) for f in functions]
        assert a[0]==b[0]
        if name=='chart':
            assert a[0]==reference
        for j in range(16):
            first = (cpu+j)%2
            ns = [0,0]
            for k in (first,1-first):
                fn = functions[k]
                gc.collect(0)
                start = process_time_ns()
                for _ in range(repeats):
                    fn()
                ns[k] = (process_time_ns()-start)/(repeats*count)
            out([name,cpu,j,first,*ns,a[1]/count,b[1]/count,a[2]/count,b[2]/count])
    measure('chart',[chart(False),chart(True)],16,24)
    assert [renderers[0](x).encode() for x in captured]==reference
    measure('expression',[lambda f=f:[f(x) for x in captured] for f in renderers],16,55)
    for name,rows,repeats in [
        ('empty',[],18000), ('tiny',[['A',' ']],18000),
        ('solid',[['x']*80 for _ in range(24)],400),
        ('alternating',[['x','y']*40 for _ in range(24)],400),
        ('sparse',[['x']+[' ']*79 for _ in range(24)],400),
        ('fragments',[['word', ' '*70] for _ in range(24)],3000),
        ('unicode',[['🐈', '界', 'a', '\u3000'] for _ in range(100)],500),
        ('late_miss',[['x']*80 for _ in range(23)]+['abc'],400)]:
        measure(name,[lambda f=f:f(rows) for f in renderers],1,repeats)


def report():
    blocks = []
    for cpu in range(1,6):
        with open(f'cpu-{cpu}.csv') as f:
            blocks.append(list(csv.DictReader(f)))
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case,speedup,low,high,base_ns,fused_ns,base_calls,fused_calls,base_bytes,fused_bytes'.split(','))
    for name in dict.fromkeys(r['case'] for r in blocks[0]):
        values,rows = [],[]
        for block in blocks:
            part = [r for r in block if r['case']==name]
            assert len(part)==16
            values.append(median(float(r['base_ns'])/float(r['fused_ns']) for r in part))
            rows.extend(part)
        out([name,*[round(fn(values),4) for fn in (median,min,max)],
             *[round(median(float(r[k]) for r in rows),3) for k in list(rows[0])[4:]]])


if __name__=='__main__':
    run(int(sys.argv[1])) if len(sys.argv)>1 else report()
