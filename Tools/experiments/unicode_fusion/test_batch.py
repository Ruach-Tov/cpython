"""Exercise partial vectors, mask keys, allocation fallback and lifetime."""
import json, random
from _common import native
rng=random.Random(19)
checks=0
def check(x,suffix=''):
    global checks
    plain=''.join(s[1:-1] for s in x)
    ref=json.encoder.encode_basestring(plain)+suffix
    for b in [False,True]:
        assert native(b,b'qset',x,suffix)==(ref.encode() if b else ref)
    checks+=1

for n in range(258):
    for chars in ('a','\n','\0','\v\n\t"\\\x7f\r\x1f','z'*67+'\n\0'):
        fields=['['+''.join(rng.choices(chars,k=n))+']' for _ in range(16)]
        check(fields)
    check(fields,'猫')
for count in (15,16,63,64,65,128,257,999,15984):
    x=['['+'x'*rng.randrange(1,257)+']' for _ in range(count)]
    for i in (0,1,14,15,62,63,64,count-1):
        if i<count:
            x[i]='['+('a'*63+'\n')*4+']'
            check(x)
    check(tuple(x))
    check(x+['[🐈]'])
    check(x+['['+'z'*257+']'])
    assert native(True,b'qse',x+[object()]) is None
    ref=json.encoder.encode_basestring(''.join(s[1:-1] for s in x))
    assert native(False,b'qseqse',x,x)==ref*2
for count in [16384,16385]:
    check(['['+('a'*i+'\n')*4+']' for i in [63]*count])
for _ in range(100):
    x=['','[','[]']+['['+''.join(rng.choices('a'*20+'\n\t\x00\x0b"\\',k=rng.randrange(257)))+']' for _ in range(150)]
    check(x)
    check(x,'🐈')
print(checks,'batch cases passed in str and bytes')
