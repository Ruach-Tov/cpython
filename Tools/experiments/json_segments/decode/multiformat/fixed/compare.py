"""Compare pinned persistent workers with paired calls and output checks."""
import csv
import hashlib
import os
import random
from statistics import median
import subprocess
import sys
from time import process_time_ns


def cases(full):
    return ([(case,t) for case in ('fixed','early','late','scientific')
             for t in ('float32','float64')] if full else [('fixed','float32')])


def worker(name, full):
    import runpy
    jobs = runpy.run_path('sample_fixed.py')['jobs']
    for case,dtype in cases(full):
        doc, fns = jobs(case,dtype,name=='v1')
        print(*(hashlib.sha256(fn(doc).tobytes()).hexdigest() for fn in fns),flush=True)
        for line in sys.stdin:
            if line.strip() == 'next':
                break
            cpu,mode = map(int,line.split())
            os.sched_setaffinity(0,{cpu})
            fn = fns[mode]
            start = process_time_ns()
            for _ in range(4):
                fn(doc)
            print((process_time_ns()-start)//4,flush=True)


def compare(names,seed,full):
    rng = random.Random(seed)
    procs = []
    for name in names:
        py = '../arrays' if name == 'v1' else '.'
        env = dict(os.environ,PYTHONPATH=f'{name}:{py}:../output',OPENBLAS_NUM_THREADS='1')
        procs.append(subprocess.Popen([sys.executable,'-P',__file__,'worker',name,str(int(full))],
                     env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
    write = csv.writer(sys.stdout,lineterminator='\n').writerow
    report = csv.writer(sys.stderr,lineterminator='\n').writerow
    write(['case','dtype','cpu','round','mode',*names])
    report(['case','dtype','mode','reference','candidate','ratio','min','max'])
    for case,dtype in cases(full):
        checks = [p.stdout.readline().strip() for p in procs]
        assert checks[0] and len(set(checks))==1,checks
        for mode in (0,1):
            label = [case,dtype,'transform' if mode else 'parse']
            by_cpu = []
            for cpu in range(1,6):
                rows = []
                for i in range(18 if full else 32):
                    times = [0]*len(procs)
                    for k in rng.sample(range(len(procs)),len(procs)):
                        p = procs[k]
                        print(cpu,mode,file=p.stdin,flush=True)
                        times[k] = int(p.stdout.readline())
                    write([*label[:2],cpu,i,label[2],*times])
                    rows.append(times)
                by_cpu.append(rows)
            for i in range(min(2,len(names)-1)):
                for j in range(i+1,len(names)):
                    ratios = [median(r[i]/r[j] for r in rows) for rows in by_cpu]
                    report([*label,names[i],names[j],*[round(fn(ratios),4) for fn in (median,min,max)]])
        for p in procs:
            print('next',file=p.stdin,flush=True)
    for p in procs:
        assert p.wait()==0


if __name__=='__main__':
    if sys.argv[1]=='worker':
        worker(sys.argv[2],int(sys.argv[3]))
    else:
        compare(sys.argv[3:],int(sys.argv[2]),sys.argv[1]=='full')
