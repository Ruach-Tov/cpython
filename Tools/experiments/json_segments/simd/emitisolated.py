"""Preallocated output, exact float object pointers, no planning or allocation."""
import csv,gc,sys,random,time,statistics as st,itertools,json,os,ctypes as ct
from emitinputs import payload
from emptybench import pin
pin()
gc.disable()
cpu=min(os.sched_getaffinity(0))
rng=random.Random(378+cpu)
lib=ct.PyDLL('./emitprobe.so')
fns={'scalar':lib.scalar_objects,'vector':lib.emit_objects}
for fn in fns.values():
    fn.argtypes=[ct.c_void_p,ct.c_ssize_t,ct.c_void_p,ct.c_char_p,ct.c_size_t]
    fn.restype=ct.c_size_t
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['group','case','n','block','encoder','loops','ns','peak'])
for k in 'random whole eighths cents binary scientific mixed repeat'.split():
    n=4096
    x=payload(k,n)
    items=(ct.py_object*n)(*x)
    ref=json.dumps(x)[1:-1].encode('ascii')
    buf=ct.create_string_buffer(len(ref)+64)
    args=(items,n,ct.byref(buf,32),b', ',2)
    for fn in fns.values():
        ct.memset(buf,0xa5,len(buf))
        assert fn(*args)==len(ref)
        assert buf.raw==b'\xa5'*32+ref+b'\xa5'*32
    for block in range(31):
        orders=list(itertools.permutations(fns))*4
        rng.shuffle(orders)
        times={a:[] for a in fns}
        for order in orders:
            for key in order:
                fn=fns[key]
                t=time.perf_counter_ns()
                fn(*args)
                times[key].append(time.perf_counter_ns()-t)
        for key in times:w.writerow(['emit',k,n,block,key,1,st.median(times[key]),''])
