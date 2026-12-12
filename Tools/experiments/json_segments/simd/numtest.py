import math,random,struct,json,_json,sys
from firstbench import load,switch
names=sys.argv[1:] or ['runs','deferred','combinednum']
mods=[load('./'+k+'.so') for k in names]
rng=random.Random(15)
def result(m,x,kw):
 switch(m)
 try:return json.dumps(x,**kw)
 except (ValueError,OverflowError,TypeError) as e:return type(e),str(e)
count=0
def check(x,**kw):
 global count
 want=result(_json,x,kw)
 for m in mods:
  got=result(m,x,kw)
  assert want==got,(m,kw,repr(x)[:128],repr(got)[:256],repr(want)[:256])
  count+=1
edges=[0.,-0.,math.inf,-math.inf,math.nan,-math.nan,sys.float_info.max]
for base,exps in [(10.,range(-323,309)),(2.,range(-1074,1024))]:
 for e in exps:
  z=base**e
  for x in (z,math.nextafter(z,0),math.nextafter(z,math.inf)):edges.extend([x,-x])
check(edges)
for i in range(100):
 check([v for v, in struct.iter_unpack('<d',rng.randbytes(80000))])
for n in (0,1,2,15,16,17,127,128,129,4096):
 f=[i*.125 for i in range(n)]
 for x in (f,[1]*n,[None]*n,[True,False]*(n//2),[2**64-1]*n,[-2**64]*n,
           [float('nan')]*n,[3.14]*n,[1.0]*n+[None,1.0],list(range(n))):
  for a in (True,False):
   for sep in (', ','','***'):
    kw=dict(ensure_ascii=a,separators=(sep,':'))
    check(x,**kw)
    check([[],x,{'🐈':tuple(x)},x,(),[x]*2],**kw)
   check({'a':x},allow_nan=False,ensure_ascii=a)
   check(x,allow_nan=False,ensure_ascii=a)
check({-0.0:3.5,1e-5:[1.25]*42,math.inf:math.nan})
check([['x']*32,[1]*32,[],[2.0]*16]*32)
print(count,'output comparisons including',len(edges),'boundary floats and 1000000 random bit patterns')
