"""Measure width and emission separately without Python calls per item."""
import ctypes as c,subprocess,random,time,array,statistics as st,sys,csv
from pathlib import Path
from numbench import payload
Path('widthloop.c').write_text("""
#include <stddef.h>
extern int json_decimal(double,char *);
size_t loop(double *a, size_t n, char *out) {
    size_t sum=0;
    for (size_t i=0;i<n;i++)
        sum+=json_decimal(a[i],out ? out+sum : NULL);
    return sum;
}
""")
mods={}
for k,obj in [('cpp',['decimal.o','-lstdc++']),('c',['decimal_c.c']),('portable',['decimal_c.c','-DPORTABLE_MULTIPLY']),('ir',['irdecimal.c','interval.o'])]:
    path='./width_'+k+'.so'
    subprocess.run(['gcc','-std=c11','-O3','-shared','-fPIC','widthloop.c',*obj,'-o',path],check=True)
    f=c.CDLL(path).loop
    f.argtypes=[c.c_void_p,c.c_size_t,c.c_void_p]
    f.restype=c.c_size_t
    mods[k]=f
rng=random.Random(34)
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(['case','variant','width_ns_per_value','emit_ns_per_value'])
for k in ['random','floats','whole','cents']:
    x=array.array('d',payload(k) if k in ('random','floats') else [i/(100 if k=='cents' else 1) for i in range(65536)])
    addr,n=x.buffer_info()
    buf=c.create_string_buffer(n*32)
    ref=''.join(map(repr,x)).encode()
    for f in mods.values():
        assert f(addr,n,None)==len(ref)==f(addr,n,buf)
        assert buf.raw[:len(ref)]==ref
    trials={(name,mode):[] for name in mods for mode in (0,1)}
    order=list(trials)
    for _ in range(21):
        rng.shuffle(order)
        for name,mode in order:
            dest=buf if mode else None
            start=time.perf_counter_ns()
            mods[name](addr,n,dest)
            trials[name,mode].append((time.perf_counter_ns()-start)/n)
    for name in mods:writer.writerow([k,name,*[round(st.median(trials[name,i]),2) for i in (0,1)]])
