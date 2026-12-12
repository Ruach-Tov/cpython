"""Run independent randomized sweeps. Each process gets a fresh load order."""
import csv,sys,gc,json,time,random,os
from check import load,switch
from emptybench import pin
pin()
gc.disable()
cpu=min(os.sched_getaffinity(0))
rep=int(sys.argv[1])
rng=random.Random(4901+cpu+rep*100)
x=[{'id':i,'attributes':{},'tags':[],'errors':()} for i in range(256)]
ref=json.dumps(x)
order=list(range(int(sys.argv[2]) if len(sys.argv)>2 else 128))
rng.shuffle(order)
mods={}
for i in order:
    m=load(f'line{i}')
    switch(m)
    assert json.dumps(x)==ref
    mods[i]=m
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['cpu','rep','block','line','ns'])
def sample(i):
    switch(mods[i])
    json.dumps(x)
    json.dumps(x)
    t=time.thread_time_ns()
    for _ in range(6):json.dumps(x)
    return (time.thread_time_ns()-t)/6
for block in range(41):
    rng.shuffle(order)
    for i in order:
        w.writerow([cpu,rep,block,i,round(sample(i),1)])
    sys.stdout.flush()
