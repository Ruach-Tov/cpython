"""Compare the two C entry points with the v3 encoder already constructed."""
import csv,gc,sys,random,time,os,statistics as st,json
from utf8bench import v3,cases,m,reference
cpu=int(sys.argv[1])
os.sched_setaffinity(0,{cpu})
gc.disable()
enc=v3.make_encoder({},None,v3.encode_basestring,None,': ', ', ',False,False,True)
def via_str(x):
    return enc(x,0)[0].encode()
def direct(x):
    return m.try_utf8(x)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['case','n','block','v3_ns','direct_ns'])
rng=random.Random(5+cpu)
for k,n,x in cases():
    if k=='root':continue
    assert via_str(x)==direct(x)==reference(x)
    count=max(1,65536//n)
    for i in range(21):
        samples={via_str:[],direct:[]}
        orders=[(via_str,direct),(direct,via_str)]*2
        rng.shuffle(orders)
        for order in orders:
            for fn in order:
                t=time.perf_counter_ns()
                for _ in range(count):fn(x)
                samples[fn].append((time.perf_counter_ns()-t)/count)
        w.writerow([k,n,i,*[round(st.median(a),2) for a in samples.values()]])
