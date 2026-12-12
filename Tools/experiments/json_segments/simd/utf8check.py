"""Differential tests for the UTF-8-only prototype."""
from check import load
import json,random,sys,math
m=load('bytesplan')
def reference(x):
    return json.dumps(x,ensure_ascii=False).encode('utf-8')
def encode(x):
    b=m.try_utf8(x)
    return b if b is not None else reference(x)
def result(fn,x):
    try:return fn(x)
    except (ValueError,TypeError,OverflowError,RecursionError) as e:return type(e),e.args
if __name__=='__main__':
    rng=random.Random(901)
    n=0
    def check(x):
        global n
        b=m.try_utf8(x)
        assert type(b) is bytes and b==reference(x),(str(x)[:60],str(b)[:100])
        n+=1
    chars=''.join(map(chr,range(256)))+'Āಎ漢🕯\u2028\u2029\u07ff\u0800\ud7ff\ue000\uffff\U00010000\U0010ffff'
    for size in list(range(100))+[127,128,129,255,256,1023,1024,1025,4095,4096,4097,65536,1000001]:
        for x in ['a'*size,'\n'*size,('x'*size)+'🐈',('🐈'+'a'*size), 'a'*(size//2)+'🐈'+'b'*(size//2),
                  (chars*((size//len(chars))+1))[:size],('a\\b"\t'*((size//5)+1))[:size]]:
            check(x)
            check({x:[x,'é','漢','🕯',None,True,False,1.25]})
    for start in range(0,0x110000,4096):
        check(''.join(chr(i) for i in range(start,start+4096) if not 0xd800<=i<0xe000))
    for _ in range(1000):
        s=''.join(rng.choices(chars,k=rng.randrange(200)))
        check([{'🐈':s,'x':[rng.random(),2**100,-2**63]},(),{s:(1,2,3)},s])
    for f in [lambda i:i,lambda i:-i,lambda i:i/100,lambda i:True,lambda i:None]:
        for size in [0,1,15,16,17,128,4096]:
            check({'a':[f(i) for i in range(size)],'🐈':('abc','x\n')})
    check({None:0,True:1,1.5:math.inf,2**75:math.nan,'🐈':-math.inf})
    class L(list):
        def __iter__(self):return iter([42])
    class S(str):pass
    cycle=[];cycle.append(cycle)
    bad=[cycle,L(),S('🕯'),[object()],{(1,2):1},2**3000]
    bad+=[{'🐈':['a'*i+'\ud800\udfff']} for i in range(40)]
    for x in bad:
        assert m.try_utf8(x) is None
        assert result(reference,x)==result(encode,x)
    print(n,'direct and',len(bad),'fallback checks passed')
