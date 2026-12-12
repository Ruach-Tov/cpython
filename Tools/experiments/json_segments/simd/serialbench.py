"""Time a single synchronous sender with one separate draining peer."""
import csv, gc, os, socket, sys, random, time
from streambench import cases, receiver, send, encode, write_all, reference
from serialio import send as serial

def run(key,n,x):
    ref=reference(x)
    tx,rx=socket.socketpair()
    fd=tx.fileno()
    fs=[lambda:write_all(fd,[encode(x)]),
        lambda:send(fd,x,65536),lambda:serial(fd,x,65536),
        lambda:send(fd,x,1048576),lambda:serial(fd,x,1048576),
        lambda:serial(fd,x,2097152),lambda:serial(fd,x,4194304)]
    pid=os.fork()
    if not pid:
        tx.close()
        try:
            receiver(rx,ref,len(fs)*(blocks+1),peer)
        except BaseException:
            os._exit(1)
        os._exit(0)
    rx.close()
    for i in range(-1,blocks):
        order=list(range(len(fs)))
        if i>=0:
            rng.shuffle(order)
        for k in order:
            cpu=time.process_time_ns()
            t=time.perf_counter_ns()
            fs[k]()
            ack=tx.recv(1)
            elapsed=time.perf_counter_ns()-t
            work=time.process_time_ns()-cpu
            assert ack==b'K'
            if i>=0:
                w.writerow([key,n,i,names[k],elapsed,work])
    tx.close()
    assert os.waitpid(pid,0)[1]==0
    sys.stdout.flush()

if __name__=='__main__':
    cpu,peer,blocks=map(int,sys.argv[1:4])
    os.sched_setaffinity(0,{cpu})
    names='direct old64 new64 old1 new1 new2 new4'.split()
    rng=random.Random(175+cpu)
    gc.disable()
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow('case n block path ns cpu_ns'.split())
    for key,n,x in cases():
        if n==8388608:
            run(key,n,x)
