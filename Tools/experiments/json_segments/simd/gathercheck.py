"""Differential, ownership and short write checks for the gather experiment."""
import gc, random, sys
from gatherio import m, parts, write_all
from utf8check import reference, result

rng=random.Random(841)
count=0
def check(x):
    global count
    assert result(lambda x:b''.join(parts(x)),x)==result(reference,x)
    count+=1

s='x'*65536
for n in (0,1,63,64,65,1023,1024,1025,1087,1088,1089,4095,4096,4097):
    for c in map(chr,range(128)):
        check({'a':'a'*n+c+'b'*1024,'🐈':'é漢'})
for _ in range(1500):
    a=''.join(rng.choices('abc"\n\\\x00\x1f\x7f',k=rng.randrange(75)))
    b=''.join(rng.choices('aéĀ漢🕯"\\\n\x00',k=rng.randrange(128)))
    check({a+s:s+a+s,b:b})
for n in range(4075,4100):
    check({'a':s,'b':'é'+'z'*n})
for n in (16,31,32,33,80):
    x={str(i):s for i in range(n)}
    assert (m.try_gather(x) is None)==(n>=32)
    check(x)

class S(str): pass
class D(dict): pass
for x in (D(a=s), {'k':S(s)}, {S('k'):s}, {'k':s,'b':1}, [s], {},
          {'k':s,'b':'\ud800'}, {'a':s,'b':'🐈'*2000}, {'q':'\0'*5000}):
    assert m.try_gather(x) is None
    check(x)

source='x'*rng.randrange(3000,4000)+'\n'+'y'*2048
x=dict(msg=source,cat='🐈')
ref=reference(x)
refs=sys.getrefcount(source)
v=m.try_gather(x)
assert len(v)==5 and sys.getrefcount(source)==refs+2
assert all(memoryview(p).readonly for p in v)
del v
assert sys.getrefcount(source)==refs
v=parts(x)
x.clear()
del source
gc.collect()
for limit in (1,8,9,10,1023,2048,4096,9999):
    dest=bytearray()
    def short(fd,vec):
        chunk=b''.join(vec)[:limit]
        dest.extend(chunk)
        return len(chunk)
    write_all(-1,v,short)
    assert dest==ref
try:
    write_all(-1,v,lambda fd,vec:0)
except OSError:
    pass
else:
    raise AssertionError
print(count,'differential cases plus ownership and short writes passed')
