"""Check the formatter directly, including the sizing-only entry point."""
import ctypes as ct, json, math, struct, sys
import _json
def check(name):
    f=ct.CDLL('./'+name+'.so').json_decimal
    f.argtypes=[ct.c_double,ct.c_void_p]
    f.restype=ct.c_int
    buf=ct.create_string_buffer(40)
    def test(x):
        ref=json.dumps(x).encode()
        n=f(x,None)
        ct.memset(buf,0x55,40)
        m=f(x,ct.byref(buf,4))
        assert n==m==len(ref) and buf.raw==b'U'*4+ref+b'U'*(36-m),(x,n,m,ref,buf.raw)
    for e in range(2048):
        for fraction in (0,1,2,3,(1<<51)-1,1<<51,(1<<51)+1,(1<<52)-3,(1<<52)-2,(1<<52)-1):
            x=struct.unpack('>d',struct.pack('>Q',(e<<52)|fraction))[0]
            test(x)
            test(-x)
    for i in range(256):
        for base in (0,1,9999999,10000000):
            test(base+i/256)
    print(name,'41984 direct checks passed',file=sys.stderr)
if __name__=='__main__':
    for name in sys.argv[1:]:check(name)
