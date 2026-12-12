from firstbench import *
import _json
mods=[load('./'+name+'.so') for name in (sys.argv[1:] or ('fusedarray','checkedarray'))]
class S(str):
 def __str__(self):return 'oops'
class L(list):
 def __iter__(self):return iter(['from iterator'])
count=0
def check(x,**kw):
 global count
 for a in (True,False):
  switch(_json)
  expected=json.dumps(x,ensure_ascii=a,**kw)
  for mod in mods:
   switch(mod)
   got=json.dumps(x,ensure_ascii=a,**kw)
   assert got==expected,(a,kw,len(expected),len(got))
   count+=1
for n in [0,1,2,15,16,17,127,128,129,4096]:
 x=[rng.randbytes(i%133).decode('latin1') for i in range(n)]
 for sep in ['',',',', ', 'abc','é','猫','\x00']:
  check(x,separators=(sep,':'))
  check(tuple(x),separators=(sep,':'),check_circular=False)
 for obj in [42,None,S('test'),['a'],{'key':1},'猫','🐈','\udfff']:
  check(x+[obj,'a'])
 check(L(x))
 check(x,indent=2)
 check([x,x])
for n in [1,31,32,63,64,65,127,128,129,1023,1024,1025,4095,4096,4097,65536,999999,1000000,1048576]:
 for mode in ['sparse','half','clean','hex','latin']:
  s=make(n,'bare',mode)
  check([s,s,s[::-1],'',s,'\x7f','é'])
  check([s]*2+['a']*128)
for i in range(500):
 x=[]
 for j in range(rng.randint(2,160)):
  s=rng.randbytes(rng.randint(0,300)).decode('latin1')
  x.append(s if j==0 or rng.randrange(3) else x[-1])
 check(x)
for mode in ['sparse','half','hex']:
 check([str(i)+make(4096,'bare',mode) for i in range(1024)])
for mod in mods:
 switch(mod)
 x=['a']*17
 x.append(x)
 try:json.dumps(x)
 except ValueError:pass
 else:raise AssertionError('cycle')
print(count,'output comparisons and cycle checks passed')
