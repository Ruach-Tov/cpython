"""Compare variable-width packed replay with CPython."""
import json,random
from _common import native
rng=random.Random(152)
checks=0

def check(x):
    global checks
    ref=json.encoder.encode_basestring(''.join(s[1:-1] for s in x))
    assert native(False,b'qse',x)==ref
    assert native(True,b'qse',x)==ref.encode()
    assert native(False,b'qset',x,'🐈')==ref+'🐈'
    assert native(True,b'qseqse',x,tuple(x))==(ref+ref).encode()
    checks+=1

for width in range(1,65):
    for count in (15,16,63,64,65,127,128,129):
        x=['['+'a'*n+']' for n in [width]*count]
        x[1]='[]'
        for i in {0,1,3,7,count//2,count-1}:
            x[i]='['+'x'*(width-1)+rng.choice('\n"\\\x00\x0b\x1f')+']'
        check(x)
for width in (1,7,16,17,32,33,63,64):
    for pos in range(64):
        s=list('z'*64)
        s[pos]='\0'
        x=['['+'x'*i+']' for i in [width]*129]
        x[2]='['+'a'*(65-width)+']'
        x[3]='['+''.join(s)+']'
        check(x)
for chars in ('a','\n','\0','\x7f\n"\\\b\f\r\t\x00','a'*50+'\n"\\\x00'):
    for _ in range(80):
        x=['['+''.join(rng.choices(chars,k=rng.randrange(65)))+']' for j in range(rng.randrange(16,250))]
        check(x)
        check(x+['[猫]'])
        check(x+['['+'z'*65+']'])
        assert native(True,b'qse',x+[None]) is None
for n in [65536,65537,65600]:
    x=['['+'x'*i+'\n]' for i in [63]*n]
    x[1]='['+'a'*62+'\n]'
    check(x)
check(['','[','[]']*65)
print(checks,'variable batches passed')
for n in (65,128,129,255,256):
    for at in (0,1,63,64,65,127,128,129,192):
        x=['['+'x'*(i%47)+'\n]' for i in range(193)]
        x[at]='['+'\n'*n+']'
        check(x)
        check(x+x)
        check([s.replace('\n','z') for s in x])
print(checks,'cases with exceptional tiles')
