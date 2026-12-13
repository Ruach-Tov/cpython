"""Fresh processes. Add two explicit adapters and recheck selected renderers."""
import csv
import gc
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from time import process_time_ns
from run import here,radix,orders

tests={'schedule':6,'chart':12,'braille':1,'matrix':1}


def worker(k):
    if k:
        sys.path[:0]=[str(here.parent),str(here.parents[1])]
        from weave_cache import enable
        enable(*os.environ['PYTHONPATH'].split(os.pathsep)[:-1])
    if k==2:
        pipeline=radix/'pipeline'
        sys.path[:0]=[str(pipeline/'properties'),str(pipeline/'joins')]
        import adapter,padding,asciichartpy,recognize
        table=adapter.variant()
        padding.install(table)
        sys.modules['tabulate']=table
        path=asciichartpy.__file__
        module,sites=recognize.compile_module(Path(path).read_text(),'asciichartpy',path)
        assert len(sites)==1
        sys.modules['asciichartpy']=module
    sys.path[:0]=[str(radix/'inputs'),str(radix.parents[1])]
    from workloads import schedule
    from measure import digest
    from screen_probe import workloads
    with (radix.parent/'raw/coverage.csv').open() as f:
        expected={r['case']:r['sha256'] for r in csv.DictReader(f)}
    for j in range(-1,6):
        def cases():
            yield 'schedule',1,lambda i:schedule()
            for name,n,fn in workloads():
                if name in tests:
                    for _ in range(32):
                        fn(0)
                    yield name,n,lambda i:fn(i).encode()
        for name,n,fn in cases():
            gc.collect(0)
            print(name,flush=True)
            input()
            start=process_time_ns()
            for i in range(tests[name]):
                data=[fn(x) for x in range(n)]
                if i+1<tests[name]:
                    del data
            ns=(process_time_ns()-start)/(n*tests[name])
            if name=='schedule':
                assert hashlib.sha256(data[0]).hexdigest()=='1c22a97d96e50f00576161e884f475eaf57f71e4c2925b15536f75aed06d45ec'
            else:
                assert digest(data)==expected[name]
            del data
            print(ns,flush=True)


def run(cpu):
    os.sched_setaffinity(0,{cpu})
    ps=[subprocess.Popen([os.environ['W' if k else 'CONTROL'],'-X',
                          'pycache_prefix='+os.environ['CACHES']+('/compiler' if k else '/stock'),
                          __file__,'worker',str(k)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        for k in range(3)]
    out=csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case,cpu,round,order,stock_ns,compiler_ns,combined_ns'.split(','))
    for j in range(-1,6):
        for i,name in enumerate(tests):
            assert [p.stdout.readline().strip() for p in ps]==[name]*3
            order=orders[(cpu+i+j)%6]
            times=[0]*3
            for k in order:
                print('go',file=ps[k].stdin,flush=True)
                times[k]=float(ps[k].stdout.readline())
            if j>=0:
                out([name,cpu,j,''.join(map(str,order)),*times])
        sys.stdout.flush()
    for p in ps:
        assert p.wait()==0


if __name__=='__main__':
    if sys.argv[1]=='worker':
        worker(int(sys.argv[2]))
    else:
        run(int(sys.argv[1]))
