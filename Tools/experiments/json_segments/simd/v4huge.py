"""Independent balanced-order pyperf replication of the flagged HUGE case."""
from pathlib import Path
import random,sys,subprocess,pyperf,tempfile,csv
names=['realize','firstvec']
rng=random.Random(222)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','block','cpu','pos','name','loops','v1','v2','v3','v4','v5'])
orders=[(cpu,order) for cpu in (2,8) for order in (names,names[::-1])]*5
rng.shuffle(orders)
with tempfile.TemporaryDirectory() as d:
    for i,(cpu,order) in enumerate(orders):
        for pos,k in enumerate(order):
            filename=f'{d}/{i}_{k}.json'
            subprocess.run([sys.executable,k+'_macro.py','-p','1','-n','5','-w','2',
                            '-l','12','--affinity='+str(cpu),'-q','-o',filename,
                            '--cases','HUGE'],check=True,stdout=subprocess.DEVNULL)
            w.writerow(['HUGE',i,cpu,pos,k,12,*[round(t*1000,6) for t in pyperf.Benchmark.load(filename).get_values()]])
            sys.stdout.flush()
