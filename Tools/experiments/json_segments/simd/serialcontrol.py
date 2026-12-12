"""Replay prebuilt output to isolate write boundaries. No encoding in timers."""
import csv, os, socket, sys, random, time, resource
from streambench import receiver, cases, reference, write_all

def replay(x,blocks,peer):
    data=reference(x)
    view=memoryview(data)
    tx,rx=socket.socketpair()
    fd=tx.fileno()
    chunks=[len(data),65536,131072,262144,524288,1048576,2097152]
    plans=[[[view[i:i+c]] for i in range(0,len(data),c)] for c in chunks]
    pid=os.fork()
    if not pid:
        tx.close()
        try:
            receiver(rx,data,len(plans)*(blocks+1),peer)
        except BaseException:
            os._exit(1)
        os._exit(0)
    rx.close()
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow('block chunk ns cpu_ns switches'.split())
    for i in range(-1,blocks):
        order=list(range(len(plans)))
        rng.shuffle(order)
        for k in order:
            ru=resource.getrusage(0)
            cpu=time.process_time_ns()
            start=time.perf_counter_ns()
            for v in plans[k]:
                write_all(fd,v)
            assert tx.recv(1)==b'K'
            elapsed=time.perf_counter_ns()-start
            work=time.process_time_ns()-cpu
            if i>=0:
                w.writerow([i,chunks[k],elapsed,work,resource.getrusage(0).ru_nvcsw-ru.ru_nvcsw])
    tx.close()
    assert os.waitpid(pid,0)[1]==0

if __name__=='__main__':
    cpu,peer,blocks=map(int,sys.argv[1:])
    rng=random.Random(671+cpu)
    os.sched_setaffinity(0,{cpu})
    replay(next(x for key,n,x in cases() if n==8388608 and key=='inline'),blocks,peer)
