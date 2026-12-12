import ctypes,os,csv,gc,json,random,sys,statistics as st,time
from emptybench import pin
from check import load,switch
pin()
gc.disable()
rng=random.Random(42)
w=csv.writer(sys.stdout,lineterminator='\n')
names=sys.argv[1:]
mods={k:load('toggle' if k in ('on','off') else k) for k in names}
if 'on' in names:
    mods['off']=mods['on']
    flag=ctypes.c_int.in_dll(ctypes.CDLL('./toggle.so'),'check_empty')
def select(a):
    if a in ('on','off'):flag.value=int(a=='on')
    switch(mods[a])
w.writerow(['case','block',*names])
cases={'records':[{'id':i,'attributes':{},'tags':[],'errors':()} for i in range(256)],
       'filled':[{'id':i,'attributes':{'a':1},'tags':['b'],'errors':(1,)} for i in range(256)],
       'small':[{'id':i,'x':i+1} for i in range(256)],
       'dicts':[{} for _ in range(512)],'lists':[[] for _ in range(512)],
       'tuples':[()]*512,'root':{},'mixed':[[{},[],()] for _ in range(256)]}
refs={k:json.dumps(x) for k,x in cases.items()}
for k,x in cases.items():
    if k not in os.getenv('CASES',','.join(cases)).split(','):continue
    for a in mods:
        select(a)
        assert json.dumps(x)==refs[k]
    n=max(2,70000//len(refs[k])) if k!='root' else 250
    def batch():
        t=time.thread_time_ns()
        for _ in range(n):json.dumps(x)
        return (time.thread_time_ns()-t)/n
    for i in range(int(os.getenv('BLOCKS','31'))):
        samples={a:[] for a in mods}
        order=names.copy()
        rng.shuffle(order)
        rotations=[order[j:]+order[:j] for j in range(len(order))]
        rotations*=max(1,10//len(order))
        rng.shuffle(rotations)
        for seq in rotations:
            for a in seq:
                select(a)
                samples[a].append(batch())
        w.writerow([k,i,*[round(st.median(samples[a]),2) for a in names]])
    sys.stdout.flush()
