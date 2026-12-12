"""Blocking writer timings in ns. Run with sender CPU, peer CPU and blocks."""
import csv, gc, os, random, socket, sys, time, tracemalloc
from streamio import send
from gatherio import parts, write_all
from utf8check import encode, reference
from utf8bench import receiver

names = ['direct','gather','k4','k64']

def cases():
    for n in (1024,65536,1048576,8388608):
        s = 'a'*n
        half = s[:n//2]
        yield 'inline',n,dict(msg=half+'🐈'+half)
        yield 'mixed',n,dict(a=half,b=half+'🐈',c='z'*1024)
        if n in (65536,1048576):
            yield 'separate',n,dict(msg=s,cat='🐈')
            yield 'dense',n,dict(msg='🐈'*(n//4))
            yield 'escaped',n,dict(msg=('a'*62+'\n"')*(n//64),cat='🐈')

def writers(fd,x):
    return [lambda:write_all(fd,[encode(x)]),lambda:write_all(fd,parts(x)),
            lambda:send(fd,x,4096),lambda:send(fd,x,65536)]

def run(key,n,x):
    ref = reference(x)
    null = writers(dev,x)
    peaks = []
    for f in null:
        f()
        tracemalloc.start()
        f()
        peaks.append(tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
    if n>1048576:
        w.writerow([key,n,len(ref),*peaks,-1,*(['']*8)])
        return
    tx,rx = socket.socketpair()
    pid = os.fork()
    if not pid:
        tx.close()
        try:
            receiver(rx,ref,4+4*blocks,peer)
        except BaseException:
            import traceback
            traceback.print_exc()
            os._exit(1)
        os._exit(0)
    rx.close()
    sock = writers(tx.fileno(),x)
    def acknowledged(f):
        f()
        assert tx.recv(1)==b'K'
    for f in sock:
        acknowledged(f)
    for i in range(blocks):
        row = [key,n,len(ref),*peaks,i]
        for fs in (null,sock):
            order = list(range(4))
            rng.shuffle(order)
            times = [0]*4
            loops = max(1,65536//n)
            for k in order:
                f = fs[k]
                start = time.perf_counter_ns()
                if fs is sock:
                    acknowledged(f)
                    times[k] = time.perf_counter_ns()-start
                else:
                    for _ in range(loops):
                        f()
                    times[k] = round((time.perf_counter_ns()-start)/loops,1)
            row.extend(times)
        w.writerow(row)
    tx.close()
    assert os.waitpid(pid,0)[1]==0
    sys.stdout.flush()

if __name__=='__main__':
    cpu,peer,blocks = map(int,sys.argv[1:])
    os.sched_setaffinity(0,{cpu})
    gc.disable()
    rng = random.Random(841+cpu)
    dev = os.open(os.devnull,os.O_WRONLY)
    w = csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['case','n','bytes',*[k+'_peak' for k in names],'block',
                *['null_'+k for k in names],*['sock_'+k for k in names]])
    jobs = list(cases())
    rng.shuffle(jobs)
    for job in jobs:
        run(*job)
    os.close(dev)
