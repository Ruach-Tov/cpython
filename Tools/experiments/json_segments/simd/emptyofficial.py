"""Balanced process blocks for pyperformance's EMPTY case. Requires official_dumps.py."""
from pathlib import Path
import os,random,sys,csv,subprocess,itertools,tempfile,hashlib
import pyperf
assert hashlib.sha256(Path('official_dumps.py').read_bytes().rstrip()).hexdigest()=='663e5ee7125ae8fc28c27ab3b65e022e53700af7abdedc366dcf14268a0d4194'
names=['stock','cdecimal','emptyfast']
orders=list(itertools.permutations(names))*3
random.Random(1212).shuffle(orders)
cpu=2 if 2 in os.sched_getaffinity(0) else min(os.sched_getaffinity(0))
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['block','order','encoder','v1','v2','v3','v4','v5'])
for name in names:
    Path(name+'_macro.py').write_bytes(Path('macro_json.py').read_bytes())
with tempfile.TemporaryDirectory() as d:
    for i,order in enumerate(orders):
        for j,name in enumerate(order):
            path=f'{d}/{i}-{j}.json'
            subprocess.run([sys.executable,name+'_macro.py','--cases','EMPTY',
                '-p','1','-n','5','-w','3','-l','16','--affinity',str(cpu),
                '-q','-o',path],stdout=subprocess.DEVNULL,check=True)
            v=pyperf.Benchmark.load(path).get_values()
            w.writerow([i,j,name,*[round(x*1e9/2000,3) for x in v]])
            sys.stdout.flush()
