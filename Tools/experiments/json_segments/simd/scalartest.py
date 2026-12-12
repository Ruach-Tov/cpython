from firstbench import *
import _json, struct, math
mod=load('./scalar.so')
count=0
def dump(m,x,opts):
 switch(m)
 try:return json.dumps(x,**opts)
 except (ValueError,TypeError,OverflowError) as e:return (type(e),str(e))
def check(x,**opts):
 global count
 for asc in (True,False):
  opts['ensure_ascii']=asc
  want=dump(_json,x,opts)
  got=dump(mod,x,opts)
  assert want==got,(repr(want)[:100],repr(got)[:100],opts)
  count+=1
numbers=[i for k in [10**j for j in range(20)]+[2**j for j in [30,31,32,63,64,127,2047,2048]] for sign in (-1,1) for i in [sign*k-1,sign*k,sign*k+1]]
fp=[0.,-0.,1.,1e-5,1e-4,1e15,1e16,5e-324,sys.float_info.max,sys.float_info.min,math.nan,-math.nan,math.inf,-math.inf]
for x in (numbers,fp,[None,False,True],numbers+fp):
 for sep in [', ', '', ',', ':::', 'é', '🐈']:
  for allow in (True,False):
   for seq in (list,tuple):check(seq([v for v in x for _ in range(4)]),separators=(sep,':'),allow_nan=allow)
for d in fp:
 check(['a',d,True],allow_nan=False)
class I(int):
 def __repr__(self):return 'wrong'
class F(float):
 def __repr__(self):return 'wrong'
for v in (I(1),F(2.),'猫','🐈','\ud800',{},[],2**20000):
 check([123,'a',None,v,0.001])
for length in (0,1,2,15,16,127,128,129,1024,4096):
 check([rng.randrange(-10**8,10**8) for _ in range(length)])
 check([struct.unpack('d',rng.randbytes(8))[0] for _ in range(length)])
for n in (1024,4096,65536,1000000):
 check([make(n,'bare',m) for m in ('hex','sparse','latin','half')]+[True,1,0.1,None])
pool=[True,False,None,0,1,2**30,-10**8,'','é','\n','\x7f','\x00']+fp
for _ in range(1000):
 x=[]
 for j in range(rng.randrange(2,260)):
  v=rng.choice([rng.choice(pool),rng.randrange(-2**63,2**63),struct.unpack('d',rng.randbytes(8))[0],rng.randbytes(12).decode('latin1')])
  x.extend([v]*rng.randrange(1,4))
 check(x,separators=(rng.choice([',',', ','']),':'))
print(count,'scalar comparisons passed')
