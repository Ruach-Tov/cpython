"""Check the most pronounced 2x2 interaction from each discovery surface."""
from gridstats import *
from gridbuild import point,stem
from check import load,switch
from emptybench import pin
import os,json,time,random,itertools,gc,sys
pin()
gc.disable()
cpu=min(os.sched_getaffinity(0))
rng=random.Random(22453+cpu)
x=[{'id':i,'attributes':{},'tags':[],'errors':()} for i in range(256)]
ref=json.dumps(x)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['pair','cpu','block','x0','x1','y0','y1','a','b','c','d'])
repeat='--repeat' in sys.argv
if repeat:rng.seed(73916+cpu)
for pair in (['VE'] if repeat else pairs):
    # Median polish residual extremes after aggregating six sessions.
    z=np.median([read(pair,r,c) for r in (1,2) for c in cpus],axis=0)
    r=split(z)[1]
    # Maximize the difference between two row contrasts.
    def contrast(i,j):
        d=r[i]-r[j]
        return np.ptp(d),i,j,int(d.argmax()),int(d.argmin())
    _,i,j,h,k=max(contrast(i,j) for i,j in itertools.combinations(range(16),2))
    pts=[(h,i),(k,i),(h,j),(k,j)]
    mods=[None]*4
    indices=list(range(4))
    if repeat:rng.shuffle(indices)
    for index in indices:
        u,v=pts[index]
        m=load(stem(point(pair,u*4,v*4)))
        switch(m)
        assert json.dumps(x)==ref
        mods[index]=m
    for block in range(161 if repeat else 61):
        order=list(range(4))
        rng.shuffle(order)
        times=[[] for _ in mods]
        for shift in range(4):
            for idx in order[shift:]+order[:shift]:
                switch(mods[idx])
                json.dumps(x)
                json.dumps(x)
                t=time.thread_time_ns()
                for _ in range(6):json.dumps(x)
                times[idx].append((time.thread_time_ns()-t)/6)
        w.writerow([pair,cpu,block,h*4,k*4,i*4,j*4,*np.median(times,axis=1).round(2)])
