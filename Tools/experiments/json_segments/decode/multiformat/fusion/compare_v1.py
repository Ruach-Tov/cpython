"""Separate processes for two versions of the private _unified extension."""
import csv
import hashlib
import os
import random
from statistics import median
import subprocess
import sys
from time import process_time_ns


def worker(old):
    import numpy as np
    from arrays import Matrix, project
    import runpy
    fixture = runpy.run_path('../arrays/benchmark.py')
    document, columns = fixture['document'], fixture['columns']
    for case in ('fixed','early','late','scientific'):
        doc = document(case)
        for dtype in ('float32','float64'):
            p = project(*[(k,'text',k) for k in columns],
                        where='keep' if case in ('early','late') else None)
            params = [(0.5 if i%2 else 2., -1.25) for i in range(len(columns)-1)] + [(1.,0.)]
            scale, bias = np.asarray(params, dtype=dtype).T.copy()
            read = Matrix(p, dtype=dtype)
            if old:
                def transform(doc):
                    x = read(doc)
                    x *= scale
                    x += bias
                    return x
            else:
                transform = Matrix(p,dtype=dtype,affine=dict(zip(columns,params)))
            def digest(x):
                return hashlib.sha256(x.tobytes()).hexdigest()
            print(case,dtype,digest(read(doc)),digest(transform(doc)),flush=True)
            for line in sys.stdin:
                if line.strip() == 'next':
                    break
                cpu, mode = map(int,line.split())
                os.sched_setaffinity(0,{cpu})
                fn = transform if mode else read
                start = process_time_ns()
                result = fn(doc)
                elapsed = process_time_ns()-start
                del result
                print(elapsed,flush=True)


def compare():
    rng = random.Random(124)
    jobs = []
    for mode, path in [('old','../arrays/portable:../arrays'),('new','hw:.')]:
        env = dict(os.environ, PYTHONPATH=path+':../output')
        jobs.append(subprocess.Popen([sys.executable,'-P',__file__,mode],
                    env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
    out = csv.writer(sys.stdout,lineterminator='\n').writerow
    out(['case','type','cpu','round','old_parse','new_parse','old_inplace','new_fused'])
    for _ in range(8):
        labels = [p.stdout.readline().split() for p in jobs]
        assert len(labels[0]) == 4 and labels[0] == labels[1], labels
        label = labels[0][:2]
        groups = [[],[]]
        for cpu in range(1,6):
            pair = [[],[]]
            for i in range(16):
                times = [0]*4
                for k in rng.sample(range(4),4):
                    p = jobs[k%2]
                    print(cpu,k//2,file=p.stdin,flush=True)
                    times[k] = int(p.stdout.readline())
                out([*label,cpu,i,*times])
                for j in range(2):
                    pair[j].append(times[2*j]/times[2*j+1])
            for j in range(2):
                groups[j].append(median(pair[j]))
        for name, group in zip(('parse','transform'),groups):
            print(*label,name,*[round(fn(group),4) for fn in (median,min,max)],file=sys.stderr)
        for p in jobs:
            print('next',file=p.stdin,flush=True)
    for p in jobs:
        assert p.wait()==0


if __name__ == '__main__':
    worker(sys.argv[1]=='old') if len(sys.argv)>1 else compare()
