"""Use the same program in isolated stock and candidate interpreters."""
import json, sys, struct, hashlib, random, math
h=hashlib.sha256()
n=0
def record(x, **kw):
    global n
    try:
        result=json.dumps(x,**kw)
        assert type(result) is str
        if not kw and type(x) in (float,int) and (type(x) is int or math.isfinite(x)):
            assert result==repr(x),(x,result)
    except (ValueError,TypeError,OverflowError) as e:
        result=(type(e).__name__,str(e),getattr(e,'__notes__',None))
    h.update((repr(result)+'\n').encode())
    n+=1
class I(int):
    def __repr__(self): raise AssertionError
class F(float):
    def __repr__(self): raise AssertionError
vals=[None,True,False,0,1,-1,-0.,0.,1.25,5e-324,1e-5,1e15,1e16,
      sys.float_info.max,sys.float_info.min,math.inf,-math.inf,math.nan,I(17),F(2.)]
for x in vals:
    for opts in [{},{'allow_nan':False},{'indent':2},{'sort_keys':True},
                 {'check_circular':False},{'ensure_ascii':False},{'default':lambda _:0}]:
        record(x,**opts)
for base in (2,10):
    for i in range(100):
        for delta in (-1,0,1):
            for sign in (-1,1):record(sign*(base**i+delta))
rng=random.Random(231)
for i in range(100000):
    record(struct.unpack('>d',rng.randbytes(8))[0])
    record(rng.randrange(-(1<<65),1<<65))
sys.set_int_max_str_digits(640)
for x in (10**639,10**640,-10**640):record(x)
assert json.dumps([object()],default=lambda _:json.dumps(7))=='["7"]'
print(n,h.hexdigest())
