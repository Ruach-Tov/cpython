"""Frozen 30 cases plus printer. One CPU per trio, all six worker orders."""
import csv
import gc
import hashlib
from itertools import permutations
import os
from pathlib import Path
import subprocess
import sys
from time import process_time_ns

here = Path(__file__).resolve().parent
radix = here.parents[5]
builds = ('stock','pipeline','compiler')
orders = list(permutations(range(3)))


def worker(build, audit):
    import dis
    assert ('WEAVE_ARITH' in dis.opmap) == (build!='stock')
    if build=='compiler':
        sys.path[:0]=[str(here.parent),str(here.parents[1])]
        from weave_cache import enable, stats
        from link import Site
        roots = os.environ["PYTHONPATH"].split(os.pathsep)
        enable(*(roots if os.getenv("WEAVE_BROAD_AUDIT") and audit else roots[:-1]))
    sys.path[:0]=[str(radix/'inputs'),str(radix.parents[1])]
    from workloads import schedule
    from measure import cases,digest
    from ensemble import holdouts
    expected={}
    for f in [radix.parent/'raw/coverage.csv']+[
            radix.parents[2]/'data_ensemble'/(s+'-life.csv') for s in ('dev','holdout')]:
        with f.open() as fp:
            for r in csv.DictReader(fp):
                expected[r['case']]=r['sha256']
    def suite():
        yield 'schedule',1,lambda i:schedule()
        yield from cases()
        yield from holdouts()
    if audit:
        import _requests
        out=csv.writer(sys.stdout,lineterminator='\n').writerow
        out('case,n,calls,bytes,hits,misses'.split(','))
    for j in range(-1,1 if audit else 6):
        for name,n,fn in suite():
            def batch():
                return [fn(i) for i in range(n)]
            reps=dict(schedule=4,prompt=32,integer=8,logging=8,tqdm=3,figlet=4,
                      chart=6,jinja=5).get(name,4 if n>=2048 else 1)
            gc.collect(0)
            if audit:
                if build=='compiler':
                    sites=[x for m in tuple(sys.modules.values()) if type(m) is type(sys)
                           for x in tuple(vars(m).values()) if type(x) is Site]
                    for site in sites:
                        site.hits=site.misses=0
                data,count,size=_requests.measure(batch)
                if j==0:
                    hits,misses=(sum(s.hits for s in sites),sum(s.misses for s in sites)) if build=='compiler' else (0,0)
                    out([name,n,count/n,size/n,hits,misses])
            else:
                print(name,flush=True)
                input()
                t=process_time_ns()
                for k in range(reps):
                    data=batch()
                    if k+1<reps:
                        del data
                ns=(process_time_ns()-t)/(n*reps)
            if name=='schedule':
                assert hashlib.sha256(data[0]).hexdigest()=='1c22a97d96e50f00576161e884f475eaf57f71e4c2925b15536f75aed06d45ec'
            else:
                assert digest(data)==expected[name],name
            del data
            if not audit:
                print(ns,flush=True)
    if build=='compiler':
        print(stats,file=sys.stderr)
        if audit:
            print([(s.code.co_filename.split('/')[-1],s.code.co_qualname,s.links) for s in sites],file=sys.stderr)


def run(cpu):
    os.sched_setaffinity(0,{cpu})
    procs=[]
    for k in builds:
        path=os.environ['CONTROL' if k=='stock' else 'W']
        procs.append(subprocess.Popen([path,'-X','pycache_prefix='+os.environ['CACHES']+'/'+k,
                       __file__,'worker',k],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True))
    out=csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case,cpu,round,order,stock_ns,pipeline_ns,compiler_ns'.split(','))
    for j in range(-1,6):
        for i in range(31):
            names={p.stdout.readline().strip() for p in procs}
            assert len(names)==1 and '' not in names,names
            name=names.pop()
            order=orders[(j+i+cpu)%6]
            times=[0]*3
            for k in order:
                p=procs[k]
                print('go',file=p.stdin,flush=True)
                times[k]=float(p.stdout.readline())
            if j>=0:
                out([name,cpu,j,''.join(map(str,order)),*times])
        sys.stdout.flush()
    for p in procs:
        assert p.wait()==0


if __name__=='__main__':
    if sys.argv[1] in ('worker','audit'):
        worker(sys.argv[2],sys.argv[1]=='audit')
    else:
        run(int(sys.argv[1]))
