"""Fresh-process checks with longer samples for selected cases."""
import csv
import gc
import os
import subprocess
import sys
from time import process_time_ns
from compare import root

selected = {'strings':16, 'float':4, 'jinja':6, 'matrix':1}


def worker():
    sys.path.insert(0,str(root.parents[1]))
    from measure import cases, digest
    from ensemble import holdouts
    from screen_probe import workloads
    expected = {}
    for path in [root.parent/'raw/coverage.csv',root.parents[2]/'data_ensemble/holdout-life.csv']:
        with path.open() as f:
            for row in csv.DictReader(f):
                expected[row['case']]=row['sha256']
    # Use the actual control code objects, skipping development to avoid consuming frames.
    cases.__globals__['development'] = lambda: ()
    tasks = {k:(n,fn) for src in (cases,holdouts) for k,n,fn in src() if k in selected}
    for j in range(-1,10):
        for k,count in selected.items():
            if k=='matrix':
                n,frame = next((n,f) for name,n,f in workloads() if name==k)
                for _ in range(32):
                    frame(0)
                fn = lambda i: frame(i).encode()
            else:
                n,fn = tasks[k]
            gc.collect(0)
            print(k,flush=True)
            input()
            t=process_time_ns()
            for i in range(count):
                data = [fn(x) for x in range(n)]
                if i+1<count:
                    del data
            ns=(process_time_ns()-t)/(count*n)
            assert digest(data)==expected[k]
            del data
            print(ns,flush=True)


def run():
    from statistics import median
    out=csv.writer(sys.stdout,lineterminator='\n').writerow
    out(['case','cpu','round','first','stock_ns','pipeline_ns'])
    ratios={k:[] for k in selected}
    for cpu in (5,4,3,2,1):
        os.sched_setaffinity(0,{cpu})
        ps=[subprocess.Popen([os.environ[key],'-X','pycache_prefix='+os.environ['CACHES']+'/'+sub,
                             __file__,'worker'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
            for key,sub in [('CONTROL','stock'),('W','pipeline')]]
        samples={k:[] for k in selected}
        for j in range(-1,10):
            for i,k in enumerate(selected):
                assert [p.stdout.readline().strip() for p in ps]==[k,k]
                first=(i+j+cpu)%2
                values=[0,0]
                for idx in (first,1-first):
                    p=ps[idx]
                    print('go',file=p.stdin,flush=True)
                    values[idx]=float(p.stdout.readline())
                if j>=0:
                    out([k,cpu,j,first,*values])
                    samples[k].append(values[0]/values[1])
        for p in ps:
            assert p.wait()==0
        for k in selected:
            ratios[k].append(median(samples[k]))
        sys.stdout.flush()
    for k,v in ratios.items():
        print(k,median(v),min(v),max(v),file=sys.stderr)


if __name__=='__main__':
    worker() if len(sys.argv)>1 else run()
