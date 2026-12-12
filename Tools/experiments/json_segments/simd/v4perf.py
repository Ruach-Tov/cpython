"""Paired blocks of official pyperf workers. Run from the scratch build."""
from pathlib import Path
import random,sys,subprocess,pyperf,tempfile,csv,hashlib
assert hashlib.sha256(Path('official_dumps.py').read_bytes().rstrip()).hexdigest()=='663e5ee7125ae8fc28c27ab3b65e022e53700af7abdedc366dcf14268a0d4194'
names=['stock','new312','realize','firstvec']
for k in names:Path(k+'_macro.py').write_bytes(Path('macro_json.py').read_bytes())
rng=random.Random(20261212)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','block','cpu','pos','name','loops','v1','v2','v3','v4','v5'])
jobs={'ALL':3,'EMPTY':14,'SIMPLE':10,'NESTED':4,'HUGE':6}
with tempfile.TemporaryDirectory() as d:
    for i in range(int(sys.argv[1])):
        cpu=[2,8][i%2]
        for case in rng.sample(list(jobs),len(jobs)):
            loops=jobs[case]
            order=rng.sample(names,len(names))
            for pos,k in enumerate(order):
                filename=f'{d}/{case}_{i}_{k}.json'
                subprocess.run([sys.executable,k+'_macro.py','-p','1','-n','5','-w','2',
                                '-l',str(loops),'--affinity='+str(cpu),'-q','-o',filename,
                                *([] if case=='ALL' else ['--cases',case])],
                               check=True,stdout=subprocess.DEVNULL)
                w.writerow([case,i,cpu,pos,k,loops,*[round(t*1000,6) for t in pyperf.Benchmark.load(filename).get_values()]])
                sys.stdout.flush()
