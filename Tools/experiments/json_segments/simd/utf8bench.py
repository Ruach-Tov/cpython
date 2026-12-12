"""Complete UTF-8 bytes and socketpair latency, in ns per document."""
import csv,os,random,json,_json,gc,socket,statistics as st,sys,time,tracemalloc
from check import load,switch
from utf8check import m,encode,reference
v3=load('realize')
mods={'stock':_json,'v3':v3,'direct':_json}
def cases():
    for n in (1024,65536,1048576):
        plain='a'*n
        mid=plain[:n//2]+'🐈'+plain[n//2:]
        yield 'ascii',n,{'msg':plain}
        yield 'inline',n,{'msg':mid}
        yield 'field',n,{'msg':plain,'cat':'🐈'}
        if n==65536:
            yield 'first',n,{'msg':'🐈'+plain}
            yield 'last',n,{'msg':plain+'🐈'}
            yield 'escaped',n,{'msg':('x'*62+'\n"')*(n//64)+'🐈'}
            yield 'dense',n,{'msg':'🐈'*n}
            yield 'latin',n,{'msg':'é'*n}
            yield 'cjk',n,{'msg':'漢'*n}
            yield 'root',n,mid
            yield 'records',n,[{'id':i,'name':'a'*64,'price':i/8,'note':'🐈' if i==511 else ''} for i in range(1024)]

def receiver(sock,ref,count,cpu):
    os.sched_setaffinity(0,{cpu})
    buf=bytearray(len(ref))
    view=memoryview(buf)
    for i in range(count):
        pos=0
        while pos<len(buf):
            n=sock.recv_into(view[pos:])
            if not n:raise EOFError
            pos+=n
        if i<3:assert buf==ref
        sock.sendall(b'K')

def run(key,n,x,mode,blocks):
    switch(_json)
    ref=reference(x)
    assert m.try_utf8(x)==ref
    peaks={}
    for name,mod in mods.items():
        switch(mod)
        fn=encode if name=='direct' else reference
        assert fn(x)==ref
        samples=[]
        for _ in range(3):
            tracemalloc.start()
            data=fn(x)
            samples.append(tracemalloc.get_traced_memory()[1])
            tracemalloc.stop()
            assert data==ref
            del data
        peaks[name]=st.median(samples)
    loops=1 if mode=='socket' else max(1,32768//n)
    tx=None
    if mode=='socket':
        tx,rx=socket.socketpair()
        pid=os.fork()
        if pid==0:
            tx.close()
            try:receiver(rx,ref,3+9*blocks,peer)
            except BaseException:
                import traceback
                traceback.print_exc()
                os._exit(1)
            os._exit(0)
        rx.close()
        for name,mod in mods.items():
            switch(mod)
            tx.sendall(encode(x) if name=='direct' else reference(x))
            assert tx.recv(1)==b'K'
    for i in range(blocks):
        times={a:[] for a in mods}
        order=list(mods)
        rng.shuffle(order)
        for j in range(3):
            for name in order[j:]+order[:j]:
                switch(mods[name])
                fn=encode if name=='direct' else reference
                start=time.perf_counter_ns()
                if tx is None:
                    for _ in range(loops):fn(x)
                else:
                    tx.sendall(fn(x))
                    if tx.recv(1)!=b'K':raise EOFError
                times[name].append((time.perf_counter_ns()-start)/loops)
        w.writerow([mode,key,n,len(ref),i,*[round(st.median(times[k]),1) for k in mods],
                    *[peaks[k] for k in mods]])
    sys.stdout.flush()
    if tx is not None:
        tx.close()
        assert os.waitpid(pid,0)[1]==0

if __name__=='__main__':
    cpu,peer,blocks=map(int,sys.argv[1:4])
    os.sched_setaffinity(0,{cpu})
    gc.disable()
    rng=random.Random(132+cpu)
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['mode','case','n','bytes','block',*mods,*[k+'_peak' for k in mods]])
    jobs=list(cases())
    rng.shuffle(jobs)
    for k,n,x in jobs:
        run(k,n,x,'bytes',blocks)
        if k in ('ascii','inline','field','records'):run(k,n,x,'socket',blocks)
