"""Differential tests for proof boundaries and classifier paths."""
from _common import native
import html, json, random
import direct, stable

rng = random.Random(321)
checks = 0
def check(x,path,suffix=''):
    global checks
    ops=path+b's'+b'e'*len(path)+b't'
    ref=''.join(s[1:-1] for s in x)
    for op in reversed(path):
        ref = html.escape(ref) if op==97 else json.dumps(ref,ensure_ascii=False)
    ref += suffix
    actual=native(False,ops,x,suffix)
    assert actual==ref and direct.read(actual)==ref
    assert native(True,ops,x,suffix)==stable.read(actual).encode()==ref.encode()
    checks+=1

for path in [b'q',b'a',b'qq',b'aa',b'qa',b'aq',b'aqq',b'qqqa']:
    for count in (0,1,2,63,64,65,127,128,129,999):
        base=['[x]']*count
        check(base,path)
        for j in {0,count//2,count-1,63,64}:
            if 0<=j<count:
                for ch in ['\0','\n','"','\\','&','<','>','é','🐈']:
                    x=base.copy()
                    x[j]='['+ch+']'
                    check(x,path,'猫')
    for length in (0,1,31,32,33,63,64,65,127,128,129,1024,4097):
        clean='a'*length
        for ch in ('\x01','\x1f','\x7f','\n','\\','"','&',"'"):
            check(['['+clean+ch+']','['+ch+clean+']'],path)
            raw=clean+ch
            expected=raw
            for op in reversed(path):
                expected=html.escape(expected) if op==97 else json.dumps(expected,ensure_ascii=False)
            assert native(True,path+b't'+b'e'*len(path),raw)==expected.encode()
for length in range(64,257):
    for chars in ('\0\x0b\x1f\t"\\\n', 'x'*90+'\0"\\', 'x&<>"\\\n'):
        s=''.join(rng.choices(chars,k=length))
        check(['['+s+']']*2,b'q')
        check(['['+s+']']*2,b'q','🐈')
# A previously clean object may follow a different dirty group.
shared='['+'z'*1024+']'
check([shared]*48+['[\\]']+[shared]*70,b'q')
print(checks,'slice programs plus text controls passed')
