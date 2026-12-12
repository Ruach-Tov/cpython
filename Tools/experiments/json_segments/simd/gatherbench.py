"""Paired preparation and blocking socketpair measurements in ns."""
import csv, gc, os, random, socket, statistics, sys, time, tracemalloc
from gatherio import parts, write_all
from utf8check import encode, reference
from utf8bench import receiver

def cases():
    for n in (1024,65536,1048576):
        s='a'*n
        yield 'field',n,dict(msg=s,cat='🐈')
        yield 'inline',n,dict(msg=s[:n//2]+'🐈'+s[n//2:])
        yield 'ascii',n,dict(msg=s)
        if n>1024:
            yield 'sparse',n,dict(msg=s[:n//2]+'\n"'+s[n//2:],cat='🐈')
            yield 'many',n,{**{str(i):s[:n//16] for i in range(16)},'cat':'🐈'}

def run(key,n,x):
    ref=reference(x)
    def direct():
        return [encode(x)]
    def gather():
        return parts(x)
    peaks=[]
    for f in (direct,gather):
        samples=[]
        for _ in range(3):
            tracemalloc.start()
            v=f()
            samples.append(tracemalloc.get_traced_memory()[1])
            tracemalloc.stop()
            assert b''.join(v)==ref
            borrowed=sum(len(b) for b in v if type(b)!=bytes)
            count=len(v)
            del v
        peaks.append(statistics.median(samples))
    tx,rx=socket.socketpair()
    pid=os.fork()
    if not pid:
        tx.close()
        try:
            receiver(rx,ref,3+9*blocks,peer)
        except BaseException:
            import traceback
            traceback.print_exc()
            os._exit(1)
        os._exit(0)
    rx.close()
    fd=tx.fileno()
    send=[lambda:tx.sendall(encode(x)),lambda:write_all(fd,direct()),
          lambda:write_all(fd,gather())]
    for f in send:
        f()
        assert tx.recv(1)==b'K'
    for i in range(blocks):
        row=[key,n,len(ref),borrowed,count,*peaks,i]
        for fs in ([direct,gather],send):
            times=[[] for f in fs]
            loops=1 if fs is send else max(4,262144//n)
            order=list(range(len(fs)))
            rng.shuffle(order)
            for j in range(len(fs)):
                for k in order[j:]+order[:j]:
                    f=fs[k]
                    start=time.perf_counter_ns()
                    if fs is send:
                        f()
                        assert tx.recv(1)==b'K'
                    else:
                        for _ in range(loops):
                            f()
                    times[k].append((time.perf_counter_ns()-start)/loops)
            row.extend(round(statistics.median(t),1) for t in times)
        w.writerow(row)
    tx.close()
    assert os.waitpid(pid,0)[1]==0
    sys.stdout.flush()

if __name__=='__main__':
    cpu,peer,blocks=map(int,sys.argv[1:])
    os.sched_setaffinity(0,{cpu})
    gc.disable()
    rng=random.Random(321+cpu)
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow('case n bytes borrowed count direct_peak gather_peak block direct gather sendall single vector'.split())
    jobs=list(cases())
    rng.shuffle(jobs)
    for job in jobs:
        run(*job)
