import _json
from firstbench import *
mods=[load('./'+k+'.so') for k in ('chosen','zero','latefirst')]
class Str(str):
 def __str__(self):return 'WRONG'
count=0
def verify(x):
 global count
 for a in [True,False]:
  switch(_json)
  want=json.dumps(x,ensure_ascii=a)
  for m in mods:
   switch(m)
   got=json.dumps(x,ensure_ascii=a)
   assert got==want,(len(want),len(got),repr(x)[:80])
   count+=1
verify(bytes(i for j in range(65536) for i in (j>>8,j&255)).decode('latin1'))
for b in [1,8,16,32,64,96,128,192,256,512,1024,4096,65536,1000000]:
 for n in [b-1,b,b+1]:
  for k in ['clean','sparse','hex','half','latin','bmp','emoji','random','mixed']:
   if k=='random':s=rng.randbytes(n).decode('latin1')
   elif k=='mixed':s=('x'*max(0,n-4)+'\ud800🐈\x7f\t')[:n]
   else:s=make(n,'bare',k) if n else ''
   for x in [s,[s],{'a':s},[s,s,'🐈'],{s:'a'}]:verify(x)
   if n<5000:
    verify(Str(s))
    verify([Str(s)])
for _ in range(500):
 n=rng.randrange(1,9000)
 s='a'*n
 for j in range(rng.randrange(1,9)):
  i=rng.randrange(n)
  s=s[:i]+rng.choice('\0\t\n\r\b\f"\\\x1f\x7fé')+s[i+1:]
 verify(s)
 verify([{'key':s},s[::-1],s,'\n','🐈'])
print(count,'comparisons passed')
