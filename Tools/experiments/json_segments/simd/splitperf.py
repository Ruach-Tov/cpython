"""Balanced fresh pyperf workers for the original tagged paths and split."""
from pathlib import Path
import csv,hashlib,itertools,random,subprocess,sys,tempfile,pyperf
assert hashlib.sha256(Path('official_dumps.py').read_bytes().rstrip()).hexdigest()=='663e5ee7125ae8fc28c27ab3b65e022e53700af7abdedc366dcf14268a0d4194'
names=['realize','firstvec','split']
for k in names:
    Path(k+'_macro.py').write_bytes(Path('macro_json.py').read_bytes())
rng=random.Random(753)
orders=list(itertools.product([2,8],itertools.permutations(names)))
rng.shuffle(orders)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow('case block cpu pos name loops v1 v2 v3 v4 v5'.split())
with tempfile.TemporaryDirectory() as d:
    for i,(cpu,order) in enumerate(orders):
        for case,loops in rng.sample([('HUGE',12),('ALL',3)],2):
            for pos,k in enumerate(order):
                fn=f'{d}/{case}_{i}_{k}.json'
                subprocess.run([sys.executable,k+'_macro.py','-p','1','-n','5','-w','2',
                                '-l',str(loops),'--affinity='+str(cpu),'-q','-o',fn,
                                *([] if case=='ALL' else ['--cases',case])],
                               check=True,stdout=subprocess.DEVNULL)
                w.writerow([case,i,cpu,pos,k,loops,*[round(t*1000,6) for t in pyperf.Benchmark.load(fn).get_values()]])
                sys.stdout.flush()
