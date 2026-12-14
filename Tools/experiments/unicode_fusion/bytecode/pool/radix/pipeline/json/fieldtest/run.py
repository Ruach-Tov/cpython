import csv, hashlib, os, random, statistics, subprocess, sys, time
from pathlib import Path

def worker(mode):
    sys.path.insert(0,str(Path('deps').resolve()))
    if mode=='opt':
        path=Path(os.environ['LAZY']).resolve()
        sys.path.insert(0,str(path))
        here=os.getcwd()
        os.chdir(path)
        import reuse
        reuse.select('lazy')
        os.chdir(here)
        sys.path.pop(0)
    import _json,json,dis
    from cases import make
    assert (_json.__spec__.origin=='built-in') == (mode=='auto')
    assert hasattr(json.encoder,'_lazy_run') == (mode in ('auto','opt'))
    def digest(result):
        return hashlib.sha256(repr(result).encode()).hexdigest()
    for line in sys.stdin:
        op,*args=line.split()
        if op=='init':
            fn=make(args[0])
            for _ in range(6):result=fn()
            start=time.process_time_ns()
            for _ in range(4):result=fn()
            print(digest(result),max(1,(time.process_time_ns()-start)//4),flush=True)
        elif op=='time':
            cpu,n=map(int,args)
            os.sched_setaffinity(0,{cpu})
            fn()
            t=time.process_time_ns()
            for _ in range(n): result=fn()
            dt=time.process_time_ns()-t
            print(dt/n,digest(result),flush=True)
        elif op=='audit':
            # Untimed opcode census and Python control-flow observation.
            method=json.JSONEncoder.iterencode.__code__
            lines={i.positions.lineno for i in dis.get_instructions(method)
                   if i.opname.startswith('LOAD_FAST') and i.argval=='result'}
            counts=[0]*5
            def trace(frame,event,arg):
                c=frame.f_code
                if event=='call':
                    if c==json.dumps.__code__: counts[0]+=1
                    if c==method: counts[1]+=1
                    if '/deps/' in c.co_filename:
                        frame.f_trace_opcodes=True
                        frame.f_trace_lines=False
                    elif c!=method:return None
                elif event=='return' and c==method and frame.f_lineno in lines:
                    counts[2]+=1
                elif event=='opcode':
                    op=dis.opname[c.co_code[frame.f_lasti]]
                    if op=='BUILD_WEAVE': counts[3]+=1
                    if op in ('WEAVE_ARITH','WEAVE_PARSE'): counts[4]+=1
                return trace
            sys.settrace(trace)
            result=fn()
            sys.settrace(None)
            print(digest(result),*counts,flush=True)

def run(group,seed,rounds):
    labels=['stock','woven','opt','auto']
    exes=[os.environ['STOCK'],os.environ['TREE']+'/python',os.environ['TREE']+'/python','auto/python']
    rng=random.Random(seed)
    workers={k:subprocess.Popen([p,'-s',__file__,'worker',k],text=True,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,env=dict(os.environ,PYTHONPATH='',
            PYTHONHASHSEED='1',PYTHONPYCACHEPREFIX=str(Path('cache',k).resolve()),TZ='UTC',LC_ALL='C.UTF-8'))
            for k,p in zip(labels,exes)}
    def ask(k,cmd):
        p=workers[k]
        print(cmd,file=p.stdin,flush=True)
        line=p.stdout.readline()
        if not line:raise RuntimeError((k,cmd))
        return line.split()
    try:
        out=csv.writer(sys.stdout,lineterminator='\n').writerow
        out(['group','case','cpu','round','loops','hash','dumps','iter','guard_pass','build','math',*labels])
        for line in open('split.txt'):
            cohort,*names=line.split()
            if cohort!=group:continue
            for name in names:
                init=[ask(k,'init '+name) for k in labels]
                sig=init[0][0]
                assert all(x[0]==sig for x in init),(name,init)
                n=max(1,min(5000,round(2500000/statistics.median(int(x[1]) for x in init))))
                for cpu in range(1,7):
                    rows=[]
                    for i in range(rounds):
                        order=rng.sample(labels,4) if i%4==0 else order[1:]+order[:1]
                        times={}
                        for k in order:
                            t,d=ask(k,f'time {cpu} {n}')
                            assert d==sig,(name,k,i,d,sig)
                            times[k]=round(float(t),2)
                        rows.append([cohort,name,cpu,i,n,sig,*[times[k] for k in labels]])
                    if cpu==1:
                        d,*counts=ask('auto','audit')
                        assert d==sig
                    for r in rows:out(r[:6]+counts+r[6:])
                    sys.stdout.flush()
                print(name,*counts,file=sys.stderr,flush=True)
    finally:
        for p in workers.values(): p.stdin.close()
        for p in workers.values(): p.wait()
if __name__=='__main__':
    if sys.argv[1]=='worker':worker(sys.argv[2])
    else:run(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))
