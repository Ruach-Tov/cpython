"""Within-process crossover controls. Times in ms per batch."""
import csv, gc, json, os, random, socket, statistics as st, sys, time, _json
import official_dumps as bench
from check import load, switch

cpu,peer,blocks=map(int,sys.argv[1:])
os.sched_setaffinity(0,{cpu})
gc.disable()
rng=random.Random(771+cpu)
r=random.Random(19)
v4=load('firstvec')
mods={'stock':_json,'new312':load('new312'),'realize':load('realize'),'firstvec':v4}
names=list(mods)
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['cpu','block','case','timer',*mods])
data={k:[(x,range(n))] for k in bench.CASES for x,n in [getattr(bench,k)]}
data['ALL']=sum(data.values(),[])
data['random4096']=[([r.random()*100 for _ in range(4096)],range(1))]
data['eighths4096']=[([i/8 for i in range(4096)],range(1))]
def dumps():
    return [json.dumps(x) for cases in data.values() for x,_ in cases]
refs=dumps()
for mod in mods.values():
    switch(mod)
    assert dumps()==refs
    bench.bench_json_dumps(data['ALL'])

def bytes_ref(x):
    return json.dumps(x,ensure_ascii=False).encode('utf-8')

def measure(key,funcs,block):
    order=rng.sample(names,len(names))
    samples={k:[] for k in names}
    for j in range(len(order)):
        for k in order[j:]+order[:j]:
            switch(mods[k])
            f=funcs[k]
            start=time.perf_counter_ns()
            t=time.thread_time_ns()
            f()
            thread=time.thread_time_ns()-t
            samples[k].append(((time.perf_counter_ns()-start)/1e6,thread/1e6))
    for j,timer in enumerate(('wall','thread')):
        w.writerow([cpu,block,key,timer,*[round(st.median(t[j] for t in times),6) for times in samples.values()]])

jobs={key:dict.fromkeys(names,lambda batch=batch:bench.bench_json_dumps(batch))
      for key,batch in data.items()}
def inputs(n):
    half='a'*(n//2)
    yield 'inline',{'msg':half+'🐈'+half}
    yield 'mixed',dict(a=half,b=half+'🐈',c='z'*1024)
    yield 'field',dict(msg='a'*n,cat='🐈')
    yield 'escaped',dict(msg=('a'*62+'\n"')*(n//64),cat='🐈')
for k,x in inputs(1048576):
    switch(_json)
    ref=bytes_ref(x)
    assert v4.try_utf8(x)==ref
    for mod in mods.values():
        switch(mod)
        assert bytes_ref(x)==ref
    funcs=dict.fromkeys(names,lambda x=x:bytes_ref(x))
    funcs['firstvec']=lambda x=x:v4.try_utf8(x)
    jobs['bytes_'+k]=funcs
for block in range(blocks):
    for key in rng.sample(list(jobs),len(jobs)):
        measure(key,jobs[key],block)
    sys.stdout.flush()

def socket_test(key,x):
    switch(_json)
    ref=bytes_ref(x)
    tx,rx=socket.socketpair()
    fd=tx.fileno()
    pid=os.fork()
    if not pid:
        tx.close()
        try:
            os.sched_setaffinity(0,{peer})
            buf=bytearray(len(ref))
            view=memoryview(buf)
            for i in range(4*(blocks+1)):
                pos=0
                while pos<len(buf):
                    n=rx.recv_into(view[pos:])
                    if not n: raise EOFError
                    pos+=n
                if i<4: assert buf==ref
                rx.sendall(b'K')
        except BaseException:
            os._exit(1)
        os._exit(0)
    rx.close()
    for block in range(-1,blocks):
        elapsed={}
        for k in rng.sample(names,len(names)):
            switch(mods[k])
            start=time.perf_counter_ns()
            if k=='firstvec':
                ok=v4.try_stream(fd,x,4198400)
                if not ok: raise ValueError('unsupported workload')
            else:
                tx.sendall(bytes_ref(x))
            ack=tx.recv(1)
            elapsed[k]=(time.perf_counter_ns()-start)/1e6
            assert ack==b'K'
        if block>=0:
            w.writerow([cpu,block,'socket_'+key,'wall',*[round(elapsed[k],6) for k in names]])
    tx.close()
    assert os.waitpid(pid,0)[1]==0
    sys.stdout.flush()

for key,x in inputs(8388608):
    if key in ('inline','mixed'):
        socket_test(key,x)
