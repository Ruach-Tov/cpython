"""Run pyperformance json_dumps unmodified with fresh pyperf workers."""
from pathlib import Path
import random,sys,subprocess,pyperf,tempfile,itertools,csv,hashlib
assert hashlib.sha256(Path('official_dumps.py').read_bytes().rstrip()).hexdigest()=='663e5ee7125ae8fc28c27ab3b65e022e53700af7abdedc366dcf14268a0d4194'
names=['stock','new312','bothfast']
for k in names:Path(k+'_macro.py').write_bytes(Path('macro_json.py').read_bytes())
rng=random.Random(898)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['block','pos','name','v1','v2','v3','v4','v5'])
orders=list(itertools.permutations(names))*2
rng.shuffle(orders)
with tempfile.TemporaryDirectory() as d:
    for i,order in enumerate(orders):
        for pos,k in enumerate(order):
            filename=f'{d}/{i}_{k}.json'
            subprocess.run([sys.executable,k+'_macro.py','-p','1','-n','5','-w','2',
                            '-l','4','--affinity=2','-q','-o',filename],check=True,stdout=subprocess.DEVNULL)
            w.writerow([i,pos,k,*[round(t*1000,5) for t in pyperf.Benchmark.load(filename).get_values()]])
            sys.stdout.flush()
