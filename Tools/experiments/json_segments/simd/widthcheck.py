"""Independent lane checks including subnormals, ties, layout changes, special values."""
import ctypes as ct,sys,math,struct,array,random,json
f=ct.CDLL('./vecprobe.so').check_widths
f.argtypes=[ct.c_void_p,ct.c_void_p,ct.c_size_t]
f.restype=None
count=0
def check(xs):
    global count
    xs=array.array('d',xs)
    n=len(xs)
    widths=(ct.c_uint64*n)()
    f(xs.buffer_info()[0],widths,n)
    for v,w in zip(xs,widths):
        expected=repr(v) if math.isfinite(v) else json.dumps(v)
        assert w==len(expected),(v,expected,w,len(expected),v.hex())
    count+=n
rng=random.Random(574)
def double(u):
    return struct.unpack('>d',struct.pack('>Q',u))[0]
cases=[0.,-0.,math.inf,-math.inf,math.nan,-math.nan]
for e in range(2048):
    for m in [0,1,2,3,2**51-1,2**51,2**51+1,2**52-3,2**52-2,2**52-1]:
        v=double((e<<52)|m)
        cases.extend((v,-v))
for i in range(-323,309):
    v=10.**i
    cases.extend([v,math.nextafter(v,0),math.nextafter(v,math.inf)])
for i in range(256):
    for k in [0,1,10000,9999999,10000000]:
        cases.extend([k+i/256,-k-i/256])
rng.shuffle(cases)
check(cases)
for n in range(1,34):check([i/8 for i in range(n)])
for _ in range(100): check(array.array('d',rng.randbytes(80000)))
print(count,'widths passed')
