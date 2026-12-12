"""Large-message socket check with larger transmission buffers."""
import csv, gc, os, random, socket, sys, time
from streambench import cases, receiver, send, encode, write_all, reference

def run(key,n,x):
    ref = reference(x)
    tx,rx = socket.socketpair()
    pid = os.fork()
    if not pid:
        tx.close()
        try:
            receiver(rx,ref,4+4*blocks,peer)
        except BaseException:
            os._exit(1)
        os._exit(0)
    rx.close()
    fd = tx.fileno()
    fs = [lambda:write_all(fd,[encode(x)])]
    fs.extend(lambda c=c:send(fd,x,c*1024) for c in (64,256,1024))
    for i in range(-1,blocks):
        times = [0]*4
        order = list(range(4))
        if i>=0:
            rng.shuffle(order)
        for j in order:
            start = time.perf_counter_ns()
            fs[j]()
            assert tx.recv(1)==b'K'
            times[j] = time.perf_counter_ns()-start
        if i>=0:
            w.writerow([key,i,*times])
    tx.close()
    assert os.waitpid(pid,0)[1]==0
    sys.stdout.flush()

if __name__=='__main__':
    cpu,peer,blocks = map(int,sys.argv[1:4])
    os.sched_setaffinity(0,{cpu})
    gc.disable()
    rng = random.Random(190+cpu)
    w = csv.writer(sys.stdout,lineterminator='\n')
    w.writerow('case block direct k64 k256 k1024'.split())
    for key,n,x in cases():
        if n==int(sys.argv[4]) and key in ('inline','mixed','dense'):
            run(key,n,x)
