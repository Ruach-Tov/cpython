from firstbench import *
import _json, math, struct
mod=load('./nested.so')
count=0
def encode(m,x,kw):
 switch(m)
 try:return json.dumps(x,**kw)
 except (TypeError,ValueError,RecursionError,OverflowError) as e:
  return type(e),str(e) if not isinstance(e,RecursionError) else ''
def check(x,**kw):
 global count
 for a in (False,True):
  kw['ensure_ascii']=a
  good=encode(_json,x,kw)
  got=encode(mod,x,kw)
  assert got==good,(kw,repr(good)[:150],repr(got)[:150])
  count+=1
class Custom:pass
class D(dict):
 def items(self):return [('item',3)]
class L(list):
 def __iter__(self):return iter([4,5])
class T(tuple):
 def __iter__(self):return iter([4,5])
class I(int):
 def __repr__(self):return 'bad'
class S(str):
 def __str__(self):return 'bad'
pool=[True,False,None,0,1,-1,10**40,-(2**64-1),2**64,2**2047,
      0.,-0.,math.inf,-math.inf,math.nan,1e-300,1e25,5e-324,
      '','abc','a\x00b','\x7f','é','猫','🐈','\ud800','\udfff','\n"\\\t']
for v in pool:
 for sep in [(',',':'),('', ''),(' <x> ','='),('é','🐈')]:
  check({v:[v,(v,v),{v:v}]},separators=sep)
 check({v:v},allow_nan=False)
for v in [D(a=2),L([1]),T([1]),S('A'),I(3),Custom(),2**20000]:
 check({'nested':[(v,)]})
for kw in [dict(sort_keys=True),dict(indent=2),dict(indent='x'),dict(check_circular=False),dict(skipkeys=True),dict(skipkeys=False)]:
 check({'b':[0,1],'a':{'c':None}},**kw)
 check({(1,2):'unsupported'},**kw)
shared=['a'*4096+'\n',{1:True},(0.0,-0.0)]
check({'x':shared,'y':[shared,shared]})
for shape in ['list','dict','tuple']:
 x=[]
 y={'x':x} if shape=='dict' else (x,) if shape=='tuple' else x
 x.append(y)
 check(y)
 check(y,check_circular=False)
for n in [1,2,31,63,95,96,97,200]:
 x=0
 for i in range(n):x=[x]
 check(x)
for n in [0,1,127,128,129,1024,4096,65536,1000000]:
 for mode in ['sparse','half','hex','latin','bmp','emoji']:
  v=make(n,'bare',mode) if n else ''
  check({v:[v,v,'🐈',v],'y':v})
check({'x':[str(i)+'a'*4096+'\n' for i in range(4096)]})
def random_value(depth):
 if not depth or rng.random()<0.42:
  return rng.choice([rng.choice(pool),rng.randbytes(16).decode('latin1'),
                     rng.randrange(-2**66,2**66),struct.unpack('d',rng.randbytes(8))[0]])
 size=rng.randrange(6)
 if rng.randrange(3)==0:
  return {rng.choice(pool):random_value(depth-1) for _ in range(size)}
 return rng.choice((tuple,list))(random_value(depth-1) for _ in range(size))
for i in range(1500):check({'data':random_value(6),'i':i})
# A callback replaces a not-yet-visited element. It must run exactly once.
for m in [_json,mod]:
 switch(m)
 x=[{'a':1},Custom(),{'before':0}]
 seen=[]
 def change(obj):
  seen.append(obj)
  x[-1]={'after':1}
  return 'changed'
 assert json.dumps(x,default=change)=='[{"a": 1}, "changed", {"after": 1}]' and seen==[x[1]]
 d={'a':Custom(),'b':1}
 def update(obj):
  d['b']=3
  return 0
 assert json.dumps(d,default=update)=='{"a": 0, "b": 3}'
print(count,'comparisons passed and both mutation scenarios passed')
