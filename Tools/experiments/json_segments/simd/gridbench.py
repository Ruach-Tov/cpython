"""One independent process per pair, vCPU and repetition."""
from gridbuild import point,steps,stem,pairs
from emptybench import pin
from check import load,switch
import csv,gc,sys,os,time,json,random,itertools
pin()
gc.disable()
cpu=min(os.sched_getaffinity(0))
pair,rep=sys.argv[1:3]
rng=random.Random(730*int(rep)+cpu*5+pairs.index(pair))
payload=[{'id':i,'attributes':{},'tags':[],'errors':()} for i in range(256)]
probe=[['\\',1.25,{'🐈':None},True,(-1,)],[],{}]
ref=json.dumps(payload)
other=json.dumps(probe)
order=list(itertools.product(steps,repeat=2))
mods={}
rng.shuffle(order)
for xy in order:
    m=load(stem(point(pair,*xy)))
    switch(m)
    assert json.dumps(payload)==ref and json.dumps(probe)==other
    mods[xy]=m
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['cpu','pair','rep','round','x','y','ns'])
def measure(xy):
    switch(mods[xy])
    json.dumps(payload)
    json.dumps(payload)
    t=time.thread_time_ns()
    for _ in range(5):json.dumps(payload)
    return (time.thread_time_ns()-t)/5
for i in range(25):
    rng.shuffle(order)
    for x,y in order:w.writerow([cpu,pair,rep,i,x,y,round(measure((x,y)),1)])
    sys.stdout.flush()
