"""Independent processes for each import and paired steady-state CPU runs."""
import csv
import gc
import hashlib
import importlib.util
import math
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import process_time_ns as clock


def worker(enabled, cold, time_render):
    root = Path(importlib.util.find_spec('plotille').origin).parent
    start = clock()
    if enabled:
        from weave_cache import enable, stats
        enable(root)
    ready = clock()
    import plotille
    loaded = clock()
    if enabled:
        assert stats['compiled' if cold else 'cached'] == 12, stats
        assert ('analyze' in sys.modules)==cold
        from link import Site
        site, = [s for s in vars(plotille._canvas).values() if type(s) is Site]
    c = plotille._canvas.Canvas(64,20)
    times=[]
    for i in range(3):
        t=clock()
        text=c.plot()
        times.append(clock()-t)
        assert text=='\n'.join(['⠀'*64]*20)
    if enabled:
        assert site.links==1 and site.hits==2
    print(ready-start, loaded-ready,*times,flush=True)
    if not time_render:
        return
    import _requests
    series = [[10*math.sin((x+n)/7) for x in range(68)] for n in range(16)]
    def frames():
        return [plotille.plot(range(68),s,width=64,height=20).encode() for s in series]
    def check(data):
        h = hashlib.sha256()
        for x in data:
            h.update(len(x).to_bytes(8,'big'))
            h.update(x)
        assert h.hexdigest()=='a94296cc7840bc73ab0dd994dbe31ab030e1727a5c102f9ba8333521df119a5e'
    check(frames())
    if enabled:
        assert site.hits==18 and not site.misses
    for name,fn,n,count in [('plot',frames,16,1),('blank',c.plot,1,60)]:
        fn()
        data,calls,size=_requests.measure(fn)
        print(name,calls/n,size/n,flush=True)
        for _ in range(10):
            input()
            gc.collect(0)
            t=clock()
            for _ in range(count):
                data=fn()
            ns=(clock()-t)/(n*count)
            if n==16:
                check(data)
            print(ns,flush=True)
    if enabled:
        assert not site.misses and site.links==1


def run(cpu):
    os.sched_setaffinity(0,{cpu})
    cache = Path(os.environ['CACHES'])/f'cpu{cpu}'
    root = Path(importlib.util.find_spec('plotille').origin).parent
    out=csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case,round,first,base_ns,weave_ns,base_calls,weave_calls,base_bytes,weave_bytes'.split(','))
    def launch(k, cold, render):
        return subprocess.Popen([sys.executable,'-X',f'pycache_prefix={cache}',
                                 __file__,'worker',str(k),str(cold),str(render)],
                                stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    # Seed unrelated imports. Delete only Plotille bytecode in the trial prefix.
    for k in (0,1):
        p=launch(k,1,0)
        assert p.wait()==0
    for j in range(4):
        for cold in (1,0):
            if cold:
                for f in (cache/root.relative_to(root.anchor)).glob('*.pyc'):
                    f.unlink()
            order=(cpu+j+cold)%2
            startup=[None,None]
            for k in (order,1-order):
                p=launch(k,cold,0)
                startup[k]=list(map(int,p.stdout.readline().split()))
                assert p.wait()==0 and len(startup[k])==5
            for i,name in enumerate(('hook','import','first','second','third')):
                out(['cold_'+name if cold else 'warm_'+name,j,order,startup[0][i],startup[1][i],'','','',''])
            out(['cold_total' if cold else 'warm_total',j,order,
                 sum(startup[0][:2]),sum(startup[1][:2]),'','','',''])
            sys.stdout.flush()
    workers=[launch(k,0,1) for k in (0,1)]
    for p in workers:
        assert p.stdout.readline()
    for name in ('plot','blank'):
        a,b=[p.stdout.readline().split() for p in workers]
        assert a[0]==b[0]==name
        for j in range(10):
            first=(j+cpu)%2
            times=[0,0]
            for k in (first,1-first):
                p=workers[k]
                print('go',file=p.stdin,flush=True)
                times[k]=float(p.stdout.readline())
            out([name,j,first,*times,a[1],b[1],a[2],b[2]])
    for p in workers:
        assert p.wait()==0


def report():
    blocks=[]
    for i in range(1,6):
        with open(f'cpu-{i}.csv') as f:
            blocks.append(list(csv.DictReader(f)))
    out=csv.writer(sys.stdout,lineterminator='\n').writerow
    out('case,base_us,weave_us,median_paired_delta_us,speedup,low,high'.split(','))
    for name in dict.fromkeys(r['case'] for r in blocks[0]):
        groups=[[r for r in block if r['case']==name] for block in blocks]
        assert all(len(g)==(10 if name in ('plot','blank') else 4) for g in groups)
        pairs=[(float(r['base_ns']),float(r['weave_ns'])) for g in groups for r in g]
        ratios=[median(float(r['base_ns'])/float(r['weave_ns']) for r in g) for g in groups]
        out([name,round(median(x for x,y in pairs)/1000,3),round(median(y for x,y in pairs)/1000,3),
             round(median(y-x for x,y in pairs)/1000,3),*[round(f(ratios),4) for f in (median,min,max)]])


if __name__=='__main__':
    if len(sys.argv)==1:
        report()
    elif sys.argv[1]=='worker':
        worker(*map(int,sys.argv[2:]))
    else:
        run(int(sys.argv[1]))
