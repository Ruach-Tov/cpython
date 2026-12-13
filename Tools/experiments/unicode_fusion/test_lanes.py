"""Differential checks for lane boundaries, tape rollover and fallback."""
from _common import native
import json,random
rng=random.Random(242)
checks=0
def check(x):
    global checks
    ref=json.encoder.encode_basestring(''.join(s[1:-1] for s in x))
    assert native(True,b'qse',x)==ref.encode()
    assert native(False,b'qse',x)==ref
    checks+=1

for w in [16,32]:
    clean=['['+'a'*i+']' for i in [w]*131]
    for n in (15,16,17,18,19,20,63,64,65,66,67,127,128,129,130,131):
        check(clean[:n])
        for ch in ('\n','"','\\','\x01','\x0b','\x7f'):
            for pos in [0,w-1]:
                x=clean[:n]
                for i in {1,3,n-1,n-2,n-3, n//2}:
                    x[i]='['+'a'*pos+ch+'b'*(w-pos-1)+']'
                check(x)
        for tail in ('[🐈]','[é]','[x]','['+'a'*(48-w)+']'):
            check(clean[:n]+[tail])
        assert native(True,b'qse',clean[:n]+[object()]) is None
    for i in range(64):
        x=clean[:67]
        j,k=divmod(i,w)
        x[j]='['+'x'*k+'\n'+'x'*(w-1-k)+']'
        check(x)
        ref=json.encoder.encode_basestring(''.join(s[1:-1] for s in x))
        assert native(False,b'qset',x,'🐈')==ref+'🐈'
        assert native(True,b'qseqse',x,tuple(x))==(ref+ref).encode()
    for chars in ('\0','\n','\\\t"\f\b\r\n','a'*40+'\n\x0b"\\'):
        for n in range(16,136):
            check(['['+''.join(rng.choices(chars,k=w))+']' for _ in range(n)])
    for n in (65536*(64//w),65536*(64//w)+1):
        x=['['+'x'*(i-1)+'\n]' for i in [w]*n]
        check(x)
print(checks,'lane cases passed')
for w in (16,32):
    for i in (0,1,2,3,62,63,64,65,126,127,128,129,190,191,192):
        for value in ('[]','[a]','['+'\n'*256+']','[\\]','[🐈]'):
            for tail in ('a','\n'):
                x=['['+'a'*(j-1)+tail+']' for j in [w]*193]
                x[i]=value
                check(x)
                check(x+x)
print(checks,'total with width changes')
