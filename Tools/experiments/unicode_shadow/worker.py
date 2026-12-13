"""Measure one invocation of each registered pyperformance workload."""
import os,sys,subprocess,gc,runpy,functools,resource
from pathlib import Path
sys.path.extend(os.environ['PROBE_LIBS'].split(os.pathsep))
import pyperf
out=Path(sys.argv[1]).resolve()
script=Path(sys.argv[2]).resolve()
sys.path.insert(0,str(script.parent))
sys.argv=sys.argv[2:]
resource.setrlimit(resource.RLIMIT_AS,(1400<<20,1400<<20))
def sample(name,fn):
    gc.collect()
    os.environ['STR_REPORT']=str(out/(name+'.trace'))
    probe=sys._str_life
    probe(True)
    try:
        fn()
    finally:
        n,b,lost,rows=probe(False)
    assert not lost and sum(r[5] for r in rows)==n
def regular(self,name,fn,*args,**kw):
    sample(name,functools.partial(fn,*args))
def timed(self,name,fn,*args,**kw):
    sample(name,functools.partial(fn,1,*args))
def asynchronous(self,name,fn,*args,**kw):
    import asyncio
    with asyncio.Runner() as loop:
        sample(name,lambda:loop.run(fn(*args)))
def command(self,name,cmd):
    subprocess.run(cmd,check=True,env=dict(os.environ,STR_BOOT='1',STR_REPORT=str(out/(name+'.trace'))))
pyperf.Runner.bench_func=regular
pyperf.Runner.bench_time_func=timed
pyperf.Runner.bench_async_func=asynchronous
pyperf.Runner.bench_command=command
if out.name=='dask':
    import dask.distributed as dd
    dd.Scheduler=functools.partial(dd.Scheduler,host='127.0.0.1')
    dd.Worker=functools.partial(dd.Worker,host='127.0.0.1')
if out.name=='sphinx':
    sys.path.insert(0,str(Path('sdeps').resolve()))
import builtins
runpy.run_path(str(script),run_name='__main__',init_globals={'__builtins__':builtins})

