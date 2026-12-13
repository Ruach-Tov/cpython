import os,sys,tomllib,subprocess as sp,concurrent.futures as cf
from pathlib import Path
base=Path('suite/pyperformance/data-files/benchmarks')
python=Path('Python-3.12.10/python').resolve()
out=Path('runs')
out.mkdir(exist_ok=True)
def run(line):
    name,meta=line.split()
    folder=base/('bm_'+(meta.split(':')[1][:-1] if ':' in meta else name))
    p=folder/(f'bm_{name}.toml' if ':' in meta else 'pyproject.toml')
    cfg=tomllib.loads(p.read_text())['tool']['pyperformance']
    dest=out/name
    dest.mkdir(exist_ok=True)
    if (dest/'complete').exists():return
    for t in dest.glob('*.trace'):t.unlink()
    cmd=[python,'-S','worker.py',dest,folder/'run_benchmark.py',*cfg.get('extra_opts',[])]
    try:
        r=sp.run(cmd,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=180,
                  env=dict(os.environ,PYTHONHASHSEED='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'))
        msg=r.stdout.decode(errors='replace')[-1500:]
        ok=not r.returncode and 'Traceback' not in msg and any(dest.glob('*.trace'))
    except sp.TimeoutExpired:
        ok=False
        msg='Timeout'
    (dest/('complete' if ok else 'error')).write_text(msg)
    if ok:(dest/'error').unlink(missing_ok=True)
    print(name,'ok' if ok else (msg.strip().split('\n')[-1] or 'no samples'),flush=True)
lines=[line for line in (base/'MANIFEST').read_text().splitlines() if '<local' in line and not line.startswith('#')]
if len(sys.argv)>1:lines=[x for x in lines if x.split()[0] in sys.argv[1:]]
with cf.ThreadPoolExecutor(max_workers=3) as pool:
    list(pool.map(run,lines))

