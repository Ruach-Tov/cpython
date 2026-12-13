"""One warmed, separately measured batch per case. Run in disposable workers."""
import csv
import gc
import hashlib
import os
import subprocess
import sys
from compare import root, here


def worker(build):
    sys.path[:0] = [str(here.parents[1]), str(root/'inputs'), str(root.parents[1])]
    from workloads import schedule
    from measure import cases, digest
    from ensemble import holdouts
    import _requests
    if build=='adapter':
        import adapter
        import padding
        m = adapter.variant()
        padding.install(m)
        sys.modules['tabulate'] = m

    def suite():
        for _ in range(5):
            schedule()
        yield 'schedule', 1, lambda i: schedule()
        if build != 'adapter':
            for source in (cases,holdouts):
                for name,n,fn in source():
                    if not name.startswith('json_'):
                        yield name,n,fn
    for j in range(2):
        for name,n,fn in suite():
            def batch():
                return [fn(i) for i in range(n)]
            gc.collect(0)
            if not j:
                batch()
                continue
            data,count,volume = _requests.measure(batch)
            print(name,n,count,volume,digest(data))
            del data


if __name__=='__main__':
    if len(sys.argv)>1:
        worker(sys.argv[1])
    else:
        out=csv.writer(sys.stdout,lineterminator='\n').writerow
        out(['case','n','stock_calls','pipeline_calls','adapted_calls',
             'stock_bytes','pipeline_bytes','adapted_bytes','sha256'])
        stats={}
        for build in ('stock','pipeline','adapter'):
            path=os.environ['CONTROL' if build=='stock' else 'W']
            results=subprocess.check_output([path,'-X','pycache_prefix='+os.environ['CACHES']+'/'+build,
                                              __file__,build],text=True)
            for line in results.splitlines():
                name,n,calls,size,sha=line.split()
                stats.setdefault((name,n,sha),[]).append((int(calls)/int(n),int(size)/int(n)))
        assert len(stats)==20
        for (name,n,sha),items in stats.items():
            assert len(items)==(3 if name=='schedule' else 2)
            if len(items)==2:
                items.append(('',''))
            out([name,n,*[x for x,y in items],*[y for x,y in items],sha])
