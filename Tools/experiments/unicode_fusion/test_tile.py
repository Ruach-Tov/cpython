"""Exercise final field keys across block and tile boundaries."""
from _common import native
import json
checks=0
def check(x):
    global checks
    ref=json.encoder.encode_basestring(''.join(s[1:-1] for s in x))
    assert native(False,b'qse',x)==ref
    assert native(True,b'qse',x)==ref.encode()
    checks+=1

for pos in range(256):
    x=['['+'a'*n+']' for n in range(130)]
    for index in [0,62,63,64,65,127,128,129]:
        body=list('x'*256)
        body[pos]='\n' if index%2 else '\0'
        body[(pos+64)%256]='"'
        x[index]='['+''.join(body)+']'
    check(x)
for n in [15,16,63,64,65,127,128,129,999]:
    x=['['+('a'*k+'\n')*4+']' for k in [63]*n]
    check(x)
    for suffix in ['[é]', '[猫]', '[🐈]', '['+'a'*257+']']:
        check(x+[suffix])
    assert native(True,b'qse',x+[None]) is None
print(checks,'direct key cases passed for str and bytes')
