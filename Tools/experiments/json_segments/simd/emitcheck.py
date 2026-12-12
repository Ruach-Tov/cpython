"""Differential checks for lane mixing, short spelling, tails and separators."""
import json,random,math,sys,_json
from check import load,switch
m=load('realize')
rng=random.Random(60)
seen=count=0
def check(x,**kw):
    global seen,count
    def encode(mod):
        switch(mod)
        try:return json.dumps(x,**kw)
        except (ValueError,TypeError) as e:return (type(e),str(e))
    a,b=encode(_json),encode(m)
    assert a==b,(x[:8],kw,str(a)[:100],str(b)[:100])
    count+=1
    seen+=len(x)
special=[-0.,0.,math.nan,-math.nan,math.inf,-math.inf,1e-323,sys.float_info.min,
         1e-5,1e-4,1e15,1e16,1e99,1e100,1e-100,9.999999999999998,sys.float_info.max]
for n in range(16,100):
    x=[rng.choice(special) for _ in range(n)]
    for sep in ('',',',', ','\0x\0','+-'*40):
        check(x,separators=(sep,':'))
    check(x,allow_nan=False)
    check([{'é':tuple(x)}],ensure_ascii=False)
    check(['🐈',x],ensure_ascii=False)
    check([1.25]*n+x+[2.0]*n)
for d in [1,2,8,100,256,1000,100000,10**12]:
    for sign in (1,-1):
        for bound in (64,10**6,10**7,10**12,2**53):
            x=[sign*rng.randrange(bound)/d for _ in range(1024)]
            check(x)
            check([math.nextafter(v,math.inf) for v in x])
            check([math.nextafter(v,-math.inf) for v in x])
            rng.shuffle(x)
            check(tuple(x))
for i in range(0,100000,1000):
    check([j/100 for j in range(i,i+1000)])
    check([j/256 for j in range(i,i+1000)])
print(count,'checks passed with',seen,'top-level entries')
