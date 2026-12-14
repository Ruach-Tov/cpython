"""Linux x86-64, one process per variant. Resolve samples after timing."""
from collections import Counter
import csv
import ctypes
import os
from pathlib import Path
import runpy
import subprocess
import sys
from time import process_time

import numpy as np
import _unified
from arrays import Matrix, project

def jobs(case, dtype, old):
    b = runpy.run_path('../arrays/benchmark.py')
    doc = b['document'](case)
    keys = b['columns']
    plan = project(*[(k,'text',k) for k in keys],
                   where='keep' if case in ('early','late') else None)
    params = [(0.5 if i%2 else 2., -1.25) for i in range(len(keys)-1)] + [(1.,0.)]
    a, b = np.asarray(params, dtype=dtype).T.copy()
    plain = Matrix(plan, dtype=dtype)
    def separate(d):
        x = plain(d)
        x *= a
        x += b
        return x
    transform = separate if old else Matrix(plan, dtype=dtype, affine=dict(zip(keys,params)))
    assert separate(doc).tobytes() == transform(doc).tobytes()
    return doc, (plain, transform)

def profile():
    os.sched_setaffinity(0,{2})
    doc, (_, fn) = jobs('fixed','float32',sys.argv[1]=='v1')
    mod = Path(_unified.__file__).resolve()
    maps = [line.split() for line in Path('/proc/self/maps').read_text().splitlines()
            if line.endswith(str(mod)) and 'r-x' in line]
    addr, _, offset = maps[0][:3]
    lo, hi = (int(x,16) for x in addr.split('-'))
    base = lo-int(offset,16)
    lib = ctypes.CDLL('./sample.so')
    pcs = (ctypes.c_size_t * 100000)()
    assert lib.begin() == 0
    end = process_time()+8
    while process_time()<end:
        fn(doc)
    n = lib.stop(pcs)
    counts = Counter(pc-base for pc in pcs[:n] if lo <= pc < hi)
    lines = subprocess.check_output(['addr2line','-fe',str(mod),*map(hex, counts)],text=True).splitlines()
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out(['offset','function','location','samples'])
    out(['','outside','',n-sum(counts.values())])
    for i,(pc,count) in enumerate(counts.items()):
        out([hex(pc),lines[2*i],Path(lines[2*i+1]).name.split()[0],count])

if __name__=='__main__':
    profile()
